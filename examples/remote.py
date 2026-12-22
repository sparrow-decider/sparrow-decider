"""The same calls against a server, sync and async.

    sparrow-decider serve --port 8000 &
    python examples/remote.py http://127.0.0.1:8000
"""
import asyncio
import sys

from sparrow_decider import SparrowError, connect, connect_async

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
TEAMS = {"billing": "charges, invoices, refunds", "travel": "flights, hotels, trips", "weather": "rain, sun, forecasts"}


async def many(messages):
    async with connect_async(URL, timeout=5) as d:
        return await asyncio.gather(*(d.choose(m, "Which team?", TEAMS) for m in messages))


try:
    with connect(URL, timeout=5, retries=2) as d:
        print("server:", d.health()["model"])
        print("one:   ", d.choose("my invoice is wrong", "Which team?", TEAMS).or_else("a person"))
    messages = ["will it rain tomorrow", "book me a flight to Oslo", "I want a refund"]
    for m, r in zip(messages, asyncio.run(many(messages))):
        print(f"{m!r} -> {r.or_else('a person')} ({r.probability:.2f})")
except SparrowError as e:
    sys.exit(f"{type(e).__name__}: {e}")
