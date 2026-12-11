# 从干净的 DEV 修订制作正式 Release。双击入口：02_制作Release.bat。
# 不部署 Prod。没有 origin 时跳过远程核对，不阻断打包。

param(
    [string]$Version = '',
    [string]$ConfirmRelease = '',
    [switch]$NonInteractive,
    [string]$RepoRoot = '',
    [string]$ReleaseRoot = ''
)

$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
if ([string]::IsNullOrWhiteSpace($RepoRoot)) {
    $RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
}
$RepoRoot = (Resolve-Path -LiteralPath $RepoRoot).Path
if ([string]::IsNullOrWhiteSpace($ReleaseRoot)) {
    $ReleaseRoot = 'E:\01_Work\03_Release\01_Personal\024-KnowledgeBase'
}

function Fail([string]$Message) {
    Write-Host "[Release] 失败：$Message"
    exit 1
}

function Say([string]$Message) {
    Write-Host "[Release] $Message"
}

Say '从当前开发目录制作正式 Release。'
Say '不会安装或升级 Prod。'
Say "开发目录：$RepoRoot"
Say "Release 根：$ReleaseRoot"

. (Join-Path $PSScriptRoot 'confirm-yn.ps1')
. (Join-Path $RepoRoot 'scripts\release\resolve-release-version.ps1')

$head = (& git -C $RepoRoot rev-parse HEAD 2>$null | Out-String).Trim()
if ($LASTEXITCODE -ne 0 -or $head -notmatch '^[0-9a-f]{40}$') {
    Fail '没有 Git 修订，不能制作正式 Release。没有创建版本目录。'
}
$branch = (& git -C $RepoRoot rev-parse --abbrev-ref HEAD | Out-String).Trim()
$dirty = @(& git -C $RepoRoot status --porcelain)
if ($dirty.Count -gt 0) { Fail '工作区有未提交的修改。不能从未提交的内容制作正式 Release。' }

$remotes = @(& git -C $RepoRoot remote)
if ($remotes -contains 'origin') {
    $remoteLines = @(& git -C $RepoRoot ls-remote --heads origin "refs/heads/$branch" 2>&1)
    if ($LASTEXITCODE -ne 0) { Fail '已配置 origin，但无法确认远程修订。没有创建版本目录。' }
    $remoteSha = ''
    foreach ($line in $remoteLines) {
        if ([string]$line -match '^([0-9a-f]{40})\s+') { $remoteSha = $Matches[1] }
    }
    if ($remoteSha -ne $head) { Fail "本地修订 $head 与 origin/$branch 不一致。没有创建版本目录。" }
    Say "远程修订已核对：$remoteSha"
}
else {
    Say '尚未配置 remote，跳过远程修订核对，继续制作本地 Release。'
}

if ([string]::IsNullOrWhiteSpace($Version)) {
    try { $Version = Get-KnowledgeBaseVersion -RepoRoot $RepoRoot }
    catch { Fail $_.Exception.Message }
}
$directoryName = Get-ReleaseDirectoryName -Version $Version
$target = Join-Path $ReleaseRoot $directoryName
if (Test-Path -LiteralPath $target) { Fail "Release 目录已存在，不会覆盖：$target" }

Say "版本：$Version"
Say "目录名：$directoryName"
Say "分支：$branch"
Say "Git 修订：$head"
Say "目标目录：$target"
Say '打包会排除 .git、.venv、__pycache__、.pytest_cache、.env、根目录 mcp.json，以及 DEV 专用的 docker-compose.yml。'
Say '发布包必须包含 TECHNICAL_MANUAL.md、README.md、USER_START_HERE.md 和 skills/。'

$releaseOk = $false
if (-not $NonInteractive) { $releaseOk = Confirm-YesNo -Prompt 'YES-RELEASE (Y/N):' }
else { $releaseOk = Test-YesAnswer -Answer $ConfirmRelease -LegacyAccepted @('YES-RELEASE', "YES-RELEASE $Version", "YES-RELEASE $directoryName") }
if (-not $releaseOk) {
    Say '已取消。没有创建版本目录。'
    exit 0
}

Say '正在检查 Python 语法。'
$python = Join-Path $RepoRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { $python = 'python' }
$savedBytecode = $env:PYTHONDONTWRITEBYTECODE
$env:PYTHONDONTWRITEBYTECODE = '1'
& $python -m compileall -q -f (Join-Path $RepoRoot 'src\kb')
$compileCode = $LASTEXITCODE
if ($null -eq $savedBytecode) { Remove-Item Env:PYTHONDONTWRITEBYTECODE -ErrorAction SilentlyContinue }
else { $env:PYTHONDONTWRITEBYTECODE = $savedBytecode }
if ($compileCode -ne 0) { Fail 'Python 语法检查失败。没有创建版本目录。' }

Say '正在打包正式 Release。'
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $RepoRoot 'scripts\release\package-release.ps1') -Version $Version
if ($LASTEXITCODE -ne 0) { Fail '打包失败。失败目录不会被记成成功发布。' }
if (-not (Test-Path -LiteralPath $target)) { Fail '打包程序没有留下版本目录。' }

$manifest = Get-Content -LiteralPath (Join-Path $target 'RELEASE-MANIFEST.json') -Raw -Encoding UTF8 | ConvertFrom-Json
if ([string]$manifest.version -ne $Version -or [string]$manifest.gitRevision -ne $head -or [string]$manifest.releaseStatus -ne 'official') {
    Fail 'Manifest 与当前版本或 Git 修订不一致。'
}
foreach ($entry in @(
        'TECHNICAL_MANUAL.md',
        'README.md',
        'USER_START_HERE.md',
        'skills\kb-recall\SKILL.md',
        'skills\kb-distill\SKILL.md',
        'skills\kb-review-queue\SKILL.md',
        'scripts\release\runtime\03_发布Prod.bat',
        'scripts\release\runtime\publish-prod.ps1',
        'SHA256SUMS'
    )) {
    if (-not (Test-Path -LiteralPath (Join-Path $target $entry))) { Fail "发布包缺少 $entry" }
}
if (Test-Path -LiteralPath (Join-Path $target 'mcp.json')) { Fail '发布包含有本机 mcp.json。' }
Say "正式 Release 已完成：$target"
Say "版本 $Version ，修订 $head 。没有部署 Prod。"
exit 0
