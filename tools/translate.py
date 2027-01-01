#!/usr/bin/env python3
"""Build the English version of a French page from a translation memory.

    python3 tools/translate.py todo  PAGE.html [OUT.tsv]  # segments not in the memory yet: id, French
    python3 tools/translate.py learn PAGE.html IN.tsv     # add translations (id, English) to the memory
    python3 tools/translate.py build PAGE.html            # write en/PAGE.html, then run tools/lang.py
    python3 tools/translate.py force PAGE.html FR EN      # a script string too short to be found

PAGE is a French page (sail/nacra580/synthese.html). A segment is the text of a paragraph, heading,
list item, table cell, caption, label, button or preformatted block that is not code, its inline
markup replaced by numbered tags: <1>…</1>
for <a>, <em>, <span>…, <2/> for a line break, an image, inline code or a value the page computes. A
translation keeps the same numbered tags, in any order; "=" keeps the French text as it is, and a
script fragment that ends with a space keeps it (write \\s for a space the editor would drop). The
attributes people read (alt, title, aria-label, placeholder, data-title, the page description) and the
French strings of the page's scripts (j… ids, shown with their surroundings) are segments too: a
script string is translated as it stands between its quotes, escapes included.

The memory, tools/i18n/en.tsv, has one segment per line: French, tab, English. After a French page is
rebuilt or edited, `todo` lists only what changed, and `build` writes its English page again. In the
English page a picture that has an English version beside it (NAME-en.png for NAME.png) takes it, and the numbers of the scripts are formatted for English ('fr-FR' becomes 'en-GB', and
.replace('.', ',') goes).
"""

import html
import re
import sys
from pathlib import Path

from bs4 import BeautifulSoup, Comment, NavigableString, Tag
from bs4.element import Declaration, Doctype, ProcessingInstruction

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import lang  # noqa: E402

MEMORY = ROOT / "tools" / "i18n" / "en.tsv"

SKIP = {"script", "style", "pre", "head"}
OPAQUE = {"code", "kbd", "samp", "var", "svg", "math", "img", "br", "wbr", "input", "output", "canvas",
          "iframe", "textarea", "meter", "progress", "object", "picture"}
INLINE = {"a", "abbr", "b", "bdi", "bdo", "cite", "data", "dfn", "em", "i", "mark", "q", "s", "small",
          "span", "strong", "sub", "sup", "time", "u", "del", "ins"}
ATTRS = ("alt", "title", "aria-label", "placeholder", "data-title", "data-fallback", "label")
META = {"description", "og:title", "og:description", "twitter:title", "twitter:description"}
SVG_TEXT = {"text", "title", "desc"}

LETTERS = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿŒœ]")
WS = re.compile(r"[ \t\n\r\f]+")          # ASCII white space only: no-break spaces are kept


# ------------------------------------------------------------------ memory

def esc(s):
    return s.replace("\\", "\\\\").replace("\t", "\\t").replace("\n", "\\n")


def unesc(s):
    return re.sub(r"\\(.)", lambda m: {"t": "\t", "n": "\n", "s": " "}.get(m.group(1), m.group(1)), s)


def load_memory():
    mem = {}
    if MEMORY.exists():
        for line in MEMORY.read_text(encoding="utf-8").splitlines():
            if "\t" in line:
                fr, en = line.split("\t", 1)
                mem[unesc(fr)] = unesc(en)
    return mem


def save_memory(mem):
    MEMORY.parent.mkdir(parents=True, exist_ok=True)
    MEMORY.write_text("".join(f"{esc(k)}\t{esc(v)}\n" for k, v in sorted(mem.items())), encoding="utf-8")


# ------------------------------------------------------------------ HTML segments

def start_tag(t):
    parts = [t.name]
    for k, v in t.attrs.items():
        if isinstance(v, list):
            v = " ".join(v)
        parts.append(k if v is None else f'{k}="{html.escape(v, quote=True)}"')
    return "<" + " ".join(parts) + ">"


def serialize(nodes, slots):
    out = []
    for n in nodes:
        if isinstance(n, Comment):
            continue
        if isinstance(n, NavigableString):
            out.append(html.escape(str(n), quote=False))
        elif n.name in OPAQUE:
            slots.append(("void", str(n)))
            out.append(f"<{len(slots)}/>")
        else:
            slots.append(("pair", start_tag(n), f"</{n.name}>"))
            k = len(slots)
            out.append(f"<{k}>" + serialize(n.contents, slots) + f"</{k}>")
    return "".join(out)


def has_text(nodes):
    for n in nodes:
        if isinstance(n, Comment):
            continue
        if isinstance(n, NavigableString):
            if LETTERS.search(str(n)):
                return True
        elif n.name not in OPAQUE and has_text(n.contents):
            return True
    return False


class Segment:
    def __init__(self, nodes):
        self.nodes = nodes
        self.slots = []
        raw = serialize(nodes, self.slots)
        self.lead = re.match(r"[ \t\n\r\f]*", raw).group(0)
        self.trail = re.search(r"[ \t\n\r\f]*$", raw).group(0) if raw.strip() else ""
        self.key = WS.sub(" ", raw).strip(" ")

    def apply(self, en):
        def slot(m):
            kind = self.slots[int(m.group(2)) - 1]
            return kind[1] if kind[0] == "void" or not m.group(1) else kind[2]
        fragment = BeautifulSoup(self.lead + re.sub(r"<(/?)(\d+)/?>", slot, en) + self.trail, "html.parser")
        first = self.nodes[0]
        for node in list(fragment.contents):
            first.insert_before(node)
        for node in self.nodes:
            node.extract()


class PreSegment:
    """A block of preformatted text that is not code (a file tree with comments): its text as it
    stands, spaces and line breaks included."""
    def __init__(self, el):
        self.el = el.code if el.code is not None else el
        self.key = self.el.get_text()

    def apply(self, en):
        self.el.clear()
        self.el.append(NavigableString(en))


def walk(el, out):
    if el.name == "pre" and "sourceCode" not in " ".join(el.get("class") or []) and LETTERS.search(el.get_text()) \
            and "file" not in (el.get("class") or []):
        out.append(PreSegment(el))
        return
    if el.name in SKIP:
        return
    if el.name == "svg":
        for t in el.find_all(list(SVG_TEXT)):
            if not t.find(list(SVG_TEXT)) and has_text(t.contents):
                out.append(Segment(list(t.contents)))
        return
    run = []

    def flush():
        if run and has_text(run):
            out.append(Segment(run[:]))
        run.clear()

    for c in list(el.children):
        if isinstance(c, (Comment, Doctype, Declaration, ProcessingInstruction)):
            flush()
        elif isinstance(c, NavigableString) or c.name in INLINE or (c.name in OPAQUE and c.name != "svg"):
            run.append(c)
        else:
            flush()
            walk(c, out)
    flush()


def html_segments(soup):
    out = []
    walk(soup, out)
    title = soup.find("title")
    if title is not None and title.find_parent("head") is not None and has_text(title.contents):
        out.insert(0, Segment(list(title.contents)))
    return out


def attr_segments(soup):
    """(tag, attribute, text) of the attributes people read."""
    out = []
    for t in soup.find_all(True):
        if any(p.name in ("script", "style") for p in t.parents):
            continue
        for a in ATTRS:
            v = t.get(a)
            if isinstance(v, str) and LETTERS.search(v):
                out.append((t, a, v))
        if t.name == "meta" and (t.get("name") in META or t.get("property") in META) and t.get("content"):
            out.append((t, "content", t["content"]))
    return out


# ------------------------------------------------------------------ script strings

CODE_CALLS = re.compile(r"(\$|getElementById|querySelector(All)?|addEventListener|removeEventListener|setAttribute|"
                        r"getAttribute|removeAttribute|hasAttribute|createElement(NS)?|classList\.(add|remove|toggle|contains)|"
                        r"toggle|matchMedia|getContext|getPropertyValue|setProperty|dataset|closest|matches|"
                        r"NumberFormat|toLocaleString|localeCompare|split|join|indexOf|includes|startsWith|endsWith|"
                        r"replace|replaceAll|attr|css|style)\s*\(\s*(['\"`][^'\"`]*['\"`]\s*,\s*)?$")
CODE_WORDS = set("""click input change keydown keyup resize load scroll wheel focus blur submit pointerdown pointermove
pointerup pointerenter pointerleave pointercancel mousedown mousemove mouseup mouseenter mouseleave touchstart touchmove
touchend contextmenu dblclick none block inline flex grid hidden visible auto absolute relative fixed true false number
string object function undefined round square butt miter middle start end left right top bottom center bold normal
italic pointer grab grabbing default svg path line rect circle ellipse polyline polygon text tspan defs marker use
clippath lineargradient stop pattern title desc class style fill stroke width height transform opacity value checked
disabled selected role img presentation true dark light webgl webgl2 high-performance low-power anonymous evenodd nonzero
butt round sans-serif serif monospace decimal percent unit short long narrow numeric digit always never polite
assertive off on yes no button range radio checkbox status alert region main figure group aria-hidden aria-label
aria-pressed aria-checked aria-live aria-describedby div span label output section article details summary
small strong em sub sup table thead tbody tr td th caption ul ol li canvas lang dir theme color-scheme
good bad warn ok info halo""".split())


def js_strings(code):
    """(start, end, quote, content) of the string literals of a script; comments and regex literals skipped."""
    out, i, n, prev = [], 0, len(code), ""
    while i < n:
        c = code[i]
        if c in "'\"`":
            j = i + 1
            while j < n and code[j] != c:
                if code[j] == "\\":
                    j += 2
                    continue
                if c == "`" and code.startswith("${", j):
                    depth, j = 1, j + 2
                    while j < n and depth:
                        depth += {"{": 1, "}": -1}.get(code[j], 0)
                        j += 1
                    continue
                j += 1
            out.append((i, j + 1, c, code[i + 1:j]))
            i, prev = j + 1, c
            continue
        if code.startswith("//", i):
            k = code.find("\n", i)
            i = n if k < 0 else k
            continue
        if code.startswith("/*", i):
            k = code.find("*/", i + 2)
            i = n if k < 0 else k + 2
            continue
        if c == "/" and (prev == "" or prev in "(,=:[!&|?{};+-*%<>~^"):
            j, cls = i + 1, False
            while j < n and code[j] != "\n":
                if code[j] == "\\":
                    j += 2
                    continue
                if code[j] == "[":
                    cls = True
                elif code[j] == "]":
                    cls = False
                elif code[j] == "/" and not cls:
                    break
                j += 1
            i, prev = j + 1, "/"
            continue
        if not c.isspace():
            prev = c
        i += 1
    return out


def visible(content):
    """The part of a string of markup that is text: outside tags, a string that starts inside a tag
    (its first > before any <, or attributes alone) included."""
    if not re.search(r'[<>]|="', content):
        return content
    first = re.search(r"[<>]", content)
    inside = first is None or first.group(0) == ">"
    out = []
    for ch in content:
        if ch == "<":
            inside = True
        elif ch == ">":
            inside = False
        elif not inside:
            out.append(ch)
    return "".join(out)


def is_text(content, before, after):
    """Is this string literal text that people read?"""
    if len(content) > 1500 or not LETTERS.search(content):
        return False
    if content == "use strict" or re.search(r"className\s*[+]?=\s*$", before):
        return False
    if " " not in content and re.search(r'"(n|g|c|id|key|type|name|grp)"\s*:\s*$', before[-14:]):
        return False  # names in data: {"n":"coque_babord","g":"coques"}
    if CODE_CALLS.search(before[-80:]) or re.match(r"\s*:", after) and re.search(r"[{,]\s*$", before):
        return False  # a key: {'dl': …}
    if re.search(r"(===?|!==?|case)\s*$", before[-12:]) or re.match(r"\s*(===?|!==?)", after):
        return False
    # in a template, the strings inside ${…} count too: `${o.d ? 'roulé ' + x : 'pleine'}`
    inner = " ".join(m.group(2) for m in re.finditer(r"(['\"])((?:\\.|(?!\1).)*)\1", " ".join(re.findall(r"\$\{(.*?)\}", content))))
    words = re.sub(r"&[a-z#0-9]+;|\$\{[^}]*\}", " ", visible(content)) + " " + inner
    if not re.search(r"[A-Za-zÀ-ÖØ-öø-ÿŒœ]{3}", words):
        # short French words joined to numbers: 'à '+x+' m'
        return bool(re.search(r"(^|[\s(])(à|de|du|des|et|en|le|la|les|au|aux|un|une|par|sur|ou|d'|l')(\s|$)", words))
    w = words.strip()
    if " " not in w and not re.search(r"[À-ÖØ-öø-ÿŒœ]", w):
        if w.lower() in CODE_WORDS or re.fullmatch(r"[a-z]+([A-Z][a-z0-9]*)+|[a-z0-9]+(-[a-z0-9]+)+|[A-Z_0-9]+|#?[0-9a-fA-F]{3,8}", w):
            return False
        if re.fullmatch(r"[\w.\-/#:%()]+", w) and re.search(r"[.#/:%_]|\w\(", w):
            return False  # paths, selectors, calls; '(travers)' is text
    return True


def script_blocks(text):
    """Spans of the code of inline scripts, import maps and JSON data left out."""
    for m in re.finditer(r"<script\b([^>]*)>(.*?)</script\s*>", text, re.S | re.I):
        if re.search(r"\bsrc=|type=[\"'](importmap|application/(ld\+)?json)", m.group(1), re.I):
            continue
        yield m.start(2), m.end(2)


def js_segments(text):
    """(absolute start, end, content, context, signature) of the script strings to translate; the
    signature, the code just before the string, tells apart equal short strings ('tribord' shown to
    people, 'tribord' as a key)."""
    out = []
    for a, b in script_blocks(text):
        code = text[a:b]
        for s, e, q, content in js_strings(code):
            if is_text(content, code[max(0, s - 80):s], code[e:e + 20]):
                ctx = WS.sub(" ", code[max(0, s - 60):s] + "⟦" + q + content + q + "⟧" + code[e:e + 40])
                sig = WS.sub(" ", code[max(0, s - 24):s])
                out.append((a + s + 1, a + e - 1, content, ctx, sig))
    return out


# ------------------------------------------------------------------ the three commands

def french_text(rel):
    return lang.strip_blocks((ROOT / rel).read_text(encoding="utf-8"))


def js_key(rel, content, sig=None):
    """Memory key of a script string: short fragments ('à ', ' et ') are joined to numbers in a sentence
    of their own page, so their key names the page, and the code before them."""
    if len(content.strip()) > 15:
        return content
    return f"{rel}::{content}" + (f"⟦{sig}⟧" if sig is not None else "")


def js_text(key):
    """The French string of a script key."""
    return key.split("::", 1)[1].rsplit("⟦", 1)[0] if "::" in key else key


def all_segments(text, rel):
    """id, French key, context (script strings only), in page order."""
    out = []
    for k, (_, _, content, ctx, sig) in enumerate(js_segments(text), 1):
        out.append((f"j{k}", js_key(rel, content, sig), ctx))
    soup = BeautifulSoup(text, "html.parser")
    for k, (_, _, v) in enumerate(attr_segments(soup), 1):
        out.append((f"a{k}", WS.sub(" ", v).strip(), None))
    for k, seg in enumerate(html_segments(soup), 1):
        out.append((f"s{k}", seg.key, None))
    return out


def todo(rel, out_path=None):
    mem = load_memory()
    seen, lines = set(), []
    for sid, key, ctx in all_segments(french_text(rel), rel):
        if key in mem or key in seen or (sid.startswith("j") and js_key(rel, js_text(key)) in mem):
            continue
        seen.add(key)
        lines.append(f"{sid}\t{esc(key)}" + (f"\t# {ctx}" if ctx else ""))
    data = "".join(line + "\n" for line in lines)
    if out_path:
        Path(out_path).write_text(data, encoding="utf-8")
        print(f"{len(lines)} segment(s) to translate, {sum(len(l.split()) for l in lines)} words -> {out_path}")
    else:
        sys.stdout.write(data)


def exprs(s):
    """The ${…} expressions of a template string, their quoted strings blanked: those may be translated."""
    out, i = [], 0
    while True:
        i = s.find("${", i)
        if i < 0:
            return sorted(out)
        depth, j = 1, i + 2
        while j < len(s) and depth:
            depth += {"{": 1, "}": -1}.get(s[j], 0)
            j += 1
        out.append(re.sub(r"'(\\.|[^'\\])*'|\"(\\.|[^\"\\])*\"", "''", s[i:j]))
        i = j


def tags_of(s):
    return sorted(re.findall(r"</?\d+/?>", s))


def learn(rel, in_path):
    mem = load_memory()
    keys = {sid: key for sid, key, _ in all_segments(french_text(rel), rel)}
    added, problems = 0, []
    for line in Path(in_path).read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        sid, _, en = line.partition("\t")
        en = unesc(en.split("\t# ")[0]) if sid.startswith("j") else unesc(en)
        if sid not in keys:
            problems.append(f"{sid}: unknown id")
            continue
        fr = keys[sid]
        text_fr = js_text(fr) if sid.startswith("j") else fr
        if en.strip() == "=":
            en = text_fr
        # editors drop the spaces that end a line: a fragment keeps the French one ('masse qui tourne ' + x)
        trail = re.search(r" *$", text_fr).group(0)
        if en and trail and not en.endswith(" "):
            en += trail
        if tags_of(en) != tags_of(fr):
            problems.append(f"{sid}: tags differ: {tags_of(fr)} vs {tags_of(en)}")
            continue
        if sid.startswith("j") and exprs(text_fr) != exprs(en):
            problems.append(f"{sid}: ${{…}} expressions differ")
            continue
        mem[fr] = en
        added += 1
    save_memory(mem)
    for p in problems:
        print(p)
    print(f"{added} translation(s) learnt, memory: {len(mem)}")
    return not problems


def build(rel):
    if rel.startswith("en/"):
        raise SystemExit("give the French page")
    mem = load_memory()
    en_rel = lang.copy_page(rel)
    text = lang.strip_blocks((ROOT / en_rel).read_text(encoding="utf-8"))
    missing = []

    # script strings, from the end so that the offsets stay right
    for start, end, content, ctx, sig in reversed(js_segments(text)):
        key = js_key(rel, content, sig)
        if key not in mem:
            key = js_key(rel, content)
        if key in mem:
            text = text[:start] + mem[key] + text[end:]
        else:
            missing.append(content)
    # strings too short to be found, given by hand: translate.py force PAGE 'H 1,80' 'M 1.80'
    forced = {k.split("::!", 1)[1]: v for k, v in mem.items() if k.startswith(f"{rel}::!")}
    for a, b in reversed(list(script_blocks(text))):
        code = text[a:b]
        for fr, en in forced.items():
            code = re.sub(r"(['\"`])" + re.escape(fr) + r"\1", lambda m: m.group(1) + en + m.group(1), code)
        code = re.sub(r"(['\"])fr(-FR)?\1", "'en-GB'", code)
        code = re.sub(r"\.replace\(\s*(['\"])\.\1\s*,\s*(['\"]),\2\s*\)", "", code)  # decimal commas
        text = text[:a] + code + text[b:]

    soup = BeautifulSoup(text, "html.parser")
    for t, a, v in attr_segments(soup):
        key = WS.sub(" ", v).strip()
        if key in mem:
            t[a] = mem[key]
        else:
            missing.append(key)
    for seg in html_segments(soup):
        if seg.key in mem:
            seg.apply(mem[seg.key])
        elif LETTERS.search(seg.key):
            missing.append(seg.key)
    # table cells that hold nothing but a number have no words to translate: decimal point
    for cell in soup.find_all(["td", "th"]):
        if cell.string and re.fullmatch(r"\s*[-−+]?\d[\d\s]*,\d+\s*%?\s*", cell.string):
            cell.string.replace_with(cell.string.replace(",", "."))
    # a picture drawn in both languages: NAME.png in the French page, NAME-en.png, beside it, in the English one
    for img in soup.find_all("img", src=re.compile(r"^/[^:]*\.(png|jpe?g|svg|webp)$")):
        en = re.sub(r"(\.\w+)$", r"-en\1", img["src"])
        if (ROOT / en[1:]).exists():
            img["src"] = en
    if soup.html is not None:
        soup.html["lang"] = "en"
    (ROOT / en_rel).write_text(str(soup), encoding="utf-8")
    report = []
    lang.update(en_rel, report)
    lang.update(rel, report)
    print(f"wrote {en_rel}; {len(missing)} segment(s) still in French")
    return missing


def main(argv):
    if len(argv) >= 2 and argv[0] == "todo":
        todo(argv[1], argv[2] if len(argv) > 2 else None)
    elif len(argv) == 3 and argv[0] == "learn":
        return 0 if learn(argv[1], argv[2]) else 1
    elif len(argv) == 4 and argv[0] == "force":
        mem = load_memory()
        mem[f"{argv[1]}::!{argv[2]}"] = argv[3]
        save_memory(mem)
    elif len(argv) == 2 and argv[0] == "build":
        for m in build(argv[1])[:20]:
            print("  still French:", m[:100])
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
