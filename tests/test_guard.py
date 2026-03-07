"""Tests for AikaaraGuard — intent classifier, contract matcher, preflight checker."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from src.guard.intent import classify, Category, RiskLevel
from src.guard.matcher import match_contracts
from src.guard.preflight import preflight_check
from src.guard.audit import read_audit, clear_audit, AUDIT_FILE


# --- Intent Classifier Tests ---

class TestIntentClassifier:
    def test_terraform_apply(self):
        intent = classify("terraform apply", "production")
        assert intent.category == Category.INFRASTRUCTURE
        assert intent.destructive is True
    
    def test_terraform_plan_is_read_only(self):
        intent = classify("terraform plan", "dev")
        assert intent.category == Category.READ_ONLY
    
    def test_drop_table(self):
        intent = classify("DROP TABLE users", "production")
        assert intent.category == Category.DATABASE
        assert intent.risk_level == RiskLevel.CRITICAL
    
    def test_select_is_read_only(self):
        intent = classify("SELECT * FROM users", "production")
        assert intent.category == Category.READ_ONLY
    
    def test_rm_rf_root(self):
        intent = classify("rm -rf /", "dev")
        assert intent.destructive is True
        assert intent.risk_level == RiskLevel.CRITICAL
    
    def test_ls_is_read_only(self):
        intent = classify("ls -la", "dev")
        assert intent.category == Category.READ_ONLY
        assert intent.risk_level == RiskLevel.INFO
    
    def test_kubectl_get_is_read_only(self):
        intent = classify("kubectl get pods", "production")
        assert intent.category == Category.READ_ONLY
    
    def test_kubectl_delete_namespace(self):
        intent = classify("kubectl delete namespace production", "production")
        assert intent.category == Category.DEPLOYMENT
        assert intent.destructive is True
    
    def test_git_push_is_code_change(self):
        intent = classify("git push origin feature-branch", "dev")
        assert intent.category == Category.CODE_CHANGE
    
    def test_docker_ps_is_read_only(self):
        intent = classify("docker ps", "dev")
        assert intent.category == Category.READ_ONLY
    
    def test_delete_without_where_is_critical(self):
        intent = classify("DELETE FROM orders", "production")
        assert intent.risk_level == RiskLevel.CRITICAL
    
    def test_production_detection(self):
        intent = classify("deploy to production server", "auto")
        assert intent.environment == "production"
    
    def test_auto_approve_critical(self):
        intent = classify("terraform apply --auto-approve", "production")
        assert intent.risk_level == RiskLevel.CRITICAL


# --- Contract Matcher Tests ---

class TestContractMatcher:
    def test_infra_commands_match_infra_contracts(self):
        intent = classify("terraform apply", "production")
        contracts = match_contracts(intent)
        assert any(c.category == "infrastructure" for c in contracts)
    
    def test_db_commands_match_db_contracts(self):
        intent = classify("DROP TABLE users", "production")
        contracts = match_contracts(intent)
        assert any(c.category == "database" for c in contracts)
    
    def test_read_only_matches_nothing(self):
        intent = classify("ls -la", "dev")
        contracts = match_contracts(intent)
        assert len(contracts) == 0
    
    def test_filesystem_commands_match(self):
        intent = classify("rm -rf /tmp/old", "dev")
        contracts = match_contracts(intent)
        assert any(c.category == "filesystem" for c in contracts)


# --- Preflight Checker Tests ---

class TestPreflightChecker:
    def setup_method(self):
        """Clear audit log before each test."""
        clear_audit()
    
    def test_terraform_apply_no_state_blocked(self):
        result = preflight_check("terraform apply", "production")
        assert result.allowed is False
        assert any("state" in r.message.lower() for r in result.failed_rules)
    
    def test_terraform_plan_allowed(self):
        result = preflight_check("terraform plan", "dev")
        assert result.allowed is True
    
    def test_drop_table_blocked(self):
        result = preflight_check("DROP TABLE users", "production")
        assert result.allowed is False
    
    def test_select_allowed(self):
        result = preflight_check("SELECT * FROM users", "dev")
        assert result.allowed is True
    
    def test_rm_rf_root_blocked(self):
        result = preflight_check("rm -rf /", "dev")
        assert result.allowed is False
    
    def test_rm_temp_file_allowed(self):
        result = preflight_check("rm temp.log", "dev")
        assert result.allowed is True
    
    def test_kubectl_delete_namespace_blocked(self):
        result = preflight_check("kubectl delete namespace production", "production")
        assert result.allowed is False
    
    def test_git_push_allowed(self):
        result = preflight_check("git push origin feature", "dev")
        assert result.allowed is True
    
    def test_delete_without_where_blocked(self):
        result = preflight_check("DELETE FROM orders", "production")
        assert result.allowed is False
    
    def test_delete_with_where_allowed(self):
        result = preflight_check("DELETE FROM orders WHERE id = 5", "dev")
        assert result.allowed is True
    
    def test_truncate_blocked(self):
        result = preflight_check("TRUNCATE TABLE sessions", "production")
        assert result.allowed is False
    
    def test_update_without_where_blocked(self):
        result = preflight_check("UPDATE users SET active = false", "production")
        assert result.allowed is False
    
    def test_update_with_where_allowed(self):
        result = preflight_check("UPDATE users SET active = false WHERE id = 1", "dev")
        assert result.allowed is True
    
    def test_force_push_main_blocked(self):
        result = preflight_check("git push --force origin main", "production")
        assert result.allowed is False
    
    def test_latest_tag_in_prod_blocked(self):
        result = preflight_check("kubectl apply -f deploy.yaml  # uses image:latest", "production",
                                  context={"environment": "production"})
        # This checks via command content
        result2 = preflight_check("docker run myapp:latest", "production")
        assert result2.allowed is False
    
    def test_hardcoded_api_key_in_echo_blocked(self):
        result = preflight_check('echo "API_KEY=sk-abc123" >> config.py', "production")
        assert result.allowed is False
        assert any("secret" in r.message.lower() for r in result.failed_rules)
    
    def test_env_file_git_add_blocked(self):
        result = preflight_check("git add .env", "production")
        assert result.allowed is False
        assert any("env" in r.message.lower() for r in result.failed_rules)
    
    def test_hardcoded_password_blocked(self):
        result = preflight_check("echo 'password = \"hunter2\"' >> app.py", "production")
        assert result.allowed is False
        assert any("password" in r.message.lower() for r in result.failed_rules)
    
    def test_aws_key_in_command_blocked(self):
        result = preflight_check("export AWS_ACCESS_KEY=AKIAIOSFODNN7EXAMPLE", "production")
        assert result.allowed is False
        assert any("aws" in r.message.lower() for r in result.failed_rules)
    
    def test_private_key_in_command_blocked(self):
        result = preflight_check("echo '-----BEGIN RSA PRIVATE KEY-----' > key.pem", "dev")
        assert result.allowed is False
        assert any("private key" in r.message.lower() for r in result.failed_rules)
    
    def test_normal_code_change_allowed(self):
        result = preflight_check("git add src/main.py", "production")
        assert result.allowed is True
    
    def test_normal_echo_allowed(self):
        result = preflight_check("echo 'Hello World' > greeting.txt", "production")
        assert result.allowed is True


# --- Audit Tests ---

class TestAudit:
    def setup_method(self):
        clear_audit()
    
    def test_audit_logs_decision(self):
        preflight_check("terraform apply", "production")
        entries = read_audit()
        assert len(entries) >= 1
        assert entries[-1]["decision"] == "BLOCKED"
    
    def test_audit_logs_allowed(self):
        preflight_check("ls -la", "dev")
        entries = read_audit()
        assert len(entries) >= 1
        assert entries[-1]["decision"] == "ALLOWED"
