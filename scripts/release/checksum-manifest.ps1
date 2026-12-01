# 为发布暂存目录写 SHA256SUMS。只通过点源使用。UTF-8 无 BOM。

function Get-ReleaseRelativePath([string]$Root, [string]$FullName) {
    $rootFull = [IO.Path]::GetFullPath($Root).TrimEnd('\', '/')
    $fileFull = [IO.Path]::GetFullPath($FullName)
    $prefix = $rootFull + [IO.Path]::DirectorySeparatorChar
    if (-not $fileFull.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)) {
        throw "校验文件落在暂存目录之外：$fileFull"
    }
    $relative = $fileFull.Substring($prefix.Length).Replace('\', '/')
    if ([string]::IsNullOrWhiteSpace($relative)) { throw '校验相对路径为空' }
    return $relative
}

function Write-ReleaseChecksumManifest {
    param([Parameter(Mandatory = $true)][string]$StageRoot)
    if (-not (Test-Path -LiteralPath $StageRoot)) { throw "校验暂存目录不存在：$StageRoot" }
    $root = [IO.Path]::GetFullPath($StageRoot).TrimEnd('\', '/')
    $checksumFile = Join-Path $root 'SHA256SUMS'
    $files = @(Get-ChildItem -LiteralPath $root -File -Recurse -Force |
        Where-Object { $_.FullName -ne $checksumFile } |
        Sort-Object FullName)
    $lines = New-Object System.Collections.Generic.List[string]
    foreach ($file in $files) {
        $hash = (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLower()
        $relative = Get-ReleaseRelativePath -Root $root -FullName $file.FullName
        [void]$lines.Add(('{0}  {1}' -f $hash, $relative))
    }
    $utf8 = New-Object System.Text.UTF8Encoding $false
    [IO.File]::WriteAllLines($checksumFile, $lines.ToArray(), $utf8)
}

function Test-ReleaseChecksumManifest {
    param([Parameter(Mandatory = $true)][string]$ReleaseRoot)
    $checksumFile = Join-Path $ReleaseRoot 'SHA256SUMS'
    if (-not (Test-Path -LiteralPath $checksumFile)) { throw 'Release 缺少 SHA256SUMS' }
    foreach ($line in [IO.File]::ReadAllLines($checksumFile)) {
        if ([string]::IsNullOrWhiteSpace($line)) { continue }
        if ($line -notmatch '^([0-9a-f]{64})  (.+)$') { throw "校验清单格式不正确：$line" }
        $expected = $Matches[1]
        $relative = $Matches[2]
        $full = Join-Path $ReleaseRoot ($relative -replace '/', '\')
        if (-not (Test-Path -LiteralPath $full)) { throw "校验文件缺失：$relative" }
        $actual = (Get-FileHash -LiteralPath $full -Algorithm SHA256).Hash.ToLower()
        if ($actual -ne $expected) { throw "校验不一致：$relative" }
    }
}
