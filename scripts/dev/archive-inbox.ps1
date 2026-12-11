# 把 00-Inbox 中修改时间超过指定天数的文件移入 _Archive。
# 默认知识库根目录来自 KB_ROOT，否则使用本机笔记库。
[CmdletBinding()]
param(
    [string]$KbRoot = $(if ($env:KB_ROOT) { $env:KB_ROOT } else { 'E:\02_Personal\02_Knowledge' }),
    [int]$Days = 14
)

$ErrorActionPreference = 'Stop'
$inbox = Join-Path $KbRoot '00-Inbox'
$archive = Join-Path $KbRoot '_Archive'

if (-not (Test-Path -LiteralPath $inbox)) {
    Write-Host "收件箱不存在，跳过: $inbox"
    exit 0
}

New-Item -ItemType Directory -Force -Path $archive | Out-Null
$cutoff = (Get-Date).AddDays(-1 * $Days)
$moved = 0

Get-ChildItem -LiteralPath $inbox -Recurse -File -Force | ForEach-Object {
    if ($_.LastWriteTime -ge $cutoff) {
        return
    }
    if ($_.Name -eq 'README.md') {
        return
    }
    $relative = $_.FullName.Substring($inbox.Length).TrimStart('\', '/')
    $destination = Join-Path $archive $relative
    $destinationDir = Split-Path -Parent $destination
    if ($destinationDir) {
        New-Item -ItemType Directory -Force -Path $destinationDir | Out-Null
    }
    if (Test-Path -LiteralPath $destination) {
        $stamp = Get-Date -Format 'yyyyMMddHHmmss'
        $destination = Join-Path $destinationDir ($_.BaseName + "-archived-$stamp" + $_.Extension)
    }
    Move-Item -LiteralPath $_.FullName -Destination $destination
    Write-Host "archived $relative"
    $script:moved++
}

Write-Host "moved $moved"
exit 0
