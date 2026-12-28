"""Review the latest report. Approved cases are saved and searchable.

Usage: python scripts/approve.py
"""
import json, sys

import httpx
import psycopg

import agents

DB = "postgresql://shop:shop@localhost:5433/shop"


def embed(text):
    model = agents.setting("GEMINI_EMBED_MODEL", "gemini-embedding-2")
    response = httpx.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:embedContent",
        headers={"x-goog-api-key": agents.setting("GEMINI_API_KEY")}, timeout=60,
        json={"content": {"parts": [{"text": text}]}})
    response.raise_for_status()
    return json.dumps(response.json()["embedding"]["values"])


def setup(conn):
    conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    conn.execute("""CREATE TABLE IF NOT EXISTS cases (
        id serial PRIMARY KEY, report jsonb, embedding vector)""")


def similar(conn, vector):
    return conn.execute(
        "SELECT report, 1 - (embedding <=> %s::vector) FROM cases "
        "ORDER BY embedding <=> %s::vector LIMIT 1", (vector, vector)).fetchone()


def save(conn, report, vector):
    conn.execute("INSERT INTO cases (report, embedding) VALUES (%s, %s::vector)",
                 (json.dumps(report), vector))


def main():
    reports = sorted((agents.ROOT / "reports").glob("*.json"))
    if not reports:
        sys.exit("No report yet. Run scripts/agent.py first.")
    report = json.loads(reports[-1].read_text(encoding="utf-8"))
    print(json.dumps(report, indent=2))
    # Compare on the symptoms (check results), not only the complaint wording.
    vector = embed(report["complaint"] + " " + json.dumps(report["checks"]))
    with psycopg.connect(DB) as conn:
        setup(conn)
        past = similar(conn, vector)
        if past:
            print(f"\nMost similar approved case ({past[1]:.0%}): {past[0]['root_cause']}")
        if input("\nApprove this diagnosis? (y/n) ").strip().lower() == "y":
            save(conn, report, vector)
            print("Saved.")


if __name__ == "__main__":
    main()
