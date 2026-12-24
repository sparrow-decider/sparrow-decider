#!/usr/bin/env python3
"""Screenshots and layout checks in headless Chromium. Needs playwright. Output: site/www/_shots (not committed).

    python3.10 site/www/_build/shots.py [--pages home,server] [--theme light] [--width 390]
"""
import argparse
import functools
import http.server
import threading

from playwright.sync_api import sync_playwright

from lib import WWW

a = argparse.ArgumentParser()
a.add_argument("--pages")
a.add_argument("--theme", default="light,dark")
a.add_argument("--width", default="390,768,1440")
a = a.parse_args()


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def send_error(self, code, *_):
        body = (WWW / "404.html").read_bytes()
        self.send_response(code)
        self.end_headers()
        self.wfile.write(body)


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(H, directory=str(WWW)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{srv.server_port}/"
names = {("home" if p.parent == WWW else str(p.parent.relative_to(WWW)).replace("/", "-")): ("" if p.parent == WWW else str(p.parent.relative_to(WWW)) + "/")
         for p in WWW.rglob("index.html") if not {"_build", "_shots"} & set(p.parts) and "refresh" not in p.read_text()}
names["404"] = "no-such-page/"
want = a.pages.split(",") if a.pages else sorted(names)
(WWW / "_shots").mkdir(exist_ok=True)
SMALL = """() => [...document.querySelectorAll('a,button,input,select,summary')].filter(e => { const r = e.getBoundingClientRect(), s = getComputedStyle(e);
  return r.width && s.visibility !== 'hidden' && !e.closest('p,li,td,h2,h3,output,label,span,figcaption,.sr,.skip') && (r.height < 40 || r.width < 24); }).map(e => (e.textContent || e.type).trim().slice(0, 30) + ' ' + Math.round(e.getBoundingClientRect().height))"""
WIDE = """() => { const w = document.documentElement.clientWidth; return [document.documentElement.scrollWidth > w ? 'PAGE SCROLLS SIDEWAYS ' + document.documentElement.scrollWidth : '',
  ...[...document.querySelectorAll('main *')].filter(e => { const r = e.getBoundingClientRect(); return r.right > w + 1 && !e.closest('.scroll,pre,svg,.hero,.pagehead,.sr'); }).slice(0, 3).map(e => e.tagName + '.' + e.className)].filter(Boolean) }"""
problems = 0
with sync_playwright() as p:
    b = p.chromium.launch()
    for theme in a.theme.split(","):
        for w in map(int, a.width.split(",")):
            ctx = b.new_context(viewport={"width": w, "height": {390: 844, 768: 1024}.get(w, 900)}, color_scheme=theme, reduced_motion="reduce")
            for n in want:
                pg = ctx.new_page()
                log = []
                pg.on("console", lambda m: log.append(m.text) if m.type in ("error", "warning") else None)
                pg.on("pageerror", lambda e: log.append(str(e)))
                pg.on("request", lambda r: log.append("OUTSIDE " + r.url) if not r.url.startswith(base) else None)
                pg.goto(base + names[n], wait_until="networkidle")
                found = pg.evaluate(WIDE) + [f"small target: {x}" for x in pg.evaluate(SMALL)] + [x for x in log if not (n == "404" and "404" in x)]
                problems += len(found)
                if found:
                    print(theme, w, n, found)
                pg.screenshot(path=str(WWW / "_shots" / f"{n}-{w}-{theme}.png"), full_page=True)
                pg.close()
            ctx.close()
    b.close()
print(len(want), "pages, problems:", problems)
