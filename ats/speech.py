import os, io, importlib.util, threading
from pathlib import Path
from django.http import JsonResponse
from .views import log, get_object_or_404, HttpResponse
from .models import Application

lock = threading.Lock()


class SpeechToTextProvider:
    def available(self):
        return (
            os.getenv("AI_MODE") == "local"
            and (Path(os.getenv("WHISPER_DIR", "")) / "model.bin").is_file()
            and importlib.util.find_spec("faster_whisper") is not None
        )

    def transcribe(self, data, lang):
        import av, numpy as np
        from faster_whisper import WhisperModel

        samples = []
        with av.open(io.BytesIO(data), format="webm") as stream:
            res = av.AudioResampler(format="flt", layout="mono", rate=16000)
            for frame in stream.decode(audio=0):
                for part in res.resample(frame):
                    samples.append(part.to_ndarray().flatten())
                    if len(samples) > 3000 or sum(x.size for x in samples) > 480000:
                        raise ValueError()
        model = WhisperModel(
            os.environ["WHISPER_DIR"],
            device="cpu",
            compute_type="int8",
            local_files_only=True,
        )
        segments, _ = model.transcribe(
            np.concatenate(samples), language=lang, beam_size=1
        )
        return " ".join(s.text for s in segments)


def voice(r):
    if r.POST.get("scope") == "checkin":
        from .checkin import current
        from django.db import transaction

        with transaction.atomic():
            a, state, k = current(r)
            lang = state.get("lang") if k in ("availability", "notice") else None
    else:
        a = get_object_or_404(
            Application, reference=r.session.get("key"), stage="Assessment invited"
        )
        lang = a.assessment.get("lang") if not a.assessment.get("done") else None
    provider = SpeechToTextProvider()
    file = r.FILES.get("audio")
    if not (
        provider.available()
        and file
        and file.size < 1000000
        and file.content_type == "audio/webm"
        and r.POST.get("consent") == "yes"
        and lang
    ):
        return HttpResponse(status=400)
    if not lock.acquire(False):
        return HttpResponse(status=429)
    try:
        log(r, "Voice consent v1", a)
        return JsonResponse({"text": provider.transcribe(file.read(), lang)})
    except Exception:
        return HttpResponse(status=422)
    finally:
        lock.release()
