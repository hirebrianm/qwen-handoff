# Offline CI

GitLab branch pushes without an open merge request, merge requests and
manual jobs use a 30-minute cold-runner budget. GitHub independently
tests pushes, pull requests and manual requests with read-only checkout,
no persisted credentials and cancellation of superseded runs. Both
fetch full history and invoke `make qa`. No inference, deployment, cache
upload or private runner access is needed on GitHub.

## Linux QA image version 1

The default GitLab `QA_IMAGE` is a pinned public Python image. The matching
bootstrap installs Git, Make, ripgrep, timezone data and the locked wheels
in a disposable environment. The prebuilt variant must already contain
`/opt/qh-tools`. A missing tool or version mismatch fails the job.
The [image definition](../Dockerfile.qa) uses the same pinned base and
[lock](../tools/requirements.lock). Its dedicated ignore file limits
build inputs. No checkout or Go installation belongs in the image.
Debian package updates can vary between rebuilds. Deploy by image digest.

Build from a reviewed clean commit for the runner architecture, then test
without credentials or network. Use a tag under the project's GitLab
Container Registry. Set CI_REGISTRY_IMAGE from the project's registry page.

```sh
image="${CI_REGISTRY_IMAGE:?}/qa:v1-$(git rev-parse --short=12 HEAD)"
docker build --pull -f Dockerfile.qa -t "$image" .
git archive HEAD | docker run --rm --network none -i -e CI=true "$image" sh -ec '
  mkdir /src
  cd /src
  tar --no-same-owner -xf -
  git init -qb main
  git add .
  git -c user.name=Fixture -c user.email=fixture@example.invalid commit -qm fixture
  make qa
  test -z "$(git status --porcelain --ignored)"
'
```

## Separately authorized publication

After image and registry access approval, use the project's approved
registry login procedure. Publish only the tested image. Verify the
published manifest and the runner's platform.

```sh
docker push "$image"
docker buildx imagetools inspect "$image"
```

Copy the reported registry digest. Set the GitLab project variable
`QA_IMAGE` to the expanded registry repository followed by
`/qa@sha256:<digest>`. Verify runner pull access for each authorized
pipeline type. Start a manual test on the reviewed commit with approval.
Check the log for no apt or pip setup on the warm path. Roll back by
restoring the prior digest or removing the override for bootstrap.
Rebuild when the base, package fixes, runner platform, image recipe or
lock changes. Update both bootstrap references with the pinned base.
Keep the public mirror independent of private registry settings.

## Timing and diagnostics

Record runner startup and image pulls, checkout, provisioning, static
checks, tests, coverage and cleanup separately. Use job timestamps,
individual CI test names and `make test-profile` on a comparable checkout.
For persistent delays inspect runner concurrency, read-only disk and inode
usage, Docker storage driver and layer information, host I/O wait and
other active jobs with the runner operator. Compare like architectures
and cold versus warm pulls. A timestamp gap alone cannot identify a cause.
Do not prune shared storage or alter runner controls during diagnosis.
