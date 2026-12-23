# SymptomAI / SymptomCheck-Mini

Educational AI symptom checker + benchmark comparing 3 prompting "arms" (base, structured, dynamic) for differential diagnosis (DDx). Not a medical device.

## Layout (all code lives in `symptomcheck-mini/`)
- `backend/` — FastAPI API (Python 3.10+)
  - `main.py` — endpoints: `GET /health`, `POST /chat` (main, stateless: client sends full history), `GET /api/results`, `GET /api/cases`; legacy `POST /api/chat` + in-memory `sessions`
  - `llm_client.py` — Groq wrapper; mock mode when `GROQ_API_KEY` missing. Models via `GROQ_AGENT_MODEL` (default `openai/gpt-oss-120b`) / `GROQ_SCAFFOLD_MODEL` (`openai/gpt-oss-20b`)
  - `safety.py` — deterministic red-flag (emergency) detection on patient text; returned as `red_flags` by `/chat`
  - `storage.py` — anonymous consultation log to Supabase via PostgREST (httpx), run as a background task; no-op without `SUPABASE_URL`/`SUPABASE_SERVICE_ROLE_KEY`
  - `models.py` — Pydantic schemas (`DDxResult`, `PlainExplanation`, ...)
  - `agents/*_prompt.py` — system prompt per arm (`SYSTEM_PROMPT`) + legacy agent classes
- `web/` — static vanilla JS frontend (Vercel/Netlify). `build.mjs` writes `dist/config.js` from `BACKEND_URL` env and copies eval results
- `mobile/` — Expo / React Native (expo-router, TS). Backend URL from `EXPO_PUBLIC_BACKEND_URL`
- `frontend/app.py` — Streamlit demo (older UI)
- `supabase/migrations/` — SQL schema (table `consultations`, RLS on with no policies: only the backend's service-role key can read/write)
- `eval/` — benchmark: `run_eval.py`, `synthetic_cases.json` (18 cases), LLM auto-rater, `results/`
- `tests/`, `backend/tests/` — pytest (LLM mocked)
- Root: `render.yaml` (backend on Render), `.github/workflows/` (test.yml CI, eval.yml auto-commits results)

## Commands (run from `symptomcheck-mini/`)
- Install: `pip install -r requirements.txt` (dev: everything) / `requirements-backend.txt` (API runtime only)
- Backend: `uvicorn backend.main:app --reload --port 8000`
- Docker: `docker build -t symptomcheck-backend .` then `docker run -d --env-file .env -p 127.0.0.1:8000:8000 symptomcheck-backend` (behind nginx)
- Tests: `PYTHONPATH=. python -m pytest tests backend/tests -v` (root `conftest.py` sets `RATE_LIMIT_ENABLED=false`)
- Eval: `PYTHONPATH=. python eval/run_eval.py` (needs `GROQ_API_KEY`)
- Web UI: assistant text is rendered with the safe mini-markdown renderer in `app.js` (DOM nodes only, never innerHTML); research controls (arm select) live in the collapsed "Research mode" panel
- Web: `cd web && BACKEND_URL=http://127.0.0.1:8000 npm run build` (serves `dist/`)
- Mobile: `cd mobile && npm install && npx expo start`
- Streamlit: `streamlit run frontend/app.py`

## Conventions
- `/chat` response contract `{message, complete, ddx_result, explanation, red_flags}` is shared by web + mobile; change all clients together. Requests carry an optional client-generated `consultation_id` (UUID, new per consultation) and `client`
- Don't edit arm prompts casually — they define the benchmark; patient-friendly rewriting happens separately in `explain_in_plain_language`
- Backend env: `GROQ_API_KEY`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `ALLOWED_ORIGINS` (CORS, comma-separated), `MAX_MESSAGE_CHARS`, `MAX_MESSAGES`, `MAX_PATIENT_TURNS` (forces final DDx)
- `LLMClient.generate` raises `LLMError` on provider failure; `/chat` maps it to HTTP 502
- Secrets only via env (`.env` locally, see `.env.example`); never commit keys
- Eval: results are cached per agent model in `completed_runs.json`; `results.csv` is rebuilt from it and the README table between `<!-- RESULTS:START/END -->` is auto-written. Mock runs go to git-ignored `eval/results/mock/`. Auto-rater scores only exact name matches itself; everything else goes to the LLM judge (never add word-overlap matching)
- Storage is anonymous: never store IPs or identity, and never log patient text (PostgREST error `details` echo rows)
- Always keep the "educational demo, not medical advice" disclaimers
