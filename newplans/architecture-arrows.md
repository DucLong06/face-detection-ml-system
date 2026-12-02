# Bảng mũi tên — bộ hình v3

Mỗi mũi tên có nhãn trên 6 hình v3 (v3-01 tới v3-06) là **một dòng** trong bảng dưới; nhãn chép đúng chữ trên hình. Hình không đánh số mũi tên, nên file này là chỗ tra cứu: mũi tên đó đi từ đâu tới đâu, mang gì, chạy khi nào. Giải thích bằng lời của từng hình nằm ở [`README.md`](README.md) mục 0; thứ tự phase và tiến độ ở [`plan.md`](plan.md).

## Cách đọc

- **#**: thứ tự theo source của generator trong `docs/reviews/readme-diagrams/` (không phải thứ tự thời gian).
- **Nhãn**: chữ in hoa ngay trên đường, đúng như trên hình. Cùng một chữ có thể xuất hiện trên nhiều mũi tên (ví dụ `QUERY`, `SCHEDULE`); mỗi mũi tên một dòng.
- **Từ / Tới**: node (hoặc persona, lane) mà đầu và đuôi mũi tên chạm vào. Nhãn nằm trên một bus gộp nhiều đường thì ghi rõ trong ô "Từ".
- **Khi nào**: chỉ ghi điều plan và phase file thật sự nói; plan chưa chốt thì ghi "chưa chốt".
- **Loại mũi tên**: xám liền = hành động / điều khiển; xanh dương = dữ liệu / traffic; cam = vòng drift; đứt nét = pull / schedule / hỗ trợ.

## v3-01 — Tổng quan hệ thống

Hình: [`v3-01-overview-editorial.png`](diagrams/v3/v3-01-overview-editorial.png) · generator `overview.py`.

| # | Nhãn (đúng chữ trên hình) | Từ | Tới | Mang gì / làm gì | Khi nào |
|---|---|---|---|---|---|
| 1 | `OPEN PR` | Engineers (chip GitHub PR) | GitHub (monorepo) | Engineer đẩy code, mở pull request | khi push / mở PR |
| 2 | `SCHEDULE INGEST` | Data engineer | WIDER FACE (batch dataset) | Data engineer đặt lịch ingest batch dataset | chưa chốt (lịch CronWorkflow chưa ghi trong plan) |
| 3 | `LAUNCH TRAINING` | Data scientist | PyTorch (GPU train job) | Khởi chạy job train | thủ công, do Data scientist |
| 4 | `POST IMAGE` | API client | Gateway + HTTPRoute | Gửi ảnh tới API inference (`POST /detect` qua gateway) | mỗi request inference |
| 5 | `VIEW DASHBOARDS` | Data analyst | Grafana | Xem dashboard | khi cần xem |
| 6 | `APPROVE PROMOTE` | ML engineer | thanh Argo Workflows | Duyệt promote ở bước `suspend` (human gate) | mỗi lần retrain, sau khi canary được phân tích (A12) |
| 7 | `VPN LOGIN` | Admin | Tailscale (admin VPN) | Admin đăng nhập VPN | mỗi khi admin vào UI quản trị |
| 8 | `ADMIN ACCESS` | Tailscale | Argo CD | Đường admin vào UI (Argo CD và các UI admin khác) chỉ qua Tailscale | mỗi khi admin vào UI quản trị |
| 9 | `RUN CI` | GitHub | GitHub Actions | Kích hoạt build + test | khi push / mở PR |
| 10 | `SCAN IMAGE` | GitHub Actions | Grype | Quét CVE image, fail nếu có lỗi critical | mỗi lần CI chạy |
| 11 | `PUSH IF CLEAN` | Grype | GHCR | Đẩy image + SBOM, chỉ khi scan sạch | trên `main`, sau scan sạch |
| 12 | `SIGN DIGEST` | GHCR | cosign | Ký digest image (keyless) | sau khi push lên GHCR |
| 13 | `PULL IMAGES` | GHCR | biên cluster (khung single-node k3s) | Image được kéo vào cluster (đứt nét) | khi workload cần image (outbound pull) |
| 14 | `PULL MANIFESTS` | GitHub | Argo CD | Argo CD kéo manifest từ git (outbound-only, đường đứt nét đi vòng bên trái) | khi có commit mới trên git |
| 15 | `APPLY MANIFESTS` | Argo CD | Kyverno CEL | Manifest được áp vào cluster, qua admission policy | mỗi lần Argo CD sync |
| 16 | `ADMIT SIGNED ONLY` | Kyverno CEL | khung "mọi workload trong cluster" | Chỉ nhận image đã ký | mỗi lần tạo / cập nhật workload (admission) |
| 17 | `DECRYPT SECRETS` | sealed-secrets | khung "mọi workload trong cluster" (đứt nét) | Giải mã secret lưu trong git cho workload | khi secret được áp vào cluster |
| 18 | `NIGHTLY BACKUP` | biên cluster | VPS (restic backup) | Backup restic sang VPS | mỗi đêm |
| 19 | `INGEST BATCH` | WIDER FACE | Bronze | Nạp batch dataset thành bảng Bronze | mỗi lần ingest (lịch chưa chốt) |
| 20 | `DUCKDB JOB · GX #1` | Bronze | Silver | Job DuckDB + gate GX #1: validate, dedupe | mỗi lần chạy job (CronWorkflow, lịch chưa chốt) |
| 21 | `DUCKDB JOB · GX #2` | Silver | Gold | Job DuckDB + gate GX #2: quality rules | mỗi lần chạy job (CronWorkflow, lịch chưa chốt) |
| 22 | `STORED + VERSIONED` | Gold | kệ lưu trữ (lakeFS · SeaweedFS · Lakekeeper · CloudNativePG) | Dữ liệu được lưu và version | mỗi lần ghi bảng |
| 23 | `TRAIN ON SNAPSHOT` | Gold | PyTorch (GPU train job) | Train trên snapshot Gold đã ghim | mỗi lần train / retrain |
| 24 | `TRIALS` | Optuna (HPO) | PyTorch (GPU train job) | Các trial HPO cho job train (đứt nét) | trong cùng workflow train |
| 25 | `EVAL VS @CHAMPION` | PyTorch (GPU train job) | ONNX export + cosign sign | So model mới với `@champion`, rồi export ONNX và ký | mỗi lần train |
| 26 | `REGISTER @CHALLENGER` | ONNX export + cosign sign | MLflow 3 | Đăng ký model đã ký với alias `@challenger` | mỗi lần train đạt gate |
| 27 | `FILE HANDOFF` | Colab Pro (đường của Remote GPU không có nhãn riêng) | MLflow 3 | Bàn giao kết quả train thủ công qua thư mục `handoff/`, import vào MLflow (đứt nét) | thủ công, khi có chạy lane Remote GPU / Colab |
| 28 | `DEPLOY @CHALLENGER` | MLflow 3 | candidate IS (`@challenger` 5%) | Deploy model `@challenger` làm candidate | mỗi lần retrain, sau khi đăng ký |
| 29 | `5%` | Gateway + HTTPRoute | candidate IS | Phần traffic chia cho candidate | khi canary đang chạy |
| 30 | `95%` | Gateway + HTTPRoute | stable IS (`@champion`) | Phần traffic chia cho stable | khi canary đang chạy |
| 31 | `WEBHOOK TLS CERTS` | cert-manager | KServe Standard | Cấp cert TLS cho webhook của KServe (đứt nét) | chưa chốt |
| 32 | `FEATURES` | stable IS | Evidently | Feature row của request, Evidently so với Gold ref (cam, đứt nét) | feature row ghi mỗi request; Evidently chạy mỗi giờ (CronJob) |
| 33 | `DRIFT SCORE` | Evidently | Pushgateway | Đẩy `drift_score` | mỗi lần Evidently chạy (mỗi giờ) |
| 34 | `SCRAPE` | Pushgateway | Prometheus | Prometheus scrape drift score | chưa chốt (chu kỳ scrape không ghi trong plan) |
| 35 | `FIRE 10M` | Prometheus (rule `FaceDriftHigh`) | Alertmanager | Alert bắn | sau khi rule `FaceDriftHigh` giữ 10 phút |
| 36 | `QUERY` | Prometheus | Grafana | Grafana truy vấn metrics của Prometheus (đứt nét) | khi mở dashboard |
| 37 | `ALERT EVENT` | Alertmanager | thanh Argo Workflows | Sự kiện alert khởi động retrain qua WorkflowEventBinding | khi alert bắn |
| 38 | `CRON: INGEST + JOBS` | thanh Argo Workflows | lane Data lakehouse (T1) | CronWorkflow chạy ingest và các job data (đứt nét) | theo lịch CronWorkflow (chưa chốt) |
| 39 | `RUN TRAIN STEPS` | thanh Argo Workflows | lane Train (T2 · GPU) | Chạy các bước train / retrain (đứt nét) | mỗi lần train / retrain |
| 40 | `SET CANARY WEIGHT` | thanh Argo Workflows | lane Serving (T3 · CPU) | Đặt weight canary (đứt nét) | mỗi lần canary / promote / rollback |
| 41 | `LOGS + TRACES` | khung "mọi workload trong cluster" | OTel Collector | Log và trace của mọi workload vào collector | liên tục |
| 42 | `LOGS` | OTel Collector | Loki | Chuyển log | liên tục |
| 43 | `TRACES` | OTel Collector | Jaeger v2 | Chuyển trace | liên tục |
| 44 | `QUERY` | Loki | Grafana | Grafana truy vấn log (đứt nét) | khi mở dashboard |
| 45 | `QUERY` | Jaeger v2 | Grafana | Grafana truy vấn trace (đứt nét) | khi mở dashboard |

Không tính (không phải mũi tên): `EVERY WORKLOAD IN THE CLUSTER` (caption của bracket), `KEYCLOAK SSO · THE ROLE DECIDES WHAT OPENS` (caption đường SSO), tên lane, bảng KEYCLOAK ROLES, legend.

Mũi tên không nhãn: KServe Standard → candidate IS và KServe Standard → stable IS ("reconciles both IS", đứt nét); Remote GPU (manual lane) → MLflow 3 (đứt nét, cùng kiểu với `FILE HANDOFF`).

## v3-02 — Data medallion (T1)

Hình: [`v3-02-data-medallion.png`](diagrams/v3/v3-02-data-medallion.png) · generator `v3_02_medallion.py`.

| # | Nhãn (đúng chữ trên hình) | Từ | Tới | Mang gì / làm gì | Khi nào |
|---|---|---|---|---|---|
| 1 | `DOWNLOAD + ACCEPT LICENCE` | Data engineer | WIDER FACE | Tải WIDER FACE và chấp nhận licence | một lần, thủ công (A11, ở T1) |
| 2 | `LAUNCH TRAINING` | Data scientist | T2 training | Khởi chạy train trên snapshot đã ghim | thủ công, do Data scientist |
| 3 | `RUN SQL` | Data analyst | DuckDB (time-travel SQL) | Chạy SQL time-travel trên bảng Gold | khi analyst cần truy vấn |
| 4 | `COMMIT INGEST` | WIDER FACE | lakeFS | Commit lần ingest vào branch riêng của lần đó | mỗi lần ingest |
| 5 | `PYICEBERG LOAD` | lakeFS | Bronze | PyIceberg nạp thành bảng Bronze (raw manifest) | mỗi lần ingest |
| 6 | `READ RAW` | Bronze | DuckDB job · GX #1 | Job đọc dữ liệu raw | mỗi lần chạy job (CronWorkflow) |
| 7 | `WRITE IF PASS` | DuckDB job · GX #1 | Silver | Ghi Silver, chỉ khi qua gate GX #1 | mỗi lần chạy job; batch hỏng bị chặn ở gate 1 |
| 8 | `READ SILVER` | Silver | DuckDB job · GX #2 | Job đọc Silver | mỗi lần chạy job (CronWorkflow) |
| 9 | `WRITE IF PASS` | DuckDB job · GX #2 | Gold | Ghi Gold (manifest + stats), chỉ khi qua gate GX #2 | mỗi lần chạy job |
| 10 | `SCHEDULE` | Argo CronWorkflow | DuckDB job · GX #1 | Lên lịch job Bronze → Silver (đứt nét) | theo lịch CronWorkflow (chưa chốt) |
| 11 | `SCHEDULE` | Argo CronWorkflow | DuckDB job · GX #2 | Lên lịch job Silver → Gold (đứt nét) | theo lịch CronWorkflow (chưa chốt) |
| 12 | `STORE OBJECTS` | lakeFS | SeaweedFS | Object lưu ở S3 (đứt nét) | mỗi lần ghi dữ liệu |
| 13 | `REGISTER TABLES` | bus gộp Bronze, Silver, Gold (ba đường không mũi tên nhập vào một) | Lakekeeper | Đăng ký bảng Iceberg ở catalog REST (đứt nét) | khi bảng được tạo / cập nhật |
| 14 | `STORE METADATA` | Lakekeeper | CloudNativePG | Metadata catalog lưu ở Postgres (đứt nét) | liên tục |
| 15 | `PIN SNAPSHOT` | Gold (bus ba nhánh) | T2 training | Ghim lakeFS commit + snapshot id cho train | mỗi lần train |
| 16 | `DRIFT REF` | Gold (bus ba nhánh) | Evidently | Cửa sổ tham chiếu để so drift | mỗi lần Evidently chạy |
| 17 | `TIME TRAVEL` | Gold (bus ba nhánh) | DuckDB | Đọc bảng Gold theo snapshot cũ | khi analyst truy vấn |

Không tính (không phải mũi tên): `KEYCLOAK SSO · THE ROLE DECIDES WHO RUNS, TRAINS OR READS`, tên lane, bảng role, legend.

Mũi tên không nhãn: không có.

## v3-03 — Drift → retrain → canary (T4)

Hình: [`v3-03-drift-retrain-canary.png`](diagrams/v3/v3-03-drift-retrain-canary.png) · generator `v3_03_drift.py`.

| # | Nhãn (đúng chữ trên hình) | Từ | Tới | Mang gì / làm gì | Khi nào |
|---|---|---|---|---|---|
| 1 | `INJECT DRIFT` | Drift injector | Gateway + HTTPRoute | Tiêm ảnh lệch phân phối (blur, noise, downscale), đứt nét | mỗi lần cần lặp vòng drift (không cần đội gán nhãn) |
| 2 | `POST IMAGE` | API client | Gateway + HTTPRoute | Gửi ảnh tới API | mỗi request inference |
| 3 | `95%` | Gateway + HTTPRoute | stable IS (`@champion`) | Phần traffic cho stable | khi canary đang chạy |
| 4 | `5%` | Gateway + HTTPRoute | candidate IS (`@challenger`) | Phần traffic cho candidate | khi canary đang chạy |
| 5 | `LOG FEATURE ROW` | stable IS | S3 feature log | Ghi feature row của request (đứt nét, cam) | mỗi request |
| 6 | `HOURLY BATCH` | S3 feature log | Evidently | Cửa sổ feature log (Parquet theo giờ) cho Evidently (đứt nét, cam) | mỗi giờ (CronJob) |
| 7 | `REFERENCE WINDOW` | Gold snapshot | Evidently | Dữ liệu tham chiếu từ T1 (đứt nét) | mỗi lần Evidently chạy |
| 8 | `DRIFT SCORE` | Evidently | Pushgateway | Đẩy `drift_score` | mỗi giờ (CronJob) |
| 9 | `SCRAPE` | Pushgateway | Prometheus | Prometheus scrape drift score | chưa chốt |
| 10 | `FIRE AFTER 10M` | Prometheus (rule `FaceDriftHigh`) | Alertmanager | Alert bắn | sau khi alert giữ 10 phút (`for: 10m`) |
| 11 | `WEBHOOK` | Alertmanager | Argo Events API (WorkflowEventBinding) | Webhook báo alert tới event endpoint của Argo Workflows | khi alert bắn |
| 12 | `TRIGGER RETRAIN` | Argo Events API | gpu-guard | WorkflowEventBinding khởi động workflow retrain | khi nhận alert |
| 13 | `GPU FREED` | gpu-guard | snapshot | GPU đã dọn tenant khác, sang bước snapshot | mỗi lần retrain |
| 14 | `TRAIN ON SNAPSHOT` | snapshot | train | Train trên lakeFS commit + Iceberg snapshot id | mỗi lần retrain |
| 15 | `EVALUATE` | train | eval gate | Đánh giá mAP50 so với `@champion` | mỗi lần retrain |
| 16 | `IF BETTER` | eval gate | export ONNX | Chỉ export khi model tốt hơn | mỗi lần retrain |
| 17 | `REGISTER @CHALLENGER` | export ONNX (cosign sign-blob) | MLflow registry | Đăng ký model đã ký với alias `@challenger` | mỗi lần retrain |
| 18 | `PULL @CHALLENGER` | MLflow registry | deploy candidate | Kéo model `@challenger` để deploy (bot commit weight 5%) | mỗi lần retrain |
| 19 | `MEASURE CANARY` | deploy candidate | analyze | Đo error + p95 bằng PromQL trên canary | sau khi canary được deploy |
| 20 | `SUSPEND FOR REVIEW` | analyze | Human gate (ml-engineer) | Workflow dừng ở bước `suspend` chờ người duyệt | mỗi lần retrain |
| 21 | `APPROVE` | Human gate | promote or roll back | Người duyệt resume workflow | thủ công, mỗi lần T4 (A12) |
| 22 | `ROLL OUT 5%` | deploy candidate | candidate IS | Bot commit weight 5% vào git, đưa traffic canary tới candidate | mỗi lần retrain, sau khi deploy candidate |
| 23 | `SET WEIGHT 100` | promote or roll back | Gateway + HTTPRoute | Đặt weight 100 cho `@champion` (promote) hoặc hoàn nguyên commit canary (rollback) | sau khi người duyệt |

Không tính (không phải mũi tên): `KEYCLOAK SSO · user CALLS THE API · ml-engineer APPROVES`, tên lane, legend.

Mũi tên không nhãn: không có.

## v3-04 — Roadmap

Hình: [`v3-04-roadmap-phases.png`](diagrams/v3/v3-04-roadmap-phases.png) · generator `v3_04_roadmap.py`. Mũi tên = thứ phase nguồn bàn giao; "Khi nào" là khi phase nguồn đạt exit test. Hình không ghi thời lượng.

| # | Nhãn (đúng chữ trên hình) | Từ | Tới | Mang gì / làm gì | Khi nào |
|---|---|---|---|---|---|
| 1 | `A1 SIGNED OFF` | P0 | T0a | A1 đã duyệt, spike S1-S6 xong | khi P0 đạt tiêu chí xong |
| 2 | `CLUSTER UP` | T0a | T6a | k3s + Argo CD + Istio ambient + chart face-detect chạy | khi T0a đạt exit test |
| 3 | `TELEMETRY ON` | T6a | T0b | Prometheus, OTel, Loki, Jaeger v2 bật | khi T6a đạt exit test |
| 4 | `CLUSTER HARDENED` | T0b | T1 | Kyverno, mTLS STRICT, sealed-secrets, Keycloak SSO | khi T0b đạt exit test |
| 5 | `GOLD READY` | T1 | T2 | Gold query time-travel được | khi T1 đạt exit test |
| 6 | `OPT IN` | T1 | lane OPT-IN EXERCISES (`-EXT`) | Mở bài tập `-EXT` tùy chọn (đứt nét) | bất kỳ lúc nào sau T1, tùy chọn |
| 7 | `MODEL SIGNED` | T2 | T3 | ONNX đã ký, `@challenger` có lineage | khi T2 đạt exit test |
| 8 | `OPT IN` | T2 | lane OPT-IN EXERCISES (`-EXT`) | Mở bài tập `-EXT` tùy chọn (đứt nét) | bất kỳ lúc nào sau T2, tùy chọn |
| 9 | `CANARY LIVE` | T3 | T4 | KServe + HTTPRoute weight chạy, đổi weight thấy trên Grafana | khi T3 đạt exit test |
| 10 | `OPT IN` | T3 | lane OPT-IN EXERCISES (`-EXT`) | Mở bài tập `-EXT` tùy chọn (đứt nét) | bất kỳ lúc nào sau T3, tùy chọn |
| 11 | `LOOP CLOSED` | T4 (milestone) | T6b | Vòng drift khép kín, có cycle time | khi T4 đạt exit test |
| 12 | `OPT IN` | T6b | lane OPT-IN EXERCISES (`-EXT`) | Mở bài tập `-EXT` tùy chọn (đứt nét) | bất kỳ lúc nào sau T6b, tùy chọn |

Không tính (không phải mũi tên): không có nhãn nào ngoài mũi tên; chữ `MILESTONE`, tên lane, các chip `-EXT` và legend không phải nhãn mũi tên.

Mũi tên không nhãn: không có (T6b không có mũi tên ra phase sau).

## v3-05 — Delivery flow

Hình: [`v3-05-delivery-flow.png`](diagrams/v3/v3-05-delivery-flow.png) · generator `flow.py`. Một trục dọc; nhãn nằm trên đoạn nối node phía trên với node chứa mũi tên đi tới.

| # | Nhãn (đúng chữ trên hình) | Từ | Tới | Mang gì / làm gì | Khi nào |
|---|---|---|---|---|---|
| 1 | `PULL IMAGES` | GHCR | K3s workloads (đường đứt nét bên phải, qua admission) | Image được kéo vào cluster, nhánh đứt nét ngoài trục | khi workload cần image (outbound pull) |
| 2 | `VERIFY SIGNATURE` | nhánh `PULL IMAGES` (đoạn quay về) | trục, giữa Kyverno CEL và K3s workloads | Ở bước admission kiểm chữ ký của image được kéo | mỗi lần tạo / cập nhật workload (admission) |
| 3 | `OPEN PR` | Engineers (push code) | GitHub (monorepo) | Mở PR, merge vào `main` | khi push / mở PR |
| 4 | `RUN CI` | GitHub | GitHub Actions | Build + test, helm lint | khi push / mở PR |
| 5 | `SCAN IMAGE` | GitHub Actions | Grype (image scan) | Quét CVE image | mỗi lần CI chạy |
| 6 | `PUSH IF CLEAN` | Grype | GHCR | Đẩy image + SBOM, chỉ khi scan sạch | trên `main`, sau scan sạch |
| 7 | `SIGN DIGEST` | GHCR | cosign | Ký digest (keyless) | sau khi push lên GHCR |
| 8 | `PULL MANIFESTS` | cosign (trên trục dọc) | Argo CD (GitOps pull) | Argo CD kéo manifest từ git (outbound-only) | khi có commit mới trên git |
| 9 | `APPLY MANIFESTS` | Argo CD | Kyverno CEL (admission policy) | Áp manifest, qua admission | mỗi lần Argo CD sync |
| 10 | `ADMIT SIGNED ONLY` | Kyverno CEL | K3s workloads | Chỉ cho workload có image đã ký chạy | mỗi lần tạo / cập nhật workload (admission) |

Không tính (không phải mũi tên): không có; tiêu đề khung và caption node không phải nhãn mũi tên.

Mũi tên không nhãn: không có.

## v3-06 — Deployment view

Hình: [`v3-06-deployment.png`](diagrams/v3/v3-06-deployment.png) · generator `v3_06_deployment.py`. Hình trả lời "cái gì chạy ở đâu", nên phần lớn thông tin nằm ở vị trí (ngoài máy / host / namespace); mũi tên chỉ ghi những đường đi qua ranh giới.

| # | Nhãn (đúng chữ trên hình) | Từ | Tới | Mang gì / làm gì | Khi nào |
|---|---|---|---|---|---|
| 1 | `VPN LOGIN` | Admin (chip `admin`) | Tailscale trên host | Admin đăng nhập VPN; không có cổng inbound nào khác | mỗi khi admin vào UI quản trị |
| 2 | `ADMIN ACCESS` | Tailscale | biên k3s cluster | Đường duy nhất tới các UI admin (Argo CD, Grafana, MLflow, Keycloak) | mỗi khi admin vào UI quản trị |
| 3 | `RUN CI` | GitHub (monorepo public) | GitHub Actions | Chạy test trong image, scan, lint chart | khi push / mở PR |
| 4 | `PUSH IF CLEAN` | GitHub Actions | GHCR | Đẩy image đã scan sạch, ký cosign keyless | trên `main`, sau scan sạch |
| 5 | `PULL MANIFESTS` | GitHub | Argo CD (namespace `argocd`) | Argo CD kéo manifest từ git, chiều outbound (đứt nét) | khi có commit mới trên git |
| 6 | `PULL IMAGES` | GHCR | biên k3s cluster | containerd của k3s kéo image, chiều outbound (đứt nét) | khi workload cần image |
| 7 | `EXPOSE /DETECT` | Cloudflare Tunnel | Gateway (namespace `istio-ingress`) | Mở tạm endpoint `/detect` ra ngoài, không mở inbound port (đứt nét) | chỉ khi demo; mặc định tắt (T6b) |
| 8 | `BOOTSTRAP ONCE` | Dev tools trên host | biên k3s cluster | `scripts/bootstrap-cluster.sh` cài Argo CD rồi áp root chart app-of-apps | một lần cho mỗi cluster trắng |
| 9 | `ONE GPU TENANT` | Local GPU | train step (namespace `argo`, profile TRAIN) | GPU local cấp cho đúng một tenant; serving, drift và gpu-metrics không xin GPU | mỗi lần train / retrain |
| 10 | `LATENCY STATE` | biên k3s cluster | Fast disk | Volume của state cần độ trễ thấp: Postgres, Prometheus, state của k3s (đứt nét) | liên tục |
| 11 | `BULK DATA` | biên k3s cluster | Large disk | containerd, SeaweedFS, Loki, scratch (đứt nét) | liên tục |
| 12 | `ROUTE /DETECT` | Gateway (namespace `istio-ingress`) | FastAPI (namespace `face-detection`) | HTTPRoute đưa request inference tới API | mỗi request inference |
| 13 | `NIGHTLY BACKUP` | restic (trong cluster, namespace chưa chốt) | VPS | Backup restic: Postgres dump, MLflow, key cần thiết (đứt nét) | mỗi đêm (T6b) |
| 14 | `FILE HANDOFF` | Remote GPU và Colab (hai đường gộp, một nhãn) | MLflow 3 (namespace `mlflow`) | Thư mục `handoff/<ngày>-<job>/` được import vào MLflow; không có đường mạng nào vào cluster (đứt nét) | thủ công, khi có chạy lane từ xa |

Không tính (không phải mũi tên): hai nhãn khung (`THE HOST · …`, `K3S CLUSTER · ONE LANE = ONE NAMESPACE`), hai dòng ghi chú vùng (`OUTSIDE THE MACHINE · …`, `OFF THE MACHINE · …`), tên và trạng thái namespace, bảng HOW TO READ THE PLACES, legend.

Mũi tên không nhãn: không có.

Chưa chốt trong plan, hình ghi đúng như vậy: tên các namespace "planned" (chốt khi làm phase đó), namespace của restic, đường truyền restic tới VPS, và nơi chạy connector của Cloudflare Tunnel.

## Đối chiếu số dòng

| Hình | Generator | Số nhãn mũi tên trong source | Số dòng bảng |
|---|---|---|---|
| v3-01 | `overview.py` | 45 (loại thêm 2 nhãn không phải mũi tên) | 45 |
| v3-02 | `v3_02_medallion.py` | 17 (loại thêm 1) | 17 |
| v3-03 | `v3_03_drift.py` | 23 (loại thêm 1) | 23 |
| v3-04 | `v3_04_roadmap.py` | 12 (loại thêm 0) | 12 |
| v3-05 | `flow.py` | 10 (loại thêm 0) | 10 |
| v3-06 | `v3_06_deployment.py` | 14 (loại thêm 0) | 14 |
| **Tổng** | | **121** | **121** |

Cách đếm: đếm các lời gọi `hlabel(...)` / `vlabel(...)` trong generator (kể cả trong vòng lặp), trừ nhãn không nằm trên mũi tên; đối chiếu lại với số nhãn trong SVG / HTML đã render.
