#!/usr/bin/env bash
# Tests the installer entry point using fake Git and Docker executables.
set -euo pipefail

root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
installer="$root/scripts/install-alien-vision-linux.sh"
tmp="$(mktemp -d)"
trap 'rm -rf -- "$tmp"' EXIT
mkdir "$tmp/bin"
export PATH="$tmp/bin:$PATH"
export TRACE="$tmp/trace"
export FAKE_OS=Linux FAKE_ARCH=x86_64 FAKE_SHA=ee4f76198ac2831dd435f5860d63849cd468f0bd
unset DOCKER_CONTEXT DOCKER_HOST
export FAKE_CONTAINER='' FAKE_NETWORK='' FAKE_BUILD_FAIL=no

cat > "$tmp/bin/uname" <<'STUB'
#!/usr/bin/env bash
case "$1" in -s) echo "$FAKE_OS";; -m) echo "$FAKE_ARCH";; *) exit 98;; esac
STUB
cat > "$tmp/bin/git" <<'STUB'
#!/usr/bin/env bash
set -euo pipefail
printf 'git %s\n' "$*" >> "$TRACE"
if [[ $1 == init ]]; then mkdir "$3"; exit; fi
if [[ $1 == -C && $3 == rev-parse ]]; then printf '%s\n' "$FAKE_SHA"; exit; fi
if [[ $1 == -C && $3 == -c && $5 == checkout ]]; then
    mkdir "$2/alien_vision"
    printf 'version: "0.1.65"\n' > "$2/alien_vision/config.yaml"
    printf 'FROM scratch\n' > "$2/alien_vision/Dockerfile"
    : > "$2/alien_vision/av-entrypoint.sh"
    exit
fi
[[ $1 == -C && ( $3 == remote || $3 == fetch ) ]]
STUB
cat > "$tmp/bin/docker" <<'STUB'
#!/usr/bin/env bash
set -euo pipefail
printf 'docker %s\n' "$*" >> "$TRACE"
case "$1" in
    info) exit 0 ;;
    context)
        if [[ $2 == show ]]; then echo default; exit 0; fi
        if [[ $2 == inspect ]]; then echo unix:///var/run/docker.sock; exit 0; fi
        exit 99 ;;
    ps) printf '%s' "$FAKE_CONTAINER"; exit 0 ;;
    network) printf '%s' "$FAKE_NETWORK"; exit 0 ;;
    compose)
        if [[ $2 == version ]]; then exit 0; fi
        if [[ " $* " == *' build '* && $FAKE_BUILD_FAIL == yes ]]; then exit 1; fi
        exit 0 ;;
esac
exit 99
STUB
chmod +x "$tmp/bin/"*

fail() { printf 'FAIL: %s\n' "$*" >&2; exit 1; }
expect_failure() {
    local phrase=$1; shift
    if bash "$installer" "$@" > "$tmp/result" 2>&1; then fail "Expected rejection: $phrase"; fi
    grep -Fq "$phrase" "$tmp/result" || { cat "$tmp/result" >&2; fail "Missing error: $phrase"; }
}

bash "$installer" --help | grep -q -- '--prepare-only'
[[ ! -e $TRACE ]] || fail 'Help performed an external operation'
expect_failure 'Provide a port' --port 0
expect_failure 'Provide a port' --port 65536
expect_failure 'Provide a port' --port '97;id'
expect_failure 'Missing path' --directory
expect_failure 'Unknown option' --foobar
[[ ! -e $TRACE ]] || fail 'Invalid input performed an external operation'

export FAKE_OS=Darwin
expect_failure 'requires Linux' --directory "$tmp/nonlinux"
export FAKE_OS=Linux FAKE_ARCH=armv7l
expect_failure 'Only x86_64' --directory "$tmp/armv7"
export FAKE_ARCH=x86_64
mkdir "$tmp/existing"
echo untouched > "$tmp/existing/camera-config"
expect_failure 'never overwrites' --directory "$tmp/existing"
[[ $(cat "$tmp/existing/camera-config") == untouched ]] || fail 'Existing data changed'
ln -s "$tmp/absent" "$tmp/link"
expect_failure 'never overwrites' --directory "$tmp/link"
[[ -L $tmp/link ]] || fail 'Existing symlink changed'
expect_failure 'Parent directory' --directory "$tmp/not-created/child"

bash "$installer" --prepare-only --directory "$tmp/path with spaces" --port 19000 > "$tmp/result"
project="$tmp/path with spaces"
grep -Fq 'no Docker commands' "$tmp/result" || fail 'Dry preparation did not report Docker was skipped'
! grep -q '^docker' "$TRACE" || fail 'Prepare-only invoked Docker'
grep -Fq "fetch --no-tags --depth=1 origin $FAKE_SHA" "$TRACE" || fail 'Source was not pinned'
[[ -d $project/config && -d $project/media && -f $project/.alien-vision.env ]] || fail 'Missing isolated storage'
[[ $(stat -c '%a' "$project") == 700 ]] || fail 'Installation directory is not private'
grep -Fq 'BUILD_ARCH: "amd64"' "$project/compose.yaml" || fail 'Incorrect AMD64 build argument'
grep -Fq 'BUILD_VERSION: "0.1.65"' "$project/compose.yaml" || fail 'Incorrect build version'
grep -Fq 'restart: "no"' "$project/compose.yaml" || fail 'Autostart unexpectedly enabled'
grep -Fq '"127.0.0.1:19000:8971/tcp"' "$project/compose.yaml" || fail 'Incorrect HTTPS port'
grep -Fq 'target: /av_media' "$project/compose.yaml" || fail 'Missing ALIEN VISION mount'
! grep -Eq '5000|privileged|SUPERVISOR_TOKEN|/media/frigate|/dev/bus/usb|/dev/dri|network_mode' "$project/compose.yaml" ||
    fail 'Unexpected HA, Frigate, or unsafe settings'

export FAKE_ARCH=aarch64
bash "$installer" --prepare-only --directory "$tmp/arm64" > "$tmp/result"
grep -Fq 'BUILD_ARCH: "aarch64"' "$tmp/arm64/compose.yaml" || fail 'Incorrect ARM64 build argument'
export FAKE_ARCH=x86_64

real_sha=$FAKE_SHA
export FAKE_SHA=wrong
expect_failure 'Source commit did not match' --prepare-only --directory "$tmp/untrusted"
[[ ! -e $tmp/untrusted/compose.yaml ]] || fail 'Generated runnable project from wrong source'
export FAKE_SHA=$real_sha

export FAKE_CONTAINER=running
expect_failure 'already exists' --directory "$tmp/conflict"
[[ ! -e $tmp/conflict ]] || fail 'Created files despite existing project'
export FAKE_CONTAINER='' FAKE_NETWORK=existing
expect_failure 'will not reuse' --directory "$tmp/conflicting-network"
[[ ! -e $tmp/conflicting-network ]] || fail 'Created files despite existing network'
export FAKE_NETWORK=''

DOCKER_HOST=ssh://not-a-local-host expect_failure 'not a remote Docker context' --directory "$tmp/remote"
[[ ! -e $tmp/remote ]] || fail 'Created files despite remote Docker endpoint'

: > "$TRACE"
bash "$installer" --directory "$tmp/full install" > "$tmp/result"
grep -Fq 'config -q' "$TRACE" || fail 'Compose configuration was not checked'
grep -Fq 'alien-vision-linux build' "$TRACE" || fail 'Build was not run'
grep -Fq 'up -d --no-build --wait --wait-timeout 180' "$TRACE" || fail 'Expected build then wait for startup'
grep -Fq 'https://127.0.0.1:8971/' "$tmp/result" || fail 'Incorrect login URL'

: > "$TRACE"
export FAKE_BUILD_FAIL=yes
expect_failure 'Build or startup failed' --directory "$tmp/failed build"
[[ -f $tmp/failed\ build/compose.yaml ]] || fail 'Failed install removed its files'
! grep -Fq 'up -d' "$TRACE" || fail 'A failed build still tried to start'
printf 'PASS: installer argument handling, isolation, source pin, Compose workflow, and failure cases.\n'
