# T0 — Platform foundation (T0a cluster + GitOps, T0b hardening)

**Plan:** v3 · **Thứ tự:** T0a ngay sau P0; T0b sau T6a · **Trạng thái:** T0a đang làm (exit test chưa đạt, tạm dừng 2026-11-24); T0b chưa bắt đầu · **Hình:** [`v3-05-delivery-flow.png`](diagrams/v3/v3-05-delivery-flow.png), đáy [`v3-01-overview-editorial.png`](diagrams/v3/v3-01-overview-editorial.png)

## T0a — single-node k3s, Argo CD, Istio ambient, chart face-detect

### Công cụ + namespace

| Namespace | Công cụ | Vai trò |
|---|---|---|
| — (host) | k3s single server | cluster duy nhất; toàn bộ data dir của k3s (datastore, containerd, PV `local-path`) trên disk lớn |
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

### Việc thêm (2026-12-02, không thuộc exit test)

Hai việc dưới đây là task của T0a nhưng không thêm dòng nào vào exit test. Đầu ra của chúng (mục preset profile và bảng UI / port trong `bootstrap/README.md`) vẫn thuộc bằng chứng «Trang docs cần viết» ở mục Tiêu chí xong. Kiểm tra một nhóm bật lên rồi bị prune khi tắt được làm ở [T6a](phase-t6-observability-security.md), lúc có nhóm bật/tắt đầu tiên (`telemetry`).

1. **Preset profile cho máy ít RAM**: file values mẫu bật/tắt nhóm component bằng `profiles.<tên>` của root chart (đã có `core`, `telemetry`), truyền qua `ROOT_EXTRA_VALUES`. Dự kiến 3 preset: `minimal` (chỉ `core`), `desk`, `lab`; đường dẫn dự kiến `bootstrap/profiles/<preset>.yaml`, chốt khi làm. Mỗi phase sau thêm cờ của nhóm mình vào preset. Tắt một nhóm thì Argo CD prune workload của nhóm đó.
2. **Bảng UI / port**: một bảng duy nhất trong `bootstrap/README.md` với cột *tên · URL hoặc port · truy cập qua đâu · user / secret lấy từ đâu*. T0a mở bảng với Argo CD và gateway; mỗi phase sau thêm dòng của mình. Bảng chỉ ghi **tên Secret và cách đọc**, không ghi giá trị. Cột *truy cập qua đâu* của mọi UI là lệnh `kubectl port-forward` chạy trên host (localhost): không VPN, không inbound (quyết định 2026-12-02 trong [`plan.md`](plan.md)).

### Trạng thái thật (đến 2026-11-24)

- Bước 1–6: xong, commit `6ce403f`, `ae04000`, `aca543a`, `d2f6586`, `8096b87`, `5dfa0dd`.
- Bước 4 trên cluster: Istio ambient + gateway đã cài bằng helm tay từ values trong `apps/`; `curl` qua gateway trả boxes; Host lạ → 404; metric ztunnel báo `mutual_tls`.
- Bước 7: mới chạy `DRY_RUN` (server dry-run nhận cả 7 Application). Chưa có Application nào thật.
- Bước 8: chưa đạt.
- Hai việc thêm (preset profile, bảng UI / port; xem mục «Việc thêm» phía trên): chưa làm, mới thêm vào plan 2026-12-02.
- CI chạy trên GitHub: chưa có dữ liệu.
- Việc mở trên host: lệnh `kubectl logs/exec` bị Forbidden (đã có script sửa cần quyền root, chưa xác nhận nguyên nhân); firewall host cần cho phép dải mạng pod/service.

### Tiêu chí xong

Exit test:

- [ ] Bootstrap trên cluster trắng → `curl` qua gateway trả boxes
- [ ] Đổi `apps/face-detection/values.yaml` + push → pod mới < 10 phút, không `kubectl`
- [x] Image chạy non-root, test trong image pass
- [x] Request qua gateway là mTLS (ambient)

Bằng chứng phải nộp khi đóng phase. Giá trị chỉ ghi sau khi đo thật trên cluster; file này không điền số dự kiến.

| Số đo cần ghi | Cách đo |
|---|---|
| Thời gian bootstrap từ cluster trắng tới khi mọi Application `Synced` + `Healthy` | `time` quanh `WAIT=1 scripts/bootstrap-cluster.sh` |
| Kết quả `curl` qua gateway: HTTP status, số box, thời gian phản hồi | lệnh smoke test trong `bootstrap/README.md`, thêm `-w '%{time_total}'` |
| Thời gian từ `git push` (đổi `apps/**`) tới pod mới `Ready`, ngưỡng < 10 phút | giờ push so với `status.operationState.finishedAt` của Application và `status.startTime` của pod mới |
| Số Application `Synced` + `Healthy` trên tổng số | `kubectl get applications -n argocd` |
| RAM thật từng thành phần: Argo CD, istiod, istio-cni, ztunnel, gateway, face-detection | `kubectl top pod -A` khi cluster đã ổn định |
| RAM node và RAM host còn trống với preset đang có ở T0a (`minimal`, chỉ `core`) | `kubectl top node` và `free -m` trên host; các phase sau đo lại với preset của nhóm mình |
| Thời gian và kết quả từng job CI (`test`, `charts`, `publish`) | trang run của GitHub Actions |

Screenshot cần chụp:

- Argo CD UI: cây app-of-apps, mọi Application `Synced` + `Healthy`.
- Argo CD UI: lịch sử sync của commit đổi `apps/face-detection/values.yaml`.
- GitHub Actions: một run xanh đủ các job.
- Terminal: `curl` qua gateway trả JSON có boxes.

Trang docs cần viết:

- `bootstrap/README.md`: runbook bootstrap từ cluster trắng theo đúng lần chạy thật, mục preset profile, bảng UI / port.
- README từng thành phần core: ghi RAM đo thật.
- `README.md` gốc, mục Status: chỉ thêm các số đã đo ở bảng trên.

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

Exit test:

- [ ] Image không ký bị từ chối lúc admission
- [ ] SSO đăng nhập được với ít nhất 2 role, mỗi role chỉ thấy phần được phép
- [ ] Key sealed-secrets đã backup offline

Bằng chứng phải nộp khi đóng phase. Giá trị chỉ ghi sau khi đo thật trên cluster; file này không điền số dự kiến.

| Số đo cần ghi | Cách đo |
|---|---|
| Số vi phạm policy ở chế độ audit, ngay trước khi chuyển enforce | đếm kết quả `fail` trong `kubectl get policyreport -A` |
| Kết quả admission của một image không ký và một image đã ký | `kubectl run` với từng image, chép nguyên thông báo của API server |
| Kết quả gọi plaintext từ pod ngoài mesh vào workload sau khi bật STRICT | `curl` từ pod không gắn nhãn ambient, ghi HTTP status hoặc lỗi kết nối |
| Với mỗi role đã thử: UI nào mở được, UI nào bị chặn | đăng nhập từng role, ghi HTTP status của từng UI |
| Bản backup key sealed-secrets dùng được | so fingerprint của key backup với key trong cluster; giải mã thử một SealedSecret bằng key backup |
| RAM thật của Kyverno, sealed-secrets, Keycloak | `kubectl top pod` ở từng namespace |

Screenshot cần chụp:

- Thông báo từ chối admission của image không ký.
- Keycloak: danh sách 6 role của realm.
- Grafana và Argo CD sau khi đăng nhập SSO bằng 2 role khác nhau (4 ảnh).

Trang docs cần viết:

- Runbook hardening (dự kiến `runbooks/hardening.md`): policy nào đang enforce, cách backup và restore key sealed-secrets, cách thêm user / role.
- Bảng UI / port: thêm Keycloak; cột secret trỏ sang sealed-secrets.

## Bài tập tùy chọn

- **SEC-EXT:** OpenBao + External Secrets thay cho sealed-secrets.
- **EXTRA-NODES:** server thêm join làm k3s agent cho nhóm TRAIN / DATA-*; thiết kế vẫn single-node.

## Rủi ro

- Argo CD xung đột với release helm đã cài tay → gỡ release tay trước khi bootstrap thật nếu cần.
- Kyverno enforce sớm chặn chart bên thứ ba → luôn audit trước.
