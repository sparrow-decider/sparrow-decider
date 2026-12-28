"""Pieces shared by every page: facts, icons, code blocks, the wire, charts, Markdown and page chrome."""
import hashlib
import html
import json
import re
from pathlib import Path

from snippets import S

BUILD = Path(__file__).resolve().parent
WWW = BUILD.parent
SITE = WWW.parent
CONF = json.loads((SITE / "facts.json").read_text())
FACTS = CONF["facts"]
E = html.escape
DRAFT = True          # build.py --final sets this to False

REPO, HF, PYPI, MAIL = CONF["repo"], CONF["huggingface"], CONF["pypi"], CONF["email"]
BLOB = f"{REPO}/blob/{CONF['default_branch']}/"
STRANDS = "https://github.com/strands-labs/strands-decider"
# One line each, printed at the first mention on a page.
SD_IS = "Strands Decider is an open source project for larger decision models, which usually run on a GPU. We build on it and are not affiliated with it."
JEV_IS = "Jev is a hosted decision API from TypeSafe."
JEVBENCH_IS = "JevBench is a public set of test tasks for decision models. " + JEV_IS


def fact(i):
    """The approved wording. A KeyError here means the fact is not approved, or gone."""
    return E(FACTS[i]["wording"], quote=False).replace("Sparrow edge model", "small Sparrow model")


def uses(*ids):
    for i in ids:
        fact(i)
    return ""


def dev(text="In development"):
    return f'<p><span class="tag">{text}</span></p>'


# ---- icons
SPRITE = (Path(__file__).parent / "icons.svg").read_text()


def icon(name, cls=""):
    m = re.search(rf'<symbol id="{name}" ([^>]*)>(.*?)</symbol>', SPRITE, re.S)
    return f'<svg {m.group(1)} aria-hidden="true"{f" class={cls}" if cls else ""}>{m.group(2)}</svg>'


COPY = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" aria-hidden="true"><rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>'
SUN = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4.5"/><path d="M12 7.5a4.5 4.5 0 0 1 0 9z" fill="currentColor"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.4 1.4M17.6 17.6 19 19M5 19l1.4-1.4M17.6 6.4 19 5"/></svg>'
MENU = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg>'
GITHUB = '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 .5a11.5 11.5 0 0 0-3.64 22.41c.58.1.79-.25.79-.56v-2c-3.2.7-3.88-1.37-3.88-1.37-.52-1.33-1.28-1.69-1.28-1.69-1.05-.72.08-.7.08-.7 1.16.08 1.77 1.19 1.77 1.19 1.03 1.77 2.7 1.26 3.36.96.1-.75.4-1.26.73-1.55-2.55-.29-5.24-1.28-5.24-5.68 0-1.26.45-2.28 1.19-3.09-.12-.29-.52-1.46.11-3.05 0 0 .97-.31 3.17 1.18a11 11 0 0 1 5.78 0c2.2-1.49 3.17-1.18 3.17-1.18.63 1.59.23 2.76.11 3.05.74.81 1.19 1.83 1.19 3.09 0 4.41-2.69 5.38-5.25 5.67.41.36.78 1.06.78 2.13v3.16c0 .31.21.67.8.56A11.5 11.5 0 0 0 12 .5z"/></svg>'


# ---- code
WORDS = {"python": r"from|import|def|return|if|else|for|in|print|None|True|False", "c": r"static|const|float|int|void|extern|uint8_t|asm",
         "bash": r"pip|python|sparrow-decider|cd|git|hf|curl|idf\.py", "json": None, "text": None}


def paint(code, lang):
    if lang not in WORDS or lang == "text":
        return E(code, quote=False)
    comment = {"python": r"#[^\n]*", "bash": r"(?<!\S)#[^\n]*", "c": r"/\*[\s\S]*?\*/|//[^\n]*", "json": r"(?!x)x"}[lang]
    kw = rf"(?<![\w-])(?:{WORDS[lang]})(?![\w-])" if WORDS[lang] else r"(?!x)x"
    rx = re.compile(rf'(?P<c>{comment})|(?P<s>"(?:[^"\\\n]|\\.)*")|(?P<n>(?<![\w.-])\d+(?:\.\d+)?f?\b)|(?P<k>{kw})|(?P<f>\b[A-Za-z_]\w*(?=\())')
    out, last = [], 0
    for m in rx.finditer(code):
        out += [E(code[last:m.start()], quote=False), f'<span class="{m.lastgroup}">{E(m.group(0), quote=False)}</span>']
        last = m.end()
    return "".join(out) + E(code[last:], quote=False)


def code(text, lang, name, out=None, outlabel="Prints"):
    tail = f'<p class="outlabel">{outlabel}</p><pre tabindex="0" aria-label="Output"><samp>{E(out, quote=False)}</samp></pre>' if out else ""
    return (f'<figure class="code"><figcaption><span>{name}</span><button class="copy js-only" type="button" data-copy="" aria-label="Copy: {E(re.sub("<[^>]+>", "", name))}">{COPY}<span class="l">Copy</span></button></figcaption>'
            f'<pre tabindex="0"><code>{paint(text, lang)}</code></pre>{tail}</figure>')


def snip(key, name, **kw):
    s = S[key]
    return code(s["code"], s["lang"], name, s.get("out"), **kw)


def install_button(cls="btn"):
    c = CONF["install"]
    return f'<button class="{cls} js-only" type="button" data-copy="{c}"><code>{c}</code>{COPY}<span class="l sr">Copy</span></button><noscript><code>{c}</code></noscript>'


def tabs(label, items):
    """items: (id, title, html). Without scripts every panel is visible under its title."""
    panels = "".join(f'<div class="panel" id="{i}"><h3 class="ptitle">{t}</h3>{h}</div>' for i, t, h in items)
    return f'<div data-tabs><div class="tablist" role="tablist" aria-label="{label}"></div>{panels}</div>'


# ---- the wire: each answer is a bird, and the picked one is in colour
BACK = "M18.58 36.9C19.94 21.41 29.32 9 43 9C50 9 54.5 13 55.7 18.6L61.5 21.6L54.9 24.2C54.89 24.27 54.88 24.34 54.87 24.42Q41.35 24.64 29.48 30.36Q24.11 32.95 18.58 36.9ZM43 17.2C43 18.8 44.3 20.1 45.9 20.1C47.5 20.1 48.8 18.8 48.8 17.2C48.8 15.6 47.5 14.3 45.9 14.3C44.3 14.3 43 15.6 43 17.2Z"
BREAST = "M2.5 55 3.88 53.53Q17.83 39.09 30.7 32.89Q41.76 27.56 54.33 27.23C51.36 39.76 41.34 47.5 26.5 47.5Z"


def bird(live=False):
    return f'<g class="bird{" live" if live else ""}"><path class="l" d="M30.5 46.5v5.2M36 45.5v6.2"/><path class="a" d="{BACK}"/><path class="b" d="{BREAST}"/></g>'


def lone_bird(cls=""):
    return f'<svg class="{cls}" viewBox="0 0 64 53" aria-hidden="true">{bird(True)}</svg>'


def shown(p):
    return "&lt;0.01" if 0 < p < .005 else f"{p:.2f}"


def _wire(opts, best, w, h, big, small, size, kind, alt):
    n, top, sag = len(opts), h * .58, h * .035
    out = [f'<path class="line" d="M{-w} {top - 4 * sag:.0f}L0 {top:.0f}Q{w / 2} {top + 2 * sag:.0f} {w} {top:.0f}L{2 * w} {top - 4 * sag:.0f}"/>']
    for i, (name, p) in enumerate(opts):
        x, on = w * (i + .5) / n, name == best
        y, k = top + 4 * sag * (x / w) * (1 - x / w), big if on else small
        c = " on" if on else ""
        out.append(f'<g transform="translate({x - 33 * k:.1f} {y - 51.6 * k:.1f}) scale({k})">{bird(on)}</g>'
                   f'<text class="o{c}" x="{x:.1f}" y="{y + size * 1.9:.1f}" font-size="{size}">{name}</text><text class="p{c}" x="{x:.1f}" y="{y + size * 3.25:.1f}" font-size="{size}">{shown(p)}</text>')
    return f'<svg class="wire {kind}" viewBox="0 0 {w} {h}" role="img" aria-label="{alt}">{"".join(out)}</svg>'


def wire(opts, best, message, wide=(1200, 290), hero=False):
    alt = E(f"{message} Sparrow picks {best}. Probabilities: " + ", ".join(f"{n} {'under 0.01' if 0 < p < .005 else format(p, '.2f')}" for n, p in opts) + ".")
    k = wide[1] / 290
    size = 24 if hero else max(16, round(24 * wide[0] / 1200))
    return (_wire(opts, best, *wide, 3.0 * k, 1.55 * k, size, "wide", alt)
            + _wire(opts, best, 350, 178, 1.75, .9, 14 if len(opts) < 5 else 13, "narrow", alt))


REFUND = [("flights", .0081), ("refunds", .9782), ("weather", .0048), ("calendar", .0089)]
DELHI = [("flights", .1288), ("refunds", .0244), ("weather", .1628), ("calendar", .684)]
ROVER = [("continue", .06), ("slow", .07), ("stop", .04), ("dock", .81), ("replan", .03)]


# ---- charts: a table whose rows carry bars, so the numbers are always readable
def bars(title, rows, peak=None):
    """rows: (label, number, text, ours). One scale, starting at zero."""
    peak = peak or max(r[1] for r in rows)
    body = "".join(f'<tr{" class=own" if own else ""}><th scope="row">{l}</th><td class="v">{t}</td><td class="t" aria-hidden="true"><i style="width:{v / peak * 100:.1f}%"></i></td></tr>' for l, v, t, own in rows)
    return f'<table class="bars"><caption>{title}</caption><tbody>{body}</tbody></table>'


def table(head, rows, caption=None):
    cap = f"<caption class=sr>{caption}</caption>" if caption else ""
    return ('<div class="scroll" tabindex="0" role="region" aria-label="' + E(caption or "Table") + f'"><table role="table">{cap}<thead role="rowgroup"><tr role="row">' + "".join(f'<th scope="col" role="columnheader">{h}</th>' for h in head)
            + "</tr></thead><tbody role=rowgroup>" + "".join('<tr role="row">' + "".join(f'<td role="cell" data-l="{E(re.sub("<[^>]+>", "", h))}">{c}</td>' for h, c in zip(head, r)) + "</tr>" for r in rows) + "</tbody></table></div>")


# ---- Markdown, only the parts the guide and the FAQ use
def slug(t):
    return re.sub(r"[^\w\- ]", "", re.sub(r"`|\*", "", t).lower()).strip().replace(" ", "-")


def inline(t):
    keep = []

    def hold(m):
        keep.append(f"<code>{E(m.group(1), quote=False)}</code>")
        return f"\0{len(keep) - 1}\0"
    t = E(re.sub(r"`([^`]+)`", hold, t), quote=False)
    t = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2">\1</a>', t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r'(?<!["\w/>])(https?://[^\s<),]+[^\s<),.])', r'<a href="\1">\1</a>', t)
    t = re.sub(rf"(?<![\w:]){re.escape(MAIL)}", f'<a href="mailto:{MAIL}">{MAIL}</a>', t)
    return re.sub(r"\0(\d+)\0", lambda m: keep[int(m.group(1))], t)


NAMES = {"python": "Python", "bash": "Terminal", "text": "Text"}


def markdown(src):
    L, i, out = src.splitlines(), 0, []
    while i < len(L):
        s = L[i]
        if not s.strip():
            i += 1
        elif s.startswith("```"):
            lang = s[3:].strip() or "text"
            j = i + 1
            while not L[j].startswith("```"):
                j += 1
            body, i = "\n".join(L[i + 1:j]), j + 1
            k = i
            while k < len(L) and not L[k].strip():
                k += 1
            res = None
            if lang != "text" and k < len(L) and L[k].startswith("```text"):
                j = k + 1
                while not L[j].startswith("```"):
                    j += 1
                res, i = "\n".join(L[k + 1:j]), j + 1
            out.append(code(body, lang, NAMES[lang], res))
        elif m := re.match(r"(#{2,4}) (.+)", s):
            n = len(m.group(1))
            out.append(f'<h{n} id="{slug(m.group(2))}">{inline(m.group(2))}</h{n}>')
            i += 1
        elif s.startswith("|"):
            rows = []
            while i < len(L) and L[i].startswith("|"):
                rows.append([inline(c.strip()) for c in re.split(r"(?<!\\)\|", L[i].strip().strip("|"))])
                i += 1
            out.append(table(rows[0], rows[2:], "Table: " + re.sub("<[^>]+>", "", ", ".join(h for h in rows[0] if h))))
        elif re.match(r"(- |\d+\. )", s):
            tag, items = ("ol" if s[0].isdigit() else "ul"), []
            while i < len(L) and (re.match(r"(- |\d+\. )", L[i]) or L[i].startswith("  ")):
                if L[i].startswith("  "):
                    items[-1] += " " + L[i].strip()
                else:
                    items.append(re.sub(r"^(- |\d+\. )", "", L[i]))
                i += 1
            check = all(x.startswith("[ ] ") for x in items)
            out.append(f'<{tag}{" class=check" if check else ""}>' + "".join(f"<li>{inline(x[4:] if check else x)}</li>" for x in items) + f"</{tag}>")
        elif s.strip() == "---":
            i += 1
        else:
            p = []
            while i < len(L) and L[i].strip() and not re.match(r"(#{2,4} |```|\||- |\d+\. )", L[i]):
                p.append(L[i].strip())
                i += 1
            out.append(f"<p>{inline(' '.join(p))}</p>")
    return "\n".join(out)


# ---- page chrome
# What can be installed today comes first. The two pages about things in development sit apart, with their label.
NAV = [("use-cases/", "Use cases"), ("models/", "Models"), ("benchmarks/", "Benchmarks"), ("limits/", "Limits"), ("pricing/", "Open and paid")]
DEVNAV = [("server/", "Server"), ("tools/", "Tools")]
MORE = [("quickstart/", "Quickstart"), ("how-it-works/", "How it works"), ("guide/", "Guide"), ("faq/", "FAQ"), ("about/", "About"), ("contact/", "Contact")]


def pick(*paths):
    return [(p, dict(NAV + DEVNAV + MORE)[p]) for p in paths]


def asset(path):
    return f"/assets/{path}?v={hashlib.sha256((WWW / 'assets' / path).read_bytes()).hexdigest()[:8]}"


BOOT = '<script>document.documentElement.classList.add("js");try{var t=localStorage.getItem("sd-theme");if(t==="light"||t==="dark")document.documentElement.dataset.theme=t}catch(e){}</script>'


def links(items, here):
    return "".join(f'<a href="/{h}"{" aria-current=page" if here.startswith(h) else ""}>{t}</a>' for h, t in items)


def page(path, title, desc, body, og="og.png", og_alt="Sparrow Decider", extra="", noindex=False, module=""):
    url = CONF["site"] + path
    robots = '<meta name="robots" content="noindex">\n' if noindex or DRAFT else ""
    seo = "" if noindex else f'''<link rel="canonical" href="{url}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Sparrow Decider">
<meta property="og:title" content="{E(title)}">
<meta property="og:description" content="{E(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{CONF["site"]}assets/img/{og}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{E(og_alt)}">
<meta name="twitter:card" content="summary_large_image">
'''
    logo = '<img class="on-dark" src="/assets/img/wordmark-on-dark.svg" alt="" width="193" height="34"><img class="on-light" src="/assets/img/wordmark-on-light.svg" alt="" width="193" height="34">'
    ext = lambda h, t: f'<li><a href="{h}">{t}</a></li>'
    col = lambda items: "".join(f'<li><a href="/{h}">{t}</a></li>' for h, t in items)
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{E(title)}</title>
<meta name="description" content="{E(desc)}">
{robots}{seo}<meta name="color-scheme" content="dark light">
<meta name="theme-color" content="#10211C" media="(prefers-color-scheme: dark)">
<meta name="theme-color" content="#F3F6EC" media="(prefers-color-scheme: light)">
<link rel="icon" href="/assets/img/favicon.svg" type="image/svg+xml">
<link rel="icon" href="/assets/img/favicon-32.png" sizes="32x32" type="image/png">
<link rel="apple-touch-icon" href="/assets/img/apple-touch-icon.png">
<link rel="preload" href="/assets/fonts/Sora.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/assets/fonts/Inter.woff2" as="font" type="font/woff2" crossorigin>
{BOOT}
<link rel="stylesheet" href="{asset("tokens.css")}">
<link rel="stylesheet" href="{asset("grounds.css")}">
<link rel="stylesheet" href="{asset("styles.css")}">
{extra}</head>
<body>
<a class="skip" href="#main">Skip to the content</a>
<div id="status" class="sr" role="status"></div>
{'<aside class="draft" aria-label="Draft notice">DRAFT. Not published. Wording and numbers are waiting for approval.</aside>' if DRAFT else ""}
<header class="top"><div class="wrap">
<a class="brand" href="/" aria-label="Sparrow Decider, home">{logo}</a>
<nav class="nav" aria-label="Main">{links(NAV, path)}<span class="navdev"><span class="tag"><span class="t">In development</span></span>{links(DEVNAV, path)}</span></nav>
<button class="icon js-only" id="theme" type="button" aria-label="Switch theme">{SUN}</button>
<a class="icon" href="{REPO}" aria-label="Sparrow Decider on GitHub">{GITHUB}</a>
<a class="btn main slim" href="/quickstart/">Quickstart</a>
<details class="menu"><summary class="icon" aria-label="Menu">{MENU}</summary><nav aria-label="Menu">{links(NAV + MORE, path)}<p class="devlabel"><span class="tag">In development, cannot be installed yet</span></p>{links(DEVNAV, path)}</nav></details>
</div></header>
<main id="main" tabindex="-1">
{body}
</main>
<footer class="foot"><div class="wrap">
<div class="fcols">
<div class="fbrand"><a class="brand" href="/" aria-label="Sparrow Decider, home">{logo}</a>
<p class="muted">Small models for the small decisions in agentic workflows.</p>{install_button("btn slim")}</div>
<div><h2>Product</h2><ul>{col(pick("use-cases/", "models/", "quickstart/", "pricing/"))}{"".join(f'<li><a href="/{h}">{t}, in development</a></li>' for h, t in DEVNAV)}</ul></div>
<div><h2>Learn</h2><ul>{col(pick("how-it-works/", "guide/", "benchmarks/", "limits/", "faq/"))}</ul></div>
<div><h2>Project</h2><ul>{ext(REPO, "GitHub")}{ext(PYPI, "PyPI")}{ext(HF, "Hugging Face")}{col(pick("about/", "contact/"))}</ul></div>
</div>
<div class="legal"><p>Made by <a href="/about/">Vivek Raja</a>, AWS AI Hero. {CONF["independence"]}</p>
<p>Code under <a href="{BLOB}LICENSE">Apache-2.0</a>. Some model weights derive from MIT-licensed models by MinishLab and Johns Hopkins CLSP. The licence notices for the MinishLab and Johns Hopkins weights are in the <a href="{BLOB}NOTICE">NOTICE</a>. The server in development builds on Google Gemma 4 open weights and on Strands Decider, an open source project for larger decision models. Everyone is credited on the <a href="/about/#credits">about page</a>.</p>
<p>This site sets no cookies and has no trackers.</p></div>
</div></footer>
<script src="{asset("main.js")}" defer></script>
{module}</body>
</html>
'''


def pagehead(title, lead, crumb="", extra=""):
    c = f'<p class="crumb">{crumb}</p>' if crumb else ""
    return f'<div class="pagehead night"><div class="wrap">{c}<h1>{title}</h1><p class="lead">{lead}</p>{extra}</div>{lone_bird("perch")}</div>'


def section(body, cls="", id_="", head="", lead=""):
    h = f'<div class="head"><h2>{head}</h2>{f"<p class=lead>{lead}</p>" if lead else ""}</div>' if head else ""
    return f'<section class="section {cls}"{f" id={id_}" if id_ else ""}><div class="wrap">{h}{body}</div></section>'


def next_step(text, href, label, second=""):
    return section(f'<div class="next"><h2 class="term">{text}</h2><div class="row"><a class="btn main" href="{href}">{label}</a>{second}</div></div>', "nextband")
