"""Internationalization (English, Hindi, Gujarati) for Kabadiwala Connect.

All UI strings (tabs, headers, buttons, accessibility controls, and Buddy labels)
come from this module. User-written listing titles and descriptions are never
translated.

Translations in `hi` and `gu` are machine-assisted drafts and should be reviewed
by a native speaker before public release (see `NATIVE_REVIEW_NOTES`).
"""

from __future__ import annotations

LANGUAGES = [
    ("English", "en"),
    ("हिन्दी (Hindi)", "hi"),
    ("ગુજરાતી (Gujarati)", "gu"),
]

NATIVE_REVIEW_NOTES = [
    "All Hindi (`hi`) and Gujarati (`gu`) UI labels in `i18n.py`",
    "Top 10 Hindi (`hi`) and Gujarati (`gu`) FAQ answers in `data/help_faq.csv` (tagged `[needs native-speaker review]`)",
    "Buddy greeting and safety warning summaries when displayed in Hindi/Gujarati",
]

STRINGS: dict[str, dict[str, str]] = {
    "app_title": {
        "en": "Kabadiwala Connect",
        "hi": "कबाड़ीवाला कनेक्ट",
        "gu": "કબાડીવાળા કનેક્ટ",
    },
    "hero_subtitle": {
        "en": "SIH26229 • Traceable e-waste chain • Households, Students, Kabadiwalas & Recyclers",
        "hi": "SIH26229 • पारदर्शी ई-वेस्ट चेन • परिवार, छात्र, कबाड़ीवाला और रीसाइकलर",
        "gu": "SIH26229 • પારદર્શી ઈ-વેસ્ટ ચેઇન • પરિવાર, વિદ્યાર્થીઓ, કબાડીવાળા અને રીસાઇકલર",
    },
    "language_label": {
        "en": "Language / भाषा / ભાષા",
        "hi": "भाषा / Language",
        "gu": "ભાષા / Language",
    },
    "high_contrast": {
        "en": "High Contrast",
        "hi": "हाई कॉन्ट्रास्ट",
        "gu": "હાઈ કોન્ટ્રાસ્ટ",
    },
    "large_text": {
        "en": "Large Text",
        "hi": "बड़ा टेक्स्ट",
        "gu": "મોટા અક્ષરો",
    },
    "tab_account": {
        "en": "1. Account & Alerts",
        "hi": "1. अकाउंट और अलर्ट",
        "gu": "1. એકાઉન્ટ અને એલર્ટ",
    },
    "tab_sell": {
        "en": "2. Sell / Give E-Waste",
        "hi": "2. बेचें / ई-वेस्ट दें",
        "gu": "2. વેચો / ઈ-વેસ્ટ આપો",
    },
    "tab_buy": {
        "en": "3. Buy / Browse",
        "hi": "3. खरीदें / ब्राउज़ करें",
        "gu": "3. ખરીદો / બ્રાઉઝ કરો",
    },
    "tab_student": {
        "en": "4. Student Corner",
        "hi": "4. स्टूडेंट कॉर्नर",
        "gu": "4. સ્ટુડન્ટ કોર્નર",
    },
    "tab_jobs": {
        "en": "5. Collector & Drop-off",
        "hi": "5. कलेक्टर और ड्रॉप-ऑफ",
        "gu": "5. કલેક્ટર અને ડ્રોપ-ઓફ",
    },
    "tab_buddy": {
        "en": "6. Ask Buddy (AI)",
        "hi": "6. Buddy से पूछें (AI)",
        "gu": "6. Buddy ને પૂછો (AI)",
    },
    "tab_scan": {
        "en": "7. Scan QR / Certs",
        "hi": "7. QR स्कैन / प्रमाणपत्र",
        "gu": "7. QR સ્કેન / પ્રમાણપત્ર",
    },
    "tab_finder": {
        "en": "8. Recyclers & Impact",
        "hi": "8. रीसाइकलर और प्रभाव",
        "gu": "8. રીસાઇકલર અને અસર",
    },
    "tab_admin": {
        "en": "9. Admin & How It Works",
        "hi": "9. एडमिन और जानकारी",
        "gu": "9. એડમિન અને માહિતી",
    },
    "fab_sell": {
        "en": "Sell / Give",
        "hi": "बेचें / दें",
        "gu": "વેચો / આપો",
    },
    "fab_buy": {
        "en": "Buy / Find",
        "hi": "खरीदें / खोजें",
        "gu": "ખરીદો / શોધો",
    },
    "fab_buddy": {
        "en": "Ask Buddy",
        "hi": "Buddy से पूछें",
        "gu": "Buddy ને પૂછો",
    },
    "read_aloud": {
        "en": "Read Aloud",
        "hi": "सुनें (Read Aloud)",
        "gu": "સાંભળો (Read Aloud)",
    },
    "greenest_banner": {
        "en": "Recycling is the greenest choice for damaged or end-of-life electronics (all other options remain available).",
        "hi": "खराब या पुराने इलेक्ट्रॉनिक्स के लिए रीसाइकलिंग सबसे हरित विकल्प है (अन्य विकल्प भी उपलब्ध हैं)।",
        "gu": "ખરાબ કે જૂના ઈલેક્ટ્રોનિક્સ માટે રીસાઇકલિંગ સૌથી હરિત વિકલ્પ છે (બાકીના વિકલ્પો પણ ઉપલબ્ધ છે).",
    },
    "buddy_intro": {
        "en": "Hi! I'm Kabadiwala Connect Buddy. Ask me about OTPs, QR labels, statuses, or where to sell/donate/recycle/scrap any item.",
        "hi": "नमस्ते! मैं कबाड़ीवाला कनेक्ट Buddy हूँ। OTP, QR लेबल, स्टेटस या सामान कहाँ दें — कुछ भी पूछें।",
        "gu": "નમસ્તે! હું કબાડીવાળા કનેક્ટ Buddy છું. OTP, QR લેબલ, સ્ટેટસ કે વસ્તુ ક્યાં આપવી — કંઈ પણ પૂછો.",
    },
    "send_otp": {
        "en": "Send OTP (Demo)",
        "hi": "OTP भेजें (डेमो)",
        "gu": "OTP મોકલો (ડેમો)",
    },
    "verify_login": {
        "en": "Verify & Log In",
        "hi": "सत्यापित करें और लॉग इन करें",
        "gu": "વેરિફાય કરો અને લોગ ઇન કરો",
    },
    "run_ai_check": {
        "en": "Run AI Check & Questions",
        "hi": "AI जांच और सवाल चलाएं",
        "gu": "AI ચેક અને પ્રશ્નો ચલાવો",
    },
    "confirm_register": {
        "en": "Confirm and Register Item",
        "hi": "पुष्टि करें और आइटम रजिस्टर करें",
        "gu": "કન્ફર્મ કરો અને વસ્તુ રજીસ્ટર કરો",
    },
    "create_ticket": {
        "en": "Create Support Ticket",
        "hi": "सपोर्ट टिकट बनाएं",
        "gu": "સપોર્ટ ટિકિટ બનાવો",
    },
}


def t(key: str, lang: str = "en") -> str:
    """Lookup translated UI string with clean English fallback."""
    entry = STRINGS.get(key)
    if not entry:
        return key
    return entry.get(lang) or entry.get("en") or key
