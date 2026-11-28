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
for endpoint, limit in (("health", "4k"), ("archive", "4k")):
    location += f"""        location = /api/alien-vision/{endpoint} {{
            allow 172.30.32.2;
            deny all;
            include auth_request.conf;
            client_max_body_size {limit};
            proxy_pass http://frigate_api/alien-vision/{endpoint};
            include proxy.conf;
        }}

"""
p.write_text(s.replace(anchor, location + anchor, 1))
