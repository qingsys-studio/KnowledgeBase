# 从仓库 VERSION 读取发布号。目录名使用 vX.Y.Z。

function Get-KnowledgeBaseVersion {
    param([Parameter(Mandatory = $true)][string]$RepoRoot)
    $path = Join-Path $RepoRoot 'VERSION'
    if (-not (Test-Path -LiteralPath $path)) { throw 'VERSION 不存在。' }
    $text = ([IO.File]::ReadAllText($path)).Trim()
    if ($text -notmatch '^\d+\.\d+\.\d+$') { throw "VERSION 必须是 X.Y.Z。当前：$text" }
    return $text
}

function Get-ReleaseDirectoryName {
    param([Parameter(Mandatory = $true)][string]$Version)
    $trimmed = $Version.Trim().TrimStart('v', 'V')
    if ($trimmed -notmatch '^\d+\.\d+\.\d+$') { throw "版本号无效：$Version" }
    return "v$trimmed"
}
