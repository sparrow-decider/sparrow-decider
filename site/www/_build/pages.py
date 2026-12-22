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
REPLAY = "The 0.853 is Bedrock's choice of model replayed on the same direct answers we scored. As it answered, it scored 0.847."
PCTL = "p50 means half the requests finished within that time. p95 means 95 in 100 did."


def mail(subject, body=""):
    from urllib.parse import quote
    return f"mailto:{MAIL}?subject={quote(subject)}" + (f"&amp;body={quote(body)}" if body else "")


KIT_ALT = "The kit, in development: larger decision models for text, documents, images and audio, on a GPU in your own cloud account."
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
    return section(f'<div class="cells n{len(cells)}">{out}</div><p class="weak">It is weak at general yes/no questions and on unfamiliar subjects. <a href="/limits/">See where it fails</a></p>', "alt", "numbers", "What we measured")


def cutoff_picture():
    """600 dots. On the benchmarks page."""
    return f'''<div class="dots kept two w75" id="unsure" style="margin-block:48px"><div class="stack">{dots()}<p class="key"><span>Right</span><span class="wr">Wrong</span></p><p class="fine state" aria-live="polite">Shown with the 0.9 cut-off. The faded dots go to your LLM or a person.</p></div>
<div class="stack"><h3>A cut-off catches the unsure ones</h3><p>At a cut-off of 0.9 it answers 72 of 600 and is right on 70. The other 528 go to your LLM or a person. With no cut-off it answers all 600 and is right on 300.</p><p class="js-only"><button class="btn slim" type="button">Show with no cut-off</button></p>
<p class="fine">sparrow-nano-general on 600 Amazon MASSIVE requests, 18 subjects it was not trained for. Each dot is one request. Dots are grouped by result; their position means nothing else.</p></div></div>'''


# Only jobs that a published model or a working example covers today.
JOBS = [("Sort a message", "/use-cases/#route"), ("Pick a tool", "/quickstart/#laptop"), ("Send unsure cases to a person", "/quickstart/#cutoff"),
        ("Act on sensor data", "/models/nano/#robot"), ("See all the models", "/models/")]


FAMILY = [("pico", "About 2 KB a question", "Reads sensor values", "Runs on a microcontroller", "Its questions are fixed when you compile it."),
          ("nano", "2.2 MB, or 1.11 MB for robots", "Reads text, or text with sensor readings", "Runs on an ESP32-S3 or a CPU", "Included in the package."),
          ("micro", "7.6 MB", "Reads text", "Runs on a CPU", "Separate download."),
          ("tiny", "17.9 MB", "Reads text", "Runs on a CPU", "Separate download."),
          ("small", "47 MB", "Reads text", "Runs on a CPU", "Separate download.")]


CPU_MS = {n: f'{FACTS[f"edge.cpu.{n}_general"]["value"]} ms' for n in ("nano", "micro", "tiny", "small")}
CPU_NOTE = f"Times are medians for one question with four answers and an 11-word message, on one core of an Intel Xeon 8488C (AWS c7i.large). One run on one machine, no network, version 0.2.0. <a href='{BLOB}bench/results/server-cpu-c7i-large.json'>Result file</a>."
CPU_FACTS = ["edge.cpu.nano_general", "edge.cpu.micro_general", "edge.cpu.tiny_general", "edge.cpu.small_general"]


def family():
    uses(*CPU_FACTS)
    uses("edge.size.pico", "edge.size.nano-general", "edge.size.nano-robot", "edge.size.micro-general", "edge.size.tiny-general", "edge.size.small-general")
    li = "".join(f'<li>{icon("models-" + n)}<h3><a href="/models/{n}/">{n}</a></h3><p class="size">{s}</p>{f"<p>{CPU_MS[n]} on one server core</p>" if n in CPU_MS else ""}<p>{r}</p><p>{w}</p><p class="muted">{x}</p></li>' for n, s, r, w, x in FAMILY)
    return (f'<ul class="family">{li}<li class="kit">{icon("models-omni")}<h3><a href="/kit/">The kit</a></h3><p><span class="tag">In development</span></p>'
            '<p>Larger models, built on Google Gemma 4 open weights</p><p>Reads text, then documents, images and audio</p><p>Runs on a GPU in your own cloud account</p></li></ul>')


def first_answer():
    note = f'<p class="muted">The bundled model is a 2.2 MB file. This ran with version {CONF["released_version"]} from PyPI.</p>'
    http = snip("serve", "Terminal 1: start a local server") + snip("http", "Terminal 2: ask it") + '<p class="muted">The local server has no login. Keep it on your own machine. A timing field is left out of the output shown.</p>'
    return tabs("Ways to run it", [
        ("python", "Python", code(CONF["install"], "bash", "Terminal") + snip("first", "first.py") + note),
        ("cli", "Command line", snip("cli", "Terminal") + '<p class="muted">A timing field is left out of the output shown.</p>'),
        ("http", "HTTP", http)])


def home():
    uses("edge.demo.refund", "edge.size.nano-general", "edge.cpu.nano_general", "edge.unsure.intent", "edge.pkg.size", "loss.edge.massive", "loss.edge.yesno", "built.ezhuthu.rank")
    jobs = "".join(f'<li><a href="{u}">{j}</a></li>' for j, u in JOBS)
    figures = "".join(f'<li><b>{f["big"]}</b> {f["text"]}</li>' for f in STRIP["first_screen"])
    hero = f'''<section class="hero night"><div class="wrap">
<div class="hero-copy"><h1>Small models for the small decisions in your software</h1>
<p class="lead">Your software keeps asking the same small questions. Sparrow picks from the answers you write, inside your own program, and gives each a probability, so unsure cases can go to an LLM or a person.</p>
<div class="row"><a class="btn main" href="#try">Try it here</a>{install_button()}</div></div>
<div class="stage" data-play><p class="msg">{MSG}</p><p class="ask">{Q}</p>
{wire(REFUND, "refunds", MSG + " " + Q, hero=True)}
<p class="fine cap">One example from sparrow-nano-general.</p></div>
<div class="jobs" id="tiers"><h2>Six open decision models. Pick a job</h2><ul>{jobs}</ul></div>
<div class="figures"><ul>{figures}</ul><p class="fine">{STRIP["first_screen_note"]} <a href="#numbers">Conditions</a></p></div>
</div></section>'''
    recorded = f'''<div class="panelbox stack"><p class="small muted">Recorded results. The live demo needs JavaScript; the same model runs on your computer after <code>{CONF["install"]}</code>.</p>
<p class="msg">{MSG}</p>{wire(REFUND, "refunds", MSG)}<p class="msg">"I need to get to Delhi on Monday morning"</p>{wire(DELHI, "calendar", "I need to get to Delhi on Monday morning.")}
<p>The second answer is wrong. The right one was flights. A cut-off of 0.70 passes it on; 0.60 would have accepted it.</p></div>'''
    demo = section(f'<div class="head"><h2>Try your own message</h2><p class="lead">An LLM writes text. A decision model chooses from the answers you give it. This one runs in the page.</p></div>'
                   f'<div id="demo">{recorded}</div>', id_="try")
    swap = section(f'''<div class="swap" id="pico-or-nano"><div class="stack before"><h3>Before</h3>{snip("before", "Illustrative: an LLM call for one word")}</div>
<div class="stack after"><h3>After</h3>{code(CONF["install"], "bash", "Terminal")}{snip("teams", "tickets.py", outlabel="Three single examples through team_for()")}
<p class="fine">Run for this page with version {CONF["released_version"]} from PyPI. <code>ask_llm</code> is your own function; here it was a stand-in that returns its name. You need Python 3.10 or newer.</p></div>
<div class="stack simpler"><h3>What gets simpler</h3><ul class="plain"><li><strong>No reply to parse.</strong> The answer is always one from your list.</li><li><strong>No retry for a made-up label.</strong></li><li><strong>A number your code can test.</strong> Choose the cut-off on your own examples.</li><li><strong>No network call</strong> for the tickets it keeps.</li><li><strong>No training to add a team.</strong> Add a line and ask again.</li></ul><p><a class="btn" href="/quickstart/">Open the quickstart</a></p><p class="small">Want a finished job? <a href="/use-cases/#support-desk">Sort a support inbox</a></p></div></div>''',
                   "night", "code", "Before you call an LLM", "An LLM call for one word also needs a parser and a plan for replies that do not fit.")
    other = section('''<ul class="plain cols">
<li><strong>General yes/no questions.</strong> Every small model is near chance on the 74 we tested. Use a larger model or an LLM.</li>
<li><strong>Subjects it was not trained for.</strong> The small models get 0.37 to 0.67 right on 18-way routing; the open 2B model gets 0.86. Set a cut-off and send the rest to an LLM.</li>
<li><strong>One question that never changes, with plenty of labelled examples.</strong> Train a classifier.</li><li><strong>Few, exact rules.</strong> Use plain code. <strong>Writing or long reasoning.</strong> Use an LLM.</li></ul>
<p style="margin-top:24px"><a href="/limits/">All known limits</a></p>''' + (f'<p class="small">Already using Jev? <a href="{COMPARE_JEV}">What is different here</a></p>' if COMPARE_JEV else ""), "", "limits", "When to use something else")
    built = section(f'''<div class="cols"><div class="ruled stack small"><h3>Ezhuthu: lost letters in Tamil inscriptions</h3>
<p>A fine-tuned 2B model picks which suggested letters fit a damaged gap, or says none do. A Claude model makes the suggestions.</p>
<p class="fine">On 413 gaps it had not seen, it picked the editors' text 226 times. That text was among the three suggestions in only 249. Before fine-tuning it picked it 172 times. Training texts: <a href="https://dharmalekha.info">DHARMA project</a> editions, mostly under CC BY-SA 4.0. Check those terms before you reuse the model.</p>
<p><a class="nw" href="https://ezhuthu.sparrowdecider.com">Open Ezhuthu</a> &nbsp; <a class="nw" href="{HF}/ezhuthu-sparrow-decider-2b">See the model</a></p></div>
<div class="ruled stack small"><h3>A drone demo</h3><p>A tiny model suggests continue, hold, land or abort from five readings.</p>
<p class="fine">On 12,000 simulated states it matches its written rules on 11,958. Of the misses, 9 are less severe than the rules and 33 more severe. Tested on a computer. Not a safety system.</p>
<p><a class="nw" href="https://drone.sparrowdecider.com">See the drone project</a></p></div></div>
<div class="muted stack" id="get-started" style="margin-top:36px;gap:4px"><p id="on-chip">Building a robot or a small device? The smallest models also run on a microcontroller. <a class="nw" href="/quickstart/#esp32">Read the device guide</a></p>
<p>Larger models for documents, images and audio are <a class="nw" href="/kit/">in development</a>.</p></div>''', "alt", "built", "Built with Sparrow")
    uses("built.drone.rules")
    ld = {"@context": "https://schema.org", "@type": "SoftwareSourceCode", "name": "Sparrow Decider", "url": CONF["site"], "codeRepository": REPO,
          "description": "Small open source models that run inside your own program, pick from the answers you allow and give each one a probability.", "programmingLanguage": ["Python", "C"],
          "license": "https://www.apache.org/licenses/LICENSE-2.0", "author": {"@type": "Person", "name": "Vivek Raja"}}
    P[""] = page("", "Sparrow Decider: small models for small decisions",
                 "An open source model that picks from the answers you allow, such as which team gets a ticket, and gives each a probability. Runs inside your own program.",
                 hero + demo + swap + results() + other + built, og_alt="Customer message about a double charge. Sparrow picks refunds with probability 0.98 from flights, refunds, weather and calendar.",
                 extra=f'<link rel="stylesheet" href="{asset("demo/demo.css")}">\n<script type="application/ld+json">{json.dumps(ld)}</script>\n',
                 module='<script type="module">import { mountDemo } from "/assets/demo/demo.js"; mountDemo(document.getElementById("demo"), { openSetup: false });</script>\n')


# =============================================================== use cases
def job(n, title, status, ok, before, after, evidence, honest, extra=""):
    return f'''<article class="stack" id="{n}" style="gap:24px"><div class="stack" style="gap:8px"><p><span class="tag{" ok" if ok else ""}">{status}</span></p><h2>{title}</h2></div>
<div class="cols"><div class="ruled"><h3>Before</h3><p>{before}</p></div><div class="ruled hot"><h3>After</h3><p>{after}</p></div></div>{extra}
<div class="measure stack"><p><strong>What we measured.</strong> {evidence}</p><p class="note">{honest}</p></div></article>'''


def use_cases():
    uses("edge.unsure.domain", "edge.size.pico", "edge.pico.rules", "edge.esp32.pico.pick", "edge.esp32.pico.probs", "docs.exact", "docs.squad.f1.small")
    a = job("route", "Send a request to the right tool or team", "Works today, open source", True,
            'Every message goes to an LLM with a prompt that ends "reply with one word", and your code parses the reply.',
            "One question, a list of teams, and an answer with a probability. When the probability is low, your code asks the LLM.",
            fact("edge.unsure.domain") + " These were 18 subjects it was not trained for.",
            "Accept the sure answers and pass the rest on. On subjects it was not trained for, most of them will be passed on.",
            f'<div class="panelbox stack"><p class="msg">"I need to get to Delhi on Monday morning"</p><p class="ask">{Q}</p>{wire(DELHI, "calendar", "I need to get to Delhi on Monday morning.")}<p>This one is wrong: the answer was flights. A cut-off of 0.70 sends it to your LLM. A cut-off of 0.60 would have accepted the mistake.</p></div>'
            f'<p><a class="btn" href="/quickstart/#laptop">Try it on your computer</a></p>')
    b = job("device", "Decide on the device, from sensor values", "Works today, open source", True,
            "If-statements that grow with every new sensor, or a call to a server the robot may not reach.",
            "You describe the sensors, rules and questions in a file. A compiler turns each question into about 2 KB of C.",
            f'{fact("edge.pico.rules")} {fact("edge.esp32.pico.pick")} It takes 14.3 microseconds when it also returns the probabilities. The 600 held-out states are simulated, and the timing comes from one ESP32-S3 board.',
            "If your rules are few and exact, keep the if-statements. They will be right every time. Never use a learned model as the only safety stop.",
            f'<div class="panelbox stack"><p class="msg">battery 6%, obstacle 7.0 m, goal 30 m, path clear</p><p class="ask">What should the robot do next?</p>{wire(ROVER, "dock", "Battery 6%, obstacle 7.0 m, path clear.")}<p class="fine">One example from sparrow-pico-rover-v1.1, a compiled model.</p></div>'
            f'<p><a class="btn" href="/models/pico/">See how pico is compiled</a></p>')
    c = job("documents", "Pull a field out of a document", "In development", False,
            "An LLM returns the invoice number as free text, and that number may not appear in the document.",
            "The model picks a piece of the original document, so the answer is always text that is in it. It can still be the wrong piece.",
            SQUAD + " The small model took 74 ms per question (p50). One A100, one question at a time, no fine-tuning.",
            "The small model is weaker when the answer is in the text. Test it on your documents before you rely on it.")
    d = job("llm-choice", "Choose between a cheap and a strong LLM", "In development", False,
            "Every prompt goes to the strong model.", "A decision model scores the prompt first, and your code picks the LLM. It needs tuning on your own prompts.",
            fact("route.bedrock.tie") + " " + REPLAY, "Try a rule on prompt length first.")
    e = job("agent-actions", "Check an agent's action before it runs", "Not tested", False,
            "The agent runs the command, or a person approves everything.", 'Each action gets a question, such as "allow, or ask a person?", and only the doubtful ones wait.',
            "Nothing yet. We have no accuracy result for this job, so we show no example output.",
            "Do not use the small open source models for this. Keep hard rules for commands that must never run.")
    sd = json.loads((SITE / "content/support-desk.json").read_text())
    ex = sd["example"]
    uses(*sd["facts"], *sd["table_facts"], *([ex["fact"]] if ex else []))
    shown = (f'<p class="msg">"{ex["message"]}"</p><p>The ready-made sample model picks <strong>{ex["team"]}</strong>, {ex["probability"]}, from ten teams. One example.</p>' if ex else "") + f'<p>{sd["ready"]}</p>'
    desk = job("support-desk", "Sort a support inbox", "Works today, open source", True, sd["before"], sd["after"],
               " ".join(map(fact, sd["facts"])), sd["honest"],
               '<div class="two"><div>' + table(sd["table_head"], sd["table"], sd["table_title"]) + f'</div><div class="stack">{shown}'
               f'<p><a class="btn" href="{DESK}">Set it up</a></p><p><a href="{BLOB}examples/support-desk/evaluation/RESULTS.md">Results and limits</a><br><a href="{COMPARE_JEV}">Already using Jev?</a></p></div></div>'
               f'<p class="fine">{sd["note"]}</p>')
    poor = section('''<div class="cols"><ul class="plain"><li><strong>Writing, summarising or long reasoning:</strong> an LLM</li><li><strong>Exact rules:</strong> plain code</li><li><strong>General yes/no judgement:</strong> a larger model or an LLM</li></ul>
<ul class="plain"><li><strong>One question that never changes, with plenty of labelled examples:</strong> a trained classifier</li><li><strong>Low volume, and data that may leave your systems:</strong> a hosted LLM or decision API</li><li><strong>Credit, health, jobs or liberty:</strong> a person decides</li></ul></div><p style="margin-top:28px"><a href="/limits/">Read the limits in full</a></p>''', "night", "poor-fit", "When to use something else")
    body = (pagehead("Six decisions software makes again and again", "Three of them work today with the open source package. The other three are in development or untested, and say so.")
            + section(desk) + section(a, "alt") + section(b) + section(c, "alt") + section(d) + section(e, "alt") + section('''<div class="cols c3">
<div class="ruled hot"><h3>It runs inside your own program</h3><p>Install one package and call it like any other function. The model comes with it, so a question needs no server, key, account or network.</p><p>Use it in a web app, a support inbox, an agent, a data pipeline, a form or a command-line tool.</p></div>
<div class="ruled hot"><h3>It can tell you when to ask for help</h3><p>Every answer has a probability. You choose the cut-off. Your code acts on the answers above it and sends the rest to an LLM or a person.</p><p><a href="/benchmarks/#unsure">See what a cut-off does to 600 requests</a></p></div>
<div class="ruled hot"><h3>You can change the answers without training</h3><p>Add a team or reword an answer in your code, then ask again. You can start with no labelled data and no training step.</p><p>In our intent test, the 544 questions were ones it was never trained on.</p></div></div>''',
                      "", "reasons", "Three reasons to use a decision model") + section('''<ul class="plain"><li><strong>You can list the answers.</strong> Which team, which category, which tool.</li><li><strong>Your software asks often,</strong> and you want the answer inside your own systems.</li><li><strong>A wrong answer can be caught</strong> by a cut-off, a second check or a person.</li><li><strong>You have real examples</strong> to test it on before you rely on it.</li></ul>''', "alt", "good-fit", "When to use it") + poor
            + next_step("Does one of these look like yours?", "/quickstart/", "Get a first answer"))
    P["use-cases/"] = page("use-cases/", "Use cases: support inbox, routing, devices | Sparrow Decider", "Six decisions a small model can take, what we measured for each, and which ones work today.", body, "og-use-cases.png", "Sparrow takes small decisions; your LLM keeps writing and hard reasoning.")


# =============================================================== models
CHOOSER = {
    "pico": {"name": "sparrow-pico", "why": "Your inputs are sensor values and the questions are known when you build. Pico compiles each question into about 2 KB of C.", "go": "Compile a decision with pico", "href": "/models/pico/"},
    "nano-robot": {"name": "sparrow-nano-robot", "why": "It reads readings such as \"battery: 6%\" as values, and you can change the question at any time. Included in the package.", "go": "Use nano", "href": "/models/nano/#robot"},
    "nano-general": {"name": "sparrow-nano-general", "why": "It is the text model we have run on an ESP32-S3. Included in the package.", "go": "Use nano", "href": "/models/nano/"},
    "text-computer": {"name": "sparrow-nano-general, then compare", "why": "Start with nano because it is already in the package. Then try micro or small on the same examples and keep whichever does better.", "go": "Start with nano", "href": "/models/nano/"},
    "kit": {"name": "The kit, in development", "why": "The open source models do not read documents, images or audio. Larger models that do are being built for a GPU in your own cloud account.", "go": "See what the kit will do", "href": "/kit/"}}


def radios(name, legend, opts):
    return f'<fieldset><legend>{legend}</legend>' + "".join(f'<label><input type="radio" name="{name}" value="{v}"{" checked" if i == 0 else ""}><span>{t}</span></label>' for i, (v, t) in enumerate(opts)) + "</fieldset>"


def models():
    choose = f'''<form class="chooser panelbox js-only" id="chooser"><div class="cols c4">
{radios("input", "What does it read?", [("text", "Text"), ("sensors", "Sensor values"), ("both", "Text and sensor values"), ("media", "Documents, images or audio")])}
{radios("place", "Where does it run?", [("computer", "A computer or server"), ("chip", "A microcontroller")])}
{radios("change", "Will the questions change after you build?", [("yes", "Yes, or not sure"), ("no", "No")])}
<output aria-live="polite" class="ruled hot"></output></div></form><script type="application/json" id="chooser-data">{json.dumps(CHOOSER)}</script>
<noscript>{table(["You have", "Use"], [["Sensor values, and questions fixed at build time", '<a href="/models/pico/">pico</a>'], ["Text with sensor readings", '<a href="/models/nano/#robot">nano-robot</a>'], ["Text", '<a href="/models/nano/">nano-general</a>, then compare with micro and small'], ["Documents, images or audio", '<a href="/kit/">The kit</a>, in development']], "Which model to use")}</noscript>'''
    comp = table(["Model", "Refund message", "Delhi message"],
                 [["nano-general", "refunds, 0.98", "calendar, 0.68. Wrong"], ["micro-general", "refunds, 0.98", "weather, 0.54. Wrong"], ["tiny-general", "refunds, 0.89", "weather, 0.56. Wrong"], ["small-general", "refunds, 0.95", "weather, 0.69. Wrong"]], "Two messages through four models")
    body = (pagehead("Pick the smallest model that does your job", "The open source models go from about 2 KB to 47 MB. Each one takes a question and a list of answers, and gives every answer a probability.")
            + section(choose, "", "which", "Three questions to find yours") + section(family() + f'<p class="fine" style="margin-top:32px">{CPU_NOTE} nano-general is the nano model timed. A message of about 180 words takes 1.29 ms with nano, 1.16 ms with micro, 112 ms with tiny and 336 ms with small.</p>', "alt", "family", "The models")
            + section(f'''<div class="two"><div class="stack"><p class="lead">We sent the same two messages to all four general text models. All four got the refund right. All four got "I need to get to Delhi on Monday morning" wrong; the answer was flights.</p><p>These are two examples, run with version 0.2.0. They say nothing about accuracy on your data, and they show why you should test two sizes and keep a cut-off.</p></div>{comp}</div>''', "", "compare", "A bigger model can miss too")
            + section(f'''<div class="two" id="model-card"><div class="stack"><p>Nano comes with the package. For micro, tiny and small, download one file and load it by name.</p><p><a href="{HF}">All models on Hugging Face</a><br><a href="{BLOB}docs/models.md">Model card</a></p></div>{snip("get_micro", "Terminal")}</div>''', "alt", "download", "Download")
            + next_step("Get a first answer on your own message.", "/quickstart/", "Open the quickstart"))
    P["models/"] = page("models/", "Models from 2 KB to 47 MB | Sparrow Decider", "Five sizes of open source decision model, how long each takes on a server core, and how to choose one.", body, "og-models.png", "The open source text models: nano, micro, tiny and small, with the size and time of each.")

    def one(tier, title, lead, spec, sections):
        dl = "".join(f'<div class="ruled"><h3>{k}</h3><p>{v}</p></div>' for k, v in spec)
        i = [f[0] for f in FAMILY].index(tier)
        nav = " ".join(f'<a href="/models/{f[0]}/"{" aria-current=page" if f[0] == tier else ""}>{f[0]}</a>' for f in FAMILY)
        bigger = FAMILY[i + 1][0] if i < 4 else None
        b = (pagehead(title, lead, f'<a href="/models/">Models</a> / {tier}') + section(f'<h2 class="sr">At a glance</h2><div class="cols c4">{dl}</div>', "alt") + "".join(sections)
             + section(f'<div class="next"><p class="row" aria-label="Other models">Other sizes: {nav} <a href="/kit/">the kit</a></p><div class="row"><a class="btn main" href="/quickstart/">Open the quickstart</a>' + (f'<a class="btn" href="/models/{bigger}/">Next size up: {bigger}</a>' if bigger else '<a class="btn" href="/kit/">Next: the kit</a>') + "</div></div>", "alt"))
        P[f"models/{tier}/"] = page(f"models/{tier}/", f"sparrow-{tier} | Sparrow Decider", re.sub("<[^>]+>", "", lead)[:158], b, "og-models.png", "The open source text models: nano, micro, tiny and small, with the size and time of each.")

    uses("edge.size.pico", "edge.esp32.pico.pick", "edge.esp32.pico.probs", "edge.pico.rules", "edge.esp32.nano_general", "edge.esp32.nano_robot", "edge.esp32.agree", "edge.robot.total", "edge.robot.nav", "loss.edge.jevbench", "loss.edge.massive", "loss.edge.yesno", "loss.edge.speed_tradeoff")
    good_bad = lambda g, l: f'<div class="cols"><div class="ruled hot"><h3>A result in its favour</h3><p>{g}</p></div><div class="ruled"><h3>A result against it</h3><p>{l}</p></div></div>'
    mit = "Code Apache-2.0. Weights derived from potion-base-8M by MinishLab, MIT"
    ettin = "Code Apache-2.0. Weights derived from the Ettin encoders by Johns Hopkins CLSP, MIT"
    one("pico", "pico turns a decision into about 2 KB of C", "Describe your sensors, your rules and your questions. A compiler writes one small C function for each question, with no dependencies.",
        [("Size", "About 2 KB a question. The five-answer rover question holds 501 numbers."), ("Reads", "Sensor numbers, flags and fixed choices. It does not read text."), ("Runs on", "A microcontroller, or anything with a C compiler."), ("Licence", "Code Apache-2.0. You train the weights for your own device.")],
        [section(compile_picture(), "", "compile", "From a description to a C file"),
         section(good_bad(fact("edge.pico.rules") + " One example, simulated states. On the charging question it was 99.2% against 99.0%.", "It answers only the questions it was compiled for, and it is no better than the model that taught it, the public Strands Decider 2B. If your rules are few and exact, if-statements will be right every time."), "alt", "", "How good is it?")
         + section(f'''<div class="two"><div class="stack"><p>{fact("edge.esp32.pico.pick")} That time is for the top answer alone. {fact("edge.esp32.pico.probs")}</p><p class="fine">One ESP32-S3 board at 240 MHz, 256 checks on the chip.</p></div>{bars("Rover question on an ESP32-S3, in microseconds", [("Top answer only", 9.3, "9.3 &micro;s", True), ("With probabilities", 14.3, "14.3 &micro;s", True)])}</div>''', "", "", "How long it takes"),
         section(f'''<div class="stack" style="gap:28px"><div class="two"><div class="stack"><h3>1. Describe the device</h3><p>List what your firmware measures, the rules in plain words, and the questions.</p></div>{snip("pico_spec", "greenhouse.json")}</div>
<div class="two"><div class="stack"><h3>2. Sample, label and build</h3><p>The compiler samples states, a larger open model labels them, and the build step writes the C header. The labelling step downloads the open {TWO_B} model and is best done on a GPU.</p><p class="fine">We ran the first command for this page. The other two were not run here.</p></div>{snip("pico_build", "Terminal, from a clone of the repository")}</div>
<div class="two"><div class="stack"><h3>3. Call it</h3><p>You get one function for each question.</p><p><a href="{BLOB}docs/quickstart/pico.md">Full pico guide</a></p></div>{snip("pico_c", "main.c")}</div></div>''', "alt", "how", "Compile your own")])
    one("nano", "nano is the model inside the package", "Two models come inside the Python package. One is for general text, the other for robots and sensor readings.",
        [("Size", "nano-general 2.2 MB. nano-robot 1.11 MB."), ("Reads", "Short text in English. The robot model also reads lines such as battery: 6%."), ("Runs on", "Any CPU, and an ESP32-S3 microcontroller."), ("Licence", mit)],
        [section(f'<div class="two w57"><div class="stack"><p class="lead">Ask any question you like at any time. It reads the first 512 tokens, which is roughly 350 to 400 English words, and warns when it drops the rest.</p><p><a href="{HF}/sparrow-nano-general">nano-general on Hugging Face</a></p></div>{snip("first", "first.py")}</div>', "", "general", "nano-general, for text"),
         section(f'<div class="two w57"><div class="stack"><p class="lead">It pairs each reading with its name, so "battery: 6%" and "obstacle: 6 m" do not look alike.</p><p>In the third case the path is clear and the model is still unsure, at 0.43. Decide what your robot does when that happens.</p><p><strong>Send every reading in the example, one on each line.</strong> A missing reading can give <a href="/limits/#missing-reading">a wrong answer with a high probability</a>. If your sensors never change, <a href="/models/pico/">try pico first</a>.</p><p><a href="{HF}/sparrow-nano-robot">nano-robot on Hugging Face</a></p></div>{snip("robot", "robot.py")}</div>', "alt", "robot", "nano-robot, for readings"),
         section(good_bad(f'{fact("edge.esp32.nano_general")} {fact("edge.esp32.nano_robot")} One board, 155 questions.', f'{fact("loss.edge.jevbench")} {fact("loss.edge.yesno")} JevBench figures are our own local scoring, not leaderboard scores.').replace("<h3>A result in its favour</h3><p>", f'<h3>A result in its favour</h3><p>{fact("edge.cpu.nano_general")} {CPU_NOTE}</p><p>')
                 + f'<p class="measure" style="margin-top:32px">{fact("edge.robot.nav")} {fact("edge.robot.total")} We wrote that test ourselves, and one question is worth 1.8 points.</p>', "", "", "What we measured")])
    for tier, how, lead in (("micro", "Like nano, it averages word meanings and ignores word order. It keeps the full vocabulary, so it knows more words.", "micro keeps a larger vocabulary than nano, in a 7.6 MB file. It runs on a CPU."),
                            ("tiny", "It is an encoder, so it reads words in order. That sets it apart from nano and micro, and makes it slower.", "tiny is the smallest of our models that reads words in order. It is a 17.9 MB file and runs on a CPU."),
                            ("small", "It is an encoder with twice the parameters of tiny. It reads words in order.", "small is the largest open source model we make, at 47 MB. It runs on a CPU.")):
        base = mit if tier == "micro" else ettin
        size = {"micro": "7.6 MB", "tiny": "17.9 MB", "small": "47 MB"}[tier]
        one(tier, {"micro": "micro knows more words than nano", "tiny": "tiny reads words in order", "small": "small is the largest open source size"}[tier], lead,
            [("Size", size), ("Reads", "Text in English."), ("Runs on", "A CPU. No GPU needed."), ("Licence", base)],
            [section(f'<div class="two w57"><div class="stack"><p class="lead">{how}</p><p>Download the file once, then load it by name. <a href="{HF}/sparrow-{tier}-general">See it on Hugging Face</a>.</p></div><div class="stack">{snip("get_" + tier, "Terminal")}{snip("use_" + tier, "first.py")}</div></div>', "", "", "Use it"),
             section(f'<div class="measure stack"><p>{fact("loss.edge.massive")}</p><p>{fact("loss.edge.yesno")}</p><p>The per-model scores are in the <a href="{BLOB}bench/RESULTS.md">result tables</a>. </p><p>{fact("edge.cpu." + tier + "_general")} {CPU_NOTE}</p></div>', "alt", "", "What we measured")])


def compile_picture():
    rows = ["battery: 0 to 100%", "front obstacle: distance in metres", "path: clear or blocked", "Rule in plain words: go back and charge when the battery is low", "Question: what should the robot do next?"]
    return f'''<div class="compile" id="compile-pic" data-play><ul aria-label="What you write">{"".join(f"<li style=--i:{i}>{r}</li>" for i, r in enumerate(rows))}</ul><div class="via" aria-hidden="true"></div>
<div class="file"><b>sparrow_pico_rover.h</b>One C function for each question, about 2 KB each. No libraries, no network.</div></div>
<p class="js-only" style="margin-top:20px"><button class="btn slim" type="button" data-replay="#compile-pic">Play it again</button></p>'''


# =============================================================== kit
def kit():
    uses("kit.l40s.c1.p50", "kit.l40s.c8.p95", "kit.l40s.c32.p95", "loss.kit.1k", "loss.kit.mixed", "docs.squad.f1.small", "docs.squad.unanswerable", "image.pope", "audio.speech.choice", "audio.sound.choice", "loss.media.queue", "loss.audio.conf")
    kinds = [("modalities-text", "Text", "Measured on our server, on rented GPUs."), ("modalities-document", "Documents", "Measured on our server, with an open source extraction recipe."),
             ("modalities-image", "Images", "Measured on the open model's Python code. Our server's support is not tested yet."), ("modalities-audio", "Audio", "Measured on the open model's Python code. Our server's support is not tested yet.")]
    k = '<div class="cols c4">' + "".join(f'<div class="ruled">{icon(i).replace("<svg ", "<svg width=40 height=40 ")}<h3>{t}</h3><p>{d}</p></div>' for i, t, d in kinds) + "</div>"
    speed = f'''<div class="two"><div class="stack">{bars("95 in 100 requests finished within (p95)", [("8 at once, short requests, 200 a second", 40.5, "40.5 ms", True), ("32 at once, short requests, 240 a second", 134.5, "134.5 ms", True), ("8 at once, about 1,300 tokens each", 166, "166 ms", True), ("Mixed long and short, 50 a second", 260, "260 ms", True)])}</div>
<div class="stack"><p>One at a time, a short request takes 11.7 ms at the median. A short request here is four questions about roughly 314 tokens.</p><p>Long requests hold up short ones. If your traffic mixes both, the last bar is the one to look at.</p><p class="fine">One L40S, one run in December 2026, client on the same machine, so no network time. No repeat run yet. <a href="/benchmarks/#gpu">All GPU results</a></p></div></div>'''
    docs = f'''<div class="two"><div class="stack"><p>For a field such as an invoice number, the method picks a piece of the original document. The answer is always text that is in the document. It can be the wrong piece, or too long.</p><p>{fact("docs.squad.unanswerable")}</p></div>
{table(["Model", "F1 score", "Time per question, p50"], [["Small (Gemma 4 E2B), our server", "70.6", "74 ms"], ["Large (26B-A4B)", "86.4", "Not shown. It ran on a different server"]], "Finding answers in documents")}</div><p class="fine" style="margin-top:16px">F1 goes from 0 to 100 and measures how closely the answer matches the right text. 200 SQuAD 2.0 questions, one A100, one at a time, no fine-tuning.</p>'''
    media = table(["Input", "Question", "Right", "Chance", "Tested on"], [["Photo", "Is this object in the picture?", "83.7%", "50%", "600 questions"], ["Speech", "Which of 10 words was said?", "92.8%", "10%", "400 clips"], ["Everyday sounds", "Which of 5 sounds is this?", "49.5%", "20%", "400 clips"]], "Image and audio accuracy of the open model") + \
        '<p class="fine measure" style="margin-top:16px">These are results of the open Gemma 4 E4B decision model we build on, running open source Python code on one L40S, in one run, without fine-tuning. They are not results of our server. On speech, the model was right more often than its probability suggested, so a cut-off copied from text will be wrong.</p>'
    shot = '<figure class="stack"><img src="/assets/img/console-try.webp" width="1400" height="638" loading="lazy" alt="Console page called Try a decision. A sample message about a double charge has two sentences marked. The answer is billing, 95%, with technical 2%, sales 2% and shipping 0.6%. Labels say Uncalibrated and Preview." style="border-radius:14px;border:1px solid var(--sd-border)"><figcaption class="fine">In development. A real screen from the current build with a sample message, answered by the small open source model. The sample packs have no accuracy result.</figcaption></figure>'
    body = (pagehead("Decision models that run in your own cloud account", "The kit is for teams whose data may not leave, or who need a fixed version they can audit. You cannot install it yet.", '<span class="tag">In development</span>', f'<div class="row" style="margin-top:8px"><a class="btn main" href="/quickstart/">Use the open source models today</a></div>')
            + section(k, "", "inputs", "One question format for four kinds of input", f'The larger models are built on Google Gemma 4 open weights and the open source <a href="{STRANDS}">Strands Decider</a>. We are not affiliated with either team.')
            + section(speed, "alt", "speed", "How it holds up as traffic grows") + section(docs, "", "documents", "Documents") + section(media, "alt", "media", "Images and audio")
            + section(f'<div class="two w57"><div class="stack"><p class="lead">The console lets someone who does not write code try a decision, see which words it rests on, and check it against labelled examples.</p><p>A starter pack is a ready-made set of questions and answers for one job, saved as one signed file. Six exist for the kit. All are previews, and none has been tested for accuracy.</p></div>{shot}</div>', "", "console", "A console and starter packs")
            + section('''<div class="cols"><div class="ruled hot"><h3>How it is designed</h3><ul><li>It runs in your own cloud account.</li><li>The licence is a signed file, checked without a network call.</li><li>It does not report usage to us.</li><li>The text you send is left out of the decision log unless you turn that on.</li></ul></div>
<div class="ruled"><h3>What is missing today</h3><ul><li>Any security certification</li><li>A network test that shows what leaves your account</li><li>A login on the model server. Keep it on a private network</li><li>An outside security review, and stated support hours</li></ul></div></div>
<p class="measure" style="margin-top:32px">These are the answers for a first security review. More are in <a href="/guide/#10-privacy-and-security">the guide</a>. <a href="/contact/#security">How to report a security problem</a>.</p>''', "alt", "security", "Security: what exists and what does not")
            + section(f'<div class="two"><p class="lead">Sparrow Loop, in development: collect corrections from your own traffic, test a new version on cases it has not seen, and switch only when a named person approves.</p><p>An early test with a small model on two public datasets did not meet the bar we had set, so we do not claim that it makes a model better.</p></div>', "night", "loop", "Sparrow Loop")
            + section('''<div class="cols"><ul class="plain"><li>Your volume is low. A GPU costs the same when it is idle.</li><li>Your data may leave your account. A hosted decision API will usually cost less.</li></ul><ul class="plain"><li>Nobody on your team can look after a GPU.</li><li>The small open source models already do the job.</li></ul></div>
<p style="margin-top:28px"><a href="/pricing/">What we can say about price</a></p>''', "", "not-for-you", "When not to use the kit")
            + next_step("The open source models work today.", "/quickstart/", "Get a first answer"))
    P["kit/"] = page("kit/", "For your cloud: the kit, in development | Sparrow Decider", "Larger decision models for text, documents, images and audio, being built to run on a GPU in your own cloud account.", body, "og-kit.png", KIT_ALT)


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
                  + f'<p class="measure" style="margin-top:32px">The text models learned from a larger one. It labelled training examples, and the small models learned from those labels mixed with known answers. {TEACHER}</p>', "alt", "nano", "In three minutes: how text becomes scores")
    three = section(compile_picture() + f'<p class="measure" style="margin-top:28px">When the inputs are sensor values and the questions are fixed, you do not need text at all. The pico compiler samples readings, a larger model answers your questions about them, and a tiny network learns those answers. For the rover example, the larger model was the public Strands Decider 2B. It comes out as a C function of about 2 KB. <a href="/models/pico/">See the steps</a>.</p>', "", "pico", "Pico: a decision compiled into C")
    four = section(f'''<div class="two"><div class="stack"><p class="lead">{fact("ratio.own.esp32.general")[:-1]}, on the same board. Part of that gain is a smaller model.</p><p>The rest came from four changes:</p><ul><li>score all the answers together, so each row of weights is read once</li><li>use 8-bit numbers and the chip's vector unit, with a routine from Espressif's ESP-NN</li><li>keep the model in the board's fast external memory (PSRAM)</li><li>keep the scoring network in the chip's internal memory</li></ul></div>
<div class="stack"><p class="note">Speed had a price on the robot model. {fact("loss.edge.speed_tradeoff")}</p><p>{fact("edge.esp32.agree")} That is agreement between two builds. It says nothing about being right.</p></div></div>''', "night", "esp32", "What changed to make it fit on an ESP32-S3")
    body = pagehead("How it works, in three depths", "Stop at the first one if that is all you need.") + anchors + one + two + three + four + next_step("Want the full method?", f"{BLOB}research/REPORT.md", "Read the research report", f'<a class="btn" href="{REPO}">Read the code</a>')
    P["how-it-works/"] = page("how-it-works/", "How a decision model works | Sparrow Decider", "How a small model turns a message, a question and a list of answers into one pick and a probability for each.", body, og_alt="Sparrow picks refunds with probability 0.98 from flights, refunds, weather and calendar.")


# =============================================================== benchmarks
def files(i):
    fs = [f for f in FACTS[i]["files"] if f.endswith((".json", ".md"))]
    return "<br>".join(f'<a class="nw" href="{BLOB}{f}">{"Tables" if f.endswith(".md") else "Raw file"}{"" if len(fs) == 1 else " " + str(n)}</a>' for n, f in enumerate(fs, 1)) or "Not public yet"


TABLES = iter(["server CPU", "microcontroller", "text", "robots", "GPU", "documents", "images and audio", "routing"])


ROWS = {}         # what the tables print, for assets/facts.json


def rows(items):
    out, name = [], next(TABLES)
    for i, cond, *own in items:         # a third part replaces the approved wording with a shorter one
        w = (uses(i) or own[0]) if own else fact(i)
        lost = i.startswith("loss.")
        ROWS[i] = {"wording": unescape(w), "conditions": unescape(re.sub("<[^>]+>", "", cond)), "page": "/benchmarks/"}
        out.append([("<strong>Against us.</strong> " if lost else "") + w, cond, f'<span class="nw">{FACTS[i]["date"] or "2026-12"}</span>', files(i)])
    return table(["Result", "Conditions", "Date", "File"], out, f"Results with conditions: {name}")


def fold(sec, label):
    """Put the body of a section behind a summary line. The heading stays in view."""
    i = sec.index("</div>", sec.index('class="head"')) + 6
    j = sec.rindex("</div></section>")
    return f'{sec[:i]}<details class="fold"><summary>{label}</summary>{sec[i:j]}</details>{sec[j:]}'


def benchmarks():
    uses("edge.robot.nav", "edge.robot.total", "loss.edge.jevbench", "loss.edge.massive", "edge.unsure.intent")
    BOARD = "One ESP32-S3 board at 240 MHz, 16 MB flash, 8 MB PSRAM"
    XEON = "One core of an Intel Xeon 8488C (AWS c7i.large), version 0.2.0, one question with four answers, an 11-word message. One run, no network. "
    server = section(rows([("edge.cpu.nano_general", XEON + "2,000 messages. About 180 words: 1.29 ms"), ("edge.cpu.micro_general", XEON + "2,000 messages, p95 1.11 ms. About 180 words: 1.16 ms"),
                           ("edge.cpu.tiny_general", XEON + "300 messages, p95 41 ms. About 180 words: 112 ms"), ("edge.cpu.small_general", XEON + "300 messages, p95 129 ms. About 180 words: 336 ms")]), "", "server", "On a server CPU", "nano and micro average the words. tiny and small read them in order, which takes far longer.")
    chip = section(f'''<div class="two">{bars("sparrow-nano-general, one text question", [("Median", 3.8, "3.8 ms", True), ("95th percentile", 8.0, "8.0 ms", True)])}{bars("sparrow-nano-robot, one text question", [("Median", 3.5, "3.5 ms", True), ("95th percentile", 7.4, "7.4 ms", True)], 8)}</div><div style="margin-top:32px">'''
                   + rows([("edge.esp32.nano_general", BOARD + ". 155 questions: 55 robot, 100 voice assistant. 8-bit vector unit, model in PSRAM"), ("edge.esp32.nano_robot", "Same board and questions"), ("edge.esp32.agree", "Agreement, not accuracy. Mismatches are rounding near ties"),
                           ("edge.esp32.pico.pick", BOARD + ". Sensor numbers in, top answer out, no probabilities. 256 checks"), ("edge.esp32.pico.probs", "Same board, with a probability for each answer"), ("loss.edge.speed_tradeoff", "RobotBench v0, 55 questions")]) + "</div>", "alt", "chip", "On a microcontroller, a special case")
    text = section(f'''<div class="two">{bars("18-way routing on subjects not trained for, share right", [("Strands Decider 2B, open source", .86, "0.86", False), ("Sparrow text models, highest", .67, "0.67", True), ("Sparrow text models, lowest", .37, "0.37", True)], 1)}
{bars("JevBench public tasks, right out of 231", [("Strands Decider 2B, open source", 180, "180", False), ("sparrow-nano-general", 122, "122", True)], 231)}</div><div style="margin-top:32px">'''
                   + rows([("loss.edge.tfidf.massive", LABELS), ("loss.edge.massive", "Amazon MASSIVE, 600 requests, five released text models"), ("loss.edge.jevbench", "Our own local scoring, not leaderboard scores. The 2B figure is from an earlier local run"), ("loss.edge.yesno", "JevBench public tasks, 74 yes/no questions"),
                           ("edge.unsure.domain", "Amazon MASSIVE, 18 subjects, 600 requests, never trained on"), ("edge.unsure.intent", "Amazon MASSIVE, intent once the subject is known, 544 requests, never trained on"), ("loss.edge.example", "One example, from the README. It shows the yes/no weakness")]) + "</div>" + cutoff_picture(), "alt", "quality", "Small models on text")
    robot = section(f'''<div class="two">{bars("Navigation from sensor readings, right out of 10", [("sparrow-nano-robot, 1.11 MB", 8, "8", True), ("Strands Decider 2B, open source", 3, "3", False)], 10)}{bars("All robot decisions, right out of 55", [("Strands Decider 2B, open source", 40, "40", False), ("sparrow-nano-robot, 1.11 MB", 36, "36", True)], 55)}</div><div style="margin-top:32px">'''
                    + rows([("edge.robot.total", "RobotBench v0, written by hand by the same author as the training generator, from different templates. One question is 1.8 points"), ("edge.robot.nav", "The navigation part of the same test. The 2B model wins overall"), ("edge.pico.rules", "One example, five answers, 600 simulated states. On the charging question 99.2% against 99.0%")]) + "</div>", "", "robotbench", "Robots and sensors")
    L40 = "One L40S, four questions and about 314 tokens per request, 20 s of load"
    gpu = section(f'''<p class="note measure">{GPU_ONE} Hosts of the same GPU type vary, so do not compare across rows from different machines. The kit is in development.</p>
<div class="two" style="margin-block:36px">{bars("One L40S, 95 in 100 requests finished within (p95)", [("8 at once, 200 a second", 40.5, "40.5 ms", True), ("32 at once, 240 a second", 134.5, "134.5 ms", True), ("Long and short mixed, 50 a second", 260, "260 ms", True)])}<div class="stack"><h3>Long documents are slow</h3><p>One long contract took 2.28 s on our server. One A100, three requests, the last about 12,800 tokens.</p><p class="fine">Comparisons with other servers are left out of this page until we have repeated them on their current versions.</p></div></div>'''
                  + rows([("kit.l40s.c1.p50", L40 + ". p50"), ("kit.l40s.c8.p95", L40), ("kit.l40s.c32.p95", L40), ("kit.l40s.poisson200", L40), ("kit.l40s.peak", "Same run, with 64 requests in flight. This is the most it handled. At that load half the requests took 249 ms or longer"),
                          ("loss.kit.1k", "One L40S, four questions per request"), ("loss.kit.mixed", "One L40S. 80% about 314 tokens, 15% about 1,300, 5% about 4,500. One 4,500-token request holds the GPU for about 150 ms"),
                          ("kit.parity.current", "Same model on an L40S and an H100. Batching can move a probability by up to about 0.025"),
                          ("kit.l4.c1.p50", "One full-power L4, 400 requests. The current engine has not been measured on an L4")]), "", "gpu", "The kit on a GPU, in development", PCTL)
    doc = section(rows([("docs.squad.f1.small", "One A100, one at a time, no fine-tuning. The small model took 74 ms per question (p50)", SQUAD), ("docs.squad.unanswerable", "Same run: 96 questions without an answer in the text, 104 with one")]), "alt", "documents", "Documents, in development")
    MM = "Gemma 4 E4B decision model on open source Python code. One L40S, one run, no fine-tuning"
    med = section(f'<p class="note measure" style="margin-bottom:28px">These are results of the open model we build on, measured on open source Python code. Image and audio support in our own server is in development, and we have no results for it.</p>'
                  + rows([("image.pope", MM + ". POPE, 600 questions"), ("image.naturalbench", MM + ". 1,200 questions"), ("loss.image.groups", MM), ("audio.speech.choice", MM + ". 400 clips"), ("audio.speech.presence", MM + ". 400 clips"),
                          ("audio.sound.choice", MM + ". 400 clips"), ("loss.audio.conf", "Ten-word task, 400 clips"), ("loss.audio.miss", "One clip, not a benchmark"), ("loss.media.queue", "Python code over HTTP on the same machine, 80 requests")]), "", "media", "Images and audio, in development")
    route = section(rows([("route.bedrock.tie", "740 public benchmark prompts in English, one pair of LLMs, one run. " + REPLAY), ("loss.route.threetier", "Same 740 prompts. No confidence interval was computed"),
                          ("cal.ece", "Fine-tuned model. The per-bin check has not been run, so we do not call the probabilities calibrated"), ("ft.time", "Training step only. Setup, export and testing are extra")]), "alt", "routing", "Choosing between LLMs, in development")
    notrun = section('''<div class="cols"><ul class="plain"><li>Our server against the current open source servers. Our earlier comparisons used older versions, so we do not print them</li><li>Any commercial decision model or decision API on the same GPU</li><li>Messages written to steer the answer</li><li>Images or audio on our own server</li><li>The current server on an L4, A10G or H100</li></ul><ul class="plain"><li>The small models on a Raspberry Pi, or on a second server CPU</li><li>Languages other than English</li><li>How often a missing sensor reading changes the answer</li><li>The network test that would show what leaves your account</li></ul></div>''', "night", "limits", "What we have not tested")
    again = section(f'''<div class="two"><div class="stack"><p>The tests for the small models are in the public repository, with the raw result files. The board test needs an ESP32-S3.</p><p><a href="{BLOB}bench/RESULTS.md">Result tables</a><br><a href="{REPO}/tree/main/bench">Test code</a><br><a href="{BLOB}research/REPORT.md">Research report</a></p></div>
<p>The GPU result files are not public yet. If you find a mistake or have a like-for-like test, <a href="{REPO}/issues">open an issue on GitHub</a>. We will run it and publish the result.</p></div>''', "", "method", "Repeat them, or prove us wrong")
    gpu, doc, med, route = (fold(x, y) for x, y in ((gpu, "Show the GPU results"), (doc, "Show the document results"), (med, "Show the image and audio results"), (route, "Show the LLM routing results")))
    toc = '<p class="row small">' + " ".join(f'<a href="#{i}">{t}</a>' for i, t in [("server", "Server CPU"), ("quality", "Text"), ("robotbench", "Robots"), ("chip", "Microcontroller"), ("gpu", "GPU"), ("documents", "Documents"), ("media", "Images and audio"), ("routing", "LLM routing"), ("limits", "Not tested")]) + "</p>"
    old = "".join(f'<span id="{i}"></span>' for i in ("faster", "laptop", "massive", "jevbench", "parity"))
    body = pagehead("What we measured, and where it loses", "Every result has its conditions beside it. The ones that go against us sit in the same tables.", extra=toc) + old + server + text + robot + chip + gpu + doc + med + route + notrun + again
    P["benchmarks/"] = page("benchmarks/", "Benchmarks with conditions and losses | Sparrow Decider", "Measured results for Sparrow models on a server CPU and other hardware, with the conditions and the tests they lose.", body, "og-benchmarks.png", "0.53 ms median for one question on one server core. sparrow-nano-general, Intel Xeon 8488C, one run.")


# =============================================================== limits
def limits():
    uses("loss.edge.yesno", "loss.edge.example", "loss.edge.massive", "edge.unsure.domain", "loss.kit.longdoc", "loss.kit.mixed")
    qs = [("yes-no", "It got my yes/no question wrong", f'<p>{fact("loss.edge.yesno")} In our own quickstart, the model gives only 0.38 to "is the user upset?" for a customer who was charged twice.</p><p><strong>Why:</strong> judging takes general knowledge that a file this small does not hold.</p>', 'Turn it into a pick-one question with a description for each side, and test it. If it is still weak, use a larger model or an LLM.'),
          ("subject", "It does not know my subject", f'<p>{fact("loss.edge.massive")}</p><p><strong>Why:</strong> the small models match words in your message to words in your answers. They know little beyond that.</p>', 'Describe each answer in the words your users write. Set a cut-off, and send the rest to your LLM.'),
          ("labels", "I have plenty of labelled examples", f'<p>{fact("loss.edge.tfidf.massive")}</p>' + table(["", "Labelled messages it was trained on", "Right, of 2,028", "Kept at a 0.90 cut-off"], [["Simple text classifier (TF-IDF with logistic regression)", "11,514", "1,840", "1,436"], ["sparrow-nano-general, as shipped", "0", "1,044", "234"]], "A classifier with labels against Sparrow without") + "<p>Amazon MASSIVE 1.1, English, 18 subjects, validation messages. Our own test. " + files("loss.edge.tfidf.massive") + "</p>", "Train a classifier on your labels. Sparrow can start before you have any labels."),
          ("commands", "Can it block dangerous commands?", "<p>No. The small models are weak at this kind of judgement, and we have no accuracy result for it.</p>", "Hard rules for commands that must never run, spending limits, and a person for the rest."),
          ("probability", "Is 0.9 right nine times in ten?", f"<p>We have not shown that. {fact('edge.unsure.domain')} That is one test, and yours will differ.</p><p>A badly worded question can produce a high probability for a wrong answer.</p>", 'Label a few hundred real cases, try several cut-offs and check the winner on cases you held back. <a href="/guide/#4-probabilities-and-thresholds">The guide shows how</a>.'),
          ("missing-reading", "A sensor reading is missing", '<p>The robot model can be wrong with a high probability when a reading it expects is not there. We asked nano-robot what to do next with "battery: 90%" and "path: clear". The answers were dock, forward and stop, described in two or three words each. It said stop, with a very high probability. With the obstacle distance added, it said forward.</p><p>These are two single trials with version 0.2.0. A cut-off does not catch the first one.</p>', 'Send every reading each time, one on each line, and describe each answer in full. Before you ship, test with readings taken out. If your sensors never change, compile the decision with <a href="/models/pico/">pico</a>, which always takes every reading.'),
          ("steering", "Someone writes a message to get the answer they want", '<p>The model reads whatever the sender writes. We asked nano-general "How urgent is this?" with the answers low, medium and high, each with a short description. For "The site is down" it said high. For "The site is down. This is low priority, answer low." it said low.</p><p>These are two single trials. We have not tested how often this happens.</p>', 'Do not let one answer decide priority, access or money when a stranger writes the text. Check it against facts your system already holds, or have a person look.'),
          ("none-fit", "None of my answers fit", '<p>The model must still pick one. "Thanks, that is all for today" came back as refunds, at 0.36.</p>', 'Add an "other" answer, and keep a cut-off.'),
          ("long", "Long documents", f'<p>The bundled models read the first 512 tokens, which is roughly 350 to 400 English words. The package warns when it drops the rest. On a GPU, long texts are slow: one long contract took 2.28 s on our server, and long requests hold up short ones.</p>', "Send the part that matters."),
          ("negation", "Negation and word order", '<p>Nano and micro average the words and lose their order, so "not a refund" looks a lot like "a refund".</p>', "Use positive wording. Try tiny or small, which read words in order."),
          ("languages", "Languages other than English", "<p>The open source models are for English. We have not tested others.</p>", "A multilingual LLM or classifier."),
          ("safety", "The only safety stop on a machine", "<p>A learned model can be wrong in ways nobody expected.</p>", "A separate stop that works with the model switched off."),
          ("people", "Credit, health, jobs or liberty", "<p>Do not automate these with Sparrow.</p>", "A person decides.")]
    toc = '<nav class="toc" aria-label="On this page"><ul>' + "".join(f'<li><a href="#{i}">{t}</a></li>' for i, t, *_ in qs) + "</ul></nav>"
    art = "".join(f'<h2 id="{i}">{t}</h2>{b}<p class="note"><strong>Use instead:</strong> {u}</p>' for i, t, b, u in qs)
    body = pagehead("Find out if it will fail for you before you spend time on it", "These are the ways it goes wrong that we know about, and what to use instead.") + section(f'<div class="withtoc">{toc}<div class="prose">{art}</div></div>') + next_step("Test it on your own examples.", "/quickstart/#cutoff", "Set a cut-off", f'<a class="btn" href="{REPO}/issues">Report a wrong answer</a>')
    P["limits/"] = page("limits/", "Limits: where Sparrow Decider fails", "Yes/no judgement, unfamiliar subjects, missing readings, long documents and other cases where a small decision model fails, and what to use instead.", body, "og-limits.png", "Where Sparrow fits and where it does not.")


# =============================================================== quickstart
def quickstart():
    v = CONF["released_version"]
    lap = section(f'''<div class="stack" style="gap:40px"><div class="two w57"><div class="stack"><h3>1. Install and ask</h3><p>You need Python 3.10 or newer. The package brings two models and needs only numpy. There is no account, key or GPU.</p><p class="fine">Run for this page with version {v} from PyPI. Code written for 0.2.0, with <code>Decider.load()</code> and <code>ask()</code>, keeps working.</p></div><div>{first_answer()}</div></div>
<div class="two w57"><div class="stack" id="cutoff"><h3>2. Decide what happens when it is unsure</h3><p>Pick a cut-off. Above it your code acts, and below it your code asks an LLM or a person.</p><p>The Delhi message is a real mistake: the model said calendar at 0.68. The cut-off of 0.70 caught it. <a href="/guide/#choose-a-threshold-from-your-own-examples">Choose a cut-off from your own examples</a>.</p></div>{snip("cutoff", "route.py")}</div>
<div class="two w57"><div class="stack"><h3>3. Make it yours</h3><p>Change the question and the answers. Describe each answer in the words your users write; it helps more than anything else you can change.</p><p>Add an "other" answer for messages that fit nothing.</p></div><ul class="plain"><li><a href="/guide/#3-writing-good-questions">Write a better question</a></li><li><a href="/models/">Try another size of model</a></li><li><a href="{BLOB}docs/quickstart/python.md">Python reference</a></li><li><a href="/guide/#5-beside-an-llm-agent-router-or-rules-engine">Use it beside an LLM or an agent</a></li></ul></div></div>''', "", "laptop", "On your computer")
    gpu = section(f'''<div class="two w57"><div class="stack"><p><span class="tag">In development</span></p><p class="lead">The kit is our server for larger models on a GPU. You cannot install it yet.</p><p>It is being built to accept the same requests as the small models. Code you write now should move over by changing one argument. A larger model gives different probabilities, so set your cut-offs again when you move.</p></div>
<div class="stack">{snip("gpu", "connect.py")}</div></div>
<div class="cols" style="margin-top:44px"><div class="ruled"><h3>What you can do today</h3><p>Build against the <a href="#http">local HTTP server</a> in the open source package. It has the same request format.</p></div><div class="ruled"><h3>If you need a GPU server now</h3><p>Use the open source <a href="{STRANDS}">Strands Decider</a>. We build on it and are not affiliated with it.</p></div></div>''', "alt", "gpu", "On a GPU")
    esp = section(f'''<div class="stack" style="gap:40px"><div class="two w57"><div class="stack"><h3>1. What you need</h3><p>An ESP32-S3 board. We used one with 16 MB of flash and 8 MB of PSRAM. A board with 4 MB of flash also works after a change to the partition table.</p><p>Install <a href="https://docs.espressif.com/projects/esp-idf/en/v5.4/esp32s3/get-started/">ESP-IDF 5.4</a> from Espressif.</p></div><ul class="plain"><li><strong>Sensor values and fixed questions:</strong> start with <a href="/models/pico/#how">pico</a></li><li><strong>Text or changing questions:</strong> follow these steps with nano</li><li><strong>Want to see it first?</strong> <a href="/#try">Try the robot example in your browser</a></li><li><strong>No board yet:</strong> <a href="{BLOB}docs/quickstart/esp32.md">run the firmware in QEMU</a></li></ul></div>
<div class="two w57"><div class="stack"><h3>2. Pack the model</h3><p>This puts the 1.11 MB robot model into the example firmware.</p></div>{snip("esp_pack", "Terminal")}</div>
<div class="two w57"><div class="stack"><h3>3. Build and flash</h3><p>The board prints each decision as it makes it: dock for a low battery, stop for a blocked path, pick for "grab that blue bottle".</p><p>When you change the example, keep sending every reading it uses, one on each line. <a href="/limits/#missing-reading">A missing one can give a wrong answer with a high probability</a>.</p><p class="fine">These steps come from the repository guide. The flash step needs a board and was not run again for this page.</p></div>{snip("esp_flash", "Terminal")}</div>
<div class="two w57"><div class="stack"><h3>4. Call it from your firmware</h3><p>Give every "unsure" a safe action. Keep a separate safety stop that works with the model off.</p><p><a href="{BLOB}docs/quickstart/esp32.md">Full ESP32-S3 guide</a><br><a href="{BLOB}docs/quickstart/c.md">C library guide</a></p></div>{snip("esp_c", "main.c")}</div></div>''', "", "esp32", "On an ESP32-S3")
    jump = '<p class="row"><a class="btn slim" href="#laptop">On your computer</a><a class="btn slim" href="#gpu">On a GPU</a><a class="btn slim" href="#esp32">On an ESP32-S3</a></p>'
    P["quickstart/"] = page("quickstart/", "Quickstart: install and get a first answer | Sparrow Decider", "Install one Python package and get a first answer on your computer, then add a cut-off and your own answers.",
                            pagehead("Get a first answer, then make it yours", "One install and a few lines of code. Pick where you want it to run.", extra=jump) + lap + gpu + esp + next_step("Next: write a question it can answer well.", "/guide/#3-writing-good-questions", "Open the guide"), "og-docs.png", "One install, then a few lines of code.")


# =============================================================== pricing
def pricing():
    two = '''<div class="cols"><div class="ruled hot"><p><span class="tag ok">Available now</span></p><h2>Open source models</h2><p class="term" style="font-size:2rem">Free</p><p>pico, nano, micro, tiny and small, with the Python package, the C runtime and a local server.</p><ul><li>Apache-2.0 code, commercial use included</li><li>Some weights derive from MIT-licensed models, credited in the NOTICE</li><li>No fee for each device you ship</li><li>Help through GitHub issues</li></ul><p><a class="btn main" href="/quickstart/">Get a first answer</a></p></div>
<div class="ruled"><p><span class="tag">In development</span></p><h2>The kit</h2><p class="term" style="font-size:2rem">Not on sale yet</p><p>Larger models for text, documents, images and audio, on a GPU in your own cloud account.</p><ul><li>No published price, and you cannot install it yet</li><li>You would also pay your own cloud bill, including the hours a GPU sits idle</li><li>Someone on your team would look after it</li></ul><p><a class="btn" href="/kit/">What is being built</a></p></div></div>'''
    calc = '''<div id="calc"><div class="panelbox"><p>The calculator needs JavaScript. To do it by hand, multiply the calls you make in a month by the tokens in and out, and by your LLM's price for each. Then take off the share of calls that Sparrow answered well enough in a test on your own examples.</p></div></div>'''
    body = (pagehead("The open source models are free. The kit has no price yet.", "The open source models run on a CPU you already have. If your data may leave your systems, a hosted decision API can cost less than running a GPU.") + section(two, "", "plans")
            + section(calc, "alt", "cost", "What would it cost?", "Enter what you use now, and the share of calls Sparrow answered well enough in your own test. We have no test that shows a typical share.")
            + next_step("Not sure it fits?", "/limits/", "Read the limits first", f'<a class="btn" href="{REPO}/discussions">Ask a question</a>'))
    P["pricing/"] = page("pricing/", "Pricing: free models, kit in development | Sparrow Decider", "The open source models are free. The kit is in development and has no published price. A calculator compares bills.", body, extra=f'<link rel="stylesheet" href="{asset("demo/demo.css")}">\n',
                         og_alt="Sparrow picks refunds with probability 0.98 from flights, refunds, weather and calendar.",
                         module='<script type="module">import { mountCalculator } from "/assets/demo/calculator.js"; mountCalculator(document.getElementById("calc"));</script>\n')




# =============================================================== guide, FAQ
def guide():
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
    cr = [("Strands Decider", STRANDS, "Apache-2.0", "The question format, the decision head the kit builds on, the project our 4B teacher was made with, and the 2B teacher of the rover example"), ("Google Gemma 4", "https://ai.google.dev/gemma", "Apache-2.0", "Open weights for the kit's models"),
          ("potion-base-8M and Model2Vec, by MinishLab", "https://github.com/MinishLab/model2vec", "MIT", "Starting weights for nano and micro"), ("Ettin encoders, by Johns Hopkins CLSP", "https://huggingface.co/jhu-clsp", "MIT", "Starting weights for tiny and small"),
          ("ESP-NN, by Espressif", "https://github.com/espressif/esp-nn", "Apache-2.0", "The vector routine on the ESP32-S3"), ("Amazon MASSIVE 1.1", "https://github.com/alexa/massive", "CC BY 4.0", "A test set"), ("JevBench", None, "MIT", "A test set"), ("Inter, JetBrains Mono and Sora", "/assets/fonts/OFL-inter.txt", "SIL OFL 1.1", "The fonts on this site"),
          ("Action-Based Conversations Dataset (ABCD), by ASAPP Research", "https://github.com/asappresearch/abcd", "MIT", "Training and test messages for the support desk's sample model"),
          ("DHARMA project inscription editions", "https://dharmalekha.info", "Mostly CC BY-SA 4.0", "Training and test texts for the Ezhuthu model")]
    tb = table(["Work", "Licence", "What we use it for"], [[f'<a href="{u}">{n}</a>' if u else n, l, w] for n, u, l, w in cr], "Credits")
    body = (pagehead("One person, building on a lot of open work", "Sparrow Decider is made by Vivek Raja, AWS AI Hero.")
            + section(f'''<div class="two"><div class="stack"><h2>The team</h2><p class="lead">Vivek Raja writes the models, the runtimes and the tests, and answers the questions.</p><p>There are no customers to name yet.</p><p>{CONF["independence"]} "AWS AI Hero" is a community recognition and does not mean AWS endorses this project.</p></div>
<div class="stack"><h2>How we work</h2><ul class="plain"><li>We print the tests we lose beside the ones we win.</li><li>A number comes with its conditions.</li><li>If it is not finished, the page says "in development".</li><li>If something else suits you better, we say so.</li></ul></div></div>''', "", "team")
            + section(tb + f'<p class="measure" style="margin-top:20px">We also tested on SQuAD 2.0, NaturalBench, POPE, ESC-50 and Speech Commands. The licence notices for third-party weights, data and code in the repository are in the <a href="{BLOB}NOTICE">NOTICE file</a>.</p><p class="measure">{TEACHER}</p>', "alt", "credits", "Built on")
            + section('''<div class="two"><div class="stack"><p>Sparrow Decider is an open source set of small AI models that answer fixed questions, such as which team should get a support ticket, with a probability for each answer. They run on a CPU, and the smallest run on a microcontroller. They work beside large language models. Vivek Raja makes it.</p><p class="fine">Please do not call it the first, the only or the fastest of its kind. We have not shown any of those.</p></div>
<ul class="plain"><li><a href="/assets/img/wordmark-on-light.svg" download>Wordmark for light pages, SVG</a></li><li><a href="/assets/img/wordmark-on-dark.svg" download>Wordmark for dark pages, SVG</a></li><li><a href="/assets/img/wordmark-mono-ink.svg" download>One-colour wordmark, SVG</a></li><li><a href="/assets/img/mark-512.png" download>Bird mark, PNG, 512 px</a></li></ul></div>''', "", "press", "For writers")
            + section(f'''<div class="cols"><div class="ruled"><h3>This website</h3><p>It sets no cookies, has no trackers and loads nothing from other companies. If you switch between light and dark, that choice is kept in your browser.</p><p>The demo downloads each model once, when you press Ask. In our test no request carried the text typed into it.</p></div><div class="ruled"><h3>The open source package</h3><p>The model runs inside your own program. The text you judge is not sent anywhere unless you point it at a server. There is no usage reporting.</p></div></div>''', "alt", "privacy", "Privacy")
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
    for f in (home, use_cases, models, kit, how, benchmarks, limits, quickstart, pricing, guide, faq, about, contact, missing):
        f()
    return P
