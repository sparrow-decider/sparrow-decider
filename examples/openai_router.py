"""Send easy messages to a small chat model and hard ones to a large one.

    python examples/openai_router.py                                    # shows the choice only
    OPENAI_API_KEY=... python examples/openai_router.py SMALL LARGE     # pip install "sparrow-decider[openai]"

Any OpenAI-compatible server works: set OPENAI_BASE_URL.
"""
import sys

from sparrow_decider.integrations.router import ModelRouter

small, large = sys.argv[1:3] if len(sys.argv) > 2 else ("small-model", "large-model")
router = ModelRouter({small: "greeting, thanks or small talk",
                      large: "write code, debug an error, or analyse data"}, default=large)

for text in ["thanks, have a nice day!", "debug this python error in my code", "what about the other one?"]:
    messages = [{"role": "user", "content": text}]
    route = router.pick(messages)
    print(f"{text!r} -> {route.model} ({route.reason})")
    if len(sys.argv) > 2:
        from openai import OpenAI
        print("   ", router.create(OpenAI(), messages=messages).choices[0].message.content)
