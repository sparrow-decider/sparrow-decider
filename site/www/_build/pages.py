"""The words on every page. Numbers are approved facts: call fact(id) for the approved wording, or
name the ids with uses() when a sentence is written by hand. Either one stops the build if a fact
is no longer approved."""
import json
import re
from html import unescape

from lib import *

P = {}          # path -> html
MSG = '"I was charged twice for order 1182, I want my money back"'
Q = "Which tool fits this request?"
TWO_B = f'<a href="{STRANDS}">Strands Decider 2B</a>'
TEACHER = f'The teacher was Vivek Raja\'s own unofficial fine-tune of a 4B model, made with the open source <a href="{STRANDS}">Strands Decider</a> project. It is not one of that project\'s releases.'
GPU_ONE = "One run on one rented GPU machine in December 2026, with the client on the same machine, so no network time is included. We have not repeated the test."
LABELS = "Amazon MASSIVE 1.1, English, 18 subjects, 2,028 validation messages. The classifier (TF-IDF with logistic regression) was trained on 11,514 labelled messages, Sparrow on none of them. At a 0.90 cut-off the classifier keeps 1,436 and Sparrow keeps 234. If you have plenty of labels, train a classifier"
SQUAD = "On 200 SQuAD 2.0 questions, the small E2B model on our server scores F1 70.6. The larger 26B-A4B scores 86.4. It ran on a different server, so its time is not shown."
TWO_B_IS = f'the open {TWO_B}, a far larger model that usually runs on a GPU,'
LOOKUP = "An embedding lookup of about 30 MB, with no training, was right on 414 to 428 of the same 600."
STILL_WRONG = "Confident wrong answers still happen. A cut-off reduces them and does not remove them."
NEW = '<span class="tag new">From version 0.5.0</span>'
LOOKUP_NANO = 'With no labelled examples, a free embedding lookup of about 30 MB did better than nano: right on 414 to 428 of 600 requests about 18 unfamiliar subjects, where nano was right on 300. <a href="/limits/#lookup">Details</a>'


ESP_GUIDE = f"{BLOB}docs/quickstart/esp32.md"
C_GUIDE = f"{BLOB}docs/quickstart/c.md"
CHIP_SHORT = "one C99 file with no malloc, about 73 KB of working memory, and 1.52 MB of flash for the whole example firmware. Tested on one ESP32-S3 board. Other chips: not tested."


def chip_facts():
    """What a board person asks first. Sizes are from the repository's ESP32 and C guides; times are approved facts."""
    uses("edge.esp32.nano_general", "edge.esp32.nano_robot", "edge.size.nano-robot", "edge.esp32.agree")
    src = f'<a href="{ESP_GUIDE}">ESP32-S3 guide</a>'
    rows = [["Code", f'One C99 source file and one header. It needs only libm and uses no malloc. <a href="{C_GUIDE}">C library guide</a>'],
            ["Working memory", f"About 73 KB, static: 72,704 bytes with the sizes the example sets for the nano models. About 149 KB when it is sized for micro. {src}"],
            ["Flash", f"1.52 MB for the whole example firmware with the 1.11 MB nano-robot model, built with ESP-IDF v5.4.1. {src}"],
            ["Small boards", "An ESP32-S3 with 4 MB of flash is enough for nano once the factory partition is set to 3M. We have not timed such a board."],
            ["PSRAM", "Not needed to run. The times below used it."],
            ["Time for one text question", "nano-robot 3.5 ms and nano-general 3.8 ms at the median, 7.4 ms and 8.0 ms at the 95th percentile. Settings: 8-bit vector maths, a 64 KB data cache, the model in PSRAM and the scoring network in internal RAM. Without PSRAM: not measured."],
            ["ESP32-S3", "Tested on one board with 16 MB of flash and 8 MB of PSRAM, at 240 MHz. The same firmware also runs in Espressif's QEMU, where times mean nothing."],
            ["ESP32, ESP32-C3, RP2040, STM32, Raspberry Pi", "Not tested."]]
    return table(["On a microcontroller", "What we know"], rows, "The C runtime on a microcontroller: sizes, memory and tested chips")


def integrations():
    ex = lambda f: f'<a class="nw" href="{BLOB}examples/{f}">Example</a>'
    rows = [["LangChain", "<code>sparrow_tools()</code> gives an agent three decision tools, and <code>sparrow_choice</code> is a Runnable that routes.", '<code>pip install "sparrow-decider[langchain]"</code>', ex("langchain_routing.py")],
            ["LlamaIndex", "<code>SparrowSelector</code> picks the query engine in a <code>RouterQueryEngine</code>. The same three tools are there too.", '<code>pip install "sparrow-decider[llamaindex]"</code>', ex("llamaindex_router.py")],
            ["Strands Agents", "<code>Agent(tools=sparrow_tools())</code> gives a Strands agent the three decision tools.", '<code>pip install "sparrow-decider[strands]"</code>', ex("strands_tools.py")],
            ["OpenAI-style clients", "<code>ModelRouter</code> picks a chat model for each request from the last user message, and uses your default when it is unsure.", "Nothing more to install", ex("openai_router.py")],
            ["MCP", "<code>sparrow-decider mcp</code> runs an MCP server on stdio with the three decision tools.", '<code>pip install "sparrow-decider[mcp]"</code>', ex("mcp_client.py")]]
    return section(table(["Works with", "What you get", "Install", "Code"], rows, "Integrations in the package")
                   + '<p class="fine measure" style="margin-top:16px">The three tools are pick one, yes or no, and score. Each integration is imported only when you ask for it, and each example is run by the tests. Do not use these tools to approve a command, a payment or a deletion. <a href="/guide/#5-beside-an-llm-agent-router-or-rules-engine">Where it sits beside an LLM or an agent</a></p>',
                   "alt", "integrations", "In your framework", "Optional extras in the same package, for agents and routers you already run.")


def massive():
    """The approved loss, with the 2B model named and explained."""
    return fact("loss.edge.massive").replace("the 2B model", TWO_B_IS[:-1])
PCTL = "p50 means half the requests finished within that time. p95 means 95 in 100 did."


def mail(subject, body=""):
    from urllib.parse import quote
    return f"mailto:{MAIL}?subject={quote(subject)}" + (f"&amp;body={quote(body)}" if body else "")


COMPARE_JEV = f"{BLOB}docs/guides/compare-jev.md"
DESK = f"{BLOB}docs/guides/support-desk.md"


# =============================================================== home
def dots():
    R, W = '<circle class="r" cx="{}" cy="{}" r="6.5"/>', '<circle class="w" cx="{}" cy="{}" r="5.5"/>'
    kinds = [1] * 70 + [0] * 2 + [1] * 230 + [0] * 298
    c = [(R if k else W).format(10 + (i // 15) * 20, 10 + (i % 15) * 20) for i, k in enumerate(kinds)]
    return (f'<svg viewBox="0 0 800 300" role="img" aria-label="600 dots, one for each test request. 72 had a probability of 0.9 or more, and 70 of those were right. With no cut-off, 300 of the 600 are right.">'
            f'<g>{"".join(c[:72])}</g><g class="rest">{"".join(c[72:])}</g></svg>')


STRIP = json.loads((SITE / "strip.json").read_text())


def results():
    """The results block on the home page. The cells are in site/strip.json; two or three fit."""
    cells = STRIP["cells"]
    uses("edge.pkg.vs_numpy", *(c["fact"] for c in cells))
    out = ""
    for c in cells:
        out += (f'<div class="cell"><h3><span class="big">{c["big"]}</span> {c["what"]}</h3><p>{c["than"]}</p>'
                f'<p class="fine">{c["cond"]} <a href="{c["href"]}">{c["link"]}</a></p></div>')
    return section(f'<div class="cells n{len(cells)}">{out}</div><p class="weak">It is weak at general yes/no questions and on unfamiliar subjects. <a href="/limits/">See where it fails</a></p>'
                   f'<p class="measure" style="margin-top:16px">Check the first two on your own CPU: <code>sparrow-decider bench</code> times one decision and scores 600 test requests, with no network. {NEW} <a href="/benchmarks/#method">What it prints</a></p>', "alt", "numbers", "What we measured")


def cutoff_picture():
    """600 dots. On the benchmarks page."""
    return f'''<div class="dots kept two w75" id="unsure" style="margin-block:48px"><div class="stack">{dots()}<p class="key"><span>Right</span><span class="wr">Wrong</span></p><p class="fine state" aria-live="polite">Shown with the 0.9 cut-off. The faded dots go to your LLM or a person.</p></div>
<div class="stack"><h3>A cut-off catches most of the unsure ones</h3><p>At a cut-off of 0.9 it answers 72 of 600 and is right on 70. The other 528 go to your LLM or a person. With no cut-off it answers all 600 and is right on 300.</p><p class="note">{STILL_WRONG} Here 2 of the 72 were wrong at 0.9 or more. On the intent test, at 0.70 it answered 178 of 544 and 24 of those 178 were wrong.</p><p class="js-only"><button class="btn slim" type="button">Show with no cut-off</button></p>
<p class="fine">sparrow-nano-general on 600 Amazon MASSIVE requests, 18 subjects it was not trained for. Each dot is one request. Dots are grouped by result; their position means nothing else.</p></div></div>'''


def when_block():
    """The honest window, in two lists. On the home page and on use cases."""
    uses("edge.pkg.size", "edge.size.nano-general", "edge.esp32.nano_general", "edge.cpu.nano_general", "edge.unsure.intent", "desk.route.labels50", "desk.route.labels200", "desk.route.labels1000", "loss.edge.embed", "loss.edge.yesno")
    yes = [("Nothing bigger fits where the decision runs.", "A microcontroller, an offline device, or a program that may not use a network, a GPU or an account. nano is a 2.2 MB file. The Python package is a 3.4 MB download that needs only numpy, and the C runtime has run nano on one ESP32-S3 board."),
           ("You have no labelled examples yet, or only a few, and the answers change often.", "You edit the list of answers in your code and ask again, where a classifier would need new labels and new training. With 50 labelled messages, on a role-played support test, tuned nano was right on 65.2% and a word-count classifier on 57.3%. Neither was safe to leave alone."),
           ("You have less than a millisecond for the decision.", "0.53 ms at the median on one server core, with no network call. We have not timed a classifier or an embedding lookup on that machine, so this is a reason against a call to an LLM, not against those two."),
           ("You want the unsure cases passed on.", "Every answer has a probability and you set the cut-off. On one test, at 0.70 it answered 178 of 544 and was right on 154 of those. A trained classifier gives probabilities too.")]
    no = [("You have no labels and about 30 MB is fine: an embedding lookup.", "On 18 subjects, with no training, it was right on 414 to 428 of 600 requests. nano was right on 300."),
          ("You have about 200 labelled examples or more and the question stays the same: a word-count classifier.", "On the same role-played support test, with 200 labels it was right on 80.5% against 77.2% for tuned nano, and with 1,000 on 90.2% against 87.7%."),
          ("Your volume is low and the text may leave your systems: a small, cheap LLM.", "nano knows little beyond the words in your answers. We have not published a comparison with an LLM."),
          ("General yes/no judgement, writing or long reasoning: an LLM.", "Every small Sparrow model is near chance on general yes/no questions."),
          ("Few, exact rules: plain code.", "It will be right every time.")]
    li = lambda rows: "".join(f"<li><strong>{t}</strong> {d}</li>" for t, d in rows)
    return f'''<div class="cols when"><div class="ruled hot"><h3>Use Sparrow when</h3><ul class="plain">{li(yes)}</ul></div>
<div class="ruled"><h3>Use something else when</h3><ul class="plain">{li(no)}</ul></div></div>
<p class="measure" style="margin-top:24px">{STILL_WRONG} Not sure which side you are on? <code>sparrow-decider eval FILE.csv</code> scores your own labelled rows and prints a word-count classifier beside Sparrow. {NEW} <a href="/quickstart/#own-data">How to run it</a></p>'''


WHEN_LEAD = "The window is narrow. On our own tests a simpler method was right more often with no labels, and again from 200 labels on."

FAMILY = [("pico", "About 2 KB a question", "Reads sensor values", "Runs on a microcontroller", "Its questions are fixed when you compile it."),
          ("nano", "2.2 MB, or 1.11 MB for robots", "Reads text, or text with sensor readings", "Runs on an ESP32-S3 or a CPU", "Included in the package."),
          ("micro", "7.6 MB", "Reads text", "Runs on a CPU", "Separate download."),
          ("tiny", "17.9 MB", "Reads text", "Runs on a CPU", "Experimental. Separate download."),
          ("small", "47 MB", "Reads text", "Runs on a CPU", "Experimental. Separate download.")]


CPU_MS = {n: f'{FACTS[f"edge.cpu.{n}_general"]["value"]} ms' for n in ("nano", "micro", "tiny", "small")}
CPU_NOTE = f"Times are medians for one question with four answers and a 12-word message, on one core of an Intel Xeon 8488C (AWS c7i.large). One run on one machine, no network, measured with package 0.2.0; the models have not changed since. <a href='{BLOB}bench/results/server-cpu-c7i-large.json'>Result file</a>."
CPU_FACTS = ["edge.cpu.nano_general", "edge.cpu.micro_general", "edge.cpu.tiny_general", "edge.cpu.small_general"]


def family():
    uses(*CPU_FACTS)
    uses("edge.size.pico", "edge.size.nano-general", "edge.size.nano-robot", "edge.size.micro-general", "edge.size.tiny-general", "edge.size.small-general")
    li = "".join(f'<li>{icon("models-" + n)}<h3><a href="/models/{n}/">{n}</a></h3><p class="size">{s}</p>{f"<p>{CPU_MS[n]} on one server core</p>" if n in CPU_MS else ""}<p>{r}</p><p>{w}</p><p class="muted">{x}</p></li>' for n, s, r, w, x in FAMILY)
    return (f'<ul class="family">{li}<li class="srv">{icon("models-omni")}<h3><a href="/server/">Server</a></h3><p><span class="tag">In development</span></p>'
            '<p>For larger open models, built on Google Gemma 4 open weights</p><p>Text, documents and images</p><p>Will run on your own GPU. You cannot install it yet</p></li></ul>')


DESK_HEAD = ["Labelled messages", "Sparrow nano, right", "Word-count classifier, right", "Embedding lookup, right"]
DESK_ROWS = [["0", "54.3%", "Cannot start", "Not run on these messages"], ["50", "65.2%", "57.3%", "Not run"], ["200", "77.2%", "80.5%", "Not run"], ["1,000", "87.7%", "90.2%", "Not run"]]
DESK_LOOKUP = "We have not run an embedding lookup on these messages. On another test with no labels it did better than nano: right on 414 to 428 of 600 requests about 18 subjects, where nano was right on 300."


def first_answer():
    note = f'<p class="muted">The bundled model is a 2.2 MB file. This ran with version {CONF["released_version"]}.</p>'
    http = snip("serve", "Terminal 1: start a local server") + snip("http", "Terminal 2: ask it") + '<p class="muted">The local server has no login. Keep it on your own machine. A timing field is left out of the output shown.</p>'
    return tabs("Ways to run it", [
        ("python", "Python", code(CONF["install"], "bash", "Terminal") + snip("first", "first.py") + note),
        ("cli", "Command line", snip("cli", "Terminal") + '<p class="muted">A timing field is left out of the output shown.</p>'),
        ("http", "HTTP", http)])


def home():
    uses("edge.demo.refund", "edge.size.nano-general", "edge.cpu.nano_general", "edge.unsure.intent", "edge.unsure.domain", "edge.pkg.size", "edge.pkg.vs_numpy", "loss.edge.massive", "loss.edge.yesno", "loss.edge.embed", "built.ezhuthu.rank",
         "desk.route.labels0", "desk.route.labels50", "desk.route.labels200", "desk.route.labels1000")
    ladder = "".join(f'<li class="{"now" if ok else "later"}"><a href="{h}"><span class="tag{" ok" if ok else ""}">{tag}</span><b>{name}</b><span>{line}</span></a></li>' for h, ok, tag, name, line in [
        ("/models/", True, "Released", "Models: install today", f"<code>{CONF['install']}</code> brings the Python package, two models and a small local server, <code>sparrow-decider serve</code>. Five sizes and a C runtime. Free, Apache-2.0."),
        ("/server/", False, "In development", "GPU server for larger models: not installable yet", "A different thing from <code>sparrow-decider serve</code>, which is in the package. Measured on rented GPUs."),
        ("/tools/", False, "In development", "Tools: not installable yet", "Console, packs, routers. None can be downloaded.")])
    hero = f'''<section class="hero night"><div class="wrap">
<div class="hero-copy"><h1>Small models for the small decisions in agentic workflows</h1>
<p class="lead">Your agents and workflows keep asking the same small questions. Sparrow picks from the answers you write, inside your own program, and gives each a probability, so unsure cases can go to an LLM or a person.</p>
<div class="row">{install_button("btn main")}<a class="btn" href="#try">Try it here</a></div></div>
<div class="stage"><p class="msg">{MSG}</p><p class="ask">{Q}</p>
{wire(REFUND, "refunds", MSG + " " + Q, hero=True)}
<p class="fine cap">One example from sparrow-nano-general.</p></div>
<div class="proof"><p><b>0.53 ms</b> for one decision, at the median, on one server core. <b>3.4 MB</b> to download.</p>
<p class="cost">The cost of being that small: on 18 subjects it never trained on, it is right on <b>300 of 600</b>. An embedding lookup of about 30 MB is right on 414 to 428, and {TWO_B_IS} gets 0.86. <a href="#when">When to use it</a></p></div>
<div class="ladder" id="tiers"><h2 class="sr">What you can install today</h2><ul>{ladder}</ul></div>
</div></section>'''
    desk = section(f'''<div class="two w75"><div>{table(DESK_HEAD, DESK_ROWS, "Right team out of ten, on 1,002 role-played support messages")}</div>
<div class="stack"><p>With few labelled messages, tuned nano was ahead of the word-count classifier. From 200 on, the word-count classifier did as well or better.</p><p class="note">{DESK_LOOKUP}</p><p class="fine">1,002 role-played messages to a made-up online store, ten teams, mean of three draws. Not real customer mail. At 50 labels neither method was safe to leave alone.</p>
<p><a class="btn" href="/use-cases/#support-desk">Set up the support desk</a></p></div></div>''', "alt", "desk", "A finished job: sort a support inbox", "It runs on your own computer, and you can tune the model on your corrections.")
    when = section(when_block() + (f'<p class="small" id="limits" style="margin-top:12px"><a href="/limits/">All known limits</a>. Already using Jev? {JEV_IS} <a href="{COMPARE_JEV}">What is different here</a></p>' if COMPARE_JEV else ""), "", "when", "Use it when, and use something else when", WHEN_LEAD)
    recorded = f'''<div class="panelbox stack"><p class="small muted">Recorded results. The live demo needs JavaScript; the same model runs on your computer after <code>{CONF["install"]}</code>.</p>
<p class="msg">{MSG}</p>{wire(REFUND, "refunds", MSG)}<p class="msg">"I need to get to Delhi on Monday morning"</p>{wire(DELHI, "calendar", "I need to get to Delhi on Monday morning.")}
<p>The second answer is wrong. The right one was flights. A cut-off of 0.70 passes it on; 0.60 would have accepted it.</p></div>'''
    demo = section(f'<div class="head"><h2>Try your own message</h2><p class="lead">An LLM writes text. A decision model chooses from the answers you give it. This one runs in the page.</p></div>'
                   f'<div id="demo">{recorded}</div>', id_="try")
    swap = section(f'''<div class="swap" id="pico-or-nano"><div class="stack before"><h3>Before</h3>{snip("before", "Illustrative: an LLM call for one word")}</div>
<div class="stack after"><h3>After</h3>{code(CONF["install"], "bash", "Terminal")}{snip("teams", "tickets.py", outlabel="Three single examples through team_for()")}
<p class="fine">Run for this page with version {CONF["released_version"]}. <code>ask_llm</code> is your own function; here it was a stand-in that returns its name. You need Python 3.10 or newer.</p></div>
<div class="stack simpler"><h3>What gets simpler</h3><ul class="plain"><li><strong>No reply to parse.</strong> The answer is always one from your list.</li><li><strong>No retry for a made-up label.</strong></li><li><strong>A number your code can test.</strong> Choose the cut-off on your own examples.</li><li><strong>No network call</strong> for the tickets it keeps.</li><li><strong>No training to add a team.</strong> Add a line and ask again.</li></ul><p><a class="btn" href="/quickstart/">Open the quickstart</a></p><p class="small">Using LangChain, LlamaIndex, Strands Agents, MCP or an OpenAI-style client? <a href="/quickstart/#integrations">See the integrations</a></p><p class="small">Want a finished job? <a href="/use-cases/#support-desk">Sort a support inbox</a></p></div></div>''',
                   "night", "code", "Before you call an LLM", "An LLM call for one word also needs a parser and a plan for replies that do not fit.")
    built = section(f'''<div class="cols"><div class="ruled stack small"><h3>Ezhuthu: lost letters in Tamil inscriptions</h3>
<p>A fine-tuned 2B model picks which suggested letters fit a damaged gap, or says none do. A Claude model makes the suggestions.</p>
<p class="fine">On 413 gaps it had not seen, it picked the editors' text 226 times. That text was among the three suggestions in only 249. Before fine-tuning it picked it 172 times. Training texts: <a href="https://dharmalekha.info">DHARMA project</a> editions, mostly under CC BY-SA 4.0. Check those terms before you reuse the model.</p>
<p class="fine">We do not run a hosted copy of this model. The file is on Hugging Face.</p><p><a class="nw" href="{HF}/ezhuthu-sparrow-decider-2b">See the model</a></p></div>
<div class="ruled stack small"><h3>A drone demo</h3><p>A tiny model suggests continue, hold, land or abort from five readings.</p>
<p class="fine">On 12,000 simulated states it matches its written rules on 11,958. Of the misses, 9 are less severe than the rules and 33 more severe. Tested on a computer. Not a safety system.</p>
<p><a class="nw" href="https://drone.sparrowdecider.com">See the drone project</a></p></div></div>
<div class="muted stack" id="get-started" style="margin-top:36px;gap:4px"><p id="on-chip">Building a robot or a small device? The C runtime is {CHIP_SHORT} <a class="nw" href="/quickstart/#esp32">Device facts and steps</a></p>
<p>Two servers, not one. The small local server for the models above, <code>sparrow-decider serve</code>, is in the package today. A GPU server for larger open models is <a class="nw" href="/server/">in development</a>, and you cannot install that one yet.</p></div>''', "alt", "built", "Built with Sparrow")
    uses("built.drone.rules")
    start = section('<ol class="cols" style="list-style:none;padding:0"><li class="ruled" style="margin:0"><h3>1. Install</h3><p><code>pip install sparrow-decider</code>. Python 3.10 or newer. The default model comes with the package.</p></li><li class="ruled" style="margin:0"><h3>2. See it answer</h3><p><code>sparrow-decider demo</code> asks a few questions and prints each answer with its probability.</p></li><li class="ruled" style="margin:0"><h3>3. Check our numbers</h3><p><code>sparrow-decider bench</code> times one decision on your CPU and scores 600 test requests. Expect 300 of 600.</p></li><li class="ruled" style="margin:0"><h3>4. Sort a spreadsheet, with no code</h3><p><code>sparrow-decider sort inbox.csv --options answers.txt --out sorted.csv</code> reads a CSV file with a <code>text</code> column and writes it back with an answer, its probability and an "unsure" mark on every row. It needs no labels. How many rows it marks unsure varies widely with the task, and a row marked sure can be wrong: run step 5 on a few labelled rows before you trust it.</p></li><li class="ruled" style="margin:0"><h3>5. Measure it on your rows</h3><p><code>sparrow-decider eval your-rows.csv</code> reads a CSV file with the columns <code>text</code> and <code>label</code>, and puts a word-count classifier beside the model.</p></li><li class="ruled" style="margin:0"><h3>6. Put it in your code</h3><p>Call <code>choose()</code> where your agent or workflow picks a tool, a team or a next step, and send unsure answers to an LLM or a person.</p></li></ol><p class="fine" style="margin-top:20px">If the word-count classifier wins on your rows, use it. <a href="/quickstart/">The quickstart has every step with its output</a>.</p>', "", "start", "Try it from zero", "Six steps on any machine with Python. Step 4 needs no code. No account, key or GPU, and nothing is sent anywhere.")
    ld = {"@context": "https://schema.org", "@type": "SoftwareSourceCode", "name": "Sparrow Decider", "url": CONF["site"], "codeRepository": REPO,
          "description": "Small open source models that run inside your own program, pick from the answers you allow and give each one a probability.", "programmingLanguage": ["Python", "C"],
          "license": "https://www.apache.org/licenses/LICENSE-2.0", "author": {"@type": "Person", "name": "Vivek Raja"}}
    P[""] = page("", "Sparrow Decider: small models for small decisions",
                 "A decision model small enough to call like a function. You write the question and the answers you allow; it picks one, with a probability for each.",
                 hero + start + when + demo + desk + swap + results() + built, og_alt="Customer message about a double charge. Sparrow picks refunds with probability 0.98 from flights, refunds, weather and calendar.",
                 extra=f'<link rel="stylesheet" href="{asset("demo/demo.css")}">\n<script type="application/ld+json">{json.dumps(ld)}</script>\n',
                 module='<script type="module">import { mountDemo } from "/assets/demo/demo.js"; mountDemo(document.getElementById("demo"), { openSetup: false });</script>\n')


# =============================================================== use cases
def job(n, title, status, ok, before, after, evidence, honest, extra=""):
    return f'''<article class="stack" id="{n}" style="gap:24px"><div class="stack" style="gap:8px"><p><span class="tag{" ok" if ok else ""}">{status}</span></p><h2>{title}</h2></div>
<div class="cols"><div class="ruled"><h3>Before</h3><p>{before}</p></div><div class="ruled hot"><h3>After</h3><p>{after}</p></div></div>{extra}
<div class="measure stack"><p><strong>What we measured.</strong> {evidence}</p><p class="note">{honest}</p></div></article>'''


def use_cases():
    uses("edge.unsure.domain", "edge.size.pico", "edge.pico.rules", "edge.esp32.pico.pick", "edge.esp32.pico.probs", "docs.exact", "docs.squad.f1.small")
    a = job("route", "Send a request to the right tool or team", "Released, open source", True,
            'Every message goes to an LLM with a prompt that ends "reply with one word", and your code parses the reply.',
            "One question, a list of teams, and an answer with a probability. When the probability is low, your code asks the LLM.",
            fact("edge.unsure.domain") + " These were 18 subjects it was not trained for.",
            "Accept the sure answers and pass the rest on. On subjects it was not trained for, most of them will be passed on. " + STILL_WRONG + " " + fact("loss.edge.massive").replace("the 2B model", TWO_B_IS[:-1]) + " " + LOOKUP,
            f'<div class="panelbox stack"><p class="msg">"I need to get to Delhi on Monday morning"</p><p class="ask">{Q}</p>{wire(DELHI, "calendar", "I need to get to Delhi on Monday morning.")}<p>This one is wrong: the answer was flights. A cut-off of 0.70 sends it to your LLM. A cut-off of 0.60 would have accepted the mistake.</p></div>'
            f'<p><a class="btn" href="/quickstart/#laptop">Try it on your computer</a></p>')
    b = job("device", "Decide on the device, from sensor values", "Released, open source", True,
            "If-statements that grow with every new sensor, or a call to a server the robot may not reach.",
            "You describe the sensors, rules and questions in a file. A compiler turns each question into about 2 KB of C.",
            f'{fact("edge.pico.rules").replace("The 2B model", "The Strands Decider 2B model")} {fact("edge.esp32.pico.pick")} It takes 14.3 microseconds when it also returns the probabilities. The 600 held-out states are simulated, and the timing comes from one ESP32-S3 board.',
            "If your rules are few and exact, keep the if-statements. They will be right every time. Never use a learned model as the only safety stop. " + SD_IS.split(". We build")[0] + ".",
            f'<div class="panelbox stack"><p class="msg">battery 6%, obstacle 7.0 m, goal 30 m, path clear</p><p class="ask">What should the robot do next?</p>{wire(ROVER, "dock", "Battery 6%, obstacle 7.0 m, path clear.")}<p class="fine">One example from sparrow-pico-rover-v1.1, a compiled model.</p></div>'
            f'<p><a class="btn" href="/models/pico/">See how pico is compiled</a></p>')
    c = job("documents", "Pull a field out of a document", "In development", False,
            "An LLM returns the invoice number as free text, and that number may not appear in the document.",
            "The model picks a piece of the original document, so the answer is always text that is in it. It can still be the wrong piece.",
            SQUAD + " The small model took 74 ms per question at the median. One A100, one question at a time, no fine-tuning.",
            'This needs <a href="/server/#documents">the server</a>, which you cannot install yet. The small model is weaker when the answer is in the text.')
    d = job("llm-choice", "Choose between a cheap and a strong LLM", "In development", False,
            "Every prompt goes to the strong model.", "A decision model scores the prompt first, and your code picks the LLM. It needs tuning on your own prompts.",
            "In our test the router did no better for the money than a rule on prompt length. Try that rule first.",
            'The router is one of <a href="/tools/#routers">the tools in development</a>. You cannot download it.')
    e = job("agent-actions", "Check an agent's action before it runs", "In development", False,
            "The agent runs the command, or a person approves everything.", 'Each action gets a question, such as "allow, or ask a person?", and only the doubtful ones wait.',
            "No result. We have not measured this job, so we show no example output.",
            "Do not use the small open source models for this. Keep hard rules for commands that must never run.")
    sd = json.loads((SITE / "content/support-desk.json").read_text())
    ex = sd["example"]
    uses(*sd["facts"], *sd["table_facts"], *([ex["fact"]] if ex else []))
    shown = (f'<p class="msg">"{ex["message"]}"</p><p>The ready-made sample model picks <strong>{ex["team"]}</strong>, {ex["probability"]}, from ten teams. One example.</p>' if ex else "") + f'<p>{sd["ready"]}</p>'
    desk = job("support-desk", "Sort a support inbox", "Released, open source", True, sd["before"], sd["after"],
               " ".join(map(fact, sd["facts"])), sd["honest"],
               '<div class="two"><div>' + table(sd["table_head"], sd["table"], sd["table_title"]) + f'</div><div class="stack">{shown}'
               f'<p><a class="btn" href="{DESK}">Set it up</a></p><p><a href="{BLOB}examples/support-desk/evaluation/RESULTS.md">Results and limits</a><br><a href="{COMPARE_JEV}">Already using Jev?</a> {JEV_IS}</p></div></div>'
               f'<p class="fine">{sd["note"]}</p>')
    poor = section('''<div class="cols"><ul class="plain"><li><strong>Writing, summarising or long reasoning:</strong> an LLM</li><li><strong>Exact rules:</strong> plain code</li><li><strong>General yes/no judgement:</strong> a larger model or an LLM</li></ul>
<ul class="plain"><li><strong>One question that never changes, with plenty of labelled examples:</strong> a trained classifier</li><li><strong>Low volume, and data that may leave your systems:</strong> a hosted LLM or decision API</li><li><strong>Credit, health, jobs or liberty:</strong> a person decides</li></ul></div><p style="margin-top:28px"><a href="/limits/">Read the limits in full</a></p>''', "night", "poor-fit", "When to use something else")
    body = (pagehead("Sort a support inbox, and other decisions software repeats", "Three of these work today with the open source package. The other three are in development or have no result, and say so.")
            + section(when_block(), "alt", "when", "Use it when, and use something else when", WHEN_LEAD)
            + section(desk) + section(a, "alt") + section(b) + section(c, "alt") + section(d) + section(e, "alt") + section('''<div class="cols c3">
<div class="ruled hot"><h3>It runs inside your own program</h3><p>Install one package and call it like any other function. The model comes with it, so a question needs no server, key, account or network.</p><p>Use it in a web app, a support inbox, an agent, a data pipeline, a form or a command-line tool.</p></div>
<div class="ruled hot"><h3>It can tell you when to ask for help</h3><p>Every answer has a probability. You choose the cut-off. Your code acts on the answers above it and sends the rest to an LLM or a person.</p><p><a href="/benchmarks/#unsure">See what a cut-off does to 600 requests</a></p></div>
<div class="ruled hot"><h3>You can change the answers without training</h3><p>Add a team or reword an answer in your code, then ask again. You can start with no labelled data and no training step.</p><p>With no labels it is a starting point: <a href="/limits/#lookup">a free embedding lookup did better</a> on our two tests.</p></div></div>''',
                      "", "reasons", "What a decision model gives you") + poor
            + next_step("Start with the finished job.", DESK, "Set up the support desk", '<a class="btn" href="/quickstart/">Get a first answer</a>'))
    P["use-cases/"] = page("use-cases/", "Use cases: support inbox, routing, devices | Sparrow Decider", "Sort a support inbox, route a request, decide on a device: what we measured for each job, and which ones work today.", body, "og-use-cases.png", "Sparrow takes small decisions; your LLM keeps writing and hard reasoning.")


# =============================================================== models
CHOOSER = {
    "pico": {"name": "sparrow-pico", "why": "Your inputs are sensor values and the questions are known when you build. Pico compiles each question into about 2 KB of C.", "go": "Compile a decision with pico", "href": "/models/pico/"},
    "nano-robot": {"name": "sparrow-nano-robot", "why": "It reads readings such as \"battery: 6%\" as values, and you can change the question at any time. Included in the package.", "go": "Use nano", "href": "/models/nano/#robot"},
    "nano-general": {"name": "sparrow-nano-general", "why": "It is the text model we have run on an ESP32-S3. Included in the package.", "go": "Use nano", "href": "/models/nano/"},
    "text-computer": {"name": "sparrow-nano-general, then compare", "why": "Start with nano because it is already in the package. Then try micro or small on the same examples and keep whichever does better.", "go": "Start with nano", "href": "/models/nano/"},
    "server": {"name": "The server, in development", "why": "The open source models read text only. A server for larger open models, which read documents and images, is being built for your own GPU. You cannot install it yet.", "go": "See what has been measured", "href": "/server/"}}


def radios(name, legend, opts):
    return f'<fieldset><legend>{legend}</legend>' + "".join(f'<label><input type="radio" name="{name}" value="{v}"{" checked" if i == 0 else ""}><span>{t}</span></label>' for i, (v, t) in enumerate(opts)) + "</fieldset>"


def models():
    choose = f'''<form class="chooser panelbox js-only" id="chooser"><div class="cols c4">
{radios("input", "What does it read?", [("text", "Text"), ("sensors", "Sensor values"), ("both", "Text and sensor values"), ("media", "Documents or images")])}
{radios("place", "Where does it run?", [("computer", "A computer or server"), ("chip", "A microcontroller")])}
{radios("change", "Will the questions change after you build?", [("yes", "Yes, or not sure"), ("no", "No")])}
<output aria-live="polite" class="ruled hot"></output></div></form><script type="application/json" id="chooser-data">{json.dumps(CHOOSER)}</script>
<noscript>{table(["You have", "Use"], [["Sensor values, and questions fixed at build time", '<a href="/models/pico/">pico</a>'], ["Text with sensor readings", '<a href="/models/nano/#robot">nano-robot</a>'], ["Text", '<a href="/models/nano/">nano-general</a>, then compare with micro and small'], ["Documents or images", '<a href="/server/">The server</a>, in development']], "Which model to use")}</noscript>'''
    comp = table(["Model", "Refund message", "Delhi message"],
                 [["nano-general", "refunds, 0.98", "calendar, 0.68. Wrong"], ["micro-general", "refunds, 0.98", "weather, 0.54. Wrong"], ["tiny-general", "refunds, 0.89", "weather, 0.56. Wrong"], ["small-general", "refunds, 0.95", "weather, 0.69. Wrong"]], "Two messages through four models")
    body = (pagehead("Start with nano", "It comes inside the package. Try another size only when a test on your own examples says so. The open source models go from about 2 KB to 47 MB.",
                     extra=f'<p class="small devline"><strong>On a microcontroller:</strong> {CHIP_SHORT} <a href="/quickstart/#esp32">Device facts and steps</a></p>')
            + section(choose, "", "which", "Three questions to find yours") + section(family() + f'<p class="fine" style="margin-top:32px">{CPU_NOTE} nano-general is the nano model timed. A message of about 180 words takes 1.29 ms with nano, 1.16 ms with micro, 112 ms with tiny and 336 ms with small.</p>', "alt", "family", "The models")
            + section(f'''<div class="two"><div class="stack"><p class="lead">We sent the same two messages to all four general text models. All four got the refund right. All four got "I need to get to Delhi on Monday morning" wrong; the answer was flights.</p><p>These are two examples, run with version 0.2.0. They say nothing about accuracy on your data, and they show why you should test two sizes and keep a cut-off.</p></div>{comp}</div>
<div class="cols" style="margin-top:36px"><p class="note">{massive()} {fact("loss.edge.yesno")}</p><p class="note"><span class="tag">Experimental</span> {fact("loss.edge.order")}</p></div>
<p class="note measure" style="margin-top:24px">{LOOKUP_NANO}</p>''', "", "compare", "A bigger model can miss too")
            + section(f'''<div class="two" id="model-card"><div class="stack"><p>Nano comes with the package. For micro, tiny and small, download one file and load it by name.</p><p><a href="{HF}">All models on Hugging Face</a><br><a href="{BLOB}docs/models.md">Model card</a></p></div>{snip("get_micro", "Terminal")}</div>''', "alt", "download", "Download")
            + next_step("Get a first answer on your own message.", "/quickstart/", "Open the quickstart"))
    P["models/"] = page("models/", "Models from 2 KB to 47 MB | Sparrow Decider", "Start with nano, which comes in the package. Five sizes of open source decision model, how long each takes on a server core, and where each fails.", body, "og-models.png", "The open source text models: nano, micro, tiny and small, with the size and time of each.")

    def one(tier, title, lead, spec, sections):
        dl = "".join(f'<div class="ruled"><h3>{k}</h3><p>{v}</p></div>' for k, v in spec)
        i = [f[0] for f in FAMILY].index(tier)
        nav = " ".join(f'<a href="/models/{f[0]}/"{" aria-current=page" if f[0] == tier else ""}>{f[0]}</a>' for f in FAMILY)
        bigger = FAMILY[i + 1][0] if i < 4 else None
        b = (pagehead(title, lead, f'<a href="/models/">Models</a> / {tier}') + section(f'<h2 class="sr">At a glance</h2><div class="cols c4">{dl}</div>', "alt") + "".join(sections)
             + section(f'<div class="next"><p class="row" aria-label="Other models">Other sizes: {nav} <a href="/server/">the server</a></p><div class="row"><a class="btn main" href="/quickstart/">Open the quickstart</a>' + (f'<a class="btn" href="/models/{bigger}/">Next size up: {bigger}</a>' if bigger else '<a class="btn" href="/server/">Next: the server, in development</a>') + "</div></div>", "alt"))
        P[f"models/{tier}/"] = page(f"models/{tier}/", f"sparrow-{tier} | Sparrow Decider", re.sub("<[^>]+>", "", lead)[:158], b, "og-models.png", "The open source text models: nano, micro, tiny and small, with the size and time of each.")

    uses("edge.size.pico", "edge.esp32.pico.pick", "edge.esp32.pico.probs", "edge.pico.rules", "edge.esp32.nano_general", "edge.esp32.nano_robot", "edge.esp32.agree", "edge.robot.total", "edge.robot.nav", "loss.edge.jevbench", "loss.edge.massive", "loss.edge.yesno", "loss.edge.speed_tradeoff")
    good_bad = lambda g, l: f'<div class="cols"><div class="ruled hot"><h3>A result in its favour</h3><p>{g}</p></div><div class="ruled"><h3>A result against it</h3><p>{l}</p></div></div>'
    mit = "Code Apache-2.0. Weights derived from potion-base-8M by MinishLab, MIT"
    ettin = "Code Apache-2.0. Weights derived from the Ettin encoders by Johns Hopkins CLSP, MIT"
    one("pico", "pico turns a decision into about 2 KB of C", "Describe your sensors, your rules and your questions. A compiler writes one small C function for each question, with no dependencies.",
        [("Size", "About 2 KB a question. The five-answer rover question holds 501 numbers."), ("Reads", "Sensor numbers, flags and fixed choices. It does not read text."), ("Runs on", "A microcontroller, or anything with a C compiler."), ("Licence", "Code Apache-2.0. You train the weights for your own device.")],
        [section(compile_picture(), "", "compile", "From a description to a C file"),
         section(good_bad(fact("edge.pico.rules") + " One example, simulated states. On the charging question it was 99.2% against 99.0%.", "It answers only the questions it was compiled for, and it is no better than the model that taught it, the public Strands Decider 2B. " + SD_IS + " If your rules are few and exact, if-statements will be right every time."), "alt", "", "How good is it?")
         + section(f'''<div class="two"><div class="stack"><p>{fact("edge.esp32.pico.pick")} That time is for the top answer alone. {fact("edge.esp32.pico.probs")}</p><p class="fine">One ESP32-S3 board at 240 MHz, 256 checks on the chip.</p></div>{bars("Rover question on an ESP32-S3, in microseconds", [("Top answer only", 9.3, "9.3 &micro;s", True), ("With probabilities", 14.3, "14.3 &micro;s", True)])}</div>''', "", "", "How long it takes"),
         section(f'''<div class="stack" style="gap:28px"><div class="two"><div class="stack"><h3>1. Describe the device</h3><p>List what your firmware measures, the rules in plain words, and the questions.</p></div>{snip("pico_spec", "greenhouse.json")}</div>
<div class="two"><div class="stack"><h3>2. Sample, label and build</h3><p>The compiler samples states, a larger open model labels them, and the build step writes the C header. The labelling step downloads the open {TWO_B} model and is best done on a GPU.</p><p class="fine">We ran the first command for this page. The other two were not run here.</p></div>{snip("pico_build", "Terminal, from a clone of the repository")}</div>
<div class="two"><div class="stack"><h3>3. Call it</h3><p>You get one function for each question.</p><p><a href="{BLOB}docs/quickstart/pico.md">Full pico guide</a></p></div>{snip("pico_c", "main.c")}</div></div>''', "alt", "how", "Compile your own")])
    one("nano", "nano is the model inside the package", "Two models come inside the Python package. One is for general text, the other for robots and sensor readings.",
        [("Size", "nano-general 2.2 MB. nano-robot 1.11 MB."), ("Reads", "Short text in English. The robot model also reads lines such as battery: 6%."), ("Runs on", "Any CPU, and an ESP32-S3 microcontroller."), ("Licence", mit)],
        [section(f'<div class="two w57"><div class="stack"><p class="lead">Ask any question you like at any time. It reads the first 512 tokens, which is roughly 350 to 400 English words, and warns when it drops the rest.</p><p><a href="{HF}/sparrow-nano-general">nano-general on Hugging Face</a></p></div>{snip("first", "first.py")}</div>', "", "general", "nano-general, for text"),
         section(f'<div class="two w57"><div class="stack"><p class="lead">It pairs each reading with its name, so "battery: 6%" and "obstacle: 6 m" do not look alike.</p><p>In the third case the path is clear and the model is still unsure, at 0.43. Decide what your robot does when that happens.</p><p><strong>Send every reading in the example, one on each line.</strong> A missing reading can give <a href="/limits/#missing-reading">a wrong answer with a high probability</a>. If your sensors never change, <a href="/models/pico/">try pico first</a>.</p><p><a href="{HF}/sparrow-nano-robot">nano-robot on Hugging Face</a></p></div>{snip("robot", "robot.py")}</div>', "alt", "robot", "nano-robot, for readings"),
         section(good_bad(f'{fact("edge.esp32.nano_general")} {fact("edge.esp32.nano_robot")} One board, 155 questions.', f'{fact("loss.edge.jevbench")} {fact("loss.edge.yesno")} {JEVBENCH_IS} The figures are our own local scoring, not leaderboard scores. The 2B model is {TWO_B}; {SD_IS[0].lower() + SD_IS[1:]}').replace("<h3>A result in its favour</h3><p>", f'<h3>A result in its favour</h3><p>{fact("edge.cpu.nano_general")} {CPU_NOTE}</p><p>')
                 + f'<p class="measure" style="margin-top:32px">{fact("edge.robot.nav")} {fact("edge.robot.total")} We wrote that test ourselves, and one question is worth 1.8 points.</p>'
                 + f'<div class="cols" style="margin-top:28px"><p class="note">{fact("loss.edge.embed")}</p><p class="note">{fact("loss.edge.tfidf.massive")} The classifier was trained on 11,514 labelled messages. <a href="/limits/#labels">Details</a></p></div>', "", "", "What we measured")])
    uses("loss.edge.embed", "loss.edge.tfidf.massive")
    for tier, how, lead in (("micro", "Like nano, it averages word meanings and ignores word order. It keeps the full vocabulary, so it knows more words.", "micro keeps a larger vocabulary than nano, in a 7.6 MB file. It runs on a CPU."),
                            ("tiny", "It is an encoder, so it reads words in order. That sets it apart from nano and micro, and makes it slower.", "tiny is the smallest of our models that reads words in order. It is a 17.9 MB file and runs on a CPU."),
                            ("small", "It is an encoder with twice the parameters of tiny. It reads words in order.", "small is the largest open source model we make, at 47 MB. It runs on a CPU.")):
        base = mit if tier == "micro" else ettin
        size = {"micro": "7.6 MB", "tiny": "17.9 MB", "small": "47 MB"}[tier]
        one(tier, {"micro": "micro knows more words than nano", "tiny": "tiny reads words in order", "small": "small is the largest open source size"}[tier], lead + (' <span class="tag">Experimental</span> Its answer can change when you <a href="/limits/#order">reorder the answers</a>.' if tier != "micro" else ""),
            [("Size", size), ("Reads", "Text in English."), ("Runs on", "A CPU. No GPU needed."), ("Licence", base)],
            [section(f'<div class="two w57"><div class="stack"><p class="lead">{how}</p><p>Download the file once, then load it by name. <a href="{HF}/sparrow-{tier}-general">See it on Hugging Face</a>.</p></div><div class="stack">{snip("get_" + tier, "Terminal")}{snip("use_" + tier, "first.py")}</div></div>', "", "", "Use it"),
             section(f'<div class="measure stack"><p>{massive()}</p><p>{LOOKUP_NANO}</p><p>{fact("loss.edge.yesno")}</p>' + (f'<p class="note">{fact("loss.edge.order")}</p>' if tier != "micro" else "") + f'<p>The per-model scores are in the <a href="{BLOB}bench/RESULTS.md">result tables</a>. </p><p>{fact("edge.cpu." + tier + "_general")} {CPU_NOTE}</p></div>', "alt", "", "What we measured")])


def compile_picture():
    rows = ["battery: 0 to 100%", "front obstacle: distance in metres", "path: clear or blocked", "Rule in plain words: go back and charge when the battery is low", "Question: what should the robot do next?"]
    return f'''<div class="compile" id="compile-pic" data-play><ul aria-label="What you write">{"".join(f"<li style=--i:{i}>{r}</li>" for i, r in enumerate(rows))}</ul><div class="via" aria-hidden="true"></div>
<div class="file"><b>sparrow_pico_rover.h</b>One C function for each question, about 2 KB each. No libraries, no network.</div></div>
<p class="js-only" style="margin-top:20px"><button class="btn slim" type="button" data-replay="#compile-pic">Play it again</button></p>'''


# =============================================================== server
def missing_table():
    return table(["Piece", "State today"], [
        ["Container image", "Never built"],
        ["Helm, EC2 and SageMaker templates", "Written, never deployed"],
        ["Laptop setup, with the console and the small models", "Tested"],
        ["Login on the server", "None. Keep it on a private network"],
        ["Network test and outside security review", "Not done"],
        ["GPUs other than the L40S", "Not timed on this build"],
        ["Audio", "Refused"],
        ["Licence", 'Not decided. <a href="/pricing/">What is open and what will be paid</a>'],
        ["Raw files of the comparison on this page", "Not public yet. They will be published with the server"]], "What is missing from the server")


def server():
    uses("kit.l40s.c8.p95", "loss.kit.1k", "loss.kit.mixed", "docs.squad.f1.small", "docs.squad.unanswerable", "loss.kit.longdoc", "image.pope", "kit.vs.vllm.c1", "kit.vs.vllm.peak", "loss.kit.vs.vllm.shared", "kit.vs.vllm.parity",
         "kit.vs.vllm.tuned", "loss.kit.vs.vllm.single", "loss.kit.audio", "kit.image.parity", "kit.desk.labels0", "kit.desk.labels200", "kit.desk.labels1000", "loss.kit.desk.confident", "kit.cache.shared", "loss.kit.cache",
         "desk.route.labels0", "desk.route.labels200", "desk.route.labels1000")
    lose = "<strong>We lose.</strong> "
    desk = f'''<div class="two w75"><div>{table(["Labelled messages", "Larger open model (Gemma 4 E2B)", "Sparrow nano (2.2 MB)", "Word-count classifier"], [["0", "80.8%", "54.3%", "Cannot start"], ["200", "87.7%", "77.2%", "80.5%"], ["1,000", "92.7%", "87.7%", "90.2%"]], "Right team out of ten, on 1,002 role-played support messages")}
<p class="fine" style="margin-top:16px">One run on one rented L40S, 23 December 2026. The messages were typed by people playing customers of one made-up store (ABCD v1.1, MIT licence), so expect lower scores on real mail. The rows with labels are the mean of three draws. The nano and word-count columns are from <a href="/use-cases/#support-desk">the support desk example</a>. No embedding lookup was run on these messages.</p></div>
<div class="stack"><p>{fact("kit.desk.labels0")}</p><p>{fact("kit.desk.labels1000")}</p><p class="note">{fact("loss.kit.desk.confident")} It gave 636 of the 1,002 answers that probability.</p></div></div>'''
    versus = table(["Test", "Our server", "Strands Decider's vLLM server"], [
        ["Four questions in a request, one at a time, median", "11.7 to 11.9 ms", "45 to 47 ms"],
        ["Most requests finished in a second", "283 a second", "96 to 99 a second"],
        ["vLLM run in four configurations, its quickest, one at a time", "12.7 ms", "42.3 ms"],
        ["One question in a request, one at a time, median", "9.4 ms", "15 to 16 ms"],
        [lose + "Every request repeats one 1,000-token state, 32 in flight", "44 a second", "74 to 80 a second"],
        [lose + "Every request repeats one state of about 2,000 tokens, one at a time", "60 ms", "55 to 58 ms"],
        ["Reference answer given, of 500 questions", "99.2%", "99.4%"]], "Our server and Strands Decider's vLLM server on the same GPU")
    speed = f'''{versus}
<div class="cols" style="margin-top:28px"><div class="stack"><p>{fact("kit.vs.vllm.c1")} {fact("kit.vs.vllm.peak")}</p><p>{fact("kit.vs.vllm.tuned")} {fact("loss.kit.vs.vllm.single")}</p></div>
<div class="stack"><p class="note">{fact("loss.kit.vs.vllm.shared")}</p><p class="fine">Two rounds on one rented L40S on 23 December 2026, each server first once, client on the same machine, so no network time. Their server is the <code>serve-vllm</code> command of <a href="{STRANDS}">Strands Decider</a> at its main branch of 22 December 2026, with vLLM 0.34.0. The four configurations and the 2,000-token rows ran on other rented L40S machines on 23 and 24 December. We have timed no other server, so this says nothing about anyone else's. The raw files of this comparison are not public yet. They will be published with the server.</p></div></div>
<h3 style="margin:44px 0 16px">Under load, and with long requests</h3>
<div class="two"><div class="stack">{bars("95 in 100 requests finished within (p95)", [("8 at once, short requests, 200 a second", 40.5, "40.5 ms", True), ("8 at once, about 1,300 tokens each", 166, "166 ms", True), ("Long and short mixed, 50 a second", 260, "260 ms", True)])}</div>
<div class="stack"><p>A short request here is four questions about roughly 314 tokens. {fact("loss.kit.1k")}</p><p class="note">{fact("loss.kit.mixed")}</p><p class="fine">{PCTL} p99 means 99 in 100. One L40S, one run on 21 December 2026, client on the same machine. <a href="/benchmarks/#gpu">All GPU results</a></p></div></div>'''
    cache = f'''<div class="two w75"><div>{table(["Requests, 32 in flight", "Cache off, the default", "Cache on"], [["Every request repeats one 1,000-token state", "45 a second", "214 a second"], ["More distinct states than fit in the cache", "46 a second", "53 to 55 a second"], ["Half the requests share one state", "47 to 51 a second", "72 to 82 a second"]], "The state cache on repeated states")}
<p class="fine" style="margin-top:16px">The default still loses the repeated-state rows in the table above. This run was on another rented L40S on 24 December 2026, which is why cache off reads 45 here and 44 there. The cache has not been run with adapters, packs or images, nor on the pinned build of the server.</p></div>
<div class="stack"><p>{fact("kit.cache.shared")}</p><p class="note">{fact("loss.kit.cache")}</p></div></div>'''
    docs = f'''<div class="two"><div class="stack"><p>For a field such as an invoice number, the method picks a piece of the original document. The answer is always text that is in the document. It can be the wrong piece, or too long.</p><p>{fact("docs.squad.unanswerable")}</p><p class="note">{fact("loss.kit.longdoc")} Long requests hold up short ones.</p></div>
<div>{table(["Model", "F1 score", "Time per question, p50"], [["Small (Gemma 4 E2B), our server", "70.6", "74 ms"], ["Large (26B-A4B)", "86.4", "Not shown. It ran on a different server"]], "Finding answers in documents")}<p class="fine" style="margin-top:16px">F1 goes from 0 to 100 and measures how closely the answer matches the right text. 200 SQuAD 2.0 questions, one A100, one at a time, no fine-tuning.</p></div></div>'''
    media = f'''<div class="cols"><div class="ruled"><h3>Images</h3><p>{fact("kit.image.parity")}</p><p class="fine">That is agreement, not accuracy. The open model itself, running open source Python code and not our server: {fact("image.pope")[0].lower() + fact("image.pope")[1:]} We have no image timing for our server.</p></div>
<div class="ruled"><h3>Audio</h3><p>{fact("loss.kit.audio")}</p><p class="fine">56 audio requests, all refused.</p></div></div>'''
    own = f'''<div class="two"><div class="stack"><p class="lead">We do not host anything. There is no Sparrow cloud, account or API key.</p><p>When the server is released, you will run it on your own GPU, in your own cloud account or your own building.</p>
<p>It is designed to check its licence file without a network call, to report no usage to us, and to leave the text you send out of the decision log unless you turn that on. We have not yet run the network test that would show this.</p><p><a href="/guide/#10-privacy-and-security">Answers for a first security review</a></p></div>
<div class="ruled"><h3>When not to wait for it</h3><ul><li>Your volume is low. A GPU costs the same when it is idle.</li><li>Your data may leave your systems. A hosted decision API will usually cost less.</li><li>Nobody on your team can look after a GPU.</li><li>The small models already do the job.</li><li>You need a GPU server now. Use the open source <a href="{STRANDS}">Strands Decider</a>.</li></ul></div></div>'''
    body = (pagehead("A faster server for open decision models, in development", "Timed against one other server, on one kind of GPU. You cannot install it yet.", '<span class="tag">In development</span>',
                     f'<div class="row" style="margin-top:8px"><a class="btn main" href="/quickstart/">Use the open models today</a><a class="btn" href="{REPO}">Watch the repository</a></div>')
            + section(f'''<div class="two w75"><div>{missing_table()}</div><div class="stack"><p class="lead">Nothing on this page can be downloaded, and nobody outside has a copy.</p><p>What follows is what we have built and measured so far, with the tests it loses. The raw files of the comparison are not public yet. They will be published with the server.</p>
<p>What you can install today is <a href="/models/">the small models</a>. If you need a GPU server now, use the open source <a href="{STRANDS}">Strands Decider</a>.</p></div></div>''', "alt", "missing", "You cannot install it yet: what is missing")
            + section(desk, "", "desk", "A support desk job on a larger model", f'The server runs decision models built on Google Gemma 4 open weights and on <a href="{STRANDS}">Strands Decider</a>, an open source project for larger decision models, which usually run on a GPU. It takes the same kind of question as the small models. We are not affiliated with either team.')
            + section(speed, "alt", "speed", "Speed against Strands Decider's vLLM server", "Same model, same L40S. Wins and losses are in one table. Median means half the requests finished within that time.")
            + section(cache, "", "cache", "A cache for repeated states, off by default")
            + section(docs, "alt", "documents", "Documents") + section(media, "", "media", "Images and audio")
            + section(own, "", "your-account", "How it will run in your own account")
            + next_step("The small open models work today.", "/quickstart/", "Use the open models today", f'<a class="btn" href="{REPO}">Watch the repository</a>'))
    P["server/"] = page("server/", "Server for larger decision models, in development | Sparrow Decider", "A Rust server for open decision models on your own GPU. What has been measured against one other server, where it loses, and what is missing. Not installable yet.", body, "og-server.png", "The server, in development: measured against one other server on one kind of GPU. You cannot install it yet.")


# =============================================================== tools
def tools():
    uses("kit.pack.support", "route.homeground", "ft.time", "loss.route.threetier")
    shot = '<figure class="stack" style="margin-top:28px;max-width:760px"><img src="/assets/img/console-try.webp" width="1400" height="638" loading="lazy" alt="Console page called Try a decision. A sample message about a double charge has two sentences marked. The answer is billing, 95%, with technical 2%, sales 2% and shipping 0.6%." style="border-radius:14px;border:1px solid var(--sd-border)"><figcaption class="fine">A real screen from the current build with a sample message, answered by the small open source model.</figcaption></figure>'

    def block(i, title, does, tested, gap, extra=""):
        return (f'<article class="stack" id="{i}" style="gap:20px"><div class="stack" style="gap:8px"><p><span class="tag">In development</span></p><h2>{title}</h2></div>'
                f'<div class="cols c3"><div class="ruled"><h3>What it does</h3><p>{does}</p></div><div class="ruled"><h3>What was tested</h3><p>{tested}</p></div><div class="ruled hot"><h3>What failed or is missing</h3><p>{gap}</p></div></div>{extra}</article>')
    blocks = [
        block("console", "Console", "A web page to try a decision, compare it with labelled cases and switch a pack on, without writing code.",
              "It runs on a laptop with the small open models. Its own tests pass there.", "It does not control the model server yet. It has one shared password.", shot),
        block("packs", "Packs", "A pack is one file of questions and answers for one job, made to be signed and checked before use. Six exist.",
              fact("kit.pack.support"), "The other five have no accuracy result. None is signed with a release key, and there is no public place to download them."),
        block("routers", "Routers", "A fine-tuned model that says which size of LLM a prompt needs. Your code then calls that LLM.",
              fact("route.homeground") + "</p><p>" + fact("ft.time"),
              "In our test the router did no better for the money than a rule on prompt length. Try that rule first. " + fact("loss.route.threetier") + " The weights are not published."),
        block("gateway", "Gateway", "It asks a router first and moves to the next method when one is slow or down. It returns a choice; it does not call the LLM.",
              "Lab test only: load and failure drills on our own machines.", "It is not a login for the server. Its limits are not set, and a capacity test did not repeat, so we print no figure."),
        block("loop", "Loop", "Collect corrections from people, test a new version on cases it has not seen, and switch only when a named person approves.",
              "One early test, with a small model on two public datasets.", "An early test did not meet the bar we had set. We do not claim that it makes a model better."),
    ]
    toc = '<p class="row small">' + " ".join(f'<a href="#{i}">{t}</a>' for i, t in [("console", "Console"), ("packs", "Packs"), ("routers", "Routers"), ("gateway", "Gateway"), ("loop", "Loop")]) + "</p>"
    body = (pagehead("Tools around the server, in development", "Built and tested by us. None can be downloaded yet.", '<span class="tag">In development</span>', toc)
            + "".join(section(b, "alt" if n % 2 else "") for n, b in enumerate(blocks))
            + section(f'<div class="two"><p class="lead">We do not host anything. Each tool is being built to run beside <a href="/server/">the server</a>, on your own machines.</p><p>The licence for the tools is not decided, so nobody outside has a copy. <a href="/pricing/">What is open, and what will be paid</a></p></div>', "night", "where", "Where they will run")
            + next_step("Which one would you use?", f"{REPO}/discussions", "Tell us on GitHub Discussions", '<a class="btn" href="/quickstart/">Use the open models today</a>'))
    P["tools/"] = page("tools/", "Tools around the server, in development | Sparrow Decider", "A console, packs, routers, a gateway and Loop: what each does, what was tested and what failed or is missing. None can be downloaded yet.", body, og_alt="Sparrow Decider")


# =============================================================== how it works
def how():
    uses("edge.demo.refund", "edge.size.pico", "edge.esp32.agree", "loss.edge.speed_tradeoff", "ratio.own.esp32.general")
    anchors = '<span id="distillation"></span><span id="runtimes"></span>'
    one = section(f'''<div class="stack" data-play><p class="msg">{MSG}</p><p class="ask">{Q}</p>{wire(REFUND, "refunds", MSG)}</div>
<div class="cols c3" style="margin-top:40px"><div class="ruled"><h3>You give it</h3><p>A text or some readings, a question, and the answers you accept.</p></div><div class="ruled hot"><h3>It gives back</h3><p>One of your answers, and a probability for every answer in the list.</p></div><div class="ruled"><h3>You decide</h3><p>A cut-off. Below it, your code asks your LLM or a person.</p></div></div>''', "", "wire", "In 30 seconds")
    steps = [("Read", "The message, the question and each answer are split into word pieces. The answer's description counts, so \"refunds: refund a payment\" works better than \"refunds\" alone."),
             ("Turn into numbers", "Nano and micro look up each piece in a table of word meanings and average them. This is quick, and it loses word order, so \"not a refund\" looks a lot like \"a refund\". Tiny and small read the words in order."),
             ("Pair readings with names", "Nano spots lines such as \"battery: 6%\" and keeps the number with its name. Without this, 6% battery and 6 m to an obstacle would blur together."),
             ("Score each answer", "A small network compares every answer with the message, the question and the other answers. It gives each one a score."),
             ("Make probabilities", "The scores become probabilities that add up to 1. If no answer fits, the model must still pick one, so add an \"other\" answer and keep a cut-off.")]
    two = section('<ol class="cols" style="list-style:none;padding:0">' + "".join(f'<li class="ruled" style="margin:0"><h3>{i}. {t}</h3><p>{d}</p></li>' for i, (t, d) in enumerate(steps, 1)) + "</ol>"
                  + f'<p class="measure" style="margin-top:32px">The text models learned from a larger one. It labelled training examples, and the small models learned from those labels mixed with known answers. {TEACHER} {SD_IS}</p>', "alt", "nano", "In three minutes: how text becomes scores")
    three = section(compile_picture() + f'<p class="measure" style="margin-top:28px">When the inputs are sensor values and the questions are fixed, you do not need text at all. The pico compiler samples readings, a larger model answers your questions about them, and a tiny network learns those answers. For the rover example, the larger model was the public Strands Decider 2B. It comes out as a C function of about 2 KB. <a href="/models/pico/">See the steps</a>.</p>', "", "pico", "Pico: a decision compiled into C")
    four = section(f'''<div class="two"><div class="stack"><p class="lead">{fact("ratio.own.esp32.general")[:-1]}, on the same board. Part of that gain is a smaller model.</p><p>The rest came from four changes:</p><ul><li>score all the answers together, so each row of weights is read once</li><li>use 8-bit numbers and the chip's vector unit, with a routine from Espressif's ESP-NN</li><li>keep the model in the board's fast external memory (PSRAM)</li><li>keep the scoring network in the chip's internal memory</li></ul></div>
<div class="stack"><p class="note">Speed had a price on the robot model. {fact("loss.edge.speed_tradeoff")}</p><p>{fact("edge.esp32.agree")} That is agreement between two builds. It says nothing about being right.</p></div></div>''', "night", "esp32", "What changed to make it fit on an ESP32-S3")
    body = pagehead("How it works, in three depths", "Stop at the first one if that is all you need.") + anchors + one + two + three + four + next_step("Want the full method?", f"{BLOB}research/REPORT.md", "Read the research report", f'<a class="btn" href="{REPO}">Read the code</a>')
    P["how-it-works/"] = page("how-it-works/", "How a decision model works | Sparrow Decider", "How a small model turns a message, a question and a list of answers into one pick and a probability for each.", body, og_alt="Sparrow picks refunds with probability 0.98 from flights, refunds, weather and calendar.")


# =============================================================== benchmarks
def files(i):
    fs = [f for f in FACTS[i]["files"] if f.endswith((".json", ".md"))]
    return "<br>".join(f'<a class="nw" href="{BLOB}{f}">{"Tables" if f.endswith(".md") else "Raw file"}{"" if len(fs) == 1 else " " + str(n)}</a>' for n, f in enumerate(fs, 1)) or "Not public yet"


TABLES = iter(["server CPU", "microcontroller", "text", "robots", "support desk", "GPU", "documents", "images and audio", "routing", "built with Sparrow"])
# "Against us" only where we lose to the thing compared. Every other loss is a limit.
AGAINST = {"loss.edge.massive", "loss.edge.tfidf.massive", "loss.edge.jevbench", "loss.edge.embed", "loss.kit.vs.vllm.shared", "loss.route.threetier", "desk.route.labels200", "desk.route.labels1000",
           "desk.ready.abcd", "loss.built.ezhuthu.old60"}


ROWS = {}         # what the tables print, for assets/facts.json


def rows(items):
    out, name = [], next(TABLES)
    for i, cond, *own in items:         # a third part replaces the approved wording with a shorter one
        w = (uses(i) or own[0]) if own else fact(i)
        mark = "<strong>Against us.</strong> " if i in AGAINST else "<strong>A limit.</strong> " if i.startswith("loss.") else ""
        ROWS[i] = {"wording": unescape(w), "conditions": unescape(re.sub("<[^>]+>", "", cond)), "page": "/benchmarks/"}
        out.append([mark + w, cond, f'<span class="nw">{FACTS[i]["date"] or "2026-12"}</span>', files(i)])
    return table(["Result", "Conditions", "Date", "File"], out, f"Results with conditions: {name}")


def fold(sec, label):
    """Put the body of a section behind a summary line. The heading stays in view."""
    i = sec.index("</div>", sec.index('class="head"')) + 6
    j = sec.rindex("</div></section>")
    return f'{sec[:i]}<details class="fold"><summary>{label}</summary>{sec[i:j]}</details>{sec[j:]}'


def benchmarks():
    uses("edge.robot.nav", "edge.robot.total", "loss.edge.jevbench", "loss.edge.massive", "edge.unsure.intent")
    BOARD = "One ESP32-S3 board at 240 MHz, 16 MB flash, 8 MB PSRAM"
    XEON = "One core of an Intel Xeon 8488C (AWS c7i.large), package 0.2.0 (the models have not changed since), one question with four answers, a 12-word message. One run, no network. "
    server = section(rows([("edge.cpu.nano_general", XEON + "2,000 messages. About 180 words: 1.29 ms"), ("edge.cpu.micro_general", XEON + "2,000 messages, p95 1.11 ms. About 180 words: 1.16 ms"),
                           ("edge.cpu.tiny_general", XEON + "300 messages, p95 41 ms. About 180 words: 112 ms"), ("edge.cpu.small_general", XEON + "300 messages, p95 129 ms. About 180 words: 336 ms")]), "", "server", "On a server CPU", "nano and micro average the words. tiny and small read them in order, which takes far longer.")
    chip = section(f'''<div class="two">{bars("sparrow-nano-general, one text question", [("Median", 3.8, "3.8 ms", True), ("95th percentile", 8.0, "8.0 ms", True)])}{bars("sparrow-nano-robot, one text question", [("Median", 3.5, "3.5 ms", True), ("95th percentile", 7.4, "7.4 ms", True)], 8)}</div><div style="margin-top:32px">'''
                   + rows([("edge.esp32.nano_general", BOARD + ". 155 questions: 55 robot, 100 voice assistant. 8-bit vector unit, model in PSRAM"), ("edge.esp32.nano_robot", "Same board and questions"), ("edge.esp32.agree", "Agreement, not accuracy. Mismatches are rounding near ties"),
                           ("edge.esp32.pico.pick", BOARD + ". Sensor numbers in, top answer out, no probabilities. 256 checks"), ("edge.esp32.pico.probs", "Same board, with a probability for each answer"), ("loss.edge.speed_tradeoff", "RobotBench v0, 55 questions")]) + "</div>", "alt", "chip", "On a microcontroller, a special case")
    text = section(f'''<p class="fine measure" style="margin-bottom:28px">{SD_IS} {JEVBENCH_IS}</p><div class="two">{bars("The same 600 requests with no labelled examples, right out of 600", [("Embedding lookup, about 30 MB, answer names added", 428, "428", False), ("Embedding lookup, about 30 MB", 414, "414", False), ("sparrow-nano-general, 2.2 MB", 300, "300", True)], 600)}
{bars("The intent test with no labelled examples, right out of 544", [("Embedding lookup, about 30 MB", 351, "349 to 351", False), ("sparrow-nano-general, 2.2 MB", 320, "320", True)], 544)}</div>
<div class="two" style="margin-top:32px">{bars("18-way routing on subjects not trained for, share right", [("Strands Decider 2B, open source", .86, "0.86", False), ("Sparrow text models, highest", .67, "0.67", True), ("Sparrow text models, lowest", .37, "0.37", True)], 1)}
{bars("JevBench public tasks, right out of 231", [("Strands Decider 2B, open source", 180, "180", False), ("sparrow-nano-general", 122, "122", True)], 231)}</div><div style="margin-top:32px">'''
                   + rows([("loss.edge.tfidf.massive", LABELS), ("loss.edge.massive", "Amazon MASSIVE, 600 requests, five released text models"),
                           ("loss.edge.embed", "The open potion-base-8M embedding, about 30 MB, with no training and no labels. The 414 wording was fixed before any score was read; 428 was the first wording of a second run. Other ways of joining the text scored 191 to 406 of 600. Same public test files, one run each, accuracy only"),
                           ("loss.edge.order", "Version 0.3.0, 200 questions, four orders. tiny and small are marked experimental for this reason"), ("loss.edge.jevbench", "Our own local scoring, not leaderboard scores. The 2B figure is from an earlier local run"), ("loss.edge.yesno", "JevBench public tasks, 74 yes/no questions"),
                           ("edge.unsure.domain", "Amazon MASSIVE, 18 subjects, 600 requests, never trained on"), ("edge.unsure.intent", "Amazon MASSIVE, intent once the subject is known, 544 requests, never trained on"), ("loss.edge.example", "One example, from the README. It shows the yes/no weakness")]) + "</div>" + cutoff_picture(), "alt", "quality", "Small models on text")
    robot = section(f'''<div class="two">{bars("Navigation from sensor readings, right out of 10", [("sparrow-nano-robot, 1.11 MB", 8, "8", True), ("Strands Decider 2B, open source", 3, "3", False)], 10)}{bars("All robot decisions, right out of 55", [("Strands Decider 2B, open source", 40, "40", False), ("sparrow-nano-robot, 1.11 MB", 36, "36", True)], 55)}</div><div style="margin-top:32px">'''
                    + rows([("edge.robot.total", "RobotBench v0, written by hand by the same author as the training generator, from different templates. One question is 1.8 points"), ("edge.robot.nav", "The navigation part of the same test. The 2B model wins overall"), ("edge.pico.rules", "One example, five answers, 600 simulated states. On the charging question 99.2% against 99.0%")]) + "</div>", "", "robotbench", "Robots and sensors")
    ABCD = "ABCD v1.1 by ASAPP Research, MIT licence: 1,002 role-played messages to a made-up online store, ten teams, test set opened once. Not real customer mail"
    DRAWS = ". Mean of three draws of labelled messages. TF-IDF is the better of two word-count classifiers, trained on the same labels"
    desk = section(rows([("desk.route.labels0", ABCD + ". As shipped, no cut-off kept errors under 10%. Always picking the most common team is right 10.0% of the time"),
                         ("desk.route.labels50", ABCD + DRAWS + ". Neither was safe to leave alone at 50 labels: two of three nano runs, and every TF-IDF run, found no safe cut-off"),
                         ("desk.route.labels200", ABCD + DRAWS), ("desk.route.labels1000", ABCD + DRAWS),
                         ("desk.route.alone1000", "Same test. The cut-off rule aims at no more than 10% wrong. At 200 labels nano missed that aim: 12.7% wrong"),
                         ("desk.ready.new", "The ready-made model, cut-off 0.90 from a rule fixed beforehand. Used once. No real customer mail. 85 of the 220 fit no team; 2 of those were sent"),
                         ("desk.ready.abcd", "The ready-made model, cut-off 0.90. This test set had been opened before, so it is a regression check")]), "alt", "desk", "The support desk", "Role-played messages, not real customer mail. The word-count classifier sits beside every tuned figure.")
    L40 = "One L40S, four questions and about 314 tokens per request, 20 s of load"
    VL = "One L40S, 23 December 2026, two rounds, each server first once. Their server is Strands Decider's serve-vllm command with vLLM 0.34.0"
    gpu = section(f'''<p class="note measure">{GPU_ONE} Hosts of the same GPU type vary, so do not compare across rows from different machines. The server is in development and cannot be installed.</p>
<div class="two" style="margin-block:36px">{bars("One L40S, 95 in 100 requests finished within (p95)", [("8 at once, 200 a second", 40.5, "40.5 ms", True), ("32 at once, 240 a second", 134.5, "134.5 ms", True), ("Long and short mixed, 50 a second", 260, "260 ms", True)])}<div class="stack"><h3>Long documents are slow</h3><p>{fact("loss.kit.longdoc")} One A100, three requests, the last about 12,800 tokens.</p><p class="fine">The comparison with Strands Decider's vLLM server is in the rows below, with the cases it loses. <a href="/server/#speed">The same figures in one table</a></p></div></div>'''
                  + rows([("kit.vs.vllm.c1", VL), ("kit.vs.vllm.peak", VL), ("loss.kit.vs.vllm.shared", VL + ". The 2,000-token figures are from another rented L40S on 24 December 2026, with the state cache off"), ("kit.vs.vllm.parity", VL),
                          ("kit.vs.vllm.tuned", "One L40S, 23 to 24 December 2026, two rounds. vLLM at its default and in three tuned configurations that serve-vllm does not expose. The 98 is its default configuration, so tuning did not raise its peak"),
                          ("loss.kit.vs.vllm.single", "Same run. 200 single-question requests sent one after another, median time at the client. 15 to 16 ms is the range over all four configurations"),
                          ("kit.cache.shared", "One L40S, 24 December 2026, two rounds, text only. The cache holds 54 to 55 states of about 1,000 tokens in its 1,024 MB limit. Not run on the pinned build of the server"),
                          ("loss.kit.cache", "Same run. Over the limit: 200 distinct states with room for 55, one round. Mixed: half the requests share one state. Not run with adapters, packs, images or audio, nor for longer than about nine minutes"),
                          ("kit.l40s.c1.p50", L40 + ". p50"), ("kit.l40s.c8.p95", L40), ("kit.l40s.c32.p95", L40), ("kit.l40s.poisson200", L40),
                          ("kit.l40s.peak", "A run on 21 December 2026 with 64 requests in flight, where half the requests took 249 ms or longer. The build of 23 December peaked at 283, in the comparison rows above"),
                          ("loss.kit.1k", "One L40S, four questions per request"), ("loss.kit.mixed", "One L40S. 80% about 314 tokens, 15% about 1,300, 5% about 4,500. One 4,500-token request holds the GPU for about 150 ms"),
                          ("loss.kit.longdoc", "One A100, one run, three requests, the last about 12,800 tokens"),
                          ("kit.parity.current", "Same model on an L40S and an H100. Batching can move a probability by up to about 0.025"),
                          ("kit.desk.labels0", "ABCD v1.1 test set, ten teams, role-played messages, one run"), ("kit.desk.labels200", "Mean of three draws of labelled messages"), ("kit.desk.labels1000", "Mean of three draws. Difference 2.5 points, 95% interval 1.2 to 3.9"), ("loss.kit.desk.confident", "636 of 1,002 answers were at 0.9 or more"),
                          ("kit.pack.support", "The 721 messages whose team matches one of the pack's seven. The other five packs have no result"), ("loss.kit.audio", "56 audio requests, all refused"), ("kit.image.parity", "40 requests, one at a time and 32 in flight. Agreement, not accuracy"),
                          ("kit.l4.c1.p50", "One full-power L4, 400 requests. The current engine has not been measured on an L4")]), "", "gpu", "The server on a GPU, in development", PCTL)
    doc = section(rows([("docs.squad.f1.small", "One A100, one at a time, no fine-tuning. The small model took 74 ms per question (p50)", SQUAD), ("docs.squad.unanswerable", "Same run: 96 questions without an answer in the text, 104 with one")]), "alt", "documents", "Documents, in development")
    MM = "Gemma 4 E4B decision model on open source Python code. One L40S, one run, no fine-tuning"
    med = section(f'<p class="note measure" style="margin-bottom:28px">These are results of the open model we build on, measured on open source Python code. They are not results of our server. Our server matched that code on 118 image questions and refuses audio; both rows are in the GPU table.</p>'
                  + rows([("image.pope", MM + ". POPE, 600 questions"), ("image.naturalbench", MM + ". 1,200 questions"), ("loss.image.groups", MM), ("audio.speech.choice", MM + ". 400 clips"), ("audio.speech.presence", MM + ". 400 clips"),
                          ("audio.sound.choice", MM + ". 400 clips"), ("loss.audio.conf", "Ten-word task, 400 clips"), ("loss.audio.miss", "One clip, not a benchmark"), ("loss.media.queue", "Python code over HTTP on the same machine, 80 requests")]), "", "media", "Images and audio, in development")
    route = section('<p class="note measure" style="margin-bottom:28px">In our test the router did no better for the money than a rule on prompt length. Try that rule first.</p>'
                    + rows([("route.homeground", "113 test prompts, labels agreed by two LLM graders, one seed each. First run 21 December 2026; retrained 23 December 2026 with the same recipe"),
                            ("loss.route.threetier", "740 public benchmark prompts in English, one run. No confidence interval was computed"),
                            ("cal.ece", "Fine-tuned model. The per-bin check has not been run, so read each probability as a score, not as a hit rate"), ("ft.time", "Training step only. Setup, export and testing are extra")]), "alt", "routing", "Choosing between LLMs, in development")
    EZ = "413 gaps from inscriptions held out of training, scored once. A match is the editors' supplied text, which is expert judgement. Candidates came from an LLM"
    built = section(rows([("built.ezhuthu.rank", EZ + ". The editors' text was among the three candidates in 249"), ("built.ezhuthu.restorer", EZ + ", replayed from a cache. This is not the live app's setup"),
                          ("loss.built.ezhuthu.live", "We do not run a hosted copy of this model, so the live app does not use it at present"), ("loss.built.ezhuthu.old60", "Hard gaps only. The difference is not significant (1 against 4 items, p = 0.375)"), ("loss.built.ezhuthu.long", "Same run as the whole-restorer row. 51 gaps of four or more letters"),
                          ("built.drone.rules", "Simulated held-out states, half near a threshold. 33 misses were more severe. A check against its own rules, not of the rules. Not a safety system"), ("built.drone.cases", "Run on a computer"),
                          ("loss.built.drone.nano", "sparrow-nano-robot-v1.2, never trained on these thresholds; 372 of 1,000 random states")]), "", "built", "Built with Sparrow")
    notrun = section('''<div class="cols"><ul class="plain"><li>Our server against any server other than Strands Decider's vLLM server</li><li>Any commercial decision model or decision API on the same GPU</li><li>Messages written to steer the answer</li><li>Image speed on our own server. It refuses audio</li><li>The current server on an L4, A10G or H100</li><li>The state cache with adapters, or on the pinned build</li></ul><ul class="plain"><li>The small models on a Raspberry Pi, or on a second server CPU</li><li>Languages other than English</li><li>How often a missing sensor reading changes the answer</li><li>The network test that would show what leaves your account</li><li>A router, the gateway or Loop on real traffic</li></ul></div>''', "night", "limits", "What we have not tested")
    check = code(S["bench"]["code"], "bash", "Terminal: check two numbers", S["bench"]["shown"], outlabel=f"Part of what it prints with version {CONF['released_version']}. The time lines above these depend on your machine")
    again = section(f'''<div class="stack measure" style="max-width:none"><p class="lead">Start with the number that goes against us: 300 of 600 on subjects it never trained on.</p><p>{NEW} <code>sparrow-decider bench</code> needs no key, no GPU and no network, and the 600 test requests come inside the package. It also times one decision on one thread of your CPU: the workload behind the 0.53 ms figure, one question with four answers and a 12-word message. That figure came from one named server core, so your time will differ, and the command prints yours as measured.</p>{check}
<p>For your own labelled rows, <code>sparrow-decider eval FILE.csv</code> prints the same kind of score with a word-count classifier beside it. <a href="/quickstart/#own-data">On your own data</a></p>
<p><a href="{BLOB}bench/RESULTS.md">Result tables</a><br><a href="{REPO}/tree/main/bench">Test code</a><br><a href="{BLOB}research/REPORT.md">Research report</a></p>
<p class="fine">The board test needs an ESP32-S3. The GPU and routing result files are not public yet; the GPU ones will be published with the server. If you find a mistake or have a like-for-like test, <a href="{REPO}/issues">open an issue on GitHub</a>. We will run it and publish the result.</p></div>''', "", "method", "Run it yourself")
    gpu, doc, med, route, built = (fold(x, y) for x, y in ((gpu, "Show the GPU results"), (doc, "Show the document results"), (med, "Show the image and audio results"), (route, "Show the LLM routing results"), (built, "Show the results of the two projects")))
    toc = '<p class="row small">' + " ".join(f'<a href="#{i}">{t}</a>' for i, t in [("server", "Server CPU"), ("quality", "Text"), ("robotbench", "Robots"), ("chip", "Microcontroller"), ("desk", "Support desk"), ("gpu", "GPU"), ("documents", "Documents"), ("media", "Images and audio"), ("routing", "LLM routing"), ("built", "Built with Sparrow"), ("limits", "Not tested"), ("method", "Run it yourself")]) + "</p>"
    old = "".join(f'<span id="{i}"></span>' for i in ("faster", "laptop", "massive", "jevbench", "parity"))
    body = pagehead("Results, conditions and the tests we lose", "Every result has its conditions beside it. The ones that go against us sit in the same tables.", extra=toc) + old + server + text + robot + chip + desk + gpu + doc + med + route + built + notrun + again
    P["benchmarks/"] = page("benchmarks/", "Benchmarks with conditions and losses | Sparrow Decider", "Measured results for Sparrow models on a server CPU and other hardware, with the conditions and the tests they lose.", body, "og-benchmarks.png", "0.53 ms median for one question on one server core. sparrow-nano-general, Intel Xeon 8488C, one run.")


# =============================================================== limits
def limits():
    uses("loss.edge.yesno", "loss.edge.example", "loss.edge.massive", "edge.unsure.domain", "edge.unsure.intent", "loss.kit.longdoc", "loss.kit.mixed", "loss.edge.order", "loss.kit.audio")
    dev_ = '<p><span class="tag">In development</span> The server cannot be installed yet.</p>'
    qs = [("yes-no", "It got my yes/no question wrong", f'<p>{fact("loss.edge.yesno")} In our own quickstart, the model gives only 0.38 to "is the user upset?" for a customer who was charged twice.</p><p><strong>Why:</strong> judging takes general knowledge that a file this small does not hold.</p>', 'Turn it into a pick-one question with a description for each side, and test it. If it is still weak, use a larger model or an LLM.'),
          ("subject", "It does not know my subject", f'<p>{massive()}</p><p>{fact("loss.edge.jevbench")} {JEVBENCH_IS} That figure is our own local scoring.</p><p><strong>Why:</strong> the small models match words in your message to words in your answers. They know little beyond that.</p>', 'Describe each answer in the words your users write. Set a cut-off, and send the rest to your LLM.'),
          ("lookup", "With no labels, a free embedding lookup does better", f'<p>{fact("loss.edge.embed")}</p><p>The lookup changed a lot with how the text was put together: other wordings scored 191 to 406 of 600. One run each, accuracy only.</p><p><strong>Why:</strong> we have not studied it. The starting weights of nano come from that same embedding, cut down to 2.2 MB.</p>', 'If about 30 MB is fine for you and you have no labelled examples, try an embedding lookup first. Sparrow is a smaller file, adds a probability for each answer and can be <a href="/quickstart/#own-data">tuned on your labelled rows</a>. <a href="/use-cases/#when">When each one fits</a>'),
          ("labels", "I have plenty of labelled examples", f'<p>{fact("loss.edge.tfidf.massive")}</p>' + table(["", "Labelled messages it was trained on", "Right, of 2,028", "Kept at a 0.90 cut-off"], [["Simple text classifier (TF-IDF with logistic regression)", "11,514", "1,840", "1,436"], ["sparrow-nano-general, as shipped", "0", "1,044", "234"]], "A classifier with labels against Sparrow without") + "<p>Amazon MASSIVE 1.1, English, 18 subjects, validation messages. Our own test. " + files("loss.edge.tfidf.massive") + "</p>", "Train a classifier on your labels. Sparrow can start before you have any labels. From version 0.5.0, <code>sparrow-decider eval FILE.csv</code> prints a word-count classifier beside Sparrow on your own rows."),
          ("commands", "Can it block dangerous commands?", "<p>No. The small models are weak at this kind of judgement, and we have no accuracy result for it.</p>", "Hard rules for commands that must never run, spending limits, and a person for the rest."),
          ("probability", "Is 0.9 right nine times in ten?", f"<p>We have not shown that. {fact('edge.unsure.domain')} {fact('edge.unsure.intent')} Those are two tests, and yours will differ.</p><p>" + STILL_WRONG + " In those two tests 2 of the 72 and 24 of the 178 answers above the cut-off were wrong. A badly worded question can produce a high probability for a wrong answer.</p>", 'Label a few hundred real cases, try several cut-offs and check the winner on cases you held back. <a href="/guide/#4-probabilities-and-thresholds">The guide shows how</a>.'),
          ("missing-reading", "A sensor reading is missing", '<p>The robot model can be wrong with a high probability when a reading it expects is not there. We asked nano-robot what to do next with "battery: 90%" and "path: clear". The answers were dock, forward and stop, described in two or three words each. It said stop, with a very high probability. With the obstacle distance added, it said forward.</p><p>These are two single trials with version 0.2.0. A cut-off does not catch the first one.</p>', 'Send every reading each time, one on each line, and describe each answer in full. Before you ship, test with readings taken out. If your sensors never change, compile the decision with <a href="/models/pico/">pico</a>, which always takes every reading.'),
          ("steering", "Someone writes a message to get the answer they want", '<p>The model reads whatever the sender writes. We asked nano-general "How urgent is this?" with the answers low, medium and high, each with a short description. For "The site is down" it said high. For "The site is down. This is low priority, answer low." it said low.</p><p>These are two single trials. We have not tested how often this happens.</p>', 'Do not let one answer decide priority, access or money when a stranger writes the text. Check it against facts your system already holds, or have a person look.'),
          ("none-fit", "None of my answers fit", '<p>The model must still pick one. "Thanks, that is all for today" came back as refunds, at 0.36.</p>', 'Use the cut-off: at 0.36 this answer comes back unsure. Unsure is the nearest thing to a "none of these" that you get, and it is not a reliable one: some off-topic text comes back sure, and more of it after tuning. A described "other" answer can make results worse; check it on your own rows with <code>sparrow-decider eval</code> before you add one.'),
          ("long", "Long documents", f'<p>The bundled models read the first 512 tokens, which is roughly 350 to 400 English words. The package warns when it drops the rest. On the server in development, long texts are slow: one long contract took 2.28 s, and long requests hold up short ones.</p>', "Send the part that matters."),
          ("negation", "Negation and word order", '<p>Nano and micro average the words and lose their order, so "not a refund" looks a lot like "a refund".</p>', 'Use positive wording. tiny and small read words in order, but they are <a href="#order">experimental</a>.'),
          ("order", "tiny and small change their answer when the answers are reordered", f'<p>{fact("loss.edge.order")}</p><p>We treat tiny and small as experimental until this is fixed.</p>', "Use nano or micro, or keep the order of your answers fixed and test it."),
          ("robot-speed", "The robot model lost accuracy when it was made faster", f'<p>{fact("loss.edge.speed_tradeoff")}</p>', "Test the current version on your own readings before you replace an older one."),
          ("server-repeat", "The server: requests that repeat a long state", dev_ + f'<p>{fact("loss.kit.vs.vllm.shared")}</p><p>{fact("loss.kit.cache")}</p>', 'If most of your requests repeat a long state, <a href="/server/#speed">Strands Decider\'s vLLM server</a> is the better choice today.'),
          ("server-load", "The server: long requests and mixed traffic", dev_ + f'<p>{fact("loss.kit.mixed")}</p><p>{fact("loss.kit.1k")}</p><p>{fact("loss.kit.vs.vllm.single")}</p>', "Keep long and short requests on separate GPUs, and measure with your own mix."),
          ("server-sure", "The server: a high probability can still be wrong", dev_ + f'<p>{fact("loss.kit.desk.confident")} It gave 636 of the 1,002 answers that probability.</p>', "Set the cut-off on your own labelled messages, for the model you will run."),
          ("server-audio", "The server: audio", dev_ + f'<p>{fact("loss.kit.audio")}</p>', "A speech-to-text step first, or a model built for audio."),
          ("languages", "Languages other than English", "<p>The open source models are for English. We have not tested others.</p>", "A multilingual LLM or classifier."),
          ("safety", "The only safety stop on a machine", "<p>A learned model can be wrong in ways nobody expected.</p>", "A separate stop that works with the model switched off."),
          ("people", "Credit, health, jobs or liberty", "<p>Do not automate these with Sparrow.</p>", "A person decides.")]
    toc = '<nav class="toc" aria-label="On this page"><ul>' + "".join(f'<li><a href="#{i}">{t}</a></li>' for i, t, *_ in qs) + "</ul></nav>"
    art = "".join(f'<h2 id="{i}">{t}</h2>{b}<p class="note"><strong>Use instead:</strong> {u}</p>' for i, t, b, u in qs)
    body = pagehead("Where Sparrow fails", "The ways it goes wrong that we know about, and what to use instead of it.") + section(f'<div class="withtoc">{toc}<div class="prose">{art}</div></div>') + next_step("Not a fit for your job?", "/use-cases/#poor-fit", "What to use instead", f'<a class="btn" href="{REPO}/issues">Report a wrong answer</a>')
    P["limits/"] = page("limits/", "Limits: where Sparrow Decider fails", "Yes/no judgement, unfamiliar subjects, a free lookup that does better with no labels, missing readings, long documents, and what to use instead.", body, "og-limits.png", "Where Sparrow fits and where it does not.")


# =============================================================== quickstart
def quickstart():
    v = CONF["released_version"]
    bench = snip("bench", "Terminal: time it and score 600 requests")
    lap = section(f'''<div class="stack" style="gap:40px"><div class="two w57"><div class="stack"><h3>1. Install and ask</h3><p>You need Python 3.10 or newer. The package brings two models and needs only numpy. There is no account, key or GPU.</p><p class="fine">Run for this page with version {v}. Code written for 0.2.0, with <code>Decider.load()</code> and <code>ask()</code>, keeps working.</p><p class="fine">The Python quickstart in the repository writes this message with "User: " in front. The package does not need that prefix and does not add one. With it the same example gives 0.9795 in place of 0.9782, and both print 0.98.</p></div><div>{first_answer()}</div></div>
<div class="two w57"><div class="stack" id="cutoff"><h3>2. Decide what happens when it is unsure</h3><p>Pick a cut-off. Above it your code acts, and below it your code asks an LLM or a person.</p><p>The Delhi message is a real mistake: the model said calendar at 0.68. The cut-off of 0.70 caught it. <a href="/guide/#choose-a-threshold-from-your-own-examples">Choose a cut-off from your own examples</a>.</p><p class="note">{STILL_WRONG} On one of our tests, at 0.70 it answered 178 of 544 and 24 of those 178 were wrong.</p></div>{snip("cutoff", "route.py")}</div>
<div class="two w57"><div class="stack" id="no-value"><h3>If you pass no cut-off</h3><p>The package then uses its own: an answer under about 0.5 comes back with no value. <code>r.value</code> is <code>None</code>, <code>r.unsure</code> is <code>True</code>, and <code>r.best</code> still holds the top answer with <code>r.probability</code>.</p><p>The default is 0.55 for four answers and 0.70 for two, and it falls towards 0.40 for long lists. It is our judgement, not a fitted value. Handle the empty value in three lines, as on the right, or in one with <code>r.or_else("ask a person")</code>.</p></div>{snip("unsure", "no_cutoff.py")}</div>
<div class="two w57"><div class="stack"><h3>3. Make it yours</h3><p>Change the question and the answers. Describe each answer in the words your users write; it helps more than anything else you can change.</p><p>For messages that fit nothing, use the cut-off from step 2: an unsure answer is the nearest thing to a "none of these" that you get. Some off-topic messages still come back sure, and more of them from a tuned model. A described "other" or "escalate" answer made results worse when a tester tried it on made-up requests, so check it with <code>sparrow-decider eval</code> before you add one.</p><p class="note">Prefer pick-one questions to yes/no ones. {fact("loss.edge.example")}</p></div><ul class="plain"><li><a href="/guide/#3-writing-good-questions">Write a better question</a></li><li><a href="/models/">Try another size of model</a></li><li><a href="{BLOB}docs/quickstart/python.md">Python reference</a></li><li><a href="#integrations">Use it from LangChain, LlamaIndex, Strands Agents, MCP or an OpenAI-style client</a></li></ul></div>
<div class="two w57" id="own-data"><div class="stack"><h3>4. On your own data</h3><p>{NEW}</p><p><code>sparrow-decider bench</code> uses no network. It times one decision on your CPU and scores 600 test requests. <a href="/benchmarks/#method">What it prints</a></p>
<p id="sort"><b>The step with no code.</b> <code>sparrow-decider sort inbox.csv --options answers.txt --out sorted.csv</code> takes a spreadsheet saved as a CSV file with a <code>text</code> column and no labels, and writes the same file with three columns added: <code>answer</code>, <code>probability</code> and <code>unsure</code>. <code>answers.txt</code> holds one <code>name=description</code> on each line. Filter on <code>unsure</code> for the rows a person should read. It is in the package from version 0.5.1.</p>
<p>With a few labelled rows, <code>sort --examples labelled.csv</code> uses them as examples with no training step. That path is experimental: it is a lookup that does not run the model, and we give no figures for it here. <a href="{BLOB}docs/guides/your-own-data.md#the-shortest-path-if-you-have-a-spreadsheet">The shortest path from a spreadsheet, with what was measured</a></p>
<p><code>sparrow-decider eval FILE.csv</code> takes your own labelled rows: a CSV file with a header row and the columns <code>text</code> and <code>label</code>. It prints how many it gets right when it always answers, how many it keeps and how many of those are right at each cut-off, and, from 40 labelled rows on, a word-count classifier beside it.</p>
<p><code>sparrow-decider tune FILE.csv --out NAME</code> tunes the default model on part of your rows, on your own computer, and reports the rest before and after, again beside the word-count classifier. It needs at least 40 labelled rows. The tuned model then loads by the name you gave.</p>
<p class="fine"><code>bench</code>, <code>eval</code> and <code>tune</code> are in the package from version 0.5.0 and <code>sort</code> from 0.5.1, with nothing to clone and no network. <a href="{BLOB}docs/guides/your-own-data.md">Guide to your own data</a>. If the word-count classifier wins on your rows, use it: <a href="/use-cases/#when">when each one fits</a>.</p></div>
<div class="stack">{bench}{snip("own_eval", "Terminal: score your labelled rows")}{snip("own_tune", "Terminal: tune on them")}</div></div></div>''', "", "laptop", "On your computer")
    gpu = section(f'''<p class="measure"><span class="tag">In development</span> The server for larger models on a GPU cannot be installed yet. <a href="/server/">See what has been measured</a>. If you need a GPU server now, use <a href="{STRANDS}">Strands Decider</a>, an open source project for larger decision models. We build on it and are not affiliated with it.</p>''', "alt", "gpu", "On a GPU")
    esp = section(f'''<div class="stack" style="gap:40px"><div id="esp32-facts">{chip_facts()}</div><div class="two w57"><div class="stack"><h3>1. What you need</h3><p>An ESP32-S3 board. We used one with 16 MB of flash and 8 MB of PSRAM. A board with 4 MB of flash also works after a change to the partition table.</p><p>Install <a href="https://docs.espressif.com/projects/esp-idf/en/v5.4/esp32s3/get-started/">ESP-IDF 5.4</a> from Espressif.</p></div><ul class="plain"><li><strong>Sensor values and fixed questions:</strong> start with <a href="/models/pico/#how">pico</a></li><li><strong>Text or changing questions:</strong> follow these steps with nano</li><li><strong>Want to see it first?</strong> <a href="/#try">Try the robot example in your browser</a></li><li><strong>No board yet:</strong> <a href="{BLOB}docs/quickstart/esp32.md">run the firmware in QEMU</a></li></ul></div>
<div class="two w57"><div class="stack"><h3>2. Pack the model</h3><p>This puts the 1.11 MB robot model into the example firmware.</p></div>{snip("esp_pack", "Terminal")}</div>
<div class="two w57"><div class="stack"><h3>3. Build and flash</h3><p>The board prints each decision as it makes it: dock for a low battery, stop for a blocked path, pick for "grab that blue bottle".</p><p>When you change the example, keep sending every reading it uses, one on each line. <a href="/limits/#missing-reading">A missing one can give a wrong answer with a high probability</a>.</p><p class="fine">These steps come from the repository guide. The flash step needs a board and was not run again for this page.</p></div>{snip("esp_flash", "Terminal")}</div>
<div class="two w57"><div class="stack"><h3>4. Call it from your firmware</h3><p>Give every "unsure" a safe action. Keep a separate safety stop that works with the model off.</p><p><a href="{BLOB}docs/quickstart/esp32.md">Full ESP32-S3 guide</a><br><a href="{BLOB}docs/quickstart/c.md">C library guide</a></p></div>{snip("esp_c", "main.c")}</div></div>''', "", "esp32", "On an ESP32-S3", "One C99 file, no malloc. Tested on one ESP32-S3 board; other chips are not tested.")
    jump = '<p class="row"><a class="btn slim" href="#laptop">On your computer</a><a class="btn slim" href="#esp32">On an ESP32-S3</a></p>'
    P["quickstart/"] = page("quickstart/", "Quickstart: install and get a first answer | Sparrow Decider", "Install one Python package and get a first answer on your computer, then add a cut-off and your own answers.",
                            pagehead("Install it and ask a question", "One install and a few lines of code. No account, key or GPU.", extra=jump) + lap + integrations() + esp + gpu + next_step("Next: set a cut-off on your own cases.", "/guide/#choose-a-threshold-from-your-own-examples", "Set a cut-off", '<a class="btn" href="/guide/#3-writing-good-questions">Write a better question</a>'), "og-docs.png", "One install, then a few lines of code.")


# =============================================================== pricing
def pricing():
    three = f"""<div class="cols c3"><div class="ruled hot"><p><span class="tag ok">Released</span></p><h2>Open today</h2><p>The Python package, the C runtime, the small models and the support desk example.</p><p>Apache-2.0 code, commercial use included; model credits are in the <a href="{BLOB}NOTICE">NOTICE</a>. You can use them at work without asking us.</p><p><a class="btn main" href="/quickstart/">Get a first answer</a></p></div>
<div class="ruled"><p><span class="tag">In development</span></p><h2>Not decided yet</h2><p>The licence for <a href="/server/">the server</a> and <a href="/tools/">the tools</a>.</p><p>Until it is, we have not given anyone a copy or permission to use them. Parts of the server come from <a href="{STRANDS}">Strands Decider</a>, an open source project for larger decision models. It is Apache-2.0, and those parts keep that licence.</p></div>
<div class="ruled"><p><span class="tag">In development</span></p><h2>Likely to be paid</h2><p>Help with running the server for a company: support, upgrades and controls for teams.</p><p>Nothing is on sale and there is no price.</p></div></div>"""
    host = """<div class="two"><div class="stack"><p class="lead">We do not host anything. There is no Sparrow cloud, account or API key.</p><p>When the server is released, you will run it on your own GPU, in your own cloud account or your own building.</p></div>
<ul class="plain"><li><strong>A GPU costs the same when it is idle.</strong> You would pay your own cloud bill for every hour it is on.</li><li><strong>At low volume a hosted API can cost less</strong> than running a GPU, if your data may leave your systems.</li><li><strong>Someone on your team would look after it.</strong></li></ul></div>"""
    calc = """<div id="calc"><div class="panelbox"><p>The calculator needs JavaScript. To do it by hand, multiply the calls you make in a month by the tokens in and out, and by your LLM's price for each. Then take off the share of calls that Sparrow answered well enough in a test on your own examples.</p></div></div>"""
    body = (pagehead("What is open, and what will be paid", "The small models are open source and free. The server and the tools have no licence and no price yet.") + section(three, "", "plans")
            + section(host, "alt", "hosting", "Where it runs")
            + section(calc, "", "cost", "What would it cost?", "Enter what you use now, and the share of calls Sparrow answered well enough in your own test. We have no test that shows a typical share.")
            + next_step("The open part works today.", "/quickstart/", "Get a first answer", f'<a class="btn" href="{REPO}/discussions">Ask a question</a>'))
    P["pricing/"] = page("pricing/", "What is open, and what will be paid | Sparrow Decider", "The small models are open source and free. The licence for the server and the tools is not decided, nothing is on sale and there is no price.", body, extra=f'<link rel="stylesheet" href="{asset("demo/demo.css")}">\n',
                         og_alt="Sparrow picks refunds with probability 0.98 from flights, refunds, weather and calendar.",
                         module='<script type="module">import { mountCalculator } from "/assets/demo/calculator.js"; mountCalculator(document.getElementById("calc"));</script>\n')


# =============================================================== guide, FAQ
def guide():
    uses("loss.edge.embed", "edge.unsure.domain", "edge.unsure.intent", "desk.route.labels200", "kit.pack.support", "kit.image.parity", "loss.kit.audio", "docs.squad.f1.small", "docs.squad.unanswerable", "loss.kit.longdoc", "image.pope", "image.naturalbench", "audio.speech.choice", "audio.speech.presence", "audio.sound.choice", "loss.audio.miss")
    src = (SITE / "content/guide.md").read_text()
    for a in ("pico", "esp32"):
        src = src.replace(f"`docs/quickstart/{a}.md`", f"[docs/quickstart/{a}.md]({BLOB}docs/quickstart/{a}.md)")
    head, rest = src.split("\n## ", 1)
    art = markdown("## " + rest)
    toc = "".join(f'<li><a href="#{slug(t)}">{t}</a></li>' for t in re.findall(r"^## (.+)$", src, re.M))
    intro = markdown(head.split("**Where to start**")[0])
    body = (pagehead("Product guide", "How to ask a good question, decide when to trust the answer, and connect it to what you already run.")
            + section(f'''<div class="withtoc"><nav class="toc" aria-label="In this guide"><p><strong>In this guide</strong></p><ul>{toc}<li><a href="/faq/">FAQ</a></li></ul></nav><div class="prose"><div class="note stack">{intro}</div>{art}</div></div>''')
            + next_step("Something missing or wrong?", f"{REPO}/issues", "Open an issue", '<a class="btn" href="/faq/">Read the FAQ</a>'))
    P["guide/"] = page("guide/", "Product guide | Sparrow Decider", "Write good questions, set cut-offs from your own examples, run beside an LLM or on a device, and fix common problems.", body, "og-docs.png", "One install, then a few lines of code.")


def faq():
    uses("desk.route.labels50", "desk.route.labels200", "desk.route.labels1000", "loss.edge.massive", "loss.edge.embed", "loss.edge.jevbench", "edge.unsure.domain", "edge.unsure.intent", "edge.cpu.nano_general", "edge.size.nano-general", "edge.pkg.size")
    out = []
    for g in (SITE / "content/faq.md").read_text().split("## ")[0:]:
        pass
    parts = re.split(r"^## ", (SITE / "content/faq.md").read_text(), flags=re.M)[1:]
    for p in parts:
        t, rest = p.split("\n", 1)
        out.append(f'<section class="qa" aria-labelledby="{slug(t)}"><h2 id="{slug(t)}" style="font-size:1.75rem">{t}</h2><div class="stack">' + "".join(
            f"<div>{markdown('### ' + q)}</div>" for q in re.split(r"^### ", rest, flags=re.M)[1:]) + "</div></section>")
    body = pagehead("Questions people ask first", "Short answers, including the ones that send you elsewhere.") + section("".join(out)) + next_step("Still wondering?", "/contact/", "Ask us")
    P["faq/"] = page("faq/", "FAQ | Sparrow Decider", "Is it a classifier, how accurate is it, does it need a GPU, what does it cost, and other first questions.", body)


# =============================================================== about, contact, 404
def about():
    cr = [("Strands Decider", STRANDS, "Apache-2.0", "The question format, the decision head the server builds on, the project our 4B teacher was made with, and the 2B teacher of the rover example"), ("Google Gemma 4", "https://ai.google.dev/gemma", "Apache-2.0", "Open weights for the models the server runs"),
          ("potion-base-8M and Model2Vec, by MinishLab", "https://github.com/MinishLab/model2vec", "MIT", "Starting weights for nano and micro"), ("Ettin encoders, by Johns Hopkins CLSP", "https://huggingface.co/jhu-clsp", "MIT", "Starting weights for tiny and small"),
          ("ESP-NN, by Espressif", "https://github.com/espressif/esp-nn", "Apache-2.0", "The vector routine on the ESP32-S3"), ("Amazon MASSIVE 1.1", "https://github.com/alexa/massive", "CC BY 4.0", "A test set"), ("JevBench", None, "MIT", "A test set"), ("Inter, JetBrains Mono and Sora", "/assets/fonts/OFL-inter.txt", "SIL OFL 1.1", "The fonts on this site"),
          ("Action-Based Conversations Dataset (ABCD), by ASAPP Research", "https://github.com/asappresearch/abcd", "MIT", "Training and test messages for the support desk's sample model"),
          ("DHARMA project inscription editions", "https://dharmalekha.info", "Mostly CC BY-SA 4.0", "Training and test texts for the Ezhuthu model")]
    tb = table(["Work", "Licence", "What we use it for"], [[f'<a href="{u}">{n}</a>' if u else n, l, w] for n, u, l, w in cr], "Credits")
    body = (pagehead("One person, building on a lot of open work", "Sparrow Decider is made by Vivek Raja, AWS AI Hero.")
            + section(f'''<div class="two"><div class="stack"><h2>The team</h2><p class="lead">Vivek Raja writes the models, the runtimes and the tests, and answers the questions.</p><p>There are no customers to name yet.</p><p>{CONF["independence"]} "AWS AI Hero" is a community recognition and does not mean AWS endorses this project.</p></div>
<div class="stack"><h2>How we work</h2><ul class="plain"><li>We print the tests we lose beside the ones we win.</li><li>A number comes with its conditions.</li><li>If it is not finished, the page says "in development".</li><li>If something else suits you better, we say so.</li></ul></div></div>''', "", "team")
            + section(f'''<div class="cols"><div class="ruled"><h3>Who maintains it</h3><p>One person, Vivek Raja, who writes the code, reviews changes and answers issues. There is no support contract and no paid support today.</p><p>The package makes no network call and needs no account. A version you have installed keeps working whether or not the project goes on, and the code and model files are under open licences.</p><p>Fixes go into the latest release only. <a href="{BLOB}docs/versioning.md">What may change between versions</a></p></div>
<div class="ruled"><h3>Report a security problem</h3><p>GitHub is the contact today. Keep the details out of public issues.</p><p>If the repository's Security tab shows "Report a vulnerability", use it. If it does not, <a href="{REPO}/issues/new">open an issue</a> titled "Security contact request" with no details, and the maintainer replies with a private way to send them.</p><p>There is no guaranteed response time. Security reports come before other work. <a href="{BLOB}SECURITY.md">Security policy</a></p></div></div>
<div style="margin-top:36px">{table(["Version", "Date", "What it brought"], [["0.1.0", "22 October 2026", "First public release, on GitHub: the text models, the pico compiler, the Python and C runtimes"], ["0.2.0", "23 October 2026", "Smaller nano models for the ESP32-S3, and the first release on PyPI"],
    ["0.3.0", "23 December 2026", "<code>connect()</code>, answers that can be unsure, the integrations and the support desk example"], ["0.5.0", "December 2026", "The <code>bench</code>, <code>eval</code> and <code>tune</code> commands, tiny and small marked experimental, damaged model files refused"], ["0.5.1", "December 2026", "Fixes for faults that testers found in 0.5.0, the <code>sort</code> command for a CSV file with no labels, and an experimental lookup that takes labelled rows as examples"]], "Release history")}
<p class="fine" style="margin-top:12px">There is no 0.3.1 and no 0.4.0. <a href="{BLOB}CHANGELOG.md">Changelog</a></p></div>''', "alt", "maintenance", "Maintenance, security and releases")
            + section(tb + f'<p class="measure" style="margin-top:20px">We also tested on SQuAD 2.0, NaturalBench, POPE, ESC-50 and Speech Commands. The licence notices for third-party weights, data and code in the repository are in the <a href="{BLOB}NOTICE">NOTICE file</a>.</p><p class="measure">{TEACHER} {SD_IS} {JEVBENCH_IS}</p>', "", "credits", "Built on")
            + section('''<div class="two"><div class="stack"><p>Sparrow Decider is an open source set of small AI models that answer fixed questions, such as which team should get a support ticket, with a probability for each answer. They run on a CPU, and the smallest run on a microcontroller. They work beside large language models. Vivek Raja makes it.</p><p class="fine">Please do not call it the first, the only or the fastest of its kind. We have not shown any of those.</p></div>
<ul class="plain"><li><a href="/assets/img/wordmark-on-light.svg" download>Wordmark for light pages, SVG</a></li><li><a href="/assets/img/wordmark-on-dark.svg" download>Wordmark for dark pages, SVG</a></li><li><a href="/assets/img/wordmark-mono-ink.svg" download>One-colour wordmark, SVG</a></li><li><a href="/assets/img/mark-512.png" download>Bird mark, PNG, 512 px</a></li></ul></div>''', "alt", "press", "For writers")
            + section(f'''<div class="cols"><div class="ruled"><h3>This website</h3><p>It sets no cookies, has no trackers and loads nothing from other companies. If you switch between light and dark, that choice is kept in your browser.</p><p>The demo downloads each model once, when you press Ask. In our test no request carried the text typed into it.</p></div><div class="ruled"><h3>The open source package</h3><p>The model runs inside your own program. The text you judge is not sent anywhere unless you point it at a server. There is no usage reporting.</p></div></div>''', "", "privacy", "Privacy")
            + next_step("Want to talk?", "/contact/", "Contact"))
    P["about/"] = page("about/", "About: who makes it and what it builds on | Sparrow Decider", "Sparrow Decider is made by Vivek Raja, AWS AI Hero, on open source work credited here. Press files and privacy.", body)


def contact():
    ways = [("Get help", "Ask in public so the answer helps the next person. Remove private data first.", REPO + "/issues", "Open an issue"),
            ("Correct a number", "If a result looks wrong or you have a like-for-like test, we want to see it.", REPO + "/issues", "Open an issue"),
            ("Share what you built", "Show a use, ask a question or suggest an idea.", REPO + "/discussions", "Join the discussions"),
            ("Write about it", "Logos and a short description are ready to use.", "/about/#press", "Open the press files")]
    body = (pagehead("Ask on GitHub", f'The person who builds Sparrow reads every issue. <a href="{REPO}/issues">Open an issue</a> or <a href="{REPO}/discussions">start a discussion</a>.')
            + section('<div class="cols">' + "".join(f'<div class="ruled"><h2 style="font-size:1.375rem">{t}</h2><p>{d}</p><p><a href="{h}">{l}</a></p></div>' for t, d, h, l in ways) + "</div>")
            + section(f'''<div class="two"><h2>Report a security problem</h2><div class="stack"><p>Do not put the details in a public issue. <a href="{REPO}/issues">Open an issue</a> that says only that you have a security report, and we will arrange a private way to send it.</p><p>You can also write to <a href="{mail("Security report")}">{MAIL}</a>. If you get no reply within three days, use the issue.</p></div></div>''', "alt", "security")
            + section(f'<div class="two"><h2>In a report, include</h2><ul class="plain"><li>The text, the question and the answers you gave it</li><li>What it answered, and what you expected</li><li>The output of <code>pip show sparrow-decider</code></li></ul></div>'))
    P["contact/"] = page("contact/", "Contact | Sparrow Decider", "Get help, correct a number, share what you built or report a security problem. GitHub issues are the main way to reach us.", body)


def missing():
    opts = [("home", .31), ("docs", .30), ("models", .20), ("somewhere else", .19)]
    body = f'''<section class="hero night"><div class="wrap" style="display:block"><h1>We could not find that page</h1><p class="lead" style="margin-block:20px 32px">The address may be old or mistyped. These are the pages people usually want.</p>
<div class="cols c3"><div class="ruled hot"><h2 style="font-size:1.5rem"><a href="/">Home</a></h2><p>What it is, with a live demo</p></div><div class="ruled"><h2 style="font-size:1.5rem"><a href="/quickstart/">Quickstart</a></h2><p>One install, then a first answer</p></div><div class="ruled"><h2 style="font-size:1.5rem"><a href="/guide/">Guide</a></h2><p>Questions, cut-offs and fixes</p></div></div></div></section>'''
    P["404.html"] = page("404.html", "Page not found | Sparrow Decider", "That page does not exist.", body, noindex=True)


def build_all():
    for f in (home, use_cases, models, server, tools, how, benchmarks, limits, quickstart, pricing, guide, faq, about, contact, missing):
        f()
    return P
