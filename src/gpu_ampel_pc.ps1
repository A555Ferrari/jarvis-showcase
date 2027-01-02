# Runs on the desktop PC over SSH (started by gpu_ampel.py), nothing is installed there.
# Every 8 s: "SPIEL <name>" for the largest process from a game folder, "SPIEL -" if none is running.
$ErrorActionPreference='SilentlyContinue'
[Console]::OutputEncoding=New-Object System.Text.UTF8Encoding $false
$orte='\\steamapps\\common\\|\\Epic Games\\|\\XboxGames\\|\\Riot Games\\|\\GOG Games\\|\\Rockstar Games\\|\\EA Games\\|\\Ubisoft Game Launcher\\games\\|\\\.minecraft\\|\\PrismLauncher\\|\\ModrinthApp\\|MinecraftUWP|MinecraftLauncher\\runtime|^D:\\games\\'
$nicht='launcher|crash|helper|webhelper|service|setup|redist|wallpaper|ui32|ui64|steamvr|vrserver|overlay|updater|anticheat|EasyAntiCheat|BEService|RiotClient|vgtray|vgc|EpicWebHelper|UnrealCEFSubProcess'
while($true){
  $s=Get-Process | Where-Object { $_.Path -and $_.Path -match $orte -and $_.Path -notmatch 'wallpaper_engine' -and $_.ProcessName -notmatch $nicht } | Sort-Object WorkingSet64 -Descending | Select-Object -First 1
  if($s){ [Console]::Out.WriteLine('SPIEL '+$s.ProcessName) } else { [Console]::Out.WriteLine('SPIEL -') }
  [Console]::Out.Flush()
  Start-Sleep -Seconds 8
}
