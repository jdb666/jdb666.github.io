# jdb666.github.io

Personal site: math, sail, bike, Dao, whistling (deep thoughts stays online at deep-thoughts/, but is no longer linked). Plain HTML and CSS with no build step, served by GitHub Pages
(`.nojekyll` turns Jekyll off).

```
index.html            home page
math/ sail/ bike/ dao/ deep-thoughts/ whistling/   one folder per section (index.html); deep-thoughts/ is in no menu; ideas/, videos/ and tao/ redirect
dao/maitre-taoiste/            the Daoist master skill (SKILL.md) and its ZIP, rebuilt by tools/make_tao.py
dao/llm-et-dao/                the essay « Le modèle de langage et le Dao » (page, diagrams, PDF), built by tools/make_llm_dao.py
sail/*.pdf, sail/*.html       project documents, plans and 3D model pages
sail/nacra580/                 Nacra 5.80 Rando: synthesis and rig analysis pages, mast foot drawings, CAD of the Nacra 5.8
sail/p160/                     E’vva’a (HC16 Rando, platform 160): 3D model and drawings, from the cao_hc160 repository
sail/vendor/                   three.js (r128 and 0.160) and fonts for the 3D pages, served locally
bike/*.pdf, bike/*.html       Pacific prao sail bike module: project dossier, 3D model (velo-prao-3d.html) and calculators
bike/vendor/                   three.js (r128) and fonts for the 3D model and the calculators, served locally
404.html              page shown for unknown addresses (sends old addresses below tao/ to dao/)
assets/site.css       styles (Alegreya, self-hosted in assets/fonts, SIL Open Font License)
assets/cloud.js       point-cloud animation
assets/viewer.js      menu + viewer of the math and sail pages (content shown on hover)
assets/cloud-data.js  generated data for the animation (do not edit by hand)
tools/make_cloud.py   generator for assets/cloud-data.js
tools/make_tao.py     rebuilds dao/maitre-taoiste.zip and the copy of SKILL.md on the Dao page
tools/make_nacra.py   builds sail/nacra580/ (synthesis, rig analysis, mast foot drawings, CAD) from a checkout of cao_nacra580
tools/make_llm_dao.py builds dao/llm-et-dao/ from the docs/ folder of a checkout of D-AI-O
```

## Editing

Edit the HTML files directly. To add a section, copy one of the section folders, then add
its link to the list on `index.html` and to the menu of each section page.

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
