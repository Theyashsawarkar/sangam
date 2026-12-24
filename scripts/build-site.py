#!/usr/bin/env python3
"""Builds this project's website (served from docs/) from its README.md, CHANGELOG.md and docs/adr/*.md, with the
details in site.toml. Every site of the family is the same page as Vayu's own (vayu.theyashsawarkar.dev): its
home.css, home.js and fonts are copied in at build time (from ~/dotfiles/assets, else the live site), so they all
look exactly alike and follow Vayu when it changes. The dock is Alaṅkāra's (alankara.theyashsawarkar.dev): the kit's
pinned copy (assets/alankara/: the whole release with its stamp, so `alankara sync --check` can vouch for it) comes along.

    python3 scripts/build-site.py           # write docs/
    python3 scripts/build-site.py --check   # exit 1 if this site's own pages would change (CI)

site.toml: name, sanskrit, meaning, tagline, kind, logo, shloka (two lines), shloka_meaning, shloka_source; optional
lead and more (the pitch), [[ideas]] (title, text, icon: three of them), why_title, why_text, install_kosha,
install_hand, install_does, install_text, signoff, demo (a page copied to try.html), [tour] (len, label,
[[tour.chapters]] t, name, keys) for the recording in assets/tour/ (tour.webm, tour.mp4, poster.webp), and generate
("module:function", a site's own extra pages: called with this repo's root and this builder, it returns
{path in docs/: bytes}).

The same file lives in every repository of the family (Vayu's tools): change it in one, copy it to all.
Standard library only; fontTools, when installed, cuts the Devanagari font to the letters the site uses, and ffmpeg,
when installed, makes the pictures' AVIF/WebP sizes and tiny previews (docs/assets/sized/, reused from there when it
is missing, as in CI).
"""
import base64
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs")
GH = "https://github.com/Theyashsawarkar"
# Every tool's site has its own address: https://<tool>.theyashsawarkar.dev/
# (a CNAME record per tool, and docs/CNAME, which this writes).
DOMAIN = "theyashsawarkar.dev"


def home(n):
    return f"https://{n}.{DOMAIN}/"


# The family: every project with a site like this one.
FAMILY = [
    ("Desktop", [("vayu", "वायु", "the keyboard-driven Wayland desktop")]),
    ("Apps", [("kosha", "कोश", "package manager"), ("nada", "नाद", "music player"),
              ("drishya", "दृश्य", "video player"), ("darshan", "दर्शन", "document viewer"),
              ("sangam", "संगम", "pull requests in the terminal"),
              ("narada", "नारद", "mail and chat in the terminal"), ("pattan", "पत्तन", "ports and tunnels"),
              ("nauka", "नौका", "Docker in the terminal"), ("vaikhari", "वैखरी", "posts to X and LinkedIn"),
              ("dvarapala", "द्वारपाल", "commands for AI agents, approved"), ("pramana", "प्रमाण", "password prompts"),
              ("vesha", "वेष", "Claude Code accounts"), ("vishvakarma", "विश्वकर्मा", "skills for every AI agent"),
              ("sutradhar", "सूत्रधार", "browser hands for AI agents"),
              ("pranali", "प्रणाली", "one pipe from agents to tools"),
              ("ekatva", "एकत्व", "phone and laptop, linked"), ("vagdevi", "वाग्देवी", "book reader for Android"),
              ("varna", "वर्ण", "theme engine"), ("vinyasa", "विन्यास", "settings"),
              ("vyakarana", "व्याकरण", "key grammar")]),
    ("Vyom", [("vyom", "व्योम", "panels runtime")]),
    ("Vyom tools", [("dvara", "द्वार", "apps"), ("ganit", "गणित", "calculator"), ("smriti", "स्मृति", "clipboard"),
                    ("bhava", "भाव", "emoji"), ("tarang", "तरंग", "Wi‑Fi"), ("setu", "सेतु", "Bluetooth"),
                    ("doot", "दूत", "phone"), ("patra", "पात्र", "Docker"), ("akashvani", "आकाशवाणी", "notifications"),
                    ("raga", "राग", "YouTube"), ("mudra", "मुद्रा", "keybindings"), ("urja", "ऊर्जा", "battery"),
                    ("vishram", "विश्राम", "power menu"), ("kendra", "केन्द्र", "quick settings"),
                    ("darpana", "दर्पण", "phone, mirrored")]),
]
# Each tool's signature colour (site.toml "color"): Vayu's Spatial hues.
COLORS = {"rosewater": "#f6e1d8", "mauve": "#c9b6f2", "red": "#ff9389", "peach": "#f7b07d", "yellow": "#f3d47f",
          "green": "#8ee2a6", "teal": "#82ddd5", "sky": "#8fd6ec", "sapphire": "#7cc3ec", "blue": "#93c4ff", "lavender": "#b8c2ff",
          "pink": "#f4b4cc", "rose": "#f4b4cc"}


# ===================================================================== markdown
def slug(text):
    s = re.sub(r"<[^>]+>", "", text).lower()
    s = re.sub(r"[^\w\s-]", "", s, flags=re.U)
    return re.sub(r"[\s]+", "-", s).strip("-")


def inline(text, link_map):
    """Inline markdown: code, images, links, bold, italics. HTML passes through."""
    codes = []

    def keep_code(m):
        codes.append(f"<code>{html.escape(m.group(1))}</code>")
        return f"\x00{len(codes) - 1}\x00"
    t = re.sub(r"`([^`]+)`", keep_code, text)

    def img(m):
        return f'<img alt="{html.escape(m.group(1), quote=True)}" src="{link_map(m.group(2))}" loading="lazy">'
    t = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)", img, t)

    def link(m):
        return f'<a href="{link_map(m.group(2))}">{m.group(1)}</a>'
    t = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<![\w*])\*([^*\s][^*]*)\*(?![\w*])", r"<em>\1</em>", t)
    t = re.sub(r"(?<![\"'=/])(https?://[^\s<)]+[^\s<).,:;])", r'<a href="\1">\1</a>', t) if "<a " not in t else t
    return re.sub(r"\x00(\d+)\x00", lambda m: codes[int(m.group(1))], t)


def markdown(md, link_map=lambda u: u, toc=None, shift=0):
    """A small Markdown renderer: headings, paragraphs, lists (nested by
    indent), fenced code, tables, blockquotes, raw HTML blocks."""
    lines = md.splitlines()
    out, i = [], 0

    def para(buf):
        if buf:
            out.append("<p>" + inline(" ".join(x.strip() for x in buf), link_map) + "</p>")
    buf = []
    while i < len(lines):
        line = lines[i]
        if line.startswith("```"):
            para(buf), buf.clear()
            lang = line[3:].strip()
            code = []
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                code.append(lines[i])
                i += 1
            out.append(f'<pre class="code" data-lang="{html.escape(lang)}"><code>{html.escape(chr(10).join(code))}</code></pre>')
            i += 1
            continue
        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if m:
            para(buf), buf.clear()
            level = min(6, len(m.group(1)) + shift)
            text = inline(m.group(2).strip(), link_map)
            sid = slug(m.group(2))
            if toc is not None and level in (2, 3):
                toc.append((level, sid, re.sub(r"<[^>]+>", "", text)))
            out.append(f'<h{level} id="{sid}"><a class="anchor" href="#{sid}">#</a>{text}</h{level}>')
            i += 1
            continue
        if line.strip().startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|?\s*:?-{2,}", lines[i + 1]):
            para(buf), buf.clear()
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(lines[i])
                i += 1
            cells = lambda r: [c.strip() for c in re.split(r"(?<!\\)\|", r.strip().strip("|"))]
            head, body = cells(rows[0]), [cells(r) for r in rows[2:]]
            t = ['<div class="table"><table><thead><tr>'] + [f"<th>{inline(c, link_map)}</th>" for c in head] + ["</tr></thead><tbody>"]
            for r in body:
                t.append("<tr>" + "".join(f"<td>{inline(c.replace(chr(92) + '|', '|'), link_map)}</td>" for c in r) + "</tr>")
            out.append("".join(t) + "</tbody></table></div>")
            continue
        if line.startswith(">"):
            para(buf), buf.clear()
            q = []
            while i < len(lines) and lines[i].startswith(">"):
                q.append(lines[i][1:].lstrip())
                i += 1
            out.append("<blockquote>" + markdown("\n".join(q), link_map) + "</blockquote>")
            continue
        if re.match(r"^\s*([-*]|\d+\.)\s+", line):
            para(buf), buf.clear()
            items = []
            while i < len(lines) and (re.match(r"^\s*([-*]|\d+\.)\s+", lines[i]) or
                                      (lines[i].startswith("  ") and lines[i].strip() and items)):
                if re.match(r"^\s*([-*]|\d+\.)\s+", lines[i]):
                    indent = len(lines[i]) - len(lines[i].lstrip())
                    ordered = bool(re.match(r"^\s*\d+\.", lines[i]))
                    items.append([indent, ordered, re.sub(r"^\s*([-*]|\d+\.)\s+", "", lines[i])])
                else:
                    items[-1][2] += " " + lines[i].strip()
                i += 1
            out.append(_list(items, link_map))
            continue
        if re.match(r"^\s*<(p|div|picture|table|details|img|br|hr|h\d)\b", line) or line.strip().startswith("<!--"):
            para(buf), buf.clear()
            block = []
            while i < len(lines) and lines[i].strip():
                block.append(lines[i])
                i += 1
            raw = "\n".join(block)
            raw = re.sub(r'(src|srcset|href)="(?!https?:|#|mailto:)([^"]+)"', lambda m: f'{m.group(1)}="{link_map(m.group(2))}"', raw)
            out.append(raw)
            continue
        if re.match(r"^\s*(-{3,}|\*{3,})\s*$", line):
            para(buf), buf.clear()
            out.append("<hr>")
            i += 1
            continue
        if not line.strip():
            para(buf), buf.clear()
        else:
            buf.append(line)
        i += 1
    para(buf)
    return "\n".join(out)


def _list(items, link_map, base=None):
    if not items:
        return ""
    base = items[0][0] if base is None else base
    tag = "ol" if items[0][1] else "ul"
    out, j = [f"<{tag}>"], 0
    while j < len(items):
        indent, _, text = items[j]
        sub = []
        k = j + 1
        while k < len(items) and items[k][0] > indent:
            sub.append(items[k])
            k += 1
        out.append("<li>" + inline(text, link_map) + (_list(sub, link_map) if sub else "") + "</li>")
        j = k
    out.append(f"</{tag}>")
    return "".join(out)


# ===================================================================== pages


def esc(s):
    return html.escape(str(s), quote=True)



# ===================================================================== the kit
# The page is Vayu's own (vayu.theyashsawarkar.dev): the same home.css and home.js, the same fonts. They are taken from
# a local Vayu checkout when there is one (~/dotfiles), else from the live site, so every tool's site looks exactly
# like Vayu's and follows it when it changes. The Devanagari face is cut down to the letters this site uses.
KIT_LOCAL = os.path.expanduser(os.environ.get("VAYU_SITE_KIT", "~/dotfiles/assets"))
KIT_URL = "https://vayu.theyashsawarkar.dev/assets/"
KIT_FILES = ["home.css", "home.js", "fonts/inter.woff2", "fonts/jetbrains-mono-latin.woff2",
             "fonts/instrument-serif-italic.woff2", "tour/backdrop.webp",
             "alankara/dock.css", "alankara/dock.js", "alankara/dock.mjs", "alankara/alankara.json"]
TIRO_URL = "https://github.com/google/fonts/raw/main/ofl/tirodevanagarisanskrit/TiroDevanagariSanskrit-Regular.ttf"
CACHE = os.path.expanduser("~/.cache/vayu-site")


def kit(path):
    local = os.path.join(KIT_LOCAL, path)
    if os.path.isfile(local):
        return open(local, "rb").read()
    import urllib.request
    with urllib.request.urlopen(KIT_URL + path, timeout=30) as r:
        return r.read()


def tiro(text):
    """The Devanagari face, cut to the letters in `text` (fontTools when it's installed, else the whole font)."""
    os.makedirs(CACHE, exist_ok=True)
    ttf = os.path.join(CACHE, "TiroDevanagariSanskrit-Regular.ttf")
    if not os.path.isfile(ttf):
        import urllib.request
        with urllib.request.urlopen(TIRO_URL, timeout=60) as r:
            open(ttf, "wb").write(r.read())
    try:
        from fontTools import subset
        opts = subset.Options()
        opts.flavor = "woff2"
        opts.layout_features = ["*"]
        f = subset.load_font(ttf, opts)
        s = subset.Subsetter(opts)
        s.populate(text=text + "।॥ ")
        s.subset(f)
        import io
        buf = io.BytesIO()
        subset.save_font(f, buf, opts)
        return buf.getvalue()
    except ImportError:
        return open(ttf, "rb").read()


# ===================================================================== icons (Vayu's, 24 px line icons)
def svg(body, size=18, cls="ic", fill="none"):
    return (f'<svg class="{cls}" width="{size}" height="{size}" viewBox="0 0 24 24" fill="{fill}" stroke="currentColor" '
            f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{body}</svg>')


ICON = {
    "tour": '<rect x="3" y="5" width="18" height="14" rx="4"/><path d="M10 9.5v5l4.5-2.5Z" fill="currentColor"/>',
    "features": '<path d="M12 3.5l2.4 5 5.4.6-4 3.7 1.1 5.4L12 15.5l-4.9 2.7 1.1-5.4-4-3.7 5.4-.6Z"/>',
    "install": '<path d="M12 4v11M7 10.5l5 5 5-5"/><path d="M5 20h14"/>',
    "docs": '<path d="M2.5 5.5c3-1.3 6.2-1.3 9.5.8 3.3-2.1 6.5-2.1 9.5-.8v13c-3-1.3-6.2-1.3-9.5.8-3.3-2.1-6.5-2.1-9.5-.8Z"/><path d="M12 6.3v13"/>',
    "github": '<path d="M9 19c-4.3 1.4-4.3-2.5-6-3m12 5v-3.5c0-1 .1-1.4-.5-2 2.8-.3 5.5-1.4 5.5-6a4.6 4.6 0 0 0-1.3-3.2 4.2 4.2 0 0 0-.1-3.2s-1.1-.3-3.5 1.3a12.3 12.3 0 0 0-6.2 0C6.5 2.8 5.4 3.1 5.4 3.1a4.2 4.2 0 0 0-.1 3.2A4.6 4.6 0 0 0 4 9.5c0 4.6 2.7 5.7 5.5 6-.6.6-.6 1.2-.5 2V21"/>',
    "release": '<path d="M3.5 12.6V4.5a1 1 0 0 1 1-1h8.1a1 1 0 0 1 .7.3l7.2 7.2a1 1 0 0 1 0 1.4l-8.1 8.1a1 1 0 0 1-1.4 0l-7.2-7.2a1 1 0 0 1-.3-.7Z"/><circle cx="8" cy="8" r="1.4" fill="currentColor"/>',
    "bug": '<path d="M8 6.5V5a4 4 0 0 1 8 0v1.5"/><rect x="6" y="6.5" width="12" height="13" rx="6"/><path d="M12 11v8.5M3 12h3M18 12h3M4 7l2.5 1.5M20 7l-2.5 1.5M4 18l2.5-1.5M20 18l-2.5-1.5"/>',
    "back": '<path d="M15 5l-7 7 7 7"/>',
    # the ideas' orbs: site.toml [[ideas]] icon = one of these
    "keys": '<rect x="2.5" y="6" width="19" height="12" rx="3.5"/><path d="M6.5 10h.01M10 10h.01M13.5 10h.01M17 10h.01M8 14h8"/>',
    "look": '<circle cx="12" cy="12" r="8.5"/><path d="M12 3.5a8.5 8.5 0 0 0 0 17Z" fill="currentColor" stroke="none"/>',
    "file": '<path d="M6 3.5h8l4 4V19a1.5 1.5 0 0 1-1.5 1.5h-10A1.5 1.5 0 0 1 5 19V5a1.5 1.5 0 0 1 1-1.5Z"/><path d="M14 3.5V8h4M8.5 12.5h7M8.5 16h5"/>',
    "bolt": '<path d="M13 2.5 4.5 13.5H12l-1 8 8.5-11H12Z"/>',
    "shield": '<path d="M12 3 4.5 6v5.5c0 4.6 3.2 8.2 7.5 9.5 4.3-1.3 7.5-4.9 7.5-9.5V6Z"/><path d="m8.8 12 2.2 2.2 4.2-4.4"/>',
    "live": '<path d="M3 12h3.5l2.5-6 4 12 2.5-6H21"/>',
    "plug": '<path d="M9 3v5M15 3v5M6.5 8h11v3a5.5 5.5 0 0 1-11 0Z"/><path d="M12 16.5V21"/>',
    "agent": '<rect x="4.5" y="7" width="15" height="12" rx="4"/><path d="M12 3.5V7M9.5 12.5h.01M14.5 12.5h.01M9.5 16h5"/>',
    "eye": '<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12Z"/><circle cx="12" cy="12" r="3"/>',
    "layers": '<path d="M12 3.5 2.5 8.5 12 13.5l9.5-5Z"/><path d="m2.5 12.5 9.5 5 9.5-5M2.5 16.5l9.5 5 9.5-5"/>',
    "phone": '<rect x="7" y="2.5" width="10" height="19" rx="3"/><path d="M11 18h2"/>',
    "music": '<path d="M9 18V5.5l11-2V16"/><circle cx="6.5" cy="18" r="2.5"/><circle cx="17.5" cy="16" r="2.5"/>',
}
ORBS = ["keys", "live", "file"]


def fl(cls, href, label, icon):
    return (f'<a class="fl {cls}" href="{href}" aria-label="{label}"><span class="ic">{svg(ICON[icon], 17, "")}</span>'
            f'<span class="lb" aria-hidden="true"><span class="t">{label}</span></span></a>')


# ===================================================================== README parts
def section(md, title):
    """The body of the README's `## title` (or `### title`) section, without its heading."""
    m = re.search(rf"^(#{{2,3}}) {re.escape(title)}\s*$", md, re.M)
    if not m:
        return ""
    level = len(m.group(1))
    rest = md[m.end():]
    end = re.search(rf"^#{{1,{level}}} ", rest, re.M)
    return rest[:end.start()] if end else rest


def bullets(text):
    """Top-level bullets of a markdown list, each as one string (continuation lines joined)."""
    items, cur = [], None
    for line in text.splitlines():
        if re.match(r"^[-*] ", line):
            if cur is not None:
                items.append(cur)
            cur = line[2:].strip()
        elif cur is not None and line.startswith("  ") and line.strip():
            cur += " " + line.strip()
        elif cur is not None and not line.strip():
            items.append(cur)
            cur = None
    if cur is not None:
        items.append(cur)
    return items


def first_paragraph(md):
    """The README's first plain paragraph after its identity block and the "> *Name* is Sanskrit" line."""
    body = md.split("<!-- /identity -->")[-1]
    for block in re.split(r"\n\s*\n", body):
        b = block.strip()
        if not b or b.startswith(("<", ">", "#", "|", "```", "-", "*", "!")):
            continue
        return " ".join(b.split())
    return ""


def first_sentence(s):
    """A feature's first sentence (the home page shows that; the guide keeps the rest). Never cuts inside `code`."""
    depth, i = 0, 0
    while i < len(s):
        c = s[i]
        if c == "`":
            depth ^= 1
        elif not depth and c in ".;" and (i + 1 == len(s) or s[i + 1] == " ") and not s[max(0, i - 3):i].lower().endswith(("e.g", "i.e", "etc", "vs")):
            return clip(s[:i + 1] if c == "." else s[:i] + ".")
        i += 1
    return clip(s)


def clip(s, n=200):
    """At most about n characters, cut at a word (never inside `code` or a [link]), with an ellipsis."""
    if len(s) <= n:
        return s
    cut = s[:n]
    for opener, closer in (("`", "`"), ("[", ")")):
        if cut.count(opener) > cut.count(closer) or (opener == "`" and cut.count("`") % 2):
            cut = cut[:cut.rfind(opener)]
    return cut[:cut.rfind(" ")].rstrip(",;:(") + "…"


def code_block(text):
    m = re.search(r"```(?:sh|bash|console)?\n(.*?)```", text, re.S)
    return m.group(1).strip() if m else ""


def strip_md(s):
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    return re.sub(r"[*_`]", "", s)


# ===================================================================== the page shell
def shell(meta, title, description, body, depth=0, dock_tabs="", extra_head=""):
    up = "../" * depth
    name = meta["name"]
    # Home is where you are on the home page's top, and on any page no tab claims (the dock's no-script look too)
    home_on = "" if 'class="on"' in dock_tabs else ' on" aria-current="page'
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<meta name="theme-color" content="#000000">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:image" content="{home(name)}assets/tour/poster.webp">
<link rel="icon" href="{up}assets/logo.svg" type="image/svg+xml">
<link rel="preload" href="{up}assets/fonts/inter.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="{up}assets/fonts/tiro-vayu.woff2" as="font" type="font/woff2" crossorigin>
<script>/* the page waits, hidden, for its fonts (home.js then adds "ready"); if that never comes, show it anyway */
document.documentElement.classList.add("js");setTimeout(function(){{document.documentElement.classList.add("ready")}},2500)</script>
<link rel="stylesheet" href="{up}assets/alankara/dock.css">
<link rel="stylesheet" href="{up}assets/home.css">
<script src="{up}assets/alankara/dock.js" defer></script>
<script src="{up}assets/home.js" defer></script>{extra_head}
</head>
<body id="top">
<canvas class="breeze" aria-hidden="true"></canvas>
{body}
<nav class="dock" aria-label="Sections">
  <a class="home{home_on}" href="{up}index.html#top" aria-label="{esc(name)}, to the top"><img src="{up}assets/logo.svg" alt="" width="34" height="34"></a>
  <div class="tabs">
{dock_tabs}  </div>
</nav>
</body>
</html>
"""


def tab(href, icon, label, on=False):
    cur = ' class="on" aria-current="page"' if on else ""
    return f'    <a href="{href}"{cur}>{svg(ICON[icon])}<span class="lb">{label}</span></a>\n'


def extra_tabs(meta, depth, active=""):
    """A site's own pages in the dock (site.toml [[tabs]]: label, href from the site's root, icon, key for `active`)."""
    up = "../" * depth
    return "".join(tab(up + t["href"], t.get("icon", "file"), t["label"], active == t.get("key", t["label"].lower()))
                   for t in meta.get("tabs", []))


def page(meta, title, body, depth=0, active="", *_rest, **_kw):
    """For a site's own extra pages (e.g. vishvakarma's skills): its HTML body as a reading page. `title` may end in
    " · <name>"; the page heading is what comes before it."""
    head = title.split(" · ")[0]
    return doc_page(meta, head, "", body, [], depth, active)


def signoff(meta):
    name = meta["name"]
    note = meta.get("signoff", f"Thanks for looking. {name} is one of the tools I use every day in Vayu, and it's free and "
                                 f"open source: use it on its own, or with the whole desktop.")
    return f"""<footer class="signoff">
  <p class="sig">— Yash</p>
  <p class="note">{inline(note, lambda u: u)}</p>
  <div class="row">
    <span class="small">© 2026 · <a href="https://theyashsawarkar.dev/">Yash Sawarkar</a> · part of <a href="https://vayu.theyashsawarkar.dev/">Vayu</a> · MIT licence</span>
    <nav class="links" aria-label="Project">
      {fl("gh", f"{GH}/{name}", "GitHub", "github")}
      {fl("rel", f"{GH}/{name}/releases", "Releases", "release")}
      {fl("bug", f"{GH}/{name}/issues", "Report a problem", "bug")}
    </nav>
  </div>
</footer>"""


# ===================================================================== the home page
def home_page(meta, md, changelog, adrs, has_guide_sections, assets):
    name = meta["name"]
    l1, _, l2 = meta["shloka"].partition("\n")
    lead = meta.get("lead") or meta["tagline"]
    more = meta.get("more") or first_paragraph(md)
    link = lambda u: u
    # the first screen: the verse, then the pitch beside the recording (or, until it has one, the screenshot)
    tour = assets.get("tour")
    hero_sizes = "(max-width:900px) 88vw, (max-width:1100px) and (max-aspect-ratio:4/5) 88vw, 48vw"
    if tour:
        # the poster is in the page (the first screen's picture: loaded first, on its tiny preview); home.js adds the player
        cover, lq = picture(tour["poster"], assets["files"], "", "cover", hero_sizes, eager=True)
        cover = cover.replace('alt=""', 'alt="" aria-hidden="true"')
        on_lq = f' style="--lq:url({lq})"' if lq else ""
        figure = (f'<figure class="video{" sm-lq" if lq else ""}" id="tour" aria-label="A tour of {esc(name)}"{on_lq}>{cover}</figure>\n'
                  f'    <script type="application/json" id="tour-data">{json.dumps(tour, ensure_ascii=False)}</script>')
    elif assets.get("shot"):
        still, _ = picture(assets["shot"], assets["files"], f'{esc(name)}: {esc(meta["tagline"])}', sizes=hero_sizes, eager=True)
        figure = f'<figure class="video still{" cut" if assets.get("cut") else ""}" id="tour">{still}</figure>'
    else:
        figure = ""
    # a retired tool (site.toml [retired] by, why): its page stays for anyone who still wants it, and says what replaced it
    ret = meta.get("retired")
    retired = (f'<p class="retired"><span class="dot" aria-hidden="true"></span><span>Retired from Vayu: {inline(ret["why"], link)} '
               f'It still works, and its code stays here for anyone who wants it.</span></p>') if ret else ""
    early = meta.get("early")     # a tool still early in development (site.toml [early] why): said plainly, up front
    if early and not ret:
        retired = (f'<p class="retired early"><span class="dot" aria-hidden="true"></span><span>Early in development: '
                   f'{inline(early["why"], link)}</span></p>')
    cta = (f'<a class="btn primary" href="{home(ret["by"])}">Use {esc(ret.get("by_name", ret["by"]))} instead</a><a class="btn" href="#install">Install {esc(name)} anyway</a>'
           if ret else
           f'<a class="btn primary" href="#install">Install {esc(name)}</a>'
           + ('<a class="btn" href="try.html">Try it in your browser</a>' if meta.get("demo") else '<a class="btn" href="#features">See what it does</a>'))
    hero = f"""<header class="hero">
  <a class="brand" href="#top" aria-label="{esc(name)}"><img class="logo tile" src="assets/logo.svg" alt="" width="76" height="76"><span aria-hidden="true">{esc(name)}</span></a>
  <h1 class="verse{' long' if max(len(l1.strip()), len(l2.strip())) > 30 else ''}" lang="sa"><span class="sr-only" lang="en">{esc(name)}. </span><span class="l1">{esc(l1.strip())}</span><span class="l2">{esc(l2.strip())}</span></h1>
  <p class="gloss">{esc(meta["shloka_meaning"])}<cite>{esc(meta["shloka_source"])}</cite></p>
  <div class="hero-row">
    <div class="pitch">
      {retired}<p class="lead">{inline(lead, link)}</p>
      <p class="more">{inline(more, link)}</p>
      <div class="cta">{cta}</div>
    </div>
    {figure}
  </div>
</header>"""

    # three ideas (site.toml [[ideas]]); until a tool has them, its first three features stand in
    feats = bullets(section(md, "Features"))
    ideas = meta.get("ideas") or []
    if not ideas:
        for f in feats[:3]:
            m = re.match(r"\*\*(.+?)\*\*[:.]?\s*(.*)", f)
            if m:
                ideas.append({"title": m.group(1).rstrip(":"), "text": first_sentence(m.group(2))})
    idea_html = "".join(
        f'<div class="idea"><span class="orb" aria-hidden="true">{svg(ICON[i.get("icon") or ORBS[k % 3]], 22, "")}</span>'
        f'<h3>{inline(i["title"], link)}</h3><p>{inline(i["text"], link)}</p></div>' for k, i in enumerate(ideas[:3]))
    why = (f"""<section id="why" class="block" aria-labelledby="why-h">
    <div class="head"><h2 id="why-h">{esc(meta.get("why_title", "Made to stay out of your way"))}</h2><p>{inline(meta.get("why_text", f"What {name} is built around."), link)}</p></div>
    <div class="ideas glass">{idea_html}</div>
  </section>""" if idea_html else "")

    # every feature from the README, as rows of glass
    rows = []
    for f in feats:
        m = re.match(r"\*\*(.+?)\*\*[:.]?\s*(.*)", f)
        t, d = (m.group(1).rstrip(":"), m.group(2)) if m else ("", f)
        rows.append(f'<div class="feat">{f"<b>{inline(t, link)}</b>" if t else ""}<span>{inline(first_sentence(d), link)}</span></div>')
    features = (f"""<section id="features" class="block" aria-labelledby="features-h">
    <div class="head"><h2 id="features-h">What it does</h2><p>{inline(meta.get("features_text") or (re.sub(r":$", ".", section(md, "Features").strip().split(chr(10))[0]) if section(md, "Features").strip() and not section(md, "Features").strip().startswith("-") else f"Everything {name} does, in one list."), link)}</p></div>
    <div class="group glass"><div class="feats">{"".join(rows)}</div></div>
  </section>""" if rows else "")

    # install: with kosha (Vayu's package manager) or by hand, then what it needs
    inst = section(md, "Install")
    hand = meta.get("install_hand") or code_block(section(md, "Install") if not section(inst, "Install") else section(inst, "Install")) or code_block(inst)
    hand = "\n".join(ln for ln in hand.splitlines() if ln.strip() and not ln.strip().startswith("#")).strip()
    hand_first = re.sub(r"\s+#.*$", "", hand.splitlines()[0]) if hand else f"git clone {GH}/{name}"
    reqs = bullets(section(inst, "Requirements"))[:3]
    kosha_cmd = meta.get("install_kosha", f"kosha install {name}")
    if meta.get("install_cards"):          # a tool installed some other way (ekatva: built from source) names its own cards
        first = meta["install_cards"][0]["cmd"]
        cards = (f'<div class="chan" role="radiogroup" aria-label="How to install" data-repo="Theyashsawarkar/{name}">'
                 + "".join(f'<button class="ch glass" type="button" role="radio" aria-checked="{"true" if k == 0 else "false"}"'
                           f'{"" if k == 0 else " tabindex=" + chr(34) + "-1" + chr(34)} data-cmd="{esc(c["cmd"])}">'
                           f'<span class="top"><span class="dot" aria-hidden="true"></span><span class="name">{esc(c["name"])}</span>'
                           f'<span class="ver">{esc(c.get("ver", ""))}</span></span><span class="what">{inline(c["what"], link)}</span>'
                           f'<span class="tag {c.get("kind", "good")}">{esc(c["tag"])}</span></button>'
                           for k, c in enumerate(meta["install_cards"]))
                 + f'</div>\n    <pre class="snippet"><code id="install-cmd">{esc(first)}</code><button class="copy" type="button">Copy</button></pre>')
    else:
        cards = ""
    cards = cards or f"""<div class="chan" role="radiogroup" aria-label="How to install" data-repo="Theyashsawarkar/{name}">
      <button class="ch glass" type="button" role="radio" aria-checked="true" data-cmd="{esc(kosha_cmd)}">
        <span class="top"><span class="dot" aria-hidden="true"></span><span class="name">With kosha</span><span class="ver" data-ver="stable"></span></span>
        <span class="what">Vayu's package manager: the newest release, its dependencies, and updates with <code>kosha update</code>.</span>
        <span class="tag good">The easy way</span></button>
      <button class="ch glass" type="button" role="radio" aria-checked="false" tabindex="-1" data-cmd="{esc(hand_first)}">
        <span class="top"><span class="dot" aria-hidden="true"></span><span class="name">By hand</span><span class="ver">main</span></span>
        <span class="what">Straight from the repository, without kosha. The guide has every step.</span>
        <span class="tag wait">You keep it updated</span></button>
    </div>
    <pre class="snippet"><code id="install-cmd">{esc(kosha_cmd)}</code><button class="copy" type="button">Copy</button></pre>"""
    need = "".join(f'<p class="row"><i class="n" aria-hidden="true">{k + 1}</i><span>{inline(r, link)}</span></p>' for k, r in enumerate(reqs))
    does = meta.get("install_does") or [f"Installs the newest release of {name}", "Brings what it depends on",
                                         "`kosha update` keeps it current; `kosha remove` takes it away"]
    does_html = "".join(f'<p class="row"><i class="ok" aria-hidden="true">✓</i><span>{inline(d, link)}</span></p>' for d in does[:3])
    trouble = "guide.html#troubleshooting" if section(md, "Troubleshooting") else f"{GH}/{name}/issues"
    install = f"""<section id="install" class="block" aria-labelledby="install-h">
    <div class="head"><h2 id="install-h">Install {esc(name)}</h2><p>{inline(meta.get("install_text", "One line with kosha, or by hand from the repository."), link)}</p></div>
    {cards}
    <div class="checks">
      {f'<div><h3>You need</h3>{need}</div>' if need else ""}
      <div><h3>It does</h3>{does_html}</div>
      <div><h3>If something fails</h3>
        {"" if meta.get("install_cards") else '<p class="row"><i class="look" aria-hidden="true">!</i><span><code>kosha doctor</code> says what' + "'" + 's wrong</span></p>'}
        <p class="row"><i class="look" aria-hidden="true">!</i><span><a href="{trouble}">Troubleshooting</a> lists known problems</span></p>
        <p class="row"><i class="look" aria-hidden="true">!</i><span><a href="{GH}/{name}/issues">Report a problem</a> on GitHub</span></p></div>
    </div>
  </section>"""

    # read more: the guide's big sections, the decisions and the changelog
    boxes = []
    guide_secs = [h for h in re.findall(r"^## (.+)$", md, re.M) if h not in ("Contents", "Features", "Install", "License", "Contributing")]
    if meta.get("_handbook"):
        boxes.append(f'<a class="bx glass b-guide" href="handbook.html"><h3>The handbook</h3><p>Every feature, guide and reference, page by page.</p>'
                     f'<span class="art lines" aria-hidden="true">{"".join(f"<span>{esc(g)}</span>" for g in meta["_handbook"][:6])}</span></a>')
    elif guide_secs:
        boxes.append(f'<a class="bx glass b-guide" href="guide.html"><h3>The guide</h3><p>Everything in one page: install, use, configure.</p>'
                     f'<span class="art lines" aria-hidden="true">{"".join(f"<span>{esc(strip_md(h))}</span>" for h in guide_secs[:6])}</span></a>')
    for title, cls, text in (("Usage", "b-use", "Every key and command."), ("Configuration", "b-conf", "Every setting, and where it lives."),
                             ("Troubleshooting", "b-tr", "Problems by what you see, each with its fix.")):
        if section(md, title):
            boxes.append(f'<a class="bx glass {cls}" href="guide.html#{slug(title)}"><h3>{title}</h3><p>{text}</p></a>')
    if adrs:
        boxes.append(f'<a class="bx glass b-adr" href="adr/index.html"><h3>Decisions</h3><p>{len(adrs)} recorded: what was chosen, and why.</p></a>')
    if changelog:
        boxes.append(f'<a class="bx glass b-log" href="changelog.html"><h3>Changelog</h3><p>What changed and why, newest first.</p>'
                     f'<span class="art logline"><time>{esc(changelog[0][0])}</time><span>{esc(strip_md(changelog[0][1]))}</span></span></a>')
    docs = f"""<section id="docs" class="block" aria-labelledby="docs-h">
    <div class="head"><h2 id="docs-h">Read more</h2></div>
    <nav class="bento n{len(boxes)}" aria-labelledby="docs-h">{"".join(boxes)}</nav>
  </section>"""

    # the family: the tools beside it, and Vayu
    group = next((g for g, items in FAMILY if any(n == name for n, *_ in items)), None)
    sibs = [(n, w) for g, items in FAMILY if g == group for n, _, w in items if n != name][:8]
    fam = "".join(f'<a class="tool" href="{home(n)}"><img src="{home(n)}assets/logo.svg" alt="" width="40" height="40" loading="lazy"><div><b>{esc(n)}</b><span>{esc(w)}</span></div></a>' for n, w in sibs)
    family = f"""<section id="family" class="block" aria-labelledby="family-h">
    <div class="head"><h2 id="family-h">Part of Vayu</h2><p>{esc(name)} is one of <a href="https://vayu.theyashsawarkar.dev/">Vayu</a>'s tools, a keyboard-driven Arch Linux desktop. Each is its own project; these sit beside it.</p></div>
    <div class="group glass"><div class="list three-col">{fam}</div></div>
  </section>""" if fam else ""

    body = f"{hero}\n\n<main class=\"wrap\">\n  {why}\n  {features}\n  {install}\n  {docs}\n  {family}\n</main>\n\n{signoff(meta)}"
    tabs = (tab("#tour", "tour", "Tour") + tab("#features", "features", "Features") + tab("#install", "install", "Install")
            + tab("#docs", "docs", "Docs") + extra_tabs(meta, 0) + tab(f"{GH}/{name}", "github", "GitHub"))
    return shell(meta, f"{name}: {meta['tagline']}", meta["tagline"], body, 0, tabs)


# ===================================================================== the reading pages
def doc_page(meta, title, sub, article, toc, depth=0, active=""):
    """A reading page (the guide, the changelog, a decision): the name, a contents list in glass, the text."""
    up = "../" * depth
    name = meta["name"]
    toc_html = "".join(f'<a href="#{a}" class="l{lvl}">{esc(strip_md(t))}</a>' for lvl, t, a in toc)
    body = f"""<header class="doc-head wrap">
  <a class="brand" href="{up}index.html" aria-label="{esc(name)}, home"><img class="logo tile" src="{up}assets/logo.svg" alt="" width="56" height="56"><span aria-hidden="true">{esc(name)}</span></a>
  <h1>{esc(title)}</h1>
  {f'<p class="sub">{inline(sub, lambda u: u)}</p>' if sub else ""}
</header>
<main class="doc wrap">
  {f'<nav class="toc glass" aria-label="On this page"><p>On this page</p>{toc_html}</nav>' if toc_html else ""}
  <article class="prose">{article}</article>
</main>
{signoff(meta)}"""
    tabs = (tab(f"{up}index.html", "tour", "Home") + tab(f"{up}guide.html", "docs", "Guide", active == "guide")
            + tab(f"{up}changelog.html", "release", "Changelog", active == "changelog")
            + (tab(f"{up}adr/index.html", "file", "Decisions", active == "adr") if meta.get("_has_adrs") else "")
            + extra_tabs(meta, depth, active) + tab(f"{GH}/{name}", "github", "GitHub"))
    return shell(meta, f"{title} · {name}", sub or meta["tagline"], body, depth, tabs)


def versions(changelog):
    """[(version, date, body_md)] from a Keep-a-Changelog style file."""
    out = []
    parts = re.split(r"(?m)^## ", changelog)
    for p in parts[1:]:
        head, _, body = p.partition("\n")
        m = re.match(r"\s*(v?[\d.]+|Unreleased)\s*(?:--|—|-)?\s*(.*)$", head.strip())
        ver, date = (m.group(1), m.group(2).strip()) if m else (head.strip(), "")
        out.append((ver, date, body.strip()))
    return out


def adr_meta(md):
    title = re.search(r"(?m)^#\s+(.+)$", md)
    status = re.search(r"(?mi)^\*\*Status:?\*\*:?\s*(.+)$", md) or re.search(r"(?mi)^Status:\s*(.+)$", md)
    date = re.search(r"(?mi)^\*\*Date:?\*\*:?\s*(.+)$", md)
    ctx = re.search(r"(?ms)^## Context\s*\n+(.+?)(\n\n|\Z)", md)
    return (title.group(1).strip() if title else "Decision", status.group(1).strip() if status else "Accepted",
            date.group(1).strip() if date else "", re.sub(r"\s+", " ", ctx.group(1)).strip() if ctx else "")


# ===================================================================== a handbook (site.toml pages_dir)
ASIDE = {"note": "Note", "tip": "Tip", "caution": "Careful", "danger": "Danger"}


def asides(md):
    """Starlight's :::note[Title] ... ::: asides as blockquotes with their title in bold."""
    def one(m):
        title = m.group(2) or ASIDE.get(m.group(1), m.group(1).capitalize())
        body = "\n".join("> " + ln if ln.strip() else ">" for ln in m.group(3).strip("\n").splitlines())
        return f"> **{title}**\n>\n{body}\n"
    return re.sub(r"(?ms)^:::(\w+)(?:\[(.*?)\])?\s*\n(.*?)\n:::\s*$", one, md)


def handbook(meta, link_map):
    """[(rel, title, description, body)] from site.toml pages_dir (*.md; front matter title/description), grouped by folder
    in the order of [[pages_groups]] (dir, label)."""
    root = os.path.join(ROOT, meta["pages_dir"])
    order = {g["dir"]: i for i, g in enumerate(meta.get("pages_groups", []))}
    pages = []
    for d, _, fs in os.walk(root):
        for f in sorted(fs):
            if not f.endswith(".md"):
                continue
            rel = os.path.relpath(os.path.join(d, f), root)[:-3]
            text = open(os.path.join(d, f), encoding="utf-8").read()
            fm, body = {}, text
            m = re.match(r"(?s)\A---\n(.*?)\n---\n", text)
            if m:
                body = text[m.end():]
                for line in m.group(1).splitlines():
                    k, _, v = line.partition(":")
                    if k.strip() in ("title", "description"):
                        fm[k.strip()] = v.strip().strip('"').strip("'")
            pages.append((rel, fm.get("title", rel), fm.get("description", ""), body))
    pages.sort(key=lambda p: (order.get(p[0].split("/")[0], 99), p[0]))
    return pages


# ===================================================================== smooth pictures
# Every raster of this repo's own that a page shows ships as AVIF and WebP at a few widths (a <picture> with sizes),
# with its width and height (no layout shift) and a tiny real preview of itself to sit on while it loads (a 24 px
# WebP; the kit's home.js shows the picture once decoded and glides it in). Made with ffmpeg, keyed by the picture's
# content, and kept in docs/assets/sized/ (index.json lists them): a build without ffmpeg reuses what is there.
SIZED = "assets/sized"
WIDTHS = (400, 600, 900, 1600)
RASTER = re.compile(r"\.(png|jpe?g|webp)$", re.I)
_sized, _made = {}, {}


def _ff(args, data=None):
    return subprocess.run(["ffmpeg", "-v", "error", "-y", *args], input=data, capture_output=True, check=True, timeout=300).stdout


def sized(rel, files):
    """{w, h, lq, avif, webp} for this repo's picture at rel (srcsets relative to the site's root), or None."""
    path = os.path.join(ROOT, rel)
    if not os.path.isfile(path) or not RASTER.search(rel):
        return None
    data = open(path, "rb").read()
    key = f"{rel}@{hashlib.sha1(data).hexdigest()[:10]}"
    if key not in _sized:
        try:
            old = json.load(open(os.path.join(OUT, SIZED, "index.json"))).get(key)
        except (OSError, ValueError):
            old = None
        if old and all(os.path.exists(os.path.join(OUT, f)) for f in old["files"]):
            _sized[key] = old
        elif shutil.which("ffmpeg") and shutil.which("ffprobe"):
            try:
                w, h = map(int, subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                                "stream=width,height", "-of", "csv=p=0", path], capture_output=True,
                                               text=True, check=True).stdout.split(",")[:2])
                stem = f"{SIZED}/{re.sub(r'[^a-z0-9]+', '-', rel[:rel.rfind('.')].lower()).strip('-')}-{key[-10:]}"
                entry = {"w": w, "h": h, "avif": [], "webp": [], "files": []}
                with tempfile.TemporaryDirectory() as tmp:
                    for x in [x for x in WIDTHS if x < w] + [w]:
                        for ext, codec in (("avif", ["-c:v", "libaom-av1", "-still-picture", "1", "-crf", "30", "-cpu-used", "4"]),
                                           ("webp", ["-c:v", "libwebp", "-quality", "82"])):
                            out = os.path.join(tmp, f"{x}.{ext}")
                            _ff(["-i", path, "-vf", f"scale={x}:-2", "-frames:v", "1", *codec, out])
                            rel_out = f"{stem}-{x}.{ext}"
                            _made[rel_out] = open(out, "rb").read()
                            entry[ext].append(f"{rel_out} {x}w")
                            entry["files"].append(rel_out)
                entry["lq"] = "data:image/webp;base64," + base64.b64encode(
                    _ff(["-i", path, "-vf", "scale=24:-2", "-frames:v", "1", "-c:v", "libwebp", "-quality", "45", "-f", "webp", "pipe:1"])).decode()
                _sized[key] = entry
            except (OSError, ValueError, subprocess.SubprocessError):
                return None
        else:
            return None
    entry = _sized[key]
    for f in entry["files"]:
        files[f] = _made[f] if f in _made else open(os.path.join(OUT, f), "rb").read()
    files[f"{SIZED}/index.json"] = (json.dumps({k: _sized[k] for k in sorted(_sized)}, indent=0) + "\n").encode()
    return entry


def picture(rel, files, alt, cls="", sizes="100vw", eager=False, up=""):
    """A <picture> of this repo's raster at rel: AVIF/WebP sizes, width/height, class "sm" (decoded, then shown).
    Returns (html, lq): lq is the tiny preview for the element it sits on ("" without one)."""
    s = sized(rel, files)
    load = ' loading="eager" fetchpriority="high"' if eager else ' loading="lazy"'
    if not s:
        return f'<img class="{cls}" src="{up}{rel}" alt="{alt}"{load} decoding="async">'.replace(' class=""', ""), ""
    src = lambda k: ", ".join(up + c for c in s[k])
    return (f'<picture><source type="image/avif" srcset="{src("avif")}" sizes="{sizes}">'
            f'<source type="image/webp" srcset="{src("webp")}" sizes="{sizes}">'
            f'<img class="sm{" " + cls if cls else ""}" src="{up}{rel}" alt="{alt}" width="{s["w"]}" height="{s["h"]}"{load} decoding="async"></picture>'), s["lq"]


def smooth_pictures(page, files, up=""):
    """A page's own <img>s of this repo's rasters (the README's screenshots) become smooth pictures on their preview."""
    def one(m):
        tag, rel = m.group(0), m.group(2)
        if ' class="' in tag or not os.path.isfile(os.path.join(ROOT, rel)):
            return tag
        alt = re.search(r'\balt="([^"]*)"', tag)
        pct = re.search(r'\bwidth="(\d+%)"', tag)
        pic, lq = picture(rel, files, alt.group(1) if alt else "", sizes="(max-width:900px) 92vw, 760px", up=m.group(1))
        if not lq:
            return tag
        style = f"--lq:url({lq})" + (f";width:{pct.group(1)}" if pct else "")
        return f'<span class="sm-lq" style="{style}">{pic}</span>'
    return re.sub(r'<img\b[^>]*?\bsrc="((?:\.\./)*)(assets/[^"]+\.(?:png|jpe?g|webp))"[^>]*>', one, page)


# ===================================================================== build
KIT_OUT = {"assets/home.css", "assets/home.js", "assets/fonts/inter.woff2", "assets/fonts/jetbrains-mono-latin.woff2",
           "assets/fonts/instrument-serif-italic.woff2", "assets/fonts/tiro-vayu.woff2", "assets/tour/backdrop.webp",
           "assets/alankara/dock.css", "assets/alankara/dock.js", "assets/alankara/dock.mjs",
           "assets/alankara/alankara.json"}


def build():
    meta = tomllib.load(open(os.path.join(ROOT, "site.toml"), "rb"))
    name = meta["name"]
    files = {}

    own = {}                                   # the handbook's pages, once read: a link to this site's own address goes there

    def link_map(u):
        if u.startswith(home(name)) and own:
            key, _, anchor = u[len(home(name)):].partition("#")
            key = key.strip("/")
            if key in own or not key:
                return (key + ".html" if key else "index.html") + ("#" + anchor if anchor else "")
        if u.startswith(("http://", "https://", "#", "mailto:")):
            return u
        u = u.lstrip("./")
        if u == "CHANGELOG.md":
            return "changelog.html"
        if u.startswith("docs/adr/") and u.endswith(".md"):
            return "adr/" + os.path.basename(u)[:-3] + ".html"
        if u.startswith("assets/") and os.path.exists(os.path.join(ROOT, u)):
            return u
        return f"{GH}/{name}/blob/main/{u}"

    readme = open(os.path.join(ROOT, "README.md")).read()
    files["assets/logo.svg"] = open(os.path.join(ROOT, meta.get("logo", "assets/logo.svg")), "rb").read()
    for rel in sorted(set(re.findall(r'(?:src|srcset)="(assets/[^"]+)"', readme)) | set(re.findall(r"\]\((assets/[^)]+)\)", readme))):
        if os.path.exists(os.path.join(ROOT, rel)):
            files[rel] = open(os.path.join(ROOT, rel), "rb").read()
    files["CNAME"] = f"{name}.{DOMAIN}\n".encode()
    files[".nojekyll"] = b""

    # the kit: Vayu's page itself, and the Devanagari face cut to this site's letters (not in --check: CI checks only
    # this site's own pages, and the kit follows Vayu)
    if "--check" not in sys.argv:
        for k in KIT_FILES:
            files["assets/" + k] = kit(k)
        deva = "".join(sorted(set(c for c in (meta.get("shloka", "") + meta.get("sanskrit", "") + readme) if "ऀ" <= c <= "ॿ")))
        files["assets/fonts/tiro-vayu.woff2"] = tiro(deva)

    # the recording (assets/tour/: tour.webm, tour.mp4, poster.webp; chapters in site.toml [tour]), else a screenshot
    _sized.clear()
    assets = {"files": files}
    t = meta.get("tour")
    tdir = os.path.join(ROOT, "assets", "tour")
    if t and all(os.path.exists(os.path.join(tdir, f)) for f in ("tour.webm", "tour.mp4", "poster.webp")):
        for f in ("tour.webm", "tour.mp4", "poster.webp"):
            files["assets/tour/" + f] = open(os.path.join(tdir, f), "rb").read()
        assets["tour"] = {"len": t["len"], "webm": "assets/tour/tour.webm", "mp4": "assets/tour/tour.mp4", "poster": "assets/tour/poster.webp",
                          "label": t.get("label", f"A tour of {name}"),
                          "chapters": [{"t": c["t"], "name": c["name"], "keys": c.get("keys", [])} for c in t["chapters"]]}
    shots = re.findall(r'src="(assets/screenshots/[^"]+)"', readme)
    if meta.get("still") and os.path.exists(os.path.join(ROOT, meta["still"])):     # the panel alone, cut out (no frame)
        files[meta["still"]] = open(os.path.join(ROOT, meta["still"]), "rb").read()
        assets["shot"], assets["cut"] = meta["still"], True
    elif shots:
        assets["shot"] = shots[0]

    # the README, cleaned for the guide: no banner, badges, identity or contents list
    clean = re.sub(r"(?s)<!-- identity -->.*?<!-- /identity -->\s*", "", readme)
    clean = re.sub(r"(?s)^(\s*<p align=\"center\">.*?</p>\s*)+", "", clean)
    clean = re.sub(r"(?ms)^## Contents\s*\n.*?(?=^## )", "", clean)
    clean = re.sub(r"(?m)^# .*\n", "", clean, count=1)
    vers = versions(open(os.path.join(ROOT, "CHANGELOG.md")).read()) if os.path.exists(os.path.join(ROOT, "CHANGELOG.md")) else []
    changelog = []
    for v, _date, body in vers:
        first = next((b for b in bullets(body)), "") or next((ln for ln in body.splitlines() if ln.strip() and not ln.startswith("#")), "")
        changelog.append((v if v[0:1] in "vU" else "v" + v, first[:120]))
    adrdir = os.path.join(ROOT, "docs", "adr")
    adrs = sorted(f for f in os.listdir(adrdir) if re.match(r"\d{4}-.+\.md$", f)) if os.path.isdir(adrdir) else []
    meta["_has_adrs"] = bool(adrs)

    if meta.get("pages_dir") and os.path.isdir(os.path.join(ROOT, meta["pages_dir"])):
        pages = handbook(meta, link_map)
        slugs = {rel for rel, *_ in pages}
        own.update(dict.fromkeys(slugs))

        def plink(u, depth):
            up = "../" * depth
            if u.startswith("/"):
                key, _, anchor = u.strip("/").partition("#")
                key = key.strip("/")
                if key in slugs:
                    return up + key + ".html" + ("#" + anchor if anchor else "")
                return up + ("index.html" if not key else key)
            m = link_map(u)
            return m if m.startswith(("http", "#", "mailto:")) else up + m
        labels = {g["dir"]: g["label"] for g in meta.get("pages_groups", [])}
        cards, last = [], None
        for rel, title, desc, body in pages:
            depth = rel.count("/")
            toc = []
            art = markdown(asides(body), lambda u, d=depth: plink(u, d), toc)
            files[rel + ".html"] = doc_page(meta, title, desc, art, [(lvl, t, a_) for lvl, a_, t in toc], depth, "handbook").encode()
            group = rel.split("/")[0] if "/" in rel else ""
            if group != last:
                cards.append(f'<h2 id="{slug(group or "pages")}">{esc(labels.get(group, group.capitalize() or "Pages"))}</h2>')
                last = group
            cards.append(f'<a class="card glass" href="{rel}.html"><h3>{esc(title)}</h3><p>{esc(desc)}</p></a>')
        body = "".join(f'<div class="cards">{c}</div>' if c.startswith("<a") else c for c in cards)
        body = re.sub(r'</div><div class="cards">', "", body)
        files["handbook.html"] = doc_page(meta, "The handbook", meta.get("pages_text", f"Everything about {name}, page by page."),
                                          body, [(2, labels.get(g, g.capitalize()), slug(g)) for g in dict.fromkeys(
                                              r.split("/")[0] for r, *_ in pages if "/" in r)], 0, "handbook").encode()
        meta["_handbook"] = [labels.get(g, g.capitalize()) for g in dict.fromkeys(r.split("/")[0] for r, *_ in pages if "/" in r)]
    files["index.html"] = home_page(meta, readme, changelog, adrs, True, assets).encode()

    # the guide: the whole README
    toc = []
    article = markdown(clean, link_map, toc)
    files["guide.html"] = doc_page(meta, "The guide", meta["tagline"], article,
                                   [(lvl, t, a) for lvl, a, t in toc], 0, "guide" if adrs else "noadr").encode()

    # the changelog
    items, ctoc = [], []
    for v, date, md in vers:
        sid = slug(v)
        tag = f'<a class="rel" href="{GH}/{name}/releases/tag/{v if v.startswith("v") else "v" + v}">Release notes</a>' if v != "Unreleased" else ""
        items.append(f'<section class="release"><h2 id="{sid}">{esc(v)}<span class="date">{esc(date)}</span>{tag}</h2>'
                     f"{markdown(md, lambda u: link_map(u).replace('changelog.html', '#'), None, 1)}</section>")
        ctoc.append((2, v, sid))
    files["changelog.html"] = doc_page(meta, "Changelog", f"Every change to {name}, newest first. Releases are git tags; "
                                       f"the source is [CHANGELOG.md]({GH}/{name}/blob/main/CHANGELOG.md).",
                                       "".join(items), ctoc, 0, "changelog" if adrs else "noadr").encode()

    # the decisions
    if adrs:
        cards = []
        for f in adrs:
            md = open(os.path.join(adrdir, f)).read()
            title, status, date, ctx = adr_meta(md)
            num, st, out_name = f[:4], status.split()[0].lower().strip(".,"), f[:-3] + ".html"
            md = re.sub(r"(?mi)^\*\*(Status|Date):?\*\*.*\n?", "", md)
            md = re.sub(r"(?m)^# .*\n", "", md, count=1)
            body = markdown(md, lambda u: u if u.startswith(("http", "#", "mailto:")) else
                            ("../" + link_map(u) if not u.endswith(".md") else
                             (os.path.basename(u)[:-3] + ".html" if re.match(r"\d{4}-", os.path.basename(u)) else link_map(u))), None)
            head = f'<p class="adrmeta"><span class="status {st}">{esc(status)}</span><span>ADR {num}{" · " + esc(date) if date else ""}</span></p>'
            card_title = re.sub(r"^\d+\.\s*", "", title)
            files["adr/" + out_name] = doc_page(meta, card_title, "", head + body, [], 1, "adr").encode()
            text = re.sub(r"[`*]", "", ctx)
            cards.append(f'<a class="card glass" href="{out_name}"><span class="n">ADR {num} · <span class="status {st}">{esc(status)}</span></span>'
                         f"<h3>{esc(card_title)}</h3><p>{esc(text[:180] + ('…' if len(text) > 180 else ''))}</p></a>")
        files["adr/index.html"] = doc_page(meta, "Decisions", f"Why {name} is built the way it is: each significant decision as a short "
                                           "record (context, the decision, its consequences). A decision is never edited away: a later one supersedes it.",
                                           f'<div class="cards">{"".join(cards)}</div>', [], 1, "adr").encode()
    if meta.get("demo"):
        files["try.html"] = open(os.path.join(ROOT, meta["demo"]), "rb").read()
    # a site's own pages (site.toml generate = "module:function"): called with the root and this builder
    if meta.get("generate"):
        import importlib
        mod, _, fn = meta["generate"].partition(":")
        sys.path.insert(0, ROOT)
        files.update(getattr(importlib.import_module(mod), fn)(ROOT, sys.modules[__name__], meta))
    for rel in [r for r in files if r.endswith(".html") and r != "try.html"]:
        files[rel] = smooth_pictures(files[rel].decode(), files).encode()
    return files


def main():
    files = build()
    check = "--check" in sys.argv
    stale = []
    for rel, data in files.items():
        path = os.path.join(OUT, rel)
        old = open(path, "rb").read() if os.path.exists(path) else None
        if old != data:
            if check and rel in KIT_OUT:      # Vayu's shared page files follow Vayu; CI checks only this site's own pages
                continue
            stale.append(rel)
            if not check:
                os.makedirs(os.path.dirname(path), exist_ok=True)
                open(path, "wb").write(data)
    for dirpath, _, names in os.walk(OUT):
        for n in names:
            rel = os.path.relpath(os.path.join(dirpath, n), OUT)
            if rel not in files and not rel.endswith(".md") and not (check and rel in KIT_OUT):
                stale.append(rel + " (remove)")
                if not check:
                    os.remove(os.path.join(dirpath, n))
    if check:
        if stale:
            print("docs/ is out of date; run python3 scripts/build-site.py:\n  " + "\n  ".join(stale))
            return 1
        print("docs/ is up to date")
        return 0
    print(f"docs/: {len(files)} files, {len(stale)} changed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
