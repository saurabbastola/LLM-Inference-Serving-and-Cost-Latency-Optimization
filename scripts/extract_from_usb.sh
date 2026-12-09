#!/bin/bash
# Extract project files from USB drive (Linux)
# Usage: ./scripts/extract_from_usb.sh /media/username/USB_NAME

set -e

if [ $# -eq 0 ]; then
    echo "Usage: $0 <usb_mount_path>"
    echo ""
    echo "Example:"
    echo "  $0 /media/username/USB_NAME"
    echo ""
    echo "To find your USB drive:"
    echo "  lsblk"
    echo "  df -h | grep -i usb"
    exit 1
fi

USB_PATH="$1"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
ARCHIVE_NAME="llm_project.zip"

echo "==== Extracting Project Files from USB ===="
echo ""

# Check if USB path exists
if [ ! -d "$USB_PATH" ]; then
    echo "❌ Error: USB path not found: $USB_PATH"
    echo ""
    echo "To find your USB drive, run:"
    echo "  lsblk"
    echo "  df -h | grep -i usb"
    exit 1
fi

# Find archive file
ARCHIVE_FILE=""
if [ -f "$USB_PATH/$ARCHIVE_NAME" ]; then
    ARCHIVE_FILE="$USB_PATH/$ARCHIVE_NAME"
elif [ -f "$USB_PATH/llm_project.zip" ]; then
    ARCHIVE_FILE="$USB_PATH/llm_project.zip"
else
    echo "❌ Error: Archive file not found on USB"
    echo "Looking for: $ARCHIVE_NAME or llm_project.zip"
    echo ""
    echo "Files on USB:"
    ls -la "$USB_PATH" | head -10
    exit 1
fi

echo "✅ Found archive: $ARCHIVE_FILE"
echo "📦 Size: $(du -h "$ARCHIVE_FILE" | cut -f1)"
echo ""

# Check if unzip is available
if ! command -v unzip &> /dev/null; then
    echo "❌ Error: unzip not installed"
    echo "Install with: sudo apt install unzip"
    exit 1
fi

# Extract to project directory
echo "Extracting to: $PROJECT_ROOT"
echo ""

# Create project directory if it doesn't exist
mkdir -p "$PROJECT_ROOT"

# Extract archive
unzip -q "$ARCHIVE_FILE" -d "$PROJECT_ROOT"

echo "✅ Extraction complete!"
echo ""

# Check what was extracted
echo "Extracted files:"
ls -la "$PROJECT_ROOT" | grep -E "^d" | awk '{print "  📁 " $9}'
ls -la "$PROJECT_ROOT" | grep -E "^-" | awk '{print "  📄 " $9}'

echo ""
echo "==== Setup Complete ===="
echo ""
echo "Next steps:"
echo "1. Navigate to project: cd $PROJECT_ROOT"
echo "2. Setup Python environment: ./scripts/setup_linux.sh"
echo "3. Run benchmarks: ./scripts/run_bench.sh"
echo ""

