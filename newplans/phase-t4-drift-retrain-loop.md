# T4 — Drift → retrain → canary ★ (mốc chính của core)

**Plan:** v3 · **Thứ tự:** sau T3, trước T6b · **Trạng thái:** chưa bắt đầu · **Hình:** [`v3-03-drift-retrain-canary.png`](diagrams/v3/v3-03-drift-retrain-canary.png)

## Tổng quan

Vòng kín tách "MLOps" khỏi "deploy model lên k8s": drift → alert → retrain tự động → canary 5% → **người duyệt** → promote hoặc rollback. Mọi phụ thuộc nằm trong CORE always-on.

## Công cụ + namespace (dự kiến, chốt khi làm)

| Namespace | Công cụ | Vai trò |
|---|---|---|
| `observability` | Evidently 0.7 (CronJob mỗi giờ) | so cửa sổ feature log hiện tại với Gold snapshot → drift score |
| `observability` | Pushgateway, Prometheus, Alertmanager | nhận score, rule `FaceDriftHigh` (`for: 10m`), route alert |
| `argo` | Argo Workflows event endpoint + WorkflowEventBinding | alert → khởi động workflow retrain |
| `argo`, `mlflow`, `face-detection` | workflow retrain, MLflow, KServe | train, eval, canary, promote |

## Vòng lặp

```
predictor -> feature row mỗi request -> S3 Parquet (theo giờ)
Evidently CronJob: cửa sổ hiện tại vs Gold snapshot -> drift score -> Pushgateway
PrometheusRule FaceDriftHigh (for: 10m) -> Alertmanager -> Argo Workflows event -> WorkflowEventBinding
workflow retrain:
  1 gpu-guard (dọn tenant GPU khác)    2 snapshot (lakeFS commit + Iceberg snapshot)
  3 train trên GPU -> MLflow           4 eval gate mAP50 vs @champion (dừng nếu kém hơn)
  5 export ONNX + cosign -> @challenger
  6 deploy candidate 5% (bot commit HTTPRoute)   7 analyze PromQL error / p95
  8 approve: bước suspend — người duyệt resume / stop (human gate)
  9 promote (weight 100, alias @champion) hoặc rollback (revert commit canary)
```

Reproducibility: mỗi run MLflow mang `git_sha`, `lakefs_commit`, `iceberg_snapshot_id`, image digest. **Drift injector** tiêm ảnh lệch phân phối để lặp lại vòng mà không cần đội gán nhãn.

## Bước

1. Evidently CronJob + reference là Gold snapshot.
2. Pushgateway + PrometheusRule `FaceDriftHigh` + route Alertmanager → event endpoint.
3. WorkflowEventBinding + workflow retrain 9 bước. Bước 3 (train) cầm mutex `gpu-train` dùng chung với workflow train T2: alert bắn đúng lúc Data scientist đang train thì retrain chờ Pending, không tranh GPU.
4. Bước canary: bot commit HTTPRoute weight vào git, Argo CD đồng bộ.
5. Bước suspend chờ người duyệt (A12).
6. Drift injector; dashboard drift.

## Tiêu chí xong

Exit test:

- [ ] Drift tiêm vào → alert < 15 phút → retrain → canary 5% → duyệt → promote
- [ ] Lần chạy thứ 2 rollback đúng
- [ ] Ghi cycle time của cả vòng
- [ ] Run retrain có đủ lineage tags

Bằng chứng phải nộp khi đóng phase. Giá trị chỉ ghi sau khi đo thật trên cluster; file này không điền số dự kiến.

| Số đo cần ghi | Cách đo |
|---|---|
| Thời gian từ lúc bắt đầu tiêm drift tới khi `FaceDriftHigh` firing, ngưỡng < 15 phút | giờ khởi động drift injector so với `startsAt` của alert trong Alertmanager |
| Cycle time cả vòng, tách từng chặng: alert → workflow chạy, train, eval gate, canary, chờ duyệt, promote | timestamp bắt đầu / kết thúc từng node của workflow (`argo get -o json`) |
| Drift score trước và sau khi tiêm | gauge drift score trên Pushgateway (tên metric chốt khi làm), xem qua Prometheus |
| mAP50 của challenger và của champion tại eval gate | metric của run retrain trong MLflow |
| Tỉ lệ lỗi và p95 của candidate ở bước analyze | chính câu PromQL mà bước analyze dùng |
| Tỉ lệ traffic thực tế ở canary 5% | PromQL theo backend |
| Lần chạy 2: thời gian từ lúc stop tới khi traffic về hết stable | giờ stop workflow so với giờ commit revert được Argo CD sync |
| Bốn lineage tag của run retrain | đọc tag qua MLflow API |

Screenshot cần chụp:

- Grafana: dashboard drift, score vượt ngưỡng.
- Alertmanager: `FaceDriftHigh` ở trạng thái firing.
- Argo Workflows UI: DAG dừng ở bước suspend, và DAG sau khi resume.
- MLflow registry: alias `@champion` sau promote.
- Grafana: traffic chuyển từ 95/5 sang 100.
- Lần chạy 2: DAG đi nhánh rollback, kèm commit revert trên GitHub.

Trang docs cần viết:

- Runbook vòng drift (dự kiến `runbooks/drift-loop.md`): chạy lại vòng bằng drift injector, duyệt / từ chối, xử lý khi chuỗi alert → event → workflow gãy.
- Báo cáo hai lần chạy (promote và rollback) với cycle time đã đo.
- `README.md` gốc: kết quả vòng drift, chỉ số đã đo.

## Bài tập tùy chọn

- Label thật (Label Studio) cho vài ảnh drift — sau T4.
- **SERVE-EXT:** Flagger thay bước canary viết tay.

## Rủi ro

- Chuỗi alert → event → workflow dễ gãy → thử trigger tay trước.
- Retrain chờ mutex `gpu-train` quá lâu (train T2 dài) làm cycle time vượt mục tiêu → ghi thời gian chờ mutex riêng trong báo cáo cycle time.
- Không có ground truth thật → eval gate dùng tập val cố định của Gold + drift injector.
