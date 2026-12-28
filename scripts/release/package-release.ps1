# 024-KnowledgeBase 源码发布包。
# 输出：E:\01_Work\03_Release\01_Personal\024-KnowledgeBase\vX.Y.Z
# 排除 .git、.venv、__pycache__、.pytest_cache、.env、根目录 mcp.json 和 DEV 的 docker-compose.yml。
# 源码包必须包含 TECHNICAL_MANUAL.md、README.md、USER_START_HERE.md 和 skills/。

param(
    [Parameter(Mandatory = $true)]
    [string]$Version
)

$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$OutputRoot = 'E:\01_Work\03_Release\01_Personal\024-KnowledgeBase'
. (Join-Path $PSScriptRoot 'resolve-release-version.ps1')

function Fail([string]$Message) {
    Write-Host "[package-release] FAIL: $Message"
    exit 1
}

if ($Version -notmatch '^\d+\.\d+\.\d+$') { Fail "Version must be X.Y.Z. Current: $Version" }
$directoryName = Get-ReleaseDirectoryName -Version $Version

$head = (& git -C $RepoRoot rev-parse HEAD 2>$null | Out-String).Trim()
if ($LASTEXITCODE -ne 0 -or $head -notmatch '^[0-9a-f]{40}$') {
    Fail 'OFFICIAL_RELEASE_BLOCKED_NO_GIT_HEAD. No package directory was created.'
}
$dirty = @(& git -C $RepoRoot status --porcelain)
if ($LASTEXITCODE -ne 0 -or $dirty.Count -gt 0) {
    Fail 'OFFICIAL_RELEASE_BLOCKED_DIRTY_TREE. No package directory was created.'
}

$releaseRoot = Join-Path $OutputRoot $directoryName
if (Test-Path -LiteralPath $releaseRoot) { Fail "Release directory already exists and will not be overwritten: $releaseRoot" }

$deliveryDocs = @(
    'TECHNICAL_MANUAL.md',
    'README.md',
    'USER_START_HERE.md',
    'skills\kb-recall\SKILL.md',
    'skills\kb-distill\SKILL.md',
    'skills\kb-review-queue\SKILL.md',
    'Dockerfile',
    'requirements.txt',
    'src\kb\api\app.py',
    'src\kb\indexer\build.py',
    'scripts\release\runtime\03_发布Prod.bat',
    'scripts\release\runtime\publish-prod.ps1',
    'scripts\release\runtime\confirm-yn.ps1',
    'scripts\release\checksum-manifest.ps1'
)
foreach ($rel in $deliveryDocs) {
    if (-not (Test-Path -LiteralPath (Join-Path $RepoRoot $rel))) { Fail "Missing required file: $rel" }
}

$stage = Join-Path ([IO.Path]::GetTempPath()) ('kb-release-' + [Guid]::NewGuid().ToString('N'))
$parentExisted = Test-Path -LiteralPath $OutputRoot
try {
    New-Item -ItemType Directory -Force -Path $stage | Out-Null
    & robocopy $RepoRoot $stage /E /NFL /NDL /NJH /NJS /nc /ns /np `
        /XD .git .venv venv __pycache__ .pytest_cache .mypy_cache .ruff_cache .delivery-dev ai-governance `
        /XF .env docker-compose.yml *.pyc
    if ($LASTEXITCODE -ge 8) { throw "robocopy failed with exit $LASTEXITCODE" }

    $forbidden = @(Get-ChildItem -LiteralPath $stage -Recurse -Force -ErrorAction SilentlyContinue | Where-Object {
            $_.Name -eq '.env' -or $_.Name -eq '.git' -or $_.Name -eq '.venv' -or
            $_.Name -eq '__pycache__' -or $_.Name -eq '.pytest_cache' -or $_.Name -eq 'docker-compose.yml'
        })
    if ($forbidden.Count -gt 0) { throw 'Package contains a forbidden DEV, secret, or cache path' }
    $packedMcp = Join-Path $stage 'mcp.json'
    if (Test-Path -LiteralPath $packedMcp) { Remove-Item -LiteralPath $packedMcp -Force }
    if (Test-Path -LiteralPath $packedMcp) { throw 'Root mcp.json is still in the package' }
    foreach ($rel in $deliveryDocs) {
        if (-not (Test-Path -LiteralPath (Join-Path $stage $rel))) { throw "Package missing delivery file: $rel" }
    }

    $utf8 = New-Object Text.UTF8Encoding $false
    $manifest = [ordered]@{
        product = '024-KnowledgeBase'
        version = $Version
        releaseDirectory = $directoryName
        gitRevision = $head
        releaseStatus = 'official'
        builtAt = [DateTime]::UtcNow.ToString('o')
        packageKind = 'source'
        excluded = @('.git', '.venv', '__pycache__', '.pytest_cache', '.env', 'docker-compose.yml', 'mcp.json')
        deliveryDocs = @($deliveryDocs)
        prodRoot = 'E:\01_Work\04_Prod\01_Personal\024-KnowledgeBase'
        prodPort = 8093
        indexWrite = 'INDEX.md only'
    }
    [IO.File]::WriteAllText((Join-Path $stage 'RELEASE-MANIFEST.json'), (($manifest | ConvertTo-Json -Depth 5) + [Environment]::NewLine), $utf8)

    . (Join-Path $PSScriptRoot 'checksum-manifest.ps1')
    Write-ReleaseChecksumManifest -StageRoot $stage

    if (-not $parentExisted) { New-Item -ItemType Directory -Force -Path $OutputRoot | Out-Null }
    Move-Item -LiteralPath $stage -Destination $releaseRoot
    Write-Host "[package-release] PASS $releaseRoot"
}
catch {
    if (Test-Path -LiteralPath $stage) { Remove-Item -LiteralPath $stage -Recurse -Force -ErrorAction SilentlyContinue }
    if (-not $parentExisted -and (Test-Path -LiteralPath $OutputRoot)) {
        $left = @(Get-ChildItem -LiteralPath $OutputRoot -Force -ErrorAction SilentlyContinue)
        if ($left.Count -eq 0) { Remove-Item -LiteralPath $OutputRoot -Force -ErrorAction SilentlyContinue }
    }
    Write-Host "[package-release] FAIL: $($_.Exception.Message)"
    exit 1
}
exit 0
