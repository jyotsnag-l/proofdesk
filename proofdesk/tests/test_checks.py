import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import checks


def order(status, error=None):
    return {"status": status, "duration_ms": 10, "error": error}


def test_expired_login(monkeypatch):
    monkeypatch.setattr(checks, "setting", lambda name: "-1")
    assert checks.check_login(order(401))[1] == "confirmed"


def test_bad_token_is_not_proof_of_expiry(monkeypatch):
    monkeypatch.setattr(checks, "setting", lambda name: "30")
    assert checks.check_login(order(401))[1] == "unclear"


def test_slow_payment():
    assert checks.check_slow_payment(order(504))[1] == "confirmed"
    assert checks.check_slow_payment(order(500))[1] == "unclear"
