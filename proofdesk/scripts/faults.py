"""Switch on one fault, place an order, and show what happened.

Usage: python scripts/faults.py slow_payment
"""
import os, subprocess, sys, time
import httpx

SHOP = "http://localhost:8000"
FAULTS = {
    "off": {},
    "expired_login": {"TOKEN_MINUTES": "-1"},
    "db_down": {},
    "wrong_payment_url": {"PAYMENT_URL": "http://payment:8001/wrong"},
    "slow_payment": {"PAYMENT_DELAY": "5"},
    "missing_table": {},  # no check covers this: the agent should say "unknown"
}


def compose(*args, env=None):
    subprocess.run(["docker", "compose", *args], check=True,
                   env={**os.environ, **(env or {})})


def rename(old, new):
    compose("exec", "-T", "db", "psql", "-U", "shop", "-d", "shop",
            "-c", f"ALTER TABLE IF EXISTS {old} RENAME TO {new}")


def apply(name):
    compose("up", "-d", "--wait", "db")
    rename("orders_hidden", "orders")  # undo missing_table first
    compose("up", "-d", env=FAULTS[name])
    for _ in range(30):
        try:
            httpx.get(f"{SHOP}/docs", timeout=2).raise_for_status()
            break
        except httpx.HTTPError:
            time.sleep(1)
    else:
        sys.exit("Shop did not start. Run: docker compose logs shop")
    time.sleep(2)
    login = httpx.post(f"{SHOP}/login", timeout=10,
                       json={"username": "demo", "password": "demo123"})
    login.raise_for_status()
    if name == "db_down":
        compose("stop", "db")
    if name == "missing_table":
        rename("orders", "orders_hidden")
    order = httpx.post(f"{SHOP}/orders", json={"item": "book", "quantity": 1},
                       headers={"Authorization": f"Bearer {login.json()['token']}"},
                       timeout=20)
    print(f"Fault: {name} -> {order.status_code} {order.text}")


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in FAULTS:
        sys.exit("Choose one of: " + ", ".join(FAULTS))
    apply(sys.argv[1])
