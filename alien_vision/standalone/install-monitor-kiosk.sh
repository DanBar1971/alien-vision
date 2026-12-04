#!/bin/bash
# Optional Debian local display only. Does not install or modify the NVR server.
set -euo pipefail
[ "$(id -u)" -eq 0 ] || { echo "Run with sudo."; exit 1; }
[ "$#" -eq 1 ] || { echo "Usage: sudo bash install-monitor-kiosk.sh https://localhost:8971/alien-vision-monitor.html"; exit 1; }
url="$1"
python3 - "$url" <<'PY'
import sys
from urllib.parse import urlparse
u=urlparse(sys.argv[1])
if u.scheme not in ("http","https") or u.hostname not in ("localhost","127.0.0.1","::1") or u.username or u.password or u.path!="/alien-vision-monitor.html" or u.query or u.fragment or u.port!=8971:
    raise SystemExit("Use the local authenticated server on port 8971; no URL credentials.")
PY
id av-monitor >/dev/null 2>&1 && { echo "av-monitor user already exists; inspect before reinstall."; exit 1; }
for file in /etc/lightdm/lightdm.conf.d/90-alien-vision.conf /usr/share/xsessions/alien-vision-monitor.desktop /usr/local/bin/alien-vision-monitor; do
 [ ! -e "$file" ] || { echo "Existing configuration: $file"; exit 1; }
done
apt-get update
apt-get install -y --no-install-recommends xserver-xorg x11-xserver-utils lightdm lightdm-gtk-greeter openbox chromium dbus-x11
useradd --create-home --shell /bin/bash av-monitor
install -d -m 0755 /etc/lightdm/lightdm.conf.d /usr/share/xsessions
install -d -m 0755 /etc/alien-vision
printf '%s\n' "$url" >/etc/alien-vision/monitor-url
chmod 0644 /etc/alien-vision/monitor-url
cat >/usr/local/bin/alien-vision-monitor <<'EOF'
#!/bin/bash
set -eu
url="$(cat /etc/alien-vision/monitor-url)"
xset s off || true
xset -dpms || true
xset s noblank || true
openbox &
trap 'kill "$(jobs -p)" 2>/dev/null || true' EXIT
while true; do
 # Wait for the local web listener; do not bypass HTTPS certificate checks.
 python3 - "$url" <<'PY'
import socket, sys, time
from urllib.parse import urlparse
u = urlparse(sys.argv[1])
while True:
    try:
        with socket.create_connection((u.hostname, u.port), timeout=3):
            break
    except OSError:
        time.sleep(3)
PY
 chromium --kiosk --no-first-run --disable-session-crashed-bubble --user-data-dir="$HOME/.config/alien-vision-kiosk" "$url" || true
 sleep 5
done
EOF
chmod 0755 /usr/local/bin/alien-vision-monitor
cat >/usr/share/xsessions/alien-vision-monitor.desktop <<'EOF'
[Desktop Entry]
Name=ALIEN VISION Monitor
Exec=/usr/local/bin/alien-vision-monitor
Type=Application
EOF
cat >/etc/lightdm/lightdm.conf.d/90-alien-vision.conf <<'EOF'
[Seat:*]
autologin-user=av-monitor
autologin-user-timeout=0
autologin-session=alien-vision-monitor
user-session=alien-vision-monitor
EOF
systemctl enable lightdm.service
systemctl set-default graphical.target
echo "Kiosk configured for next reboot. Authenticate as a restricted camera viewer once. Trust the server certificate normally; no TLS bypass."
