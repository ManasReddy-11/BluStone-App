from .models import *

LABELS = {
    "hi": [
        "नाम",
        "ईमेल",
        "फ़ोन",
        "अनुभव",
        "कौशल",
        "इलाका (वैकल्पिक)",
        "क्या आप कार्यालय आ सकते हैं?",
        "भाषाएँ",
        "नोटिस अवधि",
        "वेतन अपेक्षा",
        "साक्षात्कार के लिए उपलब्धता",
        "भविष्य के अवसरों के लिए मेरे विवरण रखें (वैकल्पिक)",
        "मैं सूचना v1 के अनुसार इस भर्ती के लिए डेटा के उपयोग से सहमत हूँ।",
        "बायोडाटा (वैकल्पिक) · PDF / DOCX 2 MB",
        "हाँ",
        "चर्चा करें",
        "नहीं",
    ],
    "kn": [
        "ಹೆಸರು",
        "ಇಮೇಲ್",
        "ಫೋನ್",
        "ಅನುಭವ",
        "ಕೌಶಲ್ಯಗಳು",
        "ಪ್ರದೇಶ (ಐಚ್ಛಿಕ)",
        "ಕಚೇರಿಗೆ ಬರಬಹುದೇ?",
        "ಭಾಷೆಗಳು",
        "ನೋಟಿಸ್ ಅವಧಿ",
        "ಸಂಬಳದ ನಿರೀಕ್ಷೆ",
        "ಸಂದರ್ಶನಕ್ಕೆ ಲಭ್ಯತೆ",
        "ಮುಂದಿನ ಅವಕಾಶಗಳಿಗೆ ವಿವರಗಳನ್ನು ಉಳಿಸಿ (ಐಚ್ಛಿಕ)",
        "ಸೂಚನೆ v1 ಪ್ರಕಾರ ಈ ನೇಮಕಾತಿಗಾಗಿ ಮಾಹಿತಿಯ ಬಳಕೆಗೆ ಒಪ್ಪುತ್ತೇನೆ.",
        "ರೆಸ್ಯೂಮೆ (ಐಚ್ಛಿಕ) · PDF / DOCX 2 MB",
        "ಹೌದು",
        "ಚರ್ಚಿಸೋಣ",
        "ಇಲ್ಲ",
    ],
}


def localize(form, lang):
    if lang in LABELS:
        labels = LABELS[lang]
        for k, value in zip(
            "name email phone experience skills locality commute languages notice expectations availability pool consent document".split(),
            labels,
        ):
            form.fields[k].label = value
        form.fields["commute"].choices = list(
            zip(["", "Yes", "Discuss", "No"], ["—", *labels[-3:]])
        )
