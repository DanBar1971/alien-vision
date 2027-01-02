"""Keep HA ingress restrictions; opt in to a narrow authenticated Linux allowlist."""
import os
from pathlib import Path
p = Path("/usr/local/nginx/conf/nginx.conf")
s = p.read_text()
anchor = "        location /api/ {"
if s.count(anchor) != 1:
    raise SystemExit("Unexpected upstream nginx config; refusing patch")
standalone = os.environ.get("ALIEN_VISION_STANDALONE") == "1"
standalone_allowed = {"detection-engine","mcp","mcp/settings","mcp/key","neural/speed","face-lab","neural/live","neural/profile","neural","neural/run","neural/cancel","ha-camera-controls","device-settings","ha-link","lights","patrol","face-hd","update","ptz","camera-manager","camera-manager/probe","camera-manager/reboot","audio/library","audio/preview","audio/native","audio/native-stop","agents","agents/test","agents/dispatch","agents/dispatch-camera","objects","plates","plate-frames","zone-counts","live-tracks","camera-scanner","camera-scanner/preview","stream-probe","camera-lab/probe","camera-lab/streams","camera-lab/stream","camera-lab/tapo","camera-lab/tapo/add","tapo-native","camera-profile","vendor-native"}
location = """        location = /api/alien-vision/import {
            allow 172.30.32.2;
            deny all;
            include auth_request.conf;
            client_max_body_size 1m;
            proxy_pass http://frigate_api/alien-vision/import;
            include proxy.conf;
        }

"""
endpoints = (("migration/export", "4k"), ("migration/preview", "12m"), ("health", "4k"), ("archive", "4k"), ("agents", "8k"), ("agents/test", "720k"), ("agents/dispatch", "8k"), ("agents/dispatch-camera", "4k"), ("ptz", "16k"), ("plates", "8k"), ("plate-frames", "4k"), ("zone-counts", "4k"), ("live-tracks", "4k"), ("lights", "16k"), ("ha-link", "32k"), ("device-settings", "8k"), ("ha-camera-controls", "8k"), ("objects", "740k"), ("patrol", "16k"), ("osd", "4k"), ("camera-manager", "4k"), ("camera-manager/probe", "4k"), ("camera-manager/title", "4k"), ("camera-scanner", "4k"), ("camera-scanner/preview", "8k"), ("audio", "8k"), ("audio/status", "4k"), ("audio/playback-status", "4k"), ("audio/native", "4k"), ("audio/native-stop", "4k"), ("audio/announce", "4k"), ("audio/voices", "4k"), ("audio/voice-save", "4k"), ("audio/alarm", "4k"), ("audio/command", "4k"), ("audio/listen", "4k"), ("audio/live", "4k"), ("audio/stt", "4k"), ("audio/talk", "256k"), ("sd-index", "4k"), ("sd-download", "4k"), ("sd-storage", "4k"), ("history-preview", "4k"), ("history-index", "4k"), ("history-segment", "4k"), ("audio/preview", "4k"), ("stream-probe", "4k"), ("audio/library", "8m"))
if standalone:
    endpoints += (("detection-engine","4k"), ("mcp","16k"), ("mcp/settings","4k"), ("mcp/key","4k"), ("neural/speed","4k"), ("face-lab","24m"), ("neural/live","4k"), ("neural/profile","4k"), ("neural","4k"), ("neural/run","24m"), ("neural/cancel","4k"), ("camera-manager/reboot", "4k"), ("face-hd", "16k"), ("update", "4k"), ("camera-lab/probe", "4k"), ("camera-lab/streams", "4k"), ("camera-lab/stream", "4k"), ("camera-lab/tapo", "4k"), ("camera-lab/tapo/add", "4k"), ("tapo-native", "4k"), ("camera-profile", "4k"), ("vendor-native", "8k"))
    location = "        location = /api/alien-vision/import { return 403; }\n        location ^~ /api/alien-vision/ { return 403; }\n"
for endpoint, limit in endpoints:
    # Supervisor direct internal proxy may read health, never write archive.
    extra = "            allow 172.30.32.1;\n            limit_except GET { deny all; }\n" if endpoint == "health" else ""
    access = "            allow 172.30.32.2;\n" + extra + "            deny all;\n"
    if standalone and endpoint not in standalone_allowed:
        location += f"        location = /api/alien-vision/{endpoint} {{ return 403; }}\n"
        continue
    if standalone:
        # External TLS listener only; internal trusted port remains inaccessible.
        # Backend still requires enabled authentication and an actual admin user.
        access = '            if ($server_port != 8971) { return 403; }\n' \
                 '            if ($scheme != https) { return 403; }\n'
    location += f"""        location = /api/alien-vision/{endpoint} {{
{access.rstrip()}
            include auth_request.conf;
            client_max_body_size {limit};
            proxy_pass http://frigate_api/alien-vision/{endpoint};
            include proxy.conf;
        }}

"""
p.write_text(s.replace(anchor, location + anchor, 1))

# Locale JSON is not content-hashed. Support both upstream variants.
import re
s = p.read_text()
pattern = r'(?m)^([ \t]*)location /locales/ \{\n([^{}]*?)^\1\}'
def patch_locales(match):
    indent, body = match.groups()
    body = re.sub(r'(?m)^[ \t]*(?:expires\s+[^;]+|add_header\s+Cache-Control\s+[^;]+);[ \t]*\n', '', body)
    return indent + 'location /locales/ {\n' + body + indent + '    expires off;\n' + indent + '    add_header Cache-Control "no-store" always;\n' + indent + '}'
s, count = re.subn(pattern, patch_locales, s)
if count != 1:
    raise SystemExit("Unexpected upstream locale location; refusing patch")
p.write_text(s)

# ALIEN assets change independently of upstream hashed assets.
s=p.read_text()
anchor="            location /assets/ {"
if s.count(anchor)!=1:raise SystemExit("Unexpected asset location")
s=s.replace(anchor, '            location ~ ^/assets/av-[A-Za-z0-9_.-]+[.](js|css)$ {\n                expires off;\n                add_header Cache-Control "no-store" always;\n                access_log off;\n            }\n\n'+anchor,1)
p.write_text(s)
