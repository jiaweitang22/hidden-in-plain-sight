# Hidden in Plain Sight: Anamorphic Gaussian Splats

CS180/280A Fall 2026 final project by Jiawei Tang, Mohul Shukla, Rushil Saraf and Saksham Jain. Live site: https://jiaweitang22.github.io/hidden-in-plain-sight/

Famous paintings hidden inside 3D clouds of coloured specks (Gaussian splats). From almost every angle a
cloud is colourful noise. From one secret spot, the specks line up into a painting, and a single cloud can
hide two or three different paintings, each with its own secret spot.

## How it works

- **One painting (option A, `hips/option_a.py`).** For each pixel of the painting, put a tiny coloured
  Gaussian somewhere along that pixel's line of sight from the secret camera, at a random depth. From the
  secret camera the specks project exactly onto the painting; from anywhere else they scatter.
- **Several paintings in one cloud (`hips/multi_view.py`).** A speck is kept only where *every* secret camera
  sees its own painting there (a visual hull; stereo triangulation run backwards). With full-frame paintings
  this is simply the part of the ball that every camera can see. Each speck has SH degree-1 colour, so it can show a different
  colour toward each camera: four unknowns per channel, so up to four cameras (see the capacity study in the
  article). A joint gsplat fit over all views cleans up.
- **Measurements.** Reveal zone (how far you can move from the spot), recognisability along the paths between
  spots, separation between spots, capacity (1–4 paintings per cloud), colour model (SH 0/1/2) and speck budget. See `PROCESS.md` for the story,
  including what failed and why we changed direction.

## Layout

| Path | What |
| --- | --- |
| `hips/splatio.py` | Read/write the standard 3DGS PLY format (the data contract with the viewer) |
| `hips/cameras.py` | Camera conventions (OpenCV camera-to-world), look-at, orbit, intrinsics |
| `hips/option_a.py` | One painting per cloud + gsplat fit + reveal-zone evaluation |
| `hips/multi_view.py` | Several paintings per cloud: carving, SH colour, joint fit, scene export |
| `hips/eval_reveal.py` | Reveal-zone curves (NCC over the painting's pixels) and fly-in videos |
| `hips/eval_between.py` | NCC of every painting along the arcs between the spots of a multi-painting cloud, and at the contact sheets' in-between views |
| `hips/ncc_calibration.py` | CPU: what an NCC score means (unrelated paintings against each other; a painting against itself shifted) |
| `hips/figures.py` | Plots; `reveal_paintings` draws the painting reveal-zone figure (`docs/figures/reveal_zone_paintings.png`) from `results/vm_eval/eval_a3_*/reveal.json` |
| `hips/tour_video.py` | Tour video of a scene: start pose, then each secret spot in turn (used for `web/media/hero_trio.mp4`) |
| `remote/` | Running on a Colab GPU with the Colab CLI (bootstrap, helpers, experiment scripts) |
| `targets/` | Square crops of the public-domain paintings (`make_art.py`; sources in `targets/art/SOURCES.md`) |
| `web/` | Landing page (`index.html`: links to the report PDF, the code and the viewer) and the 3D viewer (`viewer.html`, three.js + Spark) |
| `docs/` | Process images, figures, and `prior_work.md` (techniques borrowed from related work) |
| `tests/` | CPU tests for cameras, the PLY format, projection and carving |
| `PROCESS.md` | Process log: what we tried, what failed, why we pivoted |

## Running

Local setup and tests:

```bash
uv venv .venv && uv pip install --python .venv/bin/python numpy pillow plyfile matplotlib scipy torch pytest
.venv/bin/python -m pytest -q tests
```

View the site locally. The scene clouds are committed (`web/scenes/*/scene.ply`, 39–58 MB each). The same
folder is published with GitHub Pages by `.github/workflows/pages.yml`, which also copies the report PDF (`report/hidden-in-plain-sight.pdf`) to the site root; copy it into `web/` yourself for the local preview.

```bash
python3 -m http.server 8123 --directory web
```

On a Colab GPU (session named `hips`). `cache/gsplat_cuda_py313_cu130_sm75.so` is a prebuilt gsplat
library for T4 GPUs; upload it to `/content/gsplat_cuda.so` to skip gsplat's ~20 min compile.

```bash
colab new -s hips --gpu T4
bash remote/push_code.sh
bash remote/launch.sh bootstrap "bash remote/bootstrap.sh"
bash remote/launch.sh gallery "bash remote/exp_gallery.sh"
bash remote/watch.sh gallery
```

Then download `/content/out/<scene>/{scene.json,scene.ply}` into `web/scenes/<scene>/` and list the scene in
`web/scenes/index.json`. `remote/exp_studies.sh` and `remote/exp_single_view.sh` reproduce the studies.
`remote/exp_between.sh` measures the views between the spots: upload `web/scenes/<scene>/scene.{json,ply}` to
`/content/scenes/<scene>/` first; outputs go to `/content/out/between/`, copied locally to `results/between/`.

Figures and tour video (the tour renders with gsplat, so it runs on the GPU):

```bash
.venv/bin/python -m hips.figures reveal_paintings results/vm_eval --out docs/figures/reveal_zone_paintings.png
.venv/bin/python -m hips.ncc_calibration --out results/between/ncc_calibration.json
.venv/bin/python -m hips.figures between results/between --chance results/between/ncc_calibration.json --out results/between/summary.json
.venv/bin/python -m hips.figures sh_rows results/study/sh_0/sheet.png results/study/sh_1/sheet.png --out web/media/sh0_sh1_between.jpg
.venv/bin/python -m hips.figures strip results/between/study_sep_15_strip.png --keep 0 2 4 5 --out web/media/separation_15_between.jpg
.venv/bin/python -m hips.figures strip results/between/mv3_art_strip.png --keep 0 1 2 3 4 --out web/media/pearl_ghost.jpg
python -m hips.tour_video --scene /content/out/mv3_art --out /content/out/tour_mv3_art
```

## Credits

Paintings are public domain, from Wikimedia Commons (see `targets/art/SOURCES.md`). Built with gsplat,
three.js, Spark and Google Colab. Coding agents were used heavily, as the course encourages; `PROCESS.md`
records the decisions.
