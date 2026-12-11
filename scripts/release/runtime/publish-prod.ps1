# 把当前 Release 包安装到正式 Prod。
# 首次允许创建 Prod 根目录。只重建 knowledge-base-prod。
# 生产编排写在 Prod 根目录，不从 DEV 的 compose 复制。

param(
    [string]$ReleaseRoot = '',
    [string]$ProdRoot = '',
    [string]$ConfirmProd = '',
    [switch]$NonInteractive
)

$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
. (Join-Path $PSScriptRoot 'confirm-yn.ps1')
$RealProd = 'E:\01_Work\04_Prod\01_Personal\024-KnowledgeBase'
$ContainerName = 'knowledge-base-prod'

function Fail([string]$Message) {
    Write-Host "[Prod] 失败：$Message"
    exit 1
}

function Say([string]$Message) {
    Write-Host "[Prod] $Message"
}

function Find-ReleaseRoot([string]$Start) {
    $dir = [IO.Path]::GetFullPath($Start)
    while (-not [string]::IsNullOrWhiteSpace($dir)) {
        $versionFile = Join-Path $dir 'VERSION'
        $manifestFile = Join-Path $dir 'RELEASE-MANIFEST.json'
        if ((Test-Path -LiteralPath $versionFile) -and (Test-Path -LiteralPath $manifestFile)) { return $dir }
        $parent = Split-Path -Parent $dir
        if ([string]::IsNullOrWhiteSpace($parent) -or $parent -eq $dir) { break }
        $dir = $parent
    }
    return $null
}

Say '使用当前 Release 目录安装正式 Prod。'
Say '只创建或更新 024-KnowledgeBase，不操作其他容器。'

if ([string]::IsNullOrWhiteSpace($ReleaseRoot)) {
    $found = Find-ReleaseRoot $PSScriptRoot
    if ([string]::IsNullOrWhiteSpace($found)) { Fail '当前目录不是正式 Release 包。没有修改 Prod。' }
    $ReleaseRoot = $found
}
$ReleaseRoot = [IO.Path]::GetFullPath($ReleaseRoot)
if ($ReleaseRoot -like '*\01_PersonalProjects\024-KnowledgeBase*') {
    Fail '这是开发目录中的副本，不是正式 Release 包。没有修改 Prod。'
}
if ([string]::IsNullOrWhiteSpace($ProdRoot)) { $ProdRoot = $RealProd }
$ProdRoot = [IO.Path]::GetFullPath($ProdRoot)
if ($ProdRoot.TrimEnd('\') -ne $RealProd) { Fail '正式入口只能安装到既定 Prod 目录。没有写入。' }
if ($ReleaseRoot.TrimEnd('\') -eq $ProdRoot.TrimEnd('\')) { Fail 'Release 目录不能就是 Prod 目录。没有写入。' }

$manifestPath = Join-Path $ReleaseRoot 'RELEASE-MANIFEST.json'
$versionPath = Join-Path $ReleaseRoot 'VERSION'
$manifest = Get-Content -LiteralPath $manifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
$version = ([IO.File]::ReadAllText($versionPath)).Trim()
if ($version -notmatch '^\d+\.\d+\.\d+$') { Fail "VERSION 无效：$version" }
if ([string]$manifest.version -ne $version -or [string]$manifest.releaseStatus -ne 'official') {
    Fail 'Release 版本或身份不正确。没有修改 Prod。'
}
$directoryName = [string]$manifest.releaseDirectory
if ($directoryName -ne ('v' + $version)) { Fail 'Release 目录名与版本不一致。没有修改 Prod。' }

. (Join-Path $ReleaseRoot 'scripts\release\checksum-manifest.ps1')
Test-ReleaseChecksumManifest -ReleaseRoot $ReleaseRoot
foreach ($entry in @(
        'TECHNICAL_MANUAL.md',
        'README.md',
        'USER_START_HERE.md',
        'skills\kb-recall\SKILL.md',
        'skills\kb-distill\SKILL.md',
        'skills\kb-review-queue\SKILL.md'
    )) {
    if (-not (Test-Path -LiteralPath (Join-Path $ReleaseRoot $entry))) { Fail "Release 包缺少 $entry。没有修改 Prod。" }
}
if (Test-Path -LiteralPath (Join-Path $ReleaseRoot 'mcp.json')) { Fail 'Release 包含有本机 mcp.json。没有修改 Prod。' }

$target = Join-Path $ProdRoot $directoryName
if (Test-Path -LiteralPath $target) { Fail "Prod 里已经有 $directoryName 目录，不会覆盖。没有切换 current.txt。" }

Say "Release：$ReleaseRoot"
Say "Prod：$ProdRoot"
Say "计划安装：$directoryName"
Say "Git 修订：$($manifest.gitRevision)"
Say '生产容器只重建 knowledge-base-prod。知识库挂载可写，程序只应重写 INDEX.md。'

$prodOk = $false
if (-not $NonInteractive) { $prodOk = Confirm-YesNo -Prompt 'YES-PROD (Y/N):' }
else { $prodOk = Test-YesAnswer -Answer $ConfirmProd -LegacyAccepted @('YES-PROD', "YES-PROD $version", "YES-PROD $directoryName") }
if (-not $prodOk) {
    Say '已取消。没有复制文件，也没有启动容器。'
    exit 0
}

$createdRoot = $false
if (-not (Test-Path -LiteralPath $ProdRoot)) {
    New-Item -ItemType Directory -Path $ProdRoot -Force | Out-Null
    $createdRoot = $true
    Say "已创建 Prod 根目录：$ProdRoot"
}

$foreignBefore = @(& docker ps -aq --no-trunc)
$script:Ready = $false
try {
    Say "正在同步到 $target"
    New-Item -ItemType Directory -Path $target -Force | Out-Null
    & robocopy $ReleaseRoot $target /E /NFL /NDL /NJH /NJS /nc /ns /np /XD .git .venv venv __pycache__ .pytest_cache
    if ($LASTEXITCODE -ge 8) { throw "文件同步失败，robocopy=$LASTEXITCODE" }

    $composePath = Join-Path $ProdRoot 'docker-compose.yml'
    $compose = @"
name: knowledge-base-prod
services:
  knowledge-base-prod:
    build:
      context: ./$directoryName
    container_name: knowledge-base-prod
    restart: unless-stopped
    ports:
      - "127.0.0.1:8093:8000"
    volumes:
      - E:/02_Personal/02_Knowledge:/knowledge
    environment:
      KB_ROOT: /knowledge
      KB_ALLOW_INDEX_WRITE: "1"
"@
    $utf8 = New-Object Text.UTF8Encoding $false
    [IO.File]::WriteAllText($composePath, ($compose.TrimEnd() + "`n"), $utf8)
    [IO.File]::WriteAllText((Join-Path $ProdRoot 'current.txt'), ($directoryName + "`r`n"), $utf8)

    Say '正在只构建并启动 knowledge-base-prod。'
    & docker compose -p $ContainerName --project-directory $ProdRoot -f $composePath up -d --build
    if ($LASTEXITCODE -ne 0) { throw '容器启动失败' }

    $healthy = $false
    for ($i = 0; $i -lt 30; $i++) {
        try {
            $health = Invoke-RestMethod -Uri 'http://127.0.0.1:8093/api/health' -TimeoutSec 5
            if ([string]$health.status -eq 'ok' -and $health.allow_index_write -eq $true) {
                $healthy = $true
                break
            }
        }
        catch {}
        Start-Sleep -Seconds 2
    }
    if (-not $healthy) { throw '健康检查没有返回 allow_index_write=true' }
    $script:Ready = $true
}
catch {
    if (-not $script:Ready) {
        & docker rm -f $ContainerName 2>$null | Out-Null
        if ($createdRoot -and (Test-Path -LiteralPath $ProdRoot)) {
            Remove-Item -LiteralPath $ProdRoot -Recurse -Force -ErrorAction SilentlyContinue
        }
        elseif (Test-Path -LiteralPath $target) {
            Remove-Item -LiteralPath $target -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
    Fail $_.Exception.Message
}

$foreignAfter = @(& docker ps -aq --no-trunc)
foreach ($id in $foreignBefore) {
    if ($foreignAfter -notcontains $id) {
        Fail "其他容器发生变化：$id。本脚本没有再操作它们。"
    }
}
Say "Prod 已安装。当前版本 $directoryName 。http://127.0.0.1:8093/api/health 允许写索引。"
exit 0
