# Offline AI Assistant -- Frontend

A React (Vite) frontend for the project: a chat interface over the FastAPI
backend, plus a benchmark dashboard that visualizes the real CSV results
produced by `benchmarks/*.py`.

## Two tabs

- **Chat** -- talks to `api.py` directly (model selector, temperature,
  a "structured JSON mode" toggle that exercises the Pydantic-validated
  `/generate/structured` endpoint). Shows TTFT/TPS/latency per response.
- **Benchmark dashboard** -- reads the same CSVs the Word report is built
  from and renders them as interactive charts (Recharts). This is the
  same data, not a separate mock dataset.

## Setup

```bash
cd frontend
npm install
```

## Running

You need **three things running** for the full experience:

1. **Ollama**, serving your models (`ollama serve`, usually already running
   in the background after `setup.sh`)
2. **The FastAPI backend**, from the project root:
   ```bash
   cd ..
   uvicorn api:app --reload --port 8000
   ```
3. **This frontend's dev server**:
   ```bash
   cd frontend
   npm run dev
   ```
   Then open the URL it prints (default `http://localhost:5173`).

The backend already has CORS configured to allow `localhost:5173` to call
it (see `api.py`) -- no extra config needed for local dev.

## Syncing benchmark data into the dashboard

The dashboard reads CSVs from `frontend/public/data/`, **not** directly
from `results/`, because a static frontend can't read arbitrary files off
disk -- it can only fetch files that are inside its own `public/` folder.

After running the benchmark scripts (see the main `README.md`), copy the
CSVs over:

**Windows (PowerShell):**
```powershell
copy ..\results\phase1_benchmarks.csv public\data\
copy ..\results\phase2_json_reliability.csv public\data\
copy ..\results\phase3_temperature_summary.csv public\data\
copy ..\results\phase4_comparison_metrics.csv public\data\
```

**macOS/Linux:**
```bash
cp ../results/phase1_benchmarks.csv public/data/
cp ../results/phase2_json_reliability.csv public/data/
cp ../results/phase3_temperature_summary.csv public/data/
cp ../results/phase4_comparison_metrics.csv public/data/
```

Re-run any benchmark script and re-copy to refresh the dashboard with new
numbers -- no rebuild needed in dev mode, the page just re-fetches on
reload.

If a CSV is missing, that section of the dashboard shows an empty state
rather than fabricated data, the same honesty principle the Word report
follows.

## Building for production (optional)

```bash
npm run build
```

Outputs static files to `frontend/dist/` -- can be served by any static
file server, or opened by `vite preview`. Note the backend (`api.py`)
still needs to be running separately; this is a frontend-only build.

## Configuring the API base URL

By default the frontend calls `http://localhost:8000`. To point it
elsewhere, create a `.env` file in `frontend/` (see `.env.example`):

```
VITE_API_BASE=http://localhost:8000
```
