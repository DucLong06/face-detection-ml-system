# Bootstrap (GitOps)

Argo CD app-of-apps. Everything under `apps/` and `charts/` is delivered by
Argo CD; the only manual steps are installing Argo CD and the root chart.

```bash
scripts/bootstrap-cluster.sh
```

The script is safe to re-run and does two things:

1. `helm upgrade --install` Argo CD with `bootstrap/argocd-values.yaml`
2. renders the root chart (one Application per platform component) and applies it

| Variable | Purpose |
|----------|---------|
| `TARGET_REVISION` | Branch or tag Argo CD tracks (default `main`) |
| `ARGOCD_EXTRA_VALUES` | Extra Argo CD values file kept outside git |
| `ROOT_EXTRA_VALUES` | Extra root chart values file kept outside git |
| `DRY_RUN=1` | Validate against the API server, change nothing |
| `WAIT=1` | Block until every Application is Synced and Healthy |

Root chart values worth overriding (through `ROOT_EXTRA_VALUES`):

| Value | Purpose |
|-------|---------|
| `profiles.<name>` | Switch an app group on or off |
| `istio.cni.confDir`, `istio.cni.binDir` | CNI locations when the node does not use the chart defaults |
| `faceDetection.image.repository`, `faceDetection.image.tag` | Image override for the API |
| `telemetry.gpuMetrics.enabled` | With the `telemetry` profile: also deploy `charts/gpu-metrics` (GPU gauges through the Pushgateway, three alert rules). Needs the NVIDIA container runtime on the node |

Profiles:

| Profile | Default | Apps |
|---------|---------|------|
| `core` | on | cert-manager, Istio ambient, gateway, face-detection API |
| `telemetry` | off | kube-prometheus-stack, Pushgateway, Loki, Jaeger, OpenTelemetry Collector (namespace `observability`, values in `apps/telemetry/`) |

Before switching `telemetry` on, create the Grafana admin Secret once:

```bash
kubectl create namespace observability
kubectl -n observability create secret generic grafana-admin \
  --from-literal=admin-user=admin \
  --from-literal=admin-password="$(openssl rand -base64 24)"
```

If the cluster reaches the internet through an HTTP proxy, pass it to the
Argo CD repo server (`repoServer.env`) through `ARGOCD_EXTRA_VALUES`,
never from a committed file.

The gateway is ClusterIP only. Smoke test from the node:

```bash
GW=$(kubectl -n istio-ingress get svc public-gateway-istio -o jsonpath='{.spec.clusterIP}')
curl -H 'Host: face-detection.local' -F file=@face.jpg http://$GW:8080/detect/faces
```
