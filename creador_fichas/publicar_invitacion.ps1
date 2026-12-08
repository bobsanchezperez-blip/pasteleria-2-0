$ErrorActionPreference = "Continue"
$dir = $PSScriptRoot
$py = "$env:USERPROFILE\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if (-not (Test-Path $py)) { $py = "python.exe" }
# 1. Portal activo?
$up = $false
try { $c = New-Object Net.Sockets.TcpClient; $c.Connect("127.0.0.1", 8766); $up = $true; $c.Close() } catch {}
if (-not $up) {
  Start-Process -FilePath (Join-Path $dir "INICIAR_PORTAL_COMPARTIDO.cmd") -WorkingDirectory $dir -WindowStyle Minimized
  Start-Sleep -Seconds 6
}
# 2. Invitacion
& $py -B (Join-Path $dir "crear_invitacion_editor.py")
$tok = (Get-Content (Join-Path $dir "private\ultima_invitacion.txt") -Raw).Trim()
# 3. Tunel
$out = Join-Path $dir "ENLACE_INVITACION.txt"
Remove-Item $out -ErrorAction SilentlyContinue
Write-Host "Abriendo tunel... deja esta ventana abierta mientras quieras que funcione el enlace."
& (Join-Path $dir "tools\cloudflared.exe") tunnel --no-autoupdate --url http://127.0.0.1:8766 2>&1 | ForEach-Object {
  $l = "$_"
  if ((-not (Test-Path $out)) -and ($l -match 'https://[a-z0-9-]+\.trycloudflare\.com')) {
    $u = $Matches[0]
    "$u/invite/$tok" | Set-Content $out -Encoding UTF8
    "$u/login" | Set-Content (Join-Path $dir "ENLACE_PARA_COMPARTIR_ACTUAL.txt") -Encoding UTF8
    Write-Host "ENLACE: $u/invite/$tok"
  }
}
