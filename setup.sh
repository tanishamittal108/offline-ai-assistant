#!/usr/bin/env bash
#
# setup.sh
# ========
# One-time setup for the Offline Local AI Assistant project.
#
# What this does:
#   1. Checks for / installs Ollama (Linux/macOS via the official installer)
#   2. Starts the Ollama server if it isn't already running
#   3. Pulls the three required models (Llama 3.2 3B, Phi-4 Mini, Mistral 7B)
#   4. Installs Python dependencies from requirements.txt
#
# Usage:
#   chmod +x setup.sh
#   ./setup.sh
#
# Notes:
#   - On Windows, skip this script and instead install Ollama from
#     https://ollama.com/download, then run the model pulls and pip
#     install manually (commands are printed below for reference).
#   - Pulling all three models requires ~15-20 GB of disk space and a
#     stable connection for the initial download (after that, everything
#     runs fully offline).

set -e

echo "=================================================================="
echo " Offline Local AI Assistant -- Setup"
echo "=================================================================="

# --- 1. Check / install Ollama ---
if command -v ollama &> /dev/null; then
    echo "[OK] Ollama is already installed: $(ollama --version)"
else
    echo "[..] Ollama not found. Installing via official installer..."
    if [[ "$OSTYPE" == "linux-gnu"* ]] || [[ "$OSTYPE" == "darwin"* ]]; then
        curl -fsSL https://ollama.com/install.sh | sh
    else
        echo "Unsupported OS for auto-install. Please install manually from https://ollama.com/download"
        exit 1
    fi
fi

# --- 2. Start the Ollama server if not already running ---
if curl -s http://localhost:11434/api/tags &> /dev/null; then
    echo "[OK] Ollama server is already running."
else
    echo "[..] Starting Ollama server in the background..."
    nohup ollama serve > /tmp/ollama_server.log 2>&1 &
    sleep 3
    if curl -s http://localhost:11434/api/tags &> /dev/null; then
        echo "[OK] Ollama server started successfully."
    else
        echo "[!!] Could not confirm Ollama server is up. Check /tmp/ollama_server.log"
        echo "     You may need to run 'ollama serve' manually in another terminal."
    fi
fi

# --- 3. Pull required models ---
echo ""
echo "[..] Pulling required models (this may take a while on first run)..."
echo ""

MODELS=("llama3.2:3b" "phi4-mini" "mistral:7b")
for model in "${MODELS[@]}"; do
    echo "  -> Pulling $model ..."
    ollama pull "$model"
done

echo ""
echo "[OK] All models pulled."
ollama list

# --- 4. Python dependencies ---
echo ""
echo "[..] Installing Python dependencies..."
pip install -r requirements.txt

echo ""
echo "=================================================================="
echo " Setup complete!"
echo "=================================================================="
echo ""
echo " Try the CLI:"
echo "   python cli.py models"
echo "   python cli.py chat --model llama3.2:3b --prompt \"Explain recursion\""
echo ""
echo " Or start the REST API:"
echo "   uvicorn api:app --reload --port 8000"
echo "   (then visit http://localhost:8000/docs for interactive API docs)"
echo ""
echo " Run the full benchmark suite (Phases 1-4):"
echo "   python -m benchmarks.run_benchmarks"
echo "   python -m benchmarks.json_reliability"
echo "   python -m benchmarks.temperature_experiments"
echo "   python -m benchmarks.model_comparison"
echo "   python -m charts.generate_charts"
echo ""
