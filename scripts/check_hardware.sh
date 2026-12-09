#!/bin/bash

echo "==== Hardware Information ===="
echo ""

echo "--- CPU ---"
lscpu | grep -E "Model name|Architecture|CPU\(s\)|Thread|Core|MHz"
echo ""

echo "--- Memory ---"
free -h
echo ""

echo "--- GPU (NVIDIA) ---"
if command -v nvidia-smi &> /dev/null; then
    nvidia-smi --query-gpu=name,memory.total,driver_version,compute_cap --format=csv,noheader
    echo ""
    nvidia-smi
else
    echo "nvidia-smi not found. Checking for other GPUs..."
fi
echo ""

echo "--- GPU (All) ---"
lspci | grep -i vga
lspci | grep -i display
echo ""

echo "--- CUDA Availability (Python) ---"
python3 -c "import torch; print(f'PyTorch: {torch.__version__}'); print(f'CUDA available: {torch.cuda.is_available()}'); print(f'CUDA version: {torch.version.cuda if torch.cuda.is_available() else \"N/A\"}'); print(f'GPU count: {torch.cuda.device_count() if torch.cuda.is_available() else 0}')" 2>/dev/null || echo "PyTorch not installed yet"
echo ""

echo "--- Disk Space ---"
df -h | grep -E "Filesystem|/$"
echo ""

