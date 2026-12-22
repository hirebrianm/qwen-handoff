"""Real HTTPS over local socket pairs, with temporary issuers and no DNS or listening ports."""

import contextlib
import io
import json
import os
import socket
import ssl
import subprocess
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from test_image import DIGEST, ENV, MANIFEST, TOKEN, image


def issue(directory, name, host, *, expired=False):
    """Make an ephemeral CA and a SAN-bearing server certificate using the system OpenSSL CLI."""
    folder = directory / name
    folder.mkdir()

    def openssl(*args):
        subprocess.run(["openssl", *args], cwd=folder, check=True, capture_output=True, timeout=15)

    (folder / "request.cnf").write_text(
        f"""[ca]
default_ca = issuer
[issuer]
database = index.txt
serial = serial
new_certs_dir = .
default_md = sha256
policy = policy
[policy]
commonName = supplied
[req]
prompt = no
distinguished_name = dn
[dn]
CN = {name}
[root]
basicConstraints = critical,CA:true
keyUsage = critical,keyCertSign,cRLSign
subjectKeyIdentifier = hash
[leaf]
basicConstraints = critical,CA:false
keyUsage = critical,digitalSignature
extendedKeyUsage = serverAuth
subjectAltName = DNS:{host}
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid
"""
    )
    for item in ("ca", "server"):
        openssl("ecparam", "-genkey", "-name", "prime256v1", "-noout", "-out", item + ".key")
    req = ["req", "-sha256", "-new", "-config", "request.cnf"]
    openssl(*req, "-x509", "-days", "2", "-key", "ca.key", "-extensions", "root", "-out", "ca.pem")
    openssl(*req, "-key", "server.key", "-subj", "/CN=fixture", "-out", "server.csr")
    (folder / "index.txt").touch()
    (folder / "serial").write_text("02\n")
    dates = ["-startdate", "200101000000Z", "-enddate", "200102000000Z"] if expired else ["-days", "1"]
    openssl(
        "ca",
        "-batch",
        "-config",
        "request.cnf",
        "-in",
        "server.csr",
        "-cert",
        "ca.pem",
        "-keyfile",
        "ca.key",
        *dates,
        "-extensions",
        "leaf",
        "-out",
        "server.pem",
        "-notext",
    )
    return folder / "ca.pem"


class LocalStream(socket.socket):
    """An AF_UNIX socket has no Nagle algorithm for http.client to turn off."""

    def setsockopt(self, level, option, *args):
        if (level, option) != (socket.IPPROTO_TCP, socket.TCP_NODELAY):
            super().setsockopt(level, option, *args)


class HTTPSFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.directory = Path(tmp.name).resolve()
        cls.gitlab = issue(cls.directory, "gitlab", "ci.example.invalid")
        cls.registry = issue(cls.directory, "registry", "registry.example.invalid")
        cls.env = ENV | dict(CI_SERVER_TLS_CA_FILE=str(cls.gitlab), QA_REGISTRY_CA_FILE=str(cls.registry))

    @contextlib.contextmanager
    def endpoints(self, *responses):
        received = []
        pending = iter(responses)
        futures = []

        def serve(server, ca, body):
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.load_cert_chain(ca.parent / "server.pem", ca.parent / "server.key")
            with (
                server,
                contextlib.suppress(ssl.SSLError),
                context.wrap_socket(server, server_side=True) as tls,
            ):
                request = b""
                while b"\r\n\r\n" not in request:
                    chunk = tls.recv(4096)
                    if not chunk:
                        return
                    request += chunk
                received.append(request)
                tls.sendall(f"HTTP/1.1 200 OK\r\nContent-Length: {len(body)}\r\n\r\n".encode() + body)

        def connect(*args, **kwargs):
            ca, body = next(pending)
            client, server = socket.socketpair()
            client = LocalStream(fileno=client.detach())
            client.settimeout(5)
            server.settimeout(5)
            futures.append(pool.submit(serve, server, ca, body))
            return client

        # Replace only the network dial. The HTTPS client performs the real TLS handshake and name check.
        with ThreadPoolExecutor(1) as pool, patch.object(socket, "create_connection", connect):
            yield received
            for future in futures:
                future.result(timeout=6)

    def test_distinct_authorities_and_warm_digest(self):
        record = json.dumps(dict(key="current", project="77", digest=DIGEST)).encode()
        with self.endpoints((self.gitlab, record), (self.gitlab, TOKEN[1]), (self.registry, MANIFEST)) as got:
            self.assertEqual(image.resolve(self.env, "current"), DIGEST)
        self.assertEqual(len(got), 3)
        self.assertIn(b"JOB-TOKEN:", got[0])
        self.assertIn(b"Authorization: Basic ", got[1])
        self.assertIn(b"Authorization: Bearer ", got[2])
        self.assertNotIn(b"JOB-TOKEN:", got[2])

    def test_shared_runner_bundle_and_access_token_response(self):
        bundle = self.directory / "chain.pem"
        bundle.write_bytes(self.gitlab.read_bytes() + b"\n" + self.registry.read_bytes())
        env = ENV | dict(CI_SERVER_TLS_CA_FILE=str(bundle))
        with self.endpoints((self.gitlab, b'{"access_token":"fixture-token"}'), (self.registry, MANIFEST)):
            self.assertTrue(image.manifest(env, DIGEST))

    def test_token_service_does_not_accept_registry_only_trust(self):
        env = ENV | dict(QA_REGISTRY_CA_FILE=str(self.gitlab))
        with (
            self.endpoints((self.gitlab, TOKEN[1])) as got,
            self.assertRaisesRegex(image.Unavailable, "registry token endpoint: TLS untrusted issuer"),
        ):
            image.manifest(env, DIGEST)
        self.assertFalse(got)

    def test_system_roots_preserved_and_registry_ca_scoped(self):
        default = set(ssl.create_default_context().get_ca_certs(binary_form=True))
        shared = set(image.tls_context(self.env).get_ca_certs(binary_form=True))
        extended = set(image.tls_context(self.env, registry=True).get_ca_certs(binary_form=True))
        self.assertTrue(default < shared < extended)
        with self.endpoints((self.gitlab, b"")) as got, self.assertRaisesRegex(image.Unavailable, "issuer"):
            image.approval(ENV | dict(QA_REGISTRY_CA_FILE=str(self.gitlab)), "key")
        self.assertFalse(got)

    def test_hostname_mismatch_sends_no_credential(self):
        with self.endpoints((self.gitlab, b"")) as got, self.assertRaisesRegex(image.Unavailable, "hostname"):
            image.approval(self.env | dict(CI_API_V4_URL="https://other.example.invalid"), "key")
        self.assertFalse(got)

    def test_missing_registry_ca_fails_publisher_and_readers_bootstrap(self):
        record = json.dumps(dict(key="current", project="77", digest=DIGEST)).encode()
        env = ENV | dict(CI_SERVER_TLS_CA_FILE=str(self.gitlab))
        responses = [(self.gitlab, record), (self.gitlab, TOKEN[1]), (self.registry, MANIFEST)]
        with self.endpoints(*responses), self.assertRaisesRegex(image.Unavailable, "registry manifest: TLS"):
            image.resolve(env, "current")
        with self.endpoints(*responses), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(image.resolve(env | dict(CI_COMMIT_BRANCH="feature"), "current"), "bootstrap")
        self.assertIn("issuer", output.getvalue())
        self.assertNotIn("fixture", output.getvalue())
        self.assertNotIn(str(self.directory), output.getvalue())

    def test_invalid_files_refused_even_before_refresh(self):
        link = self.directory / "link"
        link.symlink_to(self.gitlab)
        for path in (
            link,
            self.directory,
            self.directory / "absent",
            self.gitlab.parent / "ca.key",
            "ca.pem",
        ):
            env = self.env | dict(
                CI_PIPELINE_SOURCE="web", QA_IMAGE_ACTION="refresh", QA_REGISTRY_CA_FILE=str(path)
            )
            with self.subTest(path=path), self.assertRaisesRegex(image.Unavailable, "QA_REGISTRY_CA_FILE"):
                image.resolve(env, "current")

    def test_expired_server_rejected_before_http(self):
        ca = issue(self.directory, "expired", "ci.example.invalid", expired=True)
        with self.endpoints((ca, b"")) as got, self.assertRaisesRegex(image.Unavailable, "expired"):
            image.approval(ENV | dict(CI_SERVER_TLS_CA_FILE=str(ca)), "key")
        self.assertFalse(got)

    def test_cold_publication_verification_and_no_ca_in_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            for name in image.INPUTS:
                file = root / name
                file.parent.mkdir(exist_ok=True, parents=True)
                file.write_text("FROM fixture\n")
            before = Path.cwd()
            self.addCleanup(os.chdir, before)
            os.chdir(root)
            with contextlib.redirect_stdout(io.StringIO()) as log:
                image.main("resolve", self.env | dict(CI_PIPELINE_SOURCE="web", QA_IMAGE_ACTION="refresh"))
                Path("qa-digest.txt").write_text(DIGEST)
                with self.endpoints((self.gitlab, TOKEN[1]), (self.registry, MANIFEST)):
                    image.main("select", self.env)
            for data in [log.getvalue(), *(p.read_text() for p in root.glob("qa-*"))]:
                for marker in (str(self.directory), "BEGIN CERTIFICATE", "fixture-secret", "fixture-token"):
                    self.assertNotIn(marker, data)
            self.assertIn(DIGEST, Path("qa-child.yml").read_text())
            os.chdir(before)

    def test_expiry_and_verification_diagnostics(self):
        for code, expected in ((9, "not yet valid"), (10, "expired"), (64, "mismatch"), (99, "verification")):
            error = ssl.SSLCertVerificationError()
            error.verify_code = code
            self.assertIn(expected, image.certificate_error(error))

    def test_builder_scopes_bundle_excludes_sources_and_redacts_failure(self):
        # Use a private stand-in for the pinned container's /kaniko directory and executor.
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            folder = base / "builder"
            certs = folder / "ssl/certs"
            certs.mkdir(parents=True)
            (certs / "ca-certificates.crt").write_text("public-roots\n")
            executor = folder / "executor"
            executor.write_text("""#!/bin/sh
set -eu
test -z "${CI_REGISTRY_PASSWORD+x}${CI_JOB_TOKEN+x}${CI_SERVER_TLS_CA_FILE+x}${QA_REGISTRY_CA_FILE+x}"
test -s "$DOCKER_CONFIG/config.json"
while [ "$#" -gt 0 ]; do
    case "$1" in
        --ignore-path) echo "$2" >> ignored ;;
        --registry-certificate) /bin/cat "${2#*=}" > observed ;;
        --context) test -f "$2/tools/requirements.lock" && test ! -e "$2/registry.pem" ;;
    esac
    shift 2
done
echo 'x509: certificate signed by unknown authority fixture-secret'
exit 1
""")
            executor.chmod(0o700)
            project = base / "project"
            (project / "tools").mkdir(parents=True)
            for name in ("Dockerfile.qa", "Dockerfile.qa.dockerignore", "tools/requirements.lock"):
                (project / name).write_bytes((root / name).read_bytes())
            (project / "qa-plan.txt").write_text("a" * 64 + " amd64 build\n")
            script = (root / "tools/build-qa.sh").read_text()
            script = script.replace("/kaniko", str(folder)).replace("$(uname -m)", "x86_64")
            env = self.env | dict(
                CI_PROJECT_DIR=str(project), CI_JOB_ID="1", CI_PIPELINE_ID="2", PATH=os.defpath
            )

            def run():
                return subprocess.run(
                    ["/bin/sh", "-s"],
                    input=script,
                    env=env,
                    text=True,
                    capture_output=True,
                    cwd=project,
                    timeout=10,
                )

            result = run()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("untrusted issuer", result.stdout)
            self.assertNotIn("fixture-secret", result.stdout + result.stderr)
            self.assertNotIn("BEGIN CERTIFICATE", result.stdout + result.stderr)
            ignored = (project / "ignored").read_text().splitlines()
            bundle = (project / "observed").read_text()
            self.assertIn("public-roots", bundle)
            for ca in (self.gitlab, self.registry):
                self.assertIn(str(ca), ignored)
                self.assertIn(ca.read_text(), bundle)
            self.assertIn(str(folder), ignored)
            self.assertIn(str(project) + ".tmp", ignored)
            self.assertFalse(list(folder.glob("qa.*")))
            # A successful Dockerfile OpenSSL check must not mask a later expired job token.
            executor.write_text(
                "#!/bin/sh\necho 'OpenSSL 3'\necho 'denied: token expired fixture-secret'\nexit 1\n"
            )
            denied = run()
            self.assertNotEqual(denied.returncode, 0)
            self.assertIn("authentication or authorization denied", denied.stdout)
            self.assertNotIn("fixture-secret", denied.stdout + denied.stderr)
            env["QA_REGISTRY_CA_FILE"] = str(project / "Dockerfile.qa")
            self.assertIn("outside the checkout", run().stdout)
            self.assertFalse(list(folder.glob("qa.*")))
