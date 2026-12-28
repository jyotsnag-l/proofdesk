"""Switch on one fault, place an order, and show what happened.

Usage: python scripts/faults.py slow_payment
"""
import os, subprocess, sys, time
import httpx

SHOP = "http://localhost:8000"
FAULTS = {
    "off": {},
    "expired_login": {"TOKEN_MINUTES": "-1"},
    "db_down": {},  # handled below by stopping the database
    "wrong_payment_url": {"PAYMENT_URL": "http://payment:8001/wrong"},
    "slow_payment": {"PAYMENT_DELAY": "5"},
}


def compose(*args, env=None):
    subprocess.run(["docker", "compose", *args], check=True,
                   env={**os.environ, **(env or {})})


def wait_for_shop():
    for _ in range(30):
        try:
            httpx.get(f"{SHOP}/docs", timeout=2).raise_for_status()
            time.sleep(2)  # give the payment service a moment too
            return
        except httpx.HTTPError:
            time.sleep(1)
    sys.exit("Shop did not start. Run: docker compose logs shop")


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in FAULTS:
        sys.exit("Choose one of: " + ", ".join(FAULTS))
    name = sys.argv[1]

    compose("up", "-d", env=FAULTS[name])  # also undoes the previous fault
    wait_for_shop()
    login = httpx.post(f"{SHOP}/login", timeout=10,
                       json={"username": "demo", "password": "demo123"})
    login.raise_for_status()
    if name == "db_down":
        compose("stop", "db")  # stop it after login, so the order is what fails

    order = httpx.post(f"{SHOP}/orders", json={"item": "book", "quantity": 1},
                       headers={"Authorization": f"Bearer {login.json()['token']}"},
                       timeout=20)
    print(f"\nFault: {name}\nResult: {order.status_code} {order.text}")


if __name__ == "__main__":
    main()
