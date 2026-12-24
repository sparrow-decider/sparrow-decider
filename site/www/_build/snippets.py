"""Every code sample on the hand-written pages. run_snippets.py runs the ones that have an output
with the released package and compares what they print."""

TOOLS = '''{"flights": "search and book flights",
         "refunds": "refund a payment",
         "weather": "forecasts for a city",
         "calendar": "create or move meetings"}'''

FIRST = '''from sparrow_decider import choose

tools = ''' + TOOLS + '''
message = "I was charged twice for order 1182, I want my money back"
r = choose(message, "Which tool fits this request?", tools)
print(r.or_else("ask a person"), round(r.probability, 2))'''

CLI = '''sparrow-decider ask \\
  "I was charged twice for order 1182, I want my money back" \\
  --choice "Which tool fits this request?" \\
  -o "flights=search and book flights" \\
  -o "refunds=refund a payment" \\
  -o "weather=forecasts for a city" \\
  -o "calendar=create or move meetings"'''

HTTP = '''curl -s http://127.0.0.1:8000/v1/systemone \\
  -H 'content-type: application/json' -d '{
  "state": "I was charged twice for order 1182, I want my money back",
  "questions": {"tool": {"type": "choice",
    "instructions": "Which tool fits this request?",
    "criteria": {"flights": "search and book flights",
                 "refunds": "refund a payment",
                 "weather": "forecasts for a city",
                 "calendar": "create or move meetings"}}}}\''''

BEFORE = '''prompt = f"""Which team should handle this ticket?
Reply with one word: billing, technical, account or sales.

{ticket}"""
reply = ask_llm(prompt).strip().lower().rstrip(".")
if reply not in teams:
    reply = retry_or_guess(ticket)'''

TEAMS = '''from sparrow_decider import connect

model = connect()
teams = {"billing": "charges, invoices and refunds",
         "technical": "errors, crashes and bugs",
         "account": "login, password and profile",
         "sales": "plans, pricing and upgrades"}

def team_for(ticket):
    r = model.choose(ticket,
                     "Which team should handle this ticket?",
                     teams, min_probability=0.70)
    return ask_llm(ticket) if r.unsure else r.value'''

S = {
    "before": {"lang": "python", "code": BEFORE},       # illustrative, never run
    # `pre` and `post` are run with the sample but not shown on the page.
    "teams": {"lang": "python", "code": TEAMS,
              "pre": "def ask_llm(ticket):\n    return 'ask_llm'\n",
              "post": '''
for t in ("The app crashes when I upload a photo", "I was charged twice for order 1182, I want my money back", "Thanks, that is all for today"):
    print(team_for(t).ljust(10), t)''',
              "out": "technical  The app crashes when I upload a photo\nbilling    I was charged twice for order 1182, I want my money back\nask_llm    Thanks, that is all for today"},
    "first": {"lang": "python", "code": FIRST, "out": "refunds 0.98"},
    # latency_ms is removed from the printed output: it depends on the machine.
    "cli": {"lang": "bash", "code": CLI, "out": '''{
 "type": "choice",
 "choice": "refunds",
 "probabilities": {
  "flights": 0.0081,
  "refunds": 0.9782,
  "weather": 0.0048,
  "calendar": 0.0089
 },
 "confidence": 0.971,
 "unsure": false
}'''},
    "serve": {"lang": "bash", "code": "sparrow-decider serve --port 8000"},
    "http": {"lang": "bash", "serve": True, "code": HTTP,
             "out": '''{"model": "sparrow-nano-general-v1.1", "answers": {"tool": {"type": "choice",
 "choice": "refunds", "probabilities": {"flights": 0.0081, "refunds": 0.9782,
 "weather": 0.0048, "calendar": 0.0089}, "confidence": 0.971}},
 "usage": {"input_tokens": 0, "output_tokens": 0}}'''},
    "cutoff": {"lang": "python", "code": '''from sparrow_decider import connect

tools = ''' + TOOLS + '''
model = connect()

def route(text, cutoff=0.70):
    r = model.choose(text, "Which tool fits this request?", tools,
                     min_probability=cutoff)
    return r.or_else("ask your LLM or a person")

print(route("Will it rain in Chennai tomorrow?"))
print(route("I need to get to Delhi on Monday morning"))''', "out": "weather\nask your LLM or a person"},
    # With no cut-off passed, a weak top answer comes back with no value.
    "unsure": {"lang": "python", "code": '''from sparrow_decider import choose

tools = ''' + TOOLS + '''
r = choose("Thanks, that is all for today",
           "Which tool fits this request?", tools)
print(r.value, r.unsure, r.best, round(r.probability, 2))

if r.unsure:                  # r.value is None; r.best is the top answer
    answer = "ask a person"   # or take the guess: answer = r.best
else:
    answer = r.value
print(answer)''', "out": "None True refunds 0.36\nask a person"},
    # From version 0.5.0. The time lines of bench depend on the machine, so only the score lines are shown.
    "bench": {"lang": "bash", "code": "pip install -U sparrow-decider\nsparrow-decider bench",
              "shown": '''Right answers on subjects the model never trained on
  requests  600 from Amazon MASSIVE 1.1 (en-US test split, CC BY 4.0), 18 answers each
  right     300 of 600, when it always answers
  at 0.9+   72 of 600 reach a probability of 0.9 or more; 70 of those 72 are right'''},
    "own_eval": {"lang": "bash", "code": "sparrow-decider eval FILE.csv"},
    "own_tune": {"lang": "bash", "code": "sparrow-decider tune FILE.csv --out NAME"},
    "robot": {"lang": "python", "code": '''from sparrow_decider import connect

robot = connect("nano-robot")
actions = {"continue": "keep driving toward the goal",
           "slow": "reduce speed and keep going",
           "stop": "halt immediately",
           "dock": "go back to the charging dock",
           "replan": "plan a new route"}
for state in ["battery: 6%\\nfront_obstacle_m: 7.0\\npath: clear",
              "battery: 80%\\nfront_obstacle_m: 0.2\\npath: blocked",
              "battery: 80%\\nfront_obstacle_m: 7.0\\npath: clear"]:
    r = robot.choose(state, "What should the robot do next?", actions)
    print(r.or_else("unsure"), round(r.probability, 2))''', "out": "dock 0.99\nstop 0.99\nunsure 0.43"},
    "models": {"lang": "bash", "code": "sparrow-decider models",
               "out": "sparrow-nano-general-v1.1\nsparrow-nano-robot-v1.2"},
}

for _tier, _v, _p in (("micro", "v1.1", "0.98"), ("tiny", "v1.0", "0.89"), ("small", "v1.0", "0.95")):
    S["get_" + _tier] = {"lang": "bash", "code": f'''pip install sparrow-decider huggingface_hub
hf download sparrow-decider/sparrow-{_tier}-general \\
  sparrow-{_tier}-general-{_v}.sparrow --local-dir ~/.cache/sparrow-decider'''}
    S["use_" + _tier] = {"lang": "python", "needs": _tier,
                         "code": FIRST.replace("import choose", "import connect").replace("r = choose(message, ", f'model = connect("{_tier}-general")\nr = model.choose(message, '), "out": "refunds " + _p}

S.update({
    "gpu": {"lang": "python", "code": '''from sparrow_decider import connect

d = connect()                              # today: the small model, in this process
# d = connect("http://your-server:8000")   # or a server that you run'''},
    "esp_pack": {"lang": "bash", "code": '''git clone https://github.com/sparrow-decider/sparrow-decider
cd sparrow-decider
pip install -e .
python c/tools/pack.py \\
  python/sparrow_decider/models/sparrow-nano-robot-v1.2.sparrow \\
  -o c/examples/esp32s3_robot/main/model.spb'''},
    "esp_flash": {"lang": "bash", "code": '''. $IDF_PATH/export.sh
cd c/examples/esp32s3_robot
idf.py set-target esp32s3
idf.py build flash monitor'''},
    "esp_c": {"lang": "c", "code": '''#include "sparrow.h"

extern const uint8_t model_start[] asm("_binary_model_spb_start");
extern const uint8_t model_end[]   asm("_binary_model_spb_end");
static sparrow_model model;
static sparrow_ctx ctx;             /* working memory; keep it static */

void app_main(void) {
    sparrow_load(&model, model_start, model_end - model_start);
    sparrow_option opts[] = {{"pick", "pick up an object"},
                             {"navigate", "move somewhere"},
                             {"speak", "answer the person"}};
    float conf;
    int k = sparrow_choice(&model, &ctx, "operator: bring me the red mug",
                           "Which skill?", opts, 3, &conf);
}'''},
    "pico_spec": {"lang": "json", "code": '''{
  "name": "greenhouse",
  "context": "open vents when it is above 30 C; water when soil moisture is below 25%",
  "features": [
    {"name": "temp_c",        "type": "number", "min": -10, "max": 50},
    {"name": "soil_moisture", "type": "number", "min": 0, "max": 100, "unit": "%"},
    {"name": "raining",       "type": "bool"}
  ],
  "questions": {
    "action": {"type": "choice",
               "instructions": "What should the controller do now?",
               "criteria": {"nothing": "no change", "water": "start watering",
                            "vent": "open the vents"}}
  }
}'''},
    "pico_build": {"lang": "bash", "code": '''python training/pico_compile.py sample greenhouse.json --n 3000 \\
  --work runs/greenhouse
python training/label_decider.py <checkpoint dir> \\
  runs/greenhouse/rows.jsonl runs/greenhouse/teacher.jsonl
python training/pico_compile.py build greenhouse.json \\
  --work runs/greenhouse --out firmware/main'''},
    "pico_c": {"lang": "c", "code": '''#include "sparrow_pico_greenhouse.h"

greenhouse_state s = {.temp_c = 34.0f, .soil_moisture = 40.0f,
                      .raining = 0};
float p[GREENHOUSE_ACTION_N];
greenhouse_action(&s, p);               /* one probability for each answer */'''},
})
