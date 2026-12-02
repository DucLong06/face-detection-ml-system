#!/usr/bin/env python3
"""Animated delivery-flow detail diagram (plan v3).

One vertical story: an engineer pushes code, CI builds, scans, pushes and signs
the image, Argo CD pulls the manifests, Kyverno admits them, workloads run.
Every hop has a traveling packet (small square) plus a halo pulse on the node
when the packet arrives - the "byte by byte" effect asked for in review.

usage: flow.py <diagram-design-skill-dir> <icon-png-dir> <out-dir>
"""
import base64
import io
import pathlib
import re
import sys

from PIL import Image

SKILL, ICONS, OUT = (pathlib.Path(a) for a in sys.argv[1:4])
OUT.mkdir(parents=True, exist_ok=True)

PAPER, INK, MUTED, SOFT, ACCENT, LINK = "#f5f5f5", "#2d3142", "#4f5d75", "#5a6580", "#bf4520", "#2e5aa8"
SANS, MONO = "'Geist', sans-serif", "'Geist Mono', monospace"
W, H = 760, 1340  # content ends at 1310 (cluster frame); O4 trimmed the empty tail

TEMPLATE = (SKILL / "assets/template.html").read_text()
ICONS_MD = (SKILL / "references/primitive-icons.md").read_text()

used_icons = {}


def stroke_icon(name):
    m = re.search(r"^### %s\n.*?```svg\n<svg[^>]*>(.*?)</svg>" % re.escape(name), ICONS_MD, re.S | re.M)
    assert m, name
    return m.group(1).strip()


def debg(im):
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


def logo(key, x, y, size=36):
    if key not in used_icons:
        im = debg(Image.open(ICONS / f"{key}.png")).resize((96, 96), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, "PNG", optimize=True)
        used_icons[key] = base64.b64encode(buf.getvalue()).decode()
    return (f'\n        <image x="{x}" y="{y}" width="{size}" height="{size}" '
            f'href="data:image/png;base64,{used_icons[key]}"/>')


STY = {
    "main": (MUTED, "1.4", "arrow", ""),
    "data": (LINK, "1.4", "arrow-link", ""),
    "support": (MUTED, "1", "arrow", ' stroke-dasharray="4,3"'),
}


def edge(d, kind="main", marker=True):
    stroke, width, mk, dash = STY[kind]
    m = f' marker-end="url(#{mk})"' if marker else ""
    return f'\n        <path d="{d}" fill="none" stroke="{stroke}" stroke-width="{width}"{dash}{m}/>'


def lw(text):
    return int((len(text) * 5.6 + 12 + 3) // 4 * 4)


def vlabel(seg_x, mid_y, text, color=MUTED):
    w = lw(text)
    x = seg_x + 12
    return f'''
        <rect x="{x}" y="{mid_y - 6}" width="{w}" height="12" rx="2" fill="{PAPER}"/>
        <text x="{x + w / 2:g}" y="{mid_y + 3}" fill="{color}" font-size="8" font-family="{MONO}" text-anchor="middle" letter-spacing="0.08em">{text}</text>'''


# ------------------------------------------------------------------ layout
CX = 340                      # spine x
NODES = [                     # (y, icon, kind, name, caption, label on the incoming edge)
    (120, "user", "stroke", "Engineers", "push code", None),
    (250, "github", "logo", "GitHub", "monorepo · PR merged", "OPEN PR"),
    (385, "githubactions", "logo", "GitHub Actions", "build + test", "RUN CI"),
    (515, "grype", "logo", "Grype", "image scan", "SCAN IMAGE"),
    (645, "github", "logo", "GHCR", "image + SBOM", "PUSH IF CLEAN"),
    (775, "cosign", "logo", "cosign", "keyless signature", "SIGN DIGEST"),
    (905, "argocd", "logo", "Argo CD", "GitOps pull", "PULL MANIFESTS"),
    (1035, "kyverno", "logo", "Kyverno CEL", "admission policy", "APPLY MANIFESTS"),
    (1165, "k3s", "logo", "K3s workloads", "signed images only", "ADMIT SIGNED ONLY"),
]

N = []      # node markup
E = ""      # edges
L = ""      # edge labels
HALOS = ""  # arrival pulses (built after arrival times are known)
PACKETS = ""
Z = ""

# cluster frame around the two ops tools + workloads
Z += f'''
        <rect x="120" y="850" width="520" height="460" rx="10" fill="none" stroke="rgba(45,49,66,0.34)" stroke-width="1" stroke-dasharray="7,5"/>
        <text x="136" y="1300" fill="{SOFT}" font-size="8" font-weight="600" font-family="{MONO}" letter-spacing="0.14em">SINGLE-NODE K3S CLUSTER · ISTIO AMBIENT MTLS</text>
        <text x="136" y="100" fill="{SOFT}" font-size="8" font-weight="600" font-family="{MONO}" letter-spacing="0.14em">DELIVERY · FROM PUSH TO RUNNING WORKLOAD</text>'''

# side lane: GHCR feeds images straight into the cluster (dashed, not part of the packet chain)
E += edge(f"M {CX + 40},665 H 560 Q 568,665 568,673 V 1108 Q 568,1116 560,1116 H {CX + 40}", "support")
L += vlabel(568, 760, "PULL IMAGES")              # outside the cluster frame
L += vlabel(436, 1104, "VERIFY SIGNATURE")         # above the return segment, clear of the frame border

chain = []     # (path, label) in travel order
prev_y = None
for (y, icon, kind, name, cap, inlabel) in NODES:
    # node icon + name + caption, icon-only (no card)
    if kind == "logo":
        N.append(logo(icon, CX - 18, y, 36))
    else:
        N.append(f'\n        <g transform="translate({CX - 18} {y}) scale(1.5)" fill="none" stroke="{INK}" '
                 f'stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{stroke_icon(icon)}</g>')
    N.append(f'\n        <text x="{CX}" y="{y + 52}" fill="{INK}" font-size="11.5" font-weight="600" font-family="{SANS}" text-anchor="middle">{name}</text>')
    if cap:
        N.append(f'\n        <text x="{CX}" y="{y + 64}" fill="{MUTED}" font-size="8" font-family="{MONO}" text-anchor="middle">{cap}</text>')
    if prev_y is not None:
        d = f"M {CX},{prev_y + 78} V {y - 10}"
        E += edge(d)
        chain.append(d)
    prev_y = y

# fix halo keyTimes after we know arrival times (done below), placeholder dur replaced later

# ------------------------------------------------------------------ packet animation
def path_len(d):
    total = 0.0
    cx = cy = None
    for cmd, vals in re.findall(r"([MHVLQC])\s*((?:-?[\d.]+[, ]+)*-?[\d.]+)", d):
        nums = [float(v) for v in re.split(r"[ ,]+", vals.strip())] if vals else []
        if cmd == "M":
            cx, cy = nums[:2]
        elif cmd == "H":
            total += abs(nums[0] - cx); cx = nums[0]
        elif cmd == "V":
            total += abs(nums[0] - cy); cy = nums[0]
        elif cmd in "QL" and len(nums) >= 4:
            total += 1.08 * ((nums[2]-cx)**2 + (nums[3]-cy)**2) ** .5
            cx, cy = nums[2], nums[3]
    return total


SPEED = 95.0            # px per second
DWELL = 0.85            # seconds the packet "sits" inside each tool
lens = [path_len(d) for d in chain]
durs = [ln / SPEED for ln in lens]
arrival = []            # time when the packet reaches node i+1
t = 0.0
for i, dur in enumerate(durs):
    t += dur
    arrival.append(t)
    t += DWELL
T = t + 1.2             # full cycle + breathing pause

# halo pulses keyed to real arrival times
HALOS = ""
for (y, *_rest), at in zip(NODES[1:], arrival):
    a = at / T
    HALOS += f'''
        <circle cx="{CX}" cy="{y + 18}" r="25" fill="none" stroke="{ACCENT}" stroke-opacity="0" stroke-width="1.6">
            <animate attributeName="stroke-opacity" calcMode="discrete" values="0;0.55;0"
                keyTimes="0;{a:.4f};{min(a + 0.06, 0.9999):.4f}" dur="{T:.2f}s" repeatCount="indefinite"/>
        </circle>'''

# traveling packets: small squares, one per hop, visible only during its hop
def shift(d, dx, dy):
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


cum = 0.0
for d, dur in zip(chain, durs):
    t0, t1 = cum / T, min((cum + dur) / T, 0.999)
    cum += dur + DWELL
    x0, y0 = (float(v) for v in re.match(r"^\s*M\s*([\d.-]+)[ ,]+([\d.-]+)", d).groups())
    d_rel = shift(d, x0, y0)
    PACKETS += f'''
        <g>
            <rect x="{x0 - 5:g}" y="{y0 - 5:g}" width="10" height="10" rx="2" fill="{MUTED}" opacity="0">
                <animateMotion dur="{T:.2f}s" repeatCount="indefinite" calcMode="linear" rotate="0"
                    keyPoints="0;0;1" keyTimes="0;{t0:.4f};{t1:.4f}" path="{d_rel}"/>
                <animate attributeName="opacity" calcMode="discrete" values="0;1;0"
                    keyTimes="0;{t0:.4f};{t1:.4f}" dur="{T:.2f}s" repeatCount="indefinite"/>
            </rect>
        </g>'''

# edge labels for the chain (drawn last, masked on paper); L already holds the side-lane labels
prev = None
for (y, icon, kind, name, cap, inlabel) in NODES:
    if prev is not None and inlabel:
        L += vlabel(CX, (prev[0] + 78 + y - 10) / 2, inlabel)
    prev = (y, icon, kind, name, cap, inlabel)

body = (Z + "\n\n        <!-- Connectors -->" + E + "\n\n        <!-- Nodes -->" + "".join(N)
        + "\n\n        <!-- Edge labels -->" + L + "\n\n        <!-- Arrival pulses -->" + HALOS
        + "\n\n        <!-- Traveling packets -->" + PACKETS)

slug = "delivery-flow"
title = "Push to production: a packet travels the pipeline"
desc = ("Animated delivery flow of the face detection MLOps platform: an engineer pushes code, "
        "GitHub Actions builds and tests, Grype scans the image, GHCR stores it, cosign signs the "
        "digest, Argo CD pulls the manifests and Kyverno admits only signed images into the k3s cluster.")
html = TEMPLATE
html = html.replace("<title>Diagram</title>", f"<title>{title} · Face Detection ML System</title>")
html = html.replace("[Type] · Diagram Design", "Delivery flow · Face Detection ML System · plan v3")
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
print("wrote", OUT / f"{slug}.html", len(html) // 1024, "KB,", len(NODES), "nodes, cycle", round(T, 2), "s")
