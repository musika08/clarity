# Builds clarity-<version>.zip with the plugin layout Decky installs (a top-level clarity/ folder, like Overdrive's
# release zip) and prints its size and SHA-256. Entries are written with forward slashes: Windows PowerShell's
# Compress-Archive writes backslashes, which other unzip tools can misread.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.IO.Compression, System.IO.Compression.FileSystem
$root = Split-Path -Parent $PSScriptRoot
$version = (Get-Content (Join-Path $root 'package.json') -Raw | ConvertFrom-Json).version
if (-not (Test-Path (Join-Path $root 'bin\optiscaler\BUILD.txt'))) { throw 'bin\optiscaler is not packed; run tools\pack-optiscaler.ps1 first' }
if (-not (Test-Path (Join-Path $root 'dist\index.js'))) { throw 'dist\index.js is missing; run npm run build first' }

$files = New-Object System.Collections.Generic.List[string]
foreach ($f in 'plugin.json', 'main.py', 'package.json', 'README.md', 'LICENSE', 'THIRD-PARTY-NOTICES.md', 'dist\index.js') { $files.Add($f) }
foreach ($d in 'py_modules', 'bin') {
    Get-ChildItem (Join-Path $root $d) -Recurse -File |
        Where-Object { $_.FullName -notmatch '\\__pycache__\\' } |
        ForEach-Object { $files.Add($_.FullName.Substring($root.Length + 1)) }
}

$zip = Join-Path $root "clarity-$version.zip"
if (Test-Path $zip) { Remove-Item $zip -Force }
$archive = [System.IO.Compression.ZipFile]::Open($zip, 'Create')
try {
    foreach ($rel in $files) {
        $entry = 'clarity/' + ($rel -replace '\\', '/')
        [System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile($archive, (Join-Path $root $rel), $entry, 'Optimal') | Out-Null
    }
} finally {
    $archive.Dispose()
}
'{0}: {1} files, {2:N1} MB' -f (Split-Path -Leaf $zip), $files.Count, ((Get-Item $zip).Length / 1MB)
'sha256: ' + (Get-FileHash -Algorithm SHA256 $zip).Hash.ToLower()
