from pathlib import Path

from src.parser import parse
from src.verifier import verify_contract


CONTRACT_PATH = Path(__file__).resolve().parents[1] / "contracts" / "security" / "hardcoded_secrets.aspec"


def load_contract():
    program = parse(CONTRACT_PATH.read_text())
    return program.contracts[0]


def test_clean_source_passes(tmp_path):
    target = tmp_path / "clean_module.py"
    target.write_text(
        "def greet(name):\n"
        "    return f'hello {name}'\n"
    )

    result = verify_contract(load_contract(), str(target))
    assert result.ok is True



def test_password_literal_fails(tmp_path):
    target = tmp_path / "bad_password.py"
    target.write_text(
        "password = \"hunter2\"\n"
        "def greet(name):\n"
        "    return f'hello {name}'\n"
    )

    result = verify_contract(load_contract(), str(target))
    assert result.ok is False
    assert any(not check.passed for check in result.checks)



def test_private_key_fails(tmp_path):
    target = tmp_path / "bad_key.py"
    target.write_text(
        "PRIVATE_KEY = '''-----BEGIN PRIVATE KEY-----\nabc\n-----END PRIVATE KEY-----'''\n"
    )

    result = verify_contract(load_contract(), str(target))
    assert result.ok is False
    assert any("private key" in check.name.lower() or not check.passed for check in result.checks)
