# T6 — Observability (T6a telemetry core, T6b vận hành)

**Plan:** v3 · **Thứ tự:** T6a ngay sau T0a; T6b là phase cuối của core · **Trạng thái:** T6a đã chuẩn bị trước (render + validate), chưa cài; T6b chưa bắt đầu · **Hình:** lane Observe của [`v3-01-overview-editorial.png`](diagrams/v3/v3-01-overview-editorial.png)

## T6a — Prometheus, OTel Collector, Loki, Jaeger v2, GPU metrics

### Công cụ + namespace

| Namespace | Công cụ | Vai trò |
|---|---|---|
| `observability` | kube-prometheus-stack (Prometheus 3, Alertmanager, Grafana) | metrics, alert, dashboard |
| `observability` | Pushgateway | nguồn dạng batch (GPU gauges, drift score ở T4) |
| `observability` | OpenTelemetry Collector (daemonset) | tail log pod → Loki; nhận OTLP trace → Jaeger |
| `observability` | Loki (single binary, filesystem) | log |
| `observability` | Jaeger v2 (Badger) | trace |
| `observability` | chart `charts/gpu-metrics` | đọc `nvidia-smi`, đẩy gauge lên Pushgateway; không xin GPU nên không phải tenant GPU |

Repo: `apps/telemetry/` (values), `bootstrap/templates/telemetry.yaml` (profile `telemetry`, mặc định tắt), `monitoring.enabled` trong chart face-detect (ServiceMonitor, PrometheusRule, dashboard).

### Trạng thái thật (đến 2026-11-24)

- Đã commit: values 5 chart (`b638d36`), `/metrics` của app (`1beab33`), ServiceMonitor + alert rules + dashboard (`9b598e1`), scan image trong CI (`a88ce89`), chart `gpu-metrics` (`fa083c3`).
- Đã kiểm: `helm template` + server dry-run; config collector / Jaeger / Loki / Alertmanager pass validator của chính chúng; `promtool test rules` pass; chart `gpu-metrics` chạy thử trong namespace tạm, giá trị khớp `nvidia-smi` trên host, rồi đã xóa namespace tạm.
- Chưa: cài thật lên cluster (chờ T0a xong); receiver thật cho Alertmanager; Prometheus scrape pod trong namespace ambient; export trace thật.

### Việc thêm (2026-12-02, chưa làm)

1. **Script sinh secret**: `scripts/gen-secrets.sh` (tên dự kiến) sinh giá trị ngẫu nhiên (`openssl rand`) cho mọi secret phải tạo tay, bắt đầu với `grafana-admin` mà profile `telemetry` cần, ghi vào file `.env` (đã có trong `.gitignore`), rồi tạo Secret trong cluster từ file đó. Chạy lại không ghi đè giá trị đã có. Thay cho bước `kubectl create secret` gõ tay trong `bootstrap/README.md`. Từ T0b giá trị đi tiếp qua sealed-secrets; script vẫn là nơi sinh.
2. **Bảng UI / port** (mở ở T0a): thêm Grafana, Prometheus, Alertmanager, Jaeger, Pushgateway.
3. **Preset profile** (mở ở T0a): thêm cờ `telemetry` và `telemetry.gpuMetrics.enabled` vào preset phù hợp. T6a là nơi chứng minh hành vi bật / tắt: bật `telemetry` thì workload của nhóm lên, tắt thì Argo CD prune.

### Tiêu chí xong

Exit test:

- [ ] Trace của API thấy trong Jaeger
- [ ] Log pod thấy trong Loki
- [ ] Alert test bắn tới receiver
- [ ] Bật profile `telemetry` bằng file preset (không `kubectl`) → workload của nhóm lên; tắt profile → Argo CD prune các workload đó
- [ ] Script sinh secret chạy được trên máy trắng; `git status` không thấy file env; `git check-ignore` xác nhận file bị ignore

Bằng chứng phải nộp khi đóng phase. Giá trị chỉ ghi sau khi đo thật trên cluster; file này không điền số dự kiến.

| Số đo cần ghi | Cách đo |
|---|---|
| Số trace Jaeger nhận được trên số request thử đã gửi | gửi N request `POST /detect/faces` qua gateway, đếm trace của service trong Jaeger |
| Độ trễ log: từ lúc pod ghi một dòng có marker tới khi query ra trong Loki | ghi marker kèm timestamp, lặp query LogQL tới khi thấy |
| Thời gian alert test: từ lúc điều kiện đúng tới khi receiver nhận | giờ tạo điều kiện so với giờ nhận ở receiver |
| Số target `up` trên tổng số target | PromQL `count(up == 1)` và `count(up)` |
| Thời gian từ push đổi cờ `telemetry` tới khi workload nhóm lên (bật) và tới khi bị prune (tắt) | giờ push so với `status.operationState.finishedAt` của Application sync; đo cả hai chiều: sau khi bật và sau khi tắt |
| 8 gauge `gpu_*` có trên Pushgateway và khớp `nvidia-smi` trên host | so `gpu_memory_used_mebibytes`, `gpu_temperature_celsius` với output `nvidia-smi` cùng lúc |
| RAM thật từng pod namespace `observability` | `kubectl top pod -n observability` |
| Dung lượng PVC đã dùng của Prometheus, Loki, Jaeger sau một ngày chạy | `kubectl exec ... df -h` hoặc metric `kubelet_volume_stats_used_bytes` |

Screenshot cần chụp:

- Grafana: dashboard face-detection có dữ liệu thật.
- Jaeger: một trace của request `/detect/faces`.
- Grafana Explore: log của pod face-detection lấy từ Loki.
- Alertmanager: alert test ở trạng thái firing, kèm tin nhận được ở receiver.
- Prometheus: trang Targets.

Trang docs cần viết:

- README nhóm telemetry (dự kiến `apps/telemetry/README.md`): cách bật profile, RAM đo thật, cách tìm trace / log / alert.
- `bootstrap/README.md`: thay bước tạo secret tay bằng script; cập nhật bảng UI / port.
- `README.md` gốc, mục Observability / Status: chỉ thêm số đã đo.

## T6b — backup, restore drill, dashboard, demo endpoint

### Công cụ

| Nơi | Công cụ | Vai trò |
|---|---|---|
| cluster → VPS | restic | backup mỗi đêm (Postgres dump, MLflow, key cần thiết); VPS chỉ làm đích backup. restic mã hoá phía client, đi SFTP/SSH hoặc rest-server HTTPS, không cần VPN |
| `observability` | Grafana | dashboard drift + GPU |
| (tùy chọn) | Cloudflare Tunnel | chỉ bật khi demo, không mở inbound port; JWT + rate limit ở gateway |

### Bước

1. restic → VPS (A16), lịch hằng đêm.
2. Restore drill trên cluster trắng (A17): dựng lại từ git + restore dữ liệu.
3. Dashboard drift / GPU.
4. Demo endpoint qua Cloudflare Tunnel khi cần.

### Tiêu chí xong

Exit test:

- [ ] Restore trên cluster trắng trả lại lịch sử MLflow
- [ ] Dashboard drift + GPU dùng được

Bằng chứng phải nộp khi đóng phase. Giá trị chỉ ghi sau khi đo thật trên cluster; file này không điền số dự kiến.

| Số đo cần ghi | Cách đo |
|---|---|
| Thời gian chạy và dung lượng của một lần backup đêm | log của job backup, `restic stats` |
| Kết quả kiểm toàn vẹn repository backup | `restic check` |
| Thời gian restore drill: từ cluster trắng tới khi MLflow trả lại lịch sử | giờ bắt đầu bootstrap so với giờ query MLflow đầu tiên thành công |
| Tuổi của bản backup dùng để restore | thời điểm snapshot trong `restic snapshots` so với giờ bắt đầu drill |
| Số run và số model version của MLflow trước backup và sau restore | đếm qua MLflow API ở hai thời điểm, hai số phải bằng nhau |
| Nếu bật demo endpoint: kết quả gọi `/detect` qua tunnel, và kết quả request không có JWT | `curl` từ ngoài mạng, ghi HTTP status |

Screenshot cần chụp:

- Grafana: dashboard drift và dashboard GPU có dữ liệu thật.
- MLflow UI sau restore: danh sách run và model.
- Terminal: `restic snapshots`.

Trang docs cần viết:

- Runbook backup / restore (dự kiến `runbooks/backup-restore.md`): lịch backup, từng lệnh restore theo đúng lần drill thật.
- Runbook demo endpoint (chỉ khi bật).
- Bảng UI / port: bản đầy đủ của core.
- `README.md` gốc, mục Status: kết quả cuối của core, chỉ số đã đo.

## Bài tập tùy chọn

- **OBS-EXT:** ECK (log full-text), Thanos sidecar (metrics dài hạn).

## Đã loại (lịch sử)

Plan tháng 6/2026 dùng ELK cho log và Thanos trong core. v3 loại: stack Elasticsearch tốn nhiều GiB always-on, Filebeat/Promtail hết thời; Loki qua OTel Collector đủ cho một node.

## Rủi ro

- Chart Loki OSS nằm ở repo `grafana-community`; chart `grafana/loki` mới là bản Enterprise.
- ServiceMonitor của app (wave 4) lỗi cho tới khi CRD của kube-prometheus-stack có → Argo CD tự retry, cần xem thật.
