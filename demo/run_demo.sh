#!/bin/bash
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(dirname "$DIR")"

echo "========================================"
echo "  AikaaraSpec Verification Demo"
echo "========================================"
echo ""

echo "📋 Contract: payment.aspec"
echo "---"
cat "$DIR/payment.aspec"
echo ""
echo "========================================"

echo ""
echo "✅ Testing CORRECT implementation..."
echo "---"
cd "$ROOT"
python -m src.cli verify "$DIR/payment.aspec" "$DIR/payment_correct.py" || true

echo ""
echo "========================================"
echo ""
echo "🐛 Testing BUGGY implementation..."
echo "---"
python -m src.cli verify "$DIR/payment.aspec" "$DIR/payment_buggy.py" || true

echo ""
echo "========================================"
echo "Done."
