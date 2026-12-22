# RESEARCH

Reviewed 2026-12-22. Source triage only. Unconfirmed commercial rights, support windows, current quotas, training, retention and account-specific terms remain unverified and block activation. Local libraries run on host resources, have no service quota and require local storage controls. Hosted options can incur charges. None enabled.

- https://github.com/ollama/ollama — MIT local runner, enforce offline and preinstall weights
- https://huggingface.co/Qwen/Qwen2.5-7B-Instruct — Apache 2.0 candidate, 7B quantized GPU trial subject to context headroom and Kannada tests
- https://console.groq.com/docs/rate-limits — Organisation and model quotas, no automatic retries
- https://ai.google.dev/gemini-api/docs/pricing — Free tier data use differs from paid, exclude applicant data
- https://github.com/ggml-org/llama.cpp — MIT CPU and GPU alternative, benchmark quantization
- https://github.com/SYSTRAN/faster-whisper — MIT CTranslate2, CPU int8 possible, CUDA dependencies vary
- https://github.com/openai/whisper — MIT multilingual weights, accents and silence require human transcript correction
- https://github.com/ggml-org/whisper.cpp — MIT edge CPU option
- https://huggingface.co/ai4bharat/indic-conformer-600m-multilingual — Indic ASR candidate, review gated access and custom code
- https://developer.mozilla.org/en-US/docs/Web/API/SpeechSynthesisVoice/localService — Device voice availability varies, require localService
- https://github.com/OHF-Voice/piper1-gpl — GPL engine, review each voice separately
- https://huggingface.co/ai4bharat/indic-parler-tts — Indic TTS candidate, check voice rights and resource demand
- https://nextjs.org/docs — MIT React server adds Node build
- https://fastapi.tiangolo.com — MIT API framework requires additional identity and admin stack
- https://www.postgresql.org/docs/current/ — Permissive relational production target, row locks for queues
- https://supabase.com/pricing — Hosted quotas, processor review needed
- https://docs.docker.com/compose/ — Local orchestration, check Desktop commercial terms
- https://render.com/docs/free — Free compute can sleep, avoid ephemeral file persistence
- https://docs.djangoproject.com/en/5.2/ — BSD Python framework includes auth, forms, ORM, migrations and CSRF
- https://business.whatsapp.com/products/platform-pricing — Variable pricing, opt-in and template checks needed
- https://wa.me — Manual outbound link only
- https://support.google.com/analytics/answer/10917952 — Use campaign parameters locally without analytics scripts
- https://segno.readthedocs.io/en/latest/ — Local QR creation
- https://www.workindia.in/employer/ — Employer route unavailable, see separate evidence
- https://apna.co/terms-and-conditions — Consultant terms do not establish employer rights

Keep static text and manual verification as fallback for language, provider and document failures. Use synchronous bounded work initially. Before long-running jobs, adopt DB leases and idempotent retries.
