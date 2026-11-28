$ErrorActionPreference = 'Stop'
$serverPath = Join-Path $PSScriptRoot 'servidor_codex.py'
$pythonCommand = Get-Command python -ErrorAction SilentlyContinue

if ($pythonCommand) {
    $pythonExe = $pythonCommand.Source
} else {
    $bundled = Join-Path $env:LOCALAPPDATA '..\..\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
    $bundled = [System.IO.Path]::GetFullPath($bundled)
    if (-not (Test-Path -LiteralPath $bundled)) {
        throw 'No se encontró Python. Instala Python 3 o indica su ruta en este lanzador.'
    }
    $pythonExe = $bundled
}

Write-Host 'Abre http://127.0.0.1:8765/ en el navegador de este equipo.'
Write-Host 'El botón Generar ficha enviará la primera foto a Codex sólo cuando lo pulses.'
& $pythonExe -B $serverPath
