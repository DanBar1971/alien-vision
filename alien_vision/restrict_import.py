"""Restrict the custom import route to HA Supervisor ingress."""
from pathlib import Path
p = Path("/usr/local/nginx/conf/nginx.conf")
s = p.read_text()
anchor = "        location /api/ {"
if s.count(anchor) != 1:
    raise SystemExit("Unexpected upstream nginx config; refusing patch")
location = """        location = /api/alien-vision/import {
            allow 172.30.32.2;
            deny all;
            include auth_request.conf;
            client_max_body_size 1m;
            proxy_pass http://frigate_api/alien-vision/import;
            include proxy.conf;
        }

"""
for endpoint, limit in (("health", "4k"), ("archive", "4k"), ("agents", "8k")):
    # Supervisor direct internal proxy may read health, never write archive.
    extra = "            allow 172.30.32.1;\n            limit_except GET { deny all; }\n" if endpoint == "health" else ""
    location += f"""        location = /api/alien-vision/{endpoint} {{
            allow 172.30.32.2;
{extra}            deny all;
            include auth_request.conf;
            client_max_body_size {limit};
            proxy_pass http://frigate_api/alien-vision/{endpoint};
            include proxy.conf;
        }}

"""
p.write_text(s.replace(anchor, location + anchor, 1))

# Locale JSON is not content-hashed. Revalidate it after add-on updates.
s = p.read_text()
old = """            location /locales/ {
                access_log off;
                expires 1y;
                add_header Cache-Control "public";
            }"""
new = """            location /locales/ {
                access_log off;
                expires off;
                add_header Cache-Control "no-store" always;
            }"""
if s.count(old) != 1:
    raise SystemExit("Unexpected upstream locale cache config; refusing patch")
p.write_text(s.replace(old, new, 1))
