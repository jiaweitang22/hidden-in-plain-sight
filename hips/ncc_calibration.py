"""What do recognisability scores mean? Calibrate the masked NCC of eval_reveal.py on the paintings alone.

No rendering (CPU). Same score as eval_reveal / eval_between: NCC of brightness (mean of R, G, B) after
subtracting the scene background, over the whole frame (the paintings fill it), at 512 px.

* unrelated: every pair of *different* gallery paintings. What a view scores by chance when it shows some
  other picture, not the one being scored.
* shifted: each painting against itself shifted sideways by 1, 2, 5, 10 and 20 px. How forgiving the score
  is of a correct picture slightly out of place.

  .venv/bin/python -m hips.ncc_calibration --out results/between/ncc_calibration.json
"""
from __future__ import annotations

import argparse
import glob
import itertools
import json
import os

import numpy as np
from PIL import Image

BG = np.array([0.04, 0.04, 0.06], np.float32)  # multi_view.py's default background
SHIFTS = [1, 2, 5, 10, 20]


def ncc(a, b):
    a = a.mean(-1).ravel()
    b = b.mean(-1).ravel()
    a = a - a.mean()
    b = b - b.mean()
    return float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-8))


def main(a):
    paths = sorted(glob.glob(os.path.join(a.targets, "art_*.png")))
    names = [os.path.basename(p)[4:-4] for p in paths]
    ims = [np.asarray(Image.open(p).convert("RGB").resize((a.res, a.res), Image.LANCZOS), np.float32) / 255 - BG
           for p in paths]
    pairs = {f"{names[x]} / {names[y]}": ncc(ims[x], ims[y]) for x, y in itertools.combinations(range(len(ims)), 2)}
    v = np.array(list(pairs.values()))
    shifted = {n: {str(k): ncc(im[:, :-k], im[:, k:]) for k in SHIFTS} for n, im in zip(names, ims)}
    res = {"res": a.res, "metric": "ncc(brightness - bg), full frame",
           "unrelated": {"pairs": pairs, "min": float(v.min()), "max": float(v.max()), "mean_abs": float(np.abs(v).mean())},
           "shifted": {"per_painting": shifted,
                       "range": {str(k): [min(s[str(k)] for s in shifted.values()), max(s[str(k)] for s in shifted.values())]
                                 for k in SHIFTS}}}
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    json.dump(res, open(a.out, "w"), indent=1)
    print(json.dumps({"unrelated": {k: res["unrelated"][k] for k in ("min", "max", "mean_abs")},
                      "shifted_range": res["shifted"]["range"]}, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--targets", default="targets")
    ap.add_argument("--res", type=int, default=512)
    ap.add_argument("--out", default="results/between/ncc_calibration.json")
    main(ap.parse_args())
