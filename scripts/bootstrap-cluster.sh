#!/usr/bin/env bash
# Bootstrap the platform on an empty cluster: install Argo CD, then hand
# everything else to the app-of-apps chart in bootstrap/.
#
# Safe to re-run: every step is an upgrade/apply.
#
# Environment:
#   KUBECONFIG            cluster to bootstrap (kubectl/helm default applies)
#   TARGET_REVISION       branch or tag Argo CD tracks        (default: main)
#   ARGOCD_CHART_VERSION  argo-cd chart version               (default: 10.18.2)
#   ARGOCD_EXTRA_VALUES   optional values file for Argo CD, kept outside git
#                         (e.g. repo-server proxy env for the local network)
#   ROOT_EXTRA_VALUES     optional values file for the root chart, kept outside
#                         git (e.g. node specific CNI directories, image override)
#   DRY_RUN=1             render and validate against the API server, change nothing
#   WAIT=1                wait until every Application is Synced and Healthy
#   WAIT_TIMEOUT          seconds to wait when WAIT=1         (default: 1800)
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

TARGET_REVISION="${TARGET_REVISION:-main}"
ARGOCD_CHART_VERSION="${ARGOCD_CHART_VERSION:-10.18.2}"
ARGOCD_NAMESPACE="argocd"
DRY_RUN="${DRY_RUN:-0}"
WAIT="${WAIT:-0}"
WAIT_TIMEOUT="${WAIT_TIMEOUT:-1800}"

log() { printf '[bootstrap] %s\n' "$*" >&2; }

for bin in helm kubectl; do
  command -v "$bin" >/dev/null || { log "missing required tool: $bin"; exit 1; }
done

for var in ARGOCD_EXTRA_VALUES ROOT_EXTRA_VALUES; do
  file="${!var:-}"
  if [[ -n "$file" && ! -f "$file" ]]; then
    log "$var points to a missing file: $file"
    exit 1
  fi
done

kubectl version --request-timeout=10s >/dev/null || { log "cluster not reachable"; exit 1; }

argocd_args=(-f bootstrap/argocd-values.yaml)
[[ -n "${ARGOCD_EXTRA_VALUES:-}" ]] && argocd_args+=(-f "$ARGOCD_EXTRA_VALUES")

root_args=(--set-string "targetRevision=${TARGET_REVISION}")
[[ -n "${ROOT_EXTRA_VALUES:-}" ]] && root_args+=(-f "$ROOT_EXTRA_VALUES")

render_root() {
  # Keep only the manifest stream: some helm setups print warnings on stdout.
  helm template root bootstrap -n "$ARGOCD_NAMESPACE" "${root_args[@]}" \
    | sed -n '/^---$/,$p'
}

if [[ "$DRY_RUN" == "1" ]]; then
  log "dry run: rendering Argo CD ${ARGOCD_CHART_VERSION}"
  helm repo add argo https://argoproj.github.io/argo-helm --force-update >/dev/null
  helm template argocd argo/argo-cd --version "$ARGOCD_CHART_VERSION" \
    -n "$ARGOCD_NAMESPACE" "${argocd_args[@]}" >/dev/null
  log "dry run: validating root chart (revision ${TARGET_REVISION})"
  render_root | kubectl apply -n "$ARGOCD_NAMESPACE" --dry-run=server -f -
  exit 0
fi

log "1/3 Argo CD ${ARGOCD_CHART_VERSION}"
helm repo add argo https://argoproj.github.io/argo-helm --force-update >/dev/null
helm upgrade --install argocd argo/argo-cd --version "$ARGOCD_CHART_VERSION" \
  -n "$ARGOCD_NAMESPACE" --create-namespace "${argocd_args[@]}" \
  --wait --timeout 15m >/dev/null

log "2/3 root chart (revision ${TARGET_REVISION})"
render_root | kubectl apply -n "$ARGOCD_NAMESPACE" -f -

if [[ "$WAIT" != "1" ]]; then
  log "3/3 skipped (set WAIT=1 to wait for the Applications)"
  exit 0
fi

log "3/3 waiting up to ${WAIT_TIMEOUT}s for Applications"
deadline=$((SECONDS + WAIT_TIMEOUT))
while true; do
  pending="$(kubectl -n "$ARGOCD_NAMESPACE" get applications.argoproj.io \
    -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.status.sync.status}{" "}{.status.health.status}{"\n"}{end}' \
    | awk '$2 != "Synced" || $3 != "Healthy"')"
  if [[ -z "$pending" ]]; then
    log "all Applications are Synced and Healthy"
    break
  fi
  if (( SECONDS >= deadline )); then
    log "timed out; still pending:"
    printf '%s\n' "$pending" >&2
    exit 1
  fi
  sleep 15
done
