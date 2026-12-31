#!/usr/bin/env python3
"""Keep the French and English versions of the site in step.

The site is in French at the root and in English under en/: the English version of the
page X.html is en/X.html. Run this after adding, moving or editing a page:

    python3 tools/lang.py            # update every page
    python3 tools/lang.py --check    # only report pages without their other version
    python3 tools/lang.py copy X.html     # start en/X.html from X.html (or X.html from en/X.html):
                                          # same page, addresses of images, PDFs, scripts... rewritten

On every page it writes two blocks between markers, so that running it again changes nothing:
  - in <head>: the hreflang links between the two versions, the license link (CC BY 4.0; on the bike
    pages, Amike and Catamike, CC BY-SA 4.0, or CERN-OHL-S 2.0 for the plans and the 3D model; none on
    the math pages, which stay © Inria: see LICENSE.md), lang.css and lang.js, and on the French home page the redirection to /en/ of
    visitors whose browser is not set to French (only when they arrive from another site, and after
    the choice made with the switch);
  - after <body>: the FR | EN switch, the other language greyed out while that version is missing.
It also sets <html lang>, and in the English pages it points every link to a page at its English
version when there is one, at the French one otherwise.

Pages that only redirect (meta refresh) and 404.html are left alone.
"""

import posixpath
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://jdb666.github.io"
SKIP = {".git", "tools", "vendor", "node_modules"}

GLOBE = ('<svg viewBox="0 0 16 16" aria-hidden="true" focusable="false">'
         '<circle cx="8" cy="8" r="6.4"/><ellipse cx="8" cy="8" rx="2.7" ry="6.4"/>'
         '<path d="M1.6 8h12.8"/></svg>')

# French home page only. Same-site navigation (the wordmark, the FR button) never redirects.
DETECT = ('<script>(function(){var r=document.referrer,l;'
          'try{if(r&&new URL(r).origin===location.origin)return}catch(e){}'
          'if(/bot|crawl|spider|slurp|preview/i.test(navigator.userAgent))return;'
          'try{l=localStorage.getItem("lang")}catch(e){}'
          'if(!l)l=/^fr(-|$)/i.test((navigator.languages&&navigator.languages[0])||navigator.language||"")?"fr":"en";'
          'if(l==="en")location.replace("/en/"+location.search+location.hash)})();</script>')

URL_ATTRS = r"href|src|poster|data-src|data-open"

# The site is under CC BY 4.0, except the bike section, Amike and Catamike (plans, building page, cutting files and 3D
# model under CERN-OHL-S 2.0, everything else under CC BY-SA 4.0), and the math section, which stays © Inria, all rights
# reserved (LICENSE.md)
LICENSE = "https://creativecommons.org/licenses/by/4.0/"
LICENSE_BIKE = "https://creativecommons.org/licenses/by-sa/4.0/"
LICENSE_PLANS = "/bike/construction/CERN-OHL-S-2.0.txt"
PLANS = {"bike/construction.html", "bike/velo-prao-3d.html"}
_OHL = f'<a href="{LICENSE_PLANS}">CERN-OHL-S 2.0</a>'
_BIKE = {"fr": f'<a href="{LICENSE_BIKE}deed.fr">CC BY-SA 4.0</a> et {_OHL}', "en": f'<a href="{LICENSE_BIKE}">CC BY-SA 4.0</a> and {_OHL}'}
# Pages without a colophon (calculators, 3D models, generated pages) get the same notice at the end of <body>
LICENCE_TEXT = {
    "fr": ('Tout le contenu de ce site est sous licence <a rel="license" href="https://creativecommons.org/licenses/by/4.0/deed.fr">'
           'Creative Commons Attribution 4.0 (CC BY 4.0)</a>, sauf la section Amike et Catamike, sous licences '
           f'{_BIKE["fr"]}, et la section maths, '
           '© Inria, tous droits réservés ; les photos et citations d’autres auteurs restent à eux. © 2026 jdb666.'),
    "en": ('All content on this site is licensed under <a rel="license" href="https://creativecommons.org/licenses/by/4.0/">'
           'Creative Commons Attribution 4.0 (CC BY 4.0)</a>, except the Amike and Catamike section, licensed under '
           f'{_BIKE["en"]}, and the math section, '
           '© Inria, all rights reserved; photos and quotations by others remain theirs. © 2026 jdb666.'),
    "fr-math": ('La section maths est © 2026 Inria, tous droits réservés ; le reste du site est sous licence '
                '<a href="https://creativecommons.org/licenses/by/4.0/deed.fr">CC BY 4.0</a>, sauf la section Amike et Catamike, '
                f'sous licences {_BIKE["fr"]}.'),
    "en-math": ('The math section is © 2026 Inria, all rights reserved; the rest of the site is licensed under '
                '<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>, except the Amike and Catamike section, '
                f'licensed under {_BIKE["en"]}.'),
    "fr-bike": (f'La section Amike et Catamike est sous licence <a rel="license" href="{LICENSE_BIKE}deed.fr">Creative Commons '
                'Attribution, Partage dans les mêmes conditions 4.0 (CC BY-SA 4.0)</a>, sauf les plans, les fichiers de découpe et la '
                f'maquette 3D, sous licence {_OHL} ; les photos et citations d’autres auteurs restent à eux. © 2026 jdb666.'),
    "en-bike": (f'The Amike and Catamike section is licensed under <a rel="license" href="{LICENSE_BIKE}">Creative Commons '
                'Attribution-ShareAlike 4.0 (CC BY-SA 4.0)</a>, except the plans, the cutting files and the 3D model, licensed under '
                f'{_OHL}; photos and quotations by others remain theirs. © 2026 jdb666.'),
    "fr-plans": (f'Plans, fichiers de découpe et maquette 3D : matériel libre, sous licence <a rel="license" href="{LICENSE_PLANS}">'
                 'CERN-OHL-S 2.0</a>, sans aucune garantie. Les autres textes et images de la section Amike et Catamike sont sous '
                 f'licence <a href="{LICENSE_BIKE}deed.fr">CC BY-SA 4.0</a> ; les photos et citations d’autres auteurs restent à eux. '
                 '© 2026 jdb666.'),
    "en-plans": (f'Plans, cutting files and 3D model: open hardware, licensed under <a rel="license" href="{LICENSE_PLANS}">'
                 'CERN-OHL-S 2.0</a>, without any warranty. The other texts and images of the Amike and Catamike section are licensed '
                 f'under <a href="{LICENSE_BIKE}">CC BY-SA 4.0</a>; photos and quotations by others remain theirs. © 2026 jdb666.'),
}


# ------------------------------------------------------------------ paths

def site_pages():
    for p in sorted(ROOT.rglob("*.html")):
        rel = p.relative_to(ROOT).as_posix()
        if set(rel.split("/")[:-1]) & SKIP or rel == "404.html":
            continue
        if re.search(r'<meta[^>]+http-equiv=["\']?refresh', p.read_text(encoding="utf-8"), re.I):
            continue
        yield rel


def lang_of(rel):
    return "en" if rel.startswith("en/") else "fr"


def other(rel):
    return rel[3:] if rel.startswith("en/") else "en/" + rel


def url_of(rel):
    """Address of a page file: sail/index.html -> /sail/, index.html -> /."""
    url = "/" + rel
    return url[: -len("index.html")] if url.endswith("/index.html") else url


def split_url(url):
    m = re.match(r"([^?#]*)(.*)", url, re.S)
    return m.group(1), m.group(2)


def resolve(url, rel):
    """Site path ('/sail/x.html') that a relative or root-absolute address of page rel points to,
    with its query and fragment apart; None for external addresses and bare fragments."""
    if not url or re.match(r"^([a-z][a-z0-9+.-]*:|//|#)", url, re.I):
        return None
    path, rest = split_url(url)
    if not path:
        return None
    if path.startswith("/"):
        target = posixpath.normpath(path)
    else:
        target = posixpath.normpath(posixpath.join(posixpath.dirname("/" + rel), path))
    if (path.endswith("/") or path in (".", "..") or path.endswith("/.") or path.endswith("/..")) and not target.endswith("/"):
        target += "/"
    return target, rest


def page_file(target):
    """The HTML file a site path opens, or None for an image, a PDF, a script..."""
    t = target.lstrip("/")
    if target.endswith("/"):
        return t + "index.html"
    if t.endswith(".html"):
        return t
    if t and (ROOT / t).is_dir():
        return t + "/index.html"
    return None


def relative(from_rel, to_rel):
    to_url = url_of(to_rel)
    r = posixpath.relpath(to_url, posixpath.dirname("/" + from_rel))
    if r == ".":
        return "./"
    return r + "/" if to_url.endswith("/") else r


# ------------------------------------------------------------------ text regions

def masked(text):
    """Spans of the code of scripts and styles, and of comments: no address is rewritten there
    (the opening tag stays visible, for <script src>)."""
    spans = [m.span(1) for m in re.finditer(r"<script\b[^>]*>(.*?)</script\s*>|<style\b[^>]*>(.*?)</style\s*>",
                                             text, re.S | re.I) if m.group(1) is not None]
    spans += [m.span(2) for m in re.finditer(r"<script\b[^>]*>(.*?)</script\s*>|<style\b[^>]*>(.*?)</style\s*>",
                                              text, re.S | re.I) if m.group(2) is not None]
    spans += [m.span() for m in re.finditer(r"<!--.*?-->", text, re.S)]
    return spans


def outside(spans, pos):
    return not any(a <= pos < b for a, b in spans)


def sub_outside(pattern, repl, text, flags=0):
    spans = masked(text)
    out, last = [], 0
    for m in re.finditer(pattern, text, flags):
        if outside(spans, m.start()):
            out.append(text[last:m.start()])
            out.append(repl(m))
            last = m.end()
    out.append(text[last:])
    return "".join(out)


# ------------------------------------------------------------------ copy a page into the other language

def copy_page(src_rel):
    """Copy a page into the other tree. The two trees have the same shape, so a relative link to a
    page stays as it is; images, PDFs, scripts and styles stay where they are and get a root path."""
    dst_rel = other(src_rel)
    text = (ROOT / src_rel).read_text(encoding="utf-8")

    def fix(url):
        r = resolve(url, src_rel)
        if r is None or url.startswith("/"):
            return url
        target, rest = r
        if page_file(target) is not None:
            return url
        return target + rest

    def attr(m):
        q = m.group(3) or ""
        value = m.group(4) if m.group(3) else m.group(5)
        return f'{m.group(1)}{m.group(2)}={q}{fix(value)}{q}'

    text = sub_outside(r'(\s)(%s)\s*=\s*(?:(["\'])(.*?)\3|([^\s"\'>]+))' % URL_ATTRS, attr, text, re.I | re.S)

    def srcset(m):
        parts = [p.strip() for p in m.group(3).split(",")]
        fixed = []
        for p in parts:
            bits = p.split(None, 1)
            fixed.append(" ".join([fix(bits[0])] + bits[1:]))
        return f'{m.group(1)}srcset={m.group(2)}{", ".join(fixed)}{m.group(2)}'

    text = sub_outside(r'(\s)srcset\s*=\s*(["\'])(.*?)\2', srcset, text, re.I | re.S)

    # import maps resolve against the page; their prefixes ("three/addons/") are folders of modules
    def module(url):
        r = resolve(url, src_rel)
        return url if r is None or url.startswith("/") else r[0] + r[1]

    def importmap(m):
        return re.sub(r'(":\s*")([^"]+)(")', lambda n: n.group(1) + module(n.group(2)) + n.group(3), m.group(0))

    text = re.sub(r'<script[^>]*type=["\']importmap["\'][^>]*>.*?</script>', importmap, text, flags=re.S | re.I)

    # url() of the style sheets and style attributes (not of the scripts)
    def css(block):
        return re.sub(r"url\((['\"]?)(?!data:|#)([^)'\"]+)\1\)",
                      lambda m: f"url({m.group(1)}{fix(m.group(2))}{m.group(1)})", block)

    text = re.sub(r"(<style\b[^>]*>)(.*?)(</style>)", lambda m: m.group(1) + css(m.group(2)) + m.group(3),
                  text, flags=re.S | re.I)
    text = sub_outside(r'(\sstyle=)(["\'])(.*?)\2', lambda m: m.group(1) + m.group(2) + css(m.group(3)) + m.group(2),
                       text, re.I | re.S)

    out = ROOT / dst_rel
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    return dst_rel


# ------------------------------------------------------------------ the two blocks

def head_block(rel, both):
    lang = lang_of(rel)
    fr_rel = rel[3:] if lang == "en" else rel
    en_rel = "en/" + fr_rel
    lines = []
    if both:
        default = fr_rel if fr_rel == "index.html" else en_rel
        lines += [f'<link rel="alternate" hreflang="fr" href="{SITE}{url_of(fr_rel)}">',
                  f'<link rel="alternate" hreflang="en" href="{SITE}{url_of(en_rel)}">',
                  f'<link rel="alternate" hreflang="x-default" href="{SITE}{url_of(default)}">']
    if not fr_rel.startswith("math/"):
        lic = LICENSE_PLANS if fr_rel in PLANS else LICENSE_BIKE if fr_rel.startswith("bike/") else LICENSE
        lines.append(f'<link rel="license" href="{lic}">')
    lines.append('<link rel="stylesheet" href="/assets/lang.css">')
    lines.append('<script>if(window.self!==window.top)document.documentElement.classList.add("lang-framed");</script>')
    if rel == "index.html":
        lines.append(DETECT)
    lines.append('<script src="/assets/lang.js" defer></script>')
    return "<!-- lang:head -->\n" + "\n".join(lines) + "\n<!-- /lang:head -->"


def switch_block(rel, both):
    lang = lang_of(rel)
    there = url_of(other(rel))
    if lang == "fr":
        fr = '<span class="lang-cur" lang="fr" aria-current="true">FR</span>'
        en = (f'<a class="lang-alt" href="{there}" hreflang="en" lang="en" title="Read this page in English" '
              f'aria-label="Read this page in English">EN</a>' if both else
              '<span class="lang-off" lang="en" title="English version in preparation">EN</span>')
    else:
        fr = (f'<a class="lang-alt" href="{there}" hreflang="fr" lang="fr" title="Lire cette page en français" '
              f'aria-label="Lire cette page en français">FR</a>' if both else
              '<span class="lang-off" lang="fr" title="Version française en préparation">FR</span>')
        en = '<span class="lang-cur" lang="en" aria-current="true">EN</span>'
    return (f'<!-- lang:switch --><nav class="lang-switch" aria-label="Langue / Language">{GLOBE}{fr}{en}</nav>'
            f'<!-- /lang:switch -->')


def licence_block(rel):
    lang = lang_of(rel)
    fr_rel = rel[3:] if lang == "en" else rel
    key = lang + ("-math" if fr_rel.startswith("math/") else "-plans" if fr_rel in PLANS else
                  "-bike" if fr_rel.startswith("bike/") else "")
    return f'<!-- lang:licence --><p class="lang-licence">{LICENCE_TEXT[key]}</p><!-- /lang:licence -->'


def strip_blocks(text):
    return re.sub(r"\n?<!-- lang:(head|switch|licence) -->.*?<!-- /lang:\1 -->", "", text, flags=re.S)


def set_html_lang(text, lang):
    m = re.search(r"<html\b[^>]*>", text, re.I)
    if not m:
        d = re.search(r"<!doctype[^>]*>", text, re.I)
        pos = d.end() if d else 0
        return text[:pos] + f'\n<html lang="{lang}">' + text[pos:]
    tag = m.group(0)
    if re.search(r"\slang=", tag):
        new = re.sub(r'(\s)lang=("[^"]*"|\'[^\']*\'|[^\s>]+)', rf'\1lang="{lang}"', tag)
    else:
        new = tag[:-1] + f' lang="{lang}">'
    return text[:m.start()] + new + text[m.end():]


def insert_head(text, block):
    m = re.search(r"<meta\s+charset[^>]*>", text, re.I) or re.search(r"<head\b[^>]*>", text, re.I)
    return text[:m.end()] + "\n" + block + text[m.end():]


def insert_switch(text, block):
    m = re.search(r"<body\b[^>]*>", text, re.I)
    if m:
        pos = m.end()
    else:  # no <body> tag: before the first element of the body
        spans = masked(text)
        pos = next(n.start() for n in re.finditer(r"<(main|div|header|section|article|nav|h1|p)\b", text, re.I)
                   if outside(spans, n.start()))
        return text[:pos] + block + "\n" + text[pos:]
    return text[:pos] + "\n" + block + text[pos:]


def insert_licence(text, block):
    """The license notice, before </body>, on pages that have no colophon of their own."""
    if 'class="colophon"' in text:
        return text
    ends = list(re.finditer(r"</body>", text, re.I))
    if not ends:
        return text.rstrip("\n") + "\n" + block + "\n"
    pos = ends[-1].start()
    return text[:pos] + block + "\n" + text[pos:]


# ------------------------------------------------------------------ links of the English pages

def repoint(text, rel, report):
    """English pages: a link to a page goes to its English version when there is one."""
    def tag(m):
        t = m.group(0)
        h = re.search(r'(\shref=)(["\'])(.*?)\2', t, re.S)
        if not h:
            return t
        r = resolve(h.group(3), rel)
        if r is None:
            return t
        target, rest = r
        f = page_file(target)
        if f is None:
            return t
        if f.startswith("en/"):
            if (ROOT / f).exists():
                return t
            new, mark = url_of(f[3:]) + rest, True
        elif (ROOT / ("en/" + f)).exists():
            new, mark = relative(rel, "en/" + f) + rest, False
        else:
            new, mark = h.group(3), True
        if mark:
            report.append(f"{rel}: link to the French page {url_of(f.removeprefix('en/'))}")
        t = t[:h.start(3)] + new + t[h.end(3):]
        has = re.search(r'\shreflang=(["\'])fr\1', t)
        if mark and not has:
            t = t[:-1] + ' hreflang="fr">'
        elif not mark and has:
            t = t[:has.start()] + t[has.end():]
        return t

    return sub_outside(r"<a\b[^>]*>", tag, text, re.I | re.S)


# ------------------------------------------------------------------ main

def update(rel, report):
    path = ROOT / rel
    text = path.read_text(encoding="utf-8")
    both = (ROOT / other(rel)).exists()
    if not both:
        report.append(f"{rel}: no {'English' if lang_of(rel) == 'fr' else 'French'} version")
    new = strip_blocks(text)
    new = set_html_lang(new, lang_of(rel))
    if lang_of(rel) == "en":
        new = repoint(new, rel, report)
    new = insert_head(new, head_block(rel, both))
    new = insert_switch(new, switch_block(rel, both))
    new = insert_licence(new, licence_block(rel))
    if new != text:
        path.write_text(new, encoding="utf-8")
        return True
    return False


def main(argv):
    if argv[:1] == ["copy"]:
        for rel in argv[1:]:
            print("wrote", copy_page(rel))
        return 0
    check = "--check" in argv
    report, changed = [], []
    for rel in site_pages():
        if check:
            if not (ROOT / other(rel)).exists():
                report.append(f"{rel}: no other version")
        elif update(rel, report):
            changed.append(rel)
    for line in report:
        print(line)
    if not check:
        print(f"{len(changed)} page(s) updated")
    return 1 if (check and report) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
