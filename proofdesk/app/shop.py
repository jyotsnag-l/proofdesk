"""Demo shop: log in, then place an order."""
import os, secrets
from contextlib import asynccontextmanager

import httpx
import psycopg
from fastapi import FastAPI, Header, HTTPException, Request
from pydantic import BaseModel, Field

from app.logs import add_logging

# Settings come from the environment, so we can break them on purpose later.
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://shop:shop@db:5432/shop")
PAYMENT_URL = os.getenv("PAYMENT_URL", "http://payment:8001/pay")
TOKEN_MINUTES = int(os.getenv("TOKEN_MINUTES", "30"))
PRICES = {"book": 300, "pen": 20}


def db():
    return psycopg.connect(DATABASE_URL, connect_timeout=3)


@asynccontextmanager
async def lifespan(app):
    with db() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS sessions (
            token text PRIMARY KEY, username text, expires_at timestamptz)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS orders (
            id serial PRIMARY KEY, username text, item text,
            quantity int, amount int, created_at timestamptz DEFAULT now())""")
    yield


app = FastAPI(title="Demo shop", lifespan=lifespan)
add_logging(app, "shop")


class Login(BaseModel):
    username: str
    password: str


class Order(BaseModel):
    item: str
    quantity: int = Field(gt=0, le=10)


@app.post("/login")
def login(body: Login):
    if (body.username, body.password) != ("demo", "demo123"):  # demo account only
        raise HTTPException(401, "Wrong username or password")
    token = secrets.token_hex(16)
    with db() as conn:
        conn.execute(
            "INSERT INTO sessions VALUES (%s, %s, now() + make_interval(mins => %s))",
            (token, body.username, TOKEN_MINUTES))
    return {"token": token}


@app.post("/orders")
def create_order(order: Order, request: Request, authorization: str = Header("")):
    if order.item not in PRICES:
        raise HTTPException(404, "Unknown item")
    token = authorization.removeprefix("Bearer ")
    with db() as conn:
        row = conn.execute(
            "SELECT username FROM sessions WHERE token = %s AND expires_at > now()",
            (token,)).fetchone()
    if not row:
        raise HTTPException(401, "Login expired or invalid")

    amount = PRICES[order.item] * order.quantity
    try:
        httpx.post(PAYMENT_URL, json={"amount": amount}, timeout=3,
                   headers={"x-request-id": request.state.request_id}).raise_for_status()
    except httpx.TimeoutException:
        raise HTTPException(504, "Payment service timed out")
    except httpx.HTTPError:
        raise HTTPException(502, "Payment service failed")

    with db() as conn:
        order_id = conn.execute(
            "INSERT INTO orders (username, item, quantity, amount) "
            "VALUES (%s, %s, %s, %s) RETURNING id",
            (row[0], order.item, order.quantity, amount)).fetchone()[0]
    return {"order_id": order_id, "amount": amount, "status": "placed"}
