# T0 — Platform foundation (T0a cluster + GitOps, T0b hardening)

**Plan:** v3 · **Thứ tự:** T0a ngay sau P0; T0b sau T6a · **Trạng thái:** T0a đang làm (exit test chưa đạt, tạm dừng 2026-11-24); T0b chưa bắt đầu · **Hình:** [`v3-05-delivery-flow.png`](diagrams/v3/v3-05-delivery-flow.png), đáy [`v3-01-overview-editorial.png`](diagrams/v3/v3-01-overview-editorial.png)

## T0a — single-node k3s, Argo CD, Istio ambient, chart face-detect

### Công cụ + namespace

| Namespace | Công cụ | Vai trò |
|---|---|---|
| — (host) | k3s single server | cluster duy nhất; data trên disk lớn; StorageClass `local-path` |
| `argocd` | Argo CD 3.6 | app-of-apps, pull từ git, profile flags bật/tắt nhóm |
| `cert-manager` | cert-manager | cert cho webhook / TLS nội bộ |
| `istio-system` | Istio ambient (base, istiod, cni, ztunnel) | mesh không sidecar, mTLS |
| `istio-ingress` | Gateway `public-gateway` (Gateway API) | `ClusterIP` port 8080, không LoadBalancer, không host port |
| `face-detection` | chart `charts/face-detection` | API FastAPI + HTTPRoute |

Repo: `bootstrap/` (root chart, Application có sync-wave), `apps/` (values từng thành phần), `scripts/bootstrap-cluster.sh`, `.github/workflows/ci.yaml`.

### Bước

1. Sửa app: base `python:3.12-slim`, non-root, tracing OTLP-only, tách `requirements.txt` / `requirements-dev.txt`. **Không** xóa `models/` hay `notebooks/` khỏi git (image L1 cần).
2. Chart face-detect: HTTPRoute thay Ingress, probe, chỉ `requests`.
3. Endpoint `POST /detect/faces` trả JSON boxes (để exit test có boxes).
4. Istio ambient + Gateway; namespace workload gắn nhãn ambient.
5. Khung GitOps: root chart app-of-apps + profile `core`; giá trị riêng của host truyền lúc bootstrap từ file ngoài git.
6. CI: test trong image (`--network none`), scan, lint chart, publish GHCR + cosign keyless chỉ trên `main`; action pin SHA.
7. Bootstrap thật bằng Argo CD trên cluster, để Argo CD nhận lại các release đã cài tay.
8. Exit test.

### Trạng thái thật (đến 2026-11-24)

- Bước 1–6: xong, commit `6ce403f`, `ae04000`, `aca543a`, `d2f6586`, `8096b87`, `5dfa0dd`.
- Bước 4 trên cluster: Istio ambient + gateway đã cài bằng helm tay từ values trong `apps/`; `curl` qua gateway trả boxes; Host lạ → 404; metric ztunnel báo `mutual_tls`.
- Bước 7: mới chạy `DRY_RUN` (server dry-run nhận cả 7 Application). Chưa có Application nào thật.
- Bước 8: chưa đạt.
- CI chạy trên GitHub: chưa có dữ liệu.
- Việc mở trên host: lệnh `kubectl logs/exec` bị Forbidden (đã có script sửa cần quyền root, chưa xác nhận nguyên nhân); firewall host cần cho phép dải mạng pod/service.

### Tiêu chí xong

- [ ] Bootstrap trên cluster trắng → `curl` qua gateway trả boxes
- [ ] Đổi `apps/face-detection/values.yaml` + push → pod mới < 10 phút, không `kubectl`
- [x] Image chạy non-root, test trong image pass
- [x] Request qua gateway là mTLS (ambient)

## T0b — Kyverno CEL, mTLS STRICT, sealed-secrets, Keycloak

### Công cụ + namespace (dự kiến, chốt khi làm)

| Namespace | Công cụ | Vai trò |
|---|---|---|
| `kyverno` | Kyverno ≥ 1.19, kiểu CEL (`ValidatingPolicy`, `ImageValidatingPolicy`) | policy admission: audit trước, rồi enforce; chỉ nhận image đã ký |
| `istio-system` | PeerAuthentication STRICT | mTLS bắt buộc |
| `kube-system` | sealed-secrets | secret trong git dạng mã hóa; key backup offline (A9) |
| `keycloak` (profile SEC) | Keycloak | SSO, 6 role: `user`, `data-analyst`, `data-engineer`, `data-scientist`, `ml-engineer`, `admin` |

### Bước

1. Kyverno ở chế độ audit, đọc báo cáo, rồi chuyển enforce.
2. `ImageValidatingPolicy` kiểm chữ ký cosign keyless của image GHCR.
3. mTLS STRICT cho namespace workload; NetworkPolicy default-deny có chừa HBONE.
4. sealed-secrets + backup key offline.
5. Keycloak trong profile SEC; OIDC cho Grafana, Argo CD, MLflow theo role.

### Tiêu chí xong

- [ ] Image không ký bị từ chối lúc admission
- [ ] SSO đăng nhập được với ít nhất 2 role, mỗi role chỉ thấy phần được phép
- [ ] Key sealed-secrets đã backup offline

## Bài tập tùy chọn

- **SEC-EXT:** OpenBao + External Secrets thay cho sealed-secrets.
- **EXTRA-NODES:** server thêm join làm k3s agent cho nhóm TRAIN / DATA-*; thiết kế vẫn single-node.

## Rủi ro

- Argo CD xung đột với release helm đã cài tay → gỡ release tay trước khi bootstrap thật nếu cần.
- Kyverno enforce sớm chặn chart bên thứ ba → luôn audit trước.
