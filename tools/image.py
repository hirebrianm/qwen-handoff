"""Resolve only default-branch approvals. Emit a digest-pinned child after publication."""

import base64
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


def get(url, headers):
    """No redirects. Send each credential only to its configured TLS endpoint."""
    target = urlsplit(url)
    if target.scheme != "https" or not target.hostname or target.username or target.fragment:
        raise Unavailable("invalid endpoint, HTTPS required")
    connection = http.client.HTTPSConnection(target.hostname, target.port, timeout=20)
    try:
        connection.request("GET", target.path + ("?" + target.query if target.query else ""), headers=headers)
        response = connection.getresponse()
        data = response.read(1048577)
        if len(data) > 1048576:
            raise Unavailable("oversized service response")
        return response.status, data
    except ssl.SSLError as exc:
        raise Unavailable("TLS verification or handshake failed") from exc
    except (OSError, http.client.HTTPException) as exc:
        raise Unavailable("service unreachable") from exc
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
    status, body = get(url, {"JOB-TOKEN": env["CI_JOB_TOKEN"]})
    if status == 404:
        print("No prior default-branch approval available")
        return None
    require(status, "approval API")
    record = json.loads(body)
    if record["key"] != identifier or record["project"] != project:
        return None
    digest = record["digest"]
    if digest is not None and not DIGEST.fullmatch(digest):
        raise ValueError("invalid approved digest")
    return digest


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
    )
    require(status, "registry token endpoint")
    token = json.loads(body)["token"]
    if not token:
        raise Unavailable("registry token absent")
    status, body = get(
        f"https://{registry}/v2/{repo}/manifests/{digest}",
        {"Authorization": "Bearer " + token, "Accept": MEDIA},
    )
    if status == 404:
        errors = json.loads(body).get("errors", [])
        if errors and all(e["code"] in ("MANIFEST_UNKNOWN", "NAME_UNKNOWN") for e in errors):
            return False
    require(status, "registry manifest")
    if "sha256:" + hashlib.sha256(body).hexdigest() != digest or json.loads(body).get("schemaVersion") != 2:
        raise ValueError("invalid registry manifest or digest mismatch")
    return True


def resolve(env, identifier):
    trusted = publisher(env)
    action = env.get("QA_IMAGE_ACTION", "auto")
    if action == "bootstrap":
        return "bootstrap"
    if not all(
        env.get(name)
        for name in ("CI_REGISTRY_IMAGE", "CI_REGISTRY", "CI_REGISTRY_USER", "CI_REGISTRY_PASSWORD")
    ):
        if trusted:
            raise Unavailable("project registry or job credentials unavailable")
        return "bootstrap"
    if trusted and action == "refresh" and env["CI_PIPELINE_SOURCE"] in ("web", "schedule"):
        return "build"
    try:
        digest = approval(env, identifier)
        if digest and manifest(env, digest):
            return digest
        if digest:
            print("Registry reports the approved manifest missing")
    except Unavailable as error:
        if trusted:
            raise
        print(f"Read unavailable ({error}), using bootstrap")
    return "build" if trusted else "bootstrap"


def child(env, base, digest):
    before = env.get("CI_MERGE_REQUEST_DIFF_BASE_SHA") or env.get("CI_COMMIT_BEFORE_SHA") or "0" * 40
    if not re.fullmatch("[a-f0-9]{40}|[a-f0-9]{64}", before):
        raise ValueError("invalid comparison base")
    scripts = ["unset CI_REGISTRY_PASSWORD CI_JOB_TOKEN CI_REPOSITORY_URL"]
    if digest:
        if not DIGEST.fullmatch(digest):
            raise ValueError("invalid QA digest")
        image = "$CI_REGISTRY_IMAGE/qa@" + digest
        scripts.append("export QA_ENV=/opt/qh-tools")
    else:
        if not re.fullmatch(r"python:[a-z0-9.-]+@sha256:[0-9a-f]{64}", base):
            raise ValueError("invalid bootstrap base")
        image = base
        scripts.extend(
            [
                "apt-get update",
                "DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends git make ripgrep tzdata",
                'QA_ENV="$(mktemp -d)/tools"',
                "export QA_ENV",
                "make install-tools",
            ]
        )
    return {
        "qa": {
            "image": image,
            "rules": [{"when": "on_success"}],
            "timeout": "30m",
            "variables": {"GIT_DEPTH": "0", "QA_BASE": before},
            "script": [*scripts, "make qa"],
        }
    }


def main(mode, env):
    root = Path.cwd()
    machine = {"x86_64": "amd64", "aarch64": "arm64", "arm64": "arm64"}[platform.machine()]
    identifier = key(root, machine)
    print(f"QA linux/{machine} {identifier}")
    plan = Path("qa-plan.txt")
    if mode == "resolve":
        decision = resolve(env, identifier)
        plan.write_text(identifier + " " + machine + " " + decision + "\n")
        print("Using approved digest" if DIGEST.fullmatch(decision) else decision)
        return
    expected, arch, decision = plan.read_text().split()
    if mode != "select" or identifier != expected or machine != arch:
        raise ValueError("QA plan changed or incompatible runner")
    if decision == "build":
        if not publisher(env):
            raise ValueError("publication restricted to protected default branch")
        digest = Path("qa-digest.txt").read_text().strip()
        if not DIGEST.fullmatch(digest) or not manifest(env, digest):
            raise ValueError("published image not verified")
    else:
        digest = None if decision == "bootstrap" else decision
    config = child(env, Path("Dockerfile.qa").read_text().splitlines()[0].removeprefix("FROM "), digest)
    record = {"key": identifier, "project": env["CI_PROJECT_ID"], "digest": digest}
    Path("qa-image.json").write_text(json.dumps(record))
    Path("qa-child.yml").write_text(json.dumps(config))


if __name__ == "__main__":
    try:
        main(sys.argv[1], os.environ)
    except Unavailable as error:
        sys.exit(str(error))
    except (KeyError, ValueError, OSError, TypeError, AttributeError):
        sys.exit("Invalid QA inputs, credentials or service response. Check registry and CI configuration.")
