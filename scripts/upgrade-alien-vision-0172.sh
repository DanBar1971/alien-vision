#!/usr/bin/env bash
# Signed version-specific Linux upgrade. No OS reboot.
set -Eeuo pipefail
umask 077
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
unset DOCKER_CONTEXT DOCKER_TLS_VERIFY DOCKER_CERT_PATH
export DOCKER_HOST=unix:///var/run/docker.sock
BASE=/srv/alien-vision
ROOT="$BASE/nvr"
STAGE="$BASE/.av-update-0.1.72"
SERVICE=alien-vision.service
OLD=alien-vision-local:0.1.71
NEW=alien-vision-local:0.1.72
SOURCE=dd79d76599e76e8a3b009a40a767c7eaf19a281f
REMOTE=https://github.com/DanBar1971/alien-vision.git
CA=/etc/alien-vision/pki/ca.crt
die(){ printf 'STOP: %s\n' "$*" >&2; exit 1; }
bash -n "$0" || die "Installer syntax validation failed."
[[ $EUID -eq 0 ]] || die 'Run with sudo.'
[[ $# -eq 1 ]] || die 'Usage: upgrade-alien-vision-0172.sh prepare|apply'
mountpoint -q "$BASE" || die 'Dedicated ADATA volume not mounted.'
[[ -d "$ROOT/source" && -d "$ROOT/config" && -d "$ROOT/media" && -f "$ROOT/compose.yaml" && -f "$ROOT/compose.override.yaml" ]] || die 'Unexpected installation layout.'
[[ -f "$CA" ]] || die 'Expected local HTTPS CA is missing.'
[[ $(uname -m) == x86_64 ]] || die 'This manual package targets the Dell amd64 installation.'
exec 9>/run/lock/alien-vision-upgrade.lock
flock -n 9 || die 'Another upgrade is in progress.'
cd "$ROOT"
compose(){ docker compose --project-directory "$ROOT" -f "$ROOT/compose.yaml" -f "$ROOT/compose.override.yaml" "$@"; }
candidate(){ docker compose --project-directory "$ROOT" -f "$STAGE/compose.yaml" -f "$STAGE/compose.override.yaml" "$@"; }
running_id(){ compose ps -q alien-vision; }
assert_old(){
    systemctl is-active --quiet "$SERVICE" || die 'Current service not active.'
    local cid
    cid=$(running_id)
    [[ -n "$cid" ]] || die 'No running NVR container.'
    [[ $(docker inspect -f '{{.Config.Image}}' "$cid") == "$OLD" ]] || die 'Expected installed image 0.1.71.'
    [[ $(docker inspect -f '{{.State.Health.Status}}' "$cid") == healthy ]] || die 'Existing NVR is not healthy.'
    docker image inspect "$OLD" >/dev/null
}
wait_health(){
    local cid="$1" i status
    for ((i=0;i<120;i++)); do
        status=$(docker inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "$cid" 2>/dev/null || true)
        [[ $status == healthy ]] && return 0
        [[ $status == exited || $status == dead ]] && return 1
        sleep 2
    done
    return 1
}
assert_unchanged(){
    (cd "$ROOT" && sha256sum --status -c "$STAGE/compose.sha256") || die 'Compose changed since preparation. Prepare again.'
    [[ $(docker image inspect -f '{{.Id}}' "$NEW") == $(cat "$STAGE/image-id") ]] || die 'Candidate image ID changed.'
    [[ $(git -C "$STAGE/source" rev-parse HEAD) == "$SOURCE" ]] || die 'Candidate source changed.'
    [[ -z $(git -C "$STAGE/source" status --porcelain --untracked-files=all) ]] || die 'Candidate source has local changes.'
    (cd "$STAGE" && sha256sum --status -c candidate-compose.sha256) || die 'Candidate Compose changed.'
    candidate config -q
}
case "$1" in
prepare)
    assert_old
    [[ $(df -Pk "$BASE" | awk 'END{print $4}') -gt 2097152 ]] || die 'Less than 2 GiB free on data volume.'
    docker_root=$(docker info --format '{{.DockerRootDir}}')
    [[ $(df -Pk "$docker_root" | awk 'END{print $4}') -gt 10485760 ]] || die 'Less than 10 GiB free for Docker build.'
    if [[ -e "$STAGE" ]]; then
        [[ -d "$STAGE" && ! -L "$STAGE" ]] || die 'Unexpected staging path.'
        mv "$STAGE" "$STAGE.previous.$(date +%Y%m%d-%H%M%S).$$"
    fi
    mkdir -m 700 "$STAGE"
    echo '===== FETCH PINNED SOURCE (NVR REMAINS RUNNING) ====='
    git init -q "$STAGE/source"
    git -C "$STAGE/source" remote add origin "$REMOTE"
    GIT_TERMINAL_PROMPT=0 git -C "$STAGE/source" fetch --no-tags --depth=1 origin "$SOURCE"
    [[ $(git -C "$STAGE/source" rev-parse FETCH_HEAD) == "$SOURCE" ]] || die 'Source mismatch.'
    git -C "$STAGE/source" -c advice.detachedHead=false checkout -q --detach FETCH_HEAD
    grep -Fxq 'version: "0.1.72"' "$STAGE/source/alien_vision/config.yaml" || die 'Version mismatch.'
    python3 -B "$STAGE/source/tests/test_av_linux_parity.py"
    python3 -B "$STAGE/source/tests/test_av_release_verification.py"
    python3 -B "$STAGE/source/tests/test_av_update_bridge.py"
    if command -v node >/dev/null; then node --check "$STAGE/source/alien_vision/av-sidebar.js"; node --check "$STAGE/source/alien_vision/av-theme.js"; fi
    sha256sum compose.yaml compose.override.yaml > "$STAGE/compose.sha256"
    python3 - "$ROOT/compose.yaml" "$STAGE/compose.yaml" "$ROOT/compose.override.yaml" "$STAGE/compose.override.yaml" <<'PY'
import pathlib, sys
p, q, override, target_override = map(pathlib.Path, sys.argv[1:])
s = p.read_text()
a = "    image: alien-vision-local:0.1.71"
b = '        BUILD_VERSION: "0.1.71"'
if s.count(a) != 1 or s.count(b) != 1 or s.count('        AV_STANDALONE: "1"') != 1:
    raise SystemExit("Expected standalone 0.1.71 Compose format; refusing to modify.")
q.write_text(s.replace(a, "    image: alien-vision-local:0.1.72").replace(
    b, '        BUILD_VERSION: "0.1.72"'))
target_override.write_bytes(override.read_bytes())
PY
    (cd "$STAGE" && sha256sum compose.yaml compose.override.yaml > candidate-compose.sha256)
    compose config --format json > "$STAGE/old-effective.json"
    candidate config --format json > "$STAGE/new-effective.json"
    python3 - "$STAGE" <<'PY'
import json, pathlib, sys
p = pathlib.Path(sys.argv[1])
a = json.loads((p/"old-effective.json").read_text())
b = json.loads((p/"new-effective.json").read_text())
s = a["services"]["alien-vision"]
assert s["image"] == "alien-vision-local:0.1.71"
s["image"] = "alien-vision-local:0.1.72"
s["build"]["args"]["BUILD_VERSION"] = "0.1.72"
assert s["build"]["args"]["AV_STANDALONE"] == "1"
vol=b["services"]["alien-vision"]["volumes"]
for target,source,readonly in (("/av-update-status","/var/lib/alien-vision-updater/status",True),
                              ("/av-update-requests","/var/lib/alien-vision-updater/requests",False)):
    matches=[v for v in vol if v.get("target")==target]
    assert len(matches)==1
    v=matches[0]
    assert v.get("type")=="bind" and v.get("source")==source and v.get("read_only",False) is readonly
if a != b:
    raise SystemExit("Unexpected effective Compose changes; refusing.")
print("PASS: existing Compose and update mounts preserved; only image and build version change")
PY
    python3 -B - "$STAGE/source/alien_vision" <<'PY'
import importlib.util, pathlib, sys
root=pathlib.Path(sys.argv[1])
spec=importlib.util.spec_from_file_location("ui",root/"unify_ui.py")
ui=importlib.util.module_from_spec(spec)
spec.loader.exec_module(ui)
for page in ui.PAGES:
    html=ui.theme_html((root/("alien-vision-"+page+".html")).read_text())
    head=html.split("</head>",1)[0]
    assert head.count("av-theme-0167.css")==1 and head.count("av-theme-0167.js")==1
    assert head.index("av-theme-0167.css")>head.rfind("</style>")
    assert "av-theme-0124.css" not in head
assert len(ui.PAGES)==14
print("PASS: all 14 module heads use a single final native theme")
PY
    echo '===== BUILD CANDIDATE ====='
    docker build --build-arg BUILD_ARCH=amd64 --build-arg BUILD_VERSION=0.1.72 \
        --build-arg AV_STANDALONE=1 --label "org.opencontainers.image.revision=$SOURCE" \
        -t "$NEW" "$STAGE/source/alien_vision"
    docker image inspect -f '{{.Id}}' "$NEW" > "$STAGE/image-id"
    echo '===== ISOLATED HTTPS TEST (NO LIVE DATA OR CAMERAS) ====='
    testdir=$(mktemp -d "$STAGE/smoke.XXXXXX")
    mkdir "$testdir/config" "$testdir/media" "$testdir/tls"
    printf 'mqtt:\n  enabled: false\ncameras: {}\nauth:\n  enabled: true\n' > "$testdir/config/config.yml"
    openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj '/CN=av-smoke' \
        -addext 'subjectAltName=IP:127.0.0.1' \
        -keyout "$testdir/tls/privkey.pem" -out "$testdir/tls/fullchain.pem" \
        >"$testdir/tls-generation.log" 2>&1
    testname="av-linux-smoke-0172-$$"
    smoke_cleanup(){
        local rc=$?
        if ((rc != 0)); then
            docker logs "$testname" >"$testdir/private-container.log" 2>&1 || true
            echo "Smoke failed. Live NVR unchanged. Private diagnostic directory: $testdir" >&2
        fi
        docker rm -f "$testname" >/dev/null 2>&1 || true
    }
    trap smoke_cleanup EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    docker run -d --name "$testname" --network none --restart no --shm-size 256m \
        --cpus=1.5 --tmpfs /tmp/cache:size=536870912 \
        --mount "type=bind,src=$testdir/config,dst=/config" \
        --mount "type=bind,src=$testdir/media,dst=/av_media" \
        --mount "type=bind,src=$testdir/tls,dst=/etc/letsencrypt/live/frigate,readonly" \
        "$NEW" >/dev/null
    wait_health "$testname" || die 'Isolated candidate not healthy.'
    timeout 180 docker exec -i "$testname" python3 - < "$STAGE/source/tests/smoke_av_linux_https.py"
    docker rm -f "$testname" >/dev/null
    trap - EXIT INT TERM
    assert_unchanged
    touch "$STAGE/READY"
    echo '===== PREPARE OK: LIVE 0.1.71 UNCHANGED ====='
    ;;
apply)
    assert_old
    [[ -f "$STAGE/READY" ]] || die 'Preparation and isolated tests have not passed.'
    assert_unchanged
    [[ $(df -Pk "$BASE" | awk 'END{print $4}') -gt $(( $(du -sk "$ROOT/config" | awk '{print $1}') + 1048576 )) ]] || die 'Not enough space for cold backup.'
    mkdir -p "$BASE/backups"
    backup=$(mktemp -d "$BASE/backups/AV-0.1.71-before-0.1.72-$(date +%Y%m%d-%H%M%S).XXXXXX")
    cp -a "$ROOT/compose.yaml" "$ROOT/compose.override.yaml" "$backup/"
    docker image inspect -f '{{.Id}}' "$OLD" > "$backup/image-id"
    switched=0
    started=0
    rollback(){
        local rc=$?
        trap - EXIT INT TERM
        ((rc != 0)) || return 0
        echo '===== UPGRADE FAILED — ROLLBACK =====' >&2
        if ! systemctl stop "$SERVICE"; then
            echo "Unable to stop candidate safely. Backup: $backup" >&2
            exit "$rc"
        fi
        if [[ -n $(docker ps -q --filter label=com.docker.compose.project=alien-vision-linux --filter label=com.docker.compose.service=alien-vision) ]]; then
            echo "NVR still running; refusing to move live files. Backup: $backup" >&2
            exit "$rc"
        fi
        if ((switched)); then
            if ! cp -a "$backup/compose.yaml" "$ROOT/compose.yaml" || ! cp -a "$backup/compose.override.yaml" "$ROOT/compose.override.yaml"; then
                echo "Restore Compose manually from $backup" >&2; exit "$rc"
            fi
            if [[ -d "$backup/source" ]]; then
                if [[ -e "$ROOT/source" ]]; then
                    mv "$ROOT/source" "$backup/source.failed" || exit "$rc"
                fi
                mv "$backup/source" "$ROOT/source" || exit "$rc"
            fi
            if ((started)); then
                mv "$ROOT/config" "$backup/config.failed" || exit "$rc"
                cp -a "$backup/config" "$ROOT/config" || exit "$rc"
            fi
        fi
        systemctl start "$SERVICE" || true
        echo "Rollback requested. Verify 0.1.71 health. Backup: $backup" >&2
        exit "$rc"
    }
    echo '===== BASELINE ACTIVE CAMERAS ====='
    timeout 25 docker exec "$(running_id)" python3 -c 'import json,urllib.request; s=json.load(urllib.request.urlopen("http://127.0.0.1:5000/api/stats",timeout=10)); print(json.dumps(sorted(n for n,v in s["cameras"].items() if v.get("camera_fps",0)>=1)))' > "$backup/active-cameras.json"
    python3 -c 'import json,sys; assert json.load(open(sys.argv[1])), "No active baseline cameras; refusing live switch"' "$backup/active-cameras.json"
    trap rollback EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    echo '===== STOP APPLICATION ONLY AND BACK UP CONFIG ====='
    systemctl stop "$SERVICE"
    [[ -z $(docker ps -q --filter label=com.docker.compose.project=alien-vision-linux --filter label=com.docker.compose.service=alien-vision) ]] || die 'Old container still running.'
    cp -a --reflink=auto "$ROOT/config" "$backup/config"
    switched=1
    mv "$ROOT/source" "$backup/source"
    mv "$STAGE/source" "$ROOT/source"
    install -m 600 "$STAGE/compose.yaml" "$ROOT/compose.yaml"
    install -m 600 "$STAGE/compose.override.yaml" "$ROOT/compose.override.yaml"
    compose config -q
    started=1
    systemctl start "$SERVICE"
    echo '===== WAIT FOR HEALTH ====='
    cid=""
    for ((i=0;i<60;i++)); do
        cid=$(running_id || true)
        [[ -n "$cid" ]] && break
        sleep 2
    done
    [[ -n "$cid" ]] || die 'Candidate container not found.'
    [[ $(docker inspect -f '{{.Image}}' "$cid") == $(cat "$STAGE/image-id") ]] || die 'Running image is not the verified candidate.'
    wait_health "$cid" || die 'Candidate not healthy.'
    systemctl is-active --quiet "$SERVICE" || die 'Service not active.'
    code=$(curl --cacert "$CA" --connect-timeout 5 --max-time 10 -sS -o /dev/null -w '%{http_code}' https://127.0.0.1:8971/)
    [[ $code == 200 ]] || die 'Production HTTPS not available.'
    code=$(curl --cacert "$CA" --connect-timeout 5 --max-time 10 -sS -o /dev/null -w '%{http_code}' https://127.0.0.1:8971/api/alien-vision/ptz)
    [[ $code == 401 || $code == 403 ]] || die 'Unexpected unauthenticated production API response.'
    code=$(curl --cacert "$CA" --connect-timeout 5 --max-time 10 -sS -o /dev/null -w '%{http_code}' https://127.0.0.1:8971/api/alien-vision/update)
    [[ $code == 401 || $code == 403 ]] || die 'Unexpected unauthenticated Update Center response.'
    echo '===== CHECK PREVIOUSLY ACTIVE CAMERAS ====='
    python3 - "$cid" "$backup/active-cameras.json" <<'PY'
import json, pathlib, subprocess, sys, time
cid=sys.argv[1]
expected=set(json.loads(pathlib.Path(sys.argv[2]).read_text()))
deadline=time.monotonic()+180
consecutive=0
while time.monotonic()<deadline:
    try:
        # Verify the detector's actual image as well as FPS. A restream or
        # cached metric alone must not count as a recovered camera.
        probe = """
import json,urllib.request,cv2,numpy as np
base="http://127.0.0.1:5000/api/"
def get(path):
    return json.load(urllib.request.urlopen(base+path,timeout=5))
cfg=get("config")["cameras"]
stats=get("stats")["cameras"]
active=[]
for n in json.loads(__import__("sys").argv[1]):
    try:
        v=stats[n]; d=cfg[n]["detect"]; fps=v.get("camera_fps",0)
        if not (1<=fps<=d["fps"]+10 and v.get("process_fps",0)>0 and v.get("skipped_fps",0)<fps/2):
            continue
        with urllib.request.urlopen(base+n+"/latest.webp",timeout=3) as r:
            if r.headers.get("X-Frigate-Offline")=="true":
                continue
            data=r.read(8*1024*1024)
        frame=cv2.imdecode(np.frombuffer(data,np.uint8),0)
        if frame is not None and frame.shape==(d["height"],d["width"]):
            active.append(n)
    except (OSError,ValueError,TypeError,KeyError,cv2.error):
        continue
print(json.dumps(active))
"""
        raw=subprocess.check_output(["docker","exec",cid,"python3","-c",probe,json.dumps(sorted(expected))],timeout=45)
        active=set(json.loads(raw))
        missing=expected-active
        consecutive=consecutive+1 if not missing else 0
        if consecutive>=2:
            print("PASS: previously active camera feeds and detection images recovered:",len(expected))
            break
        print("Awaiting camera feeds:",len(missing),flush=True)
    except (OSError,ValueError,KeyError,subprocess.SubprocessError):
        consecutive=0
    time.sleep(8)
else:
    raise SystemExit("Previously active camera feeds did not recover")
PY
    # The signed installer is already invoked under the host controller lock.
    # Do not acquire it again. Upgrade only the known release-discovery helper,
    # after production checks and before committing the application transaction.
    python3 -B - "$ROOT/source/scripts/check-alien-vision-linux-update.py" "$backup" <<'PY'
import hashlib, os, pathlib, stat, sys, tempfile
source, backup = map(pathlib.Path, sys.argv[1:])
target = pathlib.Path("/opt/alien-vision-updater/check-alien-vision-linux-update.py")
def blob(data):
    return hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
for p in (target, *target.parents):
    st=p.lstat()
    if st.st_uid != 0 or st.st_mode & 0o022 or stat.S_ISLNK(st.st_mode):
        raise SystemExit("Unsafe updater path; refusing host modification")
    if not (stat.S_ISREG(st.st_mode) if p==target else stat.S_ISDIR(st.st_mode)):
        raise SystemExit("Unexpected updater path type")
original=target.read_bytes()
updated=source.read_bytes()
if blob(updated)!="427e88f808db6625f551cf72c97080bd6798af75":
    raise SystemExit("Unexpected candidate updater helper")
if original!=updated:
    if blob(original)!="f83063c3134960290a9c86dcaed7ae0c454d10ea":
        raise SystemExit("Unknown host updater helper; no change made")
    mode=stat.S_IMODE(target.stat().st_mode)
    with (backup/"check-alien-vision-linux-update.py.before").open("xb") as f:
        f.write(original); f.flush(); os.fsync(f.fileno())
    fd, tmp=tempfile.mkstemp(prefix=".av-chain-",dir=target.parent)
    try:
        with os.fdopen(fd,"wb") as f:
            os.fchmod(f.fileno(),mode)
            f.write(updated); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,target)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
print("PASS: host updater selects next sequential release; signature policy unchanged.")
PY
    trap - EXIT INT TERM
    mv "$STAGE/READY" "$STAGE/APPLIED"
    printf '%s\n' "$backup" > "$STAGE/backup-location"
    echo '===== ALIEN VISION 0.1.72 HEALTHY ====='
    compose ps
    echo "Backup: $backup"
    echo '===== FIM ====='
    ;;
*) die 'Use prepare or apply.';;
esac
