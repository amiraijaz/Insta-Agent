# 📸 Insta-Agent — AI Crew for Instagram Content Strategy

> Four specialized AI agents that research your niche, plan a content calendar, art-direct the visuals, and write every caption — in a single run. Drive it from a polished web UI or the command line.

Built with [CrewAI](https://crewai.com), [FastAPI](https://fastapi.tiangolo.com), and your LLM of choice.

---

## ✨ What it does

You give it two things — **who you are** (account description) and **what to focus on this week** (a topic) — and a crew of agents collaborates to produce a complete, ready-to-use weekly content plan:

| Agent | Role | Output |
|-------|------|--------|
| 🔍 **Market Researcher** | Searches the live web & Instagram for trends, hashtags, and competitor activity | A research brief |
| 🗓️ **Content Strategist** | Turns research into a themed content calendar | A 3-day calendar (Mon–Wed) with keywords & hashtags |
| 🎨 **Visual Creator** | Art-directs each post | Detailed image-generation prompts |
| ✍️ **Copywriter** | Writes on-brand, SEO-aware captions | Captions with CTAs & hashtags |
| 📋 **Strategist (report)** | Compiles everything | A single polished strategy report |

The agents run as a **sequential pipeline** — each one builds on the previous agent's output.

```
 description + topic
        │
        ▼
 🔍 Research ──▶ 🗓️ Strategy ──▶ 🎨 Visuals ──▶ ✍️ Copy ──▶ 📋 Final Report
```

## 🖥️ The web app

A single-page interface (no build step) that runs the crew from your browser:

- **Live progress** — watch each stage complete in real time via per-task callbacks
- **Progressive reveal** — results stream in as each agent finishes
- **Formatted output** — every stage rendered as clean Markdown
- **One-click download** — export the full strategy as a `.md` file

```bash
poetry run instagram-web
# then open http://127.0.0.1:8000
```

> **Heads-up:** the web app is a *local* application — it needs the Python backend running to drive the agents. The link to view it is `http://127.0.0.1:8000` on the machine where you start it (there is no hosted public URL by default; see [Deploying](#-deploying-optional)).

## 🚀 Quick start

**Requirements:** Python `>=3.10,<=3.13` and [Poetry](https://python-poetry.org/).

```bash
# 1. Clone
git clone https://github.com/amiraijaz/Insta-Agent.git
cd Insta-Agent

# 2. Install dependencies
poetry install

# 3. Configure your keys
cp .env.example .env
#   then edit .env and add your OPENAI_API_KEY and SERPER_API_KEY

# 4a. Run the web app …
poetry run instagram-web        # http://127.0.0.1:8000

# 4b. … or the CLI
poetry run instagram            # prompts for description + topic
```

## 🔑 Configuration

Copy [.env.example](.env.example) to `.env` and fill in:

| Variable | Required | Notes |
|----------|----------|-------|
| `OPENAI_API_KEY` | ✅ | Used by CrewAI's LLM calls |
| `SERPER_API_KEY` | ✅ | Powers the web/Instagram search tools — get one free at [serper.dev](https://serper.dev) |
| `OPENAI_MODEL_NAME` | ⛅ | Defaults to `gpt-4`; **`gpt-4o-mini` is recommended** (higher rate limits, lower cost) |
| `LANGCHAIN_API_KEY` | ⬜ | Optional [LangSmith](https://smith.langchain.com) tracing |

### Using a local model (Ollama)

CrewAI reads `OPENAI_MODEL_NAME` / `OPENAI_API_BASE`. To run against a local
[Ollama](https://ollama.com) server, point those at it:

```env
OPENAI_API_BASE=http://localhost:11434/v1
OPENAI_MODEL_NAME=llama3.1
OPENAI_API_KEY=ollama   # any non-empty placeholder
```

## 🧩 Project structure

```
Insta-Agent/
├── src/instagram/
│   ├── config/
│   │   ├── agents.yaml        # agent roles, goals & backstories
│   │   └── tasks.yaml         # task descriptions & expected outputs
│   ├── tools/
│   │   └── search.py          # Serper web/Instagram search + page reader
│   ├── web/
│   │   ├── app.py             # FastAPI backend + background job runner
│   │   └── static/index.html  # single-page UI
│   ├── crew.py                # crew, agents & task wiring
│   └── main.py                # CLI entry point
├── knowledge/                 # crew knowledge sources
├── examples/                  # sample generated outputs
├── tests/                     # smoke tests (no live API calls)
├── .env.example
└── pyproject.toml
```

## 📄 Example output

See real generated strategies in [examples/](examples/):
- [sample_market_research.md](examples/sample_market_research.md)
- [sample_final_content_strategy.md](examples/sample_final_content_strategy.md)

## 🧪 Tests

```bash
poetry run pytest          # or: PYTHONPATH=src python -m pytest
```

The suite is fast and safe — the one full-lifecycle test monkeypatches the crew
runner so it never makes billable API calls.

## ☁️ Deploying

This is a **full-stack app**: the FastAPI backend serves both the API *and* the
frontend (HTML/JS/video). The agents run for minutes in a background thread with
an in-memory job store, so the backend needs a **persistent server** — it can't
run on serverless functions.

### Render (recommended — runs the whole app)

The repo includes [render.yaml](render.yaml), so deployment is one click:

1. Push this repo to GitHub (already done).
2. In Render: **New + → Blueprint**, connect the repo — it reads `render.yaml`.
3. Set the secrets it asks for: **`OPENAI_API_KEY`** and **`SERPER_API_KEY`**.
4. Deploy. Your app will be live at `https://<your-app>.onrender.com`.

> The blueprint pins `OPENAI_MODEL_NAME=gpt-4o-mini` and starts the app with
> `uvicorn instagram.web.app:app --app-dir src --host 0.0.0.0 --port $PORT`.

### Vercel (optional — static frontend only)

Vercel **cannot** run the Python backend (serverless timeouts are far shorter
than a crew run). What it *can* do is host the static UI and proxy API calls to
your Render backend. The included [vercel.json](vercel.json) does exactly that:

1. Deploy the backend to **Render first** and copy its URL.
2. In [vercel.json](vercel.json), replace `YOUR-RENDER-APP.onrender.com` with
   your Render hostname (this proxies `/api/*` there — no CORS needed).
3. Import the repo into Vercel and deploy. The UI (and video) load from Vercel's
   edge; every agent call is transparently forwarded to Render.

If instead you point the frontend **directly** at the backend (no proxy), set
`ALLOWED_ORIGINS=https://your-app.vercel.app` on Render to permit CORS.

> ⚠️ Because the agents call paid APIs, put the app behind authentication (or at
> least don't share the URL widely) when exposing it publicly.

## 🛠️ Customizing

- Edit [agents.yaml](src/instagram/config/agents.yaml) to change agent roles, goals, and backstories
- Edit [tasks.yaml](src/instagram/config/tasks.yaml) to change what each task produces
- Edit [crew.py](src/instagram/crew.py) to add tools, agents, or change the process
- Edit [search.py](src/instagram/tools/search.py) to adjust the search behavior

## 📚 Built with

[CrewAI](https://docs.crewai.com) · [FastAPI](https://fastapi.tiangolo.com) · [LangChain](https://python.langchain.com) · [Serper](https://serper.dev) · [Poetry](https://python-poetry.org)
