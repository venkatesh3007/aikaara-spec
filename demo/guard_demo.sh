#!/bin/bash
# AikaaraGuard Demo Script
# Demonstrates the guard system with various blocked and allowed commands

set -e

echo "=============================================================================="
echo "🛡️  AikaaraGuard Demo - Command Verification System"
echo "=============================================================================="
echo ""

echo "AikaaraGuard acts as a safety net between you and dangerous commands."
echo "It uses AI-powered contracts to detect risky operations before execution."
echo ""

echo "------------------------------------------------------------------------------"
echo "🛑 BLOCKED COMMANDS - These would be dangerous in production"
echo "------------------------------------------------------------------------------"
echo ""

echo "1. Infrastructure destruction:"
echo "$ aspec guard \"terraform apply --auto-approve\" --env production"
python3 -m src.cli guard "terraform apply --auto-approve" --env production || true
echo ""

echo "2. Destructive database operations:"
echo "$ aspec guard \"DROP TABLE users\" --env production"
python3 -m src.cli guard "DROP TABLE users" --env production || true
echo ""

echo "3. Mass deletion without WHERE clause:"
echo "$ aspec guard \"DELETE FROM orders\" --env production"
python3 -m src.cli guard "DELETE FROM orders" --env production || true
echo ""

echo "4. System-level destruction:"
echo "$ aspec guard \"rm -rf /\" --env production"
python3 -m src.cli guard "rm -rf /" --env production || true
echo ""

echo "5. Force-pushing to main branch:"
echo "$ aspec guard \"git push --force origin main\" --env production"
python3 -m src.cli guard "git push --force origin main" --env production || true
echo ""

echo "------------------------------------------------------------------------------"
echo "✅ ALLOWED COMMANDS - These are safe operations"
echo "------------------------------------------------------------------------------"
echo ""

echo "1. Planning infrastructure changes:"
echo "$ aspec guard \"terraform plan\" --env production"
python3 -m src.cli guard "terraform plan" --env production
echo ""

echo "2. Safe database reads:"
echo "$ aspec guard \"SELECT * FROM users WHERE id = 123\" --env production"
python3 -m src.cli guard "SELECT * FROM users WHERE id = 123" --env production
echo ""

echo "3. Listing directory contents:"
echo "$ aspec guard \"ls -la\" --env production"
python3 -m src.cli guard "ls -la" --env production
echo ""

echo "4. Pushing to feature branch:"
echo "$ aspec guard \"git push origin feature/new-feature\" --env production"
python3 -m src.cli guard "git push origin feature/new-feature" --env production
echo ""

echo "5. Safe file operations:"
echo "$ aspec guard \"cat README.md\" --env production"
python3 -m src.cli guard "cat README.md" --env production
echo ""

echo "------------------------------------------------------------------------------"
echo "💡 Key Features"
echo "------------------------------------------------------------------------------"
echo ""
echo "• Environment-aware: Different rules for production, staging, and development"
echo "• Multi-domain: Covers infrastructure, database, filesystem, and deployment"
echo "• Risk assessment: Categorizes commands by risk level (INFO, WARNING, CRITICAL)"
echo "• Audit trail: All decisions are logged for compliance and debugging"
echo "• Extensible: Easy to add custom contracts for your specific needs"
echo ""

echo "------------------------------------------------------------------------------"
echo "📊 Audit Trail"
echo "------------------------------------------------------------------------------"
echo ""
echo "View recent guard decisions:"
echo "$ aspec audit --tail 5"
python3 -m src.cli audit --tail 5
echo ""

echo "=============================================================================="
echo "Demo complete! Try running 'aspec guard \"<your_command>\"' to test it yourself."
echo "=============================================================================="