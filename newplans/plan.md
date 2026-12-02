---
name: face-detection-mlops-v3-local
date: 2026-11-30
plan_version: v3 (A1 đã duyệt 2026-11-18)
status: in-progress (P0 xong, T0a đang làm, tạm dừng từ 2026-11-24)
type: master-roadmap
env: single-node k3s, 100% local, một GPU local
scope: core = T0a, T6a, T0b, T1, T2, T3, T4 (vòng drift = mốc chính), T6b; RAG = bài tập tùy chọn RAG-EXT
---

# Plan v3 — Face Detection MLOps, 100% local trên single-node k3s

## Mục tiêu

Đưa face-detect từ **L1 (API đã chạy)** lên nền tảng MLOps có **vòng kín drift → retrain → canary → người duyệt → promote/rollback (T4)**, chạy hết trên **một máy, single-node k3s**, desktop vẫn dùng được trong lúc cluster chạy.

Sáu nguyên tắc:

1. Mỗi vai trò T0–T6 dùng **công cụ nhẹ nhất mà vẫn trung thực**. Công cụ nặng "tên tuổi" chỉ là bài tập `-EXT` bật/tắt, **không bao giờ** là phụ thuộc của core.
2. Vòng T4 chạy end-to-end; mọi phụ thuộc của nó nằm trong nhóm **CORE always-on**.
3. **GPU: một tenant một lúc** (pod GPU dùng runtime class `nvidia`, không device plugin; bước `gpu-guard` của workflow giữ một tenant; không chia GPU).
4. **Serving trên CPU**; GPU local dành cho training.
5. Remote GPU workstation / Colab / VPS là **lane thủ công, bàn giao qua file**, không bao giờ là phụ thuộc online.
6. **Không mở inbound mặc định**; UI chỉ truy cập trên host qua port-forward, không VPN; public endpoint chỉ bật khi demo.

## Kiến trúc tổng

![System overview: people, roles and the closed loop](diagrams/v3/v3-01-overview-editorial.png)

```
GitHub (public) -- Actions: test, scan, build, sign (SHA-pinned, cosign keyless) --> GHCR
        ^                                                              |
        | git push (bump tag / promote)                                | pull (outbound only)
        |                                                              v
+------------------------------ single-node k3s (local) ------------------------------+
|  CORE always-on (RAM budget ~10 GiB):                                               |
|   Argo CD | Istio ambient + Gateway API | cert-manager | sealed-secrets | Kyverno   |
|   Prometheus + Alertmanager + Grafana + Pushgateway | OTel Collector | Loki | Jaeger|
|   SeaweedFS (S3) | CloudNativePG | lakeFS | Lakekeeper (Iceberg REST) | MLflow 3    |
|   Argo Workflows | KServe (Standard) | face-detect predictor (CPU)                  |
|  ON-DEMAND (git profile flags): TRAIN [GPU] | SEC | DATA-STREAM | DATA-GOV |        |
|   DATA-EXT | TRAIN-EXT | SERVE-EXT | OBS-EXT | SEC-EXT | RAG-EXT | EXTRA-NODES      |
+-------------------------------------------------------------------------------------+
   UI: kubectl port-forward trên host, không VPN      demo (tùy chọn): Cloudflare Tunnel -> /detect

Lane thủ công (không nối mạng vào cluster):
  Remote GPU workstation: train lớn, benchmark engine GPU   Colab: training burst
  VPS: đích restic backup
  -> bàn giao handoff/<ngày>-<job>/ -> import vào MLflow
```

Hình chi tiết (PNG tĩnh, thư mục [`diagrams/v3/`](diagrams/v3/)):

| Hình | File |
|---|---|
| Tổng quan hệ thống | [`v3-01-overview-editorial.png`](diagrams/v3/v3-01-overview-editorial.png) |
| Data medallion (T1) | [`v3-02-data-medallion.png`](diagrams/v3/v3-02-data-medallion.png) |
| Vòng drift → retrain → canary (T4) | [`v3-03-drift-retrain-canary.png`](diagrams/v3/v3-03-drift-retrain-canary.png) |
| Lộ trình phase | [`v3-04-roadmap-phases.png`](diagrams/v3/v3-04-roadmap-phases.png) |
| Delivery flow | [`v3-05-delivery-flow.png`](diagrams/v3/v3-05-delivery-flow.png) |
| Deployment view (cái gì chạy ở đâu) | [`v3-06-deployment.png`](diagrams/v3/v3-06-deployment.png) |

Giải thích từng hình: [`README.md`](README.md) mục 0. Từng mũi tên của 6 hình (từ đâu, tới đâu, mang gì, khi nào): [`architecture-arrows.md`](architecture-arrows.md).

## Profile: CORE và on-demand

| Nhóm | Nội dung | Ghi chú |
|---|---|---|
| **CORE** (always-on) | như sơ đồ trên | đủ để chạy vòng T4 |
| TRAIN [GPU] | train image, Optuna trên Argo Workflows; Feast là bài tập trong nhóm này | chiếm GPU local |
| SEC | Keycloak (6 role) | bật từ T0b |
| DATA-STREAM | Strimzi + Debezium + Apicurio + Flink → CDC vào Iceberg | bài tập |
| DATA-GOV | Airflow 3, Trino, Marquez, rồi OpenMetadata | bài tập |
| DATA-EXT | Spark job | bài tập |
| TRAIN-EXT | KFP standalone, Katib, KubeRay | bài tập |
| SERVE-EXT | KEDA, Flagger (Gateway API), Triton CPU | bài tập |
| OBS-EXT | ECK, Thanos sidecar | bài tập |
| SEC-EXT | OpenBao + External Secrets | bài tập |
| RAG-EXT | Ollama/llama.cpp, Qdrant, RAG API; Langfuse, RAGFlow | bài tập, xem [T5](phase-t5-rag-llm.md) |
| EXTRA-NODES | server thêm join làm k3s agent cho TRAIN / DATA-* | tùy chọn; thiết kế vẫn single-node |

Quy tắc tài nguyên:

- **Desk mode** (IDE/browser mở): CORE + các nhóm ≤ 8 GiB. **Lab mode** (đóng app): CORE + các nhóm ≤ 14 GiB.
- **vRAM budget**: một tenant GPU một lúc. Workflow retrain có bước `gpu-guard` dọn tenant GPU khác trước khi train. Mọi bước train (train T2, trial Optuna, retrain T4) cầm chung mutex `gpu-train` của Argo Workflows (`synchronization.mutex`), nên hai workflow train không chạy GPU cùng lúc, cái sau chờ Pending. Embeddings / drift chạy CPU.
- **Stack GPU** (theo spike S1, S4, S6): GPU NVIDIA trên host, driver 580 giữ cố định (hold driver, xem Rủi ro) → k3s containerd có runtime class `nvidia` (NVIDIA Container Toolkit) → pod GPU đặt `runtimeClassName: nvidia` + `NVIDIA_VISIBLE_DEVICES=all`, **không cài device plugin** nên cluster không có resource GPU nào để scheduler đếm → train bằng PyTorch 2.14.1+cu126 + Ultralytics YOLO, HPO Optuna trên Argo Workflows. Serving chạy CPU bằng ONNX Runtime.
- Disk: toàn bộ data dir của k3s (datastore, containerd, PV `local-path`, kubelet) nằm trên disk lớn; disk hệ thống nhanh không chứa data cluster vì không đủ dung lượng trống. Thiết kế gốc muốn state cần độ trễ thấp (Postgres, Prometheus) ở disk nhanh; việc đó CHƯA làm và cần StorageClass thứ hai. Chỉ xét lại (dự kiến) nếu số đo T1 / T6a cho thấy disk lớn quá chậm.
- Mọi workload chỉ đặt `requests`, không đặt `limits`. Ghi RAM đo thật (`kubectl top`) vào README mỗi thành phần khi dựng.

## Lộ trình phase

![Roadmap: nine phases to a closed drift loop](diagrams/v3/v3-04-roadmap-phases.png)

Thứ tự sau A1. Cột thời lượng là ước lượng của bản thiết kế v3, chỉ ghi ở bảng này.

| # | Phase | Phạm vi | Exit test | Ước lượng (ngày) | File |
|---|---|---|---|---|---|
| P0 | Sign-off + spikes | A1, spike S1–S6, sửa bẫy của guide cũ | kết quả spike được ghi lại | 1 | mục [Tiến độ](#tiến-độ-hiện-tại-đến-2026-11-24) |
| T0a | Cluster + GitOps | k3s, Argo CD app-of-apps (profile flags), Istio ambient + Gateway API, chart face-detect | bootstrap trên cluster trắng → `curl` qua gateway ra boxes; push `apps/**` → pod mới < 10 phút, không `kubectl` | 3 | [T0](phase-t0-platform-foundation.md) |
| T6a | Telemetry core | Prometheus, OTel Collector, Loki, Jaeger v2, GPU metrics | trace trong Jaeger, log trong Loki, alert test bắn | 1 | [T6](phase-t6-observability-security.md) |
| T0b | Hardening | Kyverno CEL audit → enforce, mTLS STRICT, sealed-secrets (+ backup key), Keycloak (SEC) | image không ký bị từ chối; SSO đăng nhập 2 role | 2 | [T0](phase-t0-platform-foundation.md) |
| T1 | Data lakehouse | SeaweedFS, CNPG, lakeFS, Lakekeeper; WIDER FACE; Bronze → Silver → Gold (PyIceberg + DuckDB); 2 GX gate; CronWorkflow | Gold query time-travel được; batch hỏng bị chặn ở gate 1 | 3 | [T1](phase-t1-data-pipeline.md) |
| T2 | ML platform | MLflow 3; train image pin; Argo workflow + Optuna; ONNX + cosign; aliases | 1 run → ONNX đã ký đăng ký `@challenger` kèm lineage tags | 3 | [T2](phase-t2-ml-platform.md) |
| T3 | Serving | KServe Standard; stable/candidate + HTTPRoute có weight; mirroring; feature log ra S3 | đổi weight thấy trên Grafana | 2 | [T3](phase-t3-serving.md) |
| **T4 ★** | Vòng drift | Evidently → alert → WorkflowEventBinding → retrain → canary 5% → **human gate** → promote/rollback; drift injector | drift tiêm vào → alert < 15 phút → retrain → duyệt → promote; lần 2 rollback; ghi cycle time | 3 | [T4](phase-t4-drift-retrain-loop.md) |
| T6b | Vận hành | restic → VPS + restore drill; dashboard drift/GPU; Cloudflare Tunnel khi demo | restore trên cluster trắng trả lại lịch sử MLflow | 1.5 | [T6](phase-t6-observability-security.md) |
| | **Core** | | | **19.5** | |
| (T5) | RAG-EXT | tùy chọn, **không thuộc core** | — | — | [T5](phase-t5-rag-llm.md) |

Các bài tập `-EXT` làm sau phase core tương ứng, không chặn phase nào.

## Thế nào là xong: exit test + bằng chứng

Quy ước (chốt 2026-12-02): thư mục `newplans/` ghi **sẽ làm gì và thế nào là xong**; `README.md` gốc của repo chỉ ghi **kết quả đã đo**. Không file nào điền số dự kiến. Ngưỡng trong exit test (ví dụ `< 10 phút`, `< 60 ms`) là điều kiện đạt, không phải kết quả.

Một phase chỉ đóng khi exit test đạt **và** có đủ ba loại bằng chứng: (a) số đo thật, ghi kèm cách đo; (b) screenshot UI; (c) trang docs. Danh sách đầy đủ nằm ở mục "Tiêu chí xong" của từng file phase; bảng dưới chỉ tóm tắt.

| Phase | Số đo chính cần ghi | Screenshot | Trang docs | Chi tiết |
|---|---|---|---|---|
| P0 | kết quả từng spike S1–S6 và số đo của spike đó | không yêu cầu | báo cáo từng spike (local) + bảng spike ở mục Tiến độ | đã có, xem [Tiến độ](#tiến-độ-hiện-tại-đến-2026-11-24) |
| T0a | thời gian bootstrap cluster trắng; thời gian push → pod mới; RAM từng thành phần, RAM node với preset hiện có; thời gian CI | Argo CD (app tree, lịch sử sync), GitHub Actions, `curl` trả boxes | `bootstrap/README.md`: runbook, preset profile, bảng UI / port | [T0](phase-t0-platform-foundation.md) |
| T6a | số trace trên số request; độ trễ log; thời gian alert test; target `up`; gauge GPU khớp `nvidia-smi`; thời gian bật / prune nhóm `telemetry`; RAM | Grafana, Jaeger, Loki qua Grafana, Alertmanager, Prometheus Targets | README nhóm telemetry; script sinh secret | [T6](phase-t6-observability-security.md) |
| T0b | số vi phạm ở chế độ audit; kết quả admission image ký / không ký; kết quả plaintext sau STRICT; ma trận role × UI | thông báo từ chối admission, Keycloak roles, UI sau khi SSO bằng 2 role | runbook hardening | [T0](phase-t0-platform-foundation.md) |
| T1 | số dòng từng tầng và số dòng bị gate loại; kết quả GX; thời gian job; time-travel theo snapshot id; dung lượng object | lakeFS, Argo Workflows (run xanh + run bị gate chặn), kết quả GX | runbook data pipeline; schema 3 tầng | [T1](phase-t1-data-pipeline.md) |
| T2 | mAP50 challenger so với champion; thời gian train; vRAM đỉnh; kết quả `cosign verify-blob`; lineage tags | MLflow run + registry, DAG train, Grafana GPU | runbook training; model card | [T2](phase-t2-ml-platform.md) |
| T3 | p50 / p95 / p99 qua gateway; tỉ lệ traffic thực tế theo weight; tỉ lệ lỗi; số feature row so với số request | Grafana theo backend trước / sau đổi weight, hai IS Ready, feature log trên S3 | runbook serving; schema feature row | [T3](phase-t3-serving.md) |
| **T4 ★** | thời gian tiêm drift → alert; cycle time từng chặng; drift score trước / sau; số đo canary; thời gian rollback | Grafana drift, Alertmanager firing, DAG ở bước suspend, alias `@champion`, traffic 95/5 → 100, lần rollback | runbook vòng drift; báo cáo hai lần chạy | [T4](phase-t4-drift-retrain-loop.md) |
| T6b | thời gian + dung lượng backup; `restic check`; thời gian restore drill; số run MLflow trước / sau restore | Grafana drift + GPU, MLflow sau restore, `restic snapshots` | runbook backup / restore | [T6](phase-t6-observability-security.md) |
| (T5) | ngoài core, không áp khung này | — | — | [T5](phase-t5-rag-llm.md) |

Ba việc thêm cùng đợt này: **preset profile cho máy ít RAM** và **bảng UI / port** được mở ở T0a dưới dạng task + tài liệu (không thuộc exit test T0a), mỗi phase sau bổ sung; việc bật / tắt profile và kiểm tra prune nằm trong exit test T6a. **Script sinh secret ngẫu nhiên vào file env đã gitignore** làm ở T6a, lúc cần secret đầu tiên. Trang docs được commit nằm cạnh code (`bootstrap/README.md`, README từng thành phần) hoặc trong thư mục runbook (dự kiến `runbooks/`, chốt khi viết trang đầu); `docs/` chỉ để local.

## Quyết định đã khóa

| Chủ đề | Quyết định v3 | Lý do ngắn |
|---|---|---|
| Môi trường | 100% local, **single-node k3s** (không kind, không cloud) | chỉ có một máy; server thêm nếu có thì join làm k3s agent (EXTRA-NODES) |
| Orchestration ML | **Argo Workflows** | nhẹ; KFP vốn compile ra Argo |
| Trigger | Argo Workflows event endpoint + **WorkflowEventBinding** | bớt một controller và event bus |
| Serving | **KServe Standard mode**, canary bằng weight của HTTPRoute | không cần scale-to-zero |
| Ingress | **Istio ambient + Gateway API** | ingress-nginx đã retired 2026-03 |
| Logs | **Loki** qua OTel Collector | rẻ RAM hơn nhiều so với stack Elasticsearch |
| Object storage | **SeaweedFS** | bản community của lựa chọn cũ đã archive, không còn image |
| Iceberg catalog | **Lakekeeper** + lakeFS OSS cho object | REST catalog của lakeFS là bản Enterprise |
| Xử lý data | **PyIceberg + DuckDB** trên Argo CronWorkflow | dataset vài trăm nghìn dòng, không cần JVM |
| LLM / RAG | **khỏi core**; T5 chỉ còn RAG-EXT, LLM local = Ollama/llama.cpp | A1 mục 9.2 |
| GPU | một tenant một lúc; không chia GPU; engine GPU nặng chỉ ở lane từ xa | GPU local không hỗ trợ các engine đó |
| Cơ chế một tenant GPU | **không cài NVIDIA device plugin** (chốt 2026-12-02): pod GPU dùng runtime class `nvidia`; bước `gpu-guard` của workflow dọn tenant khác trước khi train; các bước train xếp hàng bằng mutex `gpu-train` của Argo Workflows | spike S4 đã chạy được không cần device plugin, bớt một DaemonSet phải cài và nâng cấp; device plugin không thấy tenant ngoài cluster (app trên desktop) và không chặn pod dùng thẳng runtime class, nên có nó vẫn cần `gpu-guard` |
| Truy cập UI | **bỏ Tailscale (2026-12-02)**: UI chỉ truy cập trên host qua `kubectl port-forward` (localhost); không VPN, không inbound, không mở port thay thế | bớt một bước setup, bề mặt tấn công nhỏ hơn; backup restic → VPS không cần VPN vì restic mã hoá phía client và đi SFTP/SSH hoặc rest-server HTTPS |
| Lane GPU từ xa + Colab | **thủ công**, bàn giao `handoff/<ngày>-<job>/` (manifest: git_sha, lakeFS commit, sha256) → import vào MLflow | không phụ thuộc online |
| Public endpoint | không có mặc định; **Cloudflare Tunnel** tạm thời khi demo | A1 mục 9.3 |
| VPS | chỉ làm đích **restic backup** | A1 mục 9.3 |
| Promote | human gate = bước `suspend` của Argo Workflows | chủ đích thiết kế |
| Registry model | MLflow 3 **aliases** (`@champion`, `@challenger`), không dùng stages | stages đã deprecated |
| Policy | Kyverno ≥ 1.19, kiểu CEL (`ValidatingPolicy`, `ImageValidatingPolicy`) | API ClusterPolicy cũ đang bị gỡ |
| Giữ nguyên từ trước | monorepo, GitHub Actions (SHA-pinned, cosign keyless), GHCR, Argo CD pull, sealed-secrets, Keycloak 6 role, GX 1.x, Evidently | — |

### Đã loại (lịch sử, plan tháng 6/2026)

Các lựa chọn dưới đây **đã bị loại** ở v3, chỉ ghi lại để giải thích:

| Cũ (đã loại) | Thay bằng |
|---|---|
| Kubeflow full (Pipelines, Notebooks, Katib, Profiles) | Argo Workflows; KFP/Katib/KubeRay thành TRAIN-EXT |
| KServe + Knative, Flagger, Iter8 | KServe Standard + HTTPRoute weight; Flagger thành SERVE-EXT; Iter8 bỏ hẳn |
| ELK (Elasticsearch, Logstash, Kibana, Filebeat) | Loki; ECK thành OBS-EXT |
| MinIO | SeaweedFS |
| lakeFS REST catalog, Nessie | Lakekeeper |
| GPU pool chia MIG + Kueue | một tenant GPU một lúc |
| Triton/TensorRT GPU, vLLM local | serving CPU (ONNX Runtime); engine GPU chỉ ở lane từ xa |
| RAG trong core (RAGFlow, Typesense, NeMo Guardrails, Langfuse) | RAG-EXT tùy chọn; Typesense bỏ hẳn |
| "1 cluster phần cứng thoải mái", kind / cloud | single-node k3s local |
| Spark/Trino/Airflow trong core | PyIceberg + DuckDB; bản gốc thành DATA-* |

`implementation-steps.md` và `researcher-260604-...-report.md` là tài liệu của plan cũ, giữ để tham khảo.

## Tiến độ hiện tại (đến 2026-11-24)

Nguồn: nhật ký tiến độ v3 và báo cáo spike (lưu local, không commit). Sau 2026-11-24 chưa có dữ liệu tiến độ mới.

**P0 — xong.**

| Spike | Câu hỏi | Kết quả (2026-11-23) |
|---|---|---|
| S1 | PyTorch pin train 1 epoch model nano trên GPU local | PASS (train YOLO26n 1 epoch, exit 0) |
| S2 | Ollama trên GPU local | HOÃN — RAG đã khỏi core |
| S3 | lakeFS trên SeaweedFS S3 | PASS — lakeFS 1.88.0 + SeaweedFS 4.54, 22/22 check |
| S4 | KServe Standard + Istio ambient + HTTPRoute trên k3s | PASS — cert-manager 1.21.3, Istio 1.30.8, KServe 0.21.0; canary 90/10 → 270/30 request |
| S5 | Lakekeeper + PyIceberg + DuckDB | PASS — Lakekeeper 0.15.1, PyIceberg 0.12.0, DuckDB 2.0.1; 16/16 check |
| S6 | Predictor CPU p95 < 60 ms @640 | PASS — end-to-end p95 42.4 ms (ONNX Runtime), 39.0 ms (OpenVINO) |

**T0a — đang làm, exit test CHƯA đạt.** Tạm dừng 2026-11-24 theo yêu cầu của Long, chưa hẹn ngày làm lại.

- Đã có (commit trên nhánh `LongHD/t0a-local-k3s`): Dockerfile `python:3.12-slim` + tracing OTLP-only + tách requirements (`6ce403f`); chart với HTTPRoute (`ae04000`); `POST /detect/faces` trả JSON boxes (`aca543a`); khung GitOps `apps/` + `bootstrap/` (`d2f6586`); CI GitHub Actions (`8096b87`); `scripts/bootstrap-cluster.sh` (`5dfa0dd`).
- Trên cluster: Istio ambient, Argo CD và chart face-detect đã cài bằng helm tay; `curl` qua gateway trả boxes, traffic gateway → pod là mTLS.
- Chưa làm: bootstrap thật bằng Argo CD (mới chạy `DRY_RUN`); exit test "push `apps/**` → pod mới < 10 phút, không `kubectl`".
- CI trên GitHub: chưa có dữ liệu đã chạy.

**T6a — chuẩn bị trước, chưa cài.** Values telemetry (`b638d36`), `/metrics` của app (`1beab33`), ServiceMonitor + alert rules + dashboard (`9b598e1`), scan image trong CI (`a88ce89`), chart `gpu-metrics` (`fa083c3`, đã thử trong namespace tạm). Đã render + validate, chưa bật trên cluster.

**T0b, T1, T2, T3, T4, T6b:** chưa bắt đầu.

## Việc tay của Long

A4 dọn disk, A5 các bước sudo trên host (T0a) · A7 GHCR public, branch protection (trước khi merge `main`) · A9 backup key sealed-secrets offline (T0b) · A11 tải WIDER FACE, chấp nhận licence (T1) · A12 resume/stop workflow retrain (mỗi lần T4, theo thiết kế) · A16 VPS cho restic, A17 restore drill (T6b) · tùy chọn: chạy tay job trên lane GPU từ xa / Colab. A8 (đăng nhập VPN trên host) đã bỏ 2026-12-02, xem dòng *Truy cập UI* ở Quyết định đã khóa.

## Rủi ro chính

| Rủi ro | Giảm thiểu |
|---|---|
| Desktop tranh RAM với cluster | kubelet `system-reserved` + `eviction-hard`; quy tắc desk/lab mode |
| Hỗ trợ GPU local hẹp dần ở bản PyTorch/CUDA mới | pin cứng trong file versions, Renovate bỏ qua pin GPU; bản mới hơn đi lane từ xa |
| Driver host tự nâng làm mất GPU | hold driver + alert khi thiếu GPU |
| Một disk, một node = SPOF | restic mỗi đêm sang VPS, restore drill ở T6b; phần còn lại dựng lại từ git |
| Supply chain repo public | action pin SHA, cosign keyless, `ImageValidatingPolicy` lúc admission |
| Scope creep quay lại 50 tool | bài tập `-EXT` không phải phụ thuộc; kiểm tra RAM budget trước mỗi lần bật nhóm |

## Câu hỏi còn mở

1. Label thật (Label Studio) cho vài ảnh drift — tùy chọn, sau T4.
2. Giữ hay bỏ `docs/journals/` đang được track (liên quan sửa `.gitignore`).
