#!/bin/bash
# Is the in-between really noise? (hips/eval_between.py). Needs the gallery clouds in /content/scenes/<scene>/
# (upload web/scenes/<scene>/scene.{json,ply}); the two study clouds are retrained here (seed 0, as in exp_studies.sh).
cd /content/hips
for s in tv_jatte_sunrise tv_kiss_scream tv_venus_watch; do
  python -m hips.eval_between --scene /content/scenes/$s --out /content/out/between/$s
done
# Trio, plus renders walking from the Pearl Earring's spot (above) toward the Wave's (front)
python -m hips.eval_between --scene /content/scenes/mv3_art --out /content/out/between/mv3_art --strip_path 2 0 \
  --strip 0 10 20 30 40
W=targets/art_great_wave.png; S=targets/art_starry_night.png
# Study baseline (SH 1, 90 deg) again, now keeping its contact sheet: the SH-1 twin of the SH-0 sheet (Fig 7).
python -m hips.multi_view --targets $W $S --views 0,0 90,0 --out /content/out/study/sh_1 --n 500000 --steps 1000
python -m hips.eval_between --scene /content/out/study/sh_1 --out /content/out/between/study_sh_1
# Spots 15 deg apart (Fig 9) again, with a PLY, to render and score the views between the two spots.
python -m hips.multi_view --targets $W $S --views 0,0 15,0 --out /content/out/study/sep_15 --n 500000 --steps 1000
python -m hips.eval_between --scene /content/out/study/sep_15 --out /content/out/between/study_sep_15 --step 0.5 \
  --strip 0 5 7.5 10 15 20 45
echo ALL_DONE
