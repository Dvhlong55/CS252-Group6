# Lab 08 / W08 Submission Package: `25125090_W08`

**Student:** Đặng Thanh Toàn (MSSV: 25125090) — Group 06 SmartRoute  
**Branch:** `feat/hf-hazard-analyzer` (based on `demo`)  
**Feature:** Vietnamese Crowd Hazard Sentiment, Zero-Shot Intent & Urgency Analyzer using the Hugging Face Inference API (`src/smartroute/hf_analyzer/`)

## Package Contents
| File | Description |
|---|---|
| `01_Explanation.md` / `.pdf` | Feature overview, Hugging Face API integration, live Hub verification, architecture, test summary, and student statement |
| `02_Source_Code.md` / `.pdf` | Complete listing of `src/smartroute/hf_analyzer/`, `run_hf_analyzer.py`, `tests/test_suite/test_hf_analyzer.py`, and `server.py`/`build_ui.py` integration diffs |
| `03_AI_Usage_Declaration.md` / `.pdf` | Signed declaration of AI assistance and student review |
| `04_Git_Commit_History.md` / `.pdf` | Git commit history on `feat/hf-hazard-analyzer` relative to `demo` (author emails omitted) |
| `05_Video_Script.md` | 2-minute live demo script (CLI + SmartRoute UI + pytest) |
| `README.md` | Setup, live `HF_TOKEN` configuration, and execution instructions |

## Quick Start (Windows PowerShell)
```powershell
git checkout feat/hf-hazard-analyzer
pip install -r requirements.txt
Copy-Item .env.example .env   # Put your free HF_TOKEN=hf_... from huggingface.co/settings/tokens

python run_hf_analyzer.py check
python run_hf_analyzer.py models --task text-classification --search sentiment --limit 5
python run_hf_analyzer.py analyze "Đường Nguyễn Hữu Cảnh ngập sâu tới yên xe, chết máy hàng loạt!"
python run_hf_analyzer.py batch

# Run Web Server (open http://localhost:5500/)
python server.py

# Run Unit & Integration Tests
python -m pytest tests/test_suite/test_hf_analyzer.py -v
```
