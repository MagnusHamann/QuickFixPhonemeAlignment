[CmdletBinding()]
param(
    [string]$DestinationRoot = ""
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$sourceRoot = $PSScriptRoot
$parent = Split-Path -Parent $sourceRoot
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
if (-not $DestinationRoot.Trim()) {
    $DestinationRoot = Join-Path $parent "QuickFixPhonemeAlignment-GitHubSource-$stamp"
}
$destinationRoot = [System.IO.Path]::GetFullPath($DestinationRoot)
$sourceFull = [System.IO.Path]::GetFullPath($sourceRoot).TrimEnd("\")

if (Test-Path -LiteralPath $destinationRoot) {
    throw "Destination already exists: $destinationRoot"
}

function Test-ExcludedPath {
    param([string]$RelativePath, [bool]$IsDirectory)

    $parts = $RelativePath -split '[\\/]+' | Where-Object { $_ -ne "" }
    if ($parts -contains ".git" -or $parts -contains ".venv" -or $parts -contains ".tools") {
        return $true
    }
    if ($parts -contains "__pycache__" -or $parts -contains ".pytest_cache" -or $parts -contains ".mfa_work") {
        return $true
    }
    if ($parts -contains "QuickFixPhonemeAlignment") {
        return $true
    }
    if ($parts -contains "dist") {
        return $true
    }

    $fileName = Split-Path -Leaf $RelativePath
    if ($fileName -match '\.pyc$|\.pyo$|\.pyd$|\.log$') {
        return $true
    }

    $extension = [System.IO.Path]::GetExtension($fileName).ToLowerInvariant()
    $modelExtensions = @(".bin", ".gguf", ".zip", ".tar", ".tgz", ".gz")
    if (($parts -contains "models") -and ($modelExtensions -contains $extension)) {
        return $true
    }

    return $false
}

New-Item -ItemType Directory -Path $destinationRoot | Out-Null
$copied = 0
$skipped = 0

Get-ChildItem -LiteralPath $sourceRoot -Recurse -Force | ForEach-Object {
    $full = [System.IO.Path]::GetFullPath($_.FullName)
    if (-not $full.StartsWith($sourceFull, [System.StringComparison]::OrdinalIgnoreCase)) {
        throw "Refusing unexpected path outside source: $full"
    }
    $relative = $full.Substring($sourceFull.Length).TrimStart("\")
    if (-not $relative) {
        return
    }
    if (Test-ExcludedPath -RelativePath $relative -IsDirectory $_.PSIsContainer) {
        $skipped += 1
        return
    }
    $target = Join-Path $destinationRoot $relative
    if ($_.PSIsContainer) {
        New-Item -ItemType Directory -Path $target -Force | Out-Null
        return
    }
    $targetParent = Split-Path -Parent $target
    New-Item -ItemType Directory -Path $targetParent -Force | Out-Null
    Copy-Item -LiteralPath $_.FullName -Destination $target
    $copied += 1
}

$zipPath = "$destinationRoot.zip"
Compress-Archive -LiteralPath $destinationRoot -DestinationPath $zipPath -Force

$largest = Get-ChildItem -LiteralPath $destinationRoot -Recurse -File | Sort-Object Length -Descending | Select-Object -First 5
$totalBytes = (Get-ChildItem -LiteralPath $destinationRoot -Recurse -File | Measure-Object -Property Length -Sum).Sum

Write-Host "Created GitHub source folder: $destinationRoot"
Write-Host "Created zip archive: $zipPath"
Write-Host ("Source size: {0:N2} MB" -f (($totalBytes -as [double]) / 1MB))
Write-Host "Copied files: $copied"
Write-Host "Skipped generated/local files: $skipped"
Write-Host "Largest included files:"
foreach ($file in $largest) {
    Write-Host ("  {0,8:N2} MB  {1}" -f ($file.Length / 1MB), $file.FullName)
}

