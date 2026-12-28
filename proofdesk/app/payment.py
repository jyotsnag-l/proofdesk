"""A fake payment service. No real money is involved."""
import os, time

from fastapi import FastAPI
from pydantic import BaseModel
from app.logs import add_logging

app = FastAPI(title="Fake payment service")
add_logging(app, "payment")


class Payment(BaseModel):
    amount: int


@app.post("/pay")
def pay(payment: Payment):
    time.sleep(float(os.getenv("PAYMENT_DELAY", "0")))  # fault switch
    return {"status": "paid", "amount": payment.amount}
