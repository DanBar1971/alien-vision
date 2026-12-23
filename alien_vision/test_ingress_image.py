"""Smoke-test the built web bundle using the image's real nginx sub_filter rules.

Run only during Docker build, with a temporary loopback HTTP server.
No HA credentials, camera sources, or application data are involved.
"""
from pathlib import Path
import re
import json
import shutil
import socket
import subprocess
import tempfile
import time
import urllib.request

root = Path("/opt/frigate/web")
original = Path("/usr/local/nginx/conf/nginx.conf").read_text()
rules = [line.strip() for line in original.splitlines()
         if line.strip().startswith("sub_filter ") and (
             '"/BASE_PATH/assets/' in line or 'href="/BASE_PATH/' in line
             or "'<body>'" in line)]
assert len(rules) == 3, rules
nginx = shutil.which("nginx") or "/usr/local/nginx/sbin/nginx"
assert Path(nginx).is_file(), nginx
with socket.socket() as sock:
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
prefix = "/api/hassio_ingress/test"
asset = "/assets/av-sidebar-01121.js"
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp)
    config = path / "nginx.conf"
    config.write_text(
        "worker_processes 1;\nuser root;\nerror_log stderr;\n"
        "pid " + tmp + "/nginx.pid;\nevents { worker_connections 32; }\n"
        "http { access_log off; types { text/html html; application/javascript js; "
        "image/svg+xml svg; } server { listen 127.0.0.1:" + str(port) + ";\n"
        "root /opt/frigate/web;\nlocation / { "
        + "\n".join(rules) + "\nsub_filter_once off;\n"
        "try_files $uri $uri.html $uri/ /index.html; } } }\n"
    )
    proc = subprocess.Popen([nginx, "-p", tmp + "/", "-c", str(config), "-g", "daemon off;"])
    def fetch(uri, ingress=True):
        req = urllib.request.Request("http://127.0.0.1:" + str(port) + uri,
                                    headers={"X-Ingress-Path": prefix} if ingress else {})
        with urllib.request.urlopen(req, timeout=3) as response:
            return response.read().decode("utf-8"), response.headers.get_content_type()
    try:
        for i in range(40):
            try:
                html, _ = fetch("/")
                break
            except OSError:
                if proc.poll() is not None:
                    raise RuntimeError("nginx smoke test exited")
                time.sleep(0.1)
        else:
            raise RuntimeError("nginx smoke test did not start")
        assert 'src="' + prefix + asset + '"' in html, "Ingress script URL not rewritten"
        assert 'src="' + prefix + '/assets/av-tapo-panel-0189.js"' in html, "Tapo panel ingress URL not rewritten"
        assert 'src="' + prefix + '/assets/av-vendor-panel-0189.js"' in html, "Vendor panel ingress URL not rewritten"
        assert 'src="' + prefix + '/assets/av-sensor-osd-0179.js"' in html, "OSD ingress URL not rewritten"
        assert 'src="/BASE_PATH/' not in html or 'src="/BASE_PATH/assets/av-sidebar' not in html
        assert 'window.baseUrl="' + prefix + '/"' in html
        direct, _ = fetch("/", ingress=False)
        assert 'src="' + asset + '"' in direct, "Direct URL not rewritten"
        live = "/assets/av-live-tracks-01123.js"
        assert html.count('src="' + prefix + live + '"') == 1
        assert direct.count('src="' + live + '"') == 1
        live_js, live_type = fetch(live)
        assert live_type == "application/javascript" and "api/alien-vision/live-tracks" in live_js
        assert 'src=".' + live + '"' in fetch("/alien-vision-monitor.html")[0]
        assert "av-history-" not in html, "Custom history runtime must not load"
        native = re.search(r'<script\b[^>]*src="([^"]+-av01102\.js)"', html)
        assert native, "Versioned native entry missing"
        entry = native.group(1)
        assert entry.startswith(prefix+"/assets/"), entry
        script_native, mime = fetch(entry[len(prefix):])
        assert script_native and mime=="application/javascript"
        assert not any((root/"assets").rglob("av-history-*.js")), "Old recording hooks still installed"
        script, mime = fetch(asset)
        assert mime == "application/javascript"
        assert "av-history-entry" in script and "av-hub-launch" in script
        assert "av-vehicles-entry" in script and "av-detections-entry" in script
        assert "av-performance-entry" in script and "av-agent-entry" in script and "av-scanner-entry" in script and "av-audio-entry" in script and "av-cameras-entry" in script
        for uri, marker in (("/alien-vision-migration.html", "Importar / Exportar configuração"), ("/alien-vision-monitor.html", "MONITOR MODE"), ("/alien-vision.svg", "<svg"), ("/alien-vision-performance.html", "Desempenho"), ("/alien-vision-agents.html", "Testar ligação"), ("/alien-vision-cameras.html", "Configuração das câmaras"), ("/alien-vision-history.html", "ALIEN HISTORY ENGINE"), ("/alien-vision-settings.html", "Inverter PAN"), ("/alien-vision-import.html", "THE EYES OF NEXO"), ("/alien-vision-plates.html", "Biblioteca de Matrículas"), ("/alien-vision-events.html", "Veículos"), ("/alien-vision-objects.html", "NEXO CLASSIFY"), ("/alien-vision-neural.html", "ALIEN AI LAB"), ("/alien-vision-scanner.html", "ALIEN CAMERA LAB"), ("/alien-vision-audio.html", "ALIEN AUDIO"), ("/alien-vision-sd.html", "ALIEN ARCHIVE"), ("/alien-vision-update.html", "ALIEN UPDATE CENTER")):
            result, _ = fetch(uri)
            assert marker in result, uri
            if uri.endswith(".html"):
                assert result.count("av-theme-0167.css")==1 and result.count("av-theme-0167.js")==1, uri
                assert result.count("av-native-tokens-0167.css")==1, uri
                assert "av-theme-0124.css" not in result, uri
                assert result.index("av-theme-0167.css")>result.split("</head>",1)[0].rfind("</style>"), uri
            if uri == "/alien-vision-scanner.html":
                assert 'id="camera-lab"' in result and 'id="camera-scanner"' in result
                assert "camera-lab/ha-snapshot" in result and "camera-lab/stream" in result and "camera-lab/tapo" in result
        langs = [p.parent.name for p in (root/"locales").glob("*/common.json") if isinstance(json.loads(p.read_text()).get("menu",{}).get("restart"),str)]
        assert "en" in langs and "pt" in langs
        for lang in langs:
            common = json.loads(fetch("/locales/"+lang+"/common.json")[0])
            if not (root/"locales"/lang/"components/dialog.json").is_file():
                continue
            dialog = json.loads(fetch("/locales/"+lang+"/components/dialog.json")[0])
            assert "ALIEN VISION" in common["menu"]["restart"], (lang, common["menu"]["restart"])
            assert "Frigate" not in common["menu"]["restart"], lang
            title = dialog.get("restart", {}).get("title", "")
            assert "frigate" not in title.lower(), (lang,title)
        for p in (root/"assets").glob("*-av01102.js"):
            assert "Restart Frigate" not in p.read_text(), p.name
        print("Verified restart in",len(langs),"native languages")
        print("NGINX IMAGE SMOKE: actual Ingress URL rewrite, JS asset, logo and both panels verified")
    finally:
        proc.terminate()
        proc.wait(timeout=10)
