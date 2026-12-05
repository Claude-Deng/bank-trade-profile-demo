$env:PYTHONPATH = 'D:\harnessspaces\bank_demo_data'
$env:PYTHONIOENCODING = 'utf-8'
Set-Location 'D:\harnessspaces\bank_demo_data'

$scripts = @('test_core_consistency.py','test_demo10.py','test_demo11.py','test_demo13.py',
             'test_identity_vi.py','test_phase1_api.py','test_phase1_1.py')
$results = @()
foreach ($f in (Get-ChildItem tests\test_*.py | Sort-Object Name)) {
  $name = $f.Name
  if ($scripts -contains $name) {
    $out = python $f.FullName 2>&1 | Out-String
    $line = (($out.Trim() -split "`n") | Where-Object { $_ -match 'passed|fail' } | Select-Object -Last 1)
    if (-not $line) { $line = ($out.Trim() -split "`n")[-1] }
    $results += [pscustomobject]@{ File = $name; Result = $line.Trim() }
    continue
  }
  $out = python -m pytest $f.FullName -q 2>&1 | Out-String
  $line = (($out.Trim() -split "`n") | Where-Object { $_ -match 'passed|failed|no tests' } | Select-Object -Last 1)
  $results += [pscustomobject]@{ File = $name; Result = $line.Trim() }
}
$results | Format-Table -AutoSize | Out-String
