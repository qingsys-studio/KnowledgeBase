# 收件箱按天自动归档已退役。默认只提示，不移动任何文件。
[CmdletBinding()]
param(
    [string]$KbRoot = $(if ($env:KB_ROOT) { $env:KB_ROOT } else { 'E:\02_Personal\02_Knowledge' }),
    [int]$Days = 14,
    [switch]$ConfirmArchive
)

$ErrorActionPreference = 'Stop'
Write-Host "已退役，不再按 14 天自动搬家。"
Write-Host "知识库根目录: $KbRoot"
Write-Host "Days=$Days 仅保留兼容参数，默认不会移动文件。"
if ($ConfirmArchive) {
    Write-Host "即使传入 -ConfirmArchive，本脚本也不再自动归档。归档须由人工确认后手工移动到 99-archive/。"
}
Write-Host "moved 0"
exit 0
