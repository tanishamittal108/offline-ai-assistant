# Offline Local AI Assistant

A fully offline AI assistant built on [Ollama](https://ollama.com), serving small open-weight language models (3B-7B parameters) entirely on local hardware -- no internet connection, no API keys, no per-token cost, at inference time.

**Models supported:** Llama 3.2 3B, Phi-4 Mini, Mistral 7B
**Interfaces:** Command-Line Interface (CLI) and FastAPI REST API, both built on one shared inference engine
**Includes:** a full benchmarking harness (Phases 1-4) that measures real performance/reliability data on your own hardware and auto-generates a professional Word report from it

---

## Why this project

Most "Ollama chatbot" demos stop at "it generates text." This project goes further by treating the assistant like a real piece of software:

- **One engine, two interfaces.** `core/assistant.py` contains all inference logic. `cli.py` and `api.py` are thin presentation layers over it -- they cannot silently diverge in behavior, and either one can be deleted without touching the other.
- **Structured output you can trust.** Small models are unreliable at strict JSON formatting. `generate_structured()` forces JSON output, validates it with Pydantic, and retries once with a corrective re-prompt before failing gracefully (never crashing, never silently passing through bad data).
- **Benchmarks you can defend.** Every number in the final report comes from a runnable script that measures TTFT, tokens/sec, latency, RAM, CPU, and GPU usage on your own machine -- nothing is hand-typed or assumed.

---

## Project Structure

```
offline-ai-assistant/
├── core/
│   ├── assistant.py          # Shared inference engine (the only place that talks to Ollama)
│   ├── schemas.py            # Pydantic schemas for structured output + benchmark records
│   └── resource_monitor.py   # Background RAM/CPU/GPU sampler used during benchmarking
├── cli.py                    # Command-line interface
├── api.py                    # FastAPI REST interface
├── benchmarks/
│   ├── run_benchmarks.py          # Phase 1: TTFT / TPS / latency / RAM / CPU / GPU per model
│   ├── json_reliability.py        # Phase 2: structured-output success/retry/failure rates
│   ├── temperature_experiments.py # Phase 3: consistency vs. temperature (0.0 / 0.5 / 0.7)
│   ├── model_comparison.py        # Phase 4: 40-prompt standardized comparison study
│   └── comparison_prompts.py      # The 40 standardized prompts used by Phase 4
├── charts/
│   └── generate_charts.py    # Reads results/*.csv, generates all comparison charts (PNG)
├── report/
│   ├── build_report.js       # Generates the final Word report from real results/*.csv data
│   ├── load_results.js       # Reads benchmark CSVs; returns null (not fake data) if missing
│   └── doc_helpers.js        # Reusable docx-js building blocks (tables, headings, callouts)
├── results/                   # Created at runtime: CSV/JSON benchmark outputs + charts/
├── frontend/                   # React (Vite) chat UI + benchmark dashboard
│   ├── src/components/         # ChatView, DashboardView, StatusStrip
│   ├── src/lib/                 # api.js (FastAPI client), csv.js (CSV parsing)
│   └── public/data/            # Synced copies of results/*.csv for the dashboard
├── setup.sh                   # One-time setup: installs Ollama, pulls models, installs deps
└── requirements.txt
```

---

## Setup

### 1. Install Ollama and pull the models

```bash
chmod +x setup.sh
./setup.sh
```

This installs Ollama (if not already installed), starts the server, and pulls all three models. On Windows, install Ollama manually from [ollama.com/download](https://ollama.com/download), then run:

```bash
ollama pull llama3.2:3b
ollama pull phi4-mini
ollama pull mistral:7b
```

### 2. Install Python dependencies

```bash
pip install -r requirements.txt
# or, if your system requires it:
pip install -r requirements.txt --break-system-packages
```

### 3. Install Node dependencies (for report generation only)

```bash
cd report && npm install && cd ..
```

---

## Usage

### CLI

```bash
# List locally available models
python cli.py models

# Plain text generation
python cli.py chat --model llama3.2:3b --prompt "Explain recursion" --temperature 0.7

# Structured JSON generation (validated against the TaskSummary schema)
python cli.py json --model mistral:7b --task "Summarize the key risks of autonomous AI agents."
```

### REST API

```bash
uvicorn api:app --reload --port 8000
```

Then visit **http://localhost:8000/docs** for interactive Swagger documentation, or call it directly:

```bash
curl -X POST http://localhost:8000/generate \
  -H "Content-Type: application/json" \
  -d '{"model": "llama3.2:3b", "prompt": "Explain recursion", "temperature": 0.7}'

curl -X POST http://localhost:8000/generate/structured \
  -H "Content-Type: application/json" \
  -d '{"model": "mistral:7b", "task": "Summarize: AI ethics covers bias, privacy, and accountability.", "temperature": 0.0}'
```

---

## Running the Full Benchmark Suite

Each phase is independent and can be run on its own, or all together:

```bash
# Phase 1: per-model performance (TTFT, TPS, latency, RAM, CPU, GPU)
python -m benchmarks.run_benchmarks --runs 3

# Phase 2: structured-output reliability (success / retry-rescue / failure rates)
python -m benchmarks.json_reliability --trials 5

# Phase 3: temperature experiments (consistency vs. temperature, 3 fixed prompts)
python -m benchmarks.temperature_experiments --repeats 3

# Phase 4: 40-prompt standardized model comparison study
python -m benchmarks.model_comparison

# Generate all charts from the results above
python -m charts.generate_charts
```

All scripts accept `--models` to target a subset, e.g. `--models llama3.2:3b mistral:7b`.

### Manual step: quality scoring (Phase 4)

Response *quality* (as opposed to speed) can't be measured automatically without a human rater or a judge-LLM, and this project intentionally has no external judge model dependency. After running `model_comparison.py`, open `results/phase4_quality_scoring_template.csv` and fill in the `quality_score_1_to_5` column by hand (1 = unusable, 5 = excellent) for each row. This is what turns the comparison study into defensible data.

---

## Generating the Final Report

Once you've run whichever benchmark phases you want included:

```bash
cd report
node build_report.js
```

This produces `report/Offline_AI_Assistant_Technical_Report.docx` -- a full Word document with:

1. Executive Summary
2. System Architecture
3. Experimental Setup
4. Benchmark Results (Phase 1)
5. Temperature Analysis (Phase 3)
6. Model Comparison (Phase 4)
7. Reliability Testing (Phase 2)
8. Conclusions
9. Future Improvements

**Honesty by design:** any section whose underlying benchmark hasn't been run yet renders a clearly marked "Data Pending" notice instead of invented numbers. Run more benchmark phases and re-run `build_report.js` to fill in more of the report with your own real, measured data.

After opening the .docx in Word, select all (Ctrl+A) and press F9 (or right-click the Table of Contents and choose "Update Field") to populate the table of contents page numbers.

---

## Frontend (optional, recommended for demos)

A React dashboard lives in `frontend/` -- a chat UI over the FastAPI backend
plus a benchmark dashboard that visualizes the real CSVs in `results/`.
See `frontend/README.md` for setup and the CSV-sync step. Quick start:

```bash
cd frontend
npm install
npm run dev
```

This needs `uvicorn api:app --reload --port 8000` running in another
terminal (see "REST API" above) -- the frontend is a client to that API,
it doesn't talk to Ollama directly.

---

## Engineering Notes (for interviews / write-ups)

- **Why a shared core engine?** So the benchmarking harness exercises exactly the code path real users hit -- the numbers in the report are not measuring a simplified or separate path.
- **Why retry exactly once on structured output?** Zero retries forfeits the largest reliability gain (a corrective, error-specific re-prompt recovers a meaningful fraction of first-attempt failures); unlimited retries risks unbounded latency on a persistently broken response. One retry captures most of the practically achievable gain for 3B-7B models.
- **Why temperature=0.0 for structured output but higher elsewhere?** Determinism is a feature for anything consumed by downstream code (JSON, generated code); some randomness is desirable for open-ended conversational or creative generation. Phase 3's consistency-score data quantifies this trade-off rather than asserting it.
- **Why is GPU monitoring optional/best-effort?** The resource monitor uses `pynvml` for NVIDIA GPUs and degrades gracefully (fields stay `None`, nothing crashes) on machines without an NVIDIA GPU, since the project is meant to run on a range of local hardware.

---

## Future Improvements

- **RAG integration** -- ground responses in specific documents instead of only parametric knowledge
- **Local vector database** (Chroma / Qdrant / FAISS) -- fully offline document retrieval
- **Voice input/output** -- local Whisper (STT) + local TTS for hands-free use
- **Tool calling** -- extend the existing Pydantic validation layer to support function-call schemas
- **Multi-agent workflows** -- chain a high-temperature planning step into a temperature=0.0 execution step

---

## License

This project is provided as-is for educational, portfolio, and interview-preparation purposes.
