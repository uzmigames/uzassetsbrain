<#
Installs everything UzAssetsBrain needs, inside this folder where it can be:
    powershell -ExecutionPolicy Bypass -File setup/install.ps1 [-Props3D] [-Creatures3D] [-Update] [-SessionOnly]

  (nothing)      programs that are missing (winget), UzToolbox and UzCatalog, UzPainter, Python packages, the Blender bridge, .env, the skills for Codex. About 10 GB with the C++ compiler.
  -Props3D       also TRELLIS.2: props from one picture, on an NVIDIA card (18 GB)
  -Creatures3D   also Direct3D-V3: creatures from four views (33 GB more); brings -Props3D with it
  -Update        pulls and builds UzToolbox and UzPainter again
  -SessionOnly   for a trial: no variables for the user, no add-on in Blender, the packages of the system's Python are only looked up, not installed

Run it as often as you like: what is there is left alone. A step that fails does not stop the others; the summary names it. Windows may ask for permission while a program is installed: only the owner can say yes.
#>
param([switch]$Props3D, [switch]$Creatures3D, [switch]$Update, [switch]$SessionOnly)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$Failed = New-Object System.Collections.ArrayList
$env:PYTHONUTF8 = '1'

$ZigVersion = '0.15.2'                                    # UzPainter builds with this one and no other
$ZigUrl = "https://ziglang.org/download/$ZigVersion/zig-x86_64-windows-$ZigVersion.zip"
$ZigHash = '3a0ed1e8799a2f8ce2a6e6290a9ff22e6906f8227865911fb7ddedc3cc14cb0c'
$BlenderVersion = '5.2.2'
$BridgeCommit = '60d2a31b4632a7bc178f3dd636f7e68dfb5c8ae4'  # add-on and server of MCP for Blender that were tried together
$BridgeVersion = '2.1.3'

function Step($Name, [scriptblock]$Do) {
    Write-Host "`n== $Name" -ForegroundColor Cyan
    $t = Get-Date
    try { & $Do; Write-Host ("   done, {0:n0} s" -f ((Get-Date) - $t).TotalSeconds) }
    catch { [void]$Failed.Add("${Name}: $($_.Exception.Message)"); Write-Host "   FAILED: $($_.Exception.Message)" -ForegroundColor Red }
}

function Run($Program) {                                  # a program that ends with another code than 0 is a failure
    & $Program @args | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "$Program ended with code $LASTEXITCODE" }
}

function Has($Name) { [bool](Get-Command $Name -ErrorAction SilentlyContinue) }

function Read-Path {                                      # what winget has just put into PATH, without a new terminal
    $parts = @([Environment]::GetEnvironmentVariable('Path', 'Machine'), [Environment]::GetEnvironmentVariable('Path', 'User'), $env:Path) -join ';' -split ';'
    $env:Path = ($parts | Where-Object { $_ } | Select-Object -Unique) -join ';'
}

function Get-Program($Id) {
    if (-not (Has winget)) { throw "winget is missing: install 'App Installer' from the Microsoft Store" }
    Run winget install -e --id $Id --silent --accept-source-agreements --accept-package-agreements @args
    Read-Path
}

function Set-Place($Name, $Value) {                       # only for a program that does not lie in its usual place
    Set-Item "env:$Name" $Value
    if (-not $SessionOnly) { [Environment]::SetEnvironmentVariable($Name, $Value, 'User') }
    Write-Host "   $Name = $Value"
}

function Test-Compiler {
    $where = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
    (Test-Path $where) -and [bool](& $where -products * -version '[17.0,18.0)' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath)
}

function Test-Python {
    if (-not (Has python)) { return $false }
    $ErrorActionPreference = 'Continue'                   # the shortcut of the Microsoft Store writes an error, which must not end the script
    & python -c "import sys; sys.exit(sys.version_info[:2] not in ((3, 12), (3, 13)))" 2>$null
    return $LASTEXITCODE -eq 0
}

function Get-Source($Url, $Folder, $Commit) {
    if (-not (Test-Path "$Folder/.git")) { Run git clone $Url $Folder }
    elseif ($Update -and -not $Commit) { Run git -C $Folder pull --ff-only }
    if ($Commit) { Run git -C $Folder checkout --quiet $Commit }
}

# ---------------------------------------------------------------- programs

Step 'Programs' {
    if (-not (Has git) -or -not (Test-Path "$env:ProgramFiles\Git\bin\bash.exe")) { Get-Program Git.Git }
    if (-not (Test-Python)) { Get-Program Python.Python.3.13 }
    if (-not (Has cmake)) { Get-Program Kitware.CMake }
    if (-not (Has uv)) { Get-Program astral-sh.uv }
    if (-not (Has npx)) { Get-Program OpenJS.NodeJS.LTS }
    if (-not (Test-Python)) { throw 'python is not 3.12 or 3.13: put Python 3.13 first in PATH and run this again' }
}

Step 'C++ compiler (Visual Studio 2022 Build Tools)' {
    if (-not (Test-Compiler)) {
        Get-Program Microsoft.VisualStudio.2022.BuildTools --override '--wait --passive --norestart --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended'
        if (-not (Test-Compiler)) { throw 'the compiler is still not there; if Windows asks for a restart, restart and run this again' }
    }
}

Step 'Blender' {
    $usual = "$env:ProgramFiles\Blender Foundation\Blender 5.2\blender.exe"
    if ($env:UZ_BLENDER -and (Test-Path $env:UZ_BLENDER)) { Write-Host "   $env:UZ_BLENDER"; return }
    if (-not (Test-Path $usual)) {
        $newer = Get-Item "$env:ProgramFiles\Blender Foundation\Blender 5.[3-9]\blender.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($newer) { Set-Place UZ_BLENDER $newer.FullName; return }
        $steam = (Get-ItemProperty 'HKCU:\Software\Valve\Steam' -ErrorAction SilentlyContinue).SteamPath
        $list = if ($steam) { "$steam\steamapps\libraryfolders.vdf" }
        $places = if ($list -and (Test-Path $list)) { Select-String -Path $list -Pattern '"path"\s+"([^"]+)"' | ForEach-Object { $_.Matches[0].Groups[1].Value.Replace('\\', '\') + '\steamapps\common\Blender\blender.exe' } }
        foreach ($place in $places) {
            if ((Test-Path $place) -and ((& $place --version | Select-Object -First 1) -match 'Blender 5\.[2-9]')) { Set-Place UZ_BLENDER $place; return }
        }
        Get-Program BlenderFoundation.Blender --version $BlenderVersion
    }
    if (-not (Test-Path $usual)) { throw "Blender 5.2 is not in $usual; set UZ_BLENDER to its blender.exe" }
}

Step 'Unreal Engine 5.9 (only looked for)' {
    $usual = "$env:ProgramFiles\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe"
    if ((Test-Path $usual) -or ($env:UZ_UNREAL_EDITOR -and (Test-Path $env:UZ_UNREAL_EDITOR))) { Write-Host '   found'; return }
    $list = "$env:ProgramData\Epic\UnrealEngineLauncher\LauncherInstalled.dat"
    if (Test-Path $list) {
        $one = (Get-Content $list -Raw | ConvertFrom-Json).InstallationList | Where-Object { $_.AppName -eq 'UE_5.9' } | Select-Object -First 1
        if ($one) { Set-Place UZ_UNREAL_EDITOR (Join-Path $one.InstallLocation 'Engine\Binaries\Win64\UnrealEditor.exe'); return }
    }
    Write-Host '   not found. It is only needed for the engine stage; the owner installs it with the Epic Games Launcher.'
}

# ---------------------------------------------------------------- our tools

Step 'UzToolbox and UzCatalog' {
    if ($Update -or -not (Test-Path Toolbox/out/Release/uzasset_rig.dll) -or -not (Test-Path Toolbox/out/catalog/Release/UzCatalog.exe)) {
        Get-Source https://github.com/uzmigames/uztoolbox.git Toolbox
        Run cmake -S Toolbox -B Toolbox/out -G 'Visual Studio 17 2022' -A x64 -DBUILD_TESTING=OFF
        Run cmake --build Toolbox/out --config Release --parallel
        Run cmake -S Toolbox/catalog -B Toolbox/out/catalog -G 'Visual Studio 17 2022' -A x64 -DBUILD_TESTING=OFF
        Run cmake --build Toolbox/out/catalog --config Release --parallel
    }
    Run ./Toolbox/out/Release/UzAsset3D.exe --version
}

Step 'UzPainter' {
    if ($Update -or -not (Test-Path Tools/uzpainter/zig-out/bin/UzPainter.exe)) {
        $zig = Join-Path $Root "Tools/zig-x86_64-windows-$ZigVersion/zig.exe"   # its own copy: a zig of the owner's other projects is not touched
        if (-not (Test-Path $zig)) {
            New-Item -ItemType Directory -Force Tools | Out-Null
            $ProgressPreference = 'SilentlyContinue'
            Invoke-WebRequest $ZigUrl -OutFile Tools/zig.zip -UseBasicParsing
            if ((Get-FileHash Tools/zig.zip -Algorithm SHA256).Hash -ne $ZigHash) { Remove-Item Tools/zig.zip; throw 'the download of zig does not have the published hash' }
            Expand-Archive Tools/zig.zip Tools -Force
            Remove-Item Tools/zig.zip
        }
        Get-Source https://github.com/uzmigames/uzpainter.git Tools/uzpainter
        Push-Location Tools/uzpainter
        try { Run $zig build painter -Doptimize=ReleaseFast } finally { Pop-Location }      # without ReleaseFast a 4K export takes more than 20 minutes
    }
}

# ---------------------------------------------------------------- Python

Step 'Python packages' {
    if ($SessionOnly) { Run python -m pip install --disable-pip-version-check --dry-run -r setup/requirements.txt; return }
    Run python -m pip install --disable-pip-version-check --quiet -r setup/requirements.txt
}

Step 'Python of the mesh tools' {
    if (-not (Test-Path Tools/mesh-venv/Scripts/python.exe)) { Run uv venv --python 3.13 --seed Tools/mesh-venv }
    Run uv pip install --quiet --python Tools/mesh-venv/Scripts/python.exe -r setup/requirements-mesh.txt
}

Step 'Library of the UV tools' {
    if (-not (Test-Path Tools/uv-relax-lib/igl)) { Run uv pip install --quiet --python 3.13 --target Tools/uv-relax-lib -r setup/requirements-uv.txt }
}

# ---------------------------------------------------------------- the bridge to Blender

Step 'Bridge to Blender (MCP for Blender)' {
    Get-Source https://github.com/ahujasid/mcp-for-blender.git Tools/mcp-for-blender $BridgeCommit
    if (-not (Test-Path Tools/mcp-for-blender/.venv/Scripts/mcp-for-blender.exe)) {
        Run uv venv --python 3.13 Tools/mcp-for-blender/.venv
        Run uv pip install --quiet --python Tools/mcp-for-blender/.venv/Scripts/python.exe "mcp-for-blender==$BridgeVersion"
    }
    $blender = if ($env:UZ_BLENDER) { $env:UZ_BLENDER } else { "$env:ProgramFiles\Blender Foundation\Blender 5.2\blender.exe" }
    if (-not (Test-Path $blender)) { throw 'the add-on needs Blender, which is not there yet' }
    if ($SessionOnly) { Write-Host '   -SessionOnly: the add-on is not put into the Blender of this user'; return }
    Run $blender -b --python-exit-code 2 --python Pipeline/mcp/install_blender_mcp.py
}

# ---------------------------------------------------------------- what the agents read

Step 'Keys, skills, folders' {
    if (-not (Test-Path .env)) { Copy-Item .env.example .env; Write-Host '   .env made: the owner fills in the keys that are used' }
    Run python setup/sync_skills.py
}

# ---------------------------------------------------------------- generators on the graphics card

if ($Props3D -or $Creatures3D) {
    $bash = "$env:ProgramFiles\Git\bin\bash.exe"
    Step 'Generator: ComfyUI and its Python' { Run $bash Pipeline/generation/local3d/install.sh code }
    Step 'Generator: TRELLIS.2 (13 GB to load)' { Run $bash Pipeline/generation/local3d/install.sh models }
    if ($Creatures3D) { Step 'Generator: Direct3D-V3 (33 GB to load)' { Run $bash Pipeline/generation/local3d/install.sh others } }
}

# ---------------------------------------------------------------- result

Write-Host ''
if (Has python) { & python setup/check.py | Out-Host }
$Ready = $LASTEXITCODE -eq 0
if ($Failed.Count) {
    Write-Host "`nSteps that failed:" -ForegroundColor Red
    $Failed | ForEach-Object { Write-Host "  - $_" }
}
if (-not $Ready -or $Failed.Count) { exit 1 }
Write-Host "`nInstalled. Close the agent and open it again in this folder, so that it sees the MCP servers."
