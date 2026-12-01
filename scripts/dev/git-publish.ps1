# 检查工作区，确认后提交，并在已配置 origin 时推送。
# 双击入口：01_提交GitHub.bat。拒绝强推、pull、rebase 和空提交。
# 没有 remote 时提示跳过，不以错误阻断。

param(
    [string]$RepoRoot = '',
    [string]$CommitMessage = '',
    [string]$ConfirmCommit = '',
    [string]$ConfirmPush = '',
    [switch]$NonInteractive
)

$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
. (Join-Path $PSScriptRoot 'confirm-yn.ps1')

function Fail([string]$Message) {
    Write-Host "[GitHub] 失败：$Message"
    exit 1
}

function Say([string]$Message) {
    Write-Host "[GitHub] $Message"
}

function Test-SensitivePath([string]$Relative) {
    $normalized = ($Relative -replace '\\', '/').TrimStart('./')
    $name = Split-Path -Leaf ($normalized -replace '/', '\')
    if ($name -eq '.env') { return $true }
    if ($name -like '.env.*' -and $name -notlike '*.example') { return $true }
    if ($name -match '(?i)\.(pem|p12|pfx|key)$') { return $true }
    if ($normalized -match '(^|/)(\.venv|venv|__pycache__|\.git|\.pytest_cache)(/|$)') { return $true }
    return $false
}

if ([string]::IsNullOrWhiteSpace($RepoRoot)) {
    $RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
}
$RepoRoot = (Resolve-Path -LiteralPath $RepoRoot).Path

Say '从当前开发目录检查工作区。'
Say '不会强推，不会自动 pull 或 rebase。'
Say "仓库：$RepoRoot"

$inside = & git -C $RepoRoot rev-parse --is-inside-work-tree 2>$null
if ($LASTEXITCODE -ne 0) { Fail '这里不是可用的 Git 仓库。没有写入。' }

$branch = (& git -C $RepoRoot rev-parse --abbrev-ref HEAD | Out-String).Trim()
if ([string]::IsNullOrWhiteSpace($branch) -or $branch -eq 'HEAD') { Fail '当前处于游离 HEAD，已停止。' }
Say "分支：$branch"

Say '工作区状态：'
& git -C $RepoRoot status --short
if ($LASTEXITCODE -ne 0) { Fail '无法读取工作区状态。' }

$dirty = @(& git -C $RepoRoot status --porcelain)
$remotes = @(& git -C $RepoRoot remote)
$hasOrigin = $remotes -contains 'origin'

if ($dirty.Count -gt 0) {
    foreach ($line in $dirty) {
        $path = ([string]$line).Substring([Math]::Min(3, ([string]$line).Length)).Trim()
        if (Test-SensitivePath $path) { Fail "敏感文件不能提交：$path" }
    }
    $commitOk = $false
    if (-not $NonInteractive) {
        $CommitMessage = Read-Host '请输入提交说明'
        $commitOk = Confirm-YesNo -Prompt 'YES-COMMIT (Y/N):'
    }
    else { $commitOk = Test-YesAnswer -Answer $ConfirmCommit -LegacyAccepted @('YES-COMMIT') }
    if (-not $commitOk) {
        Say '已取消提交。'
        if (-not $hasOrigin) { Say '尚未配置 remote，跳过推送。' }
        exit 0
    }
    if ([string]::IsNullOrWhiteSpace($CommitMessage)) { Fail '提交说明为空。没有创建提交。' }
    & git -C $RepoRoot add -- . ':!.env' ':!.venv'
    if ($LASTEXITCODE -ne 0) { Fail 'git add 失败。没有推送。' }
    $staged = @(& git -C $RepoRoot diff --cached --name-only)
    if ($staged.Count -eq 0) { Fail '暂存区没有文件。没有创建空提交。' }
    foreach ($path in $staged) {
        if (Test-SensitivePath ([string]$path)) { Fail "暂存区出现敏感文件，已停止提交：$path" }
    }
    & git -C $RepoRoot commit -m $CommitMessage
    if ($LASTEXITCODE -ne 0) { Fail 'git commit 失败。没有推送。' }
    Say '本地提交已创建。'
}
else {
    Say '工作区没有未提交的修改。'
}

if (-not $hasOrigin) {
    Say '尚未配置 remote，跳过推送。'
    exit 0
}

$remoteUrl = (& git -C $RepoRoot remote get-url origin | Out-String).Trim()
Say ("远程 origin：" + ($remoteUrl -replace '://[^/\s@]+@', '://***@'))

$aheadText = (& git -C $RepoRoot rev-list --count '@{u}..HEAD' 2>$null | Out-String).Trim()
if ($LASTEXITCODE -ne 0) {
    $aheadText = (& git -C $RepoRoot rev-list --count HEAD | Out-String).Trim()
    Say '远程还没有对应的上游分支。推送时不会使用 --force。'
}
if ([int]$aheadText -eq 0) {
    Say '没有需要推送的提交。'
    exit 0
}
Say "尚未推送的本地提交数：$aheadText"

$pushOk = $false
if (-not $NonInteractive) { $pushOk = Confirm-YesNo -Prompt 'YES-PUSH (Y/N):' }
else { $pushOk = Test-YesAnswer -Answer $ConfirmPush -LegacyAccepted @('YES-PUSH') }
if (-not $pushOk) {
    Say '已取消推送。远程未更新。'
    exit 0
}

Say "正在推送 origin $branch。不会使用 --force。"
& git -C $RepoRoot push origin "HEAD:refs/heads/$branch"
if ($LASTEXITCODE -ne 0) { Fail '推送失败。本地提交仍在，远程未按预期更新。' }
Say '推送完成。'
exit 0
