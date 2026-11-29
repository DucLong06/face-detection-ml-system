<!-- Architecture review doc — Face Detection MLOps L1→L2→L3+RAG, best-of-breed single cluster. Read top-to-bottom. -->
# Face-Detect MLOps — Architecture Review (Best-of-Breed, L1 → L2 → L3 + RAG)

> **Mục đích:** để bạn **đọc & review kiến trúc + chức năng từng tool** trước khi build. Plan chi tiết: [`plan.md`](plan.md).
>
> **Giả định:** **1 cluster K8s phần cứng thoải mái** (có GPU), chỉ cần **chia namespace chuẩn**. Stack chọn theo **best-of-breed 2026**, không thỏa hiệp tài nguyên.
> **Trạng thái:** L1 = đã chạy. L2/L3/RAG = thiết kế, chưa deploy. Output đợt này = **plan + sơ đồ để review**.
> **Lựa chọn đã chốt:** vector DB = **Qdrant** · logs = **ELK** · tracing = **Jaeger** · data versioning = **lakeFS** · + Iceberg/Trino/Feast/Ray/vLLM/Kubeflow-full/Istio-ambient/OpenMetadata/ArgoCD/Vault/Kyverno/Thanos.

---

## 0. Sơ đồ hiện hành — bộ v3 editorial (27/11)

5 hình dưới đây là **thiết kế hiện hành**. Ảnh **PNG là deliverable chính**; các hình cũ hơn nằm ở mục [Bộ cũ (legacy, 18/11)](#bộ-cũ-legacy-1811), không còn dùng.

**Style chung của cả 5 hình** (theo feedback của Long, chi tiết ở [`diagram-drawing-guide.md`](diagram-drawing-guide.md) mục *Editorial style*):

- **Card trong suốt, chỉ có icon**: mỗi tool = logo thật (hoặc icon nét mảnh cho storage / server / người) + **tên đậm** + **caption mono** ngắn. Không có ô nền trắng, không đổ bóng sau icon. Chỉ **lane / zone** có nền màu rất nhạt để gom nhóm.
- **Mũi tên ghi hành động**: nhãn chữ in hoa ngay trên đường (`OPEN PR`, `SCAN IMAGE`, `TRIGGER RETRAIN`, `WRITE IF PASS`…), **không có badge số tròn**. Màu theo ngữ nghĩa: xám = hành động / điều khiển, xanh dương = dữ liệu / traffic, cam đậm = vòng drift, đứt nét = pull / schedule / hỗ trợ.
- **Người dùng thật + phân quyền Keycloak** (overview, medallion, drift loop): mỗi persona (Data scientist ở đầu luồng train, Data engineer, Data analyst, ML engineer, API client, Admin) có **role chip** đúng tên role Keycloak; Engineer push code mang chip xám `GitHub PR` vì đi qua GitHub chứ không qua Keycloak. Một **đường SSO chấm cam** chạy ngang và một **bảng KEYCLOAK ROLES** dưới hình ghi rõ mỗi role mở được gì. Delivery flow và roadmap không có người dùng Keycloak nên không có hai phần này.
- **Không có RAG** trong bất kỳ hình v3 nào (RAG chưa làm).
- Không mũi tên cắt qua chữ: mọi nhãn có nền giấy che đường kẻ; tên và caption không chồng nhau.
- Font Geist / Geist Mono / Instrument Serif, nền giấy `#f5f5f5`, legend strip ở cuối hình (trừ delivery flow, chỉ có một loại mũi tên chính).

> **Lưu ý phạm vi:** bộ hình v3 vẽ theo **plan v3 (single-node k3s, stack tinh gọn)**: SeaweedFS + lakeFS + Lakekeeper + DuckDB cho data, MLflow 3 + Argo Workflows cho train, KServe + HTTPRoute weight cho canary, Evidently + Prometheus cho drift. Các bảng tool ở mục 0.1 và 2–6 bên dưới mô tả **kiến trúc tham chiếu best-of-breed** (Kafka, Trino, Kubeflow, Flagger, Alibi Detect…), giữ nguyên làm tài liệu kiến trúc.

### 0.1 Tổng quan hệ thống — ai làm gì, role nào mở cửa nào

![System overview: people, roles and the closed loop](diagrams/v3/v3-01-overview-editorial.png)

Bố cục: 5 lane dọc — **Delivery CI/CD** nằm **ngoài** cluster (bên trái), 4 lane còn lại nằm trong khung đứt nét **single-node k3s cluster (Istio ambient mTLS)**: **Data lakehouse (T1)** · **Train (T2, GPU)** · **Serving (T3, CPU)** · **Observe + drift loop (T4)** (lane nhấn màu cam). Hàng persona ở trên cùng, mỗi người có role chip và mũi tên hành động đi thẳng vào điểm vào của mình (`OPEN PR`, `SCHEDULE INGEST`, `LAUNCH TRAINING`, `POST IMAGE`, `VIEW DASHBOARDS`, `APPROVE PROMOTE`). Thanh **Argo Workflows** ngang dưới các lane cho thấy nó điều phối mọi job: CronWorkflow data, train / retrain, các bước canary và bước suspend chờ người duyệt. Đáy hình: Argo CD + Kyverno + sealed-secrets, OTel → Loki / Jaeger, Tailscale + VPS backup cho admin, rồi bảng **KEYCLOAK ROLES** (6 role).

> Bản HTML có animation packet (source render) — mở trực tiếp nếu cần: [`v3-01-overview-editorial.html`](diagrams/v3/v3-01-overview-editorial.html).

| Level | Trả lời câu hỏi | Best-of-breed |
|---|---|---|
| **L1** (done) | "Phục vụ model?" | FastAPI+YOLOv11, Jenkins, Prometheus/Grafana/ELK/Jaeger |
| **L2** (data) | "Data sạch, versioned, governed?" | Kafka(Strimzi)·Flink·Spark·**Iceberg lakehouse**·**lakeFS**·**Trino**·Great Expectations·Airflow·**OpenMetadata** |
| **L3** (platform) | "Train tự động + serve production?" | **Kubeflow**·Katib·MLflow·**Feast**·**Ray** / KServe·Triton·KEDA·Flagger·Iter8 / **Evidently+Alibi Detect drift loop** |
| **L3+RAG** (4B) | "Hỏi-đáp ngôn ngữ tự nhiên?" | **vLLM**·RAGFlow·**Qdrant**·Typesense·**NeMo Guardrails**·Langfuse |

**Điểm nhấn:** vòng lặp **Drift → Retrain → Canary** (T4) — thứ tách MLOps thật khỏi "deploy model lên k8s".

### 0.2 Data medallion (T1) — Bronze → Silver → Gold, versioned và có gate

![Data medallion: Bronze to Gold, versioned and gated](diagrams/v3/v3-02-data-medallion.png)

Một hàng ngang trái → phải: **Data engineer** (`DOWNLOAD + ACCEPT LICENCE`) → WIDER FACE → **lakeFS** (`COMMIT INGEST`, branch mỗi lần ingest) → **Bronze** → **DuckDB job · GX #1** → **Silver** → **DuckDB job · GX #2** → **Gold**. Gate chất lượng nằm ngay trên transform: mũi tên ghi `WRITE IF PASS`. Ba tầng Bronze / Silver / Gold vẽ bằng icon bucket nét mảnh tô màu đồng / bạc / vàng. **Argo CronWorkflow** ở trên, mũi tên đứt `SCHEDULE` xuống hai job. Kệ **Data platform · always on** ở dưới: SeaweedFS (`STORE OBJECTS`), Lakekeeper (`REGISTER TABLES` từ cả 3 tầng), CloudNativePG (`STORE METADATA`). Gold toả ra 1 bus sang 3 consumer: **T2 training** (`PIN SNAPSHOT`, do Data scientist `LAUNCH TRAINING`), **Evidently** (`DRIFT REF`), **DuckDB** time-travel SQL (Data analyst `RUN SQL`). Bảng role: data-engineer · data-scientist · data-analyst · ml-engineer.

### 0.3 Drift → retrain → canary (T4) — vòng kín, người duyệt promote

![Closed loop: drift fires a retrain, a human gates the promote](diagrams/v3/v3-03-drift-retrain-canary.png)

Ba lane: **Serving · KServe CPU** (trái), **Drift detection · hourly CronJob** (trên, nhấn cam), **Retrain workflow · Argo Workflows** (dưới). API client (`user`) `POST IMAGE` → Gateway + HTTPRoute → stable IS `95%` / candidate IS `5%`; Drift injector đứt nét `INJECT DRIFT`. Stable IS `LOG FEATURE ROW` → S3 feature log → `HOURLY BATCH` → **Evidently** (so với Gold snapshot, `REFERENCE WINDOW`) → `DRIFT SCORE` Pushgateway → `SCRAPE` Prometheus → `FIRE AFTER 10M` Alertmanager → `WEBHOOK` Argo Events → `TRIGGER RETRAIN`. Retrain chạy thành 2 hàng, mỗi bước là 1 icon và mũi tên ghi hành động thay vì số thứ tự: gpu-guard → snapshot (lakeFS + Iceberg) → train → eval gate (`IF BETTER`) → export ONNX + cosign → `REGISTER @CHALLENGER` MLflow → deploy candidate (`ROLL OUT 5%`) → analyze (`MEASURE CANARY`) → **Human gate** là persona có chip `ml-engineer` (`SUSPEND FOR REVIEW`, `APPROVE`) → promote / roll back (`SET WEIGHT 100`; caption `weight 100 · @champion` / `or revert the canary commit`).

### 0.4 Delivery flow — từ push code tới workload đã ký

![Push to production: a packet travels the pipeline](diagrams/v3/v3-05-delivery-flow.png)

Một trục dọc: Engineers → `OPEN PR` GitHub → `RUN CI` GitHub Actions → `SCAN IMAGE` Grype → `PUSH IF CLEAN` GHCR → `SIGN DIGEST` cosign → `PULL MANIFESTS` Argo CD → `APPLY MANIFESTS` Kyverno CEL → `ADMIT SIGNED ONLY` K3s workloads. Nhánh đứt nét bên phải: GHCR `PULL IMAGES` vào cluster, tới bước admission thì `VERIFY SIGNATURE`. Khung đứt nét = single-node k3s cluster (từ Argo CD trở xuống).

> Bản HTML có animation packet (source render) — mở trực tiếp nếu cần: [`v3-05-delivery-flow.html`](diagrams/v3/v3-05-delivery-flow.html).

### 0.5 Roadmap — 9 phase tới vòng drift khép kín

![Roadmap: nine phases to a closed drift loop](diagrams/v3/v3-04-roadmap-phases.png)

Hàng phase trái → phải, mỗi phase = icon + ID + 2–4 dòng caption; mũi tên ghi **thứ phase đó bàn giao** (`A1 SIGNED OFF`, `CLUSTER UP`, `TELEMETRY ON`, `CLUSTER HARDENED`, `GOLD READY`, `MODEL SIGNED`, `CANARY LIVE`, `LOOP CLOSED`): P0 → T0a → T6a → T0b → T1 → T2 → T3 → **T4 (milestone, tên màu cam)** → T6b. T1 / T2 / T3 / T6b có mũi tên đứt `OPT IN` xuống lane **-EXT** (DATA-STREAM · DATA-GOV · DATA-EXT · TRAIN-EXT · SERVE-EXT · OBS-EXT · SEC-EXT · remote GPU lane). Hình không ghi số ngày / thời lượng. **Không có T5 (RAG) và RAG-EXT** trong hình.

### 0.6 Render lại

Generator Python tự chứa (đọc `assets/template.html` + `references/primitive-icons.md` của skill diagram-design, icon PNG ở `docs/reviews/readme-diagrams/icons/`, ghi HTML rồi chụp PNG bằng Chrome headless ở scale 2):

| Hình | Generator | Output |
|---|---|---|
| v3-01 overview | `docs/reviews/readme-diagrams/overview.py` | HTML (+ PNG chụp riêng) |
| v3-02 medallion | `docs/reviews/readme-diagrams/v3_02_medallion.py` | `v3-02-data-medallion.{png,svg}` |
| v3-03 drift loop | `docs/reviews/readme-diagrams/v3_03_drift.py` | `v3-03-drift-retrain-canary.{png,svg}` |
| v3-04 roadmap | `docs/reviews/readme-diagrams/v3_04_roadmap.py` | `v3-04-roadmap-phases.{png,svg}` |
| v3-05 delivery flow | `docs/reviews/readme-diagrams/flow.py` | HTML (+ PNG chụp riêng) |

```bash
D=docs/reviews/readme-diagrams
python3 $D/v3_02_medallion.py <diagram-design-skill-dir> $D/icons $D/out newplans/diagrams/v3
```

`docs/` không được commit (pre-commit hook giữ nó ở local), nên các generator chỉ có trên máy này. PNG của hai hình có animation (v3-01, v3-05) được chụp từ bản HTML đã bỏ thẻ `<animate>`, để không có packet / vòng pulse nào bị đóng băng giữa chừng trong ảnh tĩnh.

---

## 2. Chia namespace chuẩn + Governance

**~20 namespace, mỗi cái = 1 domain** (platform·data·ml·rag·observability). **Governance baseline ép bằng Kyverno cho MỌI namespace:** ResourceQuota+LimitRange · NetworkPolicy default-deny · Istio mTLS STRICT · AuthorizationPolicy allow-list · scoped RBAC+ServiceAccount · PodDisruptionBudget · labels `team/tier/cost/data-class` · PriorityClass.

---

## 3. Nguyên tắc thiết kế

1. **1 tool / vai trò** — best-of-breed nhưng coherent (không 3 vector DB, không 2 mesh). Phần cứng giải quyết RAM, **không** giải quyết phức tạp vận hành.
2. **Namespace = ranh giới** — isolation + quota + netpol + mTLS + RBAC per namespace.
3. **GitOps tất cả** — ArgoCD app-of-apps; Kyverno ép chuẩn; Vault giữ secret.
4. **Lakehouse mở** — Iceberg (ACID/time-travel) + lakeFS (git-for-data) + Trino (SQL) → reproducible + governed.
5. **Tách orchestrator** — Airflow (data ETL) vs Kubeflow (ML training).
6. **SSO 1 nguồn** — Keycloak → mọi UI/tool qua OIDC, 6 role.

---

## 3b. Compute: CPU vs GPU — 2 profile (máy bạn hiện chưa có GPU)

> **Kết luận quan trọng:** kiến trúc / tool list / namespace **KHÔNG đổi** giữa CPU và GPU. Chỉ **4 component** đổi *backend*, switch bằng **Helm values** (1 bộ manifest, 2 values). → bắt đầu **CPU-only ngay** trên máy bạn, bật GPU sau khi có node GPU mà không phải dựng lại.

### Chỉ 4 chỗ phụ thuộc GPU

| Thành phần | GPU (khi có) | CPU-only (bắt đầu ngay) | Ảnh hưởng |
|---|---|---|---|
| **Inference engine** (serving) | Triton + **TensorRT INT8** | Triton/KServe **ONNX Runtime CPU** (hoặc giữ FastAPI L1) | CPU chậm hơn ~5–10× nhưng chạy tốt (YOLOv11 ~100ms/ảnh CPU đã OK ở L1) |
| **Model optimize** | TensorRT INT8 (GPU-only) | **ONNX Runtime / OpenVINO** graph-opt (CPU) | Bỏ INT8 GPU; mAP giữ nguyên, chỉ kém tốc độ |
| **Training / retrain** | Ray + GPU (nhanh) | Ray/Kubeflow **CPU** | CPU train YOLOv11 chậm (~1h+/epoch) → demo dùng ít epoch / dataset nhỏ / fine-tune |
| **LLM serving (RAG)** | **vLLM** (GPU, throughput cao) | **Ollama / llama.cpp** (CPU, model GGUF nhỏ: TinyLlama, Qwen2.5-0.5B) | CPU chạy được model nhỏ, chậm hơn — đủ cho demo RAG |

### ~40 tool còn lại = CPU 100% (không cần GPU)
Kafka · Schema Registry · Debezium · Kafka Connect · Spark · Flink · MinIO · Iceberg · lakeFS · Trino · PostgreSQL · Redis · Great Expectations · Airflow · Argo · OpenMetadata · KServe (control-plane) · MLflow · Feast · Katib (orchestration) · Kubeflow · KEDA · Flagger · Iter8 · Evidently · Alibi Detect · Prometheus · Thanos · Grafana · Alertmanager · Qdrant · Typesense · Langfuse · RAGFlow · NeMo Guardrails · embedding (BGE/MiniLM) · Istio · Keycloak · OAuth2 Proxy · ArgoCD · Vault · Kyverno · cert-manager · ELK · Jaeger · OTel.

### 2 profile dùng chung 1 bộ manifest
- **`values-cpu.yaml` (máy bạn — bắt đầu ngay):** Triton ONNX-CPU (hoặc FastAPI L1) · export ONNX/OpenVINO · train CPU ít epoch · RAG = Ollama. → **học & chạy được TOÀN BỘ vòng lặp MLOps**, chỉ chậm ở infer/train/LLM.
- **`values-gpu.yaml` (khi có GPU / GKE GPU pool):** bật Triton TensorRT · vLLM · Ray GPU · MIG/Kueue. Chỉ đổi values, **không đổi chart/kiến trúc**.

> Trong hình v3: GPU chỉ xuất hiện ở lane **Train (T2 · GPU)** của overview và bước `gpu-guard` của retrain workflow; serving vẽ là **CPU**.

---

## 4. Chi tiết từng phần (bảng tool theo zone)

> Bảng tool của **kiến trúc tham chiếu best-of-breed**. Hình vẽ hiện hành cho T1 / T4 / delivery là bộ v3 ở mục 0; các hình drill-down cũ theo zone nằm ở [Bộ cũ (legacy, 18/11)](#bộ-cũ-legacy-1811).

### T1 — Data Pipeline (L2)
Hình hiện hành: [0.2 Data medallion](#02-data-medallion-t1--bronze--silver--gold-versioned-và-có-gate).

| Tool | Chức năng |
|---|---|
| **Kafka KRaft (Strimzi)** + Schema Registry + Debezium + Kafka Connect | event streaming, schema Avro, CDC từ WAL |
| **Flink** | stream validate real-time, exactly-once |
| **Spark** | batch ETL Bronze→Silver→Gold |
| **MinIO + Apache Iceberg** | data lake S3 + table format ACID/time-travel/schema-evolution |
| **lakeFS** | git-for-data: branch/commit/rollback → reproducible training set |
| **Trino** | federated SQL trên Iceberg |
| **PostgreSQL / Redis** | serving metadata / online cache |
| **Great Expectations** | 2 quality gates |
| **Airflow + Argo Events** | ETL DAG + event-driven |
| **OpenMetadata** | catalog + column-lineage + **RBAC theo SSO** |

### T2 — ML Platform (L3)

| Tool | Chức năng |
|---|---|
| **Kubeflow** (Pipelines/Notebooks/Katib/Profiles) | training DAG + explore + HPO + multi-user theo role SSO |
| **Ray / KubeRay** | distributed train/tuning ở scale (GPU) |
| **MLflow** | experiment tracking + model registry (stage) |
| **Feast** | feature store: offline (Iceberg/Trino) + online (Redis), consistency train/serve |
| **ONNX / TensorRT** | export tối ưu (INT8 GPU) |

### T3 — Serving (L3)

| Tool | Chức năng |
|---|---|
| **KServe** | InferenceService: routing, canary, autoscale |
| **Knative** | scale-to-zero |
| **Triton + TensorRT** | inference engine GPU, dynamic batching |
| **KEDA** | event-driven autoscale |
| **Flagger** | progressive canary + auto-rollback |
| **Iter8** | A/B + SLO experiment |

### T4 — Drift → Retrain → Canary Loop ★ (centerpiece)
Hình hiện hành: [0.3 Drift → retrain → canary](#03-drift--retrain--canary-t4--vòng-kín-người-duyệt-promote) · *có human-approval gate + lakeFS/Iceberg snapshot reproducible*

| Tool | Chức năng |
|---|---|
| **Evidently** | data/prediction drift (KS-test/PSI) |
| **Alibi Detect** | outlier + adversarial detection |
| **Prometheus + Thanos** | metrics + alert + long-term |
| **Alertmanager + Argo Events** | alert → webhook → trigger pipeline |
| **Kubeflow + MLflow** | retrain + eval + Staging |
| **Flagger** | canary promote/rollback |

**Vòng lặp:** predictions → Evidently/Alibi → Prometheus alert → Argo Events → Kubeflow retrain (Ray, data pin bằng lakeFS+Iceberg) → MLflow Staging → Flagger canary → promote/rollback → restart.

### T5 — RAG / LLM (L3 · 4B)
Chưa làm; không có trong bộ hình v3. Bảng giữ lại làm tài liệu kiến trúc.

| Tool | Chức năng |
|---|---|
| **vLLM** | LLM serving GPU (paged-attention, throughput cao) |
| **RAGFlow** | orchestrator chunk/retrieve/generate |
| **Qdrant** | vector DB (hybrid search) |
| **Typesense** | keyword/faceted search |
| **NeMo Guardrails** | jailbreak/hallucination/PII guard |
| **Langfuse** | LLM observability (trace/cost/eval) |

### T0 — Platform (GitOps · SSO · Mesh · Policy) và T6 — Observability (metrics · logs · traces)
Trong hình v3: đáy overview (Argo CD, Kyverno CEL, sealed-secrets, OTel Collector, Loki, Jaeger v2) và toàn bộ hình delivery flow.

| Tool | Chức năng |
|---|---|
| **Istio ambient** | mesh sidecar-less, mTLS STRICT, gateway |
| **Keycloak + OAuth2 Proxy** | SSO OIDC, 6 role, 1 cookie `*.face-detect.dev` |
| **ArgoCD / Kyverno / Vault + ESO / cert-manager** | GitOps / policy / secrets / TLS |
| **Prometheus + Thanos + Grafana** | metrics HA + long-term + dashboard |
| **ELK** (ES+Kibana+Logstash+Filebeat) | log full-text search |
| **Jaeger + OTel Collector** | tracing + telemetry hợp nhất |

---

## 4b. Ghi chú vận hành (ops — quyết định 260612)

> Quyết định từ review 260612 (CI/CD + security red-team + RAM reality-check — report `brainstorm-review-260612-1453-cicd-security-redteam-plan-review-report.md`, không nằm trong repo). Đây là quyết định vận hành / triển khai, không đổi tool / namespace / data-flow. Hình ops gốc (Mermaid) nằm ở bộ legacy.

### Ops-1 — Resource Budget & On/Off + Node Topology

> **Quy tắc vàng:** ALWAYS-ON (~12-20GB, node nhỏ ổn định) + tối đa **1 nhóm ON-DEMAND** tại một thời điểm (TRAIN ~16-30GB trên node-dev 40GB burst · DATA-HEAVY ~25-40GB · RAG ~10-18GB). Không bao giờ 3 nhóm cùng lúc — full 50-tool ~200GB+ > hardware ~80-120GB.

### Ops-2 — Security Exposure Boundary (public vs private)

> **CHỈ** serving + Keycloak ra public ingress (kèm gate F2/F3). Mọi admin UI (ArgoCD/Kubeflow/Grafana/Kibana/MLflow/OpenMetadata) → VPN/Tailscale. Baseline Kyverno: default-deny + mTLS STRICT + etcd encryption + model phải sign.

### Ops-3 — CI/CD GitOps round-trip (monorepo · GitHub-hosted runner · ArgoCD pull)
Hình hiện hành: [0.4 Delivery flow](#04-delivery-flow--từ-push-code-tới-workload-đã-ký).

> Repo public → runner cloud free → Trivy + cosign → GHCR → bot bump tag (path-filter + `[skip ci]` chống loop) → ArgoCD **pull** (outbound-only) → Kyverno verify signature → deploy. **Không 1 cổng inbound nào cho CI/CD.**

### Ops-4 — Day-by-Day Roadmap (critical path vs độc lập + nhóm RAM)
Hình hiện hành: [0.5 Roadmap](#05-roadmap--9-phase-tới-vòng-drift-khép-kín).

> 🟢 độc lập (D1/D2/D3/RAG) · 🔴 critical path · 🟡 gần độc lập · 🟣 milestone (D4 L1-GitOps, D13-14 drift loop). Lịch chi tiết + test case từng ngày: [`plans/260611-.../day-by-day-setup-schedule.md`](../plans/260611-0000-monorepo-gitops-implementation/day-by-day-setup-schedule.md).

---

## 5. SSO + RBAC theo role (xuyên suốt)

1 IdP **Keycloak** → mọi tool nhận role qua OIDC. Trong bộ hình v3, mỗi role là **role chip** dưới persona tương ứng và có bảng **KEYCLOAK ROLES** ở cuối hình:

| Role | Quyền (Kubeflow Profile + OpenMetadata policy + Grafana/MLflow/Airflow/Kibana) |
|---|---|
| `data-analyst` | đọc Gold + dashboards + catalog (no PII) |
| `data-scientist` | Notebooks + Feast + MLflow + read features/models |
| `data-engineer` | Airflow + Flink/Spark UI + catalog edit + lineage |
| `ml-engineer` | KServe/Triton + Evidently + MLflow + serving metadata |
| `admin` | toàn quyền |
| `user` | chỉ inference API |

---

## 6. Hai kịch bản end-to-end

**A. Inference online:** `User → Istio gateway(mTLS) → KServe → Triton(GPU) → response`; song song `→ Prometheus/ELK/Jaeger`, `→ Evidently`.

**B. Closed loop:** `drift → Prometheus alert → Argo Events → Kubeflow retrain → MLflow Staging → Flagger canary 5% → promote 100% / rollback`.

---

## 7. Câu hỏi mở (cần bạn quyết khi review)

1. **GPU node pool**: bao nhiêu GPU? 3 nơi dùng — Ray (train), Triton (serve), vLLM (RAG). MIG/time-slicing hay tách pool?
2. **Ground-truth** cho drift loop: manual label / active learning?
3. **MLflow Staging→Production**: auto theo threshold hay human-approval (Kubeflow approval)?
4. **RAG**: deploy thật hay giữ design? Tách repo riêng?
5. **Iceberg catalog**: REST catalog / Nessie / Hive Metastore?

---

## 8. Tài liệu liên quan
- **▶ Step-by-step để tự build (Helm + GitHub Actions, CPU-first):** [`implementation-steps.md`](implementation-steps.md)
- Master plan + 7 phase: [`plan.md`](plan.md)
- Research validation 2026: [`researcher-260604-2213-mlops-l2-l3-stack-validation-report.md`](researcher-260604-2213-mlops-l2-l3-stack-validation-report.md)
- Quy tắc vẽ (gồm mục *Editorial style*): [`diagram-drawing-guide.md`](diagram-drawing-guide.md)
- Sơ đồ hiện hành: [`diagrams/v3/`](diagrams/v3/) (5 hình ở mục 0)

---

## Bộ cũ (legacy, 18/11)

Các file dưới đây **không còn là thiết kế hiện hành** (card trắng đổ bóng, badge số tròn, có RAG). Giữ lại để tham khảo, **không nhúng vào tài liệu chính** nữa:

- `diagrams/01-overview-target-architecture.{png,svg}`, `02-data-flow-medallion.{png,svg}`, `03-serving-drift-retrain-loop.{png,svg}`, `04-rag-llm-pipeline.{png,svg}`
- `diagrams/05-overview-excalidraw.excalidraw`
- `diagrams/icons/` — `00-app-architecture.{drawio,png}`, `01-overview.{drawio,png,svg}`, `02-data-pipeline.png` … `08-namespace-topology.png`, builder Python (`overview_builder.py`, `overview_v3_builder.py`, `app_architecture.py`, `diag2_*.py`, `diagram_render_lib.py`, `corridor_router.py`, …) và `REGENERATE.md`
- `diagrams/icons/drilldown/` — `zone-1-data` … `zone-7-observability` (`.drawio` / `.png` / `.svg`) + `drilldowns.py`
- `diagrams/ops/` — `op1-resource-node-onoff`, `op2-security-exposure-boundary`, `op3-cicd-gitops-roundtrip`, `op4-day-dependency-roadmap` (`.mmd` / `.png` / `.svg`)
- `diagrams/v3/` bản trước editorial — `v3-01-overview.{drawio,png,svg}`, `v3-01-overview-local-architecture.{mmd,png}`, `A1-architecture.{mmd,png}`, `A1-decision-table.{html,png}`, và source cũ `v3-02-data-medallion.{mmd,drawio}`, `v3-03-drift-retrain-canary.{mmd,drawio}`, `v3-04-roadmap-phases.mmd` (PNG/SVG cùng tên đã được vẽ lại theo editorial style)
