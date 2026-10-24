# Builds clarity-<version>.zip (a "Clarity" folder with the plugin layout Decky installs) and prints its size.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$version = (Get-Content (Join-Path $root 'package.json') -Raw | ConvertFrom-Json).version
if (-not (Test-Path (Join-Path $root 'bin\optiscaler\BUILD.txt'))) { throw 'bin\optiscaler is not packed; run tools\pack-optiscaler.ps1 first' }
if (-not (Test-Path (Join-Path $root 'dist\index.js'))) { throw 'dist\index.js is missing; run npm run build first' }
$stage = Join-Path ([IO.Path]::GetTempPath()) ('clarity-release-' + [guid]::NewGuid())
$dir = Join-Path $stage 'Clarity'
New-Item -ItemType Directory $dir | Out-Null
try {
    foreach ($f in 'plugin.json', 'main.py', 'package.json', 'README.md', 'LICENSE', 'THIRD-PARTY-NOTICES.md') { Copy-Item (Join-Path $root $f) $dir }
    foreach ($d in 'py_modules', 'bin') { Copy-Item (Join-Path $root $d) $dir -Recurse }
    New-Item -ItemType Directory (Join-Path $dir 'dist') | Out-Null
    Copy-Item (Join-Path $root 'dist\index.js') (Join-Path $dir 'dist')
    Get-ChildItem $dir -Recurse -Directory -Filter __pycache__ | Remove-Item -Recurse -Force
    $zip = Join-Path $root "clarity-$version.zip"
    if (Test-Path $zip) { Remove-Item $zip -Force }
    Compress-Archive -Path $dir -DestinationPath $zip -CompressionLevel Optimal
    '{0}: {1:N1} MB' -f (Split-Path -Leaf $zip), ((Get-Item $zip).Length / 1MB)
} finally {
    Remove-Item $stage -Recurse -Force
}
