# Kabadiwala Connect — 3-Minute Live Hackathon Demo Script (2 Presenters)

**Setup before going on stage:**
- Presenter A (Laptop / Phone 1): Open `http://<LAN-IP>:7860` (or Hugging Face Space URL) → click **DEMO Seller (Aarav)** in Tab 1.
- Presenter B (Phone 2): Open the same URL → click **DEMO Buyer (Diya)** in Tab 1.

---

### 0:00 – 0:45 | Problem & Verified Onboarding (Presenter A)
- Show the hero header, **English / हिन्दी / ગુજરાતી** switcher, and **High Contrast / Large Text** toggles.
- Explain: *"Every household has dead chargers, old fridges, or hostel lab coats — informal dumping wastes metals and leaks toxins."*
- Point out **Tab 1**: 10-digit mobile + Demo OTP (`gr.Info` toast + Demo SMS Inbox, no Aadhaar) and **Admin PIN approval** for recyclers/kabadiwalas.

### 0:45 – 1:45 | Live Sell + AI Failover Moment + Buy Flow (Presenter A & B)
- **AI Failover Moment (15s):** In Tab 9, toggle **Simulate primary AI crash** ON. Go to Tab 2 (`FRG-001` Fridge, working, good, Rs 3800), click **Run AI Check & Questions** → show badge **`Checked by: offline rules`** (or `backup`) with 2-sentence explanation, impact card (`~32 kg` recovered, Global E-waste Monitor 2024 link), and Python-recommended **`RESALE`**.
- Click **Confirm and Register Item** → unique ID `EW-YYMM-AMD-FRG-xxxx` + printable QR label generated!
- **Presenter B (Phone 2):** Open Tab 3 (**Buy / Browse**), click **Request to Buy / Claim** on the fridge.
- **Presenter A (Laptop):** Bell count updates live via `gr.Timer`! Click **Accept Buyer** in Tab 2 → phone numbers reveal to both → click **Mark Completed & Generate Certificate** → show PNG + PDF **Responsible Disposal Certificate**.

### 1:45 – 2:30 | Ask Buddy Moment + Scrap / Drop-off (Presenter B)
- Click floating bottom-right **Ask Buddy** button!
- Click chip **"Where can I give my old fridge?"** → Buddy uses the exact same Python rules + `data/recyclers.csv` doorstep-pickup centres (and explicitly notes they are directory listings, NOT app-verified accounts).
- Click **Read Aloud** (`SpeechSynthesis` + `gTTS` fallback).

### 2:30 – 3:00 | Impact Dashboard & Student Corner (Presenter A)
- Open Tab 8 (**Recyclers & Impact**) → show **Ahmedabad directory**, **Vandemataram coverage gap** Google Maps link, **other-city finder**, **Impact Totals (approximate)**, and **College / Hostel Leaderboard**.
