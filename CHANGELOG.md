# Changelog

## [1.0.0] - Phases 2-8 Complete (2026-12-18)
### Added
- **Phase 2 (`utils/otp.py`, `db.py`, Tab 1):** 10-digit Indian mobile OTP demo (`gr.Info` + Demo SMS inbox, 5m expiry, 3 tries, 30s cooldown), phone masking (`XXXXXX1234`), Quick DEMO Account switcher, Kabadiwala/Recycler registration (`Pending` until Admin PIN approves), and Verified badges.
- **Phase 3 (`ai_router.py`, Tab 2):** Multimodal AI listing check (`google-genai` primary → `openai`-compatible backup → offline rules), 8s timeout, 1 retry, 60s circuit breaker, live `Simulate primary AI crash` switch, Check 1 (e-waste/safety), Check 2 (photo confirmation), up to 3 radio counter-questions, Python-only route rules, impact card (`data/impact_factors.csv`), verified official facts, and 4-item safety checklist.
- **Phase 4 (`db.py`, `utils/certificate.py`, Tabs 1/2/5/7):** Resale buy requests + contact reveal, Donate NGO ranking (`data/ngos.csv`) + simulated porter, Heavy/Medium Recycle pickup + Small Recycle drop-off tag proof (OpenCV QR + manual fallback), Scrap broadcast + Bulk collection alert (threshold 3 in Demo Mode / 5 default), `gr.Timer` 5s polling bell + Demo SMS inbox, and PNG+PDF Responsible Disposal Certificates.
- **Phase 5 (`db.py`, Tabs 3/4):** Multi-filter Buy/Browse search and Student Corner (branch, coat size, college/hostel, washed/stained hygiene notice).
- **Phase 6 (`assistant.py`, Tab 6):** Kabadiwala Connect Buddy with grounded FAQ answers (`data/help_faq.csv`), Python-rule route suggestions, guardrails, quick Where-To-Go form, and Support Tickets synced with Admin tab.
- **Phase 7 (`i18n.py`, `utils/tts.py`, `utils/maps.py`, Tabs 8/9):** English/Hindi/Gujarati UI + Devanagari/Gujarati fonts, SpeechSynthesis (`js=`) + gTTS audio fallback, floating >=48px bottom-right buttons, high-contrast & large-text toggles, 3-tier Other-City Recycler Finder, Impact Dashboard, College/Hostel Leaderboard, custom green theme & favicon.
- **Phase 8 (`db.py`, docs, tests):** 5+ DEMO accounts, 29 seeded listings, Load/Reset Demo buttons, LAN `0.0.0.0` + `share=True` support, `README.md`, `DEMO_SCRIPT.md`, `KNOWN_LIMITS.md`, and `tests/test_phases_2_to_8.py`.

## [0.1.0] - Phase 1 (2026-12-18)
### Added
- SQLite WAL schema, idempotent CSV loaders (`recyclers.csv`, `amc_services.csv`), 98-item `catalog.csv`, sequential Item IDs (`EW-YYMM-CITY3-CAT3-SEQ4`), QR PNG + printable label, OpenCV QR decoder, listing status machine + `audit_log`.
