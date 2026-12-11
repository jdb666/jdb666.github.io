#!/usr/bin/env python3
"""Build the page of the essay « Le modèle de langage et le Dao — analyse comparée »
(dao/llm-et-dao/) from the docs/ folder of a checkout of the D-AI-O repository: the
essay as a page, with its table of contents, its two diagrams and the notes of each
section set apart, and the PDF beside it.

    python3 tools/make_llm_dao.py ../D-AI-O/docs

Needs pandoc.
"""

import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "dao" / "llm-et-dao"
SOURCE = "llm-et-dao-analyse-comparee"   # .md and .pdf in the docs/ folder of D-AI-O
PDF = "llm-et-dao.pdf"

TITLE = "Le modèle de langage et le Dao — analyse comparée"
DESCRIPTION = ("Ce qu’un grand modèle de langage et le Dao du Daodejing et du Zhuangzi ont en commun, "
               "rapprochement par rapprochement : homologie, analogie ou métaphore, et les limites de la comparaison.")

PAGE = """<!doctype html>
<html lang="fr">
<head>
  <meta charset="utf-8">
  <meta name="author" content="Claude, avec l’assistance de Jean-David Benamou">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title}</title>
  <meta name="description" content="{description}">
  <meta name="color-scheme" content="light dark">
  <link rel="icon" href="../../favicon.svg" type="image/svg+xml">
  <link rel="stylesheet" href="../../assets/site.css">
  <script>if (window.self !== window.top) document.documentElement.classList.add("is-framed");</script>
</head>
<body>
  <div class="frame doc-frame">
    <p class="doc-up"><a href="../">Dao</a></p>
    <article class="doc">
{body}
    </article>
  </div>
</body>
</html>
"""


def without_section(lines, heading):
    """Drop a level-2 section, its heading included (the essay's own table of contents)."""
    start = lines.index(heading)
    end = next(i for i in range(start + 1, len(lines)) if lines[i].startswith("## "))
    return lines[:start] + lines[end:]


def to_html(markdown):
    r = subprocess.run(["pandoc", "-f", "gfm", "-t", "html5", "--wrap=none"],
                       input=markdown, capture_output=True, text=True, check=True)
    body = r.stdout
    # an image alone in its paragraph becomes a figure, its alt text the caption
    body = re.sub(r'<p><img src="([^"]+)" alt="([^"]*)" ?/?></p>',
                  lambda m: f'<figure><a href="{m.group(1)}" target="_blank" rel="noopener"><img src="{m.group(1)}" alt="" loading="lazy"></a>'
                            f'<figcaption>{m.group(2)}</figcaption></figure>', body)
    # tables scroll on their own on narrow screens
    body = re.sub(r"<table>", '<div class="doc-table"><table>', body)
    body = body.replace("</table>", "</table></div>")
    # each section ends with a rule and its notes: the notes go in their own block
    body = re.sub(r"<hr />\n(.*?)(?=<h[23][ >]|\Z)",
                  lambda m: f'<div class="doc-notes">\n{m.group(1)}</div>\n', body, flags=re.S)
    return body


def toc(body):
    """Sections, and the subsections under them."""
    out, open_sub = [], False
    for level, ident, text in re.findall(r'<h([23]) id="([^"]+)">(.*?)</h[23]>', body):
        text = re.sub(r"<[^>]+>", "", text)
        if level == "2":
            if open_sub:
                out.append("          </ol></li>")
                open_sub = False
            elif out:
                out[-1] += "</li>"
            out.append(f'        <li><a href="#{ident}">{text}</a>')
        else:
            if not open_sub:
                out.append("          <ol>")
                open_sub = True
            out.append(f'            <li><a href="#{ident}">{text}</a></li>')
    out.append("          </ol></li>" if open_sub else "</li>")
    items = "\n".join(out).replace("\n</li>", "</li>")
    return (f'      <nav class="doc-toc" aria-label="Table des matières">\n        <p>Table des matières</p>\n'
            f'        <ol>\n{items}\n        </ol>\n      </nav>\n')


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    docs = Path(sys.argv[1]).resolve()
    lines = (docs / f"{SOURCE}.md").read_text(encoding="utf-8").splitlines()
    lines = without_section(lines, "## Table des matières")

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "img").mkdir(exist_ok=True)
    for name in sorted(set(re.findall(r"\]\(img/([^)]+)\)", "\n".join(lines)))):
        shutil.copyfile(docs / "img" / name, OUT / "img" / name)
    shutil.copyfile(docs / f"{SOURCE}.pdf", OUT / PDF)

    body = to_html("\n".join(lines) + "\n")
    # the line under the title (date and author) gets the PDF, then the table of contents
    byline = re.search(r"</h1>\n<p>(.*?)</p>\n", body)
    if not byline:
        raise SystemExit("no line under the title")
    head = f'</h1>\n<p class="status">{byline.group(1)} · <a href="{PDF}">version PDF</a></p>\n'
    body = body[:byline.start()] + head + toc(body) + body[byline.end():]

    (OUT / "index.html").write_text(PAGE.format(title=TITLE, description=DESCRIPTION, body=body), encoding="utf-8")
    print("wrote", ", ".join(sorted(p.name for p in OUT.iterdir())))
    # the FR | EN switch and the links between the two versions
    subprocess.run([sys.executable, str(ROOT / "tools" / "lang.py")], check=True)
    # the English page, from the translation memory: new or changed paragraphs stay in French
    # until they are translated (tools/translate.py todo / learn, see the README)
    subprocess.run([sys.executable, str(ROOT / "tools" / "translate.py"), "build", "dao/llm-et-dao/index.html"], check=True)


if __name__ == "__main__":
    main()
