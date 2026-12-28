"""Four read-only checks. Each returns (cause, verdict, evidence).

Run after a fault: python scripts/checks.py
"""
import json, subprocess

GOOD_PAYMENT_URL = "http://payment:8001/pay"


def compose(*args):
    return subprocess.run(["docker", "compose", *args], capture_output=True,
                          text=True, encoding="utf-8", errors="replace")


def setting(name):
    return compose("exec", "-T", "shop", "printenv", name).stdout.strip()


def last_order():
    """The newest /orders line in the shop log, or None."""
    found = None
    for line in compose("logs", "--no-log-prefix", "shop").stdout.splitlines():
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict) and entry.get("path") == "/orders":
            found = entry
    return found


def check_login(order):
    status, minutes = order["status"], setting("TOKEN_MINUTES")
    evidence = f"order status {status}, TOKEN_MINUTES={minutes}"
    if status == 401:
        bad = minutes.lstrip("-").isdigit() and int(minutes) <= 0
        return "expired_login", "confirmed" if bad else "unclear", evidence
    passed = status in (200, 502, 504)  # these happen only after login passes
    return "expired_login", "ruled out" if passed else "unclear", evidence


def check_database(order):
    result = compose("exec", "-T", "db", "pg_isready", "-h", "127.0.0.1", "-U", "shop")
    evidence = (result.stdout + result.stderr).strip()
    if result.returncode != 0:
        return "db_down", "confirmed", evidence
    failed_earlier = "OperationalError" in (order["error"] or "")
    return "db_down", "unclear" if failed_earlier else "ruled out", evidence


def check_payment_url(order):
    url = setting("PAYMENT_URL")
    evidence = f"order status {order['status']}, PAYMENT_URL={url}"
    if url == GOOD_PAYMENT_URL:
        return "wrong_payment_url", "ruled out", evidence
    verdict = "confirmed" if order["status"] == 502 else "unclear"
    return "wrong_payment_url", verdict, evidence


def check_slow_payment(order):
    status = order["status"]
    evidence = f"order status {status}, took {order['duration_ms']} ms"
    verdict = {504: "confirmed", 200: "ruled out"}.get(status, "unclear")
    return "slow_payment", verdict, evidence


CHECKS = [check_login, check_database, check_payment_url, check_slow_payment]


def main():
    order = last_order()
    if order is None:
        raise SystemExit("No order found in the logs. Run scripts/faults.py first.")
    for check in CHECKS:
        cause, verdict, evidence = check(order)
        print(f"{cause:18} {verdict:10} {evidence}")


if __name__ == "__main__":
    main()
