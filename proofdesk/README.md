# ProofDesk
An AI incident investigation agent that has to prove its answers.

Step 1: a demo shop that the agent will later investigate.

## Run
1. Start Docker Desktop.
2. `docker compose up --build`
3. Open http://localhost:8000/docs to try the requests.

## Check it works (second terminal)
    pip install httpx
    python tests/smoke.py

## Break it on purpose
    python scripts/faults.py expired_login
Options: expired_login, db_down, wrong_payment_url, slow_payment, off
