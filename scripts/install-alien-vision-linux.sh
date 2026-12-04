#!/usr/bin/env bash
# First-time ALIEN VISION installation on a Linux host using Docker Compose v2.
set -euo pipefail
umask 077

readonly APP_VERSION='0.1.65'
readonly SOURCE_COMMIT='ee4f76198ac2831dd435f5860d63849cd468f0bd'
readonly SOURCE_URL='https://github.com/DanBar1971/alien-vision.git'
readonly PROJECT='alien-vision-linux'
directory="$HOME/alien-vision"
port=8971
prepare_only=false

usage() {
    cat <<'HELP'
Usage: bash install-alien-vision-linux.sh [OPTIONS]

Prepare and start a fresh, isolated ALIEN VISION instance on Linux.

  --directory PATH   New installation directory (default: ~/alien-vision)
  --port PORT        Loopback HTTPS port, 1024-65535 (default: 8971)
  --prepare-only     Fetch source and generate files, without using Docker
  --help             Show this help and exit

Requires native AMD64 or ARM64 Linux, Git, and (except in prepare-only mode)
a working Docker Engine and Docker Compose v2. Never run on Home Assistant OS.
HELP
}

die() { printf 'ALIEN VISION: %s\n' "$*" >&2; exit 1; }

while (( $# )); do
    case "$1" in
        --directory)
            (( $# >= 2 )) && [[ -n "$2" && "$2" != --* ]] || die 'Missing path after --directory.'
            directory=$2; shift 2 ;;
        --port)
            (( $# >= 2 )) && [[ "$2" =~ ^[0-9]{1,5}$ ]] || die 'Provide a port between 1024 and 65535.'
            port=$((10#$2))
            (( port >= 1024 && port <= 65535 )) || die 'Provide a port between 1024 and 65535.'
            shift 2 ;;
        --prepare-only) prepare_only=true; shift ;;
        -h|--help) usage; exit 0 ;;
        *) die "Unknown option: $1. See --help." ;;
    esac
done

[[ $(uname -s) == Linux ]] || die 'This installer requires Linux.'
if [[ -f /etc/os-release ]] && grep -Eq '^ID="?hassos"?$' /etc/os-release; then
    die 'Use the Home Assistant app installer on HAOS.'
fi
case "$(uname -m)" in
    x86_64|amd64) arch=amd64 ;;
    aarch64|arm64) arch=aarch64 ;;
    *) die 'Only x86_64 (AMD64) and aarch64 (ARM64) are supported.' ;;
esac
command -v git >/dev/null || die 'Install Git first.'
[[ $directory != *$'\n'* && $directory != *$'\r'* ]] || die 'Use a directory path without line breaks.'
[[ $directory == /* ]] || directory="$PWD/$directory"
while [[ $directory != / && $directory == */ ]]; do directory=${directory%/}; done
[[ ! -e $directory && ! -L $directory ]] || die 'Installation directory already exists. This script never overwrites it.'
parent="$(dirname -- "$directory")"
[[ -d $parent ]] || die 'Parent directory does not exist. Create it first.'

if ! "$prepare_only"; then
    command -v docker >/dev/null || die 'Install Docker Engine and Compose v2 first.'
    docker compose version >/dev/null || die 'Docker Compose v2 is unavailable.'
    # Bind mounts refer to the daemon host; do not silently target a remote PC.
    if [[ -n ${DOCKER_CONTEXT:-} || -z ${DOCKER_HOST:-} ]]; then
        context="$(docker context show)" || die 'Could not identify the Docker context.'
        endpoint="$(docker context inspect --format '{{.Endpoints.docker.Host}}' "$context")" ||
            die 'Could not identify the Docker endpoint.'
    else
        endpoint=$DOCKER_HOST
    fi
    [[ $endpoint == unix:///* ]] || die 'Use a local Docker Engine via a Unix socket, not a remote Docker context.'
    docker info >/dev/null || die 'Docker Engine is unavailable to this user.'
    existing="$(docker ps -aq --filter "label=com.docker.compose.project=$PROJECT")" ||
        die 'Could not check existing Docker containers.'
    [[ -z $existing ]] || die "A $PROJECT Compose instance already exists. This script will not replace it."
    existing="$(docker network ls -q --filter "label=com.docker.compose.project=$PROJECT")" ||
        die 'Could not check existing Docker networks.'
    [[ -z $existing ]] || die "A $PROJECT Compose network already exists. This script will not reuse it."
fi

mkdir -m 700 -- "$directory" || die 'Could not create a new installation directory.'
ready=false
on_exit() {
    local rc=$?
    if (( rc != 0 )) && ! "$ready"; then
        printf 'Preparation did not finish. The new directory was left in place for inspection: %s\n' "$directory" >&2
    fi
}
trap on_exit EXIT

printf 'Preparing ALIEN VISION %s from %s\n' "$APP_VERSION" "$SOURCE_COMMIT"
git init -q "$directory/source"
git -C "$directory/source" remote add origin "$SOURCE_URL"
GIT_TERMINAL_PROMPT=0 git -C "$directory/source" fetch --no-tags --depth=1 origin "$SOURCE_COMMIT"
[[ "$(git -C "$directory/source" rev-parse FETCH_HEAD)" == "$SOURCE_COMMIT" ]] || die 'Source commit did not match.'
git -C "$directory/source" -c advice.detachedHead=false checkout -q --detach FETCH_HEAD
grep -Fxq "version: \"$APP_VERSION\"" "$directory/source/alien_vision/config.yaml" ||
    die 'Source package version did not match the installer.'
[[ -f $directory/source/alien_vision/Dockerfile && -f $directory/source/alien_vision/av-entrypoint.sh ]] ||
    die 'Source package lacks the expected build files.'

mkdir -m 700 -- "$directory/config" "$directory/media"
: > "$directory/.alien-vision.env"
cat > "$directory/compose.yaml" <<COMPOSE
name: $PROJECT
services:
  alien-vision:
    image: alien-vision-local:$APP_VERSION
    build:
      context: ./source/alien_vision
      args:
        BUILD_ARCH: "$arch"
        BUILD_VERSION: "$APP_VERSION"
    restart: "no"
    stop_grace_period: 30s
    shm_size: "256m"
    ports:
      - "127.0.0.1:$port:8971/tcp"
    volumes:
      - type: bind
        source: ./config
        target: /config
        bind:
          create_host_path: false
      - type: bind
        source: ./media
        target: /av_media
        bind:
          create_host_path: false
      - type: tmpfs
        target: /tmp/cache
        tmpfs:
          size: 536870912
COMPOSE
ready=true

if ! "$prepare_only"; then
    compose=(docker compose --project-directory "$directory" --env-file "$directory/.alien-vision.env"
        --file "$directory/compose.yaml" --project-name "$PROJECT")
    if ! "${compose[@]}" config -q || ! "${compose[@]}" build || ! "${compose[@]}" up -d --no-build --wait --wait-timeout 180; then
        printf 'Build or startup failed. Files were preserved in %s.\n' "$directory" >&2
        printf 'See the Linux installation guide before trying again. No existing instance was replaced.\n' >&2
        exit 1
    fi
    "${compose[@]}" ps
    printf '\nContainer started. Open https://127.0.0.1:%s/ on this PC.\n' "$port"
    printf 'The built-in admin password is printed by the application on first boot. Read the logs privately.\n'
else
    printf 'Preparation complete; no Docker commands were run.\n'
fi
printf 'Installation directory: %s\n' "$directory"
printf 'See docs/installation/linux.md for first login, verification, and rollback.\n'
