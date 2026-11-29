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

### Tiêu chí xong

- [ ] Trace của API thấy trong Jaeger
- [ ] Log pod thấy trong Loki
- [ ] Alert test bắn tới receiver

## T6b — backup, restore drill, dashboard, demo endpoint

### Công cụ

| Nơi | Công cụ | Vai trò |
|---|---|---|
| cluster → VPS | restic | backup mỗi đêm (Postgres dump, MLflow, key cần thiết); VPS chỉ làm đích backup |
| `observability` | Grafana | dashboard drift + GPU |
| (tùy chọn) | Cloudflare Tunnel | chỉ bật khi demo, không mở inbound port; JWT + rate limit ở gateway |

### Bước

1. restic → VPS (A16), lịch hằng đêm.
2. Restore drill trên cluster trắng (A17): dựng lại từ git + restore dữ liệu.
3. Dashboard drift / GPU.
4. Demo endpoint qua Cloudflare Tunnel khi cần.

### Tiêu chí xong

- [ ] Restore trên cluster trắng trả lại lịch sử MLflow
- [ ] Dashboard drift + GPU dùng được

## Bài tập tùy chọn

- **OBS-EXT:** ECK (log full-text), Thanos sidecar (metrics dài hạn).

## Đã loại (lịch sử)

Plan tháng 6/2026 dùng ELK cho log và Thanos trong core. v3 loại: stack Elasticsearch tốn nhiều GiB always-on, Filebeat/Promtail hết thời; Loki qua OTel Collector đủ cho một node.

## Rủi ro

- Chart Loki OSS nằm ở repo `grafana-community`; chart `grafana/loki` mới là bản Enterprise.
- ServiceMonitor của app (wave 4) lỗi cho tới khi CRD của kube-prometheus-stack có → Argo CD tự retry, cần xem thật.
