# T1 — Data lakehouse (Bronze → Silver → Gold, versioned, có gate)

**Plan:** v3 · **Thứ tự:** sau T0b, trước T2 · **Trạng thái:** chưa bắt đầu (spike S3, S5 đã PASS 2026-11-23) · **Hình:** [`v3-02-data-medallion.png`](diagrams/v3/v3-02-data-medallion.png)

## Tổng quan

Medallion trên Apache Iceberg: object lưu ở **SeaweedFS** (S3), version bằng **lakeFS OSS**, catalog Iceberg REST là **Lakekeeper**, transform bằng **PyIceberg + DuckDB** chạy trong **Argo CronWorkflow**, 2 gate **Great Expectations (GX 1.x)**. Nguồn: WIDER FACE. Gold là đầu vào của T2 (training) và reference window của Evidently (T4).

## Công cụ + namespace (dự kiến, chốt khi làm)

| Namespace | Công cụ | Vai trò |
|---|---|---|
| `data` | SeaweedFS | object storage S3 |
| `data` | CloudNativePG | Postgres cho lakeFS, Lakekeeper (và MLflow ở T2) |
| `data` | lakeFS OSS | branch / commit / diff / merge cho data |
| `data` | Lakekeeper | Iceberg REST catalog, remote signing S3 |
| `argo` | Argo Workflows (CronWorkflow) | lịch ingest + transform |
| (trong job) | PyIceberg, DuckDB, GX | đọc/ghi Iceberg, SQL, gate chất lượng |

## Bước

1. SeaweedFS + CNPG + lakeFS (gọi `setup_lakefs` bằng Job sau khi lên) + Lakekeeper (warehouse S3).
2. Ingest WIDER FACE vào lakeFS (branch mỗi lần ingest, commit) → bảng Bronze.
3. Job DuckDB + GX #1 → Silver (chỉ ghi nếu pass); DuckDB + GX #2 → Gold.
4. CronWorkflow lên lịch 2 job.
5. Truy vấn time-travel trên Gold bằng DuckDB.

Ghi chú từ spike S3/S5: job cần ra internet (tải dataset) phải loại trừ `.svc`/`.cluster.local` khỏi đường ra ngoài; presign URL của lakeFS trỏ về endpoint nội bộ (client trong cluster thì ổn); Lakekeeper ký request S3 từ xa nên job chỉ cần URI catalog + tên warehouse.

## Tiêu chí xong

- [ ] Gold query được và time-travel về snapshot cũ
- [ ] Batch hỏng bị chặn ở gate 1, không vào Silver
- [ ] Mỗi lần ingest có lakeFS commit + Iceberg snapshot id (dùng cho lineage ở T2)

## Bài tập tùy chọn

- **DATA-STREAM:** Strimzi + Debezium + Apicurio + Flink → CDC vào Iceberg.
- **DATA-GOV:** Airflow 3, Trino, Marquez, rồi OpenMetadata.
- **DATA-EXT:** cùng transform viết bằng Spark.

## Rủi ro

- Dữ liệu lớn (hàng chục nghìn ảnh), GC của lakeFS, SeaweedFS restart giữa chừng — chưa kiểm ở spike.
- Ghi đồng thời nhiều job, compaction / expire snapshot — chưa kiểm ở spike.
