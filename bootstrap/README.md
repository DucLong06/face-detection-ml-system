# Bootstrap (GitOps)

Argo CD app-of-apps. Everything under `apps/` and `charts/` is delivered by
Argo CD; the only manual steps are installing Argo CD and the root chart.

```bash
helm repo add argo https://argoproj.github.io/argo-helm

# 1. Argo CD itself
helm upgrade --install argocd argo/argo-cd --version 10.18.2 \
  -n argocd --create-namespace -f bootstrap/argocd-values.yaml --wait

# 2. Root chart: renders one Application per platform component
helm template root bootstrap -n argocd | kubectl apply -n argocd -f -
```

Useful overrides for step 2:

| Value | Purpose |
|-------|---------|
| `targetRevision` | Branch or tag Argo CD tracks (default `main`) |
| `profiles.<name>` | Switch an app group on or off |
| `istio.cni.confDir`, `istio.cni.binDir` | CNI locations when the node does not use the chart defaults |
| `faceDetection.image.repository`, `faceDetection.image.tag` | Image override for the API |

If the cluster reaches the internet through an HTTP proxy, pass it to the
Argo CD repo server at install time from your environment
(`repoServer.env`), never from a committed file.

The gateway is ClusterIP only. Smoke test from the node:

```bash
GW=$(kubectl -n istio-ingress get svc public-gateway-istio -o jsonpath='{.spec.clusterIP}')
curl -H 'Host: face-detection.local' -F file=@face.jpg http://$GW:8080/detect/faces
```
