#!/usr/bin/env bash
# Initial host bridge only. No package installation, no system reboot.
set -Eeuo pipefail
umask 077
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
BASE=/var/lib/alien-vision-updater
DEST=/opt/alien-vision-updater
SRC="$(cd -- "$(dirname -- "$0")" && pwd -P)"
SERVICE=/etc/systemd/system/alien-vision-update.service
TIMER=/etc/systemd/system/alien-vision-update.timer
die(){ echo "STOP: $*" >&2; exit 1; }
[[ $EUID -eq 0 && $# -eq 1 ]] || die 'Run with sudo: prepare|install'
[[ $1 == prepare || $1 == install ]] || die 'Unknown action.'
safe_dir(){
    local p="$1" mode="$2"
    if [[ -e "$p" || -L "$p" ]]; then
        [[ -d "$p" && ! -L "$p" && $(stat -c '%u' "$p") == 0 ]] || die "Unsafe directory: $p"
        [[ $(stat -c '%a' "$p") == "$mode" ]] || die "Unexpected mode: $p"
    else
        install -d -o root -g root -m "$mode" "$p"
    fi
}
safe_dir "$BASE" 755
safe_dir "$BASE/status" 755
safe_dir "$BASE/requests" 700
safe_dir "$BASE/private" 700
[[ $1 == install ]] || { echo 'PASS: Host bridge directories ready; timer not enabled.'; exit 0; }
safe_dir "$DEST" 755
copy_owned(){
    local src="$1" dst="$2" mode="$3"
    if [[ -e "$dst" || -L "$dst" ]]; then
        [[ -f "$dst" && ! -L "$dst" && $(stat -c '%u' "$dst") == 0 ]] || die "Unsafe existing file: $dst"
        cmp -s "$src" "$dst" || die "Existing installation differs: $dst"
    else
        install -o root -g root -m "$mode" "$src" "$dst"
    fi
}
for script in alien-update-controller.py check-alien-vision-linux-update.py verify-alien-vision-linux-release.py; do
    copy_owned "$SRC/$script" "$DEST/$script" 644
done
tmp=$(mktemp -d)
cleanup(){ rm -rf -- "$tmp"; }
trap cleanup EXIT
cat > "$tmp/service" <<'UNIT'
[Unit]
Description=ALIEN VISION signed Linux update controller
After=docker.service network-online.target
Wants=network-online.target
RequiresMountsFor=/srv/alien-vision

[Service]
Type=oneshot
User=root
Group=root
UMask=0077
Environment=LC_ALL=C
Environment=PYTHONDONTWRITEBYTECODE=1
Environment=PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
ExecStart=/usr/bin/python3 -B /opt/alien-vision-updater/alien-update-controller.py
TimeoutStartSec=infinity
UNIT
cat > "$tmp/timer" <<'UNIT'
[Unit]
Description=ALIEN VISION update request and status polling

[Timer]
OnBootSec=45s
OnUnitInactiveSec=60s
AccuracySec=5s
Unit=alien-vision-update.service

[Install]
WantedBy=timers.target
UNIT
copy_owned "$tmp/service" "$SERVICE" 644
copy_owned "$tmp/timer" "$TIMER" 644
# No private signing key is generated, copied or accepted here.
# Missing root policy and missing trusted public key block installation.
systemd-analyze verify "$SERVICE" "$TIMER"
systemctl daemon-reload
systemctl enable --now alien-vision-update.timer
systemctl start --no-block alien-vision-update.service
echo 'PASS: Host controller installed; install requests remain denied without root policy and signing key.'
