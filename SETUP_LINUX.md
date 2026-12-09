# Linux Setup and Benchmark Guide

## Step 0: Check Hardware Specs

First, check your hardware to understand what you're working with:

```bash
# Make the script executable
chmod +x scripts/check_hardware.sh

# Run hardware check
./scripts/check_hardware.sh
```

**Quick manual checks:**
```bash
# CPU info
lscpu

# GPU info (NVIDIA)
nvidia-smi

# GPU info (all)
lspci | grep -i vga

# Memory
free -h

# Disk space
df -h
```

## Step 1: Navigate to Project Directory

```bash
cd /path/to/LLM-Inference-Serving-and-Cost-Latency-Optimization
```

## Step 2: Install System Dependencies (if needed)

**Ubuntu/Debian:**
```bash
sudo apt update
sudo apt install -y python3 python3-pip python3-venv
```

**Fedora/RHEL:**
```bash
sudo dnf install -y python3 python3-pip
```

**Arch Linux:**
```bash
sudo pacman -S python python-pip
```

## Step 3: Setup Python Environment

```bash
# Make setup script executable
chmod +x scripts/setup_linux.sh

# Run setup (creates venv and installs dependencies)
./scripts/setup_linux.sh
```

**Or manually:**
```bash
# Create virtual environment
python3 -m venv .venv

# Activate it
source .venv/bin/activate

# Upgrade pip
pip install --upgrade pip

# Install requirements
pip install -r requirements.txt
```

## Step 4: Verify GPU/CUDA (if you have NVIDIA GPU)

```bash
# Check if CUDA is available in PyTorch
source .venv/bin/activate
python3 -c "import torch; print(f'CUDA available: {torch.cuda.is_available()}'); print(f'GPU: {torch.cuda.get_device_name(0) if torch.cuda.is_available() else \"N/A\"}')"
```

If CUDA is not available but you have an NVIDIA GPU, you may need to install PyTorch with CUDA support:
```bash
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118
```

## Step 5: Run Benchmarks

### Option A: Use the automated script (recommended)

```bash
# Make script executable
chmod +x scripts/run_bench.sh

# Run with defaults (CPU, facebook/opt-1.3b)
./scripts/run_bench.sh

# Or with custom parameters
MODEL="facebook/opt-1.3b" \
MAX_NEW_TOKENS=64 \
BATCH_SIZE=1 \
./scripts/run_bench.sh

# With GPU (if available)
DEVICE_MAP="auto" ./scripts/run_bench.sh

# With Redis (if you have it running)
REDIS_URL="redis://localhost:6379" ./scripts/run_bench.sh
```

### Option B: Run manually

```bash
# Activate environment
source .venv/bin/activate

# Baseline
python3 -m benchmarks.run_baseline \
  --model facebook/opt-1.3b \
  --prompts data/prompts.jsonl \
  --metrics out/baseline.json \
  --outputs out/baseline_outputs.json \
  --max-new-tokens 64 \
  --batch-size 1 \
  --dtype auto

# Cached (cold)
python3 -m benchmarks.run_cached \
  --model facebook/opt-1.3b \
  --prompts data/prompts.jsonl \
  --metrics out/cached_cold.json \
  --outputs out/cached_cold_outputs.json \
  --max-new-tokens 64 \
  --batch-size 1 \
  --dtype auto

# Cached (warm) - run again to see cache benefits
python3 -m benchmarks.run_cached \
  --model facebook/opt-1.3b \
  --prompts data/prompts.jsonl \
  --metrics out/cached_warm.json \
  --outputs out/cached_warm_outputs.json \
  --max-new-tokens 64 \
  --batch-size 1 \
  --dtype auto
```

## Step 6: View Results

Results are saved in JSON format in the `out/` directory:
- `out/baseline.json` - Baseline metrics
- `out/cached_cold.json` - Cached (cold) metrics
- `out/cached_warm.json` - Cached (warm) metrics

View them:
```bash
cat out/baseline.json | python3 -m json.tool
```

## Troubleshooting

### If you get "ModuleNotFoundError: No module named 'benchmarks'"
- Make sure you're in the project root directory
- Make sure the virtual environment is activated: `source .venv/bin/activate`
- Use `python3 -m benchmarks.run_baseline` (with `-m`) instead of `python3 benchmarks/run_baseline.py`

### If GPU is not detected
- Check `nvidia-smi` works
- Install CUDA-enabled PyTorch (see Step 4)
- Verify CUDA version compatibility

### If model download is slow
- The first run downloads ~2.6GB for opt-1.3b
- Subsequent runs use cached model from `~/.cache/huggingface/`

### For faster CPU runs
- Use a smaller model: `--model facebook/opt-350m` or `--model distilgpt2`
- Reduce tokens: `--max-new-tokens 16`

