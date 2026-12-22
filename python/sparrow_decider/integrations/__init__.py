"""Optional integrations. Each module needs its own extra and is imported only when you ask for it:

    sparrow_decider.integrations.langchain    pip install "sparrow-decider[langchain]"
    sparrow_decider.integrations.llamaindex   pip install "sparrow-decider[llamaindex]"
    sparrow_decider.integrations.strands      pip install "sparrow-decider[strands]"
    sparrow_decider.integrations.mcp          pip install "sparrow-decider[mcp]"
    sparrow_decider.integrations.router       no extra; works with any OpenAI-style client

Everywhere a `decider` is accepted it can be a decider, a model name, a .sparrow path, a server
URL, or None for the default.
"""
