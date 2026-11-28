#!/usr/bin/env python3
"""Generate the point clouds and optimal transport plans used by assets/cloud.js.

Each shape is a cloud of N points in the unit square (y pointing down), obtained by
weighted Lloyd relaxation (centroidal Voronoi stippling) of a raster mask.

For every pair of shapes we solve the exact discrete optimal transport problem between
the two uniform empirical measures for the quadratic cost. With equal numbers of points
this is an assignment problem (scipy.optimize.linear_sum_assignment). In the browser,
each point moves along a straight line to its image: this is the displacement
interpolation, i.e. the W2 geodesic between the two empirical measures.

The "math" shape is the variational formulation of quadratic optimal transport,
typeset with XeLaTeX (unicode-math, Latin Modern Math) and rasterised with pdftoppm:
both are needed to regenerate the data, not to serve the site. The integral sign is
kept as a static shape, "integral", for the small mark of the math page, where the
formula would be too small to read.

Usage:
    python3 tools/make_cloud.py                 # writes assets/cloud-data.js
    python3 tools/make_cloud.py --preview DIR   # also writes PNG previews to DIR
"""

import argparse
import base64
import json
import subprocess
import tempfile
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import binary_dilation
from scipy.optimize import linear_sum_assignment
from scipy.spatial import cKDTree

N = 900          # points per shape
R = 640          # raster resolution of the masks
SS = 4           # supersampling for hand-drawn shapes
SEED = 20261127

FONT_MATH = "/usr/share/texmf/fonts/opentype/public/lm-math/latinmodern-math.otf"
FONT_CJK = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc"
FONT_CJK_SC = 2  # index of "Noto Serif CJK SC" in the collection

ORDER = ["gauss", "math", "sail", "bike", "tao", "thoughts", "videos"]
STATIC = ["integral"]  # shapes shown at rest only: no transport plans

# W_2^2 as the value of the Kantorovich problem for the quadratic cost.
FORMULA = r"\begin{gathered} W_2^2(\mu,\nu) = \\ \min_{\pi\in\Pi(\mu,\nu)} \int |x-y|^2\, d\pi \end{gathered}"
TEX_TEMPLATE = r"""\documentclass[border=1pt]{standalone}
\usepackage{amsmath}
\usepackage{unicode-math}
\setmathfont{Latin Modern Math}
\begin{document}$%s$\end{document}
"""

rng = np.random.default_rng(SEED)


# --------------------------------------------------------------------------- masks

def grid():
    c = (np.arange(R) + 0.5) / R
    return np.meshgrid(c, c)  # X (right), Y (down)


def gaussian_stipple(n=N, sigma=0.12, cut=3.0, center=(0.5, 0.5), candidates=60000):
    """Blue-noise sample of an isotropic Gaussian N(center, sigma^2 I) truncated at cut * sigma:
    variable-radius dart throwing with exclusion radius ~ density^(-1/2), so that the point
    density follows the Gaussian without the lattice artefacts of Lloyd relaxation."""
    cand = rng.normal(size=(candidates, 2)) * sigma
    cand = cand[np.linalg.norm(cand, axis=1) <= cut * sigma]
    base = np.exp((cand ** 2).sum(1) / (4 * sigma ** 2))   # density^(-1/2), up to a constant

    def throw(k):
        pts = np.zeros((2 * n, 2))
        rad = np.zeros(2 * n)
        m = 0
        for x, b in zip(cand, base):
            r = k * b
            if m and np.any(((pts[:m] - x) ** 2).sum(1) < ((rad[:m] + r) / 2) ** 2):
                continue
            pts[m], rad[m] = x, r
            m += 1
            if m == len(pts):
                break
        return pts[:m]

    lo, hi = 1e-3, 0.1        # exclusion scale: too dense ... too sparse
    for _ in range(18):
        mid = (lo * hi) ** 0.5
        if len(throw(mid)) >= n:
            lo = mid
        else:
            hi = mid
    pts = throw(lo)
    pts = pts[np.sort(rng.choice(len(pts), size=n, replace=False))]
    return np.asarray(center) + pts


def glyph_weights(char, font_path, index=0, height=0.8, center=(0.5, 0.5), bolden=0, width=None):
    big = 4 * R
    img = Image.new("L", (big, big), 0)
    font = ImageFont.truetype(font_path, size=int(big * 0.7), index=index)
    ImageDraw.Draw(img).text((big // 2, big // 2), char, font=font, fill=255, anchor="mm")
    crop = img.crop(img.getbbox())
    w, h = crop.size
    s = height * R / h if width is None else min(height * R / h, width * R / w)
    crop = crop.resize((max(1, round(w * s)), max(1, round(h * s))), Image.LANCZOS)
    out = Image.new("L", (R, R), 0)
    out.paste(crop, (round(center[0] * R - crop.size[0] / 2), round(center[1] * R - crop.size[1] / 2)))
    a = np.asarray(out, dtype=np.float64) / 255.0
    if bolden:
        a = np.maximum(a, binary_dilation(a > 0.5, iterations=bolden).astype(float))
    return a


def formula_weights(tex=FORMULA, width=0.92, height=0.86, bolden=2, dpi=1600):
    """Typeset a formula with XeLaTeX and fit it, centred, in the unit square."""
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "f.tex").write_text(TEX_TEMPLATE % tex)
        subprocess.run(["xelatex", "-interaction=nonstopmode", "-halt-on-error", "f.tex"],
                       cwd=d, check=True, capture_output=True)
        subprocess.run(["pdftoppm", "-r", str(dpi), "-gray", "-png", "-singlefile", "f.pdf", "f"],
                       cwd=d, check=True)
        a = 1 - np.asarray(Image.open(Path(d) / "f.png").convert("L"), dtype=np.float64) / 255
    ys, xs = np.nonzero(a > 0.05)
    a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h, w = a.shape
    s = min(width * R / w, height * R / h)
    img = Image.fromarray(np.round(a * 255).astype(np.uint8))
    img = img.resize((max(1, round(w * s)), max(1, round(h * s))), Image.LANCZOS)
    out = Image.new("L", (R, R), 0)
    out.paste(img, ((R - img.size[0]) // 2, (R - img.size[1]) // 2))
    a = np.asarray(out, dtype=np.float64) / 255.0
    if bolden:
        a = np.maximum(a, binary_dilation(a > 0.5, iterations=bolden).astype(float))
    return a


class Sketch:
    """Supersampled drawing in unit-square coordinates."""

    def __init__(self):
        self.size = R * SS
        self.img = Image.new("L", (self.size, self.size), 0)
        self.d = ImageDraw.Draw(self.img)

    def p(self, x, y):
        return (x * self.size, y * self.size)

    def poly(self, pts):
        self.d.polygon([self.p(*q) for q in pts], fill=255)

    def line(self, a, b, width):
        w = width * self.size
        self.d.line([self.p(*a), self.p(*b)], fill=255, width=max(1, round(w)))
        for q in (a, b):
            x, y = self.p(*q)
            self.d.ellipse([x - w / 2, y - w / 2, x + w / 2, y + w / 2], fill=255)

    def ring(self, c, r, width):
        x, y = self.p(*c)
        ro, ri = (r + width / 2) * self.size, (r - width / 2) * self.size
        self.d.ellipse([x - ro, y - ro, x + ro, y + ro], fill=255)
        self.d.ellipse([x - ri, y - ri, x + ri, y + ri], fill=0)

    def disc(self, c, r):
        x, y = self.p(*c)
        r = r * self.size
        self.d.ellipse([x - r, y - r, x + r, y + r], fill=255)

    def array(self):
        small = self.img.resize((R, R), Image.BOX)
        return np.asarray(small, dtype=np.float64) / 255.0


def bezier(p0, p1, p2, n=24):
    t = np.linspace(0, 1, n)[:, None]
    p0, p1, p2 = map(np.asarray, (p0, p1, p2))
    return [tuple(q) for q in (1 - t) ** 2 * p0 + 2 * (1 - t) * t * p1 + t ** 2 * p2]


def hull_outline(x0, x1, deck, keel_mid):
    """Banana-shaped catamaran hull, bow to the right."""
    xs = np.linspace(x0, x1, 60)
    u = (xs - x0) / (x1 - x0)
    top = deck - 0.035 * u ** 3                       # sheer rising toward the bow
    depth = keel_mid * np.sin(np.pi * np.clip(u * 0.97 + 0.03, 0, 1)) ** 0.8
    bottom = top + 0.012 + depth                      # rockered keel, closing at the bow
    bottom[-1] = top[-1]
    return list(zip(xs, top)) + list(zip(xs[::-1], bottom[::-1]))


def sail_polygon(tack, head, peak, clew, roach=0.035):
    """Spritsail-like quadrilateral with a convex leech, luff on the mast."""
    (tx, ty), (hx, hy), (px, py), (cx, cy) = tack, head, peak, clew
    mid = ((px + cx) / 2 - roach, (py + cy) / 2)
    leech = bezier(peak, mid, clew)
    foot = bezier(clew, ((cx + tx) / 2, max(cy, ty) + 0.012), tack, 12)
    return [tack, head, peak] + leech[1:] + foot[1:]


RAKE = np.tan(np.radians(3.0))  # mast rake, 3 degrees aft


def rig(sk, foot, top_y, tack_y, peak_dx, peak_dy, clew, mast_w, roach):
    """Mast raked aft from `foot` up to `top_y`, with a quadrilateral sail on its luff."""
    fx, fy = foot
    at = lambda y: (fx - RAKE * (fy - y), y)
    head, tack = at(top_y + 0.01), at(tack_y)
    sk.line(foot, at(top_y), mast_w)
    sk.poly(sail_polygon(tack, head, (head[0] - peak_dx, head[1] + peak_dy), clew, roach))


def sail_weights():
    # Catamaran with one mast per hull, seen from three quarters: bow to the right.
    near, far = Sketch(), Sketch()
    near.poly(hull_outline(0.05, 0.90, 0.80, 0.072))
    rig(near, (0.47, 0.795), 0.10, 0.75, 0.10, 0.03, (0.11, 0.71), 0.011, 0.045)
    far.poly(hull_outline(0.17, 0.97, 0.752, 0.06))
    rig(far, (0.735, 0.75), 0.125, 0.71, 0.09, 0.028, (0.40, 0.675), 0.010, 0.04)

    a_near = near.array()
    keep_out = binary_dilation(a_near > 0.35, iterations=round(0.013 * R))
    a_far = far.array()
    a_far[keep_out] = 0.0
    return np.maximum(a_near, a_far)


def bike_weights():
    s = Sketch()
    rear, front = (0.255, 0.735), (0.745, 0.735)
    wr, tw = 0.165, 0.024
    s.ring(rear, wr, tw)
    s.ring(front, wr, tw)
    s.disc(rear, 0.014)
    s.disc(front, 0.014)
    bb, seat, head_top, head_bot = (0.47, 0.755), (0.41, 0.515), (0.665, 0.505), (0.65, 0.57)
    fw = 0.019
    s.line(rear, bb, fw)            # chain stay
    s.line(rear, seat, fw)          # seat stay
    s.line(bb, seat, fw)            # seat tube
    s.line(seat, head_top, fw)      # top tube
    s.line(bb, head_bot, fw)        # down tube
    s.line(head_top, head_bot, fw)  # head tube
    s.line(head_bot, front, fw)     # fork
    s.line(head_top, (0.645, 0.445), fw)            # stem
    s.line((0.60, 0.445), (0.69, 0.435), 0.016)     # handlebar
    s.line(seat, (0.395, 0.455), fw)                # seat post
    s.line((0.335, 0.448), (0.455, 0.448), 0.026)   # saddle
    s.ring(bb, 0.032, 0.014)                        # chainring
    # tall, narrow, tapered wing on a side module: rounded leading edge forward (right)
    yb, yt = 0.405, 0.02
    tb, lb = 0.448, 0.605          # trailing / leading edge x at the root
    tt, lt = 0.478, 0.572          # ... and at the tip
    lead = bezier((lb - 0.012, yb), (lb + 0.022, (yb + yt) / 2 + 0.06), (lt - 0.004, yt + 0.035), 30)
    tip = bezier((lt - 0.004, yt + 0.035), (lt - 0.02, yt - 0.012), (tt, yt + 0.006), 12)
    wing = [(tb, yb)] + lead + tip[1:] + [(tt, yt + 0.006)]
    s.poly(wing)
    s.line((0.525, yb - 0.01), (0.525, 0.515), 0.013)  # mast stub down to the top tube
    return s.array()


def spiral_weights(k=0.16, turns=3.0, w_out=0.045, w_in=0.007, box=0.84):
    """Logarithmic spiral r = r0 exp(k theta), the spira mirabilis, its stroke thinning
    toward the pole; scaled and centred so that its outline fills `box` of the square."""
    th = np.linspace(-turns * 2 * np.pi, 0.0, 8000)
    r = np.exp(k * th)
    w = w_in + (w_out - w_in) * (r - r.min()) / (r.max() - r.min())   # in units of the outer radius
    x, y = r * np.cos(th), -r * np.sin(th)
    x0, x1 = (x - w / 2).min(), (x + w / 2).max()
    y0, y1 = (y - w / 2).min(), (y + w / 2).max()
    s = box / max(x1 - x0, y1 - y0)
    cx, cy = 0.5 - s * (x0 + x1) / 2, 0.5 - s * (y0 + y1) / 2
    sk = Sketch()
    for xi, yi, wi in zip(x, y, w):
        sk.disc((cx + s * xi, cy + s * yi), s * wi / 2)
    return sk.array()


def play_weights(h=0.72, w=0.64, x0=0.215, corner=0.045):
    """A play triangle pointing right, its corners rounded, set between its centroid
    and its bounding box so that it looks centred."""
    a, b, c = np.array([x0, 0.5 - h / 2]), np.array([x0, 0.5 + h / 2]), np.array([x0 + w, 0.5])
    side = np.hypot(w, h / 2)
    rho = (w * h / 2) / ((h + 2 * side) / 2)          # inradius
    inc = np.array([x0 + rho, 0.5])                    # incentre, on the axis
    k = (rho - corner) / rho                           # shrink, then add back a disc of radius `corner`
    pa, pb, pc = (inc + k * (q - inc) for q in (a, b, c))
    sk = Sketch()
    sk.poly([tuple(pa), tuple(pb), tuple(pc)])
    for u, v in ((pa, pb), (pb, pc), (pc, pa)):
        sk.line(tuple(u), tuple(v), 2 * corner)
    return sk.array()


def shape_weights():
    return {
        "gauss": None,
        "math": formula_weights(),
        "sail": sail_weights(),
        "bike": bike_weights(),
        "tao": glyph_weights("道", FONT_CJK, index=FONT_CJK_SC, height=0.78),
        "thoughts": spiral_weights(),
        "videos": play_weights(),
        "integral": glyph_weights("∫", FONT_MATH, height=0.86, bolden=round(0.006 * R)),
    }


# ----------------------------------------------------------------------- stippling

def stipple(weights, n=N, iters=45):
    ys, xs = np.nonzero(weights > 0.02)
    w = weights[ys, xs]
    px = np.column_stack([(xs + 0.5) / R, (ys + 0.5) / R])
    idx = rng.choice(len(px), size=n, replace=False, p=w / w.sum())
    pts = px[idx] + rng.normal(scale=0.3 / R, size=(n, 2))
    for _ in range(iters):
        _, lab = cKDTree(pts).query(px, k=1)
        sw = np.bincount(lab, weights=w, minlength=n)
        cx = np.bincount(lab, weights=w * px[:, 0], minlength=n)
        cy = np.bincount(lab, weights=w * px[:, 1], minlength=n)
        ok = sw > 0
        pts[ok, 0] = cx[ok] / sw[ok]
        pts[ok, 1] = cy[ok] / sw[ok]
    return pts


def ot_assignment(a, b):
    cost = ((a[:, None, :] - b[None, :, :]) ** 2).sum(-1)
    rows, cols = linear_sum_assignment(cost)
    perm = np.empty(len(a), dtype=np.int64)
    perm[rows] = cols
    return perm, cost[rows, cols].mean()


def b64_u16(values):
    return base64.b64encode(np.asarray(values, dtype="<u2").tobytes()).decode("ascii")


# ------------------------------------------------------------------------- preview

def render(points, size=460, r=1.6, ink=(20, 33, 43), paper=(241, 244, 245)):
    img = Image.new("RGB", (size * 2, size * 2), paper)
    d = ImageDraw.Draw(img)
    for x, y in points * size * 2:
        d.ellipse([x - 2 * r, y - 2 * r, x + 2 * r, y + 2 * r], fill=ink)
    return img.resize((size, size), Image.LANCZOS)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", type=Path)
    ap.add_argument("--out", type=Path, default=Path(__file__).resolve().parent.parent / "assets" / "cloud-data.js")
    args = ap.parse_args()

    t0 = time.time()
    weights = shape_weights()
    shapes = {}
    for name in ORDER + STATIC:
        area = (weights[name] > 0.5).mean() if weights[name] is not None else float("nan")
        if name == "gauss":
            shapes[name] = gaussian_stipple()
        else:
            shapes[name] = stipple(weights[name])
        nn = cKDTree(shapes[name]).query(shapes[name], k=2)[0][:, 1].mean()
        print(f"{name:6s} ink area {area:5.3f}  mean nn spacing {nn:.4f}")

    perms, w2 = {}, {}
    for i, a in enumerate(ORDER):
        for b in ORDER[i + 1:]:
            perm, cost = ot_assignment(shapes[a], shapes[b])
            perms[f"{a}>{b}"] = b64_u16(perm)
            w2[f"{a}>{b}"] = float(np.sqrt(cost))
            print(f"OT {a:5s} -> {b:5s}  W2 = {np.sqrt(cost):.4f}")

    data = {
        "n": N,
        "order": ORDER,
        "shapes": {k: b64_u16(np.round(np.clip(v, 0, 1) * 65535).reshape(-1)) for k, v in shapes.items()},
        "perms": perms,
        "w2": {k: round(v, 4) for k, v in w2.items()},
    }
    js = (
        "/* Generated by tools/make_cloud.py: point clouds (uint16, x/y interleaved) and exact\n"
        "   discrete optimal transport assignments (uint16) between them. Do not edit. */\n"
        f"window.CLOUD_DATA={json.dumps(data, separators=(',', ':'))};\n"
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(js)
    print(f"wrote {args.out} ({len(js) / 1024:.1f} KiB) in {time.time() - t0:.1f}s")

    if args.preview:
        args.preview.mkdir(parents=True, exist_ok=True)
        tiles = [render(shapes[k]) for k in ORDER + STATIC]
        for k, im in zip(ORDER + STATIC, tiles):
            im.save(args.preview / f"{k}.png")
        sheet = Image.new("RGB", (460 * len(tiles), 460), (255, 255, 255))
        for i, im in enumerate(tiles):
            sheet.paste(im, (460 * i, 0))
        sheet.save(args.preview / "sheet.png")
        # midpoints of a few geodesics
        mids = []
        for a, b in [("gauss", "math"), ("math", "sail"), ("sail", "bike")]:
            perm = np.frombuffer(base64.b64decode(perms[f"{a}>{b}"]), dtype="<u2")
            for t in (0.33, 0.66):
                mids.append(render((1 - t) * shapes[a] + t * shapes[b][perm]))
        msheet = Image.new("RGB", (460 * len(mids), 460), (255, 255, 255))
        for i, im in enumerate(mids):
            msheet.paste(im, (460 * i, 0))
        msheet.save(args.preview / "geodesics.png")
        print(f"previews in {args.preview}")


if __name__ == "__main__":
    main()
