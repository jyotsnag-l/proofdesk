"""Run while the services are up: logs in and places one order."""
import httpx

SHOP = "http://localhost:8000"
login = httpx.post(f"{SHOP}/login", json={"username": "demo", "password": "demo123"})
login.raise_for_status()
order = httpx.post(f"{SHOP}/orders", json={"item": "book", "quantity": 2},
                   headers={"Authorization": f"Bearer {login.json()['token']}"})
order.raise_for_status()
print("OK:", order.json())
