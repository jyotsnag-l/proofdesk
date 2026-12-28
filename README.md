# ProofDesk

An AI incident investigation agent that has to prove its answers.

A customer says, "My order isn't going through." ProofDesk runs read-only checks, decides which causes are proven by evidence, and writes a report with a suggested fix and a customer reply. If nothing is proven, it says the cause is unknown and writes an escalation note.

## How it works

```mermaid
flowchart LR
    A[Complaint] --> B[Gemini picks checks]
    B --> C[Code runs checks]
    C --> D{Cause proven?}
    D -- Yes --> E[Report and customer reply]
    D -- No --> F[Escalation note]
    E --> G[Person approves and saves case]
    F --> G
```

Code decides the root cause. Gemini chooses the checks and explains the results.

## What it can investigate

| Fault (switched on deliberately) | Evidence used |
|---|---|
| Expired login | 401 response and token lifetime setting |
| Database down | Database readiness check |
| Wrong payment URL | 502 response and URL setting |
| Slow payment | 504 timeout |
| Missing table | No check exists, so the expected answer is "unknown" |

## Tech stack

Python, FastAPI, PostgreSQL with pgvector (finds similar past cases), Gemini API, Docker Compose, Streamlit, pandas, pytest.

## Setup

You need Docker Desktop, Python and a Gemini API key. Create a `.env` file in this folder:

    GEMINI_API_KEY=your-key-here

Then run:

    docker compose up --build -d
    pip install -r requirements-dev.txt

## Use

    python scripts/faults.py slow_payment
    python scripts/agent.py "My order isn't going through"
    python scripts/approve.py

## Test and measure

    pytest
    python scripts/score.py 3
    streamlit run dashboard.py

## Results

Three runs of each of the five faults (15 test runs per method).

| Method | Correct | Average seconds |
|---|---|---|
| ProofDesk agent | 15 of 15 | 10.3 |
| AI reading logs only | 12 of 15 | 2.4 |

All three extra correct answers came from one scenario, the missing table. The agent also took about four times as long. This is too small a test to show a general advantage.

![Overall accuracy of both methods](proofdesk/docs/dashboard.png)

![Real cause compared with each method's answer](proofdesk/docs/confusion-matrix.png)

## Where it went wrong

In the missing table test, AI reading only the logs answered "database down" in all three runs. The expected answer was "unknown", because no check covers a missing table. The likely reason is that it saw a database error and picked the closest cause on its list.

The agent answered "unknown": its database check did not prove that the database was down, and code only accepts a cause that a check confirms.

The agent made no wrong diagnosis in these runs. That does not mean it cannot.

## Limits

- The 15 test runs repeat five scenarios; they are not 15 different problems.
- This is a small demo shop with faults I injected, not a production system.
- The faults and checks were designed together, so the score does not show how it handles unfamiliar problems.
- The comparison is not equal: the agent can read settings, while "AI alone" sees only logs.
- Similar past cases are shown to the reviewer but do not change the diagnosis.
