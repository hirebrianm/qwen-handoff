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
# Runner file variables normally live in the sibling .tmp directory.
# Exclude original paths as well as the private workspace from every snapshot.
set -- --ignore-path /kaniko --ignore-path "$CI_PROJECT_DIR" --ignore-path "$CI_PROJECT_DIR.tmp"
bundle="$work/registry.pem"
for variable in CI_SERVER_TLS_CA_FILE QA_REGISTRY_CA_FILE; do
    case "$variable" in
        CI_SERVER_TLS_CA_FILE) [ "${CI_SERVER_TLS_CA_FILE+x}" ] || continue; ca=$CI_SERVER_TLS_CA_FILE ;;
        QA_REGISTRY_CA_FILE) [ "${QA_REGISTRY_CA_FILE+x}" ] || continue; ca=$QA_REGISTRY_CA_FILE ;;
    esac
    case "$ca" in
        "$CI_PROJECT_DIR"/*) echo "$variable must be outside the checkout"; exit 1 ;;
    esac
    if [ ! -f "$ca" ] || [ ! -r "$ca" ] || [ ! -s "$ca" ] ||
       [ "$(readlink -f "$ca" 2>/dev/null)" != "$ca" ] ||
       [ "$(wc -c <"$ca")" -gt 1048576 ] ||
       ! grep -q '^-----BEGIN CERTIFICATE-----' "$ca" ||
       grep -q 'PRIVATE KEY' "$ca"; then
        echo "$variable requires a readable external PEM certificate bundle"
        exit 1
    fi
    set -- "$@" --ignore-path "$ca"
    if [ ! -e "$bundle" ]; then
        cp /kaniko/ssl/certs/ca-certificates.crt "$bundle"
    fi
    printf '\n' >>"$bundle"
    cat "$ca" >>"$bundle"
done
if [ -f "$bundle" ]; then
    set -- "$@" --registry-certificate "$CI_REGISTRY=$bundle"
fi

dest="$CI_REGISTRY_IMAGE/qa:v2-$arch-$key-$CI_PIPELINE_ID-$CI_JOB_ID"
auth=$(printf '%s:%s' "$CI_REGISTRY_USER" "$CI_REGISTRY_PASSWORD" | base64 | tr -d '\n')
printf '{"auths":{"%s":{"auth":"%s"}}}\n' "$CI_REGISTRY" "$auth" >"$work/auth/config.json"
unset auth CI_REGISTRY_PASSWORD CI_JOB_TOKEN
# Never echo arbitrary registry responses, credentials or internal certificate data.
log="$work/executor.log"
echo "Building and publishing QA candidate"
if env -i PATH=/busybox:/kaniko DOCKER_CONFIG="$work/auth" HOME=/root USER=root \
    SSL_CERT_DIR=/kaniko/ssl/certs /kaniko/executor "$@" \
    --context "$work/context" --dockerfile "$work/context/Dockerfile" \
    --destination "$dest" --digest-file "$CI_PROJECT_DIR/qa-digest.txt" >"$log" 2>&1; then
    echo "Published QA candidate, awaiting digest verification"
else
    if grep -qi 'unknown authority' "$log"; then
        echo "Kaniko TLS untrusted issuer or incomplete CA chain"
    elif grep -Eqi '(x509:|certificate).*(expired|not yet valid)' "$log"; then
        echo "Kaniko TLS certificate expired or not yet valid"
    elif grep -Eqi 'certificate is valid for|subject alternative|IP SAN|legacy Common Name' "$log"; then
        echo "Kaniko TLS certificate hostname or IP mismatch"
    elif grep -Eqi 'x509:|tls:|TLS handshake|SSL certificate|SSL routines' "$log"; then
        echo "Kaniko TLS negotiation or verification failed"
    elif grep -Eqi 'unauthorized|denied|forbidden|token.*expired|401 |403 ' "$log"; then
        echo "Kaniko authentication or authorization denied"
    elif grep -Eqi 'no such host|connection refused|timeout|unreachable' "$log"; then
        echo "Kaniko network failure"
    else
        echo "Kaniko build or publication failed"
    fi
    exit 1
fi
