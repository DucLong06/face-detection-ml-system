<!-- omit in toc -->
# Face Detection ML System

A YOLOv11 face detection API and the platform around it: container build,
signed images, GitOps delivery with Argo CD, an Istio ambient mesh with
Gateway API routing, and an opt-in telemetry stack. Everything targets a
single-node Kubernetes cluster that can run on one machine.

<!-- omit in toc -->
## Table of Contents
- [Architecture](#architecture)
- [Components](#components)
- [API](#api)
- [Delivery pipeline](#delivery-pipeline)
- [GitOps and sync waves](#gitops-and-sync-waves)
- [Observability](#observability)
- [Quick start](#quick-start)
  - [Run the API locally](#run-the-api-locally)
  - [Bootstrap a cluster](#bootstrap-a-cluster)
- [Repository structure](#repository-structure)
- [Status](#status)
- [Roadmap](#roadmap)
- [Legacy: GKE + Jenkins](#legacy-gke--jenkins)

## Architecture

![System overview: people, roles and the closed loop](newplans/diagrams/v3/v3-01-overview-editorial.png)

The overview above maps the whole plan-v3 platform: who does what (engineers,
data engineer, data scientist, API client, ML engineer, data analyst, admin —
each gated by a Keycloak role), the medallion lakehouse, GPU training, canary
serving, the drift loop, and the Argo Workflows bar that orchestrates every
job. Every arrow is labeled with the action it carries.

Two paths meet at the API:

- **Delivery path (top).** Changes arrive as pull requests; GitHub Actions
  tests, scans and lints. On `main` the image is pushed to GHCR and signed. Argo CD
  pulls the manifests from git and syncs the cluster; nothing is applied with
  `kubectl` by hand after the bootstrap.
- **Request path (bottom).** A client reaches the Istio gateway, which is a
  `ClusterIP` service on port 8080 (no LoadBalancer, no host port). An
  `HTTPRoute` forwards `/detect`, `/docs`, `/openapi.json` and `/health` to
  the API. Traffic between the gateway and the pod is mTLS through the
  ambient data plane, without sidecars.

## Components

| Component | Where | Role |
|-----------|-------|------|
| Face Detection API | `api/`, `Dockerfile`, `models/` | FastAPI service running a YOLOv11n face model on CPU; non-root image with separate `test` and `runtime` targets |
| Application chart | `charts/face-detection/` | Deployment, Service, HTTPRoute, plus ServiceMonitor, alert rules and a Grafana dashboard behind `monitoring.enabled` |
| GPU gauges | `charts/gpu-metrics/` | Reads `nvidia-smi` and pushes gauges to the Pushgateway; does not request a GPU resource |
| GitOps root | `bootstrap/` | Argo CD app-of-apps chart; one Application per platform component, grouped by profile flags |
| Component values | `apps/` | Values files for cert-manager, Istio (base, istiod, CNI, ztunnel), the gateway and the telemetry charts |
| CI | `.github/workflows/ci.yaml` | Test, scan, lint, publish, sign; third-party actions pinned to commit SHAs |
| Bootstrap script | `scripts/bootstrap-cluster.sh` | Installs Argo CD and applies the root chart; safe to re-run |

Resource policy: every workload sets `requests` only. Limits are
intentionally not set.

## API

| Method | Path | Returns |
|--------|------|---------|
| `GET` | `/health` | `{"status": "healthy"}` |
| `POST` | `/detect/faces` | JSON: `total_faces`, `image` (width, height), `boxes[]` (`xmin`, `ymin`, `xmax`, `ymax`, `confidence`, `class_id`, `class_name`), `processing_time` |
| `POST` | `/detect/faces/image` | The input image with boxes drawn (JPEG); headers `X-Total-Faces`, `X-Processing-Time` |
| `GET` | `/metrics` | Prometheus metrics; reachable inside the cluster only, the HTTPRoute does not expose it |

Both `POST` endpoints take a multipart form field named `file`.

| Environment variable | Purpose |
|----------------------|---------|
| `OTEL_EXPORTER_OTLP_ENDPOINT` | OTLP gRPC endpoint for traces. Unset: spans are created but not exported |
| `OTEL_EXPORTER_OTLP_INSECURE` | `true` (default) for a plaintext collector endpoint |
| `OTEL_SERVICE_NAME` | Service name on spans (default `face-detection`) |

## Delivery pipeline

![Delivery flow: build, scan, sign, admit](newplans/diagrams/v3/v3-05-delivery-flow.png)

The picture shows one delivery story: push, build, scan, push, sign, pull
manifests, admit, run.

| Stage | Job | What it does |
|-------|-----|--------------|
| Test | `test` | Builds the `test` image target and runs pytest in it with `--network none` |
| Scan | `test` | Builds the `runtime` target and scans it with Grype; fails on critical findings that have a fix |
| Lint | `charts` | `helm lint` and `helm template` for both charts and the root chart, with and without the telemetry profile |
| Publish | `publish` | Pushes `ghcr.io/<repo>` tagged with the short SHA and `main`, with SBOM and provenance attestations |
| Sign | `publish` | `cosign sign` by digest, keyless through GitHub OIDC |
| Sync | Argo CD | Applies the Applications in sync-wave order (next section) |

The picture shows the stages in gate order. In the workflow `test` and
`charts` run in parallel, and `publish` needs both and runs only for `main`.
Pull requests never see registry credentials.

## GitOps and sync waves

`bootstrap/` renders one Argo CD Application per component. All of them use
automated sync with prune and self-heal. Profiles switch groups on and off;
turning a profile off prunes its workloads.

| Wave | Profile `core` (default on) | Profile `telemetry` (default off) |
|------|-----------------------------|-----------------------------------|
| 0 | cert-manager, istio-base | |
| 1 | istiod, istio-cni | |
| 2 | ztunnel | kube-prometheus-stack |
| 3 | gateway | Pushgateway, Loki, Jaeger |
| 4 | face-detection | OpenTelemetry Collector, gpu-metrics (extra flag) |

When `telemetry` is on, the root chart also turns on `monitoring.enabled`
for the API chart and points its trace export at the collector. Host-specific
values (CNI directories, image override, proxy settings for the Argo CD repo
server) are passed at bootstrap time from files kept outside git; see
[bootstrap/README.md](bootstrap/README.md).

## Observability

These pieces sit in the **Observe + drift loop** lane of the
[architecture overview](#architecture).

- **Metrics.** Prometheus scrapes the API through a ServiceMonitor.
  Batch-style sources (GPU gauges now, drift reports later) push to the
  Pushgateway.
- **Logs.** The OpenTelemetry Collector runs as a daemonset, tails pod log
  files and ships them to Loki over OTLP.
- **Traces.** The API exports OTLP to the collector, which forwards to
  Jaeger v2 with an embedded Badger store.
- **Dashboards.** Grafana gets Prometheus, Loki and Jaeger as data sources.
  The API chart ships its own dashboard as a ConfigMap.

| Metric | Type | Meaning |
|--------|------|---------|
| `http_requests_total` | counter | Requests by route template, method and status |
| `http_request_duration_seconds` | histogram | Request latency by route template and method |
| `face_detection_inference_duration_seconds` | histogram | Model inference time per image |
| `face_detection_faces_per_image` | histogram | Faces detected per image |
| `face_detection_confidence` | histogram | Confidence of each detected face |
| `gpu_*` | gauges | Utilization, memory, temperature, power, fan (from `charts/gpu-metrics`) |

Alert rules: `FaceDetectionDown`, `FaceDetectionHighErrorRate`,
`FaceDetectionSlowInference`, `GpuMetricsStale`, `GpuTemperatureHigh`,
`GpuMemoryAlmostFull`.

## Quick start

### Run the API locally

```bash
# Unit tests, inside the image, without network
docker build --target test -t face-detection:test .
docker run --rm --network none face-detection:test

# Serve
docker build -t face-detection .
docker run --rm -p 8000:8000 face-detection

curl http://localhost:8000/health
curl -F file=@api/test_face.jpg http://localhost:8000/detect/faces
curl -F file=@api/test_face.jpg http://localhost:8000/detect/faces/image -o out.jpg
```

### Bootstrap a cluster

Needs `kubectl` and `helm` pointed at an empty cluster.

```bash
# Validate against the API server, change nothing
DRY_RUN=1 scripts/bootstrap-cluster.sh

# Install Argo CD, apply the root chart, wait for every Application
WAIT=1 scripts/bootstrap-cluster.sh
```

Smoke test from the node (the gateway is `ClusterIP` only):

```bash
GW=$(kubectl -n istio-ingress get svc public-gateway-istio -o jsonpath='{.spec.clusterIP}')
curl -H 'Host: face-detection.local' -F file=@api/test_face.jpg http://$GW:8080/detect/faces
```

Variables, profiles and the telemetry prerequisites are documented in
[bootstrap/README.md](bootstrap/README.md).

## Repository structure

```
.
├── api/                      # FastAPI service, metrics, tests
├── models/                   # YOLOv11n face weights
├── Dockerfile                # base / test / runtime targets
├── charts/
│   ├── face-detection/       # application chart
│   ├── gpu-metrics/          # GPU gauges through the Pushgateway
│   └── nginx-ingress/        # legacy
├── apps/                     # values per platform component
│   ├── cert-manager/
│   ├── istio/
│   ├── gateway/
│   ├── face-detection/
│   └── telemetry/
├── bootstrap/                # Argo CD app-of-apps chart
├── scripts/
│   └── bootstrap-cluster.sh
├── .github/workflows/ci.yaml
├── images/diagrams/          # earlier README diagrams (HTML source + PNG), replaced by newplans/diagrams/v3
├── newplans/                 # roadmap documents and design diagrams
├── notebooks/                # training notebooks
└── infrastructure/, Jenkinsfile, custom_images/, monitoring/   # legacy (GKE + Jenkins)
```

## Status

Progress as of 2026-11-24: P0 (spikes) is done, T0a is in progress and its
exit test has not passed yet, the later phases have not started.

| Area | State |
|------|-------|
| P0 spikes | S1, S3, S4, S5, S6 passed; S2 (local LLM) deferred because RAG is outside core |
| API image | Built and tested: pytest in the image, real inference checked through the gateway |
| Application chart | Installed on a local single-node cluster; HTTPRoute accepted, requests served through the Istio gateway over mTLS |
| Istio ambient + gateway | Installed from the values in `apps/`; a request with an unknown `Host` returns 404 |
| GPU gauges | Chart tested in a throwaway namespace; values matched `nvidia-smi` on the host |
| Argo CD app-of-apps | Rendered and accepted by a server-side dry run; first live sync is the next step |
| Telemetry profile | Values rendered; collector, Jaeger, Loki and Alertmanager configs pass their own validators; not installed yet |
| CI workflow | Passes `actionlint`; has not run on GitHub yet (it runs for pull requests and `main`) |

## Roadmap

![Roadmap: nine phases to a closed drift loop](newplans/diagrams/v3/v3-04-roadmap-phases.png)

| Phase | Scope |
|-------|-------|
| P0 | Design sign-off, spikes S1-S6 for the risky pieces |
| T0a | Single-node cluster, Argo CD, Istio ambient, application chart |
| T6a | Prometheus, OpenTelemetry Collector, Loki, Jaeger v2 |
| T0b | Kyverno policies, strict mTLS, sealed-secrets, Keycloak |
| T1 | SeaweedFS, CloudNativePG, lakeFS, Lakekeeper; bronze, silver and gold tables |
| T2 | MLflow, training with pinned wheels, ONNX export, signed model artifacts |
| T3 | KServe in Standard mode, weighted HTTPRoute |
| T4 | Drift detection that triggers retraining, evaluation gate, canary, human approval |
| T6b | Backups with a restore drill, dashboards, optional demo tunnel |

T4 is the main milestone. RAG is not part of the core roadmap; it is an
optional exercise (RAG-EXT), like the other `-EXT` exercises that bring in
heavier tools after their core phase. The plan, exit tests and current
progress are in [newplans/plan.md](newplans/plan.md); design diagrams and the
architecture review are in [newplans/](newplans/).

## Legacy: GKE + Jenkins

The first version of this project ran on Google Kubernetes Engine with
Terraform, Ansible, Jenkins, nginx ingress and the ELK stack. That
walkthrough, with its screenshots, is kept in
[README-legacy-gke.md](README-legacy-gke.md).
