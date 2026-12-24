# Automated QA image lifecycle

GitLab is authoritative. GitHub Actions uses the same offline `make qa` with
independent provisioning, read-only repository token access and no
persisted checkout credentials. Its checkout is writable. Branch pushes
and pull requests can each trigger Actions. The table below covers GitLab.
Neither workflow needs inference. GitLab uses a Python 3.12 base and
GitHub uses Ubuntu 24.04's system Python. Neither exercises Python 3.10.
Run the [minimum-version checks](release.md#candidate-checklist) separately on Linux.

## Ordinary pushes

[GitLab CI](../.gitlab-ci.yml) pins a reviewed Linux AMD64 registry digest
literally. [Runner expands the registry path](https://docs.gitlab.com/ci/variables/where_variables_can_be_used/)
and Docker pulls by digest before scripts run. No tag, pipeline variable or
prior job supplies the digest. The job recomputes the build key before using
`/opt/qh-tools`. It fetches full history for whitespace checks.

[Change rules](https://docs.gitlab.com/ci/yaml/#ruleschangescompare_to)
compare the five image inputs with the approved source commit, even for
new branches. Keep that commit reachable. Review the base digest, provisioning
in the Dockerfile, ignore file, dependency lock, builder job and script.
[Workflow rules](https://docs.gitlab.com/ci/yaml/workflow/) prefer a merge
request pipeline to a duplicate feature branch push. When the default branch
itself opens a same-project MR, retain its push pipeline and suppress the MR
pipeline to preserve maintenance eligibility. Superseded interruptible
QA may be canceled. Publication remains serialized and non-interruptible.

| Event | Pipelines | Jobs including bridges |
| --- | --- | --- |
| Compatible branch, protected default or same-project MR | 1 | 1 direct QA |
| Duplicate feature push with an open MR, or tag | 0 | 0 additional |
| Fork MR, changed untrusted inputs or explicit bootstrap | 1 | 1 bootstrap QA |
| Protected default with changed inputs or authorized refresh | 2 | 4 parent jobs including bridge, 1 child QA |
| Build or verification failure | 1 | Stops before child QA |

Fork MRs use the public base. For separate mirrors without the approved
repository or history, use bootstrap. Validate unusual fork and merged-result
comparisons on the host. A direct job cannot recover from a failed pull
in its script. Use the recovery procedure below.

## Maintenance and approval

1. On a protected default branch push, web run or schedule with changed inputs,
   [the resolver](../tools/image.py) looks for matching project, key and digest
   evidence from the last successful default pipeline's `select-qa` job via the
   [artifact API](https://docs.gitlab.com/api/job_artifacts/#download-a-single-artifact-file-by-reference-name).
   Normal direct QA needs no API call or artifact. Missing approval (404) requests
   a build, as does a valid record for another project or input key.
   The record requires exactly three unique string fields, a decimal
   positive `project`, a 64-character lowercase hexadecimal `key` and
   a `digest` with `sha256:` followed by 64 lowercase hex characters.
   A null digest or malformed stale record stops resolution. Bootstrap
   runs directly, outside the protected maintenance resolver and selector.
   For a known digest, a registry 404 must contain only a nonempty
   `errors` array. Each entry needs a `code` of `NAME_UNKNOWN` or
   `MANIFEST_UNKNOWN` and may include a string `message` and JSON `detail`.
   Duplicate fields at any depth invalidate the response.
   Permission, TLS, network, malformed evidence
   and digest errors stop trusted publication.
2. The [serialized publisher](../.gitlab/qa-builder.yml) uses only the
   allowlisted context. Kaniko verifies installed tools before pushing a
   candidate with a unique key, pipeline and job tag. Concurrent cold runs
   can produce separate candidates. Matching approval skips the build.
3. The selector checks manifest bytes against the digest and generates a
   [child pipeline](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/#dynamic-child-pipelines)
   with a literal immutable reference and the parent comparison SHA. The
   parent mirrors child success. Failed or canceled runs cannot approve an
   image. Discard their artifacts.
4. After **both pipelines succeed**, verify the protected source commit,
   `qa-image.json`, registry digest and QA log. Download `qa-pin.patch` from
   that same selector into a private directory outside the checkout. Review
   the three lines for commit, digest and key. Apply on matching reviewed
   source and submit through normal review.

```sh
git apply --check /private/path/qa-pin.patch
git apply /private/path/qa-pin.patch
git diff -- .gitlab-ci.yml
make qa
```

The pipeline has no source write authority. Automatic publication and
candidate testing need no manual image build. Promotion of a new digest
requires a reviewed source change. Until promotion, divergent inputs stay
on maintenance or bootstrap. A refresh with identical inputs leaves the old
pin active until promotion. Keep both images reachable. If the patch no
longer applies or inputs changed again, review the latest successful run
for the desired key. Never apply a stale patch or promote an untrusted job.

## Required trust boundary

Protect the default branch and reserve the tag name matching that branch
so an unrelated ref cannot supply its approval artifact. Permit only reviewed
changes to the CI definition, builder, lock and provisioning. Restrict pipeline
variable overrides and keep debug tracing disabled. Do not run untrusted
pipeline code under a publisher's identity.

Before enabling publication, protect the exact project container repository
`<namespace>/<project>/qa` in **Settings → Packages and registries → Container
registry**. Set minimum push and delete access to Maintainer or higher, restrict
that role to trusted publishers, and use a qualifying identity for default branch
pushes and schedules. This is a one-time server-side prerequisite. A GitLab
[job token](https://docs.gitlab.com/ci/jobs/ci_job_token/) inherits the triggering
user's access. A branch can change its YAML and receives its own registry
credentials. [Repository protection](https://docs.gitlab.com/user/packages/container_registry/container_repository_protection_rules/)
is role-based. It cannot restrict a Maintainer token to one ref. If privileged
users must run untrusted pipelines, enforce separate publisher isolation or
an externally enforced CI policy before relying on publication controls.
No YAML-only rule can prohibit all such uploads. The digest approval check
limits consumption independently of tag write permission.

The project needs the built-in registry, HTTPS with trusted certificates,
same-project JOB-TOKEN downloads of the raw artifact, GitLab supporting
`trigger:strategy: mirror` (18.2+), and native Docker runners on one architecture
per pipeline. Allow the `always` pull policy. Keep the latest successful artifacts. The API must serve the small
file directly. Credentials are never forwarded to redirect destinations.
The configured GitLab token endpoint is `$CI_SERVER_URL/jwt/auth`. Ensure the
runner can pull the project image and the public builder and Python base.
Use native AMD64 for the reviewed pin and maintenance. Local ARM64 has a
different key. Do not transfer a local digest to CI.

The pinned [Kaniko debug builder](https://docs.gitlab.com/ci/docker/using_kaniko/)
runs without a Docker daemon, host socket or privileged mode. The local
[rootless BuildKit probe](https://docs.gitlab.com/ci/docker/using_buildkit/#buildkit-rootless)
failed creating a namespace with Docker's default security settings. The builder
uses a temporary private Docker authentication file under its excluded directory,
a sanitized environment and no project build arguments. Never add credentials
to the Dockerfile. Runner jobs must be ephemeral and isolated.

### Internal TLS trust and troubleshooting

Each process that opens a connection needs its own trust configuration.
Keep the public roots. Use CA certificates from a trusted administrator,
serve all required intermediates and match the URL hostname or IP to a
certificate subject alternative name. Never commit CA files or private keys,
copy them into a build context or disable verification.

1. **Runner and helper**. Configure the
   [Runner TLS CA file](https://docs.gitlab.com/runner/configuration/tls-self-signed/)
   with `tls-ca-file` on the Runner host when GitLab uses private trust.
   Ensure checkout and artifact transfer work. If provided, Runner exposes
   [CI_SERVER_TLS_CA_FILE](https://docs.gitlab.com/ci/variables/predefined_variables/)
   inside each job. Successful checkout alone does not establish trust for Python.
2. **Resolver and selector**. Both jobs add that file to Python's default roots
   for the approval API, `$CI_SERVER_URL/jwt/auth` and registry manifest requests.
   For a separate registry issuer, set a protected GitLab CI/CD **File** variable
   named `QA_REGISTRY_CA_FILE`. Enter the PEM CA bundle as its value. GitLab
   supplies a temporary path at runtime. Python adds this second bundle only
   for the registry. Each file must be a readable regular file at an absolute
   path outside the checkout, without symlinks, at most 1 MiB, containing
   only PEM certificate blocks. Never provide client keys or credentials.
3. **Kaniko**. The publisher combines its public roots and supplied CAs in a
   temporary registry-specific bundle for the registry and its auth exchange.
   The bundle, Docker authentication and raw builder output remain outside
   the allowlisted build context. Snapshot exclusions cover the private work
   directory and original CA paths. Cleanup removes temporary copies.
4. **Docker executor**. The daemon pulls the QA image before scripts run.
   Install the trusted issuer on the daemon host using
   [Docker registry certificates](https://docs.docker.com/engine/security/certificates/)
   at `/etc/docker/certs.d/<registry-host[:port]>/ca.crt`. Match the authority
   in the pull reference exactly, omitting the port when absent. Allow trust
   for the token service too. A job variable cannot repair a daemon pull.

Check the protected maintenance job and configured root names first.
Bootstrap runs directly and never calls the resolver.
A failed direct pull stops the job. Use the explicit bootstrap procedure
below. Trusted publication fails on transport, trust or access errors.
Check the failing job and service before changing any settings.

| Diagnostic | Check |
| --- | --- |
| Unknown issuer or incomplete chain | CA delivery to that process and intermediates served by the endpoint |
| Expired or not yet valid | Certificate validity and clocks |
| Name or IP mismatch | URL and subject alternative names |
| TLS negotiation | Protocols, cipher compatibility and proxy termination |
| Network failure | DNS, routing, proxy, firewall and timeouts |
| HTTP 401 or 403 | Job token permissions, repository protection and authorization header forwarding |

Use the job and failure category for triage. Keep tracing off and avoid
printing environment variables, file contents, raw registry responses or tokens.
The builder classifies failures from private output on a best-effort basis.

## Refresh, rollback and diagnostics

- Run a web pipeline on the protected default branch with
  `QA_IMAGE_ACTION=refresh` to force a fresh candidate. For regular security
  updates, schedule that same variable and branch with a trusted schedule owner.
  Review and update pinned base, builder and wheel versions in source.
  A refresh alone cannot change those pins.
- If an image is missing or inaccessible, use a web pipeline with
  `QA_IMAGE_ACTION=bootstrap` to provision from the public pinned base.
  The bootstrap has no publisher. For a deleted digest run protected
  `refresh` and review its replacement patch. For access or TLS errors
  restore access before retrying. A digest mismatch requires investigation.
- To roll back, revert the pin together with its matching build inputs
  through review. Check retention before reverting. If the previous digest
  is gone, refresh the reviewed inputs and promote the new digest.
- Compare startup, pulls, checkout, resolver, build, child creation, provisioning,
  static checks, tests, coverage and cleanup separately. Compare cold and warm
  pulls on the same architecture. Inspect concurrent jobs, storage latency,
  disk and inode capacity and Docker layers read-only with the operator. Avoid
  attributing unexplained gaps to CPU, network or storage without measurements.
