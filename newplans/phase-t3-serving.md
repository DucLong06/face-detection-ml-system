# T3 — Serving (KServe Standard, canary bằng HTTPRoute weight)

**Plan:** v3 · **Thứ tự:** sau T2, trước T4 · **Trạng thái:** chưa bắt đầu (spike S4, S6 đã PASS 2026-11-23) · **Hình:** lane Serving của [`v3-03-drift-retrain-canary.png`](diagrams/v3/v3-03-drift-retrain-canary.png)

## Tổng quan

Predictor ONNX chạy **CPU** trong **KServe Standard mode** (không scale-to-zero). Hai InferenceService stable / candidate, traffic chia bằng **weight của HTTPRoute** trên Istio Gateway. Mirroring request sang candidate. Mỗi request ghi một feature row ra S3 cho drift (T4).

## Công cụ + namespace (dự kiến, chốt khi làm)

| Namespace | Công cụ | Vai trò |
|---|---|---|
| `kserve` | KServe 0.21 (chart `kserve-crd` + `kserve-resources`), Standard mode, Gateway API | controller InferenceService |
| `face-detection` | InferenceService stable + candidate (ONNX Runtime, CPU) | predictor |
| `istio-ingress` | Gateway + HTTPRoute 2 backend có weight | canary, mirroring |
| `data` | SeaweedFS | feature log Parquet theo giờ; model pull từ registry |

## Bước

1. KServe Standard (values chỉ `requests`, ghi đè `limits` mặc định của chart).
2. InferenceService stable từ `@champion`, candidate từ `@challenger` (storage initializer kéo từ S3).
3. HTTPRoute canary (weight) + mirroring.
4. Predictor ghi feature row mỗi request (brightness, blur, size, face count, confidence) → S3 Parquet theo giờ.
5. Dashboard Grafana theo backend.

Ghi chú từ spike: S4 đã cho thấy KServe tự tạo HTTPRoute và weight 90/10 chia đúng (270/30 trên 300 request); `rollout restart` trên Deployment của ISVC bị controller hoàn nguyên, muốn pod mới phải đổi spec ISVC. S6: p95 end-to-end 42.4 ms (ONNX Runtime) — ONNX Runtime làm mặc định, OpenVINO tùy chọn.

## Tiêu chí xong

Exit test:

- [ ] Đổi weight thấy trên Grafana
- [ ] p95 trong pod (qua gateway, CPU request thật) < 60 ms @640
- [ ] Feature log có trên S3 theo giờ

Bằng chứng phải nộp khi đóng phase. Giá trị chỉ ghi sau khi đo thật trên cluster; file này không điền số dự kiến.

| Số đo cần ghi | Cách đo |
|---|---|
| p50 / p95 / p99 latency qua gateway @640, ở mức đồng thời 1 và ở một mức cao hơn | công cụ load test (chốt khi làm), đối chiếu histogram `http_request_duration_seconds` |
| Thời gian inference trong pod | histogram `face_detection_inference_duration_seconds` |
| Tỉ lệ request thực tế stable / candidate với mỗi weight đã đặt | đếm trên N request như spike S4, đối chiếu PromQL theo backend |
| Tỉ lệ lỗi dưới tải | `http_requests_total` theo `status` |
| CPU và RAM thật của predictor so với `requests` đã đặt | `kubectl top pod` trong lúc load test |
| Số feature row trên S3 mỗi giờ so với số request cùng giờ | đếm dòng Parquet, so với `http_requests_total` |
| Mirroring: số request candidate nhận được so với stable | PromQL theo backend trong lúc bật mirror |

Screenshot cần chụp:

- Grafana: dashboard theo backend, trước và sau khi đổi weight.
- Terminal: `kubectl get inferenceservice`, hai IS ở trạng thái Ready.
- Danh sách object feature log theo giờ trên S3.

Trang docs cần viết:

- Runbook serving (dự kiến `runbooks/serving.md`): đổi weight, bật / tắt mirroring, rollback tay.
- Mô tả schema feature row.
- Bảng UI / port: cập nhật nếu có UI mới.

## Bài tập tùy chọn

- **SERVE-EXT:** KEDA, Flagger (Gateway API), Triton CPU.

## Rủi ro

- Latency trong pod và dưới tải đồng thời chưa đo (spike đo ngoài cluster).
- JWT ở gateway, NetworkPolicy default-deny với HBONE chưa kiểm.
