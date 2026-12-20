"""
Multilingual Language Detection & Response Formatting Service.
Supports Telugu (te), English (en), Hindi (hi), Tamil (ta), and Kannada (kn),
including Telugu-English / Hinglish code-switching while keeping amounts, IDs,
dates, and reference numbers STRICTLY unchanged.
"""

from __future__ import annotations

import re

SUPPORTED_LANGUAGES = [
    {"code": "te", "name": "Telugu", "native_name": "తెలుగు", "script_support": True, "code_switch_support": True},
    {"code": "en", "name": "English", "native_name": "English", "script_support": True, "code_switch_support": True},
    {"code": "hi", "name": "Hindi", "native_name": "हिन्दी", "script_support": True, "code_switch_support": True},
    {"code": "ta", "name": "Tamil", "native_name": "தமிழ்", "script_support": True, "code_switch_support": True},
    {"code": "kn", "name": "Kannada", "native_name": "ಕನ್ನಡ", "script_support": True, "code_switch_support": True},
]

_TELUGU_LATIN_MARKERS = {
    "naa", "na", "nenu", "entha", "emaina", "undha", "undhi", "ayyindi", "ayyindhi",
    "cheyyaledhu", "cheyyali", "endhuku", "enni", "jarigayi", "ee", "ela", "gurinchi",
    "chesanu", "kharchu", "dabbu", "eppudu",
}
_HINDI_LATIN_MARKERS = {
    "mera", "mere", "kitna", "hua", "hui", "hai", "kya", "nahi", "maine", "kaise", "kyun", "paise", "aaj",
}


def detect_language(text: str, preferred: str = "te") -> str:
    if not text:
        return preferred
    # Unicode script ranges
    if re.search(r"[\u0C00-\u0C7F]", text):
        return "te"
    if re.search(r"[\u0900-\u097F]", text):
        return "hi"
    if re.search(r"[\u0B80-\u0BFF]", text):
        return "ta"
    if re.search(r"[\u0C80-\u0CFF]", text):
        return "kn"
    tokens = set(re.findall(r"[a-z]+", text.lower()))
    if tokens & _TELUGU_LATIN_MARKERS:
        return "te"
    if tokens & _HINDI_LATIN_MARKERS:
        return "hi"
    return preferred if preferred in {"te", "en", "hi", "ta", "kn"} else "en"


def preserve_and_localize(key: str, lang: str, **kwargs) -> str:
    """Grounded, template-exact response composer (never alters amounts, dates, or IDs)."""
    templates: dict[str, dict[str, str]] = {
        "suspicious_found": {
            "te": "Mee account lo {count} transaction(s) review kosam flag ayyayi. Mukhyanga {txn_id} — ₹{amount} ({status}) transaction unusual ga kanipinchindhi. Kaaranalu: {reasons}. Idhi confirmed fraud kaadhu — mee official bank app lo verify cheyyandi.",
            "hi": "Aapke account me {count} transaction(s) review ke liye flag hue hain. Mukhya: {txn_id} — ₹{amount} ({status}). Kaaran: {reasons}. Yeh confirmed fraud nahi hai — apne official bank app me verify karein.",
            "ta": "உங்கள் கணக்கில் {count} பரிவர்த்தனை(கள்) ஆய்வுக்கு குறிக்கப்பட்டுள்ளன. முக்கியம்: {txn_id} — ₹{amount} ({status}). காரணங்கள்: {reasons}. இது உறுதிப்படுத்தப்பட்ட மோசடி அல்ல; உங்கள் வங்கி செயலியில் சரிபார்க்கவும்.",
            "kn": "ನಿಮ್ಮ ಖಾತೆಯಲ್ಲಿ {count} ವಹಿವಾಟು(ಗಳು) ಪರಿಶೀಲನೆಗೆ ಗುರುತಿಸಲಾಗಿದೆ. ಮುಖ್ಯ: {txn_id} — ₹{amount} ({status}). ಕಾರಣಗಳು: {reasons}. ಇದು ದೃಢೀಕೃತ ವಂಚನೆಯಲ್ಲ; ನಿಮ್ಮ ಅಧಿಕೃತ ಬ್ಯಾಂಕ್ ಅಪ್ಲಿಕೇಶನ್‌ನಲ್ಲಿ ಪರಿಶೀಲಿಸಿ.",
            "en": "I found {count} transaction(s) flagged for review. Most urgent: {txn_id} for ₹{amount} ({status}). Reasons: {reasons}. This is an anomaly alert, not confirmed fraud — please verify in your official banking app.",
        },
        "suspicious_none": {
            "te": "Mee available records lo open suspicious transactions emi levu. Idhi recorded data varake — official bank app kuda apudappudu check cheyyandi.",
            "hi": "Aapke available records me abhi koi open suspicious transaction nahi hai.",
            "ta": "உங்கள் தற்போதைய பதிவுகளில் சந்தேகத்திற்குரிய பரிவர்த்தனைகள் எதுவும் இல்லை.",
            "kn": "ನಿಮ್ಮ ಲಭ್ಯವಿರುವ ದಾಖಲೆಗಳಲ್ಲಿ ಯಾವುದೇ ಸಂಶಯಾಸ್ಪದ ವಹಿವಾಟುಗಳಿಲ್ಲ.",
            "en": "No open suspicious transactions were found in your available records. Always verify directly with your official banking app if unsure.",
        },
        "income_summary": {
            "te": "{period_label} meeku ₹{income} credit ayyindhi (total {count} transactions; expenses ₹{expense}). Net recorded activity: ₹{net}. (Note: Idhi bank balance kaadhu, recorded transactions mathrame.)",
            "hi": "{period_label} aapko ₹{income} prapt hue ({count} transactions; kharch ₹{expense}). Net recorded activity: ₹{net}. (Yeh bank balance nahi hai.)",
            "ta": "{period_label} உங்களுக்கு ₹{income} வரவு வைக்கப்பட்டுள்ளது ({count} பரிவர்த்தனைகள்; செலவு ₹{expense}).",
            "kn": "{period_label} ನಿಮಗೆ ₹{income} ಜಮೆಯಾಗಿದೆ ({count} ವಹಿವಾಟುಗಳು; ವೆಚ್ಚ ₹{expense}).",
            "en": "For {period_label}, you received ₹{income} and recorded expenses of ₹{expense} across {count} transactions (net recorded activity: ₹{net}). Note: This reflects available records, not your live bank balance.",
        },
        "expense_summary": {
            "te": "{period_label} mee recorded kharchu (expenses) ₹{expense}. Income ₹{income}, total {count} transactions.",
            "hi": "{period_label} aapka darj kharch ₹{expense} hai. Aamdani ₹{income}, kul {count} transactions.",
            "ta": "{period_label} உங்கள் பதிவுசெய்யப்பட்ட செலவு ₹{expense}. வருமானம் ₹{income} ({count} பரிவர்த்தனைகள்).",
            "kn": "{period_label} ನಿಮ್ಮ ದಾಖಲಿತ ವೆಚ್ಚ ₹{expense}. ಆದಾಯ ₹{income} ({count} ವಹಿವಾಟುಗಳು).",
            "en": "For {period_label}, your recorded expenses totaled ₹{expense} (income: ₹{income}, {count} transactions). This reflects recorded history only.",
        },
        "velocity_summary": {
            "te": "Mee available records prakaram last 1 hour lo {count} transaction(s) jarigayi. Latest: {latest_info}.",
            "hi": "Aapke records ke anusaar last 1 hour me {count} transaction(s) hue hain. Latest: {latest_info}.",
            "ta": "உங்கள் பதிவுகளின்படி கடந்த 1 மணி நேரத்தில் {count} பரிவர்த்தனை(கள்) நடந்துள்ளன. சமீபத்தியது: {latest_info}.",
            "kn": "ನಿಮ್ಮ ದಾಖಲೆಗಳ ಪ್ರಕಾರ ಕಳೆದ 1 ಗಂಟೆಯಲ್ಲಿ {count} ವಹಿವಾಟು(ಗಳು) ನಡೆದಿವೆ. ಇತ್ತೀಚಿನದು: {latest_info}.",
            "en": "Based on your available records, {count} transaction(s) occurred in the last 1 hour (relative to latest recorded time). Latest: {latest_info}.",
        },
        "txn_explain": {
            "te": "Transaction {txn_id} (₹{amount}, status: {status}, source: {verification}) score {score}/100 ({level}). Kaaranalu: {reasons}. Salaha: {action}",
            "hi": "Transaction {txn_id} (₹{amount}, status: {status}, source: {verification}) score {score}/100 ({level}). Kaaran: {reasons}. Salah: {action}",
            "ta": "பரிவர்த்தனை {txn_id} (₹{amount}, நிலை: {status}, மூலம்: {verification}) மதிப்பெண் {score}/100 ({level}). காரணங்கள்: {reasons}. பரிந்துரை: {action}",
            "kn": "ವಹಿವಾಟು {txn_id} (₹{amount}, ಸ್ಥಿತಿ: {status}, ಮೂಲ: {verification}) ಅಂಕ {score}/100 ({level}). ಕಾರಣಗಳು: {reasons}. ಸಲಹೆ: {action}",
            "en": "Transaction {txn_id} (₹{amount}, status: {status}, verification: {verification}) has risk score {score}/100 ({level} — not a fraud probability). Reasons: {reasons}. Recommended action: {action}",
        },
        "txn_not_found": {
            "te": "Mee available records lo aa transaction details kanipinchaledhu. Dayachesi transaction ID leda amount confirm cheyyandi — nenu data invent cheyyanu.",
            "hi": "Aapke available records me woh transaction nahi mila. Kripya transaction ID ya amount verify karein.",
            "ta": "உங்கள் பதிவுகளில் அந்தப் பரிவர்த்தனை கிடைக்கவில்லை. பரிவர்த்தனை எண் அல்லது தொகையை சரிபார்க்கவும்.",
            "kn": "ನಿಮ್ಮ ದಾಖಲೆಗಳಲ್ಲಿ ಆ ವಹಿವಾಟು ಕಂಡುಬಂದಿಲ್ಲ. ದಯವಿಟ್ಟು ವಹಿವಾಟು ಸಂಖ್ಯೆ ಅಥವಾ ಮೊತ್ತವನ್ನು ದೃಢೀಕರಿಸಿ.",
            "en": "I could not find a matching transaction in your available records. Please verify the transaction ID or amount — I will not invent transaction details.",
        },
        "pending_summary": {
            "te": "Meeku {count} pending transaction(s) unnayi. Pending ante fraud kaadhu — settlement confirm ayyevaraku malli payment cheyyakandi. {details}",
            "hi": "Aapke {count} pending transaction(s) hain. Pending hona fraud nahi hai. {details}",
            "ta": "உங்களுக்கு {count} நிலுவையில் உள்ள பரிவர்த்தனை(கள்) உள்ளன. நிலுவை என்பது மோசடி அல்ல. {details}",
            "kn": "ನಿಮ್ಮಲ್ಲಿ {count} ಬಾಕಿ ಇರುವ ವಹಿವಾಟು(ಗಳು) ಇವೆ. ಬಾಕಿ ಇರುವುದು ವಂಚನೆಯಲ್ಲ. {details}",
            "en": "You have {count} pending transaction(s). Pending status alone is not fraud — wait for settlement confirmation before retrying. {details}",
        },
        "failed_summary": {
            "te": "Meeku {count} failed/reversed transaction(s) unnayi. Failed ante fraud kaadhu. Official bank statement check cheyyandi. {details}",
            "hi": "Aapke {count} failed/reversed transaction(s) hain. Failed hona fraud nahi hai. {details}",
            "ta": "உங்களுக்கு {count} தோல்வியடைந்த/திருப்பி அனுப்பப்பட்ட பரிவர்த்தனை(கள்) உள்ளன. {details}",
            "kn": "ನಿಮ್ಮಲ್ಲಿ {count} ವಿಫಲವಾದ/ಹಿಂತಿರುಗಿದ ವಹಿವಾಟು(ಗಳು) ಇವೆ. {details}",
            "en": "You have {count} failed/reversed transaction(s). Failed or reversed status is not fraud — check your official bank statement for reconciliation. {details}",
        },
        "grievance_guide": {
            "te": "Mee issue kosam saathi complaint draft ready chesthundhi (bank ki direct ga submit cheyyadhu). Next steps: {guidance} — Mee confirmation taruvatha Grievance Centre lo case draft create cheyyandi.",
            "hi": "Complaint draft taiyaar karne ke liye: {guidance} Paytm Saathi direct bank ko submit nahi karta — official channel se submit karein.",
            "ta": "புகார் வரைவு வழிகாட்டுதல்: {guidance} உங்கள் அதிகாரப்பூர்வ வங்கி செயலி வழியாக சமர்ப்பிக்கவும்.",
            "kn": "ದೂರು ಕರಡು ಮಾರ್ಗದರ್ಶನ: {guidance} ನಿಮ್ಮ ಅಧಿಕೃತ ಬ್ಯಾಂಕ್/PSP ಅಪ್ಲಿಕೇಶನ್ ಮೂಲಕ ಸಲ್ಲಿಸಿ.",
            "en": "{guidance} You can prepare a complaint draft in the Grievance Centre — Paytm Saathi does not submit complaints externally to banks or NPCI. (Source: {source}, {version})",
        },
        "unauthorized_guide": {
            "te": "Ee payment meeru cheyyaledhu ani anukunte: {guidance} {txn_line}",
            "hi": "Agar yeh payment aapne nahi kiya: {guidance} {txn_line}",
            "ta": "இந்தக் கட்டணத்தை நீங்கள் செய்யவில்லை என்றால்: {guidance} {txn_line}",
            "kn": "ಈ ಪಾವತಿಯನ್ನು ನೀವು ಮಾಡಿಲ್ಲದಿದ್ದರೆ: {guidance} {txn_line}",
            "en": "If you did not authorize this payment: {guidance} {txn_line}",
        },
    }
    block = templates.get(key, templates["suspicious_none"])
    tpl = block.get(lang, block["en"])
    return tpl.format(**kwargs)
