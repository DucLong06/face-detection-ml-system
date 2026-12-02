#!/usr/bin/env python3
"""Deployment view (plan v3): what runs where, who enters where, and what flows between namespaces.

Three nested places: outside the machine, the host OS, and the single-node k3s cluster
split by namespace. Namespaces marked "in git" are the ones bootstrap/ and apps/ define
today; "planned" ones come from newplans/phase-*.md and are fixed when the phase is built.

Style: icon-only nodes (no card rects), action-labeled arrows (no numbered badges),
dashed frames for real boundaries, zone washes only behind namespaces.

Every arrow is declared once through arrow(), with the node ids it leaves, enters and
passes through. After rendering, the script checks itself from that same data:
  - every node has at least one labelled arrow, or sits on the shared-platform shelf;
  - no connector runs through a text, an icon or another connector, no two texts overlap,
    no label background masks a lane or frame border (text boxes measured in Chrome), no two
    connectors cross, arrowheads sit at least 24px apart and side-by-side connectors 16px apart.

usage: v3_06_deployment.py <diagram-design-skill-dir> <icon-png-dir> <build-dir> <v3-dir>
writes <build-dir>/deployment.html, <v3-dir>/v3-06-deployment.{svg,png}
env:   DIAGRAM_AVOID_RE  optional regex; logo PNGs are re-deflated until their base64 does not match it
"""
import base64
import collections
import io
import json
import math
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
GITBG = "#efeff0"             # paper under the "in git" namespace wash
SANS, MONO = "'Geist', sans-serif", "'Geist Mono', monospace"
W, H = 1740, 1464

TEMPLATE = (SKILL / "assets/template.html").read_text()
ICONS_MD = (SKILL / "references/primitive-icons.md").read_text()
used_icons = {}
AVOID = re.compile(os.environ["DIAGRAM_AVOID_RE"], re.I) if os.environ.get("DIAGRAM_AVOID_RE") else None


# Drawn here because the skill's icon sheet has no "drive inside a backup loop".
LOCAL_ICONS = {"backup-loop": '<path d="M4 12a8 8 0 1 0 2.6 -5.9" /> <path d="M6.6 2.6v3.5h3.5" /> '
                              '<path d="M8.5 10.5a1 1 0 0 1 1 -1h5a1 1 0 0 1 1 1v3a1 1 0 0 1 -1 1h-5a1 1 0 0 1 -1 -1z" /> '
                              '<path d="M10.7 12l0 .01" />'}


def stroke_icon(name):
    if name in LOCAL_ICONS:
        return LOCAL_ICONS[name]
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
        # A case-insensitive text scan of the SVG also reads the base64 payload, so a random
        # three-letter hit in a logo can trip it: re-deflate until the payload is clean.
        for level in range(9, 0, -1):
            buf = io.BytesIO()
            im.save(buf, "PNG", compress_level=level)
            b64 = base64.b64encode(buf.getvalue()).decode()
            if not (AVOID and AVOID.search(b64)):
                break
        assert not (AVOID and AVOID.search(b64)), key
        used_icons[key] = b64
    ICON_BOXES.append((x, y, x + size, y + size))
    return (f'\n        <image x="{x}" y="{y}" width="{size}" height="{size}" '
            f'href="data:image/png;base64,{used_icons[key]}"/>')


def stroke(name, x, y, size=36, col=INK):
    ICON_BOXES.append((x, y, x + size, y + size))
    return (f'\n        <g transform="translate({x} {y}) scale({size / 24:g})" fill="none" stroke="{col}" '
            f'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{stroke_icon(name)}</g>')


STY = {
    "main": (MUTED, "1.2", "arrow", "", MUTED),
    "data": (LINK, "1.3", "arrow-link", "", LINK),
    "drift": (ACCENT, "1.4", "arrow-accent", "", ACCENT),
    "support": (MUTED, "1", "arrow", ' stroke-dasharray="4,3"', MUTED),
    "sso": (ACCENT, "1", "arrow-accent", ' stroke-dasharray="2,3" stroke-opacity="0.75"', ACCENT),
}

NODE = {}          # id -> display name, for the self-check
SHELF = {}         # id -> why it has no arrow
ARROWS = []        # dicts: label, src, dst, via, paths
ICON_BOXES = []    # (x0, y0, x1, y1)
LABEL_RECTS = []   # (label, x0, y0, x1, y1): the paper rect behind an arrow label
BORDERS = []       # (name, x0, y0, x1, y1): lane and frame outlines
N = []             # node markup
E = L = ""         # connectors, labels


def lw(text):
    return int((len(text) * 5.6 + 12 + 3) // 4 * 4)


def hlabel(cx, line_y, text, color=MUTED, bg=PAPER):
    w = lw(text)
    LABEL_RECTS.append((text, cx - w / 2, line_y - 20, cx + w / 2, line_y - 8))
    return f'''
        <rect x="{cx - w / 2:g}" y="{line_y - 20}" width="{w}" height="12" rx="2" fill="{bg}"/>
        <text x="{cx:g}" y="{line_y - 11}" fill="{color}" font-size="8" font-family="{MONO}" text-anchor="middle" letter-spacing="0.08em">{text}</text>'''


def vlabel(seg_x, mid_y, text, color=MUTED, side="right", bg=PAPER):
    w = lw(text)
    x = seg_x + 8 if side == "right" else seg_x - 8 - w
    LABEL_RECTS.append((text, x, mid_y - 6, x + w, mid_y + 6))
    return f'''
        <rect x="{x}" y="{mid_y - 6}" width="{w}" height="12" rx="2" fill="{bg}"/>
        <text x="{x + w / 2:g}" y="{mid_y + 3}" fill="{color}" font-size="8" font-family="{MONO}" text-anchor="middle" letter-spacing="0.08em">{text}</text>'''


def arrow(label, src, dst, d, kind="main", lab=None, via=(), bg=PAPER):
    """One labelled arrow. d is a path or a list of (path, has_arrowhead) for buses."""
    global E, L
    col, width, mk, dash, lcol = STY[kind]
    paths = [(d, True)] if isinstance(d, str) else d
    for p, head in paths:
        m = f' marker-end="url(#{mk})"' if head else ""
        E += f'\n        <path d="{p}" fill="none" stroke="{col}" stroke-width="{width}"{dash}{m}/>'
    if lab[0] == "h":
        L += hlabel(lab[1], lab[2], label, lcol, bg)
    else:
        L += vlabel(lab[1], lab[2], label, lcol, lab[3] if len(lab) > 3 else "right", bg)
    as_list = lambda v: [v] if isinstance(v, str) else list(v)
    a = dict(label=label, src=as_list(src), dst=as_list(dst), via=as_list(via), paths=[p for p, _ in paths],
             heads=[p for p, head in paths if head])
    for i in a["src"] + a["dst"] + a["via"]:
        assert i in NODE or i in GROUPS, i
    ARROWS.append(a)


GROUPS = {"every-pod": "bracket: every pod in every namespace"}


def node(nid, cx, y, icon, name, cap="", kind="logo", tint=None, cap2=""):
    """Icon-only node: no card, just the logo with a bold name and a mono caption."""
    NODE[nid] = name
    if kind == "logo":
        s = logo(icon, cx - 18, y)
    else:
        s = stroke(icon, cx - 18, y, 36, tint or INK)
    s += (f'\n        <text x="{cx}" y="{y + 50}" fill="{INK}" font-size="11" font-weight="600" '
          f'font-family="{SANS}" text-anchor="middle">{name}</text>')
    for dy, line in ((62, cap), (74, cap2)):
        if line:
            s += (f'\n        <text x="{cx}" y="{y + dy}" fill="{MUTED}" font-size="8" font-family="{MONO}" '
                  f'text-anchor="middle">{line}</text>')
    N.append(s)


def persona(nid, cx, y, name, role, chip_col=ACCENT):
    NODE[nid] = f"{name} [{role}]"
    s = stroke("user", cx - 18, y, 36)
    s += (f'\n        <text x="{cx}" y="{y + 50}" fill="{INK}" font-size="11" font-weight="600" font-family="{SANS}" '
          f'text-anchor="middle">{name}</text>')
    w = int((len(role) * 5.0 + 14 + 3) // 4 * 4)
    s += (f'\n        <rect x="{cx - w / 2:g}" y="{y + 56}" width="{w}" height="13" rx="2" fill="none" '
          f'stroke="{chip_col}" stroke-opacity="0.55" stroke-width="0.8"/>')
    s += (f'\n        <text x="{cx}" y="{y + 65.5}" fill="{chip_col}" font-size="8" font-family="{MONO}" '
          f'text-anchor="middle">{role}</text>')
    N.append(s)


def bar(nid, x, y, w, h, icon, name, cap, tx, fill, kind="logo"):
    """A wide node that several arrows land on or pass through (same shape as the v3-01 bar)."""
    NODE[nid] = name
    s = (f'\n        <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{fill}" '
         f'stroke="rgba(45,49,66,0.30)" stroke-width="1"/>')
    s += (logo if kind == "logo" else stroke)(icon, tx, y + (h - 22) // 2, 22)
    s += (f'\n        <text x="{tx + 30}" y="{y + h / 2 - 2:g}" fill="{INK}" font-size="11.5" font-weight="600" '
          f'font-family="{SANS}">{name}</text>')
    s += (f'\n        <text x="{tx + 30}" y="{y + h / 2 + 11:g}" fill="{MUTED}" font-size="8" '
          f'font-family="{MONO}">{cap}</text>')
    N.append(s)


NS_GIT = 'fill="rgba(45,49,66,0.03)" stroke="rgba(45,49,66,0.30)" stroke-width="0.8"'
NS_PLAN = 'fill="none" stroke="rgba(45,49,66,0.34)" stroke-width="0.8" stroke-dasharray="2,3"'


def ns(x, y, w, h, name, status, in_git, lx=12):
    """One namespace lane. The name is the real namespace string, so it stays lowercase."""
    BORDERS.append((name, x, y, x + w, y + h))
    return f"""
        <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" {NS_GIT if in_git else NS_PLAN}/>
        <text x="{x + lx}" y="{y + h - 22}" fill="{INK}" font-size="9" font-weight="600" font-family="{MONO}">{name}</text>
        <text x="{x + lx}" y="{y + h - 10}" fill="{SOFT}" font-size="7.5" font-family="{MONO}" letter-spacing="0.06em">{status}</text>"""


def frame(x, y, w, h, name):
    BORDERS.append((name, x, y, x + w, y + h))
    return (f'\n        <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="none" '
            f'stroke="rgba(45,49,66,0.34)" stroke-width="1" stroke-dasharray="7,5"/>')


def note(x, y, text, anchor="start"):
    return (f'\n        <text x="{x}" y="{y}" fill="{SOFT}" font-size="8" font-weight="600" font-family="{MONO}" '
            f'letter-spacing="0.14em" text-anchor="{anchor}">{text}</text>')


def small(x, y, text):
    return f'\n        <text x="{x}" y="{y}" fill="{SOFT}" font-size="8" font-family="{MONO}">{text}</text>'


# ------------------------------------------------------------------ frames + namespace lanes
OX, HX = 92, 290              # outside delivery column, host column
T = 24                        # top row: people and the demo tunnel
A1, A2 = 302, 422             # layer 1 node rows (entry UIs, telemetry)
B1, B2 = 588, 704             # layer 2 node rows (data plane, serving)
C1 = 910                      # layer 3 node row (cluster-wide services)
OFF = 1114                    # off-the-machine row

Z = frame(216, 150, 1492, 920, "host")
Z += frame(416, 204, 1276, 850, "cluster")
Z += note(232, 1046, "THE HOST · ONE MACHINE") + note(232, 1058, "THE DESKTOP STAYS USABLE")
Z += note(540, 1042, "K3S CLUSTER · ONE LANE = ONE NAMESPACE")
Z += note(1080, 46, "OUTSIDE THE MACHINE · THE CLUSTER ONLY DIALS OUT", "middle")
Z += note(1080, 60, "NO INBOUND PORT BY DEFAULT", "middle")
Z += note(930, 1136, "OFF THE MACHINE · NO NETWORK PATH INTO THE CLUSTER")

Z += ns(432, 286, 150, 120, "argocd", "in git", True)
Z += ns(594, 286, 340, 242, "argo", "planned", False)
Z += ns(946, 286, 510, 242, "observability", "in git · profile telemetry", True, lx=128)
Z += ns(1468, 286, 124, 120, "keycloak", "planned · profile SEC", False)

Z += ns(432, 572, 150, 238, "mlflow", "planned", False)
Z += ns(594, 572, 532, 238, "data", "planned", False)
Z += ns(1138, 572, 406, 238, "face-detection", "in git", True)
Z += ns(1556, 572, 120, 238, "istio-ingress", "in git", True)

Z += ns(850, 894, 130, 120, "kyverno", "planned", False)
Z += ns(992, 894, 130, 120, "kube-system", "k3s built-in", True)
Z += ns(1222, 894, 136, 120, "kserve", "planned", False)
Z += ns(1392, 894, 130, 120, "cert-manager", "in git", True)
Z += ns(1534, 894, 130, 120, "istio-system", "in git", True)

# brackets: "every pod" (arrows land on it) and the shared-platform shelf (arrows omitted)
Z += f"""
        <path d="M 870,852 V 846 H 1170 V 852" fill="none" stroke="rgba(45,49,66,0.45)" stroke-width="1"/>
        <path d="M 1392,884 V 878 H 1664 V 884" fill="none" stroke="rgba(45,49,66,0.45)" stroke-width="1"/>"""
Z += note(1392, 858, "SHARED PLATFORM · ARROWS OMITTED")
Z += small(1392, 870, "TLS certs for webhooks · mTLS between every pod")

# ------------------------------------------------------------------ people (role chip = Keycloak role)
persona("engineers", OX, T, "Engineers", "GitHub PR", MUTED)
persona("admin", 560, T, "Admin", "admin")
persona("data-engineer", 638, T, "Data engineer", "data-engineer")
persona("data-scientist", 747, T, "Data scientist", "data-scientist")
persona("ml-engineer", 856, T, "ML engineer", "ml-engineer")
persona("data-analyst", 1292, T, "Data analyst", "data-analyst")
persona("api-client", 1470, T, "API client", "user")

# ------------------------------------------------------------------ outside the machine
node("github", OX, A1, "github", "GitHub", "public monorepo")
node("actions", OX, 432, "githubactions", "GitHub Actions", "test · scan · sign")
node("ghcr", OX, 570, "github", "GHCR", "signed images")
node("tunnel", 1616, T, "cloud", "Cloudflare Tunnel", "demo only · off by default", kind="stroke")

# ------------------------------------------------------------------ host OS, outside the cluster
bar("portforward", 540, 162, 805, 32, "desktop", "kubectl port-forward",
    "localhost only · five UI roles enter here · no VPN, no inbound port", 912, PAPER, kind="stroke")
node("devtools", HX, 166, "terminal", "Dev tools", "helm · kubectl · script", kind="stroke")
node("gpu", HX, A2, "nvidia", "Local GPU", "NVIDIA GPU · driver pinned", cap2="runtime class nvidia")
node("k3s", HX, 570, "k3s", "k3s server", "containerd · local-path")
node("disk", HX, 700, "volume", "Large disk", "k3s state · images · PVCs", kind="stroke")

# ------------------------------------------------------------------ layer 1: entry UIs + telemetry
node("argocd", 507, A1, "argocd", "Argo CD", "app-of-apps · profile flags")
bar("argo", 610, A1, 308, 44, "argo", "Argo Workflows", "cron · train + retrain · suspend gate · events", 620,
    "rgba(45,49,66,0.05)")
node("train", 664, A2, "pytorch", "train step", "PyTorch + Ultralytics")
node("datajob", 806, A2, "duckdb", "data jobs", "PyIceberg · DuckDB · GX")
node("pushgateway", 1060, A1, "prometheus", "Pushgateway", "batch metrics")
node("prometheus", 1176, A1, "prometheus", "Prometheus", "+ Alertmanager")
node("grafana", 1292, A1, "grafana", "Grafana", "dashboards")
node("loki", 1408, A1, "loki", "Loki", "logs")
node("evidently", 1060, A2, "evidently", "Evidently", "CronJob · T4 planned")
node("gpumetrics", 1176, A2, "nvidia", "gpu-metrics", "reads nvidia-smi")
node("jaeger", 1292, A2, "jaeger", "Jaeger v2", "traces")
node("otel", 1408, A2, "opentelemetry", "OTel Collector", "logs + traces")
node("keycloak", 1530, A1, "keycloak", "Keycloak", "SSO · 6 roles · T0b")

# ------------------------------------------------------------------ layer 2: data plane + serving
node("mlflow", 507, B2, "mlflow", "MLflow 3", "runs + registry · T2")
node("lakekeeper", 664, B1, "lakekeeper", "Lakekeeper", "Iceberg catalog")
node("lakefs", 928, B1, "lakefs", "lakeFS", "data versions")
node("seaweedfs", 1060, B1, "seaweedfs", "SeaweedFS", "S3 objects")
node("cnpg", 664, B2, "cnpg", "CloudNativePG", "Postgres · also MLflow")
node("restic", 806, B2, "backup-loop", "restic", "CronJob · T6b · provisional", kind="stroke")
node("fastapi", 1408, B1, "fastapi", "FastAPI", "chart + HTTPRoute")
node("isvc", 1290, B2, "kserve", "stable + candidate", "KServe IS · T3 planned")
node("gateway", 1616, B1, "istio", "Gateway", "ClusterIP :8080")

# ------------------------------------------------------------------ layer 3: cluster-wide services
node("kyverno", 915, C1, "kyverno", "Kyverno CEL", "admission · T0b")
node("sealedsecrets", 1057, C1, "sealedsecrets", "sealed-secrets", "T0b planned")
node("kserve", 1290, C1, "kserve", "KServe", "Standard controller · T3")
node("certmanager", 1457, C1, "certmanager", "cert-manager", "webhook + TLS certs")
node("istio", 1599, C1, "istio", "Istio ambient", "istiod · cni · ztunnel")
SHELF["certmanager"] = "shared platform shelf: issues TLS certs for webhooks"
SHELF["istio"] = "shared platform shelf: mTLS between every pod"

# ------------------------------------------------------------------ off the machine
node("remotegpu", 440, OFF, "nvidia", "Remote GPU", "manual lane · files only")
node("colab", 574, OFF, "colab", "Colab", "manual burst")
node("vps", 806, OFF, "server", "VPS", "backup target only", kind="stroke")

# ------------------------------------------------------------------ arrows
# delivery, outside the machine
arrow("OPEN PR", "engineers", "github", f"M {OX},98 V {A1 - 6}", lab=("v", OX, 196))
arrow("RUN CI", "github", "actions", f"M {OX},372 V 426", lab=("v", OX, 399))
arrow("PUSH IF CLEAN", "actions", "ghcr", f"M {OX},502 V 564", lab=("v", OX, 533))
arrow("PULL MANIFESTS", "github", "argocd", f"M 116,{A1 + 18} H 483", "support", ("h", 164, A1 + 18))
arrow("PULL IMAGES", "ghcr", "k3s", "M 116,588 H 266", "support", ("h", 164, 588))

# people: the five UI roles pass the port-forward bar on the host; the SSO line leaves that bar for Keycloak
arrow("ADMIN ACCESS", "admin", "argocd", f"M 560,98 V {A1 + 10} Q 560,{A1 + 18} 552,{A1 + 18} H 531",
      lab=("v", 560, 124, "left"), via="portforward")
arrow("SCHEDULE INGEST", "data-engineer", "argo", f"M 638,98 V {A1}", lab=("v", 638, 124), via="portforward")
arrow("LAUNCH TRAINING", "data-scientist", "argo", f"M 747,98 V {A1}", lab=("v", 747, 124), via="portforward")
arrow("APPROVE PROMOTE", "ml-engineer", "argo", f"M 856,98 V {A1}", lab=("v", 856, 124), via="portforward")
arrow("VIEW DASHBOARDS", "data-analyst", "grafana", f"M 1292,98 V {A1 - 6}", lab=("v", 1292, 124), via="portforward")
arrow("SSO LOGIN", "portforward", "keycloak", f"M 1345,178 H 1522 Q 1530,178 1530,186 V {A1 - 6}", "sso", ("h", 1438, 178))
arrow("POST IMAGE", "api-client", "tunnel", f"M 1496,{T + 18} H 1590", lab=("h", 1543, T + 18))
arrow("EXPOSE /DETECT", "tunnel", "gateway", f"M 1616,98 V {B1 - 6}", "support", ("v", 1616, 124))

# host -> cluster
arrow("BOOTSTRAP ONCE", "devtools", "argocd", f"M 316,184 H 499 Q 507,184 507,192 V {A1 - 6}", lab=("h", 366, 184))
arrow("ONE GPU TENANT", "gpu", "train", f"M 316,{A2 + 18} H 640", lab=("h", 366, A2 + 18))
arrow("KEEP DATA DIR", "k3s", "disk", f"M {HX},640 V 694", "support", ("v", HX, 667))

# argo: the workflow controller starts the pods
arrow("RUN TRAIN STEPS", "argo", "train", f"M 664,346 V {A2 - 6}", "support", ("v", 664, 381))
arrow("RUN CRON JOBS", "argo", "datajob", f"M 806,346 V {A2 - 6}", "support", ("v", 806, 381))

# observability
arrow("ALERT EVENT", "prometheus", "argo", f"M 1176,{A1 - 6} V 270 Q 1176,262 1168,262 H 908 Q 900,262 900,270 V {A1}",
      "drift", ("h", 1040, 262))
arrow("SCRAPE", "pushgateway", "prometheus", f"M 1084,{A1 + 18} H 1152", lab=("h", 1118, A1 + 18), bg=GITBG)
arrow("QUERY", "prometheus", "grafana", f"M 1200,{A1 + 18} H 1268", "support", ("h", 1234, A1 + 18), bg=GITBG)
arrow("QUERY", "loki", "grafana", f"M 1384,{A1 + 18} H 1316", "support", ("h", 1350, A1 + 18), bg=GITBG)
arrow("QUERY", "jaeger", "grafana", f"M 1292,{A2 - 6} V 374", "support", ("v", 1292, 395), bg=GITBG)
arrow("LOGS", "otel", "loki", f"M 1408,{A2 - 6} V 374", lab=("v", 1408, 395, "left"), bg=GITBG)
arrow("TRACES", "otel", "jaeger", f"M 1384,{A2 + 18} H 1316", lab=("h", 1350, A2 + 18), bg=GITBG)
arrow("DRIFT SCORE", "evidently", "pushgateway", f"M 1048,{A2 - 6} V 374", "drift", ("v", 1048, 395, "left"), bg=GITBG)
arrow("GPU GAUGES", "gpumetrics", "pushgateway", f"M 1152,{A2 + 18} H 1100 Q 1092,{A2 + 18} 1092,{A2 + 10} V 374",
      lab=("v", 1092, 398), bg=GITBG)

# data plane
arrow("REGISTER @CHALLENGER", "train", "mlflow", f"M 650,492 V 548 Q 650,556 642,556 H 515 Q 507,556 507,564 V {B2 - 6}",
      lab=("h", 578, 556))
arrow("TRAIN ON SNAPSHOT", "lakekeeper", "train", f"M 678,{B1 - 6} V 494", "data", ("v", 678, 548))
arrow("REGISTER TABLES", "datajob", "lakekeeper", [(f"M 806,492 V {B1 + 18}", False), (f"M 806,{B1 + 18} H 688", True)],
      "data", ("h", 747, B1 + 18))
arrow("COMMIT INGEST", "datajob", "lakefs", f"M 806,{B1 + 18} H 904", "data", ("h", 855, B1 + 18))
arrow("STORE METADATA", "lakekeeper", "cnpg", f"M 664,658 V {B2 - 6}", "support", ("v", 664, 678))
arrow("STORE OBJECTS", "lakefs", "seaweedfs", f"M 952,{B1 + 18} H 1036", "support", ("h", 994, B1 + 18))
arrow("POSTGRES DUMP", "cnpg", "restic", f"M 688,{B2 + 18} H 782", "support", ("h", 735, B2 + 18))
arrow("MLFLOW ARTIFACTS", "seaweedfs", "restic", f"M 1060,658 V 714 Q 1060,722 1052,722 H 830", "support",
      ("h", 940, B2 + 18))
arrow("NIGHTLY BACKUP", "restic", "vps", f"M 806,774 V {OFF - 6}", "support", ("v", 806, 1090))
arrow("HOURLY BATCH", "seaweedfs", "evidently", f"M 1060,{B1 - 6} V 494", "data", ("v", 1060, 548))
arrow("FILE HANDOFF", ["remotegpu", "colab"], "mlflow",
      [(f"M 440,{OFF - 6} V 1096 Q 440,1088 448,1088 H 507", False),
       (f"M 574,{OFF - 6} V 1096 Q 574,1088 566,1088 H 507", False), ("M 507,1088 V 776", True)],
      "support", ("v", 507, 940))

# serving
arrow("LOGS + TRACES", "fastapi", "otel", f"M 1408,{B1 - 6} V 494", lab=("v", 1408, 548))
arrow("SCRAPE /METRICS", "fastapi", "prometheus",
      f"M 1384,{B1 + 18} H 1252 Q 1244,{B1 + 18} 1244,{B1 + 10} V 404 Q 1244,396 1236,396 H 1184 Q 1176,396 1176,388 V 374",
      lab=("v", 1244, 548))
arrow("ROUTE /DETECT", "gateway", "fastapi", f"M 1592,{B1 + 18} H 1432", "data", ("h", 1490, B1 + 18), bg=GITBG)
arrow("SPLIT BY WEIGHT", "gateway", "isvc", "M 1616,658 V 714 Q 1616,722 1608,722 H 1314", "data",
      ("h", 1440, B2 + 18), bg=GITBG)
arrow("LOG FEATURE ROW", "isvc", "seaweedfs", f"M 1266,722 H 1118 Q 1110,722 1110,714 V {B1 + 26} Q 1110,{B1 + 18} 1102,{B1 + 18} H 1084",
      "data", ("h", 1198, B2 + 18), bg=GITBG)
arrow("RECONCILE IS", "kserve", "isvc", f"M 1290,{C1 - 6} V 776", "support", ("v", 1290, 850))

# cluster-wide services
arrow("ADMIT SIGNED ONLY", "kyverno", "every-pod", f"M 915,{C1 - 6} V 848", lab=("v", 915, 876))
arrow("DECRYPT SECRETS", "sealedsecrets", "every-pod", f"M 1057,{C1 - 6} V 848", "support", ("v", 1057, 876))
L += hlabel(1020, 846, "EVERY POD IN EVERY NAMESPACE", SOFT)

# ------------------------------------------------------------------ roles, notes, legend
roles = [("user", "Cloudflare Tunnel, demo only", "POST IMAGE, then /detect on the Gateway"),
         ("data-analyst", "Grafana", "VIEW DASHBOARDS"),
         ("data-engineer", "Argo Workflows", "SCHEDULE INGEST: the cron data jobs"),
         ("data-scientist", "Argo Workflows", "LAUNCH TRAINING: the train step"),
         ("ml-engineer", "Argo Workflows", "APPROVE PROMOTE at the suspend gate"),
         ("admin", "Argo CD", "ADMIN ACCESS: app-of-apps, profile flags")]
R = f"""
        <text x="32" y="1216" fill="{MUTED}" font-size="8" font-weight="600" font-family="{MONO}" letter-spacing="0.18em">KEYCLOAK ROLES · WHERE EACH ONE ENTERS</text>"""
for i, (role, l1, l2) in enumerate(roles):
    x = 32 + i * 282
    R += f"""
        <line x1="{x}" y1="1228" x2="{x + 258}" y2="1228" stroke="rgba(191,69,32,0.45)" stroke-width="1"/>
        <text x="{x}" y="1246" fill="{ACCENT}" font-size="10" font-weight="600" font-family="{MONO}">{role}</text>
        <text x="{x}" y="1262" fill="{INK}" font-size="9.5" font-family="{SANS}">{l1}</text>
        <text x="{x}" y="1276" fill="{MUTED}" font-size="9.5" font-family="{SANS}">{l2}</text>"""

notes = [("in git", "bootstrap/ + apps/ define it today", "kube-system ships with k3s itself"),
         ("planned", "named in the phase plans", "the name is fixed when the phase is built"),
         ("profiles", "git flags switch groups on and off", "telemetry (off by default) · SEC · TRAIN, Argo CD prunes"),
         ("exposure", "gateway is ClusterIP, no host port", "UIs by port-forward on the host, tunnel only for a demo"),
         ("GPU + disk", "one GPU tenant: runtime class nvidia + gpu-guard, no device plugin",
          "profile TRAIN · all k3s data sits on the large disk")]
R += f"""
        <text x="32" y="1310" fill="{MUTED}" font-size="8" font-weight="600" font-family="{MONO}" letter-spacing="0.18em">HOW TO READ THE PLACES</text>"""
for i, (key, l1, l2) in enumerate(notes):
    x = 32 + i * 338
    R += f"""
        <line x1="{x}" y1="1322" x2="{x + 308}" y2="1322" stroke="rgba(45,49,66,0.30)" stroke-width="1"/>
        <text x="{x}" y="1340" fill="{INK}" font-size="10" font-weight="600" font-family="{MONO}">{key}</text>
        <text x="{x}" y="1356" fill="{INK}" font-size="9.5" font-family="{SANS}">{l1}</text>
        <text x="{x}" y="1370" fill="{MUTED}" font-size="9.5" font-family="{SANS}">{l2}</text>"""

G = f"""
        <line x1="32" y1="1396" x2="{W - 32}" y2="1396" stroke="rgba(45,49,66,0.10)" stroke-width="0.8"/>
        <text x="32" y="1412" fill="{MUTED}" font-size="8" font-family="{MONO}" letter-spacing="0.18em">LEGEND</text>"""
x = 32
for kind, text in [("main", "Action by a person or a tool"), ("data", "Request or data flow"), ("drift", "Drift signal"),
                   ("support", "Support: pull, schedule, store, query, backup, handoff, demo tunnel"), ("sso", "Keycloak SSO login"),
                   ("frame", "Machine or cluster boundary"), ("git", "Namespace in git today"),
                   ("plan", "Namespace planned")]:
    if kind == "frame":
        G += f'\n        <line x1="{x}" y1="1434" x2="{x + 28}" y2="1434" stroke="rgba(45,49,66,0.34)" stroke-width="1" stroke-dasharray="7,5"/>'
    elif kind in ("git", "plan"):
        G += f'\n        <rect x="{x}" y="1427" width="28" height="14" rx="3" {NS_GIT if kind == "git" else NS_PLAN}/>'
    else:
        s_, w_, mk, dash, _ = STY[kind]
        G += f'\n        <line x1="{x}" y1="1434" x2="{x + 28}" y2="1434" stroke="{s_}" stroke-width="{w_}"{dash} marker-end="url(#{mk})"/>'
    tx = x + 36
    G += f'\n        <text x="{tx}" y="1437" fill="{MUTED}" font-size="9" font-family="{SANS}">{text}</text>'
    x = int((tx + len(text) * 5.0 + 30 + 3) // 4 * 4)

# ------------------------------------------------------------------ assemble, export svg, screenshot png
body = (Z + "\n\n        <!-- Connectors -->" + E + "\n\n        <!-- Action labels -->" + L
        + "\n\n        <!-- People and tools (icon only) -->" + "".join(N) + "\n\n        <!-- Roles and notes -->" + R
        + "\n\n        <!-- Legend -->" + G)

slug, out_name = "deployment", "v3-06-deployment"
title = "What runs where, and who gets in: host, namespaces, people"
desc = ("Deployment view of the face detection MLOps platform: one machine hosts dev tools, a single GPU and "
        "one large disk next to a single-node k3s cluster split into namespaces; five of the six Keycloak roles open their UI on the host "
        "through kubectl port-forward and SSO, with no VPN and no inbound port, the sixth (API clients) only through an optional demo tunnel; "
        "GitHub, GHCR, a backup VPS and a manual remote GPU "
        "lane stay outside, and the cluster only dials out.")
html = TEMPLATE
html = html.replace("<title>Diagram</title>", f"<title>{title} · Face Detection ML System</title>")
html = html.replace("[Type] · Diagram Design", "Deployment · Face Detection ML System · plan v3")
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
CHROME = [chrome, "--headless=new", "--no-sandbox", "--hide-scrollbars", "--virtual-time-budget=10000"]
r = subprocess.run(CHROME + ["--force-device-scale-factor=2", f"--window-size={W + 64},{H + 150}",
                             f"--screenshot={png}", src.resolve().as_uri()], capture_output=True, text=True, check=True)
print("wrote", src, len(html) // 1024, "KB,", len(NODE), "nodes,", len(ARROWS), "labelled arrows")
print("wrote", V3 / f"{out_name}.svg", len(svg) // 1024, "KB")
print([ln for ln in r.stderr.splitlines() if "bytes written" in ln][-1])

# ------------------------------------------------------------------ self-check 1: no isolated node
touch = collections.Counter()
for a in ARROWS:
    for i in set(a["src"] + a["dst"] + a["via"]):
        touch[i] += 1
isolated = [i for i in NODE if not touch[i] and i not in SHELF]
print(f"\nCONNECTIVITY nodes={len(NODE)} with_arrow={sum(1 for i in NODE if touch[i])} "
      f"shelf={len(SHELF)} isolated={len(isolated)} labelled_arrows={len(ARROWS)}")
for i in SHELF:
    assert not touch[i], i
    print(f"  shelf: {NODE[i]} ({SHELF[i]})")
for i in isolated:
    print("  ISOLATED:", NODE[i])
assert len(SHELF) <= 4

# ------------------------------------------------------------------ self-check 2: geometry
probe = BUILD / f"{slug}-probe.html"
probe.write_text(html.replace("</body>", """<script>
document.fonts.ready.then(() => {
  const out = [...document.querySelectorAll('svg text')].map(t => { const b = t.getBBox(); return [t.textContent, b.x, b.y, b.width, b.height]; });
  const pre = document.createElement('pre'); pre.id = 'probe'; pre.textContent = JSON.stringify(out); document.body.appendChild(pre);
});
</script></body>"""))
dom = subprocess.run(CHROME + ["--dump-dom", probe.resolve().as_uri()], capture_output=True, text=True, check=True).stdout
raw = re.search(r'<pre id="probe">(.*?)</pre>', dom, re.S).group(1)
texts = [(t, x, y, x + w, y + h) for t, x, y, w, h in
         json.loads(raw.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")) if w and y >= 0]


def trace(d):
    """(axis-aligned segments, end point) of an M/H/V/Q path; a rounded corner counts as its sharp corner."""
    out, x, y = [], None, None
    for cmd, vals in re.findall(r"([MHVQ])\s*([-\d., ]+)", d):
        n = [float(v) for v in re.split(r"[ ,]+", vals.strip())]
        if cmd == "M":
            x, y = n
            continue
        pts = {"H": [(n[0], y)], "V": [(x, n[0])], "Q": [(n[0], n[1]), (n[2], n[3])] if cmd == "Q" else []}[cmd]
        for nx, ny in pts:
            assert nx == x or ny == y, d
            out.append((min(x, nx), min(y, ny), max(x, nx), max(y, ny)))
            x, y = nx, ny
    return out, (x, y)


def hit(a, b, pad=0.0):
    return a[0] < b[2] + pad and b[0] < a[2] + pad and a[1] < b[3] + pad and b[1] < a[3] + pad


SEGS = [(a["label"], n, s) for n, a in enumerate(ARROWS) for p in a["paths"] for s in trace(p)[0]]
TIPS = [(a["label"], trace(p)[1]) for a in ARROWS for p in a["heads"]]
HEAD_GAP, LINE_GAP = 24, 16   # px between two arrowheads, and between two connectors running side by side
problems = []
for label, _, s in SEGS:
    for t in texts:
        if hit(s, t[1:], 1):
            problems.append(f"connector {label} runs through text '{t[0]}'")
    for b in ICON_BOXES:
        if hit(s, b, 1):
            problems.append(f"connector {label} runs through an icon at {b[:2]}")
for i, t in enumerate(texts):
    for u in texts[i + 1:]:
        if hit(t[1:], u[1:]):
            problems.append(f"text '{t[0]}' overlaps text '{u[0]}'")
    for b in ICON_BOXES:
        if hit(t[1:], b):
            problems.append(f"text '{t[0]}' overlaps an icon at {b[:2]}")
for name, x0, y0, x1, y1 in BORDERS:
    for edge in ((x0, y0, x1, y0), (x0, y1, x1, y1), (x0, y0, x0, y1), (x1, y0, x1, y1)):
        for label, *rect in LABEL_RECTS:
            if hit(rect, edge):
                problems.append(f"label {label} masks the border of {name}")
        for t in texts:
            if hit(t[1:], edge, 2):
                problems.append(f"text '{t[0]}' touches the border of {name}")
crossings, head_gap, line_gap = [], math.inf, math.inf
for i, (la, na, a) in enumerate(SEGS):
    for lb, nb, b in SEGS[i + 1:]:
        if na == nb:
            continue
        a_h, b_h = a[1] == a[3], b[1] == b[3]
        if a_h == b_h:
            k = 0 if a_h else 1                      # the axis both segments run along
            if min(a[k + 2], b[k + 2]) > max(a[k], b[k]):
                gap = abs(a[1 - k] - b[1 - k])
                line_gap = min(line_gap, gap)
                if gap < LINE_GAP:
                    problems.append(f"connectors {la} and {lb} run {gap:g}px apart")
        elif hit(a, b) and not (b[0] in (a[0], a[2]) and b[1] in (a[1], a[3])) and not (a[0] in (b[0], b[2]) and a[1] in (b[1], b[3])):
            crossings.append((la, lb))
for i, (la, p) in enumerate(TIPS):
    for lb, q in TIPS[i + 1:]:
        head_gap = min(head_gap, math.dist(p, q))
        if math.dist(p, q) < HEAD_GAP:
            problems.append(f"arrowheads {la} and {lb} are {math.dist(p, q):.0f}px apart")
print(f"GEOMETRY texts={len(texts)} segments={len(SEGS)} icons={len(ICON_BOXES)} label_rects={len(LABEL_RECTS)} "
      f"borders={len(BORDERS)} arrowheads={len(TIPS)} problems={len(problems)}")
print(f"  crossings={len(crossings)} closest arrowheads={head_gap:.0f}px (min {HEAD_GAP}) "
      f"closest side-by-side connectors={line_gap:g}px (min {LINE_GAP})")
for p in sorted(set(problems)) + [f"crossing: {a} x {b}" for a, b in crossings]:
    print("  PROBLEM:", p)
if not problems and not crossings:
    print("  NO OVERLAPS")
assert not isolated, isolated
