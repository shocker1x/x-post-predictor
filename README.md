# X Post Predictor

Paste a draft X post with your follower count and get a 0–100 score, predicted likes/reposts/replies, a breakdown, and 3 scored rewrites. Works with Google Gemini (free tier, default) or the Claude API.

## Run
```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r backend/requirements.txt
copy .env.example .env          # then add your Gemini key (or set LLM_PROVIDER=claude + Anthropic key)
cd backend
uvicorn main:app --reload
```
Open http://localhost:8000

## How predictions work
Claude scores the post (hook, clarity, novelty, emotion, format, niche fit). The score maps to an engagement rate (~0.5% of followers at 50, doubling every +15 points), multiplied by follower count. It's a rough heuristic — later it can be replaced with a model trained on real post data.

## Config (.env)
- `LLM_PROVIDER` — one or a fallback list: `gemini`, `groq`, `claude` (e.g. `gemini,groq`)
- `GEMINI_API_KEY` / `GEMINI_MODEL`, `GROQ_API_KEY` / `GROQ_MODEL`, `ANTHROPIC_API_KEY` / `CLAUDE_MODEL`
- `RATE_LIMIT_PER_HOUR` — max predictions per visitor IP (default 20)

## Calibration
Log real results under a forecast; they're saved to `data/results.json` and used to tune future forecasts.
