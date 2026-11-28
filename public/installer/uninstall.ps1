# Jarvis (public) uninstaller. Started by Uninstall-Jarvis.bat (in the package), Start menu > "Uninstall Jarvis",
# or Windows Settings > Apps > Jarvis > Uninstall.
# Always removes: Jarvis (%LOCALAPPDATA%\Jarvis, or an older JarvisFree, with its settings and chats), its shortcuts (Desktop, Start menu,
# Startup, Pause key), its saved keys (Credential Manager "Jarvis.Public/..."), its Apps-list entry.
# Asks first (default No) for things other programs may also use: Antigravity + its Google sign-in, Python 3.11 and
# Jarvis's Python packages, OpenCode + Node.js, Claude Code. The full "Jarvis" on the same PC is never touched.
#
# Test options (not for the family):
#   -DryRun            only print what would be done
#   -InstallDir <dir>  uninstall from somewhere else
#   -ShortcutDir <dir> shortcuts are there instead of Desktop / Start menu / Startup (test mode: saved keys and
#                      the Apps-list entry are left alone)
#   -Yes               answer yes to "remove Jarvis?" (the extra questions still default to No)
#   -NoPause
param(
    [switch]$DryRun,
    [string]$InstallDir = (Join-Path $env:LOCALAPPDATA "Jarvis"),
    [string]$ShortcutDir = "",
    [switch]$Yes, [switch]$NoPause, [switch]$Relaunched
)
$ErrorActionPreference = "Continue"
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch {}

$PyDir    = Join-Path $env:LOCALAPPDATA "Programs\Python\Python311"
$Py       = Join-Path $PyDir "python.exe"
$AgyDir   = Join-Path $env:LOCALAPPDATA "agy"
$Claude   = Join-Path $env:USERPROFILE ".local\bin\claude.exe"
$ClaudeData = Join-Path $env:USERPROFILE ".local\share\claude"
$RegKey   = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\JarvisPublic"
$OldRegKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\JarvisFree"
# an older "Jarvis Free" install that was never updated: uninstall that folder instead
if (-not $PSBoundParameters.ContainsKey("InstallDir") -and -not (Test-Path $InstallDir) -and
    (Test-Path (Join-Path $env:LOCALAPPDATA "JarvisFree"))) { $InstallDir = Join-Path $env:LOCALAPPDATA "JarvisFree" }

function Say($fi, $en, $color = "Gray") {
    Write-Host "  $fi" -ForegroundColor $color
    if ($en) { Write-Host "  $en" -ForegroundColor DarkGray }
}
function Done-Pause {
    if (-not $NoPause) { Write-Host ""; Read-Host "  Paina Enter sulkeaksesi / Press Enter to close" | Out-Null }
}
function Ask($fi, $en) {
    # yes = k / kyllä / y / yes / j. Anything else (or just Enter) = no.
    Write-Host ""
    Say $fi $en "White"
    $a = Read-Host "  (k = kyllä / y = yes, Enter = ei / no)"
    return ($a -match '^\s*(k|kyl|kyllä|kylla|y|yes|j|ja)\s*$')
}
function Run($what, [scriptblock]$code) {
    if ($DryRun) { Say "(kuivaharjoitus) $what" "" "DarkYellow"; return }
    try { & $code } catch { Say "  (ei onnistunut / failed: $what - $($_.Exception.Message))" "" "Yellow" }
}

# The script can't delete the folder it runs from: run a copy from TEMP instead.
$me = $MyInvocation.MyCommand.Path
if (-not $Relaunched -and -not $DryRun -and $me -and (Test-Path $InstallDir) -and
    $me.StartsWith((Resolve-Path $InstallDir).Path, [StringComparison]::OrdinalIgnoreCase)) {
    $tmp = Join-Path $env:TEMP "Jarvis-uninstall.ps1"
    Copy-Item $me $tmp -Force
    $args2 = @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "`"$tmp`"", "-Relaunched", "-InstallDir", "`"$InstallDir`"")
    if ($ShortcutDir) { $args2 += @("-ShortcutDir", "`"$ShortcutDir`"") }
    if ($Yes) { $args2 += "-Yes" }
    if ($NoPause) { $args2 += "-NoPause" }
    Start-Process powershell.exe -ArgumentList $args2
    exit 0
}

Clear-Host
Write-Host ""
Write-Host "  ==============================================" -ForegroundColor Yellow
Write-Host "      JARVIS FREE  -  poisto  /  uninstall" -ForegroundColor Yellow
Write-Host "  ==============================================" -ForegroundColor Yellow
if ($DryRun) { Say "KUIVAHARJOITUS: mitään ei poisteta." "DRY RUN: nothing is removed." "Yellow" }

if (-not $Yes -and -not (Ask "Poistetaanko Jarvis tältä koneelta? Myös sen asetukset ja keskustelut poistuvat." `
                             "Remove Jarvis from this computer? Its settings and chats are removed too.")) {
    Say "Mitään ei poistettu." "Nothing was removed." "Green"
    Done-Pause
    exit 0
}

# ---------------------------------------------------------------- the extra questions first (then it runs by itself)
$rmAgy = (Test-Path $AgyDir) -and (Ask "Poistetaanko myös Antigravity (Googlen tekoälyohjelma) ja sen Google-kirjautuminen? Jos jokin muu ohjelma käyttää sitä, vastaa ei." `
                                     "Also remove Antigravity (Google's AI program) and its Google sign-in? If another program uses it, answer no.")
$rmPy  = (Test-Path $Py) -and (Ask "Poistetaanko myös Python 3.11? Muut ohjelmat voivat tarvita sitä. Jos et ole varma, vastaa ei." `
                                  "Also remove Python 3.11? Other programs may need it. If you're not sure, answer no.")
$rmPkg = (-not $rmPy) -and (Test-Path $Py) -and (Ask "Poistetaanko Jarviksen Python-osat (puhe, ääni, ikkuna)? Jos et ole varma, vastaa ei." `
                                                    "Remove Jarvis's Python parts (speech, voice, window)? If you're not sure, answer no.")
$npm = Get-Command npm -ErrorAction SilentlyContinue
$hasOpc = $npm -and ((& npm ls -g opencode-ai --depth=0 2>$null) -match "opencode-ai")
$rmOpc = $hasOpc -and (Ask "Poistetaanko myös OpenCode (ilmaiset tekoälymallit)? Jos käytät sitä jo muualla tai haluat pitää sen, vastaa ei." `
                             "Also remove OpenCode (free AI models)? If you already use it outside Orbi or want to keep it, answer no.")
$hasNode = [bool](Get-Command winget -ErrorAction SilentlyContinue) -and
           ((& winget list -e --id OpenJS.NodeJS.LTS --accept-source-agreements 2>$null) -match "OpenJS.NodeJS.LTS")
$rmNode = $hasNode -and (Ask "Poistetaanko myös Node.js? Muut ohjelmat voivat tarvita sitä. Jos et ole varma, vastaa ei." `
                             "Also remove Node.js? Other programs may need it. If you're not sure, answer no.")
$rmClaude = (Test-Path $Claude) -and (Ask "Poistetaanko myös Claude Code? Jos käytät sitä jo muualla tai haluat pitää sen, vastaa ei." `
                                          "Also remove Claude Code? If you already use it outside Orbi or want to keep it, answer no.")

Write-Host ""
Say "Poistetaan..." "Removing..." "Green"

# ---------------------------------------------------------------- 1. close this Jarvis (only the one in its own folder)
$full = if (Test-Path $InstallDir) { (Resolve-Path $InstallDir).Path } else { $InstallDir }
Run "stop Jarvis" {
    Get-CimInstance Win32_Process | Where-Object {
        ($_.CommandLine -and $_.CommandLine.IndexOf($full, [StringComparison]::OrdinalIgnoreCase) -ge 0) -or
        ($_.ExecutablePath -and $_.ExecutablePath.StartsWith($full, [StringComparison]::OrdinalIgnoreCase))
    } | Where-Object { $_.ProcessId -ne $PID } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Start-Sleep -Seconds 1
}

# ---------------------------------------------------------------- 2. shortcuts
$desktop  = if ($ShortcutDir) { $ShortcutDir } else { [Environment]::GetFolderPath("Desktop") }
$programs = if ($ShortcutDir) { $ShortcutDir } else { [Environment]::GetFolderPath("Programs") }
$startup  = if ($ShortcutDir) { $ShortcutDir } else { [Environment]::GetFolderPath("Startup") }
$links = @()
foreach ($n in @("Jarvis", "Jarvis (public)", "Jarvis (shared)", "Jarvis Free")) {        # "Jarvis Free" = older packages
    $links += @((Join-Path $desktop "$n.lnk"), (Join-Path $programs "$n.lnk"), (Join-Path $programs "$n - Google sign-in.lnk"),
                (Join-Path $programs "Uninstall $n.lnk"), (Join-Path $startup "$n.lnk"), (Join-Path $startup "$n Pause key.lnk"))
}
$ws = New-Object -ComObject WScript.Shell
foreach ($l in $links) {
    if (-not (Test-Path $l)) { continue }
    # Only shortcuts that point into THIS Jarvis's folder: a full Jarvis's "Jarvis.lnk" on the same PC stays.
    $sc = $ws.CreateShortcut($l)
    if ("$($sc.TargetPath) $($sc.Arguments) $($sc.WorkingDirectory)".IndexOf($full, [StringComparison]::OrdinalIgnoreCase) -lt 0) { continue }
    Run "delete $l" { Remove-Item $l -Force }
}
Say "OK - pikakuvakkeet poistettu" "OK - shortcuts removed" "Green"

# ---------------------------------------------------------------- 3. saved keys (only this Jarvis's: "Jarvis.Public", older "Jarvis.Free" / "Jarvis.Plus")
$targets = if ($ShortcutDir) { @() } else { (cmdkey /list 2>$null) | ForEach-Object { if ($_ -match "target=((Jarvis\.Public|Jarvis\.Free|Jarvis\.Plus)/\S+)") { $Matches[1] } } }
foreach ($tg in $targets) { Run "delete key $tg" { cmdkey "/delete:$tg" | Out-Null } }
Say "OK - tallennetut avaimet poistettu ($(@($targets).Count))" "OK - saved keys removed ($(@($targets).Count))" "Green"

# ---------------------------------------------------------------- 4. Apps list entry
foreach ($k in @($RegKey, $OldRegKey)) {
    if (-not $ShortcutDir -and (Test-Path $k)) { Run "remove Apps entry" { Remove-Item $k -Recurse -Force } }
}

# ---------------------------------------------------------------- 5. extras the user said yes to (before the folder: needs requirements.txt)
$req = Join-Path $InstallDir "jarvis\requirements.txt"
if ($rmPkg -and (Test-Path $req)) {
    Run "pip uninstall Jarvis's packages" {
        $names = Get-Content $req | ForEach-Object { ($_ -split "[=<>;\s]")[0] } | Where-Object { $_ }
        & $Py -m pip uninstall -y -q @names 2>&1 | Out-Null
    }
    Say "OK - Jarviksen Python-osat poistettu" "OK - Jarvis's Python parts removed" "Green"
}
if ($rmAgy) {
    Run "remove Antigravity" {
        Get-Process agy -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
        Remove-Item $AgyDir -Recurse -Force
        cmdkey "/delete:gemini:antigravity" 2>$null | Out-Null
    }
    Say "OK - Antigravity poistettu" "OK - Antigravity removed" "Green"
}
if ($rmOpc) {
    Run "npm uninstall -g opencode-ai" { & npm uninstall -g opencode-ai 2>&1 | Out-Null }
    Say "OK - OpenCode poistettu" "OK - OpenCode removed" "Green"
}
if ($rmNode) {
    Run "winget uninstall Node.js" { & winget uninstall -e --id OpenJS.NodeJS.LTS --silent 2>&1 | Out-Host }
    Say "OK - Node.js poistettu" "OK - Node.js removed" "Green"
}
if ($rmClaude) {
    Run "remove Claude Code" {
        Get-Process claude -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
        Remove-Item $Claude -Force
        if (Test-Path $ClaudeData) { Remove-Item $ClaudeData -Recurse -Force }
    }
    Say "OK - Claude Code poistettu" "OK - Claude Code removed" "Green"
}
if ($rmPy) {
    Run "uninstall Python 3.11" {
        if (Get-Command winget -ErrorAction SilentlyContinue) {
            & winget uninstall -e --id Python.Python.3.11 --silent 2>&1 | Out-Host
        }
        if (Test-Path $Py) {
            Say "Pythonia ei saatu poistettua automaattisesti. Poista se: Asetukset > Sovellukset > Python 3.11." `
                "Python could not be removed automatically. Remove it: Settings > Apps > Python 3.11." "Yellow"
        }
    }
}

# ---------------------------------------------------------------- 6. the Jarvis folder (settings, chats, everything)
if (Test-Path $InstallDir) {
    Run "delete $InstallDir" {
        for ($i = 0; $i -lt 5 -and (Test-Path $InstallDir); $i++) {
            Remove-Item $InstallDir -Recurse -Force -ErrorAction SilentlyContinue
            if (Test-Path $InstallDir) { Start-Sleep -Seconds 2 }
        }
        if (Test-Path $InstallDir) {
            Say "Kansiota ei saatu kokonaan poistettua (onko Jarvis vielä auki?). Poista se itse: $InstallDir" `
                "The folder could not be fully removed (is Jarvis still open?). Delete it yourself: $InstallDir" "Yellow"
        }
    }
}

Write-Host ""
Write-Host "  ==============================================" -ForegroundColor Green
Say "VALMIS! Jarvis on poistettu." "DONE! Jarvis has been removed." "Green"
Write-Host "  ==============================================" -ForegroundColor Green
Done-Pause
exit 0
