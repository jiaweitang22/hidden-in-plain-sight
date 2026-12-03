"""Is the view between the secret spots really noise? Measure it for a multi-painting cloud.

Uses the recognisability score of eval_reveal.py: masked NCC between what the cloud adds to a view
(render minus the plain background) and a painting (target minus the background). Our paintings fill the
frame, so the mask is every pixel. 1 = the painting is fully there, about 0 = scrambled.

For every pair of secret spots, the camera moves along the shortest arc between them at the secret
distance, in uniform steps of `--step` degrees, its orientation slerped so both ends are exactly the
secret cameras; every painting of the cloud is scored at every step. The six in-between views of the
contact sheets (multi_view.py, Fig 5) are scored too.

What a score means (unrelated paintings, shifted copies) is calibrated on the CPU by ncc_calibration.py.

GPU (gsplat). Usage:
  python -m hips.eval_between --scene /content/scenes/mv3_art --out /content/out/between_mv3_art
"""
from __future__ import annotations

import argparse

import itertools
import json
import math
import os

import numpy as np
import torch
from PIL import Image
from scipy.spatial.transform import Rotation, Slerp

from hips import cameras
from hips.eval_reveal import load_scene, ncc, render

# The in-between views of multi_view.py's contact sheet: (yaw, pitch) from the first spot.
SHEET_VIEWS = [(20, 0), (45, 0), (70, 0), (45, -40), (0, -45), (135, -20)]


def angle_deg(a, b, center):
    ua, ub = a[:3, 3] - center, b[:3, 3] - center
    return math.degrees(math.acos(np.clip(ua @ ub / np.linalg.norm(ua) / np.linalg.norm(ub), -1, 1)))


def arc(a, b, center, step_deg):
    """Camera poses from c2w a to c2w b (both included), uniform in angle around `center`."""
    ra, rb = a[:3, 3] - center, b[:3, 3] - center
    da, db = np.linalg.norm(ra), np.linalg.norm(rb)
    ua, ub = ra / da, rb / db
    om = math.acos(np.clip(ua @ ub, -1, 1))
    n = max(1, int(round(math.degrees(om) / step_deg)))
    sl = Slerp([0, 1], Rotation.from_matrix([a[:3, :3], b[:3, :3]]))
    out = []
    for k in range(n + 1):
        t = k / n
        u = (math.sin((1 - t) * om) * ua + math.sin(t * om) * ub) / math.sin(om)
        c = np.eye(4)
        c[:3, :3] = sl(t).as_matrix()
        c[:3, 3] = center + u * ((1 - t) * da + t * db)
        out.append(c)
    out[0], out[-1] = a.copy(), b.copy()
    return out


def load_targets(paths, res, bg):
    return [torch.tensor(np.asarray(Image.open(p).convert("RGB").resize((res, res), Image.LANCZOS), np.float32) / 255,
                         device="cuda") - bg.view(1, 1, 3) for p in paths]


def main(a):
    meta, g = load_scene(a.scene)
    center = np.array(meta["center"], np.float64)
    secrets = meta.get("secrets") or [meta["secret"]]
    fov = secrets[0]["fov_y_deg"]
    W = H = a.res
    bg = torch.tensor(meta.get("background", [0, 0, 0]), dtype=torch.float32, device="cuda")[None]
    up = tuple(meta.get("up", [0, -1, 0]))
    tg = load_targets([os.path.join(a.targets_root, p) for p in meta["params"]["targets"]], W, bg)
    mask = torch.ones(H, W, dtype=torch.bool, device="cuda")
    keys = [np.array(s["c2w"]) for s in secrets]
    labels = [s.get("label", f"Spot {k + 1}") for k, s in enumerate(secrets)]

    @torch.no_grad()
    def scores(c):
        im = render(g, c, fov, W, H, bg) - bg.view(1, 1, 3)
        return [ncc(im, t, mask) for t in tg]

    res = {"scene": os.path.basename(a.scene.rstrip("/")), "metric": "ncc(render-bg, target-bg), full frame",
           "res": W, "step_deg": a.step, "labels": labels,
           "at_spots": [scores(k) for k in keys], "paths": [], "sheet_views": []}
    for i, j in itertools.combinations(range(len(keys)), 2):
        poses = arc(keys[i], keys[j], center, a.step)
        p = {"from": i, "to": j, "total_deg": angle_deg(keys[i], keys[j], center),
             "deg": [angle_deg(keys[i], c, center) for c in poses], "ncc": [scores(c) for c in poses]}
        res["paths"].append(p)
        print(f"path {labels[i]} -> {labels[j]} ({p['total_deg']:.0f} deg) done", flush=True)
    for yaw, pitch in SHEET_VIEWS:
        c = cameras.orbit(keys[0], center, yaw, pitch_deg=pitch, up=up)
        res["sheet_views"].append({"yaw": yaw, "pitch": pitch, "deg_to_nearest_spot": min(angle_deg(c, k, center) for k in keys),
                                   "ncc": scores(c)})

    if a.strip:  # renders (and scores) at chosen angles from spot i along the path to spot j, for a figure
        i, j = a.strip_path
        poses = arc(keys[i], keys[j], center, a.step)
        degs = [angle_deg(keys[i], c, center) for c in poses]
        ims, res["strip"] = [], {"from": i, "to": j, "views": []}
        for d in a.strip:  # past the end of the path: orbit spot i around the up axis instead
            c = poses[int(np.argmin([abs(x - d) for x in degs]))] if d <= degs[-1] + 1e-6 else \
                cameras.orbit(keys[i], center, d, up=up)
            res["strip"]["views"].append({"deg": d, "ncc": scores(c)})
            with torch.no_grad():
                ims.append((render(g, c, fov, W, H, bg).cpu().numpy() * 255).astype(np.uint8))
    os.makedirs(a.out, exist_ok=True)
    json.dump(res, open(f"{a.out}/between.json", "w"), indent=1)
    if a.strip:
        Image.fromarray(np.concatenate(ims, 1)).save(f"{a.out}/strip.png")
    print("DONE", a.out, json.dumps({"at_spots": res["at_spots"], "sheet_views": res["sheet_views"]}), flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--res", type=int, default=512)
    ap.add_argument("--step", type=float, default=1.0, help="degrees between poses along a path")
    ap.add_argument("--strip", type=float, nargs="*", help="also render and score these angles (deg from spot i "
                                                           "along the path to spot j; past its end, orbit around the up axis)")
    ap.add_argument("--strip_path", type=int, nargs=2, default=[0, 1], help="spots i j (0-based) for --strip")
    ap.add_argument("--targets_root", default="/content/hips")
    main(ap.parse_args())
