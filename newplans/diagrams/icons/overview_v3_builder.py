#!/usr/bin/env python3
"""v3 architecture diagrams (final-plan-v3-2026-11-18) in the repo card style.

Renders into ../v3/:
  v3-01-overview        - single-cluster sys-design (CI/CD, CORE, DATA, TRAIN,
                          SERVING, DRIFT loop, manual lanes, RAG-EXT dashed)
  v3-02-data-medallion  - SeaweedFS/lakeFS/Lakekeeper + Bronze/Silver/Gold with
                          GX gates on transforms, Gold distribution bus
  v3-03-drift-retrain-canary - the T4 loop, numbered steps (1)..(9)

Style contract (diagram-drawing-guide.md): landscape left->right, swimlanes,
storage = cylinder/bucket icons, engines on transform arrows, numbered badges,
data=#1864ab control=#b8741a drift=#c92a2a telemetry=#059669, gate-on-transform,
distribution bus, anti-overlap gutters. Sys-design level: tool roles only, no
hardware numbers. RAG is RAG-EXT only (dashed, no network edges). Serving is
Tailscale-admin only - no public endpoint.

Re-render:  python3 overview_v3_builder.py   (icons: see REGENERATE.md +
gen tiles: seaweedfs/lakekeeper/pushgateway/cnpg/httproute/ghcr/cyl_*)"""
import os
import sys

import cairosvg

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from diagram_render_lib import Diagram

OUTDIR = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "v3"))
os.makedirs(OUTDIR, exist_ok=True)

GRAY, SUPPORT = "#5b6472", "#9aa4b2"
BLUE, GREEN, ORANGE, RED, TEAL = "#1864ab", "#2b8a3e", "#b8741a", "#c92a2a", "#059669"

CARD = dict(cards=True, badges=True, zone_header=True, corner_r=10,
            card_h=112, card_icon=56, card_min_w=150, role_caption=True)


def emit(d, name, png_width, dashed_strokes=()):
    s = d.svg()
    for st in dashed_strokes:  # dashed swimlanes (manual lanes / RAG-EXT)
        s = s.replace(f'stroke="{st}" stroke-width="1.4"/>',
                      f'stroke="{st}" stroke-width="1.6" stroke-dasharray="10,6"/>')
    base = os.path.join(OUTDIR, name)
    open(base + ".svg", "w").write(s)
    cairosvg.svg2png(bytestring=s.encode(), write_to=base + ".png",
                     output_width=png_width, output_height=round(png_width * d.H / d.W))
    open(base + ".drawio", "w").write(d.drawio(name))
    print(name, "written")


# ============================================================ v3-01 overview
def build_overview():
    W, H = 2600, 2200
    zones = [
        (120, 110, 2360, 170, "CI/CD — GitHub Actions · GHCR · Argo CD (pull GitOps)", "#eef2f7", "#9aa4b2"),
        (120, 330, 1230, 560, "CORE always-on platform (k3s)", "#eef2f7", "#8890a0"),
        (1390, 330, 560, 960, "DATA — lakehouse (T1)", "#e9f3fe", "#7badd6"),
        (2010, 330, 470, 540, "TRAIN (T2 · GPU)", "#eef7ee", "#86bf86"),
        (120, 1350, 1230, 440, "MANUAL LANES — no network link (file handoff)", "#f5f2ea", "#b8ad94"),
        (1390, 1350, 560, 480, "DRIFT LOOP ★ (T4)", "#fdecec", "#d98a8a"),
        (2010, 1350, 470, 530, "SERVING (T3 · CPU)", "#fff3e6", "#e0a86a"),
        (120, 1950, 1230, 190, "RAG-EXT — optional exercise (not core)", "#f3eefb", "#b193d6"),
    ]
    d = Diagram(W, H, "Face-Detect MLOps v3 — System Overview (single-node k3s)", zones,
                subtitle="Argo Workflows core · SeaweedFS + lakeFS + Lakekeeper · Loki + OTel + Jaeger v2 · "
                         "KServe Standard · human approval gate — admin via Tailscale only", **CARD)
    d.rail("retrain", 1980)
    d.rail("promote", 2440)

    # ---- CI/CD band ----
    d.card("dev", 200, 225, "#dfe7f0", "Long\n(dev)")
    d.icon("github", 420, 225, "github", "GitHub\nmonorepo")
    d.icon("gha", 700, 225, "githubactions", "GitHub Actions\nbuild + test")
    d.icon("trivy", 980, 225, "trivy", "Trivy\nimage scan")
    d.icon("cosign", 1260, 225, "cosign", "cosign\nkeyless sign")
    d.icon("ghcr", 1540, 225, "ghcr", "GHCR\nsigned images")
    d.icon("argocd", 1820, 225, "argocd", "Argo CD\npull GitOps")
    d.icon("ts", 2260, 225, "tailscale", "Tailscale\nadmin VPN")

    # ---- CORE zone ----
    d.icon("istio", 300, 430, "istio", "Istio ambient\n+ Gateway API")
    d.icon("certmgr", 530, 430, "certmanager", "cert-manager\nTLS")
    d.icon("sealed", 760, 430, "sealedsecrets", "sealed-secrets\ngit secrets")
    d.icon("kyverno", 990, 430, "kyverno", "Kyverno CEL\nadmission policy")
    d.icon("keycloak", 1220, 430, "keycloak", "Keycloak\nSSO roles")
    d.icon("prom", 300, 590, "prometheus", "Prometheus\nmetrics")
    d.icon("grafana", 530, 590, "grafana", "Grafana\ndashboards")
    d.icon("otel", 760, 590, "opentelemetry", "OTel Collector\ntelemetry entry")
    d.icon("jaeger", 990, 590, "jaeger", "Jaeger v2\ntraces")
    d.icon("loki", 1220, 590, "loki", "Loki\nlogs")
    d.icon("argowf", 300, 750, "argo", "Argo Workflows\norchestration")
    d.icon("cnpg", 530, 750, "postgresql", "CloudNativePG\nSQL backends")

    # ---- DATA zone (storage trio top, source row below, medallion chain) ----
    d.icon("seaweedfs", 1500, 430, "seaweedfs", "SeaweedFS\nS3 objects")
    d.icon("lakefs", 1680, 430, "lakefs", "lakeFS\ndata versioning")
    d.icon("lakekeeper", 1860, 430, "lakekeeper", "Lakekeeper\nIceberg REST")
    d.card("wider", 1540, 560, "#cfe0f3", "WIDER FACE\nbatch dataset")
    d.icon("bronze", 1790, 700, "cyl_bronze", "Bronze\nS3 raw", hl="#f3e3d3")
    d.icon("eng1", 1540, 830, "duckdb", "DuckDB + PyIceberg\njob · GX #1")
    d.icon("silver", 1790, 960, "cyl_silver", "Silver\nS3 refined", hl="#eceff3")
    d.icon("eng2", 1540, 1090, "duckdb", "DuckDB + PyIceberg\njob · GX #2")
    d.icon("gold", 1790, 1220, "iceberg", "Gold\nIceberg tables", hl="#fdf2cc")

    # ---- TRAIN zone ----
    d.icon("trainwf", 2130, 430, "argo", "Argo train\nworkflow")
    d.icon("pytorch", 2360, 430, "pytorch", "PyTorch\nGPU train")
    d.icon("optuna", 2130, 590, "optuna", "Optuna\nHPO")
    d.icon("onnx", 2360, 590, "cosign", "ONNX export\n+ cosign")
    d.icon("mlflow", 2130, 750, "mlflow", "MLflow 3\naliases + lineage")

    # ---- MANUAL LANES (dashed, file handoff only) ----
    d.icon("dgx", 300, 1470, "nvidia", "Remote GPU\nworkstation (manual)")
    d.icon("colab", 560, 1470, "kubernetes", "Colab Pro\ntraining burst")
    d.icon("vps", 820, 1470, "velero", "VPS\nrestic + probe")
    d.icon("handoff", 300, 1620, "github", "handoff/ folder\nmanifest + sha256")
    d.icon("import", 560, 1620, "fastapi", "import script\nexternal run")
    d.icon("mlrun", 820, 1620, "mlflow", "MLflow run\ntagged executed_on")

    # ---- DRIFT LOOP zone ----
    d.icon("evidently", 1540, 1470, "evidently", "Evidently\nCronJob drift")
    d.icon("pushgw", 1790, 1470, "pushgateway", "Pushgateway\nmetric expose")
    d.icon("promrule", 1540, 1620, "prometheus", "PrometheusRule\nFaceDriftHigh 10m")
    d.icon("alertmgr", 1790, 1620, "alertmanager", "Alertmanager\nroute alert")
    d.icon("web", 1540, 1770, "argo", "WorkflowEventBinding\nevent trigger")
    d.icon("human", 1790, 1770, "approval", "Human gate\nArgo suspend")

    # ---- SERVING zone ----
    d.icon("httproute", 2245, 1470, "httproute", "HTTPRoute\nweighted 95/5")
    d.icon("stable", 2130, 1620, "kserve", "stable IS\n@champion 95%")
    d.icon("candidate", 2360, 1620, "kserve", "candidate IS\n@challenger 5%")
    d.icon("kserve", 2245, 1770, "kserve", "KServe Standard\npredictor CPU")

    # ---- RAG-EXT (dashed, no network edges) ----
    d.icon("ollama", 300, 2055, "ollama", "Ollama\nlocal LLM")
    d.icon("qdrant", 560, 2055, "qdrant", "Qdrant\nhybrid search")
    d.icon("ragapi", 820, 2055, "fastapi", "Thin FastAPI RAG\n+ guardrails")
    d.icon("mltrace", 1080, 2055, "mlflow", "MLflow tracing\nRAG observability")

    # ---- edges: CI/CD chain ----
    d.edge("dev", "github", "", GRAY)
    d.edge("github", "gha", "(1) push", GRAY, main=True)
    d.edge("gha", "trivy", "(2) scan", GRAY, main=True)
    d.edge("trivy", "cosign", "", GRAY, main=True)
    d.edge("cosign", "ghcr", "(3) sign", GRAY, main=True)
    d.edge("ghcr", "argocd", "pull", GRAY, dashed=True)
    d.edge("argocd", "kyverno", "deploy all zones", GRAY, dashed=True)

    # ---- edges: DATA medallion (gate-on-transform) ----
    d.edge("wider", "bronze", "(4) ingest", BLUE, main=True)
    d.edge("bronze", "eng1", "", BLUE, main=True)
    d.edge("eng1", "silver", "(5) GX #1", GREEN, main=True)
    d.edge("silver", "eng2", "", BLUE, main=True)
    d.edge("eng2", "gold", "(6) GX #2", GREEN, main=True)

    # ---- edges: TRAIN ----
    d.edge("trainwf", "pytorch", "", GREEN, main=True)
    d.edge("optuna", "pytorch", "trials", SUPPORT, dashed=True)
    d.edge("pytorch", "onnx", "export", GREEN, main=True)
    d.edge("onnx", "mlflow", "register @challenger", GREEN, main=True)
    d.edge("gold", "trainwf", "(7) train ref", GREEN, main=True, rail_y=830)

    # ---- edges: SERVING ----
    d.edge("ts", "httproute", "(8) admin", ORANGE, main=True)
    d.edge("httproute", "stable", "95%", ORANGE, main=True)
    d.edge("httproute", "candidate", "5% canary", ORANGE, main=True)
    d.edge("kserve", "stable", "", SUPPORT, dashed=True)
    d.edge("kserve", "candidate", "", SUPPORT, dashed=True)
    d.edge("mlflow", "candidate", "(9) deploy 5%", ORANGE, main=True)

    # ---- edges: DRIFT loop (red) ----
    d.edge("gold", "evidently", "reference window", RED, dashed=True)
    d.edge("candidate", "evidently", "feature log S3", RED, dashed=True, rail_y=1550)
    d.edge("evidently", "pushgw", "drift score", RED, main=True)
    d.edge("pushgw", "promrule", "", RED, main=True)
    d.edge("promrule", "alertmgr", "fire 10m", RED, main=True)
    d.edge("alertmgr", "web", "event", RED, main=True)
    d.edge("web", "trainwf", "(10) retrain", RED, main=True, width=3.2, rail_y=1320)
    d.edge("human", "httproute", "(11) promote / rollback", RED, main=True, width=3.2, rail_y=1320)

    # ---- edges: MANUAL lanes (file handoff, no network) ----
    d.edge("dgx", "handoff", "", SUPPORT, dashed=True)
    d.edge("colab", "handoff", "", SUPPORT, dashed=True)
    d.edge("handoff", "import", "", SUPPORT, dashed=True)
    d.edge("import", "mlrun", "git push", SUPPORT, dashed=True)

    d.legend([
        (GRAY, False, "solid = main numbered flow (1) - (11)"),
        (SUPPORT, True, "dashed = GitOps / support / manual file handoff"),
        (RED, False, "red = drift -> retrain -> canary loop (T4)"),
        (SUPPORT, True, "dashed zones (manual / RAG-EXT) are offline or optional"),
    ], 1390, 1990)

    emit(d, "v3-01-overview", 2600, dashed_strokes=("#b8ad94", "#b193d6"))


# ====================================================== v3-02 data medallion
def build_medallion():
    W, H = 2900, 1320
    zones = [
        (120, 110, 2660, 170, "DATA PLATFORM — always-on storage, catalog, orchestration", "#eef2f7", "#9aa4b2"),
        (120, 330, 2660, 420, "MEDALLION — Bronze / Silver / Gold", "#e9f3fe", "#7badd6"),
        (120, 810, 2660, 320, "CONSUMERS — Gold distribution bus", "#eef2f7", "#8890a0"),
    ]
    d = Diagram(W, H, "Face-Detect MLOps v3 — Data Medallion (T1)", zones,
                subtitle="SeaweedFS S3 + lakeFS versioning + Lakekeeper (Iceberg REST) · "
                         "DuckDB + PyIceberg jobs on Argo CronWorkflow · GX gates on transforms", **CARD)

    # ---- platform band ----
    d.icon("seaweedfs", 300, 225, "seaweedfs", "SeaweedFS\nS3 object store")
    d.icon("cnpg", 600, 225, "postgresql", "CloudNativePG\nSQL backends")
    d.icon("lakefs", 900, 225, "lakefs", "lakeFS\ndata versioning")
    d.icon("lakekeeper", 1200, 225, "lakekeeper", "Lakekeeper\nIceberg REST catalog")
    d.icon("cronwf", 1500, 225, "argo", "Argo CronWorkflow\nbatch schedule")
    d.icon("gx", 1800, 225, "greatexpectations", "GX Core 1.x\nvalidation gates")
    d.icon("mlflow", 2100, 225, "mlflow", "MLflow 3\nrun lineage tags")

    # ---- medallion chain (engines on transform arrows) ----
    d.card("wider", 260, 560, "#cfe0f3", "WIDER FACE\nbatch dataset")
    d.icon("bronze", 660, 560, "cyl_bronze", "Bronze\nS3 raw (SeaweedFS)", hl="#f3e3d3")
    d.icon("eng1", 1080, 560, "duckdb", "DuckDB + PyIceberg\njob · GX #1")
    d.icon("silver", 1500, 560, "cyl_silver", "Silver\nS3 refined", hl="#eceff3")
    d.icon("eng2", 1920, 560, "duckdb", "DuckDB + PyIceberg\njob · GX #2")
    d.icon("gold", 2340, 560, "iceberg", "Gold\nIceberg tables", hl="#fdf2cc")

    # ---- consumers (bus) ----
    d.icon("trainref", 500, 970, "pytorch", "Training\nreference snapshot")
    d.icon("driftref", 1150, 970, "evidently", "Evidently\nreference window")
    d.icon("timetravel", 1800, 970, "duckdb", "DuckDB\ntime-travel SQL")

    # ---- main chain ----
    d.edge("wider", "bronze", "(1) ingest", BLUE, main=True)
    d.edge("bronze", "eng1", "", BLUE, main=True)
    d.edge("eng1", "silver", "(2) GX #1 gate", GREEN, main=True)
    d.edge("silver", "eng2", "", BLUE, main=True)
    d.edge("eng2", "gold", "(3) GX #2 gate", GREEN, main=True)

    # ---- distribution bus from Gold ----
    d.edge("gold", "trainref", "(4) train ref", GREEN, main=True)
    d.edge("gold", "driftref", "(5) drift ref", RED, main=True)
    d.edge("gold", "timetravel", "(6) time-travel", BLUE, main=True)

    # ---- platform support edges (dashed) ----
    d.edge("seaweedfs", "bronze", "S3 objects", SUPPORT, dashed=True)
    d.edge("lakefs", "bronze", "commit / branch", SUPPORT, dashed=True)
    d.edge("cronwf", "eng1", "schedule", ORANGE, dashed=True)
    d.edge("cronwf", "eng2", "", ORANGE, dashed=True)
    d.edge("lakekeeper", "gold", "REST catalog", SUPPORT, dashed=True)
    d.edge("cnpg", "lakekeeper", "catalog backend", SUPPORT, dashed=True)

    d.legend([
        (BLUE, False, "solid = numbered medallion flow (1) - (6)"),
        (GREEN, False, "green = GX quality gate on the transform"),
        (SUPPORT, True, "dashed = platform wiring (S3 / catalog / schedule)"),
        (RED, False, "red = drift reference window (feeds T4 loop)"),
        (GRAY, False, "reproducible: each MLflow run pins git_sha · lakeFS commit · Iceberg snapshot_id"),
    ], 140, 1180)

    emit(d, "v3-02-data-medallion", 2900)


# ================================================ v3-03 drift-retrain-canary
def build_drift():
    W, H = 2600, 1440
    zones = [
        (120, 110, 2360, 190, "DRIFT DETECTION — hourly CronJob (red loop)", "#fdecec", "#d98a8a"),
        (120, 360, 900, 700, "SERVING — KServe (CPU)", "#fff3e6", "#e0a86a"),
        (1120, 360, 1360, 700, "RETRAIN WORKFLOW ★", "#fdecec", "#d98a8a"),
        (1120, 1120, 900, 200, "MODEL REGISTRY", "#eef7ee", "#86bf86"),
    ]
    d = Diagram(W, H, "Face-Detect MLOps v3 — Drift / Retrain / Canary Loop (T4)", zones,
                subtitle="Evidently CronJob -> Pushgateway -> PrometheusRule -> Alertmanager -> "
                         "WorkflowEventBinding -> retrain workflow (1)-(9) -> 5% canary -> human gate -> promote/rollback", **CARD)

    # ---- trigger band ----
    d.icon("evidently", 300, 235, "evidently", "Evidently\nCronJob hourly")
    d.icon("pushgw", 620, 235, "pushgateway", "Pushgateway\nexpose score")
    d.icon("promrule", 940, 235, "prometheus", "PrometheusRule\nFaceDriftHigh 10m")
    d.icon("alertmgr", 1260, 235, "alertmanager", "Alertmanager\nroute alert")
    d.icon("web", 1580, 235, "argo", "WorkflowEventBinding\nevent trigger")
    d.icon("injector", 1900, 235, "flagger", "Drift injector\ntest tool")

    # ---- serving ----
    d.icon("httproute", 500, 520, "httproute", "HTTPRoute\nweighted 95/5")
    d.icon("stable", 270, 700, "kserve", "stable IS\n@champion 95%")
    d.icon("candidate", 730, 700, "kserve", "candidate IS\n@challenger 5%")
    d.icon("kserve", 500, 880, "kserve", "KServe Standard\npredictor CPU")

    # ---- retrain workflow, serpentine (1)->(9) ----
    d.icon("s1", 1300, 520, "gpu", "(1) gpu-guard\none GPU tenant")
    d.icon("s2", 1650, 520, "lakefs", "(2) snapshot\nlakeFS + Iceberg id")
    d.icon("s3", 2000, 520, "pytorch", "(3) train\nPyTorch -> MLflow")
    d.icon("s4", 2000, 700, "greatexpectations", "(4) eval-gate\nmAP50 vs @champion")
    d.icon("s5", 1650, 700, "cosign", "(5) export + sign\nONNX + cosign")
    d.icon("s6", 1300, 700, "argo", "(6) deploy 5%\nbot commit weights")
    d.icon("s7", 1300, 880, "grafana", "(7) analyze\nPromQL error + p95")
    d.icon("s8", 1650, 880, "approval", "(8) human gate\nArgo suspend")
    d.icon("s9", 2000, 880, "httproute", "(9) promote\n/ rollback")

    # ---- registry ----
    d.icon("mlflow", 1300, 1230, "mlflow", "MLflow 3\naliases + lineage")
    d.icon("cosignreg", 1650, 1230, "cosign", "cosign\nsigned ONNX")

    # ---- trigger chain (red) ----
    d.edge("injector", "evidently", "inject drift", RED, dashed=True)
    d.edge("evidently", "pushgw", "drift score", RED, main=True)
    d.edge("pushgw", "promrule", "", RED, main=True)
    d.edge("promrule", "alertmgr", "fire 10m", RED, main=True)
    d.edge("alertmgr", "web", "event", RED, main=True)
    d.edge("web", "s1", "trigger retrain", RED, main=True, width=3.2)

    # ---- loop input: production features feed Evidently ----
    d.edge("stable", "evidently", "feature log S3 parquet", RED, dashed=True)

    # ---- serving internals ----
    d.edge("httproute", "stable", "95%", ORANGE, main=True)
    d.edge("httproute", "candidate", "5% canary", ORANGE, main=True)
    d.edge("kserve", "stable", "", SUPPORT, dashed=True)
    d.edge("kserve", "candidate", "", SUPPORT, dashed=True)

    # ---- retrain serpentine (numbered badges on edges) ----
    d.edge("s1", "s2", "", RED, main=True)
    d.edge("s2", "s3", "", RED, main=True)
    d.edge("s3", "s4", "", RED, main=True)
    d.edge("s4", "s5", "", RED, main=True)
    d.edge("s5", "s6", "", RED, main=True)
    d.edge("s6", "httproute", "(6) bot commit weights", RED, main=True)
    d.edge("s6", "s7", "", RED, main=True)
    d.edge("s7", "s8", "", RED, main=True)
    d.edge("s8", "s9", "resume", RED, main=True)
    d.edge("s9", "httproute", "(9) weight 100% / rollback", RED, main=True, width=3.2)

    # ---- canary metrics back to analyze ----
    d.edge("candidate", "s7", "canary metrics", SUPPORT, dashed=True)

    # ---- registry links ----
    d.edge("s3", "mlflow", "", GREEN, dashed=True)
    d.edge("s5", "mlflow", "@challenger", GREEN, dashed=True)
    d.edge("s9", "mlflow", "@champion", GREEN, dashed=True)
    d.edge("mlflow", "s4", "", GREEN, dashed=True)

    d.legend([
        (RED, False, "red = closed drift -> retrain -> canary loop (1) - (9)"),
        (ORANGE, False, "orange = live traffic split 95/5"),
        (GREEN, True, "dashed green = MLflow registry links"),
        (SUPPORT, True, "dashed gray = support / test tooling"),
    ], 140, 1150)

    emit(d, "v3-03-drift-retrain-canary", 2600)


if __name__ == "__main__":
    build_overview()
    build_medallion()
    build_drift()
    print("all v3 diagrams written to", OUTDIR)
