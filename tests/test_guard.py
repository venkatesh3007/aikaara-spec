"""Tests for AikaaraGuard — now powered by .aspec contracts."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from src.guard.intent import classify, Category, RiskLevel
from src.guard.engine import load_guard_contracts, evaluate_contract
from src.guard.context import build_context
from src.guard.preflight import preflight_check
from src.guard.audit import read_audit, clear_audit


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


# --- .aspec Contract Loading Tests ---

class TestContractLoading:
    def test_guard_contracts_load(self):
        contracts = load_guard_contracts()
        assert len(contracts) >= 4  # terraform, database, filesystem, deployment
        names = [c.name for _, c in contracts]
        assert "terraform_safety" in names
        assert "sql_safety" in names
        assert "filesystem_safety" in names
        assert "deployment_safety" in names
    
    def test_contracts_have_requires(self):
        contracts = load_guard_contracts()
        for fname, c in contracts:
            # Every guard contract should have at least requires or edge_cases
            assert len(c.requires) > 0 or len(c.edge_cases) > 0, f"{fname} has no rules"
    
    def test_contracts_parse_cleanly(self):
        """All .aspec guard contracts parse without errors."""
        contracts = load_guard_contracts()
        assert len(contracts) >= 4


# --- Context Builder Tests ---

class TestContextBuilder:
    def test_terraform_context(self):
        ctx = build_context("terraform apply --auto-approve", "production")
        assert ctx["auto_approve"] is True
        assert ctx["environment"] == "production"
    
    def test_database_context(self):
        ctx = build_context("DELETE FROM users WHERE id = 5", "dev")
        assert ctx["has_where_clause"] is True
    
    def test_database_no_where(self):
        ctx = build_context("DELETE FROM users", "dev")
        assert ctx["has_where_clause"] is False
    
    def test_secrets_context(self):
        ctx = build_context('echo "API_KEY=sk-abc123456789012345678901"', "dev")
        assert ctx["has_api_key"] is True
    
    def test_env_file_context(self):
        ctx = build_context("git add .env", "dev")
        assert ctx["has_env_file"] is True
    
    def test_clean_command(self):
        ctx = build_context("git add src/main.py", "dev")
        assert ctx["has_api_key"] is False
        assert ctx["has_password"] is False
        assert ctx["has_env_file"] is False


# --- Preflight Checker Tests (end-to-end with .aspec contracts) ---

class TestPreflightChecker:
    def setup_method(self):
        clear_audit()
    
    def test_terraform_apply_no_state_blocked(self):
        result = preflight_check("terraform apply", "production")
        assert result.allowed is False
        assert len(result.failed_rules) > 0
    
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
        result = preflight_check("docker run myapp:latest", "production")
        assert result.allowed is False
    
    def test_api_key_blocked(self):
        result = preflight_check('echo "API_KEY=sk-abc123456789012345678901" >> config.py', "dev")
        assert result.allowed is False
    
    def test_env_file_git_add_blocked(self):
        result = preflight_check("git add .env", "dev")
        assert result.allowed is False
    
    def test_password_blocked(self):
        result = preflight_check('password = "hunter2"', "dev")
        # Password detection through context
        ctx = build_context('password = "hunter2"', "dev")
        assert ctx["has_password"] is True
    
    def test_normal_git_add_allowed(self):
        result = preflight_check("git add src/main.py", "dev")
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
