#!/bin/sh
# The pinned debug builder has BusyBox sh. No daemon, socket or privileged mode.
set +x
set -eu
umask 077
read -r key arch action <qa-plan.txt
if [ "$action" != build ]; then
    echo "No build requested"
    : >qa-digest.txt
    exit 0
fi
test "$CI_COMMIT_BRANCH" = "$CI_DEFAULT_BRANCH"
test "$CI_COMMIT_REF_PROTECTED" = true
case "$CI_PIPELINE_SOURCE" in push|web|schedule) ;; *) exit 1 ;; esac
case "$(uname -m):$arch" in x86_64:amd64|aarch64:arm64) ;; *) echo "Runner architecture changed"; exit 1 ;; esac
printf '%s\n' "$key" | grep -Eq '^[0-9a-f]{64}$'
# Use a fresh context outside the source tree. Never pass the checkout or job secrets as build inputs.
work=$(mktemp -d /kaniko/qa.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
mkdir -p "$work/context/tools" "$work/auth"
cp Dockerfile.qa "$work/context/Dockerfile"
cp Dockerfile.qa.dockerignore "$work/context/.dockerignore"
cp tools/requirements.lock "$work/context/tools/"
dest="$CI_REGISTRY_IMAGE/qa:v2-$arch-$key-$CI_PIPELINE_ID-$CI_JOB_ID"
auth=$(printf '%s:%s' "$CI_REGISTRY_USER" "$CI_REGISTRY_PASSWORD" | base64 | tr -d '\n')
printf '{"auths":{"%s":{"auth":"%s"}}}\n' "$CI_REGISTRY" "$auth" >"$work/auth/config.json"
unset auth CI_REGISTRY_PASSWORD CI_JOB_TOKEN
env -i PATH=/busybox:/kaniko DOCKER_CONFIG="$work/auth" HOME=/root \
    SSL_CERT_DIR=/kaniko/ssl/certs /kaniko/executor \
    --context "$work/context" --dockerfile "$work/context/Dockerfile" \
    --ignore-path "$CI_PROJECT_DIR" --destination "$dest" --digest-file "$CI_PROJECT_DIR/qa-digest.txt"
