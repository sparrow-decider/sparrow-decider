"""Three decisions with the bundled model. No network, no key.  python examples/quickstart.py"""
from sparrow_decider import connect

d = connect()
message = "User: I was charged twice for order 1182, I want my money back"

tool = d.choose(message, "Which tool fits this request?", {
    "flights": "search and book flights", "refunds": "refund a payment",
    "weather": "forecasts for a city", "calendar": "create or move meetings"})
print("tool:   ", tool.value, tool.probability)

urgency = d.score(message, "How urgent is this?", ["can wait", "today", "right now"])
print("urgency:", "unsure" if urgency.unsure else urgency.label, urgency.probability)

upset = d.yes_no(message, "Is the user upset?")
# value is None when unsure; or_else supplies what to do then
print("upset:  ", upset.or_else(lambda r: f"unsure (leans {'yes' if r.best else 'no'}): ask a person or a larger model"))
