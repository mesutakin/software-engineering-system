# Run from the SES repository root in Windows PowerShell.
$ErrorActionPreference = "Stop"
$python = Get-Command python -ErrorAction Stop
Write-Host "Python executable: $($python.Source)" -ForegroundColor Cyan
& $python.Source --version
if ($LASTEXITCODE -ne 0) { throw "Python version check failed." }

function Invoke-SesPython {
    param([string]$Label, [string[]]$Arguments)
    Write-Host "`n=== $Label ===" -ForegroundColor Cyan
    & $python.Source -B -I @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "$Label failed with exit code $LASTEXITCODE."
    }
}

Invoke-SesPython "Validate Skill package" @("scripts/validate_skill.py")
Invoke-SesPython "Validate evaluation scenarios" @("scripts/validate_evaluation.py")
Invoke-SesPython "Validate Evaluation v2 template" @("scripts/validate_evaluation.py", "--results", "templates/evaluations/result-template.v2.json")
Invoke-SesPython "Validate security report v1" @("scripts/validate_security_report.py")
Invoke-SesPython "Validate security report v2" @("scripts/validate_security_report.py", "templates/security-findings.v2.example.json")
Invoke-SesPython "Verify typed evidence" @("scripts/verify_evidence.py", "templates/security-findings.v2.example.json", "--root", ".", "--strict")
Invoke-SesPython "Capability router JSON smoke" @("scripts/capability_router.py", "route", "--root", ".", "--task", "SQL database security audit", "--platform", "codex", "--catalog", "examples/capability-catalog.v2.example.json", "--no-global", "--json")
Invoke-SesPython "CLI JSON help" @("scripts/ses_cli.py", "help", "--json")

Write-Host "`n=== Windows broken-junction regression ===" -ForegroundColor Cyan
$junctionOutput = & $python.Source -B -I -m unittest discover -s tests -p test_install.py -v 2>&1
$junctionExit = $LASTEXITCODE
$junctionOutput | ForEach-Object { Write-Host $_ }
if ($junctionExit -ne 0) { throw "Installer-focused tests failed with exit code $junctionExit." }
if (-not (($junctionOutput -join "`n") -match 'test_safe_remove_cleans_broken_windows_junction_without_following.*\.\.\. ok')) {
    throw "The broken-junction regression did not report 'ok'. Check whether it was skipped or failed."
}

Invoke-SesPython "Full regression suite" @("-m", "unittest", "discover", "-s", "tests", "-v")
Write-Host "`nSES Windows verification completed. Review all output and attach it to the release record." -ForegroundColor Green
