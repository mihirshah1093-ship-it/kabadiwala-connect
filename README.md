---
title: Kabadiwala Connect
emoji: ♻️
colorFrom: green
colorTo: emerald
sdk: gradio
sdk_version: 6.34.0
app_file: app.py
pinned: false
---

# Kabadiwala Connect (SIH26229)

A traceable e-waste & Student Corner reuse web platform built with **Python + Gradio 6 + SQLite (WAL mode)**, featuring:
- **Citizen, Kabadiwala & Recycler Workflows** (`RESALE`, `DONATE`, `RECYCLE` pickup & small-item drop-off, `SCRAP` broadcast + Bulk Collection Alert)
- **Kabadiwala Connect Buddy** (AI assistant grounded in `data/help_faq.csv` and `data/recyclers.csv` with Primary Gemini → Backup OpenAI-compatible → Offline Rules failover)
- **QR Tagging, OpenCV Decoding & Responsible Disposal Certificates** (PNG + PDF)
- **Student Corner**, **English / हिन्दी / ગુજરાતી**, **Read Aloud**, and **3-Tier City Recycler Finder**

## Setup in 5 Commands (Windows / Local)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt   # On Windows if Smart App Control blocks meteorjson: pip install -r requirements-local.txt
copy .env.example .env            # Optional: add GEMINI_API_KEY; Demo Mode works offline with zero keys
python app.py
```

Run tests:
```powershell
pytest -v
```
