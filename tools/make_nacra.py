#!/usr/bin/env python3
"""Build the Nacra 5.80 Rando resources of the sail section from a checkout of the
cao_nacra580 repository (private): the project synthesis and the rig analysis as
pages with their figures, the mast-foot drawings in one PDF, and the CAD of the
original Nacra 5.8. The 2021 rig plans are left out on purpose.

    python3 tools/make_nacra.py ../cao_nacra580

Needs pandoc and pdfunite (poppler).
"""

import html
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "sail" / "nacra580"

# Figures of the repository, placed after the first line of the synthesis that names them.
FIGURES = {
    "etudes/cv_nacra.png": "Centres véliques des deux gréements et centre de dérive.",
    "etudes/biplan_aero.png": "Les deux voiles ensemble : efforts selon le vent apparent, le réglage et l’enroulement.",
    "etudes/biplan_polaires.png": "Vitesses prévues, mâts au plan.",
    "etudes/biplan_mats.png": "Position et quête des mâts.",
    "etudes/biplan_reduction.png": "Voile au vent réduite, voile sous le vent pleine, et les autres façons de réduire.",
    "etudes/biplan_barre.png": "Dérive au vent relevée, barre réglée par la voile au vent.",
    "etudes/assises.png": "Deux équipiers assis : contact avec les voiles selon la place et la rehausse des mâts.",
    "dessins/tube_rehausse_350.png": "Tube de mât prolongé de 0,35 m au-dessus du pont : coupe et élévation.",
    "dessins/tubes_rehausses_3d.png": "Tubes rehaussés, vue 3D.",
    "etudes/moteur_coffre.png": "Moteur et batterie dans le coffre avant : les trois solutions étudiées.",
}

# Drawings joined into one PDF, the retained solution first.
DRAWINGS = ["dessins/pied_mat_pvc.pdf", "dessins/semelle.pdf", "dessins/pied_mat_carbone.pdf",
            "dessins/semelle_cp.pdf", "dessins/tube_double_plan.pdf", "dessins/tube_alu_plan.pdf"]

RIG_HEADING = "## Gréement biplan"

PAGE = """<!doctype html>
<html lang="fr">
<head>
  <meta charset="utf-8">
  <meta name="author" content="Jean-David Benamou">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title}</title>
  <meta name="color-scheme" content="light dark">
  <link rel="icon" href="../../favicon.svg" type="image/svg+xml">
  <link rel="stylesheet" href="../../assets/site.css">
  <script>if (window.self !== window.top) document.documentElement.classList.add("is-framed");</script>
</head>
<body>
  <div class="frame doc-frame">
    <p class="doc-up"><a href="../">voile</a></p>
    <article class="doc">
{body}
    </article>
  </div>
</body>
</html>
"""


def with_figures(lines):
    """Insert each figure after the first line that names it."""
    placed, out = set(), []
    for line in lines:
        out.append(line)
        for path, caption in FIGURES.items():
            if path in line and path not in placed:
                placed.add(path)
                out += ["", f"![{caption}](img/{Path(path).name})", ""]
    missing = set(FIGURES) - placed
    if missing:
        raise SystemExit(f"figures not named in the synthesis: {sorted(missing)}")
    return out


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
    return body


def toc(body):
    items = re.findall(r'<h2 id="([^"]+)">(.*?)</h2>', body)
    lis = "\n".join(f'        <li><a href="#{i}">{re.sub(r"<[^>]+>", "", t)}</a></li>' for i, t in items)
    return f'      <nav class="doc-toc" aria-label="Sommaire">\n        <p>Sommaire</p>\n        <ol>\n{lis}\n        </ol>\n      </nav>\n'


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    repo = Path(sys.argv[1]).resolve()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "img").mkdir(exist_ok=True)
    for path in FIGURES:
        shutil.copyfile(repo / path, OUT / "img" / Path(path).name)

    lines = with_figures((repo / "SYNTHESE_nacra580.md").read_text(encoding="utf-8").splitlines())

    # the whole synthesis, with a table of contents under the title
    full = to_html("\n".join(lines) + "\n")
    h1_end = full.index("</h1>") + len("</h1>")
    full = full[:h1_end] + "\n" + toc(full) + full[h1_end:]
    (OUT / "synthese.html").write_text(PAGE.format(title="Nacra 5.80 Rando : synthèse", body=full), encoding="utf-8")

    # the rig analysis alone: the biplane section, one level up
    start = next(i for i, l in enumerate(lines) if l.startswith(RIG_HEADING))
    end = next(i for i in range(start + 1, len(lines)) if lines[i].startswith("## "))
    part = [l[1:] if l.startswith("##") else l for l in lines[start:end]]
    lead = ("*Extrait de la [synthèse du projet](synthese.html), où sont aussi la plateforme, "
            "les centres véliques, les tubes de mât, la capote et le coffre.*")
    rig = to_html(part[0] + "\n\n" + lead + "\n\n" + "\n".join(part[1:]) + "\n")
    (OUT / "greement.html").write_text(PAGE.format(title="Nacra 5.80 Rando : gréement biplan", body=rig), encoding="utf-8")

    subprocess.run(["pdfunite", *[str(repo / d) for d in DRAWINGS], str(OUT / "plans-pied-de-mat.pdf")], check=True)
    shutil.copyfile(repo / "nacra58.step", OUT / "nacra58.step")
    print("wrote", ", ".join(sorted(p.name for p in OUT.iterdir())))
    # the FR | EN switch and the links between the two versions
    subprocess.run([sys.executable, str(ROOT / "tools" / "lang.py")], check=True)
    # the English pages, from the translation memory: new or changed paragraphs stay in French
    # until they are translated (tools/translate.py todo / learn, see the README)
    for page in ("sail/nacra580/synthese.html", "sail/nacra580/greement.html"):
        subprocess.run([sys.executable, str(ROOT / "tools" / "translate.py"), "build", page], check=True)


if __name__ == "__main__":
    main()
