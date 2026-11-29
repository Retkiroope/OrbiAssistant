# Jarvis installer (the shared Jarvis). Started by Install-Jarvis.bat (double-click).
# Installs: Jarvis (to %LOCALAPPDATA%\Jarvis; an older %LOCALAPPDATA%\JarvisFree is moved there), Python 3.11, Jarvis's Python packages, the Antigravity CLI,
# shortcuts (Desktop + Start menu), then the Google sign-in. Safe to run again (repairs / updates; keeps chats).
#
# Test options (not for the family):
#   -DryRun            only print what would be done
#   -InstallDir <dir>  install somewhere else
#   -ShortcutDir <dir> put the shortcuts there instead of Desktop / Start menu
#   -SkipPython -SkipPackages -SkipVoice -SkipAntigravity -InstallOpenCode -InstallClaude -InstallLocalAI -LocalAIModel <tag> -SkipSignIn -NoStart -NoPause
param(
    [switch]$DryRun,
    [string]$InstallDir = (Join-Path $env:LOCALAPPDATA "Jarvis"),
    [string]$ShortcutDir = "",
    [switch]$SkipPython, [switch]$SkipPackages, [switch]$SkipVoice,
    [switch]$SkipAntigravity, [switch]$InstallOpenCode, [switch]$InstallClaude,
    [switch]$InstallLocalAI, [string]$LocalAIModel = "qwen2.5:3b",
    [switch]$SkipSignIn, [switch]$NoStart, [switch]$NoPause
)
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch {}
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$Here    = Split-Path -Parent $MyInvocation.MyCommand.Path     # ...\files\installer
$Files   = Split-Path -Parent $Here                             # ...\files
$PyDir   = Join-Path $env:LOCALAPPDATA "Programs\Python\Python311"
$Py      = Join-Path $PyDir "python.exe"
$Agy     = Join-Path $env:LOCALAPPDATA "agy\bin\agy.exe"
$PyUrl   = "https://www.python.org/ftp/python/3.11.9/python-3.11.9-amd64.exe"
$AgyUrl  = "https://antigravity.google/cli/install.ps1"
$Keep    = @("config.json", "chats.json", "memory.json", "word_fixes.json", "usage.json")   # the user's own data
$script:Step = 0
$Total   = 6

function Say($fi, $en, $color = "Gray") {
    Write-Host "  $fi" -ForegroundColor $color
    if ($en) { Write-Host "  $en" -ForegroundColor DarkGray }
}
function Head($fi, $en) {
    $script:Step++
    Write-Host ""
    Write-Host "  [$($script:Step)/$Total]  $fi" -ForegroundColor Green
    Write-Host "          $en" -ForegroundColor DarkGreen
}
function Ok($fi, $en) { Say "OK - $fi" "OK - $en" "Green" }
function Done-Pause {
    if (-not $NoPause) { Write-Host ""; Read-Host "  Paina Enter sulkeaksesi / Press Enter to close" | Out-Null }
}
function Fail($fi, $en) {
    Write-Host ""
    Say "VIRHE: $fi" "ERROR: $en" "Red"
    Say "Ota kuva tästä ikkunasta ja lähetä se sille, joka antoi sinulle Jarviksen." "Take a picture of this window and send it to the person who gave you Jarvis." "Yellow"
    Done-Pause
    exit 1
}
function Run($what, [scriptblock]$code) {
    if ($DryRun) { Say "(kuivaharjoitus) $what" "" "DarkYellow"; return }
    & $code
}

Clear-Host
Write-Host ""
Write-Host "  ==============================================" -ForegroundColor Green
Write-Host "        JARVIS  -  asennus  /  install" -ForegroundColor Green
Write-Host "  ==============================================" -ForegroundColor Green
Say "Tämä kestää noin 5-10 minuuttia. Älä sulje tätä ikkunaa." "This takes about 5-10 minutes. Don't close this window."
Say "Jos Windows kysyy 'Sallitaanko muutokset?', paina Kyllä." "If Windows asks 'Allow changes?', press Yes."
if ($DryRun) { Say "KUIVAHARJOITUS: mitään ei asenneta." "DRY RUN: nothing is installed." "Yellow" }

# ---------------------------------------------------------------- 1. Jarvis files
Head "Kopioidaan Jarvis" "Copying Jarvis"
$OldDir = Join-Path $env:LOCALAPPDATA "JarvisFree"          # older packages ("Jarvis Free") lived here
if (-not $PSBoundParameters.ContainsKey("InstallDir") -and (Test-Path $OldDir) -and -not (Test-Path $InstallDir)) {
    Run "move $OldDir to $InstallDir" {
        Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -and $_.CommandLine.IndexOf($OldDir, [StringComparison]::OrdinalIgnoreCase) -ge 0 } |
            ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
        Start-Sleep -Seconds 1
        Move-Item $OldDir $InstallDir
        foreach ($f in @("Jarvis Free.lnk", "Jarvis Free Pause key.lnk")) {    # old Startup links point at the old folder
            $l = Join-Path ([Environment]::GetFolderPath("Startup")) $f
            if (Test-Path $l) { Remove-Item $l -Force }
        }
    }
    Say "Vanha Jarvis siirretty uuteen kansioon (keskustelut säilyvät)." "Old Jarvis moved to the new folder (chats kept)."
}
$dst = Join-Path $InstallDir "jarvis"
Say "Kansio: $InstallDir" "Folder: $InstallDir"
Run "copy files to $InstallDir" {
    New-Item -ItemType Directory -Force $dst | Out-Null
    Get-ChildItem (Join-Path $Files "jarvis") -Force | ForEach-Object {
        $target = Join-Path $dst $_.Name
        if ($Keep -contains $_.Name -and (Test-Path $target)) { return }      # keep the user's chats / settings
        Copy-Item $_.FullName $target -Recurse -Force
    }
    $sh = Join-Path $InstallDir "shared"
    if (Test-Path $sh) { Remove-Item $sh -Recurse -Force }
    if (Test-Path (Join-Path $Files "shared")) {
        Copy-Item (Join-Path $Files "shared") $sh -Recurse -Force
    }
    $ins = Join-Path $InstallDir "installer"
    if (Test-Path $ins) { Remove-Item $ins -Recurse -Force }
    Copy-Item $Here $ins -Recurse -Force
    Get-ChildItem $InstallDir -Recurse -File | Unblock-File      # no "downloaded from the internet" warnings
}
Ok "Jarvis kopioitu" "Jarvis copied"

# ---------------------------------------------------------------- 2. Python
Head "Python (ohjelma, jolla Jarvis toimii)" "Python (the program Jarvis runs on)"
if ($SkipPython) { Say "ohitettu" "skipped" }
elseif (Test-Path $Py) { Ok "Python on jo asennettu" "Python is already installed" }
else {
    $winget = Get-Command winget -ErrorAction SilentlyContinue
    if ($winget) {
        Say "Asennetaan Python (winget)..." "Installing Python (winget)..."
        Run "winget install Python 3.11" {
            & winget install -e --id Python.Python.3.11 --scope user --silent --accept-package-agreements --accept-source-agreements | Out-Host
        }
    }
    if (-not $DryRun -and -not (Test-Path $Py)) {
        Say "Ladataan Python python.org-sivulta..." "Downloading Python from python.org..."
        $exe = Join-Path $env:TEMP "python-3.11.9-amd64.exe"
        try { Invoke-WebRequest $PyUrl -OutFile $exe -UseBasicParsing } catch { Fail "Pythonin lataus epäonnistui. Onko netti päällä?" "Python download failed. Is the internet on?" }
        $p = Start-Process $exe -ArgumentList "/quiet InstallAllUsers=0 PrependPath=1 Include_test=0 Include_launcher=0" -Wait -PassThru
        Remove-Item $exe -ErrorAction SilentlyContinue
        if (-not (Test-Path $Py)) { Fail "Python ei asentunut (koodi $($p.ExitCode))." "Python did not install (code $($p.ExitCode))." }
    }
    Ok "Python asennettu" "Python installed"
}

# ---------------------------------------------------------------- 3. Python packages
Head "Jarviksen osat (puhe, ääni, ikkuna)" "Orbi parts (UI, core, optional voice)"
if ($SkipPackages) { Say "ohitettu" "skipped" }
else {
    $pyExe = if (Test-Path $Py) { $Py } else { "python" }
    if ($SkipVoice) {
        & $pyExe -c "import webview, psutil, pycaw, comtypes, PIL, requests, anthropic" 2>$null
    } else {
        & $pyExe -c "import webview, speech_recognition, pyaudio, edge_tts, pygame, pyttsx3, psutil, pycaw, comtypes, PIL, requests, anthropic" 2>$null
    }
    $have = ($LASTEXITCODE -eq 0)
}
if (-not $SkipPackages -and $have) { Ok "Osat on jo asennettu" "The parts are already installed" }    # never changes versions another Jarvis uses
elseif (-not $SkipPackages) {
    Say "Tämä on pisin vaihe, odota rauhassa..." "This is the longest step, please wait..."
    Run "pip install packages" {
        & $pyExe -m pip install --upgrade pip --disable-pip-version-check -q 2>&1 | Out-Null
        if ($SkipVoice) {
            & $pyExe -m pip install pywebview psutil pycaw comtypes pillow requests anthropic --disable-pip-version-check -q 2>&1 | Out-Host
        } else {
            & $pyExe -m pip install -r (Join-Path $dst "requirements.txt") --disable-pip-version-check -q 2>&1 | Out-Host
        }
        if ($LASTEXITCODE -ne 0) { Fail "Osien asennus epäonnistui." "Installing the parts failed." }
    }
    Ok "Osat asennettu" "Parts installed"
}
if ($SkipVoice -and -not $DryRun) {
    $cfgPath = Join-Path $dst "config.json"
    if (Test-Path $cfgPath) {
        try {
            $c = Get-Content $cfgPath -Raw -Encoding UTF8 | ConvertFrom-Json
            $c | Add-Member -NotePropertyName "text_only" -NotePropertyValue $true -Force
            $c | Add-Member -NotePropertyName "voice_muted" -NotePropertyValue $true -Force
            $c | ConvertTo-Json -Depth 10 | Set-Content $cfgPath -Encoding UTF8
        } catch {}
    }
}

# ---------------------------------------------------------------- 4. AI Tools (optional)
Head "Tekoälytyökalut" "AI tools"
if ($SkipAntigravity) { Say "Antigravity: ohitettu" "Antigravity: skipped" }
elseif (Test-Path $Agy) { Ok "Antigravity on jo asennettu" "Antigravity is already installed" }
else {
    Run "irm $AgyUrl | iex" {
        & powershell -NoProfile -ExecutionPolicy Bypass -Command "irm $AgyUrl | iex" | Out-Host
        if (-not (Test-Path $Agy)) { Say "Antigravity ei asentunut (voit asentaa sen myöhemmin)." "Antigravity did not install (you can set it up later)." "Yellow" }
        else { Ok "Antigravity asennettu" "Antigravity installed" }
    }
}
if ($InstallOpenCode) {
    Run "install OpenCode" {
        if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
            if (Get-Command winget -ErrorAction SilentlyContinue) {
                winget install -e --id OpenJS.NodeJS.LTS --scope user --accept-package-agreements --accept-source-agreements | Out-Host
                $env:Path += ";" + $env:ProgramFiles + "\nodejs;" + $env:LOCALAPPDATA + "\Programs\nodejs"
            }
        }
        if (Get-Command npm -ErrorAction SilentlyContinue) {
            npm install -g opencode-ai | Out-Host
            Ok "OpenCode asennettu" "OpenCode installed"
        } else {
            Say "OpenCode: npm puuttuu (voit asentaa sen Orbin asetuksista)." "OpenCode: npm not found (you can install it from Orbi Settings)." "Yellow"
        }
    }
}
if ($InstallClaude) {
    Run "install Claude Code" {
        & powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://claude.ai/install.ps1 | iex" | Out-Host
        Ok "Claude Code asennettu" "Claude Code installed"
    }
}

# Optional Local AI (Ollama + small local model) - DEFAULT OFF
$wantLocalAI = [bool]$InstallLocalAI
if (-not $wantLocalAI -and -not $NoPause -and -not $DryRun) {
    Write-Host ""
    Say "Valinnainen: Paikallinen tekoäly (Ollama + $LocalAIModel, ~1.9 Gt)." "Optional: Local AI (Ollama + $LocalAIModel, ~1.9 GB) for smarter offline commands." "Cyan"
    Say "Oletuksena POIS. Voit asentaa sen myöhemmin Orbin Asetuksista (AI & PC)." "Default is OFF. You can also install it anytime later in Orbi Settings (AI & PC)."
    $ans = Read-Host "  Asennetaanko paikallinen tekoäly nyt? / Install Local AI now? [y/N]"
    if ($ans -match '^(y|yes|k|kyll)') { $wantLocalAI = $true }
}
if ($wantLocalAI) {
    Run "install Local AI (Ollama + $LocalAIModel)" {
        $ollamaExe = (Get-Command ollama -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source -First 1)
        if (-not $ollamaExe) {
            foreach ($cand in @((Join-Path $env:LOCALAPPDATA "Programs\Ollama\ollama.exe"), (Join-Path $env:ProgramFiles "Ollama\ollama.exe"))) {
                if (Test-Path $cand) { $ollamaExe = $cand; break }
            }
        }
        if (-not $ollamaExe) {
            Say "Asennetaan Ollama..." "Installing Ollama..."
            if (Get-Command winget -ErrorAction SilentlyContinue) {
                & winget install -e --id Ollama.Ollama --silent --accept-package-agreements --accept-source-agreements | Out-Host
            }
            foreach ($cand in @((Join-Path $env:LOCALAPPDATA "Programs\Ollama\ollama.exe"), (Join-Path $env:ProgramFiles "Ollama\ollama.exe"))) {
                if (Test-Path $cand) { $ollamaExe = $cand; break }
            }
            if (-not $ollamaExe) {
                $olSetup = Join-Path $env:TEMP "OllamaSetup.exe"
                try {
                    Invoke-WebRequest "https://ollama.com/download/OllamaSetup.exe" -OutFile $olSetup -UseBasicParsing
                    Start-Process $olSetup -ArgumentList "/VERYSILENT /NORESTART" -Wait
                    Remove-Item $olSetup -ErrorAction SilentlyContinue
                } catch {
                    Say "Ollaman lataus epäonnistui (voit asentaa sen myöhemmin Asetuksista)." "Ollama download failed (you can install it later in Settings)." "Yellow"
                }
                foreach ($cand in @((Join-Path $env:LOCALAPPDATA "Programs\Ollama\ollama.exe"), (Join-Path $env:ProgramFiles "Ollama\ollama.exe"))) {
                    if (Test-Path $cand) { $ollamaExe = $cand; break }
                }
            }
        }
        if ($ollamaExe) {
            try { Start-Process $ollamaExe -ArgumentList "serve" -WindowStyle Hidden -ErrorAction SilentlyContinue } catch {}
            Start-Sleep -Seconds 2
            Say "Ladataan paikallinen malli ($LocalAIModel)..." "Downloading local model ($LocalAIModel)..."
            & $ollamaExe pull $LocalAIModel | Out-Host
            if ($LASTEXITCODE -eq 0) {
                $cfgPath = Join-Path $dst "config.json"
                if (Test-Path $cfgPath) {
                    try {
                        $c = Get-Content $cfgPath -Raw -Encoding UTF8 | ConvertFrom-Json
                        $c | Add-Member -NotePropertyName "local_ai_enabled" -NotePropertyValue $true -Force
                        $c | Add-Member -NotePropertyName "local_ai_router" -NotePropertyValue $true -Force
                        $c | Add-Member -NotePropertyName "local_ai_model" -NotePropertyValue $LocalAIModel -Force
                        $c | ConvertTo-Json -Depth 10 | Set-Content $cfgPath -Encoding UTF8
                    } catch {}
                }
                Ok "Paikallinen tekoäly asennettu ($LocalAIModel)" "Local AI installed ($LocalAIModel)"
            } else {
                Say "Paikallisen mallin lataus epäonnistui (voit ladata sen Asetuksista)." "Local model download failed (you can finish it in Orbi Settings)." "Yellow"
            }
        }
    }
} else {
    Say "Paikallinen tekoäly: ohitettu (voit asentaa myöhemmin Asetuksista)" "Local AI: skipped (default off — install anytime in Settings > AI & PC)"
}

# ---------------------------------------------------------------- 5. Shortcuts
Head "Pikakuvakkeet (työpöytä ja Käynnistä-valikko)" "Shortcuts (desktop and Start menu)"
$desktop = if ($ShortcutDir) { $ShortcutDir } else { [Environment]::GetFolderPath("Desktop") }
$programs = if ($ShortcutDir) { $ShortcutDir } else { [Environment]::GetFolderPath("Programs") }
Run "shortcuts in $desktop and $programs" {
    New-Item -ItemType Directory -Force $desktop, $programs | Out-Null
    $ws = New-Object -ComObject WScript.Shell
    # Older packages were called "Jarvis Free": remove those shortcuts (same Jarvis, new name)
    foreach ($old in @((Join-Path $desktop "Jarvis Free.lnk"), (Join-Path $programs "Jarvis Free.lnk"),
                       (Join-Path $programs "Jarvis Free - Google sign-in.lnk"), (Join-Path $programs "Uninstall Jarvis Free.lnk"))) {
        if (Test-Path $old) { Remove-Item $old -Force }
    }
    # The shortcut is just "Jarvis". If a "Jarvis" shortcut of ANOTHER Jarvis is already there (the full Jarvis on
    # its maker's PC), it is never replaced: this one is then called "Jarvis (public)".
    $Name = "Jarvis"
    foreach ($l in @((Join-Path $desktop "Jarvis.lnk"), (Join-Path $programs "Jarvis.lnk"))) {
        if (Test-Path $l) {
            $old = $ws.CreateShortcut($l)
            $t = "$($old.TargetPath) $($old.Arguments)"
            if ($t.IndexOf($InstallDir, [StringComparison]::OrdinalIgnoreCase) -lt 0 -and $t -notmatch "\\JarvisFree\\") {
                $Name = "Jarvis (public)"
            }
        }
    }
    # own (hidden) taskbar ID "Jarvis.Public": never groups with a full Jarvis on the same PC
    & (Join-Path $dst "make_shortcut.ps1") -StartMenuDir $programs -Name $Name -AppIdOverride "Jarvis.Public" 6>$null | Out-Null
    Copy-Item (Join-Path $dst "$Name.lnk") (Join-Path $desktop "$Name.lnk") -Force
    $s = $ws.CreateShortcut((Join-Path $programs "$Name - Google sign-in.lnk"))
    $s.TargetPath = "powershell.exe"
    $s.Arguments = "-NoProfile -ExecutionPolicy Bypass -File `"$(Join-Path $InstallDir 'installer\signin.ps1')`""
    $s.WorkingDirectory = $InstallDir
    $s.IconLocation = (Join-Path $dst "icon.ico")
    $s.Description = "Kirjaudu Googleen Jarvista varten / Sign in to Google for Jarvis"
    $s.Save()
    # Uninstall: Start menu shortcut + Windows Settings > Apps entry (both run installer\uninstall.ps1)
    $un = "-NoProfile -ExecutionPolicy Bypass -File `"$(Join-Path $InstallDir 'installer\uninstall.ps1')`""
    $s = $ws.CreateShortcut((Join-Path $programs "Uninstall $Name.lnk"))
    $s.TargetPath = "powershell.exe"
    $s.Arguments = $un
    $s.WorkingDirectory = $env:TEMP
    $s.IconLocation = (Join-Path $dst "icon.ico")
    $s.Description = "Poista Jarvis / Uninstall Jarvis"
    $s.Save()
    if (-not $ShortcutDir) {
        $reg = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\JarvisPublic"
        Remove-Item "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\JarvisFree" -Recurse -ErrorAction SilentlyContinue
        New-Item -Path $reg -Force | Out-Null
        Set-ItemProperty $reg DisplayName $Name
        Set-ItemProperty $reg DisplayIcon (Join-Path $dst "icon.ico")
        Set-ItemProperty $reg Publisher "Jarvis"
        Set-ItemProperty $reg InstallLocation $InstallDir
        Set-ItemProperty $reg UninstallString "powershell.exe $un"
        Set-ItemProperty $reg NoModify 1 -Type DWord
        Set-ItemProperty $reg NoRepair 1 -Type DWord
    }
}
Ok "Jarvis-kuvake on nyt työpöydällä" "The Jarvis icon is now on your desktop"

# ---------------------------------------------------------------- 6. Google sign-in
Head "Kirjautuminen Google-tilillä" "Sign in with your Google account"
if ($SkipSignIn) { Say "ohitettu" "skipped" }
else {
    Run "sign-in" { & (Join-Path $InstallDir "installer\signin.ps1") -FromInstaller }
}

Write-Host ""
Write-Host "  ==============================================" -ForegroundColor Green
Say "VALMIS! Avaa Jarvis työpöydän Jarvis-kuvakkeesta." "DONE! Open Jarvis from the Jarvis icon on your desktop." "Green"
Write-Host "  ==============================================" -ForegroundColor Green
if (-not $NoStart -and -not $DryRun) {
    Start-Process (Join-Path $dst "Jarvis.exe") -WorkingDirectory $dst
}
Done-Pause
exit 0
