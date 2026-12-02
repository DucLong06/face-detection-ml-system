#!/usr/bin/env python3
"""Drift -> retrain -> canary loop (plan v3, T4) redrawn in the editorial grammar of overview.py.

Content source: newplans/diagrams/v3/v3-03-drift-retrain-canary.mmd (+ the old .drawio/.png).
Style: icon-only nodes (no card rects), action-labeled arrows (the retrain steps carry no numbers),
the human gate drawn as a persona with its Keycloak role chip.

usage: v3_03_drift.py <diagram-design-skill-dir> <icon-png-dir> <build-dir> <v3-dir>
writes <build-dir>/drift-retrain-canary.html, <v3-dir>/v3-03-drift-retrain-canary.{svg,png}
env:   DIAGRAM_AVOID_RE  optional regex; logo PNGs are re-deflated until their base64 does not match it
"""
import base64
import io
import os
import pathlib
import re
import shutil
import subprocess
import sys

from PIL import Image

SKILL, ICONS, BUILD, V3 = (pathlib.Path(a) for a in sys.argv[1:5])
BUILD.mkdir(parents=True, exist_ok=True)

PAPER, INK, MUTED, SOFT, ACCENT, LINK = "#f5f5f5", "#2d3142", "#4f5d75", "#5a6580", "#bf4520", "#2e5aa8"
ZP, ZF = "#f1f1f2", "#f3eeec"   # paper under a plain zone wash / under the focal wash
SANS, MONO = "'Geist', sans-serif", "'Geist Mono', monospace"
W, H = 1500, 890

TEMPLATE = (SKILL / "assets/template.html").read_text()
ICONS_MD = (SKILL / "references/primitive-icons.md").read_text()
used_icons = {}
AVOID = re.compile(os.environ["DIAGRAM_AVOID_RE"], re.I) if os.environ.get("DIAGRAM_AVOID_RE") else None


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
        # Same guard as v3_06_deployment.py: a text scan of the output also reads the base64 payload,
        # so re-deflate a logo until its payload does not match DIAGRAM_AVOID_RE.
        for opts in [dict(optimize=True)] + [dict(compress_level=n) for n in range(9, 0, -1)]:
            buf = io.BytesIO()
            im.save(buf, "PNG", **opts)
            b64 = base64.b64encode(buf.getvalue()).decode()
            if not (AVOID and AVOID.search(b64)):
                break
        assert not (AVOID and AVOID.search(b64)), key
        used_icons[key] = b64
    return (f'\n        <image x="{x}" y="{y}" width="{size}" height="{size}" '
            f'href="data:image/png;base64,{used_icons[key]}"/>')


def stroke(name, x, y, size=36, col=INK):
    return (f'\n        <g transform="translate({x} {y}) scale({size / 24:g})" fill="none" stroke="{col}" '
            f'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{stroke_icon(name)}</g>')


STY = {
    "main": (MUTED, "1.2", "arrow", ""),
    "data": (LINK, "1.3", "arrow-link", ""),
    "support": (MUTED, "1", "arrow", ' stroke-dasharray="4,3"'),
    "drift": (ACCENT, "1.4", "arrow-accent", ""),
    "drift-dash": (ACCENT, "1.1", "arrow-accent", ' stroke-dasharray="4,3"'),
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


def lane(x, y, w, h, label, focal=False):
    fill, stroke_, tcol = "rgba(45,49,66,0.02)", "rgba(45,49,66,0.22)", SOFT
    if focal:
        fill, stroke_, tcol = "rgba(191,69,32,0.04)", "rgba(191,69,32,0.40)", ACCENT
    return f"""
        <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" stroke="{stroke_}" stroke-width="0.8"/>
        <text x="{x + 12}" y="{y + h - 10}" fill="{tcol}" font-size="8" font-weight="600" font-family="{MONO}" letter-spacing="0.14em">{label}</text>"""


# ------------------------------------------------------------------ zones + keycloak boundary
Z = lane(32, 136, 360, 552, "SERVING · KSERVE CPU")
Z += lane(464, 136, 1004, 150, "DRIFT DETECTION · HOURLY CRONJOB", focal=True)
Z += lane(472, 328, 996, 360, "RETRAIN WORKFLOW · ARGO WORKFLOWS")
Z += f"""
        <line x1="40" y1="106" x2="{W - 32}" y2="106" stroke="{ACCENT}" stroke-opacity="0.55" stroke-width="1" stroke-dasharray="2,3"/>
        <line x1="860" y1="94" x2="860" y2="106" stroke="{ACCENT}" stroke-opacity="0.55" stroke-width="1"/>"""

# ------------------------------------------------------------------ people + entry points
node(92, 24, "test", "Drift injector", "blur · noise · downscale", kind="stroke")
persona(212, 24, "API client", "user")
node(520, 24, "bucket", "Gold snapshot", "reference from T1", kind="stroke", tint="#b8860b")
node(860, 24, "keycloak", "Keycloak", "SSO · issues roles")

# ------------------------------------------------------------------ nodes
node(212, 170, "istio", "Gateway + HTTPRoute", "weighted 95/5")
node(132, 320, "kserve", "stable IS", "@champion 95%")
node(292, 320, "kserve", "candidate IS", "@challenger 5%")
node(212, 480, "bucket", "S3 feature log", "hourly Parquet", kind="stroke", tint=SOFT)

node(520, 170, "evidently", "Evidently", "CronJob vs Gold ref")
node(700, 170, "prometheus", "Pushgateway", "drift_score")
node(880, 170, "prometheus", "Prometheus", "rule FaceDriftHigh")
node(1060, 170, "prometheus", "Alertmanager", "webhook receiver")
node(1240, 170, "argo", "Argo Events API", "WorkflowEventBinding")

node(560, 380, "nvidia", "gpu-guard", "free the one GPU")
node(740, 380, "lakefs", "snapshot", "lakeFS commit + Iceberg id")
node(920, 380, "pytorch", "train", "GPU · logs to MLflow")
node(1100, 380, "mlflow", "eval gate", "mAP50 vs @champion")
node(1280, 380, "onnx", "export ONNX", "cosign sign-blob")
node(1280, 540, "mlflow", "MLflow registry", "@challenger · @champion")
node(1100, 540, "kserve", "deploy candidate", "bot commits 5% weight")
node(920, 540, "prometheus", "analyze", "PromQL error + p95")
persona(740, 540, "Human gate", "ml-engineer")
node(560, 540, "istio", "promote or roll back", "weight 100 · @champion")
N[-1] += ('\n        <text x="560" y="613" fill="' + MUTED + '" font-size="8" font-family="' + MONO + '" '
          'text-anchor="middle">or revert the canary commit</text>')  # O3: name the rollback outcome too

# ------------------------------------------------------------------ connectors + labels
E = L = ""
# traffic into serving
E += edge("M 92,98 V 180 Q 92,188 100,188 H 186", "support")
L += vlabel(92, 140, "INJECT DRIFT", bg=PAPER)
E += edge("M 212,98 V 164", "data")
L += vlabel(212, 140, "POST IMAGE", LINK, bg=PAPER)
E += edge("M 196,240 V 272 Q 196,280 188,280 H 140 Q 132,280 132,288 V 314", "data")
E += edge("M 228,240 V 272 Q 228,280 236,280 H 284 Q 292,280 292,288 V 314", "data")
L += vlabel(132, 300, "95%", LINK, side="left")
L += vlabel(292, 300, "5%", LINK)
# features out of serving into the detector
E += edge("M 132,392 V 490 Q 132,498 140,498 H 186", "drift-dash")
L += vlabel(132, 445, "LOG FEATURE ROW", ACCENT)
E += edge("M 238,498 H 440 Q 448,498 448,490 V 196 Q 448,188 456,188 H 494", "drift-dash")
L += hlabel(360, 498, "HOURLY BATCH", ACCENT)
E += edge("M 520,98 V 164", "support")
L += vlabel(520, 134, "REFERENCE WINDOW", bg=PAPER)
# detection chain
for x0, x1, text in [(520, 700, "DRIFT SCORE"), (700, 880, "SCRAPE"), (880, 1060, "FIRE AFTER 10M"), (1060, 1240, "WEBHOOK")]:
    E += edge(f"M {x0 + 26},188 H {x1 - 26}", "drift")
    L += hlabel((x0 + x1) / 2, 188, text, ACCENT, bg=ZF)
E += edge("M 1240,242 V 304 Q 1240,312 1232,312 H 568 Q 560,312 560,320 V 374", "drift")
L += hlabel(900, 312, "TRIGGER RETRAIN", ACCENT, bg=PAPER)
# retrain workflow, row A left to right, row B right to left
for x0, x1, text in [(560, 740, "GPU FREED"), (740, 920, "TRAIN ON SNAPSHOT"), (920, 1100, "EVALUATE"), (1100, 1280, "IF BETTER")]:
    E += edge(f"M {x0 + 26},398 H {x1 - 26}")
    L += hlabel((x0 + x1) / 2, 398, text)
E += edge("M 1280,452 V 534")
L += vlabel(1280, 493, "REGISTER @CHALLENGER")
for x0, x1, text in [(1280, 1100, "PULL @CHALLENGER"), (1100, 920, "MEASURE CANARY"), (920, 740, "SUSPEND FOR REVIEW"), (740, 560, "APPROVE")]:
    E += edge(f"M {x0 - 26},558 H {x1 + 26}")
    L += hlabel((x0 + x1) / 2, 558, text)
# back into serving
E += edge("M 1100,612 V 632 Q 1100,640 1092,640 H 300 Q 292,640 292,632 V 398")
L += hlabel(860, 640, "ROLL OUT 5%")
E += edge("M 534,558 H 424 Q 416,558 416,550 V 196 Q 416,188 408,188 H 238")
L += hlabel(479, 558, "SET WEIGHT 100", bg=PAPER)
L += hlabel(1180, 126, "KEYCLOAK SSO · user CALLS THE API · ml-engineer APPROVES", ACCENT, bg=PAPER)

# ------------------------------------------------------------------ roles + legend
roles = [("user", "POST /detect through the gateway", "never sees the canary split"),
         ("ml-engineer", "approves promote or rollback", "resumes the suspended workflow"),
         ("data-engineer", "owns the Gold reference window", "the baseline Evidently compares to"),
         ("admin", "Argo Workflows UI, policies", "port-forward on the host, no VPN")]
R = f"""
        <text x="40" y="732" fill="{MUTED}" font-size="8" font-weight="600" font-family="{MONO}" letter-spacing="0.18em">KEYCLOAK ROLES · WHO CAN MOVE THE LOOP</text>"""
for i, (role, l1, l2) in enumerate(roles):
    x = 40 + i * 300
    R += f"""
        <line x1="{x}" y1="744" x2="{x + 270}" y2="744" stroke="rgba(191,69,32,0.45)" stroke-width="1"/>
        <text x="{x}" y="762" fill="{ACCENT}" font-size="10" font-weight="600" font-family="{MONO}">{role}</text>
        <text x="{x}" y="778" fill="{INK}" font-size="9.5" font-family="{SANS}">{l1}</text>
        <text x="{x}" y="792" fill="{MUTED}" font-size="9.5" font-family="{SANS}">{l2}</text>"""

G = f"""
        <line x1="40" y1="820" x2="{W - 32}" y2="820" stroke="rgba(45,49,66,0.10)" stroke-width="0.8"/>
        <text x="40" y="836" fill="{MUTED}" font-size="8" font-family="{MONO}" letter-spacing="0.18em">LEGEND</text>"""
x = 40
for kind, text in [("data", "Live traffic"), ("drift", "Drift detection"), ("main", "Retrain workflow step"),
                   ("support", "Test input, reference data"), ("sso", "Keycloak SSO boundary")]:
    if kind == "sso":
        G += f'\n        <line x1="{x}" y1="858" x2="{x + 28}" y2="858" stroke="{ACCENT}" stroke-opacity="0.55" stroke-width="1" stroke-dasharray="2,3"/>'
    else:
        s_, w_, mk, dash = STY[kind]
        G += f'\n        <line x1="{x}" y1="858" x2="{x + 28}" y2="858" stroke="{s_}" stroke-width="{w_}"{dash} marker-end="url(#{mk})"/>'
    tx = x + 36
    G += f'\n        <text x="{tx}" y="861" fill="{MUTED}" font-size="9" font-family="{SANS}">{text}</text>'
    x = int((tx + len(text) * 5.4 + 32 + 3) // 4 * 4)

# ------------------------------------------------------------------ assemble, export svg, screenshot png
body = (Z + "\n\n        <!-- Connectors -->" + E + "\n\n        <!-- Action labels -->" + L
        + "\n\n        <!-- People and tools (icon only) -->" + "".join(N) + "\n\n        <!-- Roles -->" + R
        + "\n\n        <!-- Legend -->" + G)

slug, out_name = "drift-retrain-canary", "v3-03-drift-retrain-canary"
title = "Closed loop: drift fires a retrain, a human gates the promote"
desc = ("T4 closed loop of the face detection MLOps platform: the stable KServe predictor logs a feature row per "
        "request, an hourly Evidently CronJob compares it with the Gold reference and pushes drift_score, Prometheus fires "
        "FaceDriftHigh, Alertmanager triggers the Argo retrain workflow, the candidate takes 5% of traffic, an ml-engineer "
        "approves, and the HTTPRoute weight is promoted to 100 or rolled back.")
html = TEMPLATE
html = html.replace("<title>Diagram</title>", f"<title>{title} · Face Detection ML System</title>")
html = html.replace("[Type] · Diagram Design", "Drift loop · Face Detection ML System · plan v3")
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
