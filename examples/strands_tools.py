"""Sparrow as tools for a Strands agent, and as its DecisionModel.

    pip install "sparrow-decider[strands]" && python examples/strands_tools.py
"""
import asyncio

from sparrow_decider.integrations.strands import SparrowDecisionModel, sparrow_tools

tools = sparrow_tools()  # Agent(tools=tools) lets your model call them; here we call one directly
choose = tools[0]
print(choose(text="I was charged twice, refund me", question="Which team?",
             options={"billing": "charges, invoices, refunds", "travel": "flights and hotels"}))

model = SparrowDecisionModel(descriptions={"billing": "charges, invoices, refunds", "travel": "flights and hotels"})
result = asyncio.run(model.ask("I was charged twice, refund me", {
    "team": {"question": "Which team should handle this?", "choices": ["billing", "travel"]}}))
print(result.answers)
