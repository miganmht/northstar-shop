$ErrorActionPreference = 'Stop'
$projectRoot = $PSScriptRoot
$pythonPath = Join-Path $projectRoot '.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $pythonPath)) {
    python -m venv (Join-Path $projectRoot '.venv')
    if ($LASTEXITCODE -ne 0) { throw 'Virtual environment creation failed.' }
}
& $pythonPath -m pip install -r (Join-Path $projectRoot 'backend\requirements-lock.txt')
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
Push-Location (Join-Path $projectRoot 'backend')
$backendProcess = $null
try {
    & $pythonPath manage.py migrate --noinput
    if ($LASTEXITCODE -ne 0) { throw 'Database migration failed.' }
    & $pythonPath manage.py seed_products
    if ($LASTEXITCODE -ne 0) { throw 'Product import failed.' }
    $backendProcess = Start-Process -FilePath $pythonPath -ArgumentList @('manage.py', 'runserver', '127.0.0.1:8000', '--noreload') -WorkingDirectory (Join-Path $projectRoot 'backend') -WindowStyle Hidden -PassThru
    Write-Host 'Open http://127.0.0.1:8001 in your browser. Press Ctrl+C here to stop.'
    & $pythonPath (Join-Path $projectRoot 'frontend\dev_server.py')
} finally {
    if ($backendProcess -and !$backendProcess.HasExited) { Stop-Process -Id $backendProcess.Id }
    Pop-Location
}
