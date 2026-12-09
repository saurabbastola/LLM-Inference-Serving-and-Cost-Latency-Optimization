# USB Transfer Guide: Windows → Lambda Machine

## Overview

This guide helps you transfer project files from your Windows PC to the Lambda Linux machine via USB.

---

## Step 1: Prepare Files on Windows PC

### Option A: Copy Everything (Recommended for First Transfer)

On your Windows PC, create a complete archive:

```powershell
# Navigate to project folder
cd D:\LLM-Inference-Serving-and-Cost-Latency-Optimization

# Create archive (excludes .venv and cache)
# Method 1: Using PowerShell Compress-Archive
Compress-Archive -Path `
  benchmarks, serving, scripts, data, Results, requirements.txt, README.md, SETUP_LINUX.md, MULTI_MODEL_TESTING.md `
  -DestinationPath ..\llm_project.zip `
  -Force

# Copy to USB (replace E: with your USB drive letter)
Copy-Item ..\llm_project.zip E:\
```

### Option B: Copy Specific Folders Only

If you only need certain parts:

```powershell
# Copy just the code and config
Copy-Item -Path benchmarks, serving, scripts, data, Results, requirements.txt, README.md `
  -Destination E:\llm_project\ `
  -Recurse -Force
```

### Option C: Use the Helper Script

I'll create a PowerShell script to automate this (see below).

---

## Step 2: Transfer to Lambda Machine

### On Lambda Machine (Linux)

1. **Insert USB drive**

2. **Mount USB** (usually auto-mounted, check with):
   ```bash
   lsblk
   # Look for /dev/sdb1 or similar
   ```

3. **Find USB mount point**:
   ```bash
   df -h | grep -i usb
   # Or check /media/username/ or /mnt/
   ```

4. **Copy files**:
   ```bash
   # If USB is at /media/username/USB_NAME
   cd ~/Documents
   
   # Extract archive
   unzip /media/username/USB_NAME/llm_project.zip -d .
   
   # Or if you copied folders directly
   cp -r /media/username/USB_NAME/llm_project/* ~/Documents/LLM-Inference-Serving-and-Cost-Latency-Optimization/
   ```

---

## Helper Scripts

### Windows: Create Transfer Package

**File**: `scripts/prepare_usb_transfer.ps1`

Run this on Windows to create a clean package:

```powershell
.\scripts\prepare_usb_transfer.ps1 -UsbDrive "E:"
```

### Linux: Extract and Setup

**File**: `scripts/extract_from_usb.sh`

Run this on Lambda machine to extract and setup:

```bash
chmod +x scripts/extract_from_usb.sh
./scripts/extract_from_usb.sh /media/username/USB_NAME
```

---

## What to Transfer

### ✅ Must Transfer (Code & Config)
- `benchmarks/` - All benchmark scripts
- `serving/` - Serving infrastructure
- `scripts/` - Automation scripts
- `data/` - Test prompts
- `Results/` - Documentation and reports
- `requirements.txt` - Dependencies
- `README.md` - Main documentation
- `SETUP_LINUX.md` - Linux setup guide
- `MULTI_MODEL_TESTING.md` - Multi-model guide

### ❌ Don't Transfer (Platform-Specific)
- `.venv/` - Virtual environment (rebuild on Linux)
- `__pycache__/` - Python cache (auto-generated)
- `*.pyc` - Compiled Python (auto-generated)
- `out/` - Results (if you want fresh runs)

### ⚠️ Optional (Large Files)
- `out/` - Existing results (if you want to keep them)
- Model cache (`~/.cache/huggingface/`) - Too large, re-download

---

## Quick Commands Reference

### Windows (PowerShell)
```powershell
# Create archive
cd D:\LLM-Inference-Serving-and-Cost-Latency-Optimization
Compress-Archive -Path benchmarks,serving,scripts,data,Results,requirements.txt,README.md `
  -DestinationPath ..\llm_project.zip -Force

# Copy to USB (replace E: with your drive)
Copy-Item ..\llm_project.zip E:\
```

### Linux (Bash)
```bash
# Find USB
lsblk
df -h | grep -i usb

# Extract (replace path with your USB location)
cd ~/Documents
unzip /media/username/USB_NAME/llm_project.zip -d LLM-Inference-Serving-and-Cost-Latency-Optimization

# Or if folder already exists
cd ~/Documents/LLM-Inference-Serving-and-Cost-Latency-Optimization
unzip /media/username/USB_NAME/llm_project.zip
```

---

## Troubleshooting

### USB Not Detected on Linux
```bash
# Check if USB is detected
lsblk

# Manually mount if needed
sudo mkdir -p /mnt/usb
sudo mount /dev/sdb1 /mnt/usb
```

### Permission Denied
```bash
# Fix permissions
sudo chown -R $USER:$USER /media/username/USB_NAME
```

### File Too Large for USB
- Use smaller archive (exclude `out/` folder)
- Or split into multiple archives
- Or use network transfer if available

---

## Alternative: Network Transfer (If Available)

If both machines are on same network:

### Windows → Linux (SCP)
```powershell
# On Windows (if you have OpenSSH)
scp -r D:\LLM-Inference-Serving-and-Cost-Latency-Optimization\* username@lambda-ip:~/Documents/LLM-Inference-Serving-and-Cost-Latency-Optimization/
```

### Linux → Windows (SCP)
```bash
# On Lambda machine
scp -r ~/Documents/LLM-Inference-Serving-and-Cost-Latency-Optimization/out/ username@windows-ip:/path/to/destination/
```

---

*Last Updated: November 2024*

