#!/usr/bin/env python3
"""System overview (plan v3) redrawn with the diagram-design grammar.

Content source: newplans/diagrams/icons/overview_v3_builder.py (zones, nodes, edges,
numbered steps). Style: diagram-design skin (paper, ink, hairlines, orthogonal
connectors, masked labels, legend strip) plus the repo drawing guide (zones as
swimlanes, real tool logos, numbered badges, gate-on-transform, corridor rails).

usage: overview.py <diagram-design-skill-dir> <icon-png-dir> <out-dir>
env:   DIAGRAM_AVOID_RE  optional regex; logo PNGs are re-deflated until their base64 does not match it
"""
import base64
import io
import os
import pathlib
import re
import sys

from PIL import Image

SKILL, ICONS, OUT = (pathlib.Path(a) for a in sys.argv[1:4])
OUT.mkdir(parents=True, exist_ok=True)

PAPER, INK, MUTED, SOFT, ACCENT, LINK = "#f5f5f5", "#2d3142", "#4f5d75", "#5a6580", "#bf4520", "#2e5aa8"
ZP, ZF = "#f1f1f2", "#f3eeec"   # paper under a plain zone wash / under the focal zone wash
SANS, MONO = "'Geist', sans-serif", "'Geist Mono', monospace"
W, H = 1600, 1232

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

    def bg(q):
        return q[3] > 0 and min(q[0], q[1], q[2]) >= 240

    seen = set()
    stack = [(x, y) for x in range(w) for y in (0, h - 1)] + [(x, y) for y in range(h) for x in (0, w - 1)]
    while stack:
        x, y = stack.pop()
        if (x, y) in seen or not (0 <= x < w and 0 <= y < h) or not bg(px[x, y]):
            continue
        seen.add((x, y))
        px[x, y] = (255, 255, 255, 0)
        stack += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
    return im


def logo_def(key):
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
    return f"logo-{key}"


def logo(key, x, y, size=32):
    logo_def(key)
    return (f'\n        <image x="{x}" y="{y}" width="{size}" height="{size}" '
            f'href="data:image/png;base64,{used_icons[key]}"/>')


STY = {
    "main": (MUTED, "1.2", "arrow", ""),
    "data": (LINK, "1.2", "arrow-link", ""),
    "drift": (ACCENT, "1.4", "arrow-accent", ""),
    "drift-dash": (ACCENT, "1.1", "arrow-accent", ' stroke-dasharray="4,3"'),
    "support": (MUTED, "1", "arrow", ' stroke-dasharray="4,3"'),
}


def edge(d, kind="main", marker=True):
    stroke, width, mk, dash = STY[kind]
    m = f' marker-end="url(#{mk})"' if marker else ""
    return f'\n        <path d="{d}" fill="none" stroke="{stroke}" stroke-width="{width}"{dash}{m}/>'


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



N = []   # node markup


def node(cx, y, icon, name, cap="", kind="logo", tint=None, small=False):
    """Icon-only node: no card, just the logo with its name and a mono caption."""
    size = 28 if small else 36
    s = ""
    if kind == "logo":
        s += logo(icon, cx - size // 2, y, size)
    else:
        col = tint or INK
        sc = size / 24
        s += (f'\n        <g transform="translate({cx - size // 2} {y}) scale({sc:g})" fill="none" stroke="{col}" '
              f'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{stroke_icon(icon)}</g>')
    ny, cy_, fs, cs = (y + 42, y + 53, 9.5, 7.5) if small else (y + 50, y + 62, 11, 8)
    s += (f'\n        <text x="{cx}" y="{ny}" fill="{INK}" font-size="{fs}" font-weight="600" '
          f'font-family="{SANS}" text-anchor="middle">{name}</text>')
    if cap:
        s += (f'\n        <text x="{cx}" y="{cy_}" fill="{MUTED}" font-size="{cs}" font-family="{MONO}" '
              f'text-anchor="middle">{cap}</text>')
    N.append(s)


def persona(cx, y, name, role, chip_col=ACCENT):
    s = (f'\n        <g transform="translate({cx - 18} {y}) scale(1.5)" fill="none" stroke="{INK}" stroke-width="1.4" '
         f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{stroke_icon("user")}</g>')
    s += (f'\n        <text x="{cx}" y="{y + 50}" fill="{INK}" font-size="11" font-weight="600" font-family="{SANS}" '
          f'text-anchor="middle">{name}</text>')
    w = int((len(role) * 5.0 + 14 + 3) // 4 * 4)
    s += (f'\n        <rect x="{cx - w / 2:g}" y="{y + 56}" width="{w}" height="13" rx="2" fill="none" '
          f'stroke="{chip_col}" stroke-opacity="0.55" stroke-width="0.8"/>')
    s += (f'\n        <text x="{cx}" y="{y + 65.5}" fill="{chip_col}" font-size="8" font-family="{MONO}" '
          f'text-anchor="middle">{role}</text>')
    N.append(s)


def lane(x, y, w, h, label, focal=False):
    fill, stroke, tcol = "rgba(45,49,66,0.02)", "rgba(45,49,66,0.14)", SOFT
    if focal:
        fill, stroke, tcol = "rgba(191,69,32,0.04)", "rgba(191,69,32,0.40)", ACCENT
    return f"""
        <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" stroke="{stroke}" stroke-width="0.8"/>
        <text x="{x + 12}" y="{y + h - 10}" fill="{tcol}" font-size="8" font-weight="600" font-family="{MONO}" letter-spacing="0.14em">{label}</text>"""


# ------------------------------------------------------------------ frame, lanes, bars
Z = f"""
        <rect x="296" y="120" width="1272" height="920" rx="10" fill="none" stroke="rgba(45,49,66,0.34)" stroke-width="1" stroke-dasharray="7,5"/>
        <text x="312" y="1028" fill="{SOFT}" font-size="8" font-weight="600" font-family="{MONO}" letter-spacing="0.14em">SINGLE-NODE K3S CLUSTER · ISTIO AMBIENT: MTLS BETWEEN EVERY POD</text>"""
Z += lane(32, 136, 240, 548, "DELIVERY · CI/CD")
Z += lane(312, 136, 320, 548, "DATA · LAKEHOUSE (T1)")
Z += lane(648, 136, 280, 548, "TRAIN (T2 · GPU)")
Z += lane(944, 136, 280, 548, "SERVING (T3 · CPU)")
Z += lane(1256, 136, 296, 548, "OBSERVE + DRIFT LOOP (T4)", focal=True)
# orchestration bar
Z += f"""
        <rect x="312" y="732" width="944" height="64" rx="8" fill="rgba(45,49,66,0.05)" stroke="rgba(45,49,66,0.30)" stroke-width="1"/>"""
# keycloak boundary + every-workload bracket + storage shelf bracket
Z += f"""
        <line x1="320" y1="106" x2="1552" y2="106" stroke="{ACCENT}" stroke-opacity="0.55" stroke-width="1" stroke-dasharray="2,3"/>
        <line x1="580" y1="94" x2="580" y2="106" stroke="{ACCENT}" stroke-opacity="0.55" stroke-width="1"/>
        <path d="M 456,818 V 812 H 1400 V 818" fill="none" stroke="rgba(45,49,66,0.45)" stroke-width="1"/>
        <path d="M 336,588 V 582 H 608 V 588" fill="none" stroke="rgba(45,49,66,0.45)" stroke-width="1"/>"""

# ------------------------------------------------------------------ people
persona(132, 24, "Engineers", "GitHub PR", MUTED)
persona(412, 24, "Data engineer", "data-engineer")
node(580, 24, "keycloak", "Keycloak", "SSO · issues roles")
persona(748, 24, "Data scientist", "data-scientist")
persona(1076, 24, "API client", "user")
persona(1240, 24, "ML engineer", "ml-engineer")
persona(1474, 24, "Data analyst", "data-analyst")
persona(132, 884, "Admin", "admin")

# ------------------------------------------------------------------ nodes
node(132, 176, "github", "GitHub", "monorepo")
node(132, 280, "githubactions", "GitHub Actions", "build + test")
node(132, 384, "grype", "Grype", "fails on critical CVE")
node(132, 488, "github", "GHCR", "image + SBOM")
node(132, 592, "cosign", "cosign", "keyless signature")
node(132, 980, "server", "VPS", "restic backup", kind="stroke")

node(412, 176, "file", "WIDER FACE", "batch dataset", kind="stroke")
node(412, 280, "bucket", "Bronze", "S3 raw", kind="stroke", tint="#8c6d3f")
node(412, 384, "bucket", "Silver", "S3 refined", kind="stroke", tint=SOFT)
node(412, 488, "bucket", "Gold", "Iceberg tables", kind="stroke", tint="#b8860b")  # same gold bucket as v3-02
node(352, 590, "lakefs", "lakeFS", "versions data", small=True)
node(432, 590, "seaweedfs", "SeaweedFS", "S3 objects", small=True)
node(512, 590, "lakekeeper", "Lakekeeper", "Iceberg catalog", small=True)
node(592, 590, "cnpg", "CloudNativePG", "SQL backends", small=True)

node(748, 176, "pytorch", "PyTorch", "+ Ultralytics · GPU job")
node(868, 176, "optuna", "Optuna", "HPO")
node(748, 300, "onnx", "ONNX export", "+ cosign sign")
node(748, 424, "mlflow", "MLflow 3", "registry · aliases")
node(700, 560, "nvidia", "Remote GPU", "manual lane")
node(796, 560, "colab", "Colab Pro", "manual burst")

node(1076, 176, "istio", "Gateway + HTTPRoute", "weighted 95/5")
node(1000, 320, "kserve", "candidate IS", "@challenger 5%")
node(1152, 320, "kserve", "stable IS", "@champion 95%")
node(1076, 440, "kserve", "KServe Standard", "reconciles both IS")
node(1076, 580, "certmanager", "cert-manager", "TLS issuer")

node(1330, 320, "evidently", "Evidently", "current vs Gold ref")
node(1474, 320, "grafana", "Grafana", "dashboards")
node(1330, 430, "prometheus", "Pushgateway", "drift_score")
node(1330, 540, "prometheus", "Prometheus", "rule FaceDriftHigh")
node(1474, 540, "prometheus", "Alertmanager", "routes the alert")

node(372, 884, "argocd", "Argo CD", "pull GitOps")
node(532, 884, "kyverno", "Kyverno CEL", "admission policy")
node(692, 884, "sealedsecrets", "sealed-secrets", "git secrets")
node(880, 900, "opentelemetry", "OTel Collector", "telemetry entry")
node(1060, 852, "loki", "Loki", "logs")
node(1060, 950, "jaeger", "Jaeger v2", "traces")

# orchestration bar content
B = logo("argo", 326, 750, 28)
B += f"""
        <text x="364" y="759" fill="{INK}" font-size="12" font-weight="600" font-family="{SANS}">Argo Workflows</text>
        <text x="468" y="759" fill="{MUTED}" font-size="8.5" font-family="{MONO}">orchestrates every job: CronWorkflow data jobs · train and retrain · canary steps · suspend for the human gate</text>
        <text x="364" y="777" fill="{SOFT}" font-size="8.5" font-family="{MONO}">retrain: gpu-guard › snapshot (lakeFS commit + Iceberg) › train › eval gate › export ONNX › deploy 5% › analyze › approve › promote or roll back</text>"""

# ------------------------------------------------------------------ connectors
E = ""
# people -> entry points
E += edge("M 132,98 V 170")
E += edge("M 412,98 V 170")
E += edge("M 748,98 V 170")
E += edge("M 1076,98 V 170")
E += edge("M 1240,98 V 732")
E += edge("M 1474,98 V 314")
E += edge("M 158,902 H 346")                                                               # on the host only, no VPN
# delivery
E += edge("M 132,246 V 274")
E += edge("M 132,350 V 378")
E += edge("M 132,454 V 482")
E += edge("M 132,558 V 586")
E += edge("M 158,506 H 296", "support")                                                      # images pulled into the cluster
E += edge("M 106,194 H 32 Q 24,194 24,202 V 812 Q 24,820 32,820 H 364 Q 372,820 372,828 V 878", "support")  # manifests
E += edge("M 398,902 H 506")
E += edge("M 532,878 V 814")
E += edge("M 692,878 V 814", "support")
E += edge("M 296,998 H 158", "support")
# data
E += edge("M 412,246 V 274", "data")
E += edge("M 412,350 V 378", "data")
E += edge("M 412,454 V 482", "data")
E += edge("M 412,560 V 580", "data")
E += edge("M 438,506 H 632 Q 640,506 640,498 V 202 Q 640,194 648,194 H 722", "data")
# train
E += edge("M 842,194 H 774", "support")
E += edge("M 748,246 V 294")
E += edge("M 748,370 V 418")
E += edge("M 700,554 V 528 Q 700,520 708,520 H 728 Q 736,520 736,512 V 496", "support")
E += edge("M 796,554 V 528 Q 796,520 788,520 H 768 Q 760,520 760,512 V 496", "support")
E += edge("M 774,442 H 928 Q 936,442 936,434 V 346 Q 936,338 944,338 H 974")
# serving
E += edge("M 1060,246 V 272 Q 1060,280 1052,280 H 1008 Q 1000,280 1000,288 V 314")
E += edge("M 1092,246 V 272 Q 1092,280 1100,280 H 1144 Q 1152,280 1152,288 V 314")
E += edge("M 1060,434 V 412 Q 1060,404 1052,404 H 1008 Q 1000,404 1000,396 V 392", "support")
E += edge("M 1092,434 V 412 Q 1092,404 1100,404 H 1144 Q 1152,404 1152,396 V 392", "support")
E += edge("M 1076,574 V 512", "support")
# drift loop
E += edge("M 1178,338 H 1232 a 8,8 0 0,1 16,0 H 1304", "drift-dash")
E += edge("M 1330,390 V 424", "drift")
E += edge("M 1330,500 V 534", "drift")
E += edge("M 1356,566 H 1448", "drift")
E += edge("M 1474,612 V 756 Q 1474,764 1466,764 H 1256", "drift")
E += edge("M 1356,548 H 1412 Q 1420,548 1420,540 V 346 Q 1420,338 1428,338 H 1448", "support")
# orchestration
E += edge("M 560,732 V 684", "support")
E += edge("M 880,732 V 684", "support")
E += edge("M 1180,732 V 684", "support")
# telemetry
E += edge("M 880,814 V 894")
E += edge("M 906,910 H 968 Q 976,910 976,902 V 878 Q 976,870 984,870 H 1034")
E += edge("M 906,926 H 968 Q 976,926 976,934 V 960 Q 976,968 984,968 H 1034")
E += edge("M 1086,870 H 1520 Q 1528,870 1528,862 V 338 Q 1528,330 1520,330 H 1500", "support")
E += edge("M 1086,968 H 1536 Q 1544,968 1544,960 V 354 Q 1544,346 1536,346 H 1500", "support")

L = ""
L += vlabel(132, 150, "OPEN PR")
L += vlabel(412, 150, "SCHEDULE INGEST")
L += vlabel(748, 150, "LAUNCH TRAINING")
L += vlabel(1076, 150, "POST IMAGE")
L += vlabel(1474, 150, "VIEW DASHBOARDS", side="left", bg=ZF)
L += vlabel(1240, 708, "APPROVE PROMOTE", bg=PAPER)
L += hlabel(252, 902, "PORT-FORWARD", bg=PAPER)
L += vlabel(132, 260, "RUN CI")
L += vlabel(132, 364, "SCAN IMAGE")
L += vlabel(132, 468, "PUSH IF CLEAN")
L += vlabel(132, 572, "SIGN DIGEST")
L += hlabel(218, 506, "PULL IMAGES")
L += hlabel(200, 820, "PULL MANIFESTS", bg=PAPER)
L += hlabel(452, 902, "APPLY MANIFESTS", bg=PAPER)
L += vlabel(532, 846, "ADMIT SIGNED ONLY", bg=PAPER)
L += vlabel(692, 846, "DECRYPT SECRETS", bg=PAPER)
L += hlabel(227, 998, "NIGHTLY BACKUP", bg=PAPER)
L += vlabel(412, 260, "INGEST BATCH", LINK)
L += vlabel(412, 364, "DUCKDB JOB · GX #1", LINK)
L += vlabel(412, 468, "DUCKDB JOB · GX #2", LINK)
L += vlabel(412, 570, "STORED + VERSIONED", LINK)
L += hlabel(535, 506, "TRAIN ON SNAPSHOT", LINK)
L += hlabel(808, 194, "TRIALS")
L += vlabel(748, 270, "EVAL VS @CHAMPION")
L += vlabel(748, 394, "REGISTER @CHALLENGER")
L += vlabel(796, 536, "FILE HANDOFF")
L += hlabel(851, 442, "DEPLOY @CHALLENGER")
L += vlabel(1000, 300, "5%", side="left")
L += vlabel(1152, 300, "95%")
L += vlabel(1076, 543, "WEBHOOK TLS CERTS")
L += hlabel(1205, 338, "FEATURES", ACCENT)
L += vlabel(1330, 407, "DRIFT SCORE", ACCENT, bg=ZF)
L += vlabel(1330, 517, "SCRAPE", ACCENT, bg=ZF)
L += hlabel(1402, 600, "FIRE 10M", ACCENT, bg=ZF)
L += vlabel(1420, 440, "QUERY", bg=ZF)
L += hlabel(1365, 764, "ALERT EVENT", ACCENT, bg=PAPER)
L += vlabel(560, 708, "CRON: INGEST + JOBS", side="left", bg=PAPER)
L += vlabel(880, 708, "RUN TRAIN STEPS", side="left", bg=PAPER)
L += vlabel(1180, 708, "SET CANARY WEIGHT", side="left", bg=PAPER)
L += vlabel(880, 852, "LOGS + TRACES", bg=PAPER)
L += hlabel(1009, 870, "LOGS", bg=PAPER)
L += hlabel(1009, 968, "TRACES", bg=PAPER)
L += hlabel(1300, 870, "QUERY", bg=PAPER)
L += hlabel(1300, 968, "QUERY", bg=PAPER)
L += hlabel(1180, 832, "EVERY WORKLOAD IN THE CLUSTER", SOFT, bg=PAPER)
L += hlabel(916, 126, "KEYCLOAK SSO · THE ROLE DECIDES WHAT OPENS", ACCENT, bg=PAPER)

# ------------------------------------------------------------------ role panel + legend
roles = [("user", "inference API only", "POST /detect through the gateway"),
         ("data-analyst", "read Gold tables", "Grafana dashboards"),
         ("data-engineer", "ingest + medallion jobs", "lakeFS versions, Iceberg catalog"),
         ("data-scientist", "launch training, Optuna trials", "MLflow runs, read Gold"),
         ("ml-engineer", "KServe serving, Evidently, MLflow", "approves promote or rollback"),
         ("admin", "everything, on the host only", "port-forward: Argo CD, Keycloak, policies")]
R = f"""
        <text x="32" y="1070" fill="{MUTED}" font-size="8" font-weight="600" font-family="{MONO}" letter-spacing="0.18em">KEYCLOAK ROLES · WHAT EACH ONE OPENS</text>"""
for i, (role, l1, l2) in enumerate(roles):
    x = 32 + i * 256
    R += f"""
        <line x1="{x}" y1="1082" x2="{x + 232}" y2="1082" stroke="rgba(191,69,32,0.45)" stroke-width="1"/>
        <text x="{x}" y="1100" fill="{ACCENT}" font-size="10" font-weight="600" font-family="{MONO}">{role}</text>
        <text x="{x}" y="1116" fill="{INK}" font-size="9.5" font-family="{SANS}">{l1}</text>
        <text x="{x}" y="1130" fill="{MUTED}" font-size="9.5" font-family="{SANS}">{l2}</text>"""

G = f"""
        <line x1="32" y1="1160" x2="{W - 32}" y2="1160" stroke="rgba(45,49,66,0.10)" stroke-width="0.8"/>
        <text x="32" y="1176" fill="{MUTED}" font-size="8" font-family="{MONO}" letter-spacing="0.18em">LEGEND</text>"""
x = 32
for kind, text in [("main", "Action or control flow"), ("data", "Data flow"), ("drift", "Drift loop"),
                   ("support", "Pull, query, trigger, file handoff"), ("sso", "Keycloak SSO boundary")]:
    if kind == "sso":
        G += f'\n        <line x1="{x}" y1="1198" x2="{x + 28}" y2="1198" stroke="{ACCENT}" stroke-opacity="0.55" stroke-width="1" stroke-dasharray="2,3"/>'
    else:
        stroke, width, mk, dash = STY[kind]
        G += f'\n        <line x1="{x}" y1="1198" x2="{x + 28}" y2="1198" stroke="{stroke}" stroke-width="{width}"{dash} marker-end="url(#{mk})"/>'
    tx = x + 36
    G += f'\n        <text x="{tx}" y="1201" fill="{MUTED}" font-size="9" font-family="{SANS}">{text}</text>'
    x = int((tx + len(text) * 5.4 + 32 + 3) // 4 * 4)

# ------------------------------------------------------------------ animated packets
def _path_len(d):
    """Rough length of an orthogonal path (Q beziers approximated by chord * 1.08)."""
    total = 0.0
    cx = cy = None
    for cmd, vals in re.findall(r"([MHVLQC])\s*((?:-?[\d.]+[, ]+)*-?[\d.]+)", d):
        nums = [float(v) for v in re.split(r"[ ,]+", vals.strip())] if vals else []
        if cmd == "M":
            if cx is not None:
                total += ((nums[0]-cx)**2 + (nums[1]-cy)**2) ** .5
            cx, cy = nums[0], nums[1]
        elif cmd == "H":
            total += abs(nums[0]-cx); cx = nums[0]
        elif cmd == "V":
            total += abs(nums[0]-cy); cy = nums[0]
        elif cmd in "QL" and len(nums) >= 4:
            x1, y1, x2, y2 = nums[:4]
            total += 1.08 * ((x2-cx)**2 + (y2-cy)**2) ** .5
            cx, cy = x2, y2
        elif cmd == "a":
            total += 16; cx += nums[-2]
    return total


FLOWS = [
    (MUTED, 70, ["M 132,98 V 170", "M 132,246 V 274", "M 132,350 V 378",
                 "M 132,454 V 482", "M 132,558 V 586"]),
    (LINK, 90, ["M 412,98 V 170", "M 412,246 V 274", "M 412,350 V 378", "M 412,454 V 482",
                "M 438,506 H 632 Q 640,506 640,498 V 202 Q 640,194 648,194 H 722"]),
    (MUTED, 70, ["M 748,98 V 170", "M 748,246 V 294", "M 748,370 V 418",
                 "M 774,442 H 928 Q 936,442 936,434 V 346 Q 936,338 944,338 H 974"]),
    (MUTED, 70, ["M 1076,98 V 170",
                 "M 1060,246 V 272 Q 1060,280 1052,280 H 1008 Q 1000,280 1000,288 V 314",
                 "M 1092,246 V 272 Q 1092,280 1100,280 H 1144 Q 1152,280 1152,288 V 314"]),
    (ACCENT, 50, ["M 1178,338 H 1232 Q 1240,338 1240,346 H 1304", "M 1330,390 V 424",
                  "M 1330,500 V 534", "M 1356,566 H 1448",
                  "M 1474,612 V 756 Q 1474,764 1466,764 H 1256"]),
]

def _shift(d, dx, dy):
    """Shift every coordinate of an M/H/V/Q/L path by (-dx,-dy); animateMotion is additive."""
    out = []
    for cmd, vals in re.findall(r"([MHVLQ])\s*((?:-?[\d.]+[, ]+)*-?[\d.]+)", d):
        nums = [float(v) for v in re.split(r"[ ,]+", vals.strip())] if vals else []
        if cmd == "H":
            nums = [nums[0] - dx]
        elif cmd == "V":
            nums = [nums[0] - dy]
        else:
            nums = [v - (dy if i % 2 else dx) for i, v in enumerate(nums)]
        out.append(cmd + " " + " ".join(f"{v:g}" for v in nums))
    return " ".join(out)


FL = '\n        <!-- Animated packets: a dot travels each main flow, hand to hand -->'
for col, speed, edges in FLOWS:
    lens = [_path_len(d) for d in edges]
    T = sum(lens) / speed + 1.4          # cycle = travel time + breathing pause
    cum = 0.0
    for d, ln in zip(edges, lens):
        dur = ln / speed
        t0, t1 = cum / T, min((cum + dur) / T, 0.999)
        cum += dur
        x0, y0 = (float(v) for v in re.match(r"^\s*M\s*([\d.-]+)[ ,]+([\d.-]+)", d).groups())
        d_rel = _shift(d, x0, y0)
        FL += f'''
        <circle r="3" cx="{x0:g}" cy="{y0:g}" fill="{col}" opacity="0">
            <animateMotion dur="{T:.2f}s" repeatCount="indefinite" calcMode="linear"
                keyPoints="0;0;1" keyTimes="0;{t0:.4f};{t1:.4f}" path="{d_rel}"/>
            <animate attributeName="opacity" calcMode="discrete" values="0;1;0"
                keyTimes="0;{t0:.4f};{t1:.4f}" dur="{T:.2f}s" repeatCount="indefinite"/>
        </circle>'''

body = ("\n        <!-- Cluster frame, lanes, bars -->" + Z + "\n\n        <!-- Connectors -->" + E
        + "\n\n        <!-- Action labels -->" + L + "\n\n        <!-- People and tools (icon only) -->" + "".join(N)
        + "\n\n        <!-- Orchestration bar -->" + B + "\n\n        <!-- Animated packets -->" + FL
        + "\n\n        <!-- Roles -->" + R + "\n\n        <!-- Legend -->" + G)

slug = "system-overview"
title = "Who does what: people, roles and the closed loop"
desc = ("System overview of the face detection MLOps platform: engineers deliver through CI and pull GitOps, a data engineer "
        "feeds the medallion lakehouse, a data scientist launches training, clients call the canary-served model, drift "
        "alerts trigger Argo Workflows to retrain, and an ML engineer approves the promote; Keycloak roles gate each entry.")
html = TEMPLATE
html = html.replace("<title>Diagram</title>", f"<title>{title} · Face Detection ML System</title>")
html = html.replace("[Type] · Diagram Design", "Architecture · Face Detection ML System · plan v3")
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
(OUT / f"{slug}.html").write_text(html)
print("wrote", OUT / f"{slug}.html", len(html) // 1024, "KB,", len(N), "nodes")
