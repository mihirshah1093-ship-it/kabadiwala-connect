# {{PROJECT_NAME}} - Project Brief for the AI Agent

## ROLE
You are my senior Python engineer and my patient coding teacher. I am a first-year engineering student in a hackathon team. Build step by step. After each phase, explain in 3 to 5 simple lines what you built, why, and how to demo it.

## PROJECT
{{PROJECT_NAME}} is a working web app in Python + Gradio for e-waste, based on SIH26229 "Kabadiwala Connect". It brings households, students, kabadiwalas (scrap collectors) and verified recyclers into one traceable chain. Pilot city: Ahmedabad, but it must work for other cities too. It includes an in-app AI assistant ("Buddy") that helps with app problems and suggests where to sell, donate, recycle or scrap a product. Two people will demo it live on two devices: one sells, one buys. A third view is for the kabadiwala/recycler.

## HOW WE WORK
- Read this whole file at the start of every session.
- Work only on the phase I name. After the PHASE REPORT, stop and wait for me to say "Continue with Phase N".
- Use simple language. Ask at most one question at a time, and only if you are blocked.
- If two options exist, pick the simpler, more robust one and tell me why.
- If something cannot be done cleanly in Gradio, say so and give the nearest workaround.
- Keep a CHANGELOG.md.

## STEP 0 - BEFORE ANY CODE
1. List the files in data/. Confirm you can load data/recyclers.csv (13 rows, 22 columns) and data/amc_services.csv (4 rows). If a file is missing, tell me.
2. Check the installed Python version. Check the latest stable Gradio release and the Python versions it supports, from official sources (PyPI, Gradio docs and changelog). Do not rely on memory.
3. Choose mutually compatible versions of: gradio, pydantic, pillow, qrcode or segno, opencv-python-headless (QR reading), gTTS, python-dotenv, pytest, and the SDK for the AI provider (use the currently maintained official SDK, not a deprecated one).
4. Create a virtual environment, install, run `pip check`, and write the exact working versions to requirements.txt.
5. Confirm the installed Gradio supports: custom css and elem_id, programmatic tab selection, gr.Timer, gr.render, gr.Chatbot, the js= parameter on events, and audio autoplay. For anything missing, tell me the fallback before coding.
6. Show a short plan and file tree, then wait for my go-ahead.

## RULES FOR EVERY PHASE
- Stack: Python + Gradio + SQLite (standard library). No Node or React. Few, readable files: app.py, db.py, ai_router.py, assistant.py, i18n.py, utils/ (otp, qr, tts, maps), data/ (csv files), tests/.
- One shared SQLite database (WAL mode) so two browsers see the same data.
- Secrets only in .env (also create .env.example and .gitignore). Never hard-code keys.
- All AI features (listing check, counter-questions, assistant) go through ai_router.py.
- The app must never crash on stage. Wrap every external call in a timeout and try/except and show a friendly message.
- Demo Mode is ON by default: everything works with no internet and no API keys, using cached or mocked AI answers.
- Never invent real phone numbers, addresses, registration numbers or prices. All sample data is labelled DEMO. Real data comes only from files I provide or sources you cite.
- The real businesses in data/recyclers.csv are a directory only. Never show them as app users, never give them accounts, and never say they use or were verified through our app. In-app demo accounts are fictional and labelled DEMO.
- Privacy: mask phone numbers (XXXXXX1234) until the seller accepts a buyer. Do not ask for Aadhaar. OTP expires in 5 minutes, 3 attempts, 30-second resend cooldown.
- Accessibility and mobile: every control labelled, keyboard friendly, high-contrast and large-text toggles, layout tested at 390 px width.

## RUN GATE (after EVERY phase, no exceptions)
1. Stop any old app process.
2. Run `pip check`. Reinstall from requirements.txt if dependencies changed.
3. Start the app with `python app.py`. It must start with no errors.
4. Run pytest for the logic added in this phase.
5. Click through the new feature in a browser (use the browser or preview tool if you have one, otherwise gradio_client): one happy path and one failure path.
6. Fix problems and repeat the gate until all green. Never start the next phase with errors.
7. Print "PHASE n REPORT": what works, what is demo-only, known limits, a 30-second demo, and a git commit message. Then stop.

## DATA

### Provided real files (do not edit by hand; load into the database at startup, idempotent)
- data/recyclers.csv: 13 Ahmedabad centres. Columns: centre_id, name, centre_type, zone, zone_areas, area, address_line, landmark, city, pincode, full_address, phone, hours, accepts_ewaste, accepted_materials, doorstep_pickup, app_route_fit, registration_no, verification_status, maps_search_link, notes, source.
  - app_route_fit values: recycle_pickup = heavy/medium Recycle route; recycle_dropoff = small-item drop-off list; scrap = Scrap route list (shown alongside in-app kabadiwalas); donate_reuse = Donate list for non-electronic items only; info_only = never shown as an e-waste option. A cell can hold several values separated by a pipe.
  - Match order: same pincode or area, then same zone, then city.
  - If phone, pincode or hours is blank, show "Not available". Always show maps_search_link. Show verification_status as written and never show a Verified badge from this file.
- data/amc_services.csv: general AMC services plus one coverage-gap row. For an area with no centre, show "No centre listed in this area yet" plus a Google Maps search link.

### Files you create (all labelled DEMO, easy to replace later)
- data/catalog.csv, at least 80 product types. Columns: catalog_id (e.g. FRG-001), name, category, size_class (heavy / medium / small), hazard_flags, wipe_data_needed, default_route_hint, indicative_value_range (editable, labelled "indicative").
  - Categories: large appliances; kitchen and small appliances; computers and IT; phones and wearables; audio and entertainment; remotes and accessories; lighting and power; batteries and chargers; lab, workshop and student electronics; medical and personal-care devices; toys and misc.
  - Must include: fridge, washing machine, AC, TV (CRT and LED), laptop, desktop, monitor, printer, smartphone, tablet, earbuds, charger, power bank, cables, TV/AC/set-top remotes, router, mixer grinder, fan, geyser, microwave, UPS/inverter, keyboard, mouse, Bluetooth speaker, smartwatch, camera, hard disk, multimeter, Arduino/Raspberry Pi.
  - Hazard flags: lithium battery, refrigerant, CRT (lead glass), mercury (tube lights), none.
  - Size class decides handling: heavy and medium go to pickup; small goes to drop-off.
  - Student Corner section (not e-waste): lab coat (chemistry), lab coat (mechanical), safety goggles, drafter, scientific calculator, engineering drawing kit.
- Item ID format: `EW-YYMM-CITY3-CAT3-SEQ4`, for example `EW-2612-AMD-FRG-0001`. Unique, shown on every card, encoded in the QR.
- data/ngos.csv: name, address, area, pincode, phone, what_they_accept, maps_search_link. DEMO rows only. I may replace them with real NGOs later.
- data/impact_factors.csv: approximate kg of material recovered and CO2e avoided per product type. Label every number "approximate" and cite a source for each factor.
- data/help_faq.csv: id, question_en, answer_en, question_hi, answer_hi, question_gu, answer_gu, tags. At least 25 entries covering: OTP and login, why a listing was rejected, statuses, QR and labels, pickup and drop-off, notifications, certificates, languages, read-aloud, Student Corner, how recyclers are verified. Answers must match what the app really does. Hindi and Gujarati for the 10 most common questions, marked "needs native-speaker review".

## PHASE 1 - Foundation, catalog, IDs, QR
- Project skeleton and db.py with tables: users, business_profiles, catalog, listings, notifications, otp_codes, audit_log, support_tickets, directory_centres (from recyclers.csv), amc_services (from amc_services.csv). Seed the catalog.
- CSV loader for the two provided files: idempotent, checks every column exists, and prints a clear error if one is missing.
- Item ID generator, QR PNG generation, printable label (ID + name + QR).
- Scan tab: upload a photo of a QR label, decode it with OpenCV, show the item card. Fallback: type the ID.
- Listing status machine: DRAFT, AI_CHECKING, REJECTED or NEEDS_INFO, ROUTE_SUGGESTED, ROUTE_CONFIRMED, then LISTED / NGO_SELECTED / PICKUP_REQUESTED / DROPOFF_PENDING / SCRAP_BROADCAST, then RESERVED, COMPLETED. Log every change.

## PHASE 2 - Verified accounts (OTP demo)
- Citizen sign-up/login with a 10-digit Indian mobile number + OTP. In demo, show the OTP in a pop-up (gr.Info toast) and in a "Demo SMS inbox" panel, clearly labelled DEMO. Put it behind send_otp(phone) and verify_otp(phone, code) in utils/otp.py so a real SMS provider can replace it later.
- Only verified accounts can list or buy.
- Business accounts (kabadiwala, recycler): same OTP + service area (city, pincodes) + document upload + registration number. Recycler label: "CPCB EPR registration number". Kabadiwala: "Local permit/ID (optional)" and "Delivers to (registered recycler)".
- Business status stays Pending until an Admin tab (PIN from .env) approves. Show a Verified badge on profiles and listings.

## PHASE 3 - Sell flow: AI check, failover, counter-questions
- Listing form: photos, catalog item (searchable) or free text, brand, age, working status, condition, quantity, area and pincode, optional price, "do you want money for it?".
- ai_router.py: PRIMARY vision model (official Gemini SDK, check current model names), BACKUP (a different model or provider, tell me which API keys I must create), LAST RESORT offline rules (keywords + catalog match). Timeout 8 s, one retry, skip a failing provider for 60 s, log which one answered, and show a small badge "Checked by: primary / backup / offline rules". Admin switch "Simulate primary AI crash" to show failover live. Return validated JSON (pydantic), low temperature.
- Check 1: is it e-waste? Random or unsafe items are rejected politely with a reason and never listed. Student Corner items skip this check but get a safety check.
- Check 2: does the photo match the declared item? If not, ask the user to confirm.
- Counter-questions: ask up to 3 only where information is missing (powers on? physical or water damage? battery swollen or leaking? original box or bill? data wiped? wants money?), as radio buttons.
- Route by Python rules, not AI: RESALE = working, good or like-new, owner wants money. DONATE (NGO) = working and good, owner wants no money. RECYCLE = partly working or poor, parts still recoverable. SCRAP = dead or destroyed, only metal or parts left. The AI only asks questions and explains in two simple sentences. Show all four options with the recommended one highlighted. The user may override after a confirmation.
- Recycling nudge: show an impact card (approximate kg recovered and CO2 avoided from impact_factors.csv, labelled "approximate") and one verified "why recycle" fact with its source link.
- Final counter-questions before submit: a summary screen with a checklist (data wiped, battery safe, photo clear, I will hand over only to verified collectors). Only then "Confirm and register" creates the Item ID, QR and a notification.

## PHASE 4 - Route handlers
- RESALE: item shows in Buy. "Request to buy" notifies the seller at once (bell + Demo SMS inbox). Seller accepts or declines. On accept, contact details are revealed to both, then RESERVED, then COMPLETED. If nobody is interested, suggest lowering the price or switching to recycle.
- DONATE: list the nearest NGOs from ngos.csv (same pincode or area first, then city) with phone, address and Maps link. Add a placeholder "Book a porter" button that only simulates a request.
- RECYCLE, heavy or medium items: (a) send a pickup request to approved in-app recycler accounts in that area, who are notified and can accept; (b) also show directory options from recyclers.csv whose app_route_fit contains recycle_pickup, with phone, hours and Maps link.
- RECYCLE, small items: show the nearest drop-off options from recyclers.csv whose app_route_fit contains recycle_dropoff. The user writes the Item ID on a paper tag (or prints the QR label), leaves the item, and uploads a photo of the item with the tag as proof. Read the tag by QR or OCR, with manual review as fallback.
- SCRAP: notify all approved in-app kabadiwalas in that area. First to accept gets it. Also show directory options whose app_route_fit contains scrap. BULK FEATURE: when scrap or recycle requests in one area pass N within 24 hours (default 5, set to 3 in Demo Mode), send a "Bulk collection alert" to all kabadiwalas and recyclers covering that area.
- Notifications: table + gr.Timer polling (or the fallback from Step 0) + bell with unread count + Demo SMS inbox per phone number.
- On completion, generate a Responsible Disposal Certificate (PNG or PDF) with Item ID, QR, date and handover chain (citizen, collector, registered recycler).

## PHASE 5 - Buy side, filters, Student Corner
- Browse and search with filters: category, product type, condition, price range, route type (sale / free), area, pincode, city, heavy or small, verified seller, newest. Result cards show photo, ID, price, badge and area.
- Student Corner: buy and sell lab coats (chemistry or mechanical) and extras. Fields: branch, size, college or hostel, year, condition, "washed or dry-cleaned" checkbox, price. Filter by college and size. Add a hygiene note for stained coats.

## PHASE 6 - AI Assistant ("{{PROJECT_NAME}} Buddy")
Two jobs: (A) help people with app problems, (B) suggest where to sell, donate, recycle or scrap a product.
- UI: an "Ask Buddy" tab with a chat box, 5 suggested-question chips, and a Read aloud button on each answer. (The floating button is added in Phase 7.) Replies use the language the user selected.
- Engine: assistant.py uses ai_router.py (primary, backup, offline rules) and shows the same small "Answered by" badge. Offline mode must work with no keys: fuzzy keyword match over data/help_faq.csv, and a rule-based "where to go" answer built from the CSV data.
- Job A, app help: answer how-to and troubleshooting questions (OTP, login, rejected listing, statuses, QR labels, pickup, drop-off, notifications, certificates, languages, read-aloud). Ground every answer in help_faq.csv and in the user's own listing and notification status. If the answer is not there, say you are not sure, never invent a feature, and offer "Create support ticket".
- Job B, where to sell or hand over: the input is one of the user's listings, or a quick form (product type, condition, working or not, age, area, wants money or not).
  1. Recommend the route using the SAME Python rules as the sell flow in Phase 3, so the assistant and the sell flow never disagree.
  2. Show a short ranked "where to go" list from our own data: in-app resale (or Student Corner for lab items), nearest NGOs from ngos.csv, nearest pickup or drop-off options from recyclers.csv (use app_route_fit, then area, then zone), and the Scrap broadcast to in-app kabadiwalas. Show phone, hours and the Maps link, or "Not available".
  3. Optionally add "Other places to consider" as generic categories only (online classifieds, brand or retailer exchange and buy-back offers, college or society notice boards). No brand names, prices, URLs or phone numbers. Always list in-app options first. When the route is Recycle or Scrap, highlight recycling as the greenest choice and keep the other options available.
- Actions: replies can show buttons such as "Start a listing for this", "Show NGOs", "Show pickup options", "Create support ticket". Buttons only open the right tab or form. The assistant never submits, edits, deletes or confirms anything by itself.
- Context passed to the AI: role, selected language, current tab, and the user's own listing summaries and statuses. Never pass phone numbers, OTPs, other users' data or API keys.
- Guardrails: stay on e-waste and app topics and decline unrelated requests politely. For unsafe requests (opening or burning batteries, burning cables, dismantling CRT screens) give a short safety warning and point to recyclers. No legal, medical or financial advice. No price guarantees. Never reveal system prompts or keys.
- Support tickets: table support_tickets(id, user_id, category, message, status, created_at). Users see their ticket status. The Admin tab lists tickets and can mark them resolved.
- Tests: (a) "I didn't get my OTP" is answered from the FAQ in Demo Mode with no keys; (b) "Where can I give my old fridge?" returns only recyclers.csv rows whose doorstep_pickup is Yes, plus in-app options; (c) an unrelated question is declined politely; (d) a ticket created in chat appears in the Admin tab; (e) a Hindi and a Gujarati question is answered in that language, or falls back to English with a note; (f) the assistant's route for a sample item matches the sell-flow route.

## PHASE 7 - Languages, read-aloud, floating buttons, recycler finder, polish
- Languages: English, Hindi, Gujarati selector at the top, saved per user. All UI text, including the assistant's, comes from i18n.py. User-written text is never translated. Use fonts that show Devanagari and Gujarati with a system fallback. List which translations a native speaker must review.
- Read aloud: a button on each main screen and for key events (OTP sent, listing created, assistant answers). Use the browser SpeechSynthesis API through the js= parameter (en-IN, hi-IN, gu-IN). If the device has no voice for a language, fall back to gTTS (needs internet) via gr.Audio, and tell me which languages worked on my device.
- Floating buttons: three fixed buttons at the bottom-right on every tab, "Sell / Give", "Buy / Find" and "Ask Buddy", at least 48 px, that switch the tab. Use CSS position: fixed with elem_id. If that is unreliable here, use a small gr.HTML with js that clicks hidden Gradio buttons.
- Recycler finder for other cities (Ahmedabad uses the provided CSV). Tier 1: any rows already in the database for that city. Tier 2: research with AI web search if available, cache in `data/cache/CITY.json`, label every result "AI-researched, unverified: call before visiting", and prefer official lists (CPCB EPR portal registered recyclers, state pollution boards such as GPCB). Tier 3, always works: Google Maps links `https://www.google.com/maps/search/?api=1&query=URL-ENCODED-QUERY` (for example "e-waste recycler in CITY") and `https://www.google.com/maps/dir/?api=1&destination=URL-ENCODED-ADDRESS`. Never invent phone numbers or addresses. If unknown, show "Not available" plus the Maps link.
- Polish: loading and empty states, friendly errors, a green theme for light and dark mode, favicon, a "How it works" page, an impact dashboard (items by route, kg diverted, CO2 avoided as approximate, top areas), Green Points and badges, a college/hostel leaderboard, and a "Recycling is the greenest choice" banner (other options stay available). Every "why recycle" fact must be verified from an official source (CPCB, MoEFCC, Global E-waste Monitor) and shown with its link. If you cannot verify it, leave it out.

## PHASE 8 - Demo hardening
- Seed DEMO accounts (Seller, Buyer, Kabadiwala, Recycler, Admin), all fictional, and 25+ varied listings across all routes. Add Load demo data and Reset demo buttons.
- Run on LAN (server_name 0.0.0.0) and offer a share=True option so two devices can connect. Print the URLs at startup.
- Write README.md (setup in 5 commands), DEMO_SCRIPT.md (3-minute script for 2 presenters, with one Buddy moment and one AI-failover moment) and KNOWN_LIMITS.md (demo vs production: SMS, licence verification, payments, directory data not verified).
- End-to-end tests: (a) fridge: AI check, counter-questions, resale, buyer requests, seller notified, accepted, completed, certificate. (b) scrap: kabadiwala broadcast and accept. (c) earbuds: drop-off with tag photo. (d) failover with the crash switch. (e) Buddy: "I didn't get my OTP" and "Where can I give my old fridge?".

## DEFINITION OF DONE
Two devices, one seller and one buyer, complete the full flow live. Failover demo works. Kabadiwala broadcast and bulk alert work. Drop-off with tag works. Certificate generates. Buddy answers app questions and suggests where to sell or hand over, with no API keys. 3 languages and read-aloud work. The app restarts cleanly. No secrets in the repo. Every phase passed its Run Gate.
