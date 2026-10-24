# Unpacks the OptiScaler archive into bin\optiscaler (git-ignored; it only goes into the release zip).
# The setup scripts are left out: Clarity does the install itself. BUILD.txt records the archive name, its sha256
# and the archive's inner folder name (the build Clarity reports).
param([string]$Archive = 'X:\Programs\Optiscaler\OptiScaler_v10.0.0-pre_20261022.7z')
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$dst = Join-Path $root 'bin\optiscaler'
$tmp = Join-Path ([IO.Path]::GetTempPath()) ('clarity-pack-' + [guid]::NewGuid())
New-Item -ItemType Directory $tmp | Out-Null
try {
    & "$env:SystemRoot\System32\tar.exe" -xf $Archive -C $tmp
    if ($LASTEXITCODE -ne 0) { throw "tar failed with exit code $LASTEXITCODE" }
    $inner = @(Get-ChildItem $tmp -Directory)
    if ($inner.Count -ne 1) { throw "expected one folder inside the archive, found $($inner.Count)" }
    $inner = $inner[0]
    foreach ($s in 'setup_windows.bat', 'setup_linux.sh', 'OptiScaler\Streamlined_fetcher_windows.bat') {
        $p = Join-Path $inner.FullName $s
        if (Test-Path $p) { Remove-Item $p -Force }
    }
    if (Test-Path $dst) { Remove-Item $dst -Recurse -Force }
    New-Item -ItemType Directory -Force (Split-Path $dst) | Out-Null
    Move-Item $inner.FullName $dst
    $hash = (Get-FileHash -Algorithm SHA256 $Archive).Hash.ToLower()
    [IO.File]::WriteAllLines((Join-Path $dst 'BUILD.txt'), [string[]]@((Split-Path -Leaf $Archive), $hash, $inner.Name))
    'packed ' + $inner.Name + ': ' + (Get-ChildItem $dst -Recurse -File).Count + ' files'
} finally {
    if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
}
