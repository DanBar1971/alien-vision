#!/usr/bin/env bash
# ALIEN UPDATE CENTER - Debian host security maintenance, phase 1.
# No app upgrades, no reboot, no full-upgrade. Run on the Debian host, not Docker.
set -Eeuo pipefail
umask 022
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
CONF=/etc/apt/apt.conf.d/99zz-alien-vision-security
DAILY=/etc/systemd/system/apt-daily.timer.d/90-alien-vision-maintenance.conf
UPGRADE=/etc/systemd/system/apt-daily-upgrade.timer.d/90-alien-vision-maintenance.conf
die(){ printf 'STOP: %s\n' "$*" >&2; exit 1; }
[[ $# == 1 ]] || die 'Usage: host-maintenance.sh status|enable|disable'
[[ -r /etc/os-release ]] || die 'Unknown OS'
. /etc/os-release
[[ ${ID:-} == debian && ${VERSION_CODENAME:-} == trixie ]] || die 'Only Debian 13 (trixie) is supported.'
status(){
    echo "OS: $PRETTY_NAME"
    echo "Kernel: $(uname -r)"
    echo '===== SECURITY MAINTENANCE ====='
    if dpkg-query -W -f='${Status}\n' unattended-upgrades 2>/dev/null | grep -Fxq 'install ok installed'; then
        echo 'unattended-upgrades: installed'
    else
        echo 'unattended-upgrades: not installed'
    fi
    if [[ -f "$CONF" ]]; then
        echo 'ALIEN policy: present'
    else
        echo 'ALIEN policy: absent'
    fi
    apt-config dump | grep -E '^APT::Periodic::(Update-Package-Lists|Unattended-Upgrade) |^Unattended-Upgrade::Automatic-Reboot |^Unattended-Upgrade::Origins-Pattern' || true
    systemctl list-timers --all apt-daily.timer apt-daily-upgrade.timer --no-pager
    if [[ -e /run/reboot-required ]]; then echo 'REBOOT REQUIRED (manual only)'; else echo 'No reboot-required flag (not a guarantee)'; fi
    echo '===== AVAILABLE PACKAGE UPDATES (cached metadata) ====='
    apt list --upgradable 2>/dev/null || true
    echo '===== NVR ====='
    systemctl is-active alien-vision.service || true
}
[[ $1 == status ]] && { status; exit 0; }
[[ $1 == enable || $1 == disable ]] || die 'Unknown action.'
[[ $EUID == 0 ]] || die 'Use sudo for policy changes.'
exec 9>/run/lock/alien-host-maintenance.lock
flock -n 9 || die 'Another maintenance operation is active.'
for u in apt-daily.service apt-daily-upgrade.service; do
    if systemctl is-active --quiet "$u"; then die "APT job already running: $u"; fi
done
# Only manage explicitly owned configuration files; do not overwrite unrelated policies.
for f in "$CONF" "$DAILY" "$UPGRADE"; do
    if [[ -e "$f" || -L "$f" ]]; then
        [[ -f "$f" && ! -L "$f" ]] && grep -Fxq '// ALIEN UPDATE CENTER managed' "$f" 2>/dev/null && continue
        [[ -f "$f" && ! -L "$f" ]] && grep -Fxq '# ALIEN UPDATE CENTER managed' "$f" 2>/dev/null && continue
        die "Unmanaged configuration exists: $f"
    fi
done
if [[ $1 == disable ]]; then
    # Keep an explicit off switch: removing our file could re-enable a prior APT policy.
    cat > "$CONF" <<'APT'
// ALIEN UPDATE CENTER managed
APT::Periodic::Unattended-Upgrade "0";
Unattended-Upgrade::Automatic-Reboot "false";
APT
    rm -f "$DAILY" "$UPGRADE"
    systemctl daemon-reload
    systemctl restart apt-daily.timer apt-daily-upgrade.timer
    status
    exit 0
fi
# Do not install packages implicitly from this script. APT package installation is separate.
dpkg-query -W -f='${Status}\n' unattended-upgrades 2>/dev/null | grep -Fxq 'install ok installed' ||
    die 'Install unattended-upgrades separately after reviewing the APT simulation.'
cat > "$CONF" <<'APT'
// ALIEN UPDATE CENTER managed
#clear Unattended-Upgrade::Allowed-Origins;
#clear Unattended-Upgrade::Origins-Pattern;
Unattended-Upgrade::Origins-Pattern {
    "origin=Debian,codename=trixie-security,label=Debian-Security";
};
// Defer core NVR / connectivity updates to a supervised maintenance window.
// Other package updates can still restart services via maintainer scripts.
Unattended-Upgrade::Package-Blacklist {
    "^docker";
    "^containerd";
    "^runc$";
    "^openssh";
    "^systemd";
    "^libsystemd";
    "^udev$";
    "^libudev";
    "^network-manager";
    "^ifupdown";
    "^linux-image";
    "^linux-headers";
    "^grub";
    "^shim";
    "^intel-microcode$";
};
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
Unattended-Upgrade::Automatic-Reboot "false";
Unattended-Upgrade::Automatic-Reboot-WithUsers "false";
Unattended-Upgrade::Remove-Unused-Dependencies "false";
Unattended-Upgrade::Remove-Unused-Kernel-Packages "false";
Unattended-Upgrade::Remove-New-Unused-Dependencies "false";
APT
install -d -m 0755 "$(dirname "$DAILY")" "$(dirname "$UPGRADE")"
cat > "$DAILY" <<'UNIT'
# ALIEN UPDATE CENTER managed
[Timer]
OnCalendar=
OnCalendar=*-*-* 04:00:00
RandomizedDelaySec=5m
Persistent=false
UNIT
cat > "$UPGRADE" <<'UNIT'
# ALIEN UPDATE CENTER managed
[Timer]
OnCalendar=
OnCalendar=*-*-* 04:30:00
RandomizedDelaySec=10m
Persistent=false
UNIT
apt-config dump >/dev/null
systemctl daemon-reload
systemctl enable apt-daily.timer apt-daily-upgrade.timer
systemctl restart apt-daily.timer apt-daily-upgrade.timer
status
echo 'Security-only policy installed. Deferred packages require manual maintenance.'
echo 'No OS reboot requested. No package upgrade started directly by this script.'
