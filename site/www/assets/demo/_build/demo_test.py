"""Drive both widgets in a real browser and check them against the Python package.

    python _build/demo_test.py --python PATH [--tokens tokens.css] [--shots DIR]

Run with a Python that has playwright. PATH is a Python with the released sparrow-decider installed; it runs the
code the widget prints. --tokens swaps in another tokens.css, to test against new brand tokens.
"""
import argparse
import functools
import http.server
import json
import shlex
import subprocess
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

WWW = Path(__file__).resolve().parents[3]
ap = argparse.ArgumentParser()
ap.add_argument("--python", required=True)
ap.add_argument("--tokens")
ap.add_argument("--shots")
ap.add_argument("--browser", default="chromium", choices=("chromium", "firefox", "webkit"))
a = ap.parse_args()


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(WWW)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{srv.server_port}/assets/demo/_build/preview.html"
TRICKY = "Refund \"order\" 'A-1' \\n $HOME `id` {x} %s \u20b91,182 caf\u00e9 \U0001f621\nsecond line </textarea><img src=x onerror=alert(1)>"


def run_python(code):
    return subprocess.run([a.python, "-I", "-c", code], check=True, capture_output=True, text=True).stdout.split("\n")[0]


def shot(page, name):
    if a.shots:
        page.screenshot(path=f"{a.shots}/{name}.png", full_page=True)


with sync_playwright() as p:
    b = getattr(p, a.browser).launch()

    def new(width=1440, height=900, query="", **kw):
        ctx = b.new_context(viewport={"width": width, "height": height}, **kw)
        page = ctx.new_page()
        page.seen, page.errors = [], []
        page.on("request", lambda r: page.seen.append((r.method, r.url, r.post_data)))
        page.on("pageerror", lambda e: page.errors.append(str(e)))
        page.on("console", lambda m: page.errors.append(m.text) if m.type == "error" else None)
        if a.tokens:
            page.route("**/assets/tokens.css", lambda r: r.fulfill(path=a.tokens, content_type="text/css"))
        page.goto(URL + query)
        page.wait_for_selector(".spd-calc .spd-verdict p")
        return page

    page = new()
    demo, calc = page.locator("#try"), page.locator("#cost")
    share = calc.get_by_label("Share of calls Sparrow answers")
    assert share.input_value() == "" and "Enter the share of calls" in calc.inner_text() and "Cost for a year" not in calc.inner_text()
    share.fill("12")
    head, status, nxt = demo.locator(".spd-headline"), demo.locator(".spd-status"), demo.locator(".spd-next")
    assert head.inner_text() == "technical 0.99" and "Recorded result" in status.inner_text()
    assert not [u for _, u, _ in page.seen if u.endswith(".bin")], "the model loaded before Ask"

    # Recorded presets equal the live answers, and the printed code gives them too.
    chips = demo.locator(".spd-chip")
    recorded = []
    for i in range(chips.count()):
        chips.nth(i).click()
        recorded.append((head.inner_text(), demo.locator("svg.spd-wire").get_attribute("aria-label")))
    for i in (5, 0):                                    # the robot model, then the text model
        chips.nth(i).click()
        demo.get_by_role("button", name="Ask").click()
        page.wait_for_function("document.querySelector('#try .spd-status').textContent.startsWith('Live')")
    after_load = len(page.seen)
    demo.get_by_text("Show the code for this question").click()
    for i, want in enumerate(recorded):
        chips.nth(i).click()
        assert "Live" in status.inner_text()
        assert (head.inner_text(), demo.locator("svg.spd-wire").get_attribute("aria-label")) == want, want
        code = demo.locator(".spd-code code").nth(1).text_content()
        assert run_python(code) == head.inner_text(), (run_python(code), head.inner_text())
    print("presets:", [r[0] for r in recorded])

    # The cut-off changes only the next step.
    chips.nth(1).click()
    assert "Not sure enough" in nxt.inner_text() and head.inner_text() == "calendar 0.68"
    demo.locator("input[type=range]").evaluate("e => { e.value = 0.6; e.dispatchEvent(new Event('input', { bubbles: true })) }")
    page.wait_for_timeout(300)
    assert 'acts on "calendar"' in nxt.inner_text() and head.inner_text() == "calendar 0.68" and "wrong answer" in demo.locator(".spd-note").inner_text()

    # Readings typed into the text model bring up a way to switch.
    demo.get_by_label("Message").fill("battery: 6%\nobstacle: 7 m")
    page.wait_for_timeout(300)
    demo.get_by_role("button", name="Use the robot model").click()
    page.wait_for_timeout(300)
    assert "nano-robot" in status.inner_text()
    demo.get_by_label("Message").fill("hello")
    demo.get_by_role("button", name="Use the text model").click()
    page.wait_for_timeout(300)
    assert "nano-general" in status.inner_text() and not demo.locator(".spd-hint").is_visible()

    # Difficult text: shown as text, and the printed Python and shell code still agree.
    demo.get_by_label("Message").fill(TRICKY)
    demo.get_by_label("Answer 1", exact=True).fill("fl\u00efghts \"x\"")
    page.wait_for_timeout(400)
    assert page.locator("img").count() == 0
    code = demo.locator(".spd-code code")
    assert run_python(code.nth(1).text_content()) == head.inner_text()
    argv = shlex.split(code.nth(2).text_content().replace("\\\n", " "))
    out = json.loads(subprocess.run([a.python, "-I", "-m", "sparrow_decider.cli", *argv[1:]], check=True, capture_output=True, text=True).stdout)
    assert f"{out['choice']} {out['probabilities'][out['choice']]:.2f}" == head.inner_text()

    # Mistakes are named, and nothing stale stays on screen.
    demo.get_by_label("Answer 2", exact=True).fill("weather")
    page.wait_for_timeout(300)
    assert "same name" in demo.get_by_role("alert").inner_text() and head.inner_text() == ""
    demo.get_by_role("button", name="Reset").click()
    assert head.inner_text() == "technical 0.99"
    page.wait_for_function("document.querySelector('#try .spd-time').textContent.includes('ms per answer')")
    print("time line:", demo.locator(".spd-time").inner_text())
    assert "Measured in this browser" in calc.inner_text()
    assert len(page.seen) == after_load, page.seen[after_load:]
    assert all(m == "GET" and d is None and u.startswith("http://127.0.0.1") for m, u, d in page.seen)
    print("requests in the whole session:", [u.rsplit("/", 1)[1] for _, u, _ in page.seen])

    # Calculator.
    text = calc.inner_text()
    assert "66 USD" in text and "Stay with what you have, if cost is the only reason." in text and "Accuracy not compared" in text and "not entered" in text
    calc.get_by_label("Yes", exact=True).check()
    assert "Sparrow can run where you need it" in calc.inner_text() and "Does not meet your rule" in calc.inner_text()
    calc.get_by_label("No", exact=True).check()
    calc.get_by_label("Messages a month").fill("10,000,000")
    text = calc.inner_text()
    for s in ("6,600 USD", "792 USD", "5,808 USD", "240 USD", "A hosted decision API costs less than either."):
        assert s in text, s
    calc.get_by_label("Messages a month").fill("100000")
    assert calc.locator(".spd-headline").inner_text().startswith("Stay with what you have")
    calc.get_by_label("Messages a month").fill("lots")
    assert "Enter a number" in calc.inner_text() and "Correct this to see the result: Messages a month" in calc.locator(".spd-verdict").inner_text()
    calc.get_by_label("Messages a month").fill("10,000,000")
    calc.get_by_text("Times and your own costs", exact=True).click()
    calc.get_by_label("Your CPU cost").fill("-5")
    calc.get_by_text("Times and your own costs", exact=True).click()
    calc.get_by_label("Tokens in one message").fill("451")
    assert calc.get_by_label("Your CPU cost").is_visible() and "Your CPU cost for Sparrow" in calc.locator(".spd-verdict").inner_text()
    calc.get_by_label("Your CPU cost").fill("0")
    calc.get_by_label("LLM you call today").select_option("other")
    assert calc.get_by_label("Price per million tokens in, USD").is_visible()
    calc.get_by_label("Questions about each message").fill("4")
    calc.get_by_label("One call per question").check()
    assert "Try this first: put all 4 questions in one call" in calc.inner_text()
    assert not page.errors, page.errors

    # If the model file is missing, say so and keep no invented answer.
    page = new()
    page.route("**/*.bin", lambda r: r.fulfill(status=404, body=""))
    page.locator("#try").get_by_label("Message").fill("hello there")
    page.locator("#try").get_by_role("button", name="Ask").click()
    page.wait_for_function("document.querySelector('#try [role=alert]').textContent.includes('could not be loaded')")
    assert page.locator("#try .spd-headline").inner_text() == ""

    # On a phone the answer comes into view after Ask.
    page = new(390, 844)
    assert not page.locator("#try .spd-setup").evaluate("e => e.open")
    page.locator("#try").get_by_role("button", name="Ask").click()
    page.wait_for_function("document.querySelector('#try .spd-status').textContent.startsWith('Live')")
    page.wait_for_function("document.querySelector('#try .spd-headline').getBoundingClientRect().bottom < innerHeight")
    SEEN = "() => { const a = document.querySelector('#try .spd-stage').getBoundingClientRect(), b = document.querySelector('#try .spd-headline').getBoundingClientRect(); return a.top >= 0 && b.bottom <= innerHeight }"
    for i in range(6):
        page.locator("#try .spd-chip").nth(i).click()
        page.wait_for_timeout(150)
        assert page.evaluate(SEEN), (i, "the answer is off the screen on a phone")
    page.close()
    for w, hgt in ((1280, 720), (1366, 768), (1440, 900)):
        page = new(w, hgt)
        page.evaluate("scrollTo(0, document.querySelector('#try .spd-actions').getBoundingClientRect().bottom + scrollY - 60)")
        page.locator("#try").get_by_role("button", name="Ask").click()
        page.wait_for_function("document.querySelector('#try .spd-status').textContent.startsWith('Live')")
        page.wait_for_timeout(150)
        assert page.evaluate(SEEN), (w, "the answer is off the screen after Ask")
        page.close()

    # No sideways scroll at any width, touch targets of 44 px, and screenshots.
    for w, hgt, theme in ((320, 700, "dark"), (390, 844, "light"), (768, 1024, "dark"), (1440, 900, "dark"), (1440, 900, "light")):
        page = new(w, hgt, f"?theme={theme}", reduced_motion="reduce")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (w, "scrolls sideways")
        low = page.evaluate("[...document.querySelectorAll('.spd button, .spd input:not([type=radio]), .spd select, .spd summary')].filter(e => e.offsetHeight && e.offsetHeight < 44).map(e => e.outerHTML.slice(0, 80))")
        assert not low, (w, low)
        assert page.evaluate("document.getAnimations().length") == 0
        shot(page, f"{w}-{theme}")
    b.close()
print("browser checks passed")
