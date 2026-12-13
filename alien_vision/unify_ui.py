"""Install a single final theme layer in every ALIEN VISION HTML module."""
from pathlib import Path
import re
import sys

ROOT=Path("/opt/frigate/web")
VERSION="0167"
PAGES=("import","migration","monitor","performance","agents","cameras","history",
       "settings","plates","objects","scanner","audio","sd","update","neural","events")

def theme_html(text):
    text=re.sub(r'<link\b[^>]*\bhref=["\']\./assets/av-theme-\d+\.css["\'][^>]*>',"",text,flags=re.I)
    text=re.sub(r'<script\b[^>]*\bsrc=["\']\./assets/av-theme-\d+\.js["\'][^>]*>\s*</script>',"",text,flags=re.I)
    # Keep module descriptions, but remove obsolete per-module version labels.
    def heading(m):
        inner=re.sub(r"\s*[·•|]\s*v?0\.1\.\d+\b","",m.group(2))
        inner=re.sub(r"\bv0\.1\.\d+\b","v0.1.69",inner)
        inner=inner.replace("CONFIGURAÇÃO DAS CÂMARAS","Configuração das câmaras")
        return m.group(1)+inner+m.group(3)
    text=re.sub(r"(<(?:h1|small)\b[^>]*>)(.*?)(</(?:h1|small)>)",heading,text,flags=re.S|re.I)
    tags=('<link rel="stylesheet" href="./assets/av-native-tokens-0167.css">'
          '<link rel="stylesheet" href="./assets/av-theme-0167.css">'
          '<script src="./assets/av-theme-0167.js"></script>')
    if text.count("</head>")!=1:
        raise ValueError("Unexpected module head")
    return text.replace("</head>",tags+"</head>",1)

def install(root):
    assets=root/"assets"
    tokens=assets/"av-native-tokens-0167.css"
    # Isolate all native tokens from old module variable names, preserving theme definitions.
    raw=tokens.read_text()
    raw=re.sub(r"--([A-Za-z0-9_-]+)",r"--av-native-\1",raw)
    # Reuse the native Inter font files, when present in the pinned image.
    fonts=[]
    for weight,name in ((400,"Regular"),(500,"Medium"),(600,"SemiBold"),(700,"Bold")):
        matches=sorted(root.rglob("Inter-"+name+"*.woff2"))
        if matches:
            url="../"+matches[0].relative_to(root).as_posix()
            fonts.append('@font-face{font-family:Inter;font-style:normal;font-weight:%d;font-display:swap;src:url("%s") format("woff2")}'%(weight,url))
    tokens.write_text(raw+"\n"+"\n".join(fonts)+"\n")
    for page in PAGES:
        file=root/("alien-vision-"+page+".html")
        html=theme_html(file.read_text())
        assert html.count("av-theme-0167.css")==1 and html.count("av-theme-0167.js")==1
        assert html.index("av-theme-0167.css")>html.split("</head>",1)[0].lower().rfind("</style>")
        file.write_text(html)
    print("ALIEN VISION: unified theme installed for",len(PAGES),"modules; native font faces:",len(fonts))
if __name__=="__main__":
    install(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT)
