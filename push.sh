#!/usr/bin/env bash
# push.sh — Tyrion v10.0 Automated Pre-Flight Verification & GitHub Push Script
set -euo pipefail

VAULT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$VAULT_ROOT"

PY_CMD="python3"
command -v python3 >/dev/null 2>&1 || PY_CMD="python"

echo "===================================================================="
echo "  🚀 TYRION v10.0 — GITHUB PRE-PUSH VERIFICATION & DEPLOY"
echo "===================================================================="

echo "[1/5] Running TyrionShield Security Scan (Zero Secrets Gate)..."
"$PY_CMD" tools/tyrion-shield.py scan

echo "[2/5] Running Vault Audit & Catalog Sync Gate..."
"$PY_CMD" tools/vault-audit.py . --gate
"$PY_CMD" tools/catalog.py check
"$PY_CMD" tools/catalog.py drift

echo "[3/5] Running Behavioral Eval Suite (24/24)..."
"$PY_CMD" tools/skill-eval.py

echo "[4/5] Running System Doctor..."
"$PY_CMD" tools/doctor.py --quick

REMOTE_URL="${1:-git@github.com:salohiddinayydigital-sudo/ai-ads.git}"
BRANCH="$(git branch --show-current)"
if [ -z "$BRANCH" ]; then
    echo "✗ Detached HEAD: branch nomi aniqlanmadi — avval branch'ga o'ting." >&2
    exit 1
fi

echo "[5/5] Pushing branch '$BRANCH' ..."
if ! git remote get-url origin >/dev/null 2>&1; then
    git remote add origin "$REMOTE_URL"
    echo "  origin qo'shildi: $REMOTE_URL"
else
    CURRENT_URL="$(git remote get-url origin)"
    if [ "$CURRENT_URL" != "$REMOTE_URL" ]; then
        echo "  ⚠ origin allaqachon boshqa manzilga qaratilgan ($CURRENT_URL) — o'zgartirilmaydi."
    fi
fi
# Teglar o'z-o'zidan yuborilmaydi: kerak bo'lsa aniq `git push origin <teg>`.
git push -u origin "$BRANCH"
echo "✅ Successfully pushed branch '$BRANCH' to origin."
