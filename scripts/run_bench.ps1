param(
	[string]$Model = "facebook/opt-1.3b",
	[string]$Prompts = "data/prompts.jsonl",
	[string]$OutDir = "out",
	[int]$MaxNewTokens = 64,
	[int]$BatchSize = 1,
	[string]$DType = "auto",
	[string]$DeviceMap = "cpu",
	[string]$RedisUrl = ""
)

$ErrorActionPreference = "Stop"

function Run-Cmd {
	param([string]$Cmd)
	Write-Host "==> $Cmd" -ForegroundColor Cyan
	Invoke-Expression $Cmd
}

function Read-Metrics {
	param([string]$Path)
	if (!(Test-Path $Path)) { throw "Missing metrics file: $Path" }
	return Get-Content -Raw -Path $Path | ConvertFrom-Json
}

# Ensure output directory exists
if (!(Test-Path $OutDir)) { New-Item -ItemType Directory -Path $OutDir | Out-Null }

$baseMetrics = Join-Path $OutDir "baseline.json"
$baseOutputs = Join-Path $OutDir "baseline_outputs.json"
$coldMetrics = Join-Path $OutDir "cached_cold.json"
$coldOutputs = Join-Path $OutDir "cached_cold_outputs.json"
$warmMetrics = Join-Path $OutDir "cached_warm.json"
$warmOutputs = Join-Path $OutDir "cached_warm_outputs.json"

# Baseline
$baselineCmd = @(
	"python -m benchmarks.run_baseline",
	"--model `"$Model`"",
	"--prompts `"$Prompts`"",
	"--metrics `"$baseMetrics`"",
	"--outputs `"$baseOutputs`"",
	"--max-new-tokens $MaxNewTokens",
	"--batch-size $BatchSize",
	"--dtype $DType",
	"--device-map $DeviceMap"
) -join " "
Run-Cmd $baselineCmd

# Cached (cold)
$cachedColdCmd = @(
	"python -m benchmarks.run_cached",
	"--model `"$Model`"",
	"--prompts `"$Prompts`"",
	"--metrics `"$coldMetrics`"",
	"--outputs `"$coldOutputs`"",
	"--max-new-tokens $MaxNewTokens",
	"--batch-size $BatchSize",
	"--dtype $DType",
	"--device-map $DeviceMap"
) -join " "
if ($RedisUrl -ne "") { $cachedColdCmd = "$cachedColdCmd --redis-url `"$RedisUrl`"" }
Run-Cmd $cachedColdCmd

# Cached (warm)
$cachedWarmCmd = @(
	"python -m benchmarks.run_cached",
	"--model `"$Model`"",
	"--prompts `"$Prompts`"",
	"--metrics `"$warmMetrics`"",
	"--outputs `"$warmOutputs`"",
	"--max-new-tokens $MaxNewTokens",
	"--batch-size $BatchSize",
	"--dtype $DType",
	"--device-map $DeviceMap"
) -join " "
if ($RedisUrl -ne "") { $cachedWarmCmd = "$cachedWarmCmd --redis-url `"$RedisUrl`"" }
Run-Cmd $cachedWarmCmd

# Read metrics
$base = Read-Metrics -Path $baseMetrics
$cold = Read-Metrics -Path $coldMetrics
$warm = Read-Metrics -Path $warmMetrics

function Percent-Delta { param([double]$from, [double]$to)
	if ($from -eq 0) { return 0 }
	return [math]::Round((($to - $from) / $from) * 100, 2)
}

function Print-Compare {
	param($name, $baseSum, $otherSum)
	$lat50 = Percent-Delta $baseSum.summary.p50_latency_ms $otherSum.summary.p50_latency_ms
	$lat95 = Percent-Delta $baseSum.summary.p95_latency_ms $otherSum.summary.p95_latency_ms
	$ttfb = Percent-Delta $baseSum.summary.avg_ttfb_ms $otherSum.summary.avg_ttfb_ms
	$tps  = Percent-Delta $baseSum.summary.avg_throughput_tps $otherSum.summary.avg_throughput_tps

	Write-Host "`n== $name vs Baseline ==" -ForegroundColor Yellow
	Write-Host ("p50 latency:  {0} ms -> {1} ms  ({2}% change)" -f [math]::Round($baseSum.summary.p50_latency_ms,2), [math]::Round($otherSum.summary.p50_latency_ms,2), $lat50)
	Write-Host ("p95 latency:  {0} ms -> {1} ms  ({2}% change)" -f [math]::Round($baseSum.summary.p95_latency_ms,2), [math]::Round($otherSum.summary.p95_latency_ms,2), $lat95)
	Write-Host ("avg TTFB:     {0} ms -> {1} ms  ({2}% change)" -f [math]::Round($baseSum.summary.avg_ttfb_ms,2), [math]::Round($otherSum.summary.avg_ttfb_ms,2), $ttfb)
	Write-Host ("avg tokens/s: {0} -> {1}  ({2}% change)" -f [math]::Round($baseSum.summary.avg_throughput_tps,4), [math]::Round($otherSum.summary.avg_throughput_tps,4), $tps)
}

Write-Host "`n==== Summary ====" -ForegroundColor Green
Write-Host ("Model: {0} | MaxNewTokens: {1} | Batch: {2} | DType: {3} | Device: {4}" -f $Model, $MaxNewTokens, $BatchSize, $DType, $DeviceMap)
Write-Host ("Baseline p50: {0} ms, p95: {1} ms, TTFB: {2} ms, TPS: {3}" -f [math]::Round($base.summary.p50_latency_ms,2), [math]::Round($base.summary.p95_latency_ms,2), [math]::Round($base.summary.avg_ttfb_ms,2), [math]::Round($base.summary.avg_throughput_tps,4))

Print-Compare -name "Cached (Cold)" -baseSum $base -otherSum $cold
Print-Compare -name "Cached (Warm)" -baseSum $base -otherSum $warm
