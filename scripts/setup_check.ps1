# Checks everything capcut-agent needs. Run from the skill folder:
#   powershell -ExecutionPolicy Bypass -File scripts\setup_check.ps1 [-Python <path to python.exe>]
param([string]$Python = "")
$bad = 0
function Report($name, $ok, $detail) {
  if ($ok) { Write-Host ("OK       {0,-24} {1}" -f $name, $detail) -ForegroundColor Green }
  else { Write-Host ("MISSING  {0,-24} {1}" -f $name, $detail) -ForegroundColor Red; $script:bad++ }
}
if (-not $Python) { $Python = "python" }
$v = $null
try { $v = & $Python --version 2>$null | Select-Object -First 1 } catch {}
Report "Python 3.10+" ($v -match "Python 3\.(1[0-9])") $(if ($v) { $v } else { "install it from python.org, or pass -Python <path>" })
if ($v) {
  # the settings know which Python, ffmpeg and folders the scripts will really use
  $s = @{}
  & $Python -X utf8 (Join-Path $PSScriptRoot "settings.py") | ForEach-Object { if ($_ -match "^(\S+)\s+(.+)$") { $s[$matches[1]] = $matches[2].Trim() } }
  $run = $s["PY"]
  foreach ($m in @("numpy", "PIL", "faster_whisper", "shazamio", "yt_dlp", "yt_dlp_ejs")) {
    $ok = $false
    try { & $run -W ignore -c "import importlib.util as u, sys; sys.exit(u.find_spec('$m') is None)" 2>$null; $ok = $LASTEXITCODE -eq 0 } catch {}
    Report "  python: $m" $ok $(if ($ok) { "found" } else { "python -m pip install -r requirements.txt" })
  }
  foreach ($t in @("FF", "FFPROBE", "NODE")) {
    $o = $null
    try { $o = & $s[$t] $(if ($t -eq "NODE") { "--version" } else { "-version" }) 2>$null | Select-Object -First 1 } catch {}
    Report @{ FF = "ffmpeg"; FFPROBE = "ffprobe"; NODE = "Node.js" }[$t] ([bool]$o) $(if ($o) { "$o".Substring(0, [Math]::Min(40, "$o".Length)) } else { "not on PATH (or set it in config.json)" })
  }
  # the previews hand ffmpeg its filters in a file, which needs ffmpeg 7 or newer
  $t = [IO.Path]::GetTempFileName(); Set-Content -LiteralPath $t -Value "color=black:s=16x16:d=0.1[o]" -Encoding ascii
  $ok = $false
  try { & $s["FF"] -v error "-/filter_complex" $t -map "[o]" -f null - 2>$null; $ok = $LASTEXITCODE -eq 0 } catch {}
  Remove-Item -LiteralPath $t
  Report "  ffmpeg 7 or newer" $ok $(if ($ok) { "yes" } else { "this ffmpeg is too old for the previews: install a newer one" })
  $d = $s["DRAFTS"]
  Report "CapCut projects folder" (Test-Path -LiteralPath $d) $d
  $n = $s["DRAFT"]
  $ok = $n -and (Test-Path -LiteralPath (Join-Path (Join-Path $d $n) "draft_content.json"))
  Report "your CapCut project" ([bool]$ok) $(if ($ok) { $n } elseif ($n) { "no project called '$n' in that folder" } else { "put draft_name in config.json (python scripts\settings.py --init)" })
  $lib = $s["LIBRARY"]
  $c = 0
  if (Test-Path -LiteralPath $lib) { $c = @(Get-ChildItem -LiteralPath $lib -File | Where-Object { $_.Extension -match "^\.(mp3|wav|m4a|aac|ogg|flac|mp4|mov|webm)$" }).Count }
  if ($c) { Report "media library" $true "$c sound files" } else { Write-Host ("note     {0,-24} {1}" -f "media library", "empty: add your music and effects to $lib") -ForegroundColor Yellow }
}
if (Get-Process CapCut -ErrorAction SilentlyContinue) { Write-Host "note     CapCut is open: close it before the agent saves" -ForegroundColor Yellow }
if ($bad -eq 0) { Write-Host "`nAll set." -ForegroundColor Green } else { Write-Host "`n$bad item(s) missing: see SETUP.md." -ForegroundColor Yellow; exit 1 }
