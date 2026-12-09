# Prepare project files for USB transfer (Windows)
# Usage: .\scripts\prepare_usb_transfer.ps1 -UsbDrive "E:"

param(
    [Parameter(Mandatory=$false)]
    [string]$UsbDrive = "",
    
    [Parameter(Mandatory=$false)]
    [string]$OutputName = "llm_project"
)

$ErrorActionPreference = "Stop"

# Get project root
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Split-Path -Parent $ScriptDir

Write-Host "==== Preparing Project Files for USB Transfer ====" -ForegroundColor Cyan
Write-Host ""

# Create temp directory for packaging
$TempDir = Join-Path $env:TEMP "llm_transfer_$(Get-Date -Format 'yyyyMMdd_HHmmss')"
New-Item -ItemType Directory -Path $TempDir | Out-Null

Write-Host "Copying files to temporary directory..." -ForegroundColor Yellow

# Copy essential files and folders
$ItemsToCopy = @(
    "benchmarks",
    "serving", 
    "scripts",
    "data",
    "Results",
    "requirements.txt",
    "README.md",
    "SETUP_LINUX.md",
    "MULTI_MODEL_TESTING.md",
    "USB_TRANSFER_GUIDE.md"
)

foreach ($item in $ItemsToCopy) {
    $sourcePath = Join-Path $ProjectRoot $item
    $destPath = Join-Path $TempDir $item
    
    if (Test-Path $sourcePath) {
        if ((Get-Item $sourcePath).PSIsContainer) {
            Copy-Item -Path $sourcePath -Destination $destPath -Recurse -Force
        } else {
            Copy-Item -Path $sourcePath -Destination $destPath -Force
        }
        Write-Host "  [OK] Copied $item" -ForegroundColor Green
    } else {
        Write-Host "  [WARN] $item not found (skipping)" -ForegroundColor Yellow
    }
}

# Create archive
$ArchivePath = Join-Path $env:TEMP "$OutputName.zip"
Write-Host ""
Write-Host "Creating archive..." -ForegroundColor Yellow

if (Test-Path $ArchivePath) {
    Remove-Item $ArchivePath -Force
}

Compress-Archive -Path "$TempDir\*" -DestinationPath $ArchivePath -Force

Write-Host "  [OK] Archive created: $ArchivePath" -ForegroundColor Green
Write-Host "  Size: $([math]::Round((Get-Item $ArchivePath).Length / 1MB, 2)) MB" -ForegroundColor Cyan

# Copy to USB if specified
if ($UsbDrive -ne "") {
    $UsbPath = Join-Path $UsbDrive "$OutputName.zip"
    Write-Host ""
    Write-Host "Copying to USB drive ($UsbDrive)..." -ForegroundColor Yellow
    
    if (Test-Path $UsbDrive) {
        Copy-Item $ArchivePath $UsbPath -Force
        Write-Host "  [OK] Copied to USB: $UsbPath" -ForegroundColor Green
    } else {
        Write-Host "  [ERROR] USB drive $UsbDrive not found!" -ForegroundColor Red
        Write-Host "  Archive ready at: $ArchivePath" -ForegroundColor Yellow
        Write-Host "  Copy manually to USB when ready" -ForegroundColor Yellow
    }
} else {
    Write-Host ""
    Write-Host "Archive ready at: $ArchivePath" -ForegroundColor Cyan
    Write-Host "Copy this file to your USB drive" -ForegroundColor Yellow
}

# Cleanup temp directory
Remove-Item $TempDir -Recurse -Force

Write-Host ""
Write-Host "==== Transfer Preparation Complete ====" -ForegroundColor Green
Write-Host ""
Write-Host "Next steps:" -ForegroundColor Cyan
Write-Host "1. Insert USB drive into Lambda machine" -ForegroundColor White
Write-Host "2. Extract archive: unzip $OutputName.zip -d ~/Documents/" -ForegroundColor White
Write-Host "3. Or use: ./scripts/extract_from_usb.sh /path/to/usb" -ForegroundColor White

