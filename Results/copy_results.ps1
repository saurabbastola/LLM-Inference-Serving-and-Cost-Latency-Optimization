# Copy benchmark results to Results/raw_results folder

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Split-Path -Parent $ScriptDir
$ResultsDir = $ScriptDir
$RawResultsDir = Join-Path $ResultsDir "raw_results"

Write-Host "Copying benchmark results to Results/raw_results/..." -ForegroundColor Cyan

# Create raw_results directory
if (!(Test-Path $RawResultsDir)) {
    New-Item -ItemType Directory -Path $RawResultsDir | Out-Null
}

# Copy result files
$files = @(
    @{Source = "out\baseline.json"; Name = "baseline.json"},
    @{Source = "out\quantized.json"; Name = "quantized.json"},
    @{Source = "out\cached_cold.json"; Name = "cached_cold.json"},
    @{Source = "out\cached_warm.json"; Name = "cached_warm.json"}
)

foreach ($file in $files) {
    $sourcePath = Join-Path $ProjectRoot $file.Source
    $destPath = Join-Path $RawResultsDir $file.Name
    
    if (Test-Path $sourcePath) {
        Copy-Item $sourcePath $destPath -Force
        Write-Host "✅ Copied $($file.Name)" -ForegroundColor Green
    } else {
        Write-Host "⚠️  $($file.Name) not found" -ForegroundColor Yellow
    }
}

Write-Host ""
Write-Host "✅ Results copied to $RawResultsDir" -ForegroundColor Green

