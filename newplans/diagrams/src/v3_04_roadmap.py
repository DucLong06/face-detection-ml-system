#!/usr/bin/env python3
"""Roadmap (plan v3, core path P0 -> T6b) redrawn in the editorial grammar of overview.py.

Content source: newplans/diagrams/v3/v3-04-roadmap-phases.mmd. T5 (RAG) and RAG-EXT are left out:
RAG is not part of the v3 build. Style: icon-only phase nodes, arrows labeled with the hand-off
each phase delivers (no numbered badges). No durations: the figure is meant for the final README.

usage: v3_04_roadmap.py <diagram-design-skill-dir> <icon-png-dir> <build-dir> <v3-dir>
writes <build-dir>/roadmap-phases.html, <v3-dir>/v3-04-roadmap-phases.{svg,png}
"""
import base64
import io
import pathlib
import re
import shutil
import subprocess
import sys

from PIL import Image

SKILL, ICONS, BUILD, V3 = (pathlib.Path(a) for a in sys.argv[1:5])
BUILD.mkdir(parents=True, exist_ok=True)

PAPER, INK, MUTED, SOFT, ACCENT, LINK = "#f5f5f5", "#2d3142", "#4f5d75", "#5a6580", "#bf4520", "#2e5aa8"
ZP = "#f1f1f2"   # paper under a plain zone wash
SANS, MONO = "'Geist', sans-serif", "'Geist Mono', monospace"
W, H = 1536, 486

TEMPLATE = (SKILL / "assets/template.html").read_text()
ICONS_MD = (SKILL / "references/primitive-icons.md").read_text()
used_icons = {}


def stroke_icon(name):
    m = re.search(r"^### %s\n.*?```svg\n<svg[^>]*>(.*?)</svg>" % re.escape(name), ICONS_MD, re.S | re.M)
    assert m, name
    return m.group(1).strip()


def debg(im):
    """Make the border-connected near-white background transparent."""
    im = im.convert("RGBA")
    w, h = im.size
    px = im.load()
    seen = set()
    stack = [(x, y) for x in range(w) for y in (0, h - 1)] + [(x, y) for y in range(h) for x in (0, w - 1)]
    while stack:
        x, y = stack.pop()
        if (x, y) in seen or not (0 <= x < w and 0 <= y < h):
            continue
        q = px[x, y]
        if not (q[3] > 0 and min(q[0], q[1], q[2]) >= 240):
            continue
        seen.add((x, y))
        px[x, y] = (255, 255, 255, 0)
        stack += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
    return im


def logo(key, x, y, size=36):
    if key not in used_icons:
        im = debg(Image.open(ICONS / f"{key}.png")).resize((96, 96), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, "PNG", optimize=True)
        used_icons[key] = base64.b64encode(buf.getvalue()).decode()
    return (f'\n        <image x="{x}" y="{y}" width="{size}" height="{size}" '
            f'href="data:image/png;base64,{used_icons[key]}"/>')


def stroke(name, x, y, size=36, col=INK):
    return (f'\n        <g transform="translate({x} {y}) scale({size / 24:g})" fill="none" stroke="{col}" '
            f'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{stroke_icon(name)}</g>')


STY = {
    "main": (MUTED, "1.2", "arrow", ""),
    "support": (MUTED, "1", "arrow", ' stroke-dasharray="4,3"'),
}


def edge(d, kind="main", marker=True):
    stroke_, width, mk, dash = STY[kind]
    m = f' marker-end="url(#{mk})"' if marker else ""
    return f'\n        <path d="{d}" fill="none" stroke="{stroke_}" stroke-width="{width}"{dash}{m}/>'


def lw(text):
    return int((len(text) * 5.6 + 12 + 3) // 4 * 4)


def hlabel(cx, line_y, text, color=MUTED, bg=ZP):
    w = lw(text)
    return f'''
        <rect x="{cx - w / 2:g}" y="{line_y - 20}" width="{w}" height="12" rx="2" fill="{bg}"/>
        <text x="{cx:g}" y="{line_y - 11}" fill="{color}" font-size="8" font-family="{MONO}" text-anchor="middle" letter-spacing="0.08em">{text}</text>'''


def vlabel(seg_x, mid_y, text, color=MUTED, side="right", bg=ZP):
    w = lw(text)
    x = seg_x + 8 if side == "right" else seg_x - 8 - w
    return f'''
        <rect x="{x}" y="{mid_y - 6}" width="{w}" height="12" rx="2" fill="{bg}"/>
        <text x="{x + w / 2:g}" y="{mid_y + 3}" fill="{color}" font-size="8" font-family="{MONO}" text-anchor="middle" letter-spacing="0.08em">{text}</text>'''


N = []


def node(cx, y, icon, name, cap="", kind="logo", tint=None):
    """Icon-only node: no card, just the logo with a bold name and a mono caption."""
    if kind == "logo":
        s = logo(icon, cx - 18, y)
    else:
        s = stroke(icon, cx - 18, y, 36, tint or INK)
    s += (f'\n        <text x="{cx}" y="{y + 50}" fill="{INK}" font-size="11" font-weight="600" '
          f'font-family="{SANS}" text-anchor="middle">{name}</text>')
    if cap:
        s += (f'\n        <text x="{cx}" y="{y + 62}" fill="{MUTED}" font-size="8" font-family="{MONO}" '
              f'text-anchor="middle">{cap}</text>')
    N.append(s)




def lane(x, y, w, h, label, dashed=False):
    dash = ' stroke-dasharray="7,5"' if dashed else ""
    fill = "none" if dashed else "rgba(45,49,66,0.02)"
    return f"""
        <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" stroke="rgba(45,49,66,0.22)" stroke-width="0.8"{dash}/>
        <text x="{x + 12}" y="{y + h - 10}" fill="{SOFT}" font-size="8" font-weight="600" font-family="{MONO}" letter-spacing="0.14em">{label}</text>"""


# ------------------------------------------------------------------ phases
PHASES = [  # (id, icon, kind, caption lines, label on the outgoing arrow)
    ("P0", "file", "stroke", ["A1 sign-off", "spikes S1-S6", "fix guide traps"], "A1 SIGNED OFF"),
    ("T0a", "k3s", "logo", ["k3s + Argo CD", "Istio ambient", "face-detect chart"], "CLUSTER UP"),
    ("T6a", "prometheus", "logo", ["Prometheus + OTel", "Loki + Jaeger v2"], "TELEMETRY ON"),
    ("T0b", "kyverno", "logo", ["Kyverno CEL", "mTLS STRICT", "sealed-secrets", "Keycloak SSO"], "CLUSTER HARDENED"),
    ("T1", "bucket", "stroke", ["SeaweedFS + CNPG", "lakeFS + Lakekeeper", "Bronze › Silver › Gold"], "GOLD READY"),
    ("T2", "mlflow", "logo", ["MLflow 3", "train on pinned wheels", "ONNX + cosign"], "MODEL SIGNED"),
    ("T3", "kserve", "logo", ["KServe Standard", "weighted HTTPRoute"], "CANARY LIVE"),
    ("T4", "evidently", "logo", ["drift loop", "human gate"], "LOOP CLOSED"),
    ("T6b", "backup", "stroke", ["restic + restore drill", "dashboards"], None),
]
EXT_FROM = {"T1", "T2", "T3", "T6b"}
X0, DX, Y = 104, 166, 100

Z = lane(32, 56, W - 64, 210, "CORE PATH · EACH PHASE ENDS WITH ITS EXIT TEST")
Z += lane(32, 310, W - 64, 92, "OPT-IN EXERCISES · -EXT PROFILES, ANY TIME AFTER THEIR PHASE", dashed=True)
E = L = ""
for i, (pid, icon, kind, lines, out) in enumerate(PHASES):
    cx = X0 + i * DX
    node(cx, Y, icon, pid, kind=kind)
    if pid == "T4":
        N[-1] = N[-1].replace(f'fill="{INK}" font-size="11"', f'fill="{ACCENT}" font-size="11"')
        N.append(f'''
        <text x="{cx}" y="{Y - 18}" fill="{ACCENT}" font-size="8" font-weight="600" font-family="{MONO}" text-anchor="middle" letter-spacing="0.14em">MILESTONE</text>''')
    for j, ln in enumerate(lines):
        N.append(f'\n        <text x="{cx}" y="{Y + 62 + j * 11}" fill="{MUTED}" font-size="8" font-family="{MONO}" text-anchor="middle">{ln}</text>')
    if out:
        E += edge(f"M {cx + 26},{Y + 18} H {cx + DX - 30}")
        L += hlabel(cx + DX / 2, Y + 18, out)
    if pid in EXT_FROM:
        E += edge(f"M {cx},{Y + 116} V 304", "support")
        L += vlabel(cx, 286, "OPT IN", bg=PAPER)

# opt-in chips (RAG-EXT is left out on purpose: RAG is not part of the v3 build)
x = 52
for item in ["DATA-STREAM", "DATA-GOV", "DATA-EXT", "TRAIN-EXT", "SERVE-EXT", "OBS-EXT", "SEC-EXT", "remote GPU lane"]:
    w = int(len(item) * 5.6 + 16)
    N.append(f'''
        <rect x="{x}" y="334" width="{w}" height="16" rx="2" fill="none" stroke="rgba(79,93,117,0.55)" stroke-width="0.8"/>
        <text x="{x + w / 2:g}" y="345" fill="{MUTED}" font-size="8" font-family="{MONO}" text-anchor="middle" letter-spacing="0.06em">{item}</text>''')
    x += w + 14

G = f"""
        <line x1="40" y1="426" x2="{W - 32}" y2="426" stroke="rgba(45,49,66,0.10)" stroke-width="0.8"/>
        <text x="40" y="442" fill="{MUTED}" font-size="8" font-family="{MONO}" letter-spacing="0.18em">LEGEND</text>"""
x = 40
for kind, text in [("main", "Next phase starts once this one passes its exit test"),
                   ("support", "Unlocks an opt-in exercise"), ("milestone", "Milestone (T4): the closed drift loop")]:
    if kind == "milestone":
        G += f'\n        <rect x="{x}" y="459" width="28" height="10" rx="2" fill="rgba(191,69,32,0.10)" stroke="{ACCENT}" stroke-width="0.8"/>'
    else:
        s_, w_, mk, dash = STY[kind]
        G += f'\n        <line x1="{x}" y1="464" x2="{x + 28}" y2="464" stroke="{s_}" stroke-width="{w_}"{dash} marker-end="url(#{mk})"/>'
    tx = x + 36
    G += f'\n        <text x="{tx}" y="467" fill="{MUTED}" font-size="9" font-family="{SANS}">{text}</text>'
    x = int((tx + len(text) * 5.4 + 32 + 3) // 4 * 4)

# ------------------------------------------------------------------ assemble, export svg, screenshot png
body = (Z + "\n\n        <!-- Connectors -->" + E + "\n\n        <!-- Action labels -->" + L
        + "\n\n        <!-- People and tools (icon only) -->" + "".join(N)
        + "\n\n        <!-- Legend -->" + G)

slug, out_name = "roadmap-phases", "v3-04-roadmap-phases"
title = "Roadmap: nine phases to a closed drift loop"
desc = ("Core roadmap of the face detection MLOps platform plan v3: P0 sign-off, T0a cluster, T6a telemetry, T0b "
        "hardening, T1 lakehouse, T2 training, T3 serving, T4 closed drift loop milestone and T6b backup, "
        "with opt-in -EXT exercises unlocked by T1, T2, T3 and T6b.")
html = TEMPLATE
html = html.replace("<title>Diagram</title>", f"<title>{title} · Face Detection ML System</title>")
html = html.replace("[Type] · Diagram Design", "Roadmap · Face Detection ML System · plan v3")
html = html.replace("<h1>[Diagram title]</h1>", f"<h1>{title}</h1>")
html = html.replace("[diagram-slug]", slug)
html = html.replace(f'<title id="{slug}-title">[Diagram title]</title>', f'<title id="{slug}-title">{title}</title>')
html = html.replace("[One sentence describing what the diagram shows]", desc)
html = html.replace('viewBox="0 0 960 600"', f'viewBox="0 0 {W} {H}"')
html = html.replace("min-width: 960px", f"min-width: {W}px")
html = html.replace(".frame { max-width: 1200px; width: 100%; }", f".frame {{ max-width: {W}px; width: 100%; }}")
html = re.sub(r"\n\s*<!-- Replace \[diagram-slug\].*?-->", "", html)
html = re.sub(r"\n\s*<!-- OPTIONAL: dot-pattern.*?-->\s*<!--.*?-->", "", html, flags=re.S)
html = re.sub(r"\n\s*<!-- <rect width=\"100%\" height=\"100%\" fill=\"url\(#dots\)\".*?-->", "", html)
marker = "<!-- Draw arrows first, then nodes. Replace with your content. -->"
assert marker in html
html = html.replace(marker, body.strip("\n"))
src = BUILD / f"{slug}.html"
src.write_text(html)

font = re.search(r'<link href="([^"]+)" rel="stylesheet">', html).group(1).replace("&", "&amp;")
svg = re.search(r"<svg .*?</svg>", html, re.S).group(0)
svg = svg.replace("<defs>", f"<defs><style>@import url('{font}');</style>", 1)
(V3 / f"{out_name}.svg").write_text(svg)

png = V3 / f"{out_name}.png"
chrome = shutil.which("google-chrome") or shutil.which("chromium")
r = subprocess.run([chrome, "--headless=new", "--no-sandbox", "--hide-scrollbars", "--force-device-scale-factor=2",
                    f"--window-size={W + 64},{H + 150}", "--virtual-time-budget=10000",
                    f"--screenshot={png}", src.resolve().as_uri()], capture_output=True, text=True, check=True)
print("wrote", src, len(html) // 1024, "KB,", len(N), "nodes")
print("wrote", V3 / f"{out_name}.svg", len(svg) // 1024, "KB")
print([ln for ln in r.stderr.splitlines() if "bytes written" in ln][-1])
