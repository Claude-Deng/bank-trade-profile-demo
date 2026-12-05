# Runs every test suite from the repository root.
# Fails (exit 1) if any suite fails, and never reports success for a suite it did not run.

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$env:PYTHONPATH = $root
$env:GPU = "0"
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUTF8 = "1"
$env:GTI_DB = if ($env:GTI_DB) { $env:GTI_DB } else { Join-Path $root "demo.db" }

$scriptSuites = @(
    "tests/test_core_consistency.py",
    "tests/test_demo10.py",
    "tests/test_demo11.py",
    "tests/test_demo13.py",
    "tests/test_demo14.py",
    "tests/test_identity_vi.py",
    "tests/test_phase1_api.py",
    "tests/test_phase1_1.py"
)

$pytestSuites = @(
    "tests/test_unified_layer.py",
    "tests/test_provenance.py",
    "tests/test_market_demand_5a.py",
    "tests/test_buyer_evidence_5a2.py",
    "tests/test_event_evidence_5a3.py",
    "tests/test_provenance_431.py",
    "tests/test_provenance_432.py",
    "tests/test_data_integrity_433.py",
    "tests/test_relations.py",
  "tests/test_market_intel_47.py",
    "tests/test_w3_profile.py",
  "tests/test_data_48a.py", "tests/test_engines_48b.py", "tests/test_engines_48b1.py"
)

$failed = @()
$ran = 0

Write-Host "== GTI test run ==" -ForegroundColor Cyan
Write-Host "root: $root"
Write-Host "db:   $env:GTI_DB"

Push-Location $root
try {
    foreach ($t in $scriptSuites) {
        if (-not (Test-Path $t)) { $failed += "$t (missing)"; continue }
        $ran++
        Write-Host "`n-- $t" -ForegroundColor Yellow
        python $t
        if ($LASTEXITCODE -ne 0) { $failed += "$t (exit $LASTEXITCODE)" }
    }

    foreach ($t in $pytestSuites) {
        if (-not (Test-Path $t)) { $failed += "$t (missing)"; continue }
        $ran++
        Write-Host "`n-- $t" -ForegroundColor Yellow
        python -m pytest -q $t
        if ($LASTEXITCODE -ne 0) { $failed += "$t (exit $LASTEXITCODE)" }
    }
}
finally {
    Pop-Location
}

Write-Host "`n== summary ==" -ForegroundColor Cyan
Write-Host "suites run: $ran"
if ($failed.Count -gt 0) {
    Write-Host "FAILED:" -ForegroundColor Red
    $failed | ForEach-Object { Write-Host "  - $_" -ForegroundColor Red }
    exit 1
}
Write-Host "all suites passed" -ForegroundColor Green


