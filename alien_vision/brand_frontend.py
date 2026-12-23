"""Rebrand the exact pinned Frigate frontend, without rebuilding npm on HA."""
from pathlib import Path
import json
import re

ROOT = Path("/opt/frigate/web")
OLD = "M130 446.5C131.6 459.3 145 468 137 470C129 472 94 406.5 86 378.5C78 350.5 73.5 319 75.5 301C77.4999 283 181 255 181 247.5C181 240 147.5 247 146 241C144.5 235 171.3 238.6 178.5 229C189.75 214 204 216.5 213 208.5C222 200.5 233 170 235 157C237 144 215 129 209 119C203 109 222 102 268 83C314 64 460 22 462 27C464 32 414 53 379 66C344 79 287 104 287 111C287 118 290 123.5 288 139.5C286 155.5 285.76 162.971 282 173.5C279.5 180.5 277 197 282 212C286 224 299 233 305 235C310 235.333 323.8 235.8 339 235C358 234 385 236 385 241C385 246 344 243 344 250C344 257 386 249 385 256C384 263 350 260 332 260C317.6 260 296.333 259.333 287 256L285 263C281.667 263 274.7 265 267.5 265C258.5 265 258 268 241.5 268C225 268 230 267 215 266C200 265 144 308 134 322C124 336 130 370 130 385.5C130 399.428 128 430.5 130 446.5Z"
NEW = "M24 256 Q112 88 256 88 Q400 88 488 256 Q400 424 256 424 Q112 424 24 256 Z M76 256 Q148 382 256 382 Q364 382 436 256 Q364 130 256 130 Q148 130 76 256 Z M256 158 A98 98 0 1 1 256 354 A98 98 0 1 1 256 158 Z M256 202 A54 54 0 1 0 256 310 A54 54 0 1 0 256 202 Z M256 230 A26 26 0 1 1 256 282 A26 26 0 1 1 256 230 Z"

def brand(root):
    from PIL import Image, ImageDraw
    count = 0
    for p in root.rglob("*.js"):
        if not p.is_file():
            continue
        data = p.read_bytes()
        n = data.count(OLD.encode())
        if n:
            p.write_bytes(data.replace(OLD.encode(), NEW.encode()))
            count += n
    if not count:
        raise RuntimeError("Pinned frontend logo not found; refusing unknown build")
    print(f"ALIEN VISION: replaced {count} embedded logo paths")

    # Raster artwork for OS launchers and browser fallback.
    im = Image.new("RGBA", (512, 512), (0,0,0,0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0,0,511,511), radius=100, fill="#0b1520")
    def curve(a,b,c,steps=80):
        return [((1-t)**2*a[0]+2*(1-t)*t*b[0]+t*t*c[0],
                 (1-t)**2*a[1]+2*(1-t)*t*b[1]+t*t*c[1]) for t in (i/steps for i in range(steps+1))]
    def eye(left, top, right, bottom):
        return curve(left,top,right)+curve(right,bottom,left)
    # Use the same two quadratic segments per half as the SVG.
    outer = curve((24,256),(112,88),(256,88))+curve((256,88),(400,88),(488,256))+curve((488,256),(400,424),(256,424))+curve((256,424),(112,424),(24,256))
    inner = curve((76,256),(148,130),(256,130))+curve((256,130),(364,130),(436,256))+curve((436,256),(364,382),(256,382))+curve((256,382),(148,382),(76,256))
    d.polygon(outer,fill="#56d9ff")
    d.polygon(inner,fill="#0b1520")
    d.ellipse((158,158,354,354),fill="#56d9ff")
    d.ellipse((202,202,310,310),fill="#0b1520")
    d.ellipse((202,202,310,310),fill="#09151e")
    d.polygon([(256,207),(302,285),(210,285)],fill="#52e5ff")
    d.ellipse((241,241,271,271),fill="#e1faff")
    for x0,x1 in ((22,49),(463,490)):
        for y in (190,322):
            d.line((x0,y,x1,y),fill="#52e5ff",width=13)
    for size in (16,32,96,180,192,512):
        im.resize((size,size),Image.Resampling.LANCZOS).save(root/f"alien-vision-{size}.png")
    im.save(root/"alien-vision.ico",sizes=[(16,16),(32,32),(48,48)])
    for p in root.glob("*.html"):
        if p.name in ("alien-vision-import.html", "alien-vision-performance.html", "alien-vision-agents.html", "alien-vision-settings.html", "alien-vision-plates.html", "alien-vision-events.html", "alien-vision-objects.html", "alien-vision-neural.html", "alien-vision-scanner.html", "alien-vision-audio.html", "alien-vision-sd.html", "alien-vision-cameras.html", "alien-vision-history.html", "alien-vision-docs.html", "alien-vision-ha.html"):
            continue
        s = p.read_text()
        s = re.sub(r"<title>[^<]*</title>","<title>ALIEN VISION</title>",s,flags=re.I)
        # Replace favicon links only; retain stylesheet, scripts and manifest.
        s = re.sub(r'<link\b[^>]*\brel=["\'](?:icon|apple-touch-icon|mask-icon)["\'][^>]*>',"",s,flags=re.I)
        tags = '<link rel="icon" type="image/svg+xml" href="/BASE_PATH/alien-vision.svg"><link rel="apple-touch-icon" href="/BASE_PATH/alien-vision-180.png">'
        s = s.replace("</head>",tags+"</head>",1)
        if p.name == "index.html":
            link = '<script src="/BASE_PATH/assets/av-tapo-panel-0189.js" defer></script><script src="/BASE_PATH/assets/av-vendor-panel-0189.js" defer></script><script src="/BASE_PATH/assets/av-sidebar-01121.js" defer></script><script src="/BASE_PATH/assets/av-face-review-01119.js" defer></script><script src="/BASE_PATH/assets/av-sensor-osd-0179.js" defer></script><script src="/BASE_PATH/assets/av-live-tracks-01123.js" defer></script>'
            if "</body>" not in s:
                raise RuntimeError("Pinned frontend body not found")
            s = s.replace("</body>", link + "</body>", 1)
            s = s.replace("<head>", '<head><script src="/BASE_PATH/assets/av-aspect-0141.js"></script>', 1)
        p.write_text(s)
    for p in root.rglob("*.webmanifest"):
        data=json.loads(p.read_text())
        data["name"]=data["short_name"]="ALIEN VISION"
        for icon in data.get("icons",[]):
            size=icon.get("sizes","192x192").split("x")[0]
            if size in ("16","32","96","180","192","512"):
                icon["src"]=f"/BASE_PATH/alien-vision-{size}.png"
                icon["type"]="image/png"
        p.write_text(json.dumps(data,ensure_ascii=False,indent=2))
    brand_locales(root)
    brand_native_restart_literals(root)

def brand_locales(root):
    """Brand all installed locale values and collect exact old restart labels."""
    replacements = {"Restart Frigate": "Restart ALIEN VISION"}
    count = 0
    for p in sorted((root / "locales").rglob("*.json")):
        data = json.loads(p.read_text(encoding="utf-8"))
        updated = rebrand_locale_values(data)
        if p.name == "common.json":
            old = data.get("menu", {}).get("restart")
            if isinstance(old, str) and old:
                new = re.sub(r"frigate", "ALIEN VISION", old, flags=re.I)
                if "ALIEN VISION" not in new:
                    new = new.rstrip() + " ALIEN VISION"
                updated["menu"]["restart"] = new
                if old != new and re.search("frigate", old, re.I):
                    replacements[old] = new
                count += 1
        if p.name == "dialog.json" and isinstance(data.get("restart"), dict):
            def restart_values(v):
                if isinstance(v, dict):
                    return {k: restart_values(x) for k, x in v.items()}
                if isinstance(v, str):
                    new = re.sub("frigate", "ALIEN VISION", v, flags=re.I)
                    if new != v:
                        replacements[v] = new
                    return new
                return v
            updated["restart"] = restart_values(data["restart"])
        if updated != data:
            p.write_text(json.dumps(updated, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if not count:
        raise RuntimeError("No native restart locales found")
    # Exact legacy strings for the browser fallback; no translations of API keys.
    sidebar = root / "assets" / "av-sidebar-01121.js"
    marker = "/* AV_LOCALE_RESTART_MAP */"
    source = sidebar.read_text(encoding="utf-8")
    if source.count(marker) != 1:
        raise RuntimeError("Missing restart map injection point")
    sidebar.write_text(source.replace(marker, "\n".join(
        "legacyLabels.set(" + json.dumps(k, ensure_ascii=False) + "," +
        json.dumps(v, ensure_ascii=False) + ");" for k, v in replacements.items()
    )), encoding="utf-8")
    print("ALIEN VISION: restart branded in", count, "locale namespaces")


def brand_native_restart_literals(root):
    """Fix compiled English fallbacks; leave identifiers and upstream credits intact."""
    replacements = {
        "Restart Frigate": "Restart ALIEN VISION",
        "Are you sure you want to restart Frigate?": "Are you sure you want to restart ALIEN VISION?",
        "This will briefly stop Frigate while it restarts.": "This will briefly stop ALIEN VISION while it restarts.",
        "Frigate is Restarting": "ALIEN VISION is Restarting",
    }
    count = 0
    for p in (root / "assets").rglob("*.js"):
        if p.name.startswith("av-"):
            continue
        old = p.read_text(encoding="utf-8")
        new = old
        for a, b in replacements.items():
            count += new.count(a)
            new = new.replace(a, b)
        # i18next HTTP backend may cache translations independently of JS.
        new = new.replace("locales/{{lng}}/{{ns}}.json", "locales/{{lng}}/{{ns}}.json?v=av01102")
        if new != old:
            p.write_text(new, encoding="utf-8")
    print("ALIEN VISION: replaced", count, "compiled restart fallback strings")


def product_text(value):
    """Translate display prose, not external brands, code, identifiers or links."""
    protected = re.compile(
        r"""https?://[^\s<>"']+|(?:[A-Za-z]+://)[^\s<>"']+|<code\b[^>]*>.*?</code>|</?[A-Za-z][^>]*>|"""
        r"""`[^`]*`|\{\{[^}]+\}\}|Frigate(?:\s+Plus\b|\s*,\s*Inc\.|\s*™|\+)|"""
        r"""(?<![\w])Frigate(?:[-_/][\w./-]+|\.[a-z0-9]+)|"""
        r"""(?:[\w.-]+[/_])Frigate\b""",
        re.IGNORECASE | re.DOTALL,
    )
    product = re.compile(r"(?<![\w/_.-])(?:Frigate|FRIGATE)(?: NVR)?(?![\w/_-]|\.[a-z0-9])")
    parts = []
    pos = 0
    for m in protected.finditer(value):
        parts.extend((product.sub("ALIEN VISION", value[pos:m.start()]), m.group()))
        pos = m.end()
    parts.append(product.sub("ALIEN VISION", value[pos:]))
    return "".join(parts)


def rebrand_locale_values(value, path=()):
    if isinstance(value, dict):
        return {k: rebrand_locale_values(v, (*path, k)) for k, v in value.items()}
    if isinstance(value, list):
        return [rebrand_locale_values(v, path) for v in value]
    if not isinstance(value, str):
        return value
    # This is an upstream version check, not the signed ALIEN VISION updater.
    if path == ("telemetry", "version_check", "description"):
        return value
    return product_text(value)



if __name__=="__main__":
    brand(ROOT)
