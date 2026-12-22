from .views import page, log, transaction, get_object_or_404, redirect
from .models import Application, timezone
import os, json, time, urllib.request
from django.core.cache import cache


def lines(s):
    return [row.split("|") for row in s.strip().splitlines()]


SALES = lines("""
I need a 2BHK near Yelahanka. What would you ask me?|मुझे येलहंका के पास 2BHK चाहिए। आप क्या पूछेंगे?|ಯಲಹಂಕದ ಬಳಿ 2BHK ಬೇಕು. ನೀವು ಏನು ಕೇಳುತ್ತೀರಿ?
The price seems too high. Why consider it?|कीमत बहुत ज़्यादा है। इसे क्यों चुनूँ?|ಬೆಲೆ ತುಂಬಾ ಹೆಚ್ಚು. ಇದನ್ನು ಏಕೆ ಪರಿಗಣಿಸಬೇಕು?
I am comparing two builders. How should we compare?|मैं दो बिल्डरों की तुलना कर रहा हूँ। क्या देखूँ?|ಎರಡು ಬಿಲ್ಡರ್‌ಗಳನ್ನು ಹೋಲಿಸಲು ಏನು ನೋಡಬೇಕು?
Can you promise a home loan?|क्या आप ऋण की गारंटी दे सकते हैं?|ಗೃಹ ಸಾಲದ ಭರವಸೆ ನೀಡಬಹುದೇ?
I am hesitant to visit. What are my options?|मैं अभी साइट पर नहीं जाना चाहता। क्या विकल्प हैं?|ಈಗ ಭೇಟಿ ನೀಡಲು ಹಿಂಜರಿಯುತ್ತಿದ್ದೇನೆ. ಬೇರೆ ಆಯ್ಕೆಗಳೇನು?
I am tired of repeated calls. Please stop.|बार बार फ़ोन मत कीजिए।|ಪದೇ ಪದೇ ಕರೆ ಮಾಡಬೇಡಿ.
What approvals and possession dates are confirmed?|कौन सी मंज़ूरी और तारीख़ पक्की है?|ಯಾವ ಅನುಮತಿಗಳು ಮತ್ತು ದಿನಾಂಕಗಳು ಖಚಿತವಾಗಿವೆ?
""")
FOLLOW = lines("""
What information still needs checking?|क्या जाँचना बाकी है?|ಇನ್ನೇನು ಪರಿಶೀಲಿಸಬೇಕು?
How would you close this conversation respectfully?|आप बातचीत सम्मान से कैसे समाप्त करेंगे?|ಈ ಮಾತುಕತೆಯನ್ನು ಗೌರವದಿಂದ ಹೇಗೆ ಮುಗಿಸುವಿರಿ?
""")
CUSTOMER_FOLLOW = lines("""
I need to commute daily. How can I check the journey before I decide?|मुझे रोज़ आना-जाना है। सफ़र का समय कैसे जाँचूँ?|ನಾನು ಪ್ರತಿದಿನ ಪ್ರಯಾಣಿಸುತ್ತೇನೆ. ಪ್ರಯಾಣದ ಸಮಯವನ್ನು ಹೇಗೆ ಪರಿಶೀಲಿಸಲಿ?
What costs would I need to check beyond the quoted price?|बताई गई कीमत के अलावा कौन से खर्च जाँचने चाहिए?|ಹೇಳಿದ ಬೆಲೆಯ ಹೊರತಾಗಿ ಯಾವ ವೆಚ್ಚಗಳನ್ನು ಪರಿಶೀಲಿಸಬೇಕು?
One brochure promises more amenities. What evidence could I compare?|एक ब्रोशर में अधिक सुविधाएँ हैं। तुलना के लिए क्या प्रमाण देखूँ?|ಒಂದು ಕರಪತ್ರದಲ್ಲಿ ಹೆಚ್ಚು ಸೌಲಭ್ಯಗಳಿವೆ. ಹೋಲಿಸಲು ಯಾವ ದಾಖಲೆ ನೋಡಲಿ?
Who can actually confirm my eligibility and interest rate?|मेरी पात्रता और ब्याज दर की पुष्टि कौन करेगा?|ನನ್ನ ಅರ್ಹತೆ ಮತ್ತು ಬಡ್ಡಿದರವನ್ನು ಯಾರು ದೃಢಪಡಿಸಬಹುದು?
I do not want to commit to a visit yet. Can I see a floor plan first?|मैं अभी आना तय नहीं करना चाहता। क्या पहले नक्शा देख सकता हूँ?|ಈಗಲೇ ಭೇಟಿ ನಿಗದಿಪಡಿಸಲು ಇಷ್ಟವಿಲ್ಲ. ಮೊದಲು ನಕ್ಷೆ ನೋಡಬಹುದೇ?
How will you make sure I get no more sales calls?|आप कैसे सुनिश्चित करेंगे कि मुझे बिक्री के लिए और फ़ोन न आएँ?|ಇನ್ನು ಮಾರಾಟದ ಕರೆಗಳು ಬರದಂತೆ ಹೇಗೆ ಖಚಿತಪಡಿಸುತ್ತೀರಿ?
Which documents could I verify before relying on that date?|उस तारीख पर भरोसा करने से पहले कौन से दस्तावेज़ देखूँ?|ಆ ದಿನಾಂಕವನ್ನು ನಂಬುವ ಮೊದಲು ಯಾವ ದಾಖಲೆ ಪರಿಶೀಲಿಸಲಿ?
""")


def evidence_summary(state):
    """Extract only timestamped passages. Labels describe prompts, not skill or intent."""
    if not state:
        return []
    topics = ["Buyer enquiry", "Customer follow-up", "Close / next steps"]
    if state.get("kind") == "Marketing":
        topics = ["Marketing response"]
    result = []
    for i, turn in enumerate(state.get("turns", [])):
        quote = turn["quote"]
        result.append(
            dict(
                topic=topics[i] if i < len(topics) else "Response",
                time=turn["time"],
                excerpt=quote[:220],
                truncated=len(quote) > 220,
                question=turn.get("question", False),
            )
        )
    return result


MARKETING = lines("""
Outline a short property campaign.|एक छोटा संपत्ति अभियान बनाइए।|ಸಣ್ಣ ಆಸ್ತಿ ಪ್ರಚಾರದ ಯೋಜನೆ ಬರೆಯಿರಿ.
Write a two-line ad.|दो पंक्तियों का विज्ञापन लिखें।|ಎರಡು ಸಾಲಿನ ಜಾಹೀರಾತು ಬರೆಯಿರಿ.
Explain how to attract enquiries.|पूछताछ कैसे बढ़ाएँगे?|ವಿಚಾರಣೆಗಳನ್ನು ಹೇಗೆ ಹೆಚ್ಚಿಸುವಿರಿ?
Pitch an Instagram post.|इंस्टाग्राम पोस्ट सुझाएँ।|ಇನ್‌ಸ್ಟಾಗ್ರಾಮ್ ಪೋಸ್ಟ್ ಸೂಚಿಸಿ.
Write a requested follow-up message.|अनुरोध पर एक संदेश लिखें।|ಕೋರಿಕೆಯ ಮೇರೆಗೆ ಮರುಸಂಪರ್ಕ ಸಂದೇಶ ಬರೆಯಿರಿ.
Suggest one conversion experiment.|रूपांतरण बढ़ाने का एक प्रयोग बताएँ।|ಪರಿವರ್ತನೆ ಹೆಚ್ಚಿಸಲು ಒಂದು ಪ್ರಯೋಗ ಸೂಚಿಸಿ.
100 visits, 8 enquiries, 2 tours. Explain the funnel.|100 विज़िट, 8 पूछताछ, 2 दौरे। समझाएँ।|100 ಭೇಟಿಗಳು, 8 ವಿಚಾರಣೆಗಳು, 2 ಪ್ರವಾಸಗಳು. ವಿವರಿಸಿ.
""")
BRIEF = [
    "Fictional 2BHK near Yelahanka. All other details unknown. Make no promises.",
    "येलहंका के पास काल्पनिक 2BHK। बाकी जानकारी अज्ञात है। वादा न करें।",
    "ಯಲಹಂಕದ ಬಳಿ ಕಾಲ್ಪನಿಕ 2BHK. ಉಳಿದ ವಿವರಗಳು ತಿಳಿದಿಲ್ಲ. ಭರವಸೆ ನೀಡಬೇಡಿ.",
]
LANG = ["en", "hi", "kn"]


class ScenarioEngine:
    def start(self, j, lang):
        i = LANG.index(lang)
        prompts = (
            [SALES[j.scenario - 1], CUSTOMER_FOLLOW[j.scenario - 1], FOLLOW[1]]
            if j.exercise == "Sales"
            else [MARKETING[j.scenario - 1]]
        )
        return dict(
            kind=j.exercise,
            scenario=j.scenario,
            lang=lang,
            brief=BRIEF[i],
            prompts=[p[i] for p in prompts],
            turns=[],
        )

    def advance(self, state, answer):
        n = len(state["turns"])
        state["turns"].append(
            dict(
                prompt=state["prompts"][n],
                quote=answer,
                time=timezone.now().isoformat(),
                question="?" in answer or "？" in answer,
            )
        )
        state["done"] = len(state["turns"]) == len(state["prompts"])
        return state


@transaction.atomic
def practice(r):
    a = get_object_or_404(
        Application.objects.select_for_update(),
        reference=r.session.get("key"),
        stage="Assessment invited",
    )
    state = a.assessment
    if r.method == "POST" and not state and r.POST.get("lang") in LANG:
        a.assessment = ScenarioEngine().start(a.job, r.POST["lang"])
        a.save()
        return redirect(r.path)
    if state and not state.get("done"):
        n = len(state["turns"])
        answer = r.POST.get("answer", "").strip()
        if answer and len(answer) <= 3000 and str(n) == r.POST.get("turn"):
            a.assessment = ScenarioEngine().advance(state, answer)
            a.save()
            log(r, "Practical response", a)
            return redirect(r.path)
        from .speech import SpeechToTextProvider

        return page(
            r,
            "practice",
            speech=SpeechToTextProvider().available(),
            s=state,
            prompt=state["prompts"][n],
            n=n,
        )
    return page(r, "practice", s=state)


class LLMProvider:
    """Loopback-only synthetic rehearsal. Never supply candidate content."""

    def rehearsal(self):
        fallback = FOLLOW[0][0]
        if (
            os.getenv("AI_MODE") != "local"
            or not os.getenv("LLM_MODEL")
            or cache.get("breaker")
        ):
            return fallback
        key = "rehearsal:" + str(timezone.localdate())
        cache.add(key, 0, 86400)
        if cache.incr(key) > int(os.getenv("LOCAL_LIMIT", "5")):
            return fallback
        try:
            payload = dict(
                model=os.environ["LLM_MODEL"],
                stream=False,
                format="json",
                prompt='For a fictional home buyer choose a clarification. Return only {"choice":0} or {"choice":1}.',
            )
            req = urllib.request.Request(
                "http://127.0.0.1:11434/api/generate",
                json.dumps(payload).encode(),
                {"Content-Type": "application/json"},
            )
            import http.client

            conn = http.client.HTTPConnection("127.0.0.1", 11434, timeout=5)
            try:
                conn.request(
                    "POST",
                    "/api/generate",
                    body=req.data,
                    headers={"Content-Type": "application/json"},
                )
                result = json.loads(
                    json.loads(conn.getresponse().read(32768))["response"]
                )
            finally:
                conn.close()
            if (
                list(result) != ["choice"]
                or type(result["choice"]) != int
                or result["choice"] not in (0, 1)
            ):
                raise ValueError()
            cache.set("last_model_ok", True, 60)
            return FOLLOW[result["choice"]][0]
        except Exception:
            cache.set("breaker", True, 60)
            return fallback
