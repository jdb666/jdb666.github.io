# jdb666.github.io

Personal site: boats and bikes (`boats-bikes/`, a group of three subsections: Sail and Row in `sail/`, Bi-Plane Sail (YinYang) in `biplane/`, the Nacra 5.80 Rando, whose pages stay in `sail/`, and Catabike in `bike/`), math, Dao, whistling (deep thoughts stays online at deep-thoughts/, but is no longer linked). Plain HTML and CSS with no build step, served by GitHub Pages
(`.nojekyll` turns Jekyll off).

## Two languages

The site is in French at the root and in English under `en/`: the English version of `X.html` is
`en/X.html`, the same page with its text translated. Images, PDFs, scripts and styles exist once, at
the root; the English pages reach them by root paths (`/sail/img/…`). The PDFs are in French only,
except the draft article of `bike/`, in both languages.

Every page carries an FR | EN switch at the top right (`assets/lang.css`, `assets/lang.js`). The French
home page sends visitors who arrive from another site to `/en/` when the language they chose with the
switch, or else their browser's, is not French. `tools/lang.py` writes the switch, the hreflang links
and `<html lang>` on every page, and points the links of the English pages at English pages:

```
python3 tools/lang.py              # after adding or editing a page
python3 tools/lang.py --check      # pages without their other version
python3 tools/lang.py copy X.html  # start en/X.html from X.html, addresses rewritten, then translate it
```

To change a page, change both versions. The pages written by hand (home page, section pages,
`sail/evaa-photos.html`, `404.html`) are edited in both languages. The other English pages are built from
their French page by `tools/translate.py` and a translation memory, `tools/i18n/en.tsv` (one paragraph,
heading, table cell, label or script string per line: French, tab, English):

```
python3 tools/translate.py todo  sail/nacra580/synthese.html new.tsv  # what the memory lacks: id, French
# in new.tsv, replace each French text by its English (same numbered tags <1>…</1>, <2/>; "=" keeps it)
python3 tools/translate.py learn sail/nacra580/synthese.html new.tsv
python3 tools/translate.py build sail/nacra580/synthese.html          # writes en/sail/nacra580/synthese.html
```

Built this way: `en/bike/` aile, biblio, calculateur, construction, queue, rendement and velo-prao-3d; `en/sail/`
nacra-580-rando-3d, hc16-rando-nacelle, p160/maquette, nacra580/synthese and nacra580/greement;
`en/dao/llm-et-dao/`.
tools/make_nacra.py and tools/make_llm_dao.py run `build` themselves: a paragraph that is new or changed
in the French source stays in French on the English page until it goes through `todo` and `learn`.

```
index.html            home page (French); en/index.html, the English one
math/ sail/ bike/ dao/ deep-thoughts/ whistling/   one folder per section (index.html); deep-thoughts/ is in no menu; ideas/, videos/ and tao/ redirect
boats-bikes/index.html        the boats and bikes page: its three subsections (sail/, biplane/, bike/), which keep their folders
dao/maitre-taoiste/            the Daoist master skill (SKILL.md) and its ZIP, rebuilt by tools/make_tao.py
en/dao/daoist-master/          its English version (the master answers in English), same script
dao/llm-et-dao/                the essay « Le modèle de langage et le Dao » (page, diagrams, PDF), built by tools/make_llm_dao.py
sail/*.pdf, sail/*.html       project documents, plans and 3D model pages
sail/nacra580/                 Nacra 5.80 Rando: synthesis and rig analysis pages, mast foot drawings, CAD of the Nacra 5.8
biplane/index.html            the Bi-Plane Sail section (Voile biplan): the Nacra 5.80 Rando pages, which stay in sail/
sail/p160/                     E’vva’a (HC16 Rando, platform 160): 3D model and drawings, from the cao_hc160 repository
sail/vendor/                   three.js (r128 and 0.160) and fonts for the 3D pages, served locally
bike/*.html                   Catabike, the sail bike as a small catamaran: 3D model (catabike-3d.html), calculators, self-trimming wings (aile.html),
                              the tail lever in motion (queue.html), building it (construction.html), bibliography; logo bike/img/catabike.svg;
                              velo-prao-3d.html only redirects to catabike-3d.html. Until 1 January 2027 the project was (CAT)AMIKE: see commit 2445b74
bike/amike-catalyst-*.pdf      draft of the article for Catalyst, the journal of the AYRS, in French (-fr) and English (-en); still about (CAT)AMIKE
bike/construction/            its drawings (SVG, PNG), cutting files (DXF) and their ZIP, under CERN-OHL-S 2.0 (NOTICE.txt, full text in
                              CERN-OHL-S-2.0.txt), like construction.html and the 3D model; the scripts that draw them are not in
                              this repository
bike/vendor/                   three.js (r128) and fonts for the 3D model and the calculators, served locally
404.html              page shown for unknown addresses (sends old addresses below tao/ to dao/)
assets/site.css       styles (Alegreya, self-hosted in assets/fonts, SIL Open Font License)
assets/cloud.js       point-cloud animation
assets/viewer.js      menu + viewer of the math and sail pages (content shown on hover)
assets/cloud-data.js  generated data for the animation (do not edit by hand)
tools/make_cloud.py   generator for assets/cloud-data.js
tools/make_tao.py     rebuilds the two skill ZIPs and the copy of each SKILL.md on the two Dao pages
tools/lang.py         FR | EN switch, hreflang links, links of the English pages
tools/translate.py    builds an English page from its French page and tools/i18n/en.tsv
tools/make_nacra.py   builds sail/nacra580/ (synthesis, rig analysis, mast foot drawings, CAD) from a checkout of cao_nacra580
tools/make_llm_dao.py builds dao/llm-et-dao/ from the docs/ folder of a checkout of D-AI-O
LICENSE.md            license of the site, in French and English
```

## Editing

Edit the HTML files directly, in both languages. The menu of each section page has two levels: the
sections (`div.sections-main`: boats and bikes, math, Dao, whistling) and, on a second line, the
subsections of boats and bikes (`div.subsections`: Sail and Row, Bi-Plane Sail (YinYang), Catabike); on the home page, the subsections are listed under the words boats and bikes. To add a
section, copy one of the section folders (and its English twin under `en/`), then add its link to the
list on `index.html` and `en/index.html` and to the menu of each section page, then run
`python3 tools/lang.py`.

## The point cloud

On the home page, a cloud of 900 points rests as a Gaussian. Hovering a section word sends the
points to that section's shape (the formula of quadratic optimal transport, a two-mast catamaran, a
bicycle with a wing, 道, a logarithmic spiral). Clicking the points goes through the shapes of the words
shown on the page, so the spiral of the hidden deep thoughts section stays out. The math page's small mark
keeps the integral sign.

`tools/make_cloud.py` stipples each shape with weighted Lloyd relaxation (the Gaussian by
variable-radius dart throwing), then solves, for every pair of shapes, the exact discrete
optimal transport problem between the two uniform empirical measures for the quadratic cost
(an assignment problem, `scipy.optimize.linear_sum_assignment`). In the browser each point moves
in a straight line to its image: the displacement interpolation, i.e. the W2 geodesic between
the two clouds.

To regenerate (needs numpy, scipy, Pillow, XeLaTeX with unicode-math, pdftoppm, and the Latin Modern
Math and Noto Serif CJK fonts):

```
python3 tools/make_cloud.py --preview /tmp/cloud-previews
```

To preview the site locally: `python3 -m http.server` in this folder, then open
http://localhost:8000.

## License

Unless otherwise noted, the site is © 2026 jdb666, licensed under Creative Commons Attribution 4.0
International (CC BY 4.0). In the Catabike section (`bike/`, `en/bike/`), the plans, the building page, the
cutting files and the 3D model are open hardware, under the CERN Open Hardware Licence version 2, strongly reciprocal
(CERN-OHL-S-2.0); everything else is under Creative Commons Attribution-ShareAlike 4.0 International (CC BY-SA 4.0). The
math section (`math/`, `en/math/`) stays © Inria, all rights reserved; credited photos, quotations, and the libraries and fonts in the `vendor/` folders and
`assets/fonts/` keep their own rights. Details in LICENSE.md. `tools/lang.py` puts the license link in the head of every
page but the math pages, and the license notice at the end of every page that has no colophon of its own.
