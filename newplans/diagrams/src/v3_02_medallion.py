#!/usr/bin/env python3
"""Data medallion (plan v3, T1) redrawn in the editorial grammar of overview.py.

Content source: newplans/diagrams/v3/v3-02-data-medallion.mmd (+ the old .drawio/.png).
Style: icon-only nodes (no card rects), action-labeled arrows (no numbered badges),
personas with Keycloak role chips, zone washes only behind groups.

usage: v3_02_medallion.py <diagram-design-skill-dir> <icon-png-dir> <build-dir> <v3-dir>
writes <build-dir>/data-medallion.html, <v3-dir>/v3-02-data-medallion.{svg,png}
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
W, H = 1500, 850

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
    "data": (LINK, "1.3", "arrow-link", ""),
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


def persona(cx, y, name, role):
    s = stroke("user", cx - 18, y, 36)
    s += (f'\n        <text x="{cx}" y="{y + 50}" fill="{INK}" font-size="11" font-weight="600" font-family="{SANS}" '
          f'text-anchor="middle">{name}</text>')
    w = int((len(role) * 5.0 + 14 + 3) // 4 * 4)
    s += (f'\n        <rect x="{cx - w / 2:g}" y="{y + 56}" width="{w}" height="13" rx="2" fill="none" '
          f'stroke="{ACCENT}" stroke-opacity="0.55" stroke-width="0.8"/>')
    s += (f'\n        <text x="{cx}" y="{y + 65.5}" fill="{ACCENT}" font-size="8" font-family="{MONO}" '
          f'text-anchor="middle">{role}</text>')
    N.append(s)


def lane(x, y, w, h, label):
    return f"""
        <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="rgba(45,49,66,0.02)" stroke="rgba(45,49,66,0.22)" stroke-width="0.8"/>
        <text x="{x + 12}" y="{y + h - 10}" fill="{SOFT}" font-size="8" font-weight="600" font-family="{MONO}" letter-spacing="0.14em">{label}</text>"""


# ------------------------------------------------------------------ zones + keycloak boundary
Z = lane(40, 136, 1236, 316, "MEDALLION · T1")
Z += lane(180, 496, 900, 128, "DATA PLATFORM · ALWAYS ON")
Z += f"""
        <line x1="40" y1="106" x2="{W - 32}" y2="106" stroke="{ACCENT}" stroke-opacity="0.55" stroke-width="1" stroke-dasharray="2,3"/>
        <line x1="600" y1="94" x2="600" y2="106" stroke="{ACCENT}" stroke-opacity="0.55" stroke-width="1"/>"""

# ------------------------------------------------------------------ people
persona(90, 24, "Data engineer", "data-engineer")
node(600, 24, "keycloak", "Keycloak", "SSO · issues roles")
persona(1384, 24, "Data scientist", "data-scientist")
persona(1384, 568, "Data analyst", "data-analyst")

# ------------------------------------------------------------------ nodes
node(780, 150, "argo", "Argo CronWorkflow", "schedules every job")
node(90, 300, "file", "WIDER FACE", "raw images + labels", kind="stroke")
node(250, 300, "lakefs", "lakeFS", "branch per ingest")
node(420, 300, "bucket", "Bronze", "Iceberg · raw manifest", kind="stroke", tint="#8c6d3f")
node(600, 300, "duckdb", "DuckDB job · GX #1", "validate + dedupe")
node(780, 300, "bucket", "Silver", "Iceberg · validated", kind="stroke", tint=SOFT)
node(960, 300, "duckdb", "DuckDB job · GX #2", "quality rules")
node(1140, 300, "bucket", "Gold", "Iceberg · manifest + stats", kind="stroke", tint="#b8860b")
node(250, 516, "seaweedfs", "SeaweedFS", "S3 objects · HDD")
node(780, 516, "lakekeeper", "Lakekeeper", "Iceberg REST catalog")
node(960, 516, "cnpg", "CloudNativePG", "catalog DB · SSD")
node(1384, 180, "pytorch", "T2 training", "lakeFS commit + snapshot id")
node(1384, 300, "evidently", "Evidently", "drift reference window")
node(1384, 420, "duckdb", "DuckDB", "time-travel SQL")

# ------------------------------------------------------------------ connectors + labels
E = L = ""
# people
E += edge("M 90,98 V 294")
L += vlabel(90, 150, "DOWNLOAD + ACCEPT LICENCE", bg=PAPER)
E += edge("M 1384,98 V 174")
L += vlabel(1384, 140, "LAUNCH TRAINING", side="left", bg=PAPER)
E += edge("M 1384,562 V 494")
L += vlabel(1384, 532, "RUN SQL", side="left", bg=PAPER)
# medallion main row (data)
for x0, x1, text in [(90, 250, "COMMIT INGEST"), (250, 420, "PYICEBERG LOAD"), (420, 600, "READ RAW"),
                     (600, 780, "WRITE IF PASS"), (780, 960, "READ SILVER"), (960, 1140, "WRITE IF PASS")]:
    E += edge(f"M {x0 + 26},318 H {x1 - 26}", "data")
    L += hlabel((x0 + x1) / 2, 318, text, LINK)
# orchestration
E += edge("M 754,168 H 608 Q 600,168 600,176 V 294", "support")
E += edge("M 806,168 H 952 Q 960,168 960,176 V 294", "support")
L += hlabel(680, 168, "SCHEDULE")
L += hlabel(880, 168, "SCHEDULE")
# storage + catalog wiring
E += edge("M 250,372 V 510", "support")
L += vlabel(250, 440, "STORE OBJECTS")
E += edge("M 420,372 V 452 Q 420,460 428,460 H 780", "support", marker=False)
E += edge("M 1140,372 V 452 Q 1140,460 1132,460 H 780", "support", marker=False)
E += edge("M 780,372 V 510", "support")
L += vlabel(780, 486, "REGISTER TABLES", bg=PAPER)
E += edge("M 806,534 H 934", "support")
L += hlabel(870, 534, "STORE METADATA")
# Gold distribution bus to the consumers
E += edge("M 1166,318 H 1232 Q 1240,318 1240,310 V 206 Q 1240,198 1248,198 H 1358", "data")
E += edge("M 1166,318 H 1358", "data")
E += edge("M 1166,318 H 1232 Q 1240,318 1240,326 V 430 Q 1240,438 1248,438 H 1358", "data")
L += hlabel(1303, 198, "PIN SNAPSHOT", LINK, bg=PAPER)
L += hlabel(1303, 318, "DRIFT REF", LINK, bg=PAPER)
L += hlabel(1303, 438, "TIME TRAVEL", LINK, bg=PAPER)
L += hlabel(1000, 126, "KEYCLOAK SSO · THE ROLE DECIDES WHO RUNS, TRAINS OR READS", ACCENT, bg=PAPER)

# ------------------------------------------------------------------ roles + legend
roles = [("data-engineer", "download, commit, run jobs", "lakeFS branches, Argo CronWorkflow"),
         ("data-scientist", "train on a pinned snapshot", "reads Gold, never writes it"),
         ("data-analyst", "read Gold tables", "DuckDB time-travel SQL"),
         ("ml-engineer", "Evidently drift reference", "uses the Gold window")]
R = f"""
        <text x="40" y="672" fill="{MUTED}" font-size="8" font-weight="600" font-family="{MONO}" letter-spacing="0.18em">KEYCLOAK ROLES · WHO TOUCHES THE LAKEHOUSE</text>"""
for i, (role, l1, l2) in enumerate(roles):
    x = 40 + i * 300
    R += f"""
        <line x1="{x}" y1="684" x2="{x + 270}" y2="684" stroke="rgba(191,69,32,0.45)" stroke-width="1"/>
        <text x="{x}" y="702" fill="{ACCENT}" font-size="10" font-weight="600" font-family="{MONO}">{role}</text>
        <text x="{x}" y="718" fill="{INK}" font-size="9.5" font-family="{SANS}">{l1}</text>
        <text x="{x}" y="732" fill="{MUTED}" font-size="9.5" font-family="{SANS}">{l2}</text>"""
R += f"""
        <text x="1240" y="702" fill="{INK}" font-size="9.5" font-family="{SANS}">Each run pins git_sha · lakeFS commit</text>
        <text x="1240" y="716" fill="{INK}" font-size="9.5" font-family="{SANS}">· Iceberg snapshot_id in MLflow tags.</text>"""

G = f"""
        <line x1="40" y1="780" x2="{W - 32}" y2="780" stroke="rgba(45,49,66,0.10)" stroke-width="0.8"/>
        <text x="40" y="796" fill="{MUTED}" font-size="8" font-family="{MONO}" letter-spacing="0.18em">LEGEND</text>"""
x = 40
for kind, text in [("main", "Action by a person"), ("data", "Data flow (a GX gate guards each write)"),
                   ("support", "Schedule, store, register"), ("sso", "Keycloak SSO boundary")]:
    if kind == "sso":
        G += f'\n        <line x1="{x}" y1="818" x2="{x + 28}" y2="818" stroke="{ACCENT}" stroke-opacity="0.55" stroke-width="1" stroke-dasharray="2,3"/>'
    else:
        s_, w_, mk, dash = STY[kind]
        G += f'\n        <line x1="{x}" y1="818" x2="{x + 28}" y2="818" stroke="{s_}" stroke-width="{w_}"{dash} marker-end="url(#{mk})"/>'
    tx = x + 36
    G += f'\n        <text x="{tx}" y="821" fill="{MUTED}" font-size="9" font-family="{SANS}">{text}</text>'
    x = int((tx + len(text) * 5.4 + 32 + 3) // 4 * 4)

# ------------------------------------------------------------------ assemble, export svg, screenshot png
body = (Z + "\n\n        <!-- Connectors -->" + E + "\n\n        <!-- Action labels -->" + L
        + "\n\n        <!-- People and tools (icon only) -->" + "".join(N) + "\n\n        <!-- Roles -->" + R
        + "\n\n        <!-- Legend -->" + G)

slug, out_name = "data-medallion", "v3-02-data-medallion"
title = "Data medallion: Bronze to Gold, versioned and gated"
desc = ("T1 data flow of the face detection MLOps platform: a data engineer commits WIDER FACE into a lakeFS branch, "
        "DuckDB jobs scheduled by Argo CronWorkflow promote Bronze to Silver to Gold Iceberg tables behind two Great "
        "Expectations gates, Lakekeeper catalogs every table, and Gold feeds training, drift reference and SQL.")
html = TEMPLATE
html = html.replace("<title>Diagram</title>", f"<title>{title} · Face Detection ML System</title>")
html = html.replace("[Type] · Diagram Design", "Data · Face Detection ML System · plan v3")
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
