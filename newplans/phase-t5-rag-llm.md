# T5 → RAG-EXT — bài tập tùy chọn, KHÔNG thuộc core

**Plan:** v3 · **Trạng thái:** ngoài core theo quyết định A1 (2026-11-18, mục 9.2: "có thể bỏ đi cũng được"). Không nằm trong lộ trình core, không phải phê duyệt, không chặn phase nào. Spike S2 (Ollama trên GPU local) **hoãn** vì lý do này. Không có trong bộ hình v3.

## Nếu làm (sau T4)

| Thành phần | Công cụ | Ghi chú |
|---|---|---|
| LLM | Ollama hoặc llama.cpp, model nhỏ quantized | chiếm GPU local → không chạy cùng lúc với TRAIN; workflow retrain dọn nó trước |
| Vector + keyword | Qdrant (hybrid) | một store cho cả hai kiểu tìm |
| API | FastAPI mỏng (LlamaIndex + FastEmbed), guardrails dạng library | embeddings chạy CPU |
| Tracing | MLflow 3 tracing | token counts trên trace |
| Mở rộng | Langfuse, RAGFlow | chỉ khi RAM budget cho phép |

Nguồn index: runbook, README, báo cáo của chính project. Namespace riêng (dự kiến `rag`).

## Tiêu chí xong (nếu làm)

Ngoài core: khung bằng chứng của các phase core (số đo / screenshot / trang docs, xem [`plan.md`](plan.md)) **không áp** cho bài tập này. Ba dòng dưới giữ nguyên từ bản thiết kế.

- [ ] Câu hỏi trong phạm vi trả lời có citation
- [ ] Câu ngoài phạm vi bị từ chối
- [ ] Trace có token counts, eval set cố định

## Đã loại (lịch sử)

Plan tháng 6/2026 đặt RAG trong core với vLLM GPU, RAGFlow, Typesense, NeMo Guardrails, Langfuse. v3 loại: vLLM không chạy trên GPU local (chỉ còn ở lane từ xa), RAGFlow quá nặng, Typesense thừa vì Qdrant có hybrid search.
