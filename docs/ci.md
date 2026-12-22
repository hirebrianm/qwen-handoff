# Automated QA image lifecycle

GitLab branch pushes without an open merge request, merge requests and
manual pipelines run the same offline `make qa` as GitHub Actions. GitHub
provisions independently, with read-only checkout, no persisted credentials
and cancellation of superseded runs. No model access is needed.

## First run and reuse

1. [The parent pipeline](../.gitlab-ci.yml) starts `resolve-qa` on a pinned
   public Python base. [The resolver](../tools/image.py) hashes the Dockerfile
   (including its base digest and provisioning), ignore file, wheel lock,
   builder job and script, and native Linux architecture. Python product,
   tests and documentation edits do not change this key.
2. The resolver requests `qa-image.json` from the last successful default
   branch pipeline's `select-qa` job using the
   [job artifacts API](https://docs.gitlab.com/api/job_artifacts/#download-a-single-artifact-file-by-reference-name).
   Only a matching project, key and digest can be reused. It retrieves the
   registry manifest by digest over HTTPS and checks the bytes. An arbitrary
   registry tag cannot authorize execution.
3. On a protected default branch push, web run or schedule, a missing approval,
   incompatible key or explicitly missing manifest requests a build. The
   [serialized publisher](../.gitlab/qa-builder.yml) checks the native platform,
   builds only the allowlisted context and tests installed tools in the final
   image layer before pushing. Unique v2 tags include the key, pipeline and job
   IDs. Concurrent first runs can produce redundant candidates without replacing
   one another. A warm publisher exits before starting the builder or installing
   packages. No manual registry login, tag maintenance or QA_IMAGE is needed.
4. `select-qa` verifies the builder's registry digest and emits a credential-free
   [dynamic child pipeline](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/#dynamic-child-pipelines)
   with `$CI_REGISTRY_IMAGE/qa@sha256:…`. The digest is literal and
   [Runner expands the project image variable](https://docs.gitlab.com/ci/variables/where_variables_can_be_used/).
   The consuming container is selected before that job starts. The child receives
   the parent's comparison SHA, fetches full history and runs QA with a 30-minute
   timeout. The parent mirrors the child status. A failed pipeline cannot approve
   a candidate for later use.
5. Other branches and merge requests have no publishing job. A matching approved
   digest can be reused. Otherwise the child bootstraps from the pinned base
   with noninteractive apt and `make install-tools`. This covers the very first
   feature push before the registry exists. A registry 401, 403, outage, TLS
   failure or unexpected redirect is diagnosed separately. Readers fall back on
   unavailable access. Publishers fail closed. Digest mismatch or malformed
   evidence fails verification. An artifact 404 means no usable approval.
   Only registry NAME_UNKNOWN or MANIFEST_UNKNOWN on a 404 means image absence.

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
per pipeline. Keep the latest successful artifacts. The API must serve the small
file directly. Credentials are never forwarded to redirect destinations.
The configured GitLab token endpoint is `$CI_SERVER_URL/jwt/auth`. Ensure the
runner can pull the project image and the public builder and Python base.
The tested local architecture is arm64. An amd64 runner selects a different key
and builds natively without emulation. Do not transfer a local digest to CI.

The pinned [Kaniko debug builder](https://docs.gitlab.com/ci/docker/using_kaniko/)
runs without a Docker daemon, host socket or privileged mode. The local
[rootless BuildKit probe](https://docs.gitlab.com/ci/docker/using_buildkit/#buildkit-rootless)
failed creating a namespace with Docker's default security settings. The builder
uses a temporary private Docker authentication file under its excluded directory,
a sanitized environment and no project build arguments. Never add credentials
to the Dockerfile. Runner jobs must be ephemeral and isolated.

## Refresh, rollback and diagnostics

- Run a web pipeline on the protected default branch with
  `QA_IMAGE_ACTION=refresh` to force a fresh candidate. For regular security
  updates, schedule that same variable and branch with a trusted schedule owner.
  Review and update pinned base, builder and wheel versions in source.
  A refresh alone cannot change those pins.
- To bypass an unavailable service or faulty image, run a pipeline with
  `QA_IMAGE_ACTION=bootstrap`. A successful default-branch bootstrap leaves no
  digest approval, so the next ordinary trusted run rebuilds. Revert faulty
  inputs through review, then run refresh. Retain recent candidate tags for
  investigation. Registry cleanup or expired artifacts can cause a rebuild.
- Compare startup, pulls, checkout, resolver, build, child creation, provisioning,
  static checks, tests, coverage and cleanup separately. Compare cold and warm
  pulls on the same architecture. Inspect concurrent jobs, storage latency,
  disk and inode capacity and Docker layers read-only with the operator. Avoid
  attributing unexplained gaps to CPU, network or storage without measurements.
