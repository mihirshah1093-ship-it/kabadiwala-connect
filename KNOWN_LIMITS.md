# Known Limits (Hackathon Demo vs. Production)

1. **Demo OTP & SMS Inbox:** `utils/otp.py` generates real 6-digit OTPs (5-minute expiry, 3 tries, 30s cooldown) and logs them to an in-app Demo SMS inbox + `gr.Info` toast. Production requires an SMS gateway (e.g. MSG91 / Twilio DLT-registered template in India).
2. **Directory Centres (`data/recyclers.csv`) Not Verified Through App:** The 13 Ahmedabad centres are a reference directory only. They do **not** have app accounts, and the app displays their `verification_status` verbatim without awarding a Verified badge. Only fictional in-app DEMO business accounts receive the app's Verified badge after Admin PIN approval.
3. **Business Licence Verification:** In demo, Admin approves/rejects uploaded permits manually via PIN (`ADMIN_PIN` in `.env`). Production should integrate automated CPCB EPR portal / GPCB registry lookups.
4. **No Real Payments:** Resale prices and `indicative_value_range` values are labelled `DEMO indicative`. Buyers and sellers settle payments directly offline/UPI outside the app.
5. **Simulated Porter Booking:** The Donate route's "Book a Porter" button simulates a booking notification and does not dispatch a real courier API.
6. **Impact Numbers Are Approximate:** Material recovery and CO2e avoided values in `data/impact_factors.csv` are category averages labelled `approximate`, citing Global E-waste Monitor 2024, CPCB, and U.S. EPA.
7. **Hindi & Gujarati Translations:** All UI strings in `i18n.py` and the top 10 FAQ rows in `data/help_faq.csv` are marked `[needs native-speaker review]` before public rollout.
8. **Windows Local Gradio Workaround:** On Windows PCs with Application Control blocking `meteorjson`, local runs use `gradio==6.33.0` (`requirements-local.txt`). Production / Hugging Face Spaces (Linux) uses `gradio==6.34.0` (`requirements.txt`).
