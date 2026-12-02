<!-- Architecture review doc — Face Detection MLOps plan v3, 100% local single-node k3s. Read top-to-bottom. -->
# Face-Detect MLOps — Architecture Review (plan v3, single-node k3s local)

> **Mục đích:** đọc & review kiến trúc + chức năng từng công cụ của plan v3. Plan chi tiết, thứ tự phase và tiến độ thật: [`plan.md`](plan.md).
>
> **Môi trường:** 100% local, **single-node k3s**, một GPU local (một tenant một lúc). Mỗi vai trò dùng công cụ nhẹ nhất mà vẫn trung thực; công cụ nặng chỉ là bài tập `-EXT` tùy chọn.
> **Trạng thái (đến 2026-11-24):** L1 đã chạy; P0 (spikes) xong; T0a đang làm, exit test chưa đạt; các phase sau chưa bắt đầu. RAG nằm ngoài core (bài tập RAG-EXT).
>
> **Nguyên tắc tài liệu (chốt 2026-12-02):** `newplans/` = **kế hoạch + tiêu chí xong** (sẽ làm gì, đo gì, chụp gì, viết trang nào thì mới coi là xong). `README.md` gốc của repo = **chỉ kết quả đã đo**. Không nơi nào điền số dự kiến: ngưỡng trong exit test là điều kiện đạt, còn giá trị thì chờ đo thật. Bảng tóm tắt bằng chứng theo phase: [`plan.md`](plan.md) mục *Thế nào là xong*.

---

## 0. Sơ đồ hiện hành — bộ v3 editorial (27/11)

6 hình dưới đây là **thiết kế hiện hành**, tất cả là **PNG tĩnh**; các hình cũ hơn nằm ở mục [Bộ cũ (legacy, 18/11)](#bộ-cũ-legacy-1811), không còn dùng.

Mỗi mũi tên có nhãn của cả 6 hình có một dòng trong [`architecture-arrows.md`](architecture-arrows.md) (hình · nhãn đúng chữ · từ · tới · mang gì · khi nào); hình không đánh số, bảng đó là chỗ tra.

**Style chung của cả 6 hình** (theo feedback của Long, chi tiết ở [`diagram-drawing-guide.md`](diagram-drawing-guide.md) mục *Editorial style*):

- **Card trong suốt, chỉ có icon**: mỗi tool = logo thật (hoặc icon nét mảnh cho storage / server / người / restic) + **tên đậm** + **caption mono** ngắn. Không có ô nền trắng, không đổ bóng sau icon. Chỉ **lane / zone** có nền màu rất nhạt để gom nhóm.
- **Mũi tên ghi hành động**: nhãn chữ in hoa ngay trên đường (`OPEN PR`, `SCAN IMAGE`, `TRIGGER RETRAIN`, `WRITE IF PASS`…), không đánh số thứ tự. Màu theo ngữ nghĩa: xám = hành động / điều khiển, xanh dương = dữ liệu / traffic, cam đậm = vòng drift, đứt nét = pull / schedule / hỗ trợ.
- **Người dùng thật + phân quyền Keycloak** (overview, medallion, drift loop): mỗi persona (Data scientist ở đầu luồng train, Data engineer, Data analyst, ML engineer, API client, Admin) có **role chip** đúng tên role Keycloak; Engineer push code mang chip xám `GitHub PR` vì đi qua GitHub chứ không qua Keycloak. Một **đường SSO chấm cam** chạy ngang và một **bảng KEYCLOAK ROLES** dưới hình ghi rõ mỗi role mở được gì. Delivery flow và roadmap không có người dùng Keycloak nên không có hai phần này; deployment view có đủ persona và bảng roles, đường SSO của nó là mũi tên `SSO LOGIN` rời thanh `kubectl port-forward`.
- Không mũi tên cắt qua chữ: mọi nhãn có nền giấy che đường kẻ; tên và caption không chồng nhau.
- Font Geist / Geist Mono / Instrument Serif, nền giấy `#f5f5f5`, legend strip ở cuối hình (trừ delivery flow, chỉ có một loại mũi tên chính).

> **Phạm vi:** bộ hình và mọi bảng trong file này theo **plan v3**: SeaweedFS + lakeFS + Lakekeeper + DuckDB cho data, MLflow 3 + Argo Workflows cho train, KServe + HTTPRoute weight cho canary, Evidently + Prometheus cho drift. Các lựa chọn của plan cũ (tháng 6/2026) chỉ còn ở mục [9. Đã loại](#9-đã-loại-lịch-sử-plan-tháng-62026).

### 0.1 Tổng quan hệ thống — ai làm gì, role nào mở cửa nào

![System overview: people, roles and the closed loop](diagrams/v3/v3-01-overview-editorial.png)

Bố cục: 5 lane dọc — **Delivery CI/CD** nằm **ngoài** cluster (bên trái), 4 lane còn lại nằm trong khung đứt nét **single-node k3s cluster (Istio ambient mTLS)**: **Data lakehouse (T1)** · **Train (T2, GPU)** · **Serving (T3, CPU)** · **Observe + drift loop (T4)** (lane nhấn màu cam). Hàng persona ở trên cùng, mỗi người có role chip và mũi tên hành động đi thẳng vào điểm vào của mình (`OPEN PR`, `SCHEDULE INGEST`, `LAUNCH TRAINING`, `POST IMAGE`, `VIEW DASHBOARDS`, `APPROVE PROMOTE`). Thanh **Argo Workflows** ngang dưới các lane cho thấy nó điều phối mọi job: CronWorkflow data, train / retrain, các bước canary và bước suspend chờ người duyệt. Đáy hình: Argo CD + Kyverno + sealed-secrets, OTel → Loki / Jaeger, Admin `PORT-FORWARD` vào Argo CD ngay trên host (không VPN), VPS nhận `NIGHTLY BACKUP`, rồi bảng **KEYCLOAK ROLES** (6 role).

| Level | Trả lời câu hỏi | Plan v3 (core) | Bài tập `-EXT` tùy chọn |
|---|---|---|---|
| **L1** (done) | "Phục vụ model?" | FastAPI + YOLOv11n trên CPU, image non-root, CI GitHub Actions, chart Helm + HTTPRoute | — |
| **L2** (data) | "Data sạch, versioned, có gate?" | SeaweedFS · lakeFS OSS · Lakekeeper (Iceberg REST) · PyIceberg + DuckDB · GX 1.x · Argo CronWorkflow | DATA-STREAM, DATA-GOV, DATA-EXT |
| **L3** (platform) | "Train tự động + serve + vòng drift?" | MLflow 3 (aliases) · Argo Workflows + Optuna · ONNX + cosign / KServe Standard + HTTPRoute weight / Evidently + Prometheus + WorkflowEventBinding + human gate | TRAIN-EXT, SERVE-EXT |
| RAG | "Hỏi-đáp ngôn ngữ tự nhiên?" | **không thuộc core** | RAG-EXT (Ollama/llama.cpp, Qdrant, RAG API mỏng) |

**Điểm nhấn:** vòng lặp **Drift → Retrain → Canary** (T4) — thứ tách MLOps thật khỏi "deploy model lên k8s".

### 0.2 Data medallion (T1) — Bronze → Silver → Gold, versioned và có gate

![Data medallion: Bronze to Gold, versioned and gated](diagrams/v3/v3-02-data-medallion.png)

Một hàng ngang trái → phải: **Data engineer** (`DOWNLOAD + ACCEPT LICENCE`) → WIDER FACE → **lakeFS** (`COMMIT INGEST`, branch mỗi lần ingest) → **Bronze** → **DuckDB job · GX #1** → **Silver** → **DuckDB job · GX #2** → **Gold**. Gate chất lượng nằm ngay trên transform: mũi tên ghi `WRITE IF PASS`. Ba tầng Bronze / Silver / Gold vẽ bằng icon bucket nét mảnh tô màu đồng / bạc / vàng. **Argo CronWorkflow** ở trên, mũi tên đứt `SCHEDULE` xuống hai job. Kệ **Data platform · always on** ở dưới: SeaweedFS (`STORE OBJECTS`), Lakekeeper (`REGISTER TABLES` từ cả 3 tầng), CloudNativePG (`STORE METADATA`). Gold toả ra 1 bus sang 3 consumer: **T2 training** (`PIN SNAPSHOT`, do Data scientist `LAUNCH TRAINING`), **Evidently** (`DRIFT REF`), **DuckDB** time-travel SQL (Data analyst `RUN SQL`). Bảng role: data-engineer · data-scientist · data-analyst · ml-engineer.

### 0.3 Drift → retrain → canary (T4) — vòng kín, người duyệt promote

![Closed loop: drift fires a retrain, a human gates the promote](diagrams/v3/v3-03-drift-retrain-canary.png)

Ba lane: **Serving · KServe CPU** (trái), **Drift detection · hourly CronJob** (trên, nhấn cam), **Retrain workflow · Argo Workflows** (dưới). API client (`user`) `POST IMAGE` → Gateway + HTTPRoute → stable IS `95%` / candidate IS `5%`; Drift injector đứt nét `INJECT DRIFT`. Stable IS `LOG FEATURE ROW` → S3 feature log → `HOURLY BATCH` → **Evidently** (so với Gold snapshot, `REFERENCE WINDOW`) → `DRIFT SCORE` Pushgateway → `SCRAPE` Prometheus → `FIRE AFTER 10M` Alertmanager → `WEBHOOK` Argo Events → `TRIGGER RETRAIN`. Retrain chạy thành 2 hàng, mỗi bước là 1 icon và mũi tên ghi hành động thay vì số thứ tự: gpu-guard → snapshot (lakeFS + Iceberg) → train → eval gate (`IF BETTER`) → export ONNX + cosign → `REGISTER @CHALLENGER` MLflow → deploy candidate (`ROLL OUT 5%`) → analyze (`MEASURE CANARY`) → **Human gate** là persona có chip `ml-engineer` (`SUSPEND FOR REVIEW`, `APPROVE`) → promote / roll back (`SET WEIGHT 100`; caption `weight 100 · @champion` / `or revert the canary commit`).

### 0.4 Delivery flow — từ push code tới workload đã ký

![Push to production: build, scan, sign, admit](diagrams/v3/v3-05-delivery-flow.png)

Một trục dọc: Engineers → `OPEN PR` GitHub → `RUN CI` GitHub Actions → `SCAN IMAGE` Grype → `PUSH IF CLEAN` GHCR → `SIGN DIGEST` cosign → `PULL MANIFESTS` Argo CD → `APPLY MANIFESTS` Kyverno CEL → `ADMIT SIGNED ONLY` K3s workloads. Nhánh đứt nét bên phải: GHCR `PULL IMAGES` vào cluster, tới bước admission thì `VERIFY SIGNATURE`. Khung đứt nét = single-node k3s cluster (từ Argo CD trở xuống).

### 0.5 Roadmap — 9 phase tới vòng drift khép kín

![Roadmap: nine phases to a closed drift loop](diagrams/v3/v3-04-roadmap-phases.png)

Hàng phase trái → phải, mỗi phase = icon + ID + 2–4 dòng caption; mũi tên ghi **thứ phase đó bàn giao** (`A1 SIGNED OFF`, `CLUSTER UP`, `TELEMETRY ON`, `CLUSTER HARDENED`, `GOLD READY`, `MODEL SIGNED`, `CANARY LIVE`, `LOOP CLOSED`): P0 → T0a → T6a → T0b → T1 → T2 → T3 → **T4 (milestone, tên màu cam)** → T6b. T1 / T2 / T3 / T6b có mũi tên đứt `OPT IN` xuống lane **-EXT** (DATA-STREAM · DATA-GOV · DATA-EXT · TRAIN-EXT · SERVE-EXT · OBS-EXT · SEC-EXT · remote GPU lane). Hình không ghi số ngày / thời lượng.

### 0.6 Deployment view — cái gì chạy ở đâu

![What runs where, and who gets in: host, namespaces, people](diagrams/v3/v3-06-deployment.png)

Hình trả lời ba câu: cái gì chạy ở đâu, ai vào bằng đường nào, thứ gì chảy giữa các namespace. Hai khung đứt nét là ranh giới thật (host, k3s cluster); mỗi lane trong cluster là một namespace.

- **Người** (hàng trên, mỗi người một role chip): Admin, Data engineer, Data scientist, ML engineer và Data analyst đều đi xuyên thanh **kubectl port-forward** trên host trước khi tới UI của mình (UI chỉ mở trên localhost của host; không VPN, không inbound): `ADMIN ACCESS` → Argo CD; `SCHEDULE INGEST`, `LAUNCH TRAINING`, `APPROVE PROMOTE` → thanh Argo Workflows; `VIEW DASHBOARDS` → Grafana. Từ đầu phải của thanh port-forward, đường cam chấm `SSO LOGIN` dẫn về Keycloak (đăng nhập SSO sau khi mở UI trên host) và không cắt mũi tên nào. API client (role `user`) không qua port-forward: `POST IMAGE` → Cloudflare Tunnel → `EXPOSE /DETECT` → Gateway, chỉ khi bật demo. Engineers (chip `GitHub PR`) chỉ chạm GitHub. Bảng **KEYCLOAK ROLES** cuối hình ghi đúng 6 role, mỗi role chỉ một điểm vào và một nhãn mũi tên có trên hình.
- **Ngoài máy** (cột trái): Engineers → `OPEN PR` → GitHub → `RUN CI` → GitHub Actions → `PUSH IF CLEAN` → GHCR. Cluster chỉ gọi ra: `PULL MANIFESTS` (GitHub → Argo CD), `PULL IMAGES` (GHCR → k3s server, vì containerd của k3s là thứ kéo image).
- **Host** (khung ngoài): thanh kubectl port-forward; Dev tools (`BOOTSTRAP ONCE` → Argo CD); Local GPU, caption ghi stack `NVIDIA GPU · driver pinned` / `runtime class nvidia` (`ONE GPU TENANT` → train step, caption `PyTorch + Ultralytics`; không có device plugin, bước `gpu-guard` giữ một tenant); k3s server (`KEEP DATA DIR` → Large disk: toàn bộ data dir của k3s nằm trên disk lớn, disk hệ thống không chứa data cluster).
- **Tầng 1 của cluster** (UI + telemetry): `argocd`; `argo` (thanh Argo Workflows `RUN TRAIN STEPS` → train step, `RUN CRON JOBS` → data jobs); `observability` với đủ luồng: gpu-metrics → `GPU GAUGES` và Evidently → `DRIFT SCORE` vào Pushgateway → `SCRAPE` → Prometheus; OTel Collector → `LOGS` → Loki, → `TRACES` → Jaeger v2; Grafana `QUERY` cả ba nguồn; Prometheus + Alertmanager → `ALERT EVENT` → Argo Workflows (khởi động retrain); `keycloak`.
- **Tầng 2** (data + serving): `mlflow` (train step → `REGISTER @CHALLENGER`; Remote GPU và Colab → `FILE HANDOFF`); `data`: data jobs → `REGISTER TABLES` → Lakekeeper → `STORE METADATA` → CloudNativePG, data jobs → `COMMIT INGEST` → lakeFS → `STORE OBJECTS` → SeaweedFS, Lakekeeper → `TRAIN ON SNAPSHOT` → train step, SeaweedFS → `HOURLY BATCH` → Evidently; **restic** (icon nét mảnh: ổ đĩa trong vòng mũi tên backup) nằm trong `data`, nhận `POSTGRES DUMP` từ CloudNativePG và `MLFLOW ARTIFACTS` từ SeaweedFS rồi `NIGHTLY BACKUP` → VPS; `face-detection`: Gateway → `ROUTE /DETECT` → FastAPI → `LOGS + TRACES` → OTel Collector, FastAPI → `SCRAPE /METRICS` → Prometheus (ServiceMonitor của chart, đã có trong git), Gateway → `SPLIT BY WEIGHT` → stable + candidate → `LOG FEATURE ROW` → SeaweedFS; `istio-ingress` (Gateway `ClusterIP :8080`).
- **Tầng 3** (dịch vụ toàn cluster): Kyverno `ADMIT SIGNED ONLY` và sealed-secrets `DECRYPT SECRETS` trỏ vào khung "mọi pod trong mọi namespace"; KServe `RECONCILE IS`; kệ `SHARED PLATFORM · ARROWS OMITTED` chứa đúng hai node không vẽ mũi tên: cert-manager (cert TLS cho webhook) và Istio ambient (mTLS giữa mọi pod).
- **Rời khỏi máy** (hàng dưới): Remote GPU, Colab, VPS. Không có đường mạng nào từ đây vào cluster.

Lane nền đặc, viền liền = namespace **đã có trong git** (`bootstrap/`, `apps/`): `argocd`, `cert-manager`, `istio-system`, `istio-ingress`, `face-detection`, `observability` (profile `telemetry`, mặc định tắt); `kube-system` là của k3s. Lane viền chấm = namespace **dự kiến**: `kyverno`, `keycloak` (profile SEC), `argo`, `mlflow`, `kserve`, `data`. "In git" nghĩa là manifest đã được định nghĩa, không phải đang chạy: trạng thái cài thật xem ở [`plan.md`](plan.md) mục Tiến độ. Các node ghi `T0b` / `T3` / `T4 planned` nằm trong namespace đã có nhưng bản thân chúng chưa được dựng.

Các điểm **(dự kiến)** của hình (plan chưa chốt) và danh sách luồng có thật nhưng không vẽ: xem cuối mục v3-06 của [`architecture-arrows.md`](architecture-arrows.md#v3-06--deployment-view). Tóm tắt: tên namespace viền chấm; restic đặt trong `data`; data jobs và train step đặt trong `argo`; năm role vào UI qua port-forward trên host; SSO cho Argo Workflows; nơi chạy connector của Cloudflare Tunnel.

### 0.7 Render lại

Generator Python nằm trong [`diagrams/src/`](diagrams/src/) cùng thư mục icon PNG [`diagrams/src/icons/`](diagrams/src/icons/). Mỗi generator tự chứa: đọc `assets/template.html` + `references/primitive-icons.md` của skill diagram-design (repo `cathrynlavery/diagram-design` commit `795eec4`, thư mục `skills/diagram-design`, clone riêng ở ngoài repo), ghi HTML rồi chụp PNG bằng Chrome headless ở scale 2.

| Hình | Generator | Output |
|---|---|---|
| v3-01 overview | [`diagrams/src/overview.py`](diagrams/src/overview.py) | HTML (+ PNG chụp riêng) |
| v3-02 medallion | [`diagrams/src/v3_02_medallion.py`](diagrams/src/v3_02_medallion.py) | `v3-02-data-medallion.{png,svg}` |
| v3-03 drift loop | [`diagrams/src/v3_03_drift.py`](diagrams/src/v3_03_drift.py) | `v3-03-drift-retrain-canary.{png,svg}` |
| v3-04 roadmap | [`diagrams/src/v3_04_roadmap.py`](diagrams/src/v3_04_roadmap.py) | `v3-04-roadmap-phases.{png,svg}` |
| v3-05 delivery flow | [`diagrams/src/flow.py`](diagrams/src/flow.py) | HTML (+ PNG chụp riêng) |
| v3-06 deployment view | [`diagrams/src/v3_06_deployment.py`](diagrams/src/v3_06_deployment.py) | `v3-06-deployment.{png,svg}` |

```bash
S=newplans/diagrams/src
python3 $S/v3_06_deployment.py <diagram-design-skill-dir> $S/icons <build-dir> newplans/diagrams/v3
```

`<build-dir>` là thư mục tạm cho HTML trung gian, để ngoài git. v3-02, v3-03, v3-04 nhận cùng bốn tham số; `overview.py` và `flow.py` nhận ba tham số đầu và chỉ ghi HTML (`v3-01-overview-editorial.html`, `v3-05-delivery-flow.html` trong `diagrams/v3/` là bản HTML đó, PNG chụp riêng). Riêng generator v3-06 tự kiểm sau khi render và in kết quả: số node không có mũi tên (phải bằng 0, trừ kệ shared platform), và kiểm hình học bằng bounding box chữ đo trong Chrome (đường đè chữ / icon, chữ chồng chữ, nhãn che viền lane, hai đường cắt nhau, hai đầu mũi tên gần hơn 24px, hai đường chạy song song gần hơn 16px).

---

## 2. Namespace + baseline

Hình: [0.6 Deployment view](#06-deployment-view--cái-gì-chạy-ở-đâu).

Một node, ít namespace, mỗi namespace một domain. Đang có thật: `argocd`, `cert-manager`, `istio-system`, `istio-ingress`, `face-detection`, `observability` (profile telemetry). Dự kiến cho các phase sau (chốt khi làm): `kyverno`, `keycloak` (profile SEC), `data`, `argo`, `mlflow`, `kserve`. Danh sách chi tiết theo phase: các file `phase-t*.md`.

**Baseline (T0b, ép bằng Kyverno CEL):** chỉ nhận image đã ký (cosign keyless, `ImageValidatingPolicy`) · Istio mTLS STRICT · NetworkPolicy default-deny có chừa HBONE · ServiceAccount riêng, không cluster-admin · workload chỉ đặt `requests`.

---

## 3. Nguyên tắc thiết kế

1. **Công cụ nhẹ nhất mà trung thực** cho mỗi vai trò; công cụ nặng là bài tập `-EXT` bật/tắt bằng profile flag, không bao giờ là phụ thuộc của core.
2. **Vòng T4 chạy end-to-end** với desktop vẫn dùng được; mọi phụ thuộc của nó nằm trong CORE always-on.
3. **GitOps tất cả:** Argo CD app-of-apps pull từ git; sau bootstrap không `kubectl apply` tay.
4. **Lakehouse mở:** Iceberg (Lakekeeper) + lakeFS → mỗi run train ghim được đúng phiên bản data.
5. **Một orchestrator:** Argo Workflows cho cả job data (CronWorkflow) lẫn train / retrain.
6. **Không inbound mặc định:** UI chỉ truy cập trên host qua port-forward, không VPN; demo qua Cloudflare Tunnel tạm thời.

---

## 3b. Compute: CPU vs GPU

| Thành phần | Chạy ở đâu | Ghi chú |
|---|---|---|
| Serving (predictor) | **CPU** — ONNX Runtime mặc định, OpenVINO tùy chọn | spike S6: p95 end-to-end 42.4 ms (ONNX Runtime) @640, mục tiêu < 60 ms |
| Training / retrain | **GPU local** (driver giữ cố định), một tenant một lúc, PyTorch pin cứng + Ultralytics | spike S1 PASS; pod dùng runtime class `nvidia`, không device plugin (spike S4); bước `gpu-guard` dọn tenant GPU khác trước khi train |
| Drift, embeddings | CPU | — |
| GPU metrics | pod đọc `nvidia-smi`, không xin GPU | không phải tenant GPU |
| LLM | chỉ trong RAG-EXT: Ollama / llama.cpp trên GPU local | không chạy cùng TRAIN |
| Engine GPU nặng, train lớn | **lane thủ công**: Remote GPU workstation, Colab | bàn giao `handoff/<ngày>-<job>/` → import vào MLflow; không phụ thuộc online |

> Trong hình v3: GPU chỉ xuất hiện ở lane **Train (T2 · GPU)** của overview và bước `gpu-guard` của retrain workflow; serving vẽ là **CPU**.

---

## 4. Chi tiết từng phần (bảng công cụ theo phase)

### T1 — Data lakehouse (L2)
Hình: [0.2 Data medallion](#02-data-medallion-t1--bronze--silver--gold-versioned-và-có-gate) · plan: [`phase-t1-data-pipeline.md`](phase-t1-data-pipeline.md)

| Công cụ | Chức năng |
|---|---|
| **SeaweedFS** | object storage S3 |
| **lakeFS OSS** | git-for-data: branch / commit / merge → training set tái lập được |
| **Lakekeeper** | Iceberg REST catalog (remote signing S3) |
| **PyIceberg + DuckDB** | transform Bronze → Silver → Gold, SQL time-travel |
| **Great Expectations (GX 1.x)** | 2 gate chất lượng |
| **CloudNativePG** | Postgres cho lakeFS, Lakekeeper, MLflow |
| **Argo CronWorkflow** | lịch ingest + transform |

### T2 — ML platform (L3)
Plan: [`phase-t2-ml-platform.md`](phase-t2-ml-platform.md)

| Công cụ | Chức năng |
|---|---|
| **MLflow 3** | tracking + registry với alias `@champion` / `@challenger` |
| **Argo Workflows + Optuna** | train workflow + HPO trên GPU local |
| **ONNX + cosign** | export model, ký artefact |

### T3 — Serving (L3)
Plan: [`phase-t3-serving.md`](phase-t3-serving.md)

| Công cụ | Chức năng |
|---|---|
| **KServe (Standard mode)** | InferenceService stable / candidate trên CPU |
| **Istio Gateway + HTTPRoute** | canary bằng weight, mirroring |
| **Feature log → S3** | mỗi request một feature row cho drift |

### T4 — Drift → retrain → canary ★
Hình: [0.3 Drift → retrain → canary](#03-drift--retrain--canary-t4--vòng-kín-người-duyệt-promote) · plan: [`phase-t4-drift-retrain-loop.md`](phase-t4-drift-retrain-loop.md)

| Công cụ | Chức năng |
|---|---|
| **Evidently** | drift của cửa sổ feature hiện tại so với Gold snapshot |
| **Pushgateway + Prometheus + Alertmanager** | nhận drift score, rule `FaceDriftHigh`, route alert |
| **Argo Workflows event endpoint + WorkflowEventBinding** | alert → khởi động retrain |
| **Workflow retrain** | gpu-guard → snapshot → train → eval gate → ONNX + cosign → canary 5% → analyze → **suspend chờ người duyệt** → promote / rollback |

### RAG-EXT (tùy chọn, không thuộc core)
Plan: [`phase-t5-rag-llm.md`](phase-t5-rag-llm.md). Không có trong bộ hình v3.

### T0 — Platform (GitOps · mesh · policy · SSO) và T6 — Observability
Trong hình v3: đáy overview và toàn bộ hình delivery flow · plan: [`phase-t0-platform-foundation.md`](phase-t0-platform-foundation.md), [`phase-t6-observability-security.md`](phase-t6-observability-security.md)

| Công cụ | Chức năng |
|---|---|
| **Istio ambient + Gateway API** | mesh không sidecar, mTLS, gateway `ClusterIP` |
| **Argo CD** | GitOps app-of-apps, profile flags |
| **Kyverno (CEL)** | policy admission, chỉ nhận image đã ký |
| **sealed-secrets / cert-manager** | secret trong git / cert |
| **Keycloak** (profile SEC) | SSO OIDC, 6 role |
| **Prometheus + Alertmanager + Grafana + Pushgateway** | metrics, alert, dashboard |
| **OTel Collector + Loki + Jaeger v2** | log + trace |
| **restic → VPS** | backup + restore drill (T6b) |

---

## 4b. Ghi chú vận hành

### Ops-1 — RAM budget và bật/tắt nhóm

CORE always-on khoảng 10 GiB. **Desk mode** (IDE/browser mở): CORE + các nhóm ≤ 8 GiB. **Lab mode** (đóng app): CORE + các nhóm ≤ 14 GiB. Không bao giờ hai tenant GPU cùng lúc. Bật nhóm bằng profile flag trong git, Argo CD prune khi tắt.

### Ops-2 — Ranh giới phơi bày

Không có endpoint public mặc định. Gateway là `ClusterIP`. Mọi UI (Argo CD, Grafana, MLflow, Keycloak) chỉ truy cập trên host qua `kubectl port-forward`; không VPN, không inbound. Khi demo: Cloudflare Tunnel tới `/detect` (không mở inbound port; JWT + rate limit ở gateway). VPS chỉ làm đích restic backup; restic mã hoá phía client nên backup không cần VPN.

### Ops-3 — CI/CD GitOps round-trip
Hình: [0.4 Delivery flow](#04-delivery-flow--từ-push-code-tới-workload-đã-ký).

Repo public → GitHub Actions (action pin SHA) → test trong image + Grype scan + helm lint → trên `main`: GHCR + SBOM/provenance + cosign keyless → Argo CD **pull** (outbound-only) → Kyverno verify chữ ký → workload. Không có cổng inbound nào cho CI/CD.

### Ops-4 — Lộ trình
Hình: [0.5 Roadmap](#05-roadmap--9-phase-tới-vòng-drift-khép-kín). Thứ tự phase, exit test và tiến độ thật: [`plan.md`](plan.md).

---

## 5. SSO + RBAC theo role

1 IdP **Keycloak** (profile SEC, bật từ T0b) → công cụ nhận role qua OIDC. Trong bộ hình v3, mỗi role là **role chip** dưới persona tương ứng và có bảng **KEYCLOAK ROLES** ở cuối hình:

| Role | Mở được gì |
|---|---|
| `user` | chỉ inference API (`POST /detect` qua gateway) |
| `data-analyst` | đọc bảng Gold, dashboard Grafana |
| `data-engineer` | job ingest + medallion, version lakeFS, catalog Iceberg |
| `data-scientist` | chạy training, Optuna trials, run MLflow, đọc Gold |
| `ml-engineer` | KServe serving, Evidently, MLflow; duyệt promote / rollback |
| `admin` | mọi thứ, chỉ trên host qua port-forward (Argo CD, Keycloak, policy) |

---

## 6. Hai kịch bản end-to-end

**A. Inference online:** `client → Istio gateway (ClusterIP) → HTTPRoute (weight stable/candidate) → KServe predictor ONNX trên CPU → JSON boxes`; song song: metrics → Prometheus, log → Loki, trace → Jaeger, feature row → S3.

**B. Vòng kín:** `drift tiêm vào → Evidently → Pushgateway → FaceDriftHigh → Alertmanager → WorkflowEventBinding → retrain (GPU local) → eval gate → @challenger → canary 5% → người duyệt → promote 100% / rollback`.

---

## 7. Câu hỏi còn mở

1. Label thật (Label Studio) cho vài ảnh drift — tùy chọn, sau T4.
2. Giữ hay bỏ `docs/journals/` đang được track (liên quan sửa `.gitignore`).

---

## 8. Tài liệu liên quan
- Plan v3 + thứ tự phase + tiến độ: [`plan.md`](plan.md)
- Từng phase: [`phase-t0-platform-foundation.md`](phase-t0-platform-foundation.md) · [`phase-t1-data-pipeline.md`](phase-t1-data-pipeline.md) · [`phase-t2-ml-platform.md`](phase-t2-ml-platform.md) · [`phase-t3-serving.md`](phase-t3-serving.md) · [`phase-t4-drift-retrain-loop.md`](phase-t4-drift-retrain-loop.md) · [`phase-t5-rag-llm.md`](phase-t5-rag-llm.md) (RAG-EXT) · [`phase-t6-observability-security.md`](phase-t6-observability-security.md)
- Quy tắc vẽ (gồm mục *Editorial style*): [`diagram-drawing-guide.md`](diagram-drawing-guide.md)
- Sơ đồ hiện hành: [`diagrams/v3/`](diagrams/v3/) (6 hình PNG ở mục 0)
- Bảng mũi tên của 6 hình: [`architecture-arrows.md`](architecture-arrows.md)
- Lịch sử (plan tháng 6/2026, không còn hiện hành): [`implementation-steps.md`](implementation-steps.md), [`researcher-260604-2213-mlops-l2-l3-stack-validation-report.md`](researcher-260604-2213-mlops-l2-l3-stack-validation-report.md)

---

## 9. Đã loại (lịch sử, plan tháng 6/2026)

Plan cũ giả định "1 cluster phần cứng thoải mái" và chọn best-of-breed không giới hạn tài nguyên. Plan v3 (A1, 2026-11-18) **đã loại** các lựa chọn dưới đây; chúng chỉ còn ở đây để giải thích, hoặc thành bài tập `-EXT`:

| Cũ (đã loại) | Thay bằng ở v3 | Lý do |
|---|---|---|
| Kubeflow full (Pipelines, Notebooks, Katib, Profiles) | Argo Workflows; KFP/Katib/KubeRay thành TRAIN-EXT | vượt RAM budget; KFP vốn compile ra Argo |
| KServe + Knative | KServe Standard mode | không cần scale-to-zero, tiết kiệm ~1 GiB |
| Flagger, Iter8 | canary bằng HTTPRoute weight + human gate; Flagger thành SERVE-EXT; Iter8 bỏ hẳn | Iter8 ngừng phát triển; mirroring thay thế |
| ELK (Elasticsearch, Logstash, Kibana, Filebeat) | Loki qua OTel Collector; ECK thành OBS-EXT | tốn nhiều GiB always-on |
| MinIO | SeaweedFS | bản community đã archive, không còn image |
| lakeFS REST catalog / Nessie | Lakekeeper + lakeFS OSS | REST catalog của lakeFS là Enterprise |
| GPU pool chia MIG + Kueue | một tenant GPU một lúc | GPU local không hỗ trợ chia |
| Triton/TensorRT GPU, vLLM local | serving CPU ONNX Runtime; engine GPU chỉ ở lane từ xa thủ công | GPU local không chạy được các engine đó |
| RAG trong core (vLLM, RAGFlow, Qdrant, Typesense, NeMo Guardrails, Langfuse) | RAG-EXT tùy chọn; Typesense bỏ hẳn | A1 mục 9.2; Qdrant có hybrid search |
| Spark, Trino, Airflow, OpenMetadata trong core | PyIceberg + DuckDB trên Argo CronWorkflow; bản gốc thành DATA-* | dataset nhỏ, không cần JVM |
| Thanos, Vault + ESO | Prometheus đơn; sealed-secrets; Thanos thành OBS-EXT, OpenBao + ESO thành SEC-EXT | một node |
| ingress-nginx, Argo Events | Istio Gateway API; WorkflowEventBinding | ingress-nginx retired; bớt event bus |

---

## Bộ cũ (legacy, 18/11)

Các file dưới đây **không còn là thiết kế hiện hành** (card trắng đổ bóng, badge số tròn, có RAG). Giữ lại để tham khảo, **không nhúng vào tài liệu chính** nữa:

- `diagrams/01-overview-target-architecture.{png,svg}`, `02-data-flow-medallion.{png,svg}`, `03-serving-drift-retrain-loop.{png,svg}`, `04-rag-llm-pipeline.{png,svg}`
- `diagrams/05-overview-excalidraw.excalidraw`
- `diagrams/icons/` — `00-app-architecture.{drawio,png}`, `01-overview.{drawio,png,svg}`, `02-data-pipeline.png` … `08-namespace-topology.png`, builder Python (`overview_builder.py`, `overview_v3_builder.py`, `app_architecture.py`, `diag2_*.py`, `diagram_render_lib.py`, `corridor_router.py`, …) và `REGENERATE.md`
- `diagrams/icons/drilldown/` — `zone-1-data` … `zone-7-observability` (`.drawio` / `.png` / `.svg`) + `drilldowns.py`
- `diagrams/ops/` — `op1-resource-node-onoff`, `op2-security-exposure-boundary`, `op3-cicd-gitops-roundtrip`, `op4-day-dependency-roadmap` (`.mmd` / `.png` / `.svg`)
- `diagrams/v3/` bản trước editorial — `v3-01-overview.{drawio,png,svg}`, `v3-01-overview-local-architecture.{mmd,png}`, `A1-architecture.{mmd,png}`, `A1-decision-table.{html,png}`, và source cũ `v3-02-data-medallion.{mmd,drawio}`, `v3-03-drift-retrain-canary.{mmd,drawio}`, `v3-04-roadmap-phases.mmd` (PNG/SVG cùng tên đã được vẽ lại theo editorial style)
