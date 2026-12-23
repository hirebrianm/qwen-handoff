"""Check a reviewed QA pin or prepare a protected image maintenance candidate."""

import base64
import difflib
import hashlib
import http.client
import json
import os
import platform
import re
import ssl
import sys
from pathlib import Path
from urllib.parse import quote, urlencode, urlsplit

INPUTS = (
    "Dockerfile.qa",
    "Dockerfile.qa.dockerignore",
    "tools/requirements.lock",
    "tools/build-qa.sh",
    ".gitlab/qa-builder.yml",
)
DIGEST = re.compile("sha256:[0-9a-f]{64}")
MEDIA = "application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.v2+json"


class Unavailable(Exception):
    """Service failure, never evidence of a cache miss."""


def key(root, architecture):
    if architecture not in ("amd64", "arm64"):
        raise ValueError("unsupported QA platform")
    entries = {"platform": "linux/" + architecture}
    for name in INPUTS:
        file = root / name
        if file.resolve() != root.resolve() / name or not file.is_file():
            raise ValueError("missing or linked build input")
        entries[name] = hashlib.sha256(file.read_bytes()).hexdigest()
    return hashlib.sha256(json.dumps(entries, sort_keys=True).encode()).hexdigest()


def publisher(env):
    return (
        env.get("CI_COMMIT_REF_PROTECTED") == "true"
        and env.get("CI_COMMIT_BRANCH")
        and env["CI_COMMIT_BRANCH"] == env["CI_DEFAULT_BRANCH"]
        and env["CI_PIPELINE_SOURCE"] in {"push", "web", "schedule"}
    )


SERVER_CA = "CI_SERVER_TLS_CA_FILE"
REGISTRY_CA = "QA_REGISTRY_CA_FILE"


def tls_context(env, *, registry=False):
    """Keep system roots. A registry-specific CA must never authenticate the approval API or token issuer."""
    context = ssl.create_default_context()
    context.hostname_checks_common_name = False
    for variable in (SERVER_CA, REGISTRY_CA) if registry else (SERVER_CA,):
        if variable not in env:
            continue
        try:
            path = Path(env[variable])
            if (
                not path.is_absolute()
                or path.resolve() != path
                or path.is_relative_to(Path.cwd())
                or not path.is_file()
                or not 0 < path.stat().st_size <= 1048576
            ):
                raise ValueError
            pem = path.read_text(encoding="ascii")
            end = "-----END CERTIFICATE-----"
            certificates = pem.strip().split(end)
            if certificates.pop() or not certificates:
                raise ValueError
            for block in certificates:
                block = block.strip()
                if not re.fullmatch(r"-----BEGIN CERTIFICATE-----\n[A-Za-z0-9+/=\r\n]+", block):
                    raise ValueError
                context.load_verify_locations(cadata=block + "\n" + end + "\n")
        except (OSError, ValueError, RuntimeError):
            raise Unavailable(f"{variable} requires a readable external PEM certificate bundle") from None
    return context


def certificate_error(exc):
    code = getattr(exc, "verify_code", None)
    if code in {2, 18, 19, 20, 21, 27}:
        return "untrusted issuer or incomplete CA chain"
    if code == 10:
        return "certificate expired"
    if code == 9:
        return "certificate not yet valid"
    if code in {62, 64}:
        return "certificate hostname or IP mismatch"
    return "certificate verification failed"


def get(url, headers, *, env=None, service="HTTPS endpoint", registry=False):
    """No redirects. Send each credential only to its configured TLS endpoint."""
    target = urlsplit(url)
    if target.scheme != "https" or not target.hostname or target.username or target.fragment:
        raise Unavailable("invalid endpoint, HTTPS required")
    context = tls_context(env if env is not None else os.environ, registry=registry)
    connection = http.client.HTTPSConnection(target.hostname, target.port, timeout=20, context=context)
    try:
        connection.request("GET", target.path + ("?" + target.query if target.query else ""), headers=headers)
        response = connection.getresponse()
        data = response.read(1048577)
        if len(data) > 1048576:
            raise Unavailable("oversized service response")
        return response.status, data
    except ssl.SSLCertVerificationError as exc:
        raise Unavailable(f"{service}: TLS {certificate_error(exc)}") from None
    except ssl.SSLError:
        raise Unavailable(f"{service}: TLS negotiation failed") from None
    except (OSError, http.client.HTTPException):
        raise Unavailable(f"{service}: network unreachable or invalid HTTP response") from None
    finally:
        connection.close()


def require(status, service):
    if status in (401, 403):
        raise Unavailable(f"{service} authentication or authorization denied")
    if status != 200:
        raise Unavailable(f"{service} unexpected HTTP {status}")


def approval(env, identifier):
    project = env["CI_PROJECT_ID"]
    ref = quote(env["CI_DEFAULT_BRANCH"], safe="")
    url = f"{env['CI_API_V4_URL']}/projects/{project}/jobs/artifacts/{ref}/raw/qa-image.json?job=select-qa"
    status, body = get(url, {"JOB-TOKEN": env["CI_JOB_TOKEN"]}, env=env, service="approval API")
    if status == 404:
        print("No prior default-branch approval available")
        return None
    require(status, "approval API")
    record = approval_record(body)
    if record["key"] != identifier or record["project"] != project:
        return None
    return record["digest"]


def service_object(body):
    """Reject ambiguous JSON before inspecting any approval or registry fields."""

    def unique(fields):
        if len(dict(fields)) != len(fields):
            raise ValueError("duplicate service response field")
        return dict(fields)

    def invalid_number(_):
        raise ValueError("invalid JSON number")

    record = json.loads(body, object_pairs_hook=unique, parse_constant=invalid_number)
    if not isinstance(record, dict):
        raise ValueError("expected a JSON object")
    return record


def approval_record(body):
    record = service_object(body)
    if (
        set(record) != {"key", "project", "digest"}
        or not all(isinstance(value, str) for value in record.values())
        or not re.fullmatch("[a-f0-9]{64}", record["key"])
        or not re.fullmatch("[1-9][0-9]*", record["project"])
        or not DIGEST.fullmatch(record["digest"])
    ):
        raise ValueError("invalid QA approval record")
    return record


def manifest(env, digest):
    registry = env["CI_REGISTRY"]
    image = env["CI_REGISTRY_IMAGE"]
    if not image.startswith(registry + "/") or not re.fullmatch(r"[a-zA-Z0-9._-]+(:[0-9]+)?", registry):
        raise ValueError("invalid project registry")
    repo = image[len(registry) + 1 :] + "/qa"
    if not re.fullmatch(r"[a-z0-9._/-]+", repo) or not DIGEST.fullmatch(digest):
        raise ValueError("invalid repository or digest")
    query = urlencode({"service": "container_registry", "scope": f"repository:{repo}:pull"})
    credentials = env["CI_REGISTRY_USER"] + ":" + env["CI_REGISTRY_PASSWORD"]
    status, body = get(
        env["CI_SERVER_URL"] + "/jwt/auth?" + query,
        {"Authorization": "Basic " + base64.b64encode(credentials.encode()).decode()},
        env=env,
        service="registry token endpoint",
    )
    require(status, "registry token endpoint")
    payload = service_object(body)
    token = payload.get("token") or payload.get("access_token")
    if not isinstance(token, str) or not token:
        raise Unavailable("registry token absent")
    status, body = get(
        f"https://{registry}/v2/{repo}/manifests/{digest}",
        {"Authorization": "Bearer " + token, "Accept": MEDIA},
        env=env,
        service="registry manifest",
        registry=True,
    )
    if status == 404:
        response = service_object(body)
        errors = response.get("errors")
        if (
            set(response) == {"errors"}
            and isinstance(errors, list)
            and errors
            and all(
                isinstance(error, dict)
                and error.keys() <= {"code", "message", "detail"}
                and error.get("code") in ("MANIFEST_UNKNOWN", "NAME_UNKNOWN")
                and isinstance(error.get("message", ""), str)
                for error in errors
            )
        ):
            return False
    require(status, "registry manifest")
    if (
        "sha256:" + hashlib.sha256(body).hexdigest() != digest
        or service_object(body).get("schemaVersion") != 2
    ):
        raise ValueError("invalid registry manifest or digest mismatch")
    return True


def resolve(env, identifier):
    if not publisher(env) or env.get("QA_IMAGE_ACTION") == "bootstrap":
        raise ValueError("image resolution requires protected maintenance")
    if not all(
        env.get(name)
        for name in ("CI_REGISTRY_IMAGE", "CI_REGISTRY", "CI_REGISTRY_USER", "CI_REGISTRY_PASSWORD")
    ):
        raise Unavailable("project registry or job credentials unavailable")
    tls_context(env, registry=True)
    if env.get("QA_IMAGE_ACTION") == "refresh" and env["CI_PIPELINE_SOURCE"] in ("web", "schedule"):
        return "build"
    digest = approval(env, identifier)
    if digest and manifest(env, digest):
        return digest
    if digest:
        print("Registry reports the approved manifest missing")
    return "build"


def child(env, digest):
    before = env.get("CI_MERGE_REQUEST_DIFF_BASE_SHA") or env.get("CI_COMMIT_BEFORE_SHA") or "0" * 40
    if not re.fullmatch("[a-f0-9]{40}|[a-f0-9]{64}", before):
        raise ValueError("invalid comparison base")
    scripts = [
        "unset CI_REGISTRY_PASSWORD CI_JOB_TOKEN CI_REPOSITORY_URL CI_SERVER_TLS_CA_FILE QA_REGISTRY_CA_FILE"
    ]
    if not isinstance(digest, str) or not DIGEST.fullmatch(digest):
        raise ValueError("invalid QA digest")
    image = "$CI_REGISTRY_IMAGE/qa@" + digest
    scripts.append("export QA_ENV=/opt/qh-tools")
    return {
        "qa": {
            "image": image,
            "rules": [{"when": "on_success"}],
            "timeout": "30m",
            "variables": {"GIT_DEPTH": "0", "QA_BASE": before},
            "script": [*scripts, "make qa"],
        }
    }


def pin_patch(source, commit, identifier, digest):
    """Propose three literal substitutions, never update the repository from CI."""
    if not re.fullmatch("[0-9a-f]{40}|[0-9a-f]{64}", commit):
        raise ValueError("invalid source commit")
    if not re.fullmatch("[0-9a-f]{64}", identifier) or not DIGEST.fullmatch(digest):
        raise ValueError("invalid pin")
    updated = source
    for prefix, pattern, value, suffix in (
        ("          compare_to: '", "[0-9a-f]{40,64}", commit, "'"),
        ('    name: "$CI_REGISTRY_IMAGE/qa@', DIGEST.pattern, digest, '"'),
        ("    - python3 -I -B tools/image.py check ", "[0-9a-f]{64}", identifier, ""),
    ):
        line = "^" + re.escape(prefix) + pattern + re.escape(suffix) + "$"
        updated, count = re.subn(line, prefix + value + suffix, updated, flags=re.MULTILINE)
        if count != 1:
            raise ValueError("missing or duplicate QA pin")
    return "".join(
        difflib.unified_diff(
            source.splitlines(True), updated.splitlines(True), "a/.gitlab-ci.yml", "b/.gitlab-ci.yml"
        )
    )


def main(mode, env, *arguments):
    root = Path.cwd()
    machine = {"x86_64": "amd64", "aarch64": "arm64", "arm64": "arm64"}[platform.machine()]
    identifier = key(root, machine)
    if mode == "propose":
        record = approval_record(Path("qa-image.json").read_bytes())
        if not publisher(env) or record["project"] != env["CI_PROJECT_ID"] or record["key"] != identifier:
            raise ValueError("incompatible maintenance candidate")
        source = Path(".gitlab-ci.yml").read_text()
        sys.stdout.write(pin_patch(source, env["CI_COMMIT_SHA"], identifier, record["digest"]))
        return
    print(f"QA linux/{machine} {identifier}")
    if mode == "check":
        if arguments != (identifier,):
            raise Unavailable("QA input or architecture mismatch. Review the image pin and run maintenance.")
        return
    plan = Path("qa-plan.txt")
    if mode == "resolve":
        sources = [name for name in (SERVER_CA, REGISTRY_CA) if name in env]
        print("Configured TLS roots: system", *sources)
        decision = resolve(env, identifier)
        plan.write_text(identifier + " " + machine + " " + decision + "\n")
        print("Using approved digest" if DIGEST.fullmatch(decision) else decision)
        return
    expected, arch, decision = plan.read_text().split()
    if not publisher(env) or mode != "select" or identifier != expected or machine != arch:
        raise ValueError("QA plan changed or incompatible runner")
    if decision == "build":
        digest = Path("qa-digest.txt").read_text().strip()
        if not DIGEST.fullmatch(digest) or not manifest(env, digest):
            raise ValueError("published image not verified")
    else:
        digest = decision
    config = child(env, digest)
    record = {"key": identifier, "project": env["CI_PROJECT_ID"], "digest": digest}
    Path("qa-image.json").write_text(json.dumps(record))
    Path("qa-child.yml").write_text(json.dumps(config))


if __name__ == "__main__":
    try:
        main(sys.argv[1], os.environ, *sys.argv[2:])
    except Unavailable as error:
        sys.exit(str(error))
    except (KeyError, ValueError, OSError, TypeError, AttributeError):
        sys.exit("Invalid QA inputs, credentials or service response. Check registry and CI configuration.")
