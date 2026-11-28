# Jarvis (public): Google sign-in for Antigravity (the AI Jarvis uses). No API key is needed: Antigravity uses your
# Google account. Started by the installer, or from Start menu > "Jarvis - Google sign-in".
# Opens Antigravity in its own window (it opens the browser for the Google sign-in), waits until the sign-in is
# saved in Windows (Credential Manager "gemini:antigravity"), then closes that window by itself.
param([switch]$FromInstaller, [int]$WaitMinutes = 15)
$ErrorActionPreference = "Stop"
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch {}
$Agy = Join-Path $env:LOCALAPPDATA "agy\bin\agy.exe"

function Say($fi, $en, $color = "Gray") {
    Write-Host "  $fi" -ForegroundColor $color
    if ($en) { Write-Host "  $en" -ForegroundColor DarkGray }
}
function Signed-In { [bool]((cmdkey /list 2>$null) -match "gemini:antigravity") }
function Finish($code) {
    if (-not $FromInstaller) { Write-Host ""; Read-Host "  Paina Enter sulkeaksesi / Press Enter to close" | Out-Null }
    exit $code
}

if (-not (Test-Path $Agy)) {
    Say "Antigravity puuttuu. Tuplaklikkaa Install-Jarvis uudelleen." "Antigravity is missing. Double-click Install-Jarvis again." "Red"
    Finish 1
}
if (Signed-In) {
    Say "OK - olet jo kirjautunut Googleen. Mitään ei tarvitse tehdä." "OK - you are already signed in to Google. Nothing to do." "Green"
    Finish 0
}

Write-Host ""
Say "NYT KIRJAUDUTAAN GOOGLEEN (ilmainen, avainta ei tarvita)" "NOW WE SIGN IN TO GOOGLE (free, no key needed)" "Green"
Write-Host ""
Say "1. Uusi musta ikkuna aukeaa. Jos se kysyy jotain, paina Enter." "1. A new black window opens. If it asks something, press Enter." "White"
Say "2. Selain aukeaa. Valitse Google-tilisi (sama kuin Gmail)." "2. Your browser opens. Pick your Google account (the same as Gmail)." "White"
Say "3. Paina 'Salli' / 'Allow' / 'Sign in'." "3. Press 'Allow' / 'Sign in'." "White"
Say "4. Palaa tähän ikkunaan. Se huomaa kirjautumisen itse." "4. Come back to this window. It notices the sign-in by itself." "White"
Write-Host ""
Say "Jos selain ei aukea: katso mustaa ikkunaa. Siinä voi olla linkki:" "If the browser doesn't open: look at the black window. It may show a link:" "Yellow"
Say "pidä Ctrl pohjassa ja klikkaa linkkiä." "hold Ctrl and click the link." "Yellow"
Write-Host ""
if (-not $FromInstaller) { Read-Host "  Paina Enter aloittaaksesi / Press Enter to start" | Out-Null }

$work = Join-Path (Split-Path -Parent $PSScriptRoot) "jarvis\antigravity"     # <install folder>\jarvis\antigravity
New-Item -ItemType Directory -Force $work | Out-Null
$proc = Start-Process $Agy -WorkingDirectory $work -PassThru
$until = (Get-Date).AddMinutes($WaitMinutes)
$dots = 0
while ((Get-Date) -lt $until) {
    Start-Sleep -Seconds 2
    if (Signed-In) { break }
    if ($proc.HasExited) { break }
    $dots++
    if ($dots % 15 -eq 0) { Say "...odotan kirjautumista" "...waiting for the sign-in" "DarkGray" }
}
Start-Sleep -Seconds 2
if (-not $proc.HasExited) { try { Stop-Process -Id $proc.Id -Force } catch {} }

Write-Host ""
if (Signed-In) {
    Say "HIENOA! Kirjautuminen onnistui." "GREAT! The sign-in worked." "Green"
    Finish 0
}
Say "Kirjautuminen ei vielä onnistunut." "The sign-in didn't work yet." "Yellow"
Say "Kokeile uudelleen: Käynnistä-valikko > 'Jarvis - Google sign-in'." "Try again: Start menu > 'Jarvis - Google sign-in'." "Yellow"
Finish 1
