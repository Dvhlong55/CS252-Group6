# Lab 08 — Video Demo Script (target 2:00 – 2:30)

**Student:** Đặng Thanh Toàn (MSSV: 25125090) — Group 06 SmartRoute  
**Feature:** Vietnamese Crowd Hazard Sentiment, Intent & Urgency Analyzer (Hugging Face Inference API)

---

## Prep (before recording)
1. PowerShell terminal at repo root `C:\Users\Admin\Documents\GitHub\CS252-Group6` on branch `feat/hf-hazard-analyzer`.
2. Ensure `.env` exists with your Hugging Face Access Token (`HF_TOKEN=hf_...`) so live inference executes against Hugging Face Inference Providers.
3. Have browser ready at `http://localhost:5500/` (after running `python server.py`).

---

## Shot List

| Time | Action on Screen | Narration (Vietnamese or English) |
|---|---|---|
| 0:00–0:20 | Terminal: `git branch --show-current` and `git log -n 2 --oneline` | "Em là Đặng Thanh Toàn, MSSV 25125090, nhóm 06 SmartRoute. Đây là phần đóng góp cá nhân cho Lab 08 sử dụng **Hugging Face Inference API** để phân tích cảm xúc, ý định và mức độ khẩn cấp từ tin báo giao thông/ngập lụt tiếng Việt." |
| 0:20–0:50 | Run `python run_hf_analyzer.py check` and `python run_hf_analyzer.py models --limit 5` | "Lệnh `check` kiểm tra `HF_TOKEN` trong `.env`, kết nối Hugging Face Hub qua `HfApi.list_models` và gọi thử `InferenceClient` tới mô hình `tabularisai/multilingual-sentiment-analysis` và `facebook/bart-large-mnli`." |
| 0:50–1:20 | Run `python run_hf_analyzer.py batch` | "Lệnh `batch` phân tích hàng loạt tin báo: tin ngập sâu chết máy được gán `CRITICAL` (`urgent road flood hazard`), tin kẹt xe được gán `HIGH`, tin đường thông thoáng gán `LOW`, và câu than phiền thời tiết chung chung bị lọc `actionable=False` để tránh làm nhiễu bản đồ." |
| 1:20–2:05 | Run `python server.py`, open `http://localhost:5500/`, click mic FAB -> **Báo sự cố**, type `"Ung Văn Khiêm ngập sâu tới yên xe, chết máy rồi!"` -> click **🤗 Phân tích HF AI** then **Gửi báo cáo** | "Tính năng đã được tích hợp trực tiếp vào SmartRoute qua endpoint `/api/hf_analyze` và `/api/parse_hazard`. Khi người dùng nhập tin báo, hệ thống hiển thị badge mức độ khẩn cấp, nhãn cảm xúc, ý định và nguồn dữ liệu (`huggingface_api` hoặc `offline_fallback`)." |
| 2:05–2:30 | Terminal: `python -m pytest tests/test_suite/test_hf_analyzer.py -v` | "Cuối cùng, bộ kiểm thử đơn vị và tích hợp đều pass 100%, đảm bảo retry 429/503, cache JSON và fallback ngoại tuyến an toàn." |
