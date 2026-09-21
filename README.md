Offline Local AI Assistant

A production-grade, privacy-first local AI assistant running open-weight language models (3B–7B parameters) via [Ollama](https://ollama.com) — zero internet dependency, zero API keys, and zero per-token cost.
The system features a decoupled backend architecture, on-device Retrieval-Augmented Generation (RAG), automated self-correcting structured output generation, and continuous hardware telemetry profiling.

---

# Key Capabilities

- **Shared Inference Core:** Centralized engine (`core/assistant.py`) serving both CLI and FastAPI interfaces without code drift.
- **On-Device Document RAG:** Fully offline document indexing (PDF, TXT, MD, CSV) using ChromaDB and local ONNX embeddings (`all-MiniLM-L6-v2`).
- **Self-Healing Structured Output:** Strict Pydantic JSON schema compliance with automated corrective re-prompting on malformed outputs.
- **Hardware Telemetry & Profiling:** Non-blocking background sampling of CPU, RAM (RSS), and GPU (VRAM/utilization) alongside Time-To-First-Token (TTFT) and throughput (Tokens/sec).
- **Automated Benchmarking Suite:** Four-phase evaluation framework assessing throughput, schema recovery, temperature entropy, and multi-domain reasoning.
- **Interactive Dual Interface:** Fast terminal-based REPL chat and production-ready FastAPI REST gateway.

---

## Architecture Overview

```text
offline-ai-assistant/
├── core/
│   ├── assistant.py          # Core inference engine & Ollama HTTP client
│   ├── schemas.py            # Shared Pydantic data contracts & schemas
│   ├── rag.py                # ChromaDB vector store, chunking, and retrieval
│   └── resource_monitor.py   # Background thread hardware telemetry (CPU, RAM, GPU)
├── cli.py                    # Interactive terminal REPL & single-shot CLI
├── rag_cli.py                # Document ingestion and grounded query CLI
├── api.py                    # FastAPI REST server with CORS support
├── benchmarks/
│   ├── run_benchmarks.py          # Latency, TTFT, TPS, and resource profiling
│   ├── json_reliability.py        # Schema compliance and retry recovery evaluation
│   ├── temperature_experiments.py # Output consistency and entropy analysis
│   ├── model_comparison.py        # 40-prompt cross-model benchmark harness
│   └── comparison_prompts.py      # Standardized 5-category evaluation dataset
├── charts/
│   └── generate_charts.py    # Generates benchmark visualization figures (PNG)
├── frontend/                 # React (Vite) chat and benchmarking dashboard
├── results/                  # Runtime benchmark CSVs, JSON logs, and chart figures
├── requirements.txt
└── README.md

```

Quick Start

### 1. Prerequisites

Download and run Ollama from [ollama.com](https://ollama.com?utm_source=gemini). Pull your model of choice:

```bash
ollama run llama3

```

### 2. Environment Setup

Clone the repository and set up a virtual environment:

```bash
python -m venv venv

# Windows
.\venv\Scripts\activate

# Linux / macOS
source venv/bin/activate

pip install -r requirements.txt

```

---

## Usage

### 1. Interactive Terminal CLI

Engage in a continuous terminal conversation or execute single-shot queries:

```bash
# Check pulled local models
python cli.py models

# Start interactive chat session
python cli.py chat --model llama3

# Single-shot prompt
python cli.py chat --model llama3 --prompt "Explain binary search in simple terms"

```

### 2. Document RAG (Retrieval-Augmented Generation)

Index domain documents locally and ask context-grounded questions:

```bash
# Index a local PDF or text file into ChromaDB
python rag_cli.py index --file path/to/document.pdf

# Query with grounded context
python rag_cli.py ask --query "What are the main conclusions?" --model llama3

# Compare with raw LLM generation (RAG bypassed)
python rag_cli.py ask --query "What are the main conclusions?" --model llama3 --no-rag

# Manage vector store
python rag_cli.py list
python rag_cli.py clear

```

### 3. Structured JSON Extraction

Extract validated, schema-compliant JSON from natural language:

```bash
python cli.py json --model llama3 --task "Summarize: Zero-trust security continuously authenticates and authorizes every access request."

```

### 4. FastAPI REST Gateway

Run the local HTTP server:

```bash
uvicorn api:app --reload --port 8000

```

Interactive Swagger API documentation will be available at **http://localhost:8000/docs**.

Key endpoints:

- `GET  /health` - Liveness and Ollama service connectivity check
- `GET  /models` - List installed local models
- `POST /generate` - Plain text streaming generation with latency metrics
- `POST /generate/structured` - Pydantic-validated JSON generation
- `POST /rag/index` - Ingest document into local vector database
- `POST /rag/query` - Context-retrieved question answering

---

## Benchmarking & Evaluation Suite

The benchmark suite profiles model efficiency and reliability on host hardware. Results are automatically saved to `results/`:

```bash
# 1. Performance & Hardware Profiling (TTFT, TPS, RAM, CPU, GPU)
python -m benchmarks.run_benchmarks --runs 3

# 2. Structured JSON Output Reliability & Recovery
python -m benchmarks.json_reliability --trials 5

# 3. Output Consistency vs. Sampling Temperature
python -m benchmarks.temperature_experiments --repeats 3

# 4. Multi-Task Comparative Study (Reasoning, Coding, Summary, JSON, Knowledge)
python -m benchmarks.model_comparison

# 5. Generate Analytical Plots
python -m charts.generate_charts

```

Generated plots (PNG) will be exported to `results/charts/`:

- `throughput_by_model.png` — Tokens/sec comparison across models
- `latency_by_model.png` — End-to-end response time
- `ram_usage_by_model.png` — Peak memory consumption (RSS)
- `json_reliability.png` — First-attempt success vs. retry-rescue rates
- `temperature_consistency.png` — Output similarity score across temperatures

---

## Frontend Dashboard (Optional)

A React (Vite) interface is provided for visual chat and real-time benchmark visualization:

```bash
cd frontend
npm install
npm run dev

```

Open **http://localhost:5173** in your browser while `uvicorn api:app --port 8000` is running.

---

## Engineering Design Choices

- **Decoupled Engine Design:** Both CLI and REST gateways wrap `core/assistant.py`. This ensures benchmark numbers reflect real-world user paths without abstraction divergence.
- **Single-Retry Corrective Prompting:** Small open-weight models (3B–7B) frequently output conversational preambles or markdown fences. Exactly one corrective retry containing the validation traceback recovers the vast majority of malformed payloads without incurring unbound latency.
- **Dependency-Free Local Embeddings:** Instead of heavy PyTorch/Sentence-Transformers wheels, the RAG engine uses ChromaDB's native ONNX Runtime (`all-MiniLM-L6-v2`), eliminating missing Windows DLL issues while remaining 100% offline.
- **Non-Blocking Telemetry:** Background sampling at 150ms intervals captures true transient peak RAM and VRAM allocations during token generation rather than quiescent post-inference baselines.

---

## License

This project is created for educational and portfolio demonstration purposes.

```

```
