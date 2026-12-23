# push.ps1 — Tyrion v10.1 Automated Pre-Flight Verification & GitHub Push Script (Windows PowerShell)
param(
    [string]$RemoteUrl = "git@github.com:salohiddinayydigital-sudo/ai-ads.git"
)
$ErrorActionPreference = 'Stop'

$vaultRoot = $PSScriptRoot
if (-not $vaultRoot) { $vaultRoot = (Get-Location).Path }
Set-Location $vaultRoot

$pyCmd = if (Get-Command py -ErrorAction SilentlyContinue) { "py" } else { "python" }

Write-Host "====================================================================" -ForegroundColor Cyan
Write-Host "  🚀 TYRION v10.1 — GITHUB PRE-PUSH VERIFICATION & DEPLOY" -ForegroundColor Green
Write-Host "====================================================================" -ForegroundColor Cyan

Write-Host "[1/5] TyrionShield 6-qavatli xavfsizlik tekshiruvi..." -ForegroundColor White
& $pyCmd tools\tyrion-shield.py scan
if ($LASTEXITCODE -ne 0) { throw "TyrionShield xavfsizlik tekshiruvidan o'tmadi!" }

Write-Host "[2/5] Bilim qatlami va Katalog sinxronligi tekshiruvi..." -ForegroundColor White
& $pyCmd tools\vault-audit.py . --gate
& $pyCmd tools\catalog.py check
& $pyCmd tools\catalog.py drift

Write-Host "[3/5] Eval Suite (24/24 stsenariy) tekshiruvi..." -ForegroundColor White
& $pyCmd tools\skill-eval.py

Write-Host "[4/5] Doctor salomatlik tekshiruvi..." -ForegroundColor White
& $pyCmd tools\doctor.py --quick

$targetBranch = (git branch --show-current).Trim()
if (-not $targetBranch) { throw "Detached HEAD: branch nomi aniqlanmadi - avval branch'ga o'ting." }

Write-Host "[5/5] '$targetBranch' branch GitHub'ga yuklanmoqda..." -ForegroundColor Yellow
$currentUrl = (git remote get-url origin 2>$null)
if ($LASTEXITCODE -ne 0 -or -not $currentUrl) {
    git remote add origin $RemoteUrl
    Write-Host "  origin qo'shildi: $RemoteUrl"
} elseif ($currentUrl.Trim() -ne $RemoteUrl) {
    Write-Host "  origin allaqachon boshqa manzilga qaratilgan ($currentUrl) - o'zgartirilmaydi." -ForegroundColor Yellow
}
# Teglar o'z-o'zidan yuborilmaydi: kerak bo'lsa aniq `git push origin <teg>`.
git push -u origin $targetBranch
if ($LASTEXITCODE -ne 0) { throw "git push muvaffaqiyatsiz tugadi" }
Write-Host "✅ Tyrion v10.1 '$targetBranch' GitHub'ga yuklandi!" -ForegroundColor Green
