# T2 — ML platform (MLflow 3, Argo Workflows, ONNX đã ký)

**Plan:** v3 · **Thứ tự:** sau T1, trước T3 · **Trạng thái:** chưa bắt đầu (spike S1, S6 đã PASS 2026-11-23) · **Hình:** lane Train của [`v3-01-overview-editorial.png`](diagrams/v3/v3-01-overview-editorial.png)

## Tổng quan

Train image có PyTorch pin cứng (dòng wheel cuối còn hỗ trợ GPU local), chạy trong **Argo Workflows** trên GPU local (một tenant một lúc), HPO bằng **Optuna**, tracking + registry bằng **MLflow 3** (aliases), export **ONNX**, ký bằng **cosign**. Champion v0 = model YOLOv11n hiện có; challenger = YOLO26n fine-tune trên Gold.

## Công cụ + namespace (dự kiến, chốt khi làm)

| Namespace | Công cụ | Vai trò |
|---|---|---|
| `mlflow` | MLflow 3 (backend CNPG, artifact SeaweedFS) | runs, metrics, registry với alias `@champion` / `@challenger` |
| `argo` | Argo Workflows | train workflow, Optuna trials |
| (profile TRAIN) | train image (PyTorch + Ultralytics), `runtimeClassName: nvidia` + `NVIDIA_VISIBLE_DEVICES=all`, không device plugin | job train trên GPU local |
| (CI) | buildx | image train multi-arch (amd64 + arm64 cho lane từ xa) |

## Bước

1. MLflow 3 + backend Postgres + artifact S3.
2. Train image (pin trong file versions; Renovate bỏ qua pin GPU).
3. Argo workflow: pin snapshot Gold → train → eval → export ONNX → cosign → đăng ký `@challenger`.
4. Optuna trials trong cùng workflow. Template train đặt `synchronization.mutex: {name: gpu-train}` (khoá dùng chung với retrain T4), nên các trial chạy lần lượt, không song song trên GPU.
5. Lineage tags trên mỗi run: `git_sha`, `lakefs_commit`, `iceberg_snapshot_id`, image digest.
6. `scripts/import_external_run.py`: đọc `handoff/<ngày>-<job>/manifest.json` từ lane thủ công, tạo run MLflow tag `executed_on`.

## Tiêu chí xong

Exit test:

- [ ] Một run → ONNX đã ký, đăng ký `@challenger`, đủ lineage tags
- [ ] Đo vRAM thật khi train trên WIDER FACE (spike S1 chỉ chạy dataset 4 ảnh)
- [ ] Import được một run từ thư mục handoff

Bằng chứng phải nộp khi đóng phase. Giá trị chỉ ghi sau khi đo thật trên cluster; file này không điền số dự kiến.

| Số đo cần ghi | Cách đo |
|---|---|
| mAP50 và mAP50-95 của challenger và của champion trên cùng tập val cố định của Gold | metric của run trong MLflow |
| Thời gian train một run và thời gian cả workflow | thời lượng run trong MLflow, `argo get` |
| vRAM đỉnh khi train trên WIDER FACE | giá trị lớn nhất của `gpu_memory_used_mebibytes` trong khoảng thời gian run, đối chiếu `nvidia-smi` |
| Số trial Optuna đã chạy và tham số của trial tốt nhất | study của Optuna, ghi vào MLflow |
| Kết quả kiểm chữ ký của file ONNX | `cosign verify-blob`, chép nguyên output |
| Bốn lineage tag của run: `git_sha`, `lakefs_commit`, `iceberg_snapshot_id`, image digest | đọc tag qua MLflow API |
| Run import từ handoff có tag `executed_on` và metric khớp `manifest.json` | so run trong MLflow với file manifest |
| RAM thật của MLflow | `kubectl top pod` |

Screenshot cần chụp:

- MLflow: trang một run, thấy metric và lineage tags.
- MLflow registry: model với alias `@challenger`.
- Argo Workflows UI: DAG của một run train xanh.
- Grafana: GPU trong lúc train.

Trang docs cần viết:

- Runbook training (dự kiến `runbooks/training.md`): chạy train, đọc kết quả, import một run từ handoff.
- Model card ngắn cho challenger: data snapshot, metric đã đo, giới hạn.
- Bảng UI / port: thêm MLflow.

## Bài tập tùy chọn

- **TRAIN-EXT:** KFP standalone, Katib, KubeRay.
- **Feast** (trong nhóm TRAIN): feature thống kê ảnh, phạm vi trung thực.
- **Lane thủ công:** Remote GPU workstation (train lớn, benchmark engine GPU), Colab (training burst). Chỉ số liệu quay về qua handoff; engine GPU không mang về được.

## Rủi ro

- Bản PyTorch/CUDA mới bỏ hỗ trợ GPU local → giữ pin, bản mới đi lane từ xa.
- GPU đang có tenant khác → bước `gpu-guard` trước khi train. Cluster không có device plugin nên scheduler không chặn pod GPU thứ hai; `gpu-guard` giữ một tenant với process ngoài Argo (app trên desktop); giữa các workflow với nhau thì mutex `gpu-train` xếp hàng. Mutex không thấy process ngoài cluster, nên cần cả hai.
