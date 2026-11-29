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

- [ ] Đổi weight thấy trên Grafana
- [ ] p95 trong pod (qua gateway, CPU request thật) < 60 ms @640
- [ ] Feature log có trên S3 theo giờ

## Bài tập tùy chọn

- **SERVE-EXT:** KEDA, Flagger (Gateway API), Triton CPU.

## Rủi ro

- Latency trong pod và dưới tải đồng thời chưa đo (spike đo ngoài cluster).
- JWT ở gateway, NetworkPolicy default-deny với HBONE chưa kiểm.
