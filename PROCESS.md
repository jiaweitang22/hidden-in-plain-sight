# Process log

Running record of what we tried, what happened, and why we changed course. Newest entries at the bottom.
Each entry: date, what we tried, result (with image), decision.

---

## 2026-11-24 — Entry 0: first feasibility test (T4, gsplat)

**Tried.** 40k Gaussians scattered randomly in depth (2–8 units) inside the secret camera's view frustum,
then optimized (600 Adam steps, L1) so the render from the secret camera matches a smiley + "CS180 SPLAT".

**Result.** The secret view is near-perfect (L1 ≈ 0). But the off-views at 0.15 rad and 0.6 rad are *not*
scattered specks: they show a smeared yellow blob that still reads as "a smiley seen from the side".

![first test](docs/process/00_first_test_smear.png)
*Left to right: target, secret view, orbit 0.15 rad, orbit 0.6 rad.*

**Why.** Only the secret view was supervised, so the Gaussians were free to grow large and opaque;
large flat-colour regions fill a coherent cone of space, which projects to a blob from nearby views.

**Decision.** Make "what does it look like from *other* angles" the go/no-go test, not the secret view:
- cap each Gaussian's size to ~1.5 secret-view pixels at its own depth (keeps them specks);
- spread depth log-uniformly over a range much larger than the viewer's movement (3–30 units);
- only place Gaussians on "ink" pixels (targets with transparency);
- compare a flat-colour target against line art and text;
- (Illusion3D-inspired) jitter the secret camera during the fit to control the reveal-zone width.

## 2026-11-24 — Entry 1: web viewer (three.js + Spark 2.4)

**Tried.** A static viewer: fly controls, "Show me the spot" (2.5 s eased fly-to the secret pose),
a warmer/colder meter, a scene picker. Data contract: standard 3DGS PLY + `scene.json` with OpenCV
camera-to-world matrices; the viewer converts with `c2w_three = c2w_cv @ diag(1,-1,-1,1)`.

**Finding.** Browser splat renderers do not filter splats like gsplat does. Spark's default adds a
0.3 px blur *and then dims opacity to compensate*, which darkens isolated ~1 px specks by about 27%.
We switched to `preBlurAmount 0.3, blurAmount 0` (gsplat "classic" equivalent), turned off Spark's
level-of-detail (which would merge tiny specks), and stored positions at full precision. On the CPU test
scenes the secret view is crisp in the browser, and a 1M-Gaussian scene (68 MB PLY) rendered fine on a laptop.

**Decision.** Keep the classic filter so what we optimize in Python is what people see in the browser.

## 2026-11-24 — Entry 2: option A with speck-size caps (experiment A1)

**Tried.** 135k Gaussians on the eye's ink pixels, depth log-uniform in 3–30 units, each Gaussian capped
at 1.5 secret-view pixels, 1000-step fit (L1 + 0.2·D-SSIM). Variant: Illusion3D-style scheduled camera
jitter (radius ramps 0 → 0.3 units, about 3% of the viewing distance).

**Result.** Secret view SSIM 0.997. Off-views are now specks, not blobs — but the cloud reads as the
picture *extruded* into a tube, which gives the trick away from the side.
Rows (after the target): sideways steps of 0, 1, 2, 5, 10, 20% of the distance / orbits of 0, 3, 10, 25, 60, 120°.

![A1 eye](docs/process/01_a1_eye_slab.png)

Jitter widens the reveal zone a lot (SSIM to the hidden image at a 2% step: 0.74 → 0.95; at 5%: 0.62 → 0.89),
for a tiny cost at the exact spot (0.997 → 0.96):

![A1 eye, jitter](docs/process/02_a1_eye_slab_jitter.png)

| sideways step | 0% | 1% | 2% | 5% | 10% | 20% |
| --- | --- | --- | --- | --- | --- | --- |
| no jitter | 1.00 | 0.81 | 0.74 | 0.62 | 0.53 | 0.46 |
| jitter 0.3 | 0.96 | 0.96 | 0.95 | 0.89 | 0.81 | 0.72 |

**Why.** To survive camera jitter the optimizer fades out specks far from the middle depth (they have
the most parallax), so the cloud flattens toward a billboard. Jitter trades *surprise* for *discoverability*.

**Decision.** (1) Fix the extrusion: only place specks where each ray passes through a *ball* around the scene
centre, so from any other angle the cloud is a round ball of coloured dust (experiment A2).
(2) Keep jitter as the reveal-zone knob and report the tradeoff as a result, not hide it.

## 2026-11-24 — Entry 3: "ball" placement, and a better reveal metric (experiment A2)

**Tried.** Instead of a fixed depth slab, each pixel ray only gets specks where it passes through a ball
around the scene centre, hoping the side views would look like a round cloud of dust.

**Result.** Barely different from the slab. From the side it still reads as streaks of the picture:

![A2 eye](docs/process/03_a2_eye_ball.png)

**Why (the real lesson).** Orbiting around the vertical axis never changes which *row* of the picture a
speck belongs to — rows stay rows, only their horizontal order scrambles. Any cloud built along the secret
camera's rays has this property; real anamorphic street art does too (you see coloured fragments, not noise).
Text and big flat shapes keep the most row structure, so they stay partly readable from the side.

**Metric fix.** SSIM to the hidden image stayed around 0.4 even at 120° (0.38–0.40, recomputed from the saved sheets on 2026-12-03), because the matching dark
background counts as "similar". We switched to normalised cross-correlation (NCC) over the picture's region
only: 1.0 at the secret spot, near 0 when scrambled.

![reveal zone](docs/figures/reveal_zone_a2.png)

| recognisability at a sideways step of | 1% | 2% | 5% | 10% | 50% |
| --- | --- | --- | --- | --- | --- |
| eye | 0.85 | 0.70 | 0.46 | 0.31 | 0.14 |
| eye, trained with camera jitter | 1.00 | 0.99 | 0.90 | 0.72 | 0.16 |

**Decision.** Stop tuning option A's look; it is the "dust cloud" baseline and the reveal-zone study.
Move to the real scene. New idea from this: *projection painting* — recolour the garden's own Gaussians by
projecting the picture from the secret viewpoint, like Felice Varini painting across buildings. From other
angles you see painted fragments on leaves, gravel and the table. That is a training-free baseline for option B,
and the starting point for its optimization.

## 2026-11-24 — Entry 4: two pictures in one cloud (two-view anamorphosis)

**Feedback that triggered it.** "The dots just form a cylinder; it doesn't seem that impressive." Fair: in option A
every speck lies on one of the secret camera's lines of sight, so from the side you see that bundle of lines.

**Idea (from entry 3's "rows stay rows").** If the side view is structured anyway, make it show a *second picture*.
Put a speck only where camera A sees ink in picture A **and** camera B (90° around) sees ink in picture B — the
intersection of the two cones of sight (a visual hull, as in space carving / Shadow Art). It is stereo triangulation
run backwards: we choose 3D points so their two projections land where we want. Each speck gets SH degree-1 colour so
it can show A's colour toward A and B's toward B; a joint gsplat fit on both views cleans up.

**Result.** Test drawings: ink coverage 94–100%, SSIM 0.98–1.00 at both spots. With public-domain paintings
(320k specks, square crops so both pictures cover the same rows): coverage 98%, SSIM 0.93 (Great Wave) / 0.90
(Starry Night), and every in-between angle is genuinely scrambled — the "tube" is gone.
Columns: target, 0°, 10°, 25°, 45° / 65°, 80°, 90°, target B, 135°.

![wave / starry](docs/process/04_tv_wave_starry.jpg)

![CS / 180](docs/process/04_tv_cs180.jpg)

**Decision.** Two-view becomes the headline of the synthetic gallery. Option A stays as the simple baseline and the
reveal-zone study.

## 2026-11-24 — Entry 5: hiding a painting in a real garden (tried, then dropped)

**Tried.** Trained a 3DGS of the Mip-NeRF 360 *garden* (gsplat MCMC, 600k Gaussians, 20k steps; held-out
PSNR 26.7 dB) and hid *Girl with a Pearl Earring* in it, seen from a secret spot above the table.
1. *Projection painting* (recolour the Gaussians the secret camera sees on the picture's pixels): the portrait
   is blurry (the table is a few large Gaussians that can each hold one colour), and the painting's dark background
   stains the table from every view (held-out views 20.9 dB vs. the untouched garden).

   ![projection](docs/process/05_garden_projection.jpg)

2. *Painting + optimization* (keep normal views close to the original renders, ComplicitSplat-style): the secret
   view becomes near-perfect (SSIM 0.998) but normal views are still visibly changed (23.2 dB).
3. *Decals* (Felice Varini-style: new thin paint discs laid on the surfaces using the secret view's depth map and
   normals; the garden itself frozen; figure cut out of its background): the garden stays intact (30.2 dB) and the
   portrait is crisp from the spot (SSIM 0.96) — but paint discs on the table's rim show as streaks from the side.

   ![decal, secret spot](docs/process/06_garden_decal_secret.jpg)
   ![decal, side views (left: original)](docs/process/07_garden_decal_side.jpg)

**Why we dropped it.** Even when it works, a still of the secret view looks like a picture pasted onto a table:
physical paint can already do this, so there is no "how is that possible?" moment. The multi-painting clouds
(entry 4) have that moment. A view-dependent "invisible ink" version (garden untouched from every normal view) is
possible in a radiance field but would be a project of its own.

**Decision.** Focus on the multi-painting clouds and measure them properly: how close two secret spots can be
(separation), how many paintings one cloud can hold (capacity), why angle-dependent colour is needed (SH ablation),
and how many specks are needed (budget).

## 2026-11-24 — Entry 6: three paintings in one cloud

**Tried.** The same carving with three cameras: front (The Great Wave), side at 90° (The Starry Night) and from
above at 80° (Girl with a Pearl Earring). SH degree 1 has exactly three directional terms, so one speck can show a
different colour toward three roughly perpendicular directions. 600k specks.

**Result.** Coverage 99% for all three; SSIM 0.96 / 0.95 / 0.95 at the three spots; everything in between is noise.
Top row: each target and its render; bottom row: in-between views.

![three paintings](docs/process/08_three_paintings.jpg)

## 2026-11-24 — Entry 7: how far does it go? (four studies)

Baseline: The Great Wave + The Starry Night, 90° apart, 500k specks, SH degree 1, 1000 steps; change one thing at a time.

![studies](docs/figures/study_separation.png) ![](docs/figures/study_colour.png)
![](docs/figures/study_capacity.png) ![](docs/figures/study_budget.png)

| Study | Finding |
| --- | --- |
| Separation (90 → 15°) | SSIM at the spots falls only from 0.97/0.95 to 0.93/0.90. At 15° the reveal zones touch: between the spots one painting dissolves into the other. |
| Colour model (SH 0/1/2) | One colour per speck caps both at ~0.85 (0.86/0.84); SH 1 gives 0.97/0.95; SH 2 adds < 0.01. |
| Capacity (1–4 paintings) | ~0.03 SSIM per extra painting at a fixed budget (0.99 → ~0.91). No cliff at four: front and back are opposite directions, which the linear SH term separates. SH 2 helps by ~0.01. |
| Budget (100k → 1M) | 100k leaves holes (coverage 0.77, SSIM 0.62); 500k is the knee (0.96 mean, ~50 MB); 1M gains only 0.02. |

**Surprise.** We expected four paintings to break SH degree 1 ("only three directional terms"). It doesn't, because
the fourth view is the first one reversed.

## 2026-11-24 — Entry 8: rubric review and article rewrite

**Tried.** Had a separate review agent grade the article and gallery against the course rubric and the staff
guidance (positioning, creative process, iterating with agents), and cross-check every number against the result
files. Scores out of 10: positioning 5, iterating with agents 4, scholarship 6, credibility 6.

**Found.** The closest prior work (suspended-object portraits, lenticular prints, wire art) was missing or buried at
the end. Method figures still used test drawings. Several numbers had drifted from the files: a "second version" at
1500 steps that no scene file backs; coverage "0.98 to 0.995 in every scene". And the single-painting section
described the log-uniform depth slab, although every painting cloud uses `--volume ball`.

**Decisions.** Asked for by the user: delete the browser section; trim toward one clear expert voice; the hero video
left to our judgement. Proposed by the review and the agent, and accepted:
- A positioning table up front (anamorphosis → suspended objects → lenticular → Shadow Art → wire art → visual
  anagrams → this project). Article about 17% shorter overall.
- Measure the reveal zone on paintings, not drawings: single-painting clouds of *Girl with a Pearl Earring* and
  *The Great Wave*, sharp vs. jitter (`hips.figures reveal_paintings`). At a 5% sideways step, jitter takes the Pearl
  Earring from 0.77 to 0.98 NCC. It costs the Wave 0.98 → 0.89 at the spot (fine detail can't survive the wobble).
- Replace the test-drawing figures with painting ones: the Mona Lisa tube (Solo), and the 15° separation strip.
- A hero video. The user first said it wasn't needed, then left it to judgement. We kept it because motion shows
  the snap far better than stills (`hips/tour_video.py`, Trio cloud, 3.6 MB).
- A "How the idea evolved" section and an honest note on how the agents were used.
- A second review pass caught overclaims in that note (e.g. "every number checked" while two claims were still
  untraced); we rewrote it.
- Stopped the Colab T4 after copying all needed outputs locally (`results/vm_eval`, `results/tour`).
- Correction to entry 7. The explanation "front and back are opposite, so the linear term separates them for free" is
  wrong, and so was the prediction. Degree-1 colour is a + g·d: four unknowns per channel. Any four non-coplanar
  directions are exactly solvable, and the colours at the spots are exact (numpy check: residual ~1e-16). So the
  algebraic limit is four paintings, not three; the "three directional terms" count forgot the base colour. The
  measured slope (~0.02–0.03 SSIM per painting; coverage 0.999 → ~0.98) is not a colour-model limit.

## 2026-11-25 — Entry 9: second review, trims, no saved state

**Tried.** A fresh read-only review agent cold-read the article (as a non-specialist, then as a graphics engineer)
against the rubric and the result files, and listed cuts, unclear passages and inconsistencies.

**Found.** All tables still matched the data. Four equations served implementation, not the story (hull chord,
jitter schedule, sigmoid size parametrisation, second loss); the halfway-colour formula wasn't needed. The
four-painting algebra was explained twice, which spoiled the capacity study's surprise. Two study charts repeated
their tables. Illusion3D, the nearest prior work (one neural 3D object with a different picture per view, from a
diffusion prior), was credited only for jitter. The invertibility condition said "directions not coplanar"; the
right one is that the four direction tips must not lie in one plane.

**Decisions.**
- Cut those equations and charts; keep the algebra once, in the capacity study; add Illusion3D to the positioning
  table with the difference stated (our paintings are reproduced, nothing is generated). Article ~7% shorter.
- Not used: the review suggested quoting NCC curves from `results/vm_eval/eval_tv3_*` (two-painting clouds), but no
  script or log entry says how those clouds were built, so they stay out of the article.
- Gallery (user's request): no state between visits. Found paintings last only across scene links in one tab
  (sessionStorage) and a refresh forgets them; the "Hide found paintings again" button is gone.
- User's request: only laptop-size layout matters; phone layout is not a goal.
- Deck: gallery link filled; the capacity speaker note now matches the corrected explanation (entry 8).

## 2026-12-03 — Entry 10: article rewritten in a problem–method–data–insight structure

**Why.** The course asks the CS180 deliverable to explain "the problem, the methodology and data, and any unique
insights". The user asked for the article to read like a clear engineering blog post they liked (Addy Osmani's
code-review post on claude.dev): results stated up front, the problem and how success is measured before the
method, numbered method steps, insights as bold claim sentences next to their evidence, and numbered figures.

**Changed.**
- New order: intro with the results in the first paragraphs → the problem (four requirements, prior-work table) →
  a new "The data, and how we measure" section (the ten paintings, crops, why masterpieces; SSIM, coverage and
  masked NCC defined once) → step one (three numbered steps) → "The turn: rows stay rows" as its own section →
  step two (four more steps) → results → four studies, each headed by its finding → reveal zone (moved after the
  studies; it measures single-painting clouds) → what we learned → borrowed → limitations.
- Figures numbered (Fig 1–10) with captions that state the takeaway.
- Cut: the "first version" Wave + Starry Night row and its contact sheet (no result file backs its 306k / 0.98
  numbers), the budget chart (its table stays), the hull-sampling ball radius, the loss as a displayed equation.
  `web/media/wave_starry_v1.jpg` and `study_budget.png` are no longer referenced.
- Fixed: "SSIM 0.95 or better at every spot" (two Trio spots are 0.948 / 0.947) now gives the exact range, 0.947 to 0.985.
- Limitations no longer promise darker gaps or NCC curves for multi-painting clouds; both stay as limitations.
- Length: 4,412 → about 4,150 words in total (about 3,400 of them prose outside tables). The page is about as
  tall as before. No new measured numbers; every remaining number matches the result files (numbers in the old and
  new page diffed).
- A second review caught overclaims introduced by the rewrite ("every number comes from 768×768 renders"; the
  reveal-zone renders default to 512 px; "never all" for prior work; the problem section implying several
  paintings was the goal from the start) and fixed them before commit.

**Open.** The byline is empty until the team's four names are added.
- Later the same day (user's request): trimmed technical detail. Three display equations (ray, masked NCC, hull
  condition) became sentences; only parallax and the degree-1 colour model stay as equations. Cut the Pair I contact
  sheet (it repeated the Trio's), the reveal-zone table (the chart and two quoted numbers carry it), the Mip-Splatting
  detail, and the Wire Art and ComplicitSplat rows of the borrowed table. Removed the sentence pointing readers to
  PROCESS.md and the git history. About 4,000 words in total; the read-time label went from 17 to 16 minutes.
- Same day, after checking each section against the course instructions (user's request): the budget study became
  one sentence in the studies section ("500k specks is the knee"); its table is gone. Every other section maps to a
  line of the instructions and stays.

## 2026-12-03 — Entry 11: two fresh-eyes grades, credibility fixes

**Tried.** Two independent Opus reviewers, each reading the course instructions first, graded the final deliverable
cold (the second never saw the first's report). First: about 89/100, on the top-bucket line. Second, after the first
round of fixes: 84/100, upper-middle near the line. Both scored credibility (never oversell) lowest.

**Found and checked against the files.**
- The SH section overclaimed ("view-dependent colour is the whole trick", "caps near 0.85"). The SH-0 renders
  (`results/study/sh_0/sheet.png`) are close to the targets; per-column SSIM on that sheet puts about half of each
  painting's SSIM loss (1 − SSIM) in the outer tenth of its width (Wave right edge 0.47 vs about 0.97 elsewhere;
  Starry Night left edge 0.53). New Fig 7 (`web/media/sh0_edges.jpg`) is a crop of that sheet.
- "SSIM about 0.5 at 120°" was untraced. Recomputing SSIM from the saved eye sheets (`docs/process/01_*`, `03_*`)
  reproduces the logged jitter numbers exactly (0.737 → 0.953 at a 2% step) and gives 0.38–0.40 at 120°. The article
  now says about 0.4, on the eye drawing.
- The four-equation check (`a + g·d = c` for front, side, back, 80° top): det 1.97, residual 1e-16. Claim kept.
- Jitter is not free at the spot. `results/vm_eval/a3_*/scene.json` (SSIM at 768 px from `hips/option_a.py`):
  Pearl 0.966 → 0.629, Wave 0.952 → 0.543; masked NCC barely moves for the Pearl (0.996 → 0.992). "Loses nothing at
  the spot" was wrong; the text now says jitter costs sharpness.
- Jitter kept counts: 7.3% (Pearl) and 11.3% (Wave) fewer specks, with 1500 vs 1200 steps; the billboard account
  is now "we think".
- Fig 5 caption: in-between views are mostly noise, but the 20° view still shows the wave's shape and two others
  show colour patches.
- Row sharing between two cameras is approximate (rows move tens of pixels at 90°); softened to "roughly share".
- Slab came before ball (entries 2–3); the turn section no longer implies the reverse.

**Decisions.** Text-only fixes (no GPU). Added Laurentini 1994 and Kutulakos & Seitz 2000 (visual hull, space
carving) and a GS-Hider line (hidden data in 3DGS needing a decoder, vs. ours needing only a place to stand). The
timeline became two sentences. Kept as a limitation, not fixed: "noise in between" for multi-painting clouds is judged
by eye, not measured (needs a GPU run of `hips/eval_reveal.py` on `mv3_art`).

## 2026-12-03 — Entry 12: third fresh-eyes grade (live site), mechanism claims

**Tried.** A third independent Opus reviewer graded the live site: 85/100, upper-middle, just below the top bucket.
All numbers it traced (20+) matched; the deductions were mechanism and caption claims.

**Found and checked against the code.**
- No carving happens with these targets. `load_target` converts the full-frame RGB paintings to RGBA with alpha 1
  everywhere, so the "on ink" test in `multi_view.sample` passes anywhere inside the frame; the hull is just the
  part of the ball that every camera can see. "The carving does most of the work" (entry 11) was wrong.
- The SH-0 study's in-between row (`results/study/sh_0/sheet.png`, same six angles as Fig 5) is a two-tone block,
  cream on the Wave side and blue on the Starry Night side, split by a seam; the SH-1 Trio at those angles is mostly
  noise. So one colour per speck is nearly enough at the spots, and view-dependent colour is what hides the paintings
  in between. Fig 7 now shows both rows. (The comparison is across clouds: SH-0 pair vs SH-1 trio.)
- The "half the SSIM loss in the edge strip" figure (entry 11) was measured on the 600 px sheet and does not reconcile
  with the 768 px table; replaced by a plain description.
- Fig 9 claimed one painting dissolves into the next at 15°, but nothing is rendered between the spots; the 20° view is
  5° past the second spot. Caption now says only what the renders show.
- Prior work: CLOAK (Hull et al., CVPR 2025 workshop, arXiv 2506.00280) uses view-dependent Gaussian appearance to
  plant content visible only from some viewpoints; StealthAttack (Ke et al., ICCV 2025, arXiv 2510.02314) injects
  Gaussians for view-specific illusions. Both cited; the article no longer implies the SH-hiding idea is new.
- Nit: specks come from pixels sampled at random, not one per pixel.

**Open.** Unchanged: "noise in between" for multi-painting clouds is judged by eye (needs a GPU run). The byline names
one author while the text says "we".

## 2026-12-03 — Entry 13: measuring the views between the spots; fourth review

**Why.** Entries 11 and 12 left one gap open: the central claim, that the views between the secret spots are noise,
was judged by eye for the multi-painting clouds. The user asked for it to be measured, as a short table beside Fig 5
(not the walk-and-random-views section reverted on 2026-11-25), plus two smaller GPU checks, and a fresh review.

**Method.** `hips/eval_between.py` (new; reuses `eval_reveal.py`'s renderer and masked NCC): for every pair of spots
the camera moves along the shortest arc at the secret distance in 1° steps (0.5° for the 15° cloud), orientation
slerped so both ends are exactly the secret cameras; every painting is scored at every step and at the six in-between
views of the contact sheets. 512 px renders. `hips/ncc_calibration.py` (new, CPU) says what a score means: every pair
of different gallery paintings against each other, and each painting against itself shifted. `hips.figures between`
summarises. Runs: `remote/exp_between.sh` on a Colab T4 (session `hips`, stopped afterwards) on the four uploaded
multi-painting gallery clouds, plus two study clouds retrained with the same seed and settings (Wave + Starry Night,
500k, 1000 steps): SH 1 at 90° (SSIM 0.9668 / 0.9484, logged 0.9668 / 0.9483) and 90°→15° (0.9286 / 0.9009, logged
0.9286 / 0.9011). Outputs: `results/between/`, `results/study/sh_1/`, `results/study/sep_15_rerun/`.

**Found.**
- Calibration (`results/between/ncc_calibration.json`): two unrelated paintings score −0.17 to 0.32 against each other.
  A painting shifted 2 px still scores 0.66 to 0.96 (10 px: 0.50 to 0.88). The article's "a perfect painting shifted
  by two pixels also scores low" was wrong; NCC is forgiving of small shifts, not strict.
- Between the spots (`results/between/summary.json`): halfway between any two spots, the best score of any painting is
  0.33 (Trio), 0.15, 0.04 and 0.14 (Pairs I–III). Most paintings fall to chance (≤ 0.32) within 2° to 17° of their
  spot. Negative result: the Trio's Pearl Earring, walking from its spot (above) toward the Wave's (front), stays above
  0.5 until 19° and above chance until 43°; the renders (`results/between/mv3_art_strip.png`, 0/10/20/30/40°) show it
  plainly at 20° and as a faint ghost at 40°. Fig 5's fifth view (45° up, 35° from the Pearl spot) scores 0.35 for it,
  so its caption ("none shows a painting") was wrong. Birth of Venus also lingers (chance after 26°).
- Guess, not tested: the Pearl walk smears that view vertically, and the portrait's long vertical shapes survive a
  vertical smear (an ad-hoc check, not scripted, found the portrait tolerates a vertical shift a little better than a
  horizontal one; a hint, not a test).
- Fig 7 with matching clouds: the SH-1 twin of the SH-0 study cloud, at the same six angles, is mostly noise with no
  seam (`results/study/sh_1/sheet.png`). The earlier comparison (SH-0 pair vs SH-1 Trio) is replaced.
- Fig 9: halfway between spots 15° apart (7.5°) both paintings show as a double exposure, each scoring about 0.3
  (Wave 0.31, Starry Night 0.33); 20° round (5° past the second spot) the Starry Night scores 0.46.
- Code checks for mechanism claims: fitted colours are not "a blend of the targets". An ad-hoc read of the Trio PLY (not
  scripted) found many specks with a channel above 1 even from the spots (overlapping specks composite back to the
  painting), so the blend wording (step 6, limitations) was dropped, and no number replaces it. The fit loss is L1 + 0.2·(1 − SSIM),
  close to but not the standard 3DGS weighting. For an orbit, epipolar lines fan out away from the horizon, so "depth
  can never move a pixel to another row" holds exactly only for sideways steps.
- Prior work: Illusion3D (arXiv 2412.09625) takes "text prompts or images" and optimises a neural texture on a shape
  (a cube); its camera jitter is a linear ramp over training. The table row and the "nothing is generated" contrast
  were corrected.

**Decisions.** New table under Results; Fig 5 caption names the ghost; Fig 7 now has three rows (SH 0 spots, SH 0
in-between, SH 1 in-between); Fig 9 swaps the 45° bands panel for the halfway view. The "What we borrowed" table went
(every row repeated a credit given where the technique is used); its one unique line joined the paragraph. Untested
fixes in Limitations are now marked untested. Length: 4,088 → 4,089 counted words (page.js count), still 18 min.
Also: `remote/push_code.sh` now creates `/content/{hips,logs,out}` (a fresh VM had none, so the first bootstrap launch
silently failed).

**Open.** The byline names one author while the text says "we". "Gone" is still judged by NCC, not by people.
`web/media/sh0_edges.jpg` and `separation_15.jpg` are no longer referenced.

## 2026-12-03 — Entry 14: fifth review (wording against the measurements), no new GPU runs

**Why.** The user asked for another review by the course rubric, with readability in the style of the Osmani post,
and the three GPU checks of entry 13. Those checks were already done and committed in entry 13 (commit 8501668), so
nothing was rerun. The `hips` Colab session was confirmed stopped (`colab ls`: no active sessions).

**Checked (CPU, against `results/`).** Every number in the article against `web/scenes/*/scene.json`,
`results/study/*/scene.json`, `results/between/*.json` (including `ncc_calibration.json`'s shifted-copy range) and
`results/vm_eval/` (reveal curves and the jitter SSIMs): all match. No painting climbs back above chance (0.32)
after its first fade on any path, up to the halfway point (so "fades after X°" is not hiding a rebound).

**Found (wording that went past the evidence).**
- The article treated a chance score as "gone", but two of its own figures show otherwise: Fig 5's first view shows
  the wave's smear yet scores 0.13, and Fig 9's halfway view (now Fig 10) is a visible double exposure with the Wave at 0.31 (chance) and the Starry Night at 0.33.
  The data section now says chance is not the same as invisible; both captions give the score; the limitation cites the
  0.13.
- "Most paintings vanish within a few degrees; one lingers": fades are 2° to 17° except Venus (26°) and the Pearl
  Earring (43°). Intro, Results and "What we learned" now say 2° to 17°, two linger.
- The Pearl Earring sentence conflated two views: halfway (40°, 0.33) and Fig 5's fifth view (35°, 0.35). Both are now
  named separately.
- Step 6 explained the in-between noise by "neighbouring specks come from unrelated parts of the paintings", but the
  one-colour cloud has the same placement and shows a two-tone block, not noise. Now: what we see, and "we have not
  tested why".
- Fig 7 (now Fig 8) "one colour per speck hides nothing" overstated: the degree-0 in-between views show no painting,
  they show a seam. Both rows also show the wave's 20° smear. Caption and heading now say one colour gives the trick
  away; the text says degree 1 removes the seam (judged by eye; no SH-0 between-spots score exists) and that no
  painting scores above 0.31 in the degree-1 views (`results/between/study_sh_1.json`).
- Softened untested causes: "the algebra explains why" four fit (it shows it is possible), "mostly not a colour limit",
  and the jitter blur reason ("probably").
- Readability: "cones" (never defined) replaced; "masked-NCC" (never named in the article) → "recognisability score";
  "What we borrowed" now leads with what is ours.

**Decisions.** New Fig 6 (`web/media/pearl_ghost.jpg`, from the existing `results/between/mv3_art_strip.png` via
`hips.figures strip`): the lingering Pearl Earring at 0°–40°, replacing the prose that described it. Later figures
renumbered. Cuts to pay for it: repeated scene list, the "What we learned" parentheticals (each repeats a section),
repeated SSIM definition, Fig 11 axis description, repeated credits and tools text, a repeated Mona Lisa SSIM.
Length: 4,089 → 4,014 counted words (page.js method), 18 → 17 min.

**Open.** The byline names one author while the text says "we". The "Working with coding agents" paragraph says the
team caught the four-paintings explanation by checking the equations; the log credits agent reviewers with several
catches, so the user should confirm that sentence. An SH-0 between-spots score was not run (NCC measures a painting,
not a seam, so it may not separate a two-tone block from noise).

## 2026-12-03 — Entry 15: conciseness pass (user's request)

**Why.** The user found the article too long ("nearly 20 minutes"). Plan agreed: cut prose, keep every measured
number, caveat and figure, and leave the "Working with coding agents" paragraph as it is (user's decision).

**Changed.** Sentences tightened in every section; step 2 and 3 of the method merged (steps now 1–6, the
cross-reference updated); the lenticular-print row of the prior-work table dropped; reveal-zone findings merged into
one paragraph; captions shortened. No claim was strengthened.

**Checked.** Numbers diffed between the old and new article text (every number in `p, li, h2, h3, blockquote,
figcaption, td`): none lost except step numbers and Fig 10's "20° round", which is now said as "5° past" the second
spot (same view). Preview: all images load, 14 KaTeX formulas, no errors, all anchors resolve.

**Result.** 4,014 → 3,486 counted words, 17 → 15 min. The plan's estimate (about 2,860, 12 min) was wrong: tables,
captions and credits alone are about 800 words, and they were kept. Getting to 12 min would mean cutting content
(for example the reveal-zone section or a study), which was not agreed.

## 2026-12-03 — Entry 16: cut what the rubric does not ask for (user's request)

**Why.** The user: keep what the course rubric needs (problem, method and data, insights, prior work, honest
limits), not what it does not ask for.

**Cut.** The capacity and separation study tables (Fig 9 and Fig 10 stay; the text now gives the ranges: 0.988 with
one painting to 0.88–0.93 with four at degree 1; 0.967 · 0.948 at 90° to 0.929 · 0.901 at 15°). The reveal-zone
detail on the Wave and the untested billboard guess (the trade-off and the Pearl numbers stay). The Mip-Splatting
rationale (the credit stays). The file-size limitation. A repeated "degree 2 adds less than 0.01" (in the table).

**Kept on purpose.** Prior-work table, data section, every caveat and every figure, the agents paragraph unchanged.

**Result.** 3,486 → 3,332 counted words, 15 → 14 min. Preview: images load, 14 KaTeX formulas, no errors, anchors
resolve.
- Later the same day (user's request): restored the sentence explaining why the size cap scales with depth ("a far
  speck can be physically larger … covers about one pixel"). Back to 15 min.
- Same day (user's request): byline and README now name the whole team: Jiawei Tang, Mohul Shukla, Rushil Saraf and
  Saksham Jain. This closes the open "one author vs. 'we'" item.

## 2026-12-03 — Entry 17: sixth review (cold), framing fixes

**Tried.** A fresh Opus reviewer graded the live article cold: 87/100, upper-middle on the edge of top. Every number
it traced (tables, Figs 5, 6, 10, studies, jitter) matched the result files and code; deductions were explanations
and framing.

**Fixed (text only, user's go-ahead).**
- Capacity: the four-equation argument shows one speck *can* show four colours, but does not explain the fit; every
  pixel blends many specks (even degree 0 reaches SSIM 0.86). The limit is now "we think" the whole cloud's budget.
  (The reviewer also cited the dropped Rouen/Sextet runs; not used, per the user's earlier decision.)
- Placement no longer counted as half of "what is ours": with full-frame paintings it is just the region every
  camera sees. The intro now leads with view-dependent colour and the joint fit.
- Intro hiding sentence says the score can miss a smear a person still sees. Pair I's 2° fade now notes that
  Impression, Sunrise scores only 0.85 at its own spot (`results/between/summary.json`).
- Subtitle no longer says "exactly one place and nowhere else"; study 3 heading says the paintings blend in between.
- Fig 8 alt text: only the first four in-between views show the seam.

**Not done.** The "caught it numerically" sentence stays (user's decision; the check was ad hoc, entry 11). No SH-0
between-spots run; no human recognition test. Length 3,412 counted words, 15 min.

## 2026-12-07 — Entry 18: ideas over numbers (user's request)

**Why.** The user wanted the write-up to focus "on impact and high level technical ideas more, rather than get caught
up in exact equations and numbers". Rule for the pass: demote, don't delete. Ideas stay in the prose; evidence stays
in the tables and captions.

**Changed.**
- The intro states the results in words ("nearly as sharp as the original"; most paintings dissolve within a few steps,
  two linger); the exact SSIM and fade ranges are in the results tables.
- No equations left. Parallax is explained in words (the train-window analogy), the speck size cap in words, and
  degree-1 SH as "a base colour plus a tilt": four numbers per colour channel, one requirement per camera. Study 2 keeps
  that four-unknowns argument in words, so the agents paragraph's "four-equation system" still has its referent.
  KaTeX is no longer loaded.
- Training recipes (loss weights, step counts, resolutions, the size bounds, hull sampling) left the prose; step
  counts stay in the figure captions where a study depends on them.
- Numbers moved from prose to captions: capacity (0.988 → 0.88–0.93, degree 2 adds ~0.01) to Fig 9; separation SSIMs
  (0.929 · 0.901 vs 0.967 · 0.948) to Fig 10; jitter at a 5% step and at the spot to Fig 11.
- Dropped with their claims: the NCC lower bound (−0.17), the eye drawing's SSIM 0.4 at 120°, the shifted-copy range
  (now "still scores high"), the jitter radius schedule, coverage 0.999 → 0.98 (now "a few more pixels go uncovered").
- Limitations: "fall to chance after 2° to 43°" became "some fade within a couple of degrees, one lasts over
  40°". The gallery's 1500 fitting steps were dropped (they are in each `scene.json`).
- New two-sentence close to "What we learned": rows stay rows is plain geometry, true of any picture built along
  lines of sight; a colour tilt per speck, fitted to every view at once, lets one 3D object show several full-colour
  paintings and stay mostly noise in between (shadows give silhouettes; hung objects keep one colour each).
- A review of the pass caught four overreaches before showing it: "dissolve" for a chance score, "cannot do" against
  the prior-work table, the limit being "not the colour model" (softened in entry 14), and SH left undefined. Fixed.
- Second opinion (user's request): an improvement in readability, but modest; it does not touch what earlier reviews
  took points off for, and "impact" is one paragraph near the end. Fixed from it: "sharp" for SSIM (now "a close copy",
  "a little less exact"), "about half a million specks" (Solo keeps 379k), study 2 says "four equations" again (the
  agents paragraph cites them), Fig 11 names the recognisability score.

**Kept on purpose.** Every caveat (two paintings linger, chance is not invisible, the score misses smears, one
training run per setting), all tables and figures, "What we borrowed", the agents paragraph.

**Checked.** Old and new article diffed number by number; every removed number is in a table or caption or went
with its claim. Preview: no console errors, no broken anchors or images, no raw math. Length 3,454 → about 3,500 words
(counted over p, li, h2, h3, blockquote, figcaption and td, like `page.js`), still 15 min. Committed and pushed later the same day (90c7357).
- Later the same day (user's feedback): the "·" between per-painting values was unclear and not good reporting.
  Both results tables now have one row per painting, grouped by scene (the between-spots table one row per walk,
  painting → spot, with the five Trio walks that were summarised as "3° to 16°" now listed separately: 9°, 7°, 16°, 3°, 8°). The SH table has a
  column per painting; Fig 10's caption and the budget sentence name each painting's value. Painting order checked
  against each `scene.json` (`secrets` labels, `params.targets`) and `results/between/summary.json`.
- Same feedback: "The turn: rows stay rows" was not descriptive. The heading is now "The turn: from the side, the
  painting smears into stripes"; the other two uses of the phrase say what it means.
- Same day (user's request, agreeing with the second opinion that "impact" was only half done and asking the
  advisor what to put in): the intro now says why it matters (artists have made one-viewpoint pictures for centuries
  in paint and hung objects; ours are standard 3D files anyone can walk around in a browser) and what is new against
  the prior-work table (hung objects: one or two pictures, one colour per object; Illusion3D: several full-colour
  pictures as a texture on a shape, mostly generated; ours: several existing full-colour paintings in one cloud of
  loose specks). Avoided "first", "only" and "cannot": the table's Illusion3D row already has 3D, several pictures and
  full colour, and the mechanism is credited to CLOAK and StealthAttack. The closing paragraph's repeat of the
  hung-object contrast was cut.
- To hold 15 min (the per-painting table rows had pushed it to 16): intro's placement sentence folded into the
  key-idea sentence; the "scored at every degree" sentence moved into the table caption; Fig 5's list of in-between
  angles and Fig 6's repeat of the 35° ghost cut; step 6 shortened; the budget sentence keeps coverage 0.96 but drops
  the 250k SSIMs and the 1M gain ("gains little"). 3,589 counted words (page.js method), 15 min.
- Requirements review (user's request): the closing paragraph claimed hung-object sculptures read as bands from the
  side; only our own cloud shows that. Now: the geometry holds for any picture built along lines of sight, which is
  why our single-painting cloud reads as bands. Re-checked: number diff against HEAD (every dropped number moved to a
  table or caption or went with its claim; new 3°, 7°, 8°, 9° from `results/between/summary.json`), Fig 2's slider
  and snap button, Fig 7's live-viewer load, no console errors, 15 min.
- Advisor review pass after the push (user's request): no blocking errors. Fixed three wordings: the Pair I note
  now names the recognisability score (it sat under an SSIM table); "for centuries" now attaches to paint only (hung
  objects are recent); "Two ideas carry beyond splats" became "Two ideas are worth keeping" (the colour tilt is a splat
  feature). The intro's "Earlier work gets parts of this" became "has pieces of this" (the problem section says "some
  of these"). Re-read the rendered second half; checked the live site in a browser (scene notes on their own line,
  images and live viewer load, no console errors). The brush-stroke files were moved to the Trash at the user's
  request; `results/strokes/` (ignored by git) is still on disk.
- Cold review (user's request): a fresh agent given only the course PDF and the live site graded it 86/100, top
  bucket (lower half), and marked every final-report requirement met. The user chose three consistency fixes from
  its list and to stop after them: "most fade to chance within 17°; two last much longer" (was "two linger", but four
  walks last 16° or more); the data section says the recognisability score checks the pattern of light and dark, so
  it can disagree with SSIM (Impression, Sunrise: SSIM 0.96, score 0.85); Fig 11 says the jittered Pearl Earring
  keeps a 0.99 score while its SSIM falls to 0.63 (probably blur, which the score largely forgives). Numbers checked
  against `results/vm_eval/eval_a3_pearl_earring{,_jit}/reveal.json` and `results/between/summary.json`. Cut to hold
  15 min: repeats in the 3DGS paragraph, "What we borrowed", Results and the Fig 5 caption. Gallery (user's request):
  "How it works" removed from the header; it opened the same article as "About the project".

## 2026-12-07 — Entry 19: a four-page PDF for Gradescope

**Why.** Staff on Ed: the final project artifact has no required length, "but please keep it under 4 pages".
Gradescope takes one PDF. The article prints far longer, so we made a separate short version and left the article
as is. It has to cover what the course PDF asks of a CS180 final report (the problem, methodology and data, unique
insights) and what the Gradescope assignment recommends (position the project against existing work).

**What.** `report/report.html`, printed with headless Chrome to `report/hidden-in-plain-sight.pdf` (letter, two
columns, 9 pt body). It lives outside `web/`, so a push does not publish it.
- **Structure.** Labelled sections, one for each part the course asks for: Problem, Related work (Table 1, the
  3DGS definition and "What we borrowed", moved up from the end), Data, Method (steps one and two), The turn,
  Results (Tables 2 and 3), Studies, Reveal zone, Insights and Limitations, then the agents paragraph and references.
  The sections are not numbered, because the method steps (1–6) and requirements (1–4) already are.
- **The gallery comes first (user's request).** Under the title, a boxed "Try the gallery" link, and the last line is
  "Ten paintings are hiding in five clouds. Now go find them" with the gallery link. Code and the web version of the
  write-up are secondary links. All URLs are printed in full.
- **Style.** Workshop-paper formatting (user's request; only the look, not a paper restructure): Times New Roman,
  two columns, a centred title block, run-in bold headings, rule-only tables, and a page number centred in the footer.
  Fig 1 is the article's four hero stills. Two earlier looks were dropped: a site-matching style and a plain sans
  style. Table 1 sits after the related-work text, so page 1 has no gap.
- **Text.** Most of it is lifted from the article as is.
- **Condensed or reworded:**
  - the Table 3 painting names, shortened to *Wave*, *Starry Night* and so on;
  - the *Impression, Sunrise* note, moved to the Table 3 caption as "recognisability score only 0.85 at its own
    spot (SSIM 0.96)";
  - the SH-degree table, folded into one sentence (0.86 and 0.84, against 0.97 and 0.95; degree 2 adds under 0.01;
    the article has 0.861, 0.839, 0.967, 0.948, 0.970 and 0.956);
  - the four-paintings study, which merges the Fig 9 caption into its text and keeps the "does not explain the fit"
    caveat;
  - the reveal-zone section, which folds the Fig 11 caption into the text, keeps "probably blurrier" and the 60°
    numbers, and names the single-painting cloud;
  - the Pearl Earring sentence, which now cites the 40° halfway score (0.33) in place of Fig 6;
  - "What we learned", which drops the list of surprises;
  - the "What we borrowed" clause, which says "credited where we use them";
  - Table 1's intro sentence, which became part of its caption;
  - the references and painting credits, condensed (artists listed, sources online).
- **Cut:**
  - the interactive diagram and the two-camera figure;
  - the Pearl Earring walk figure, the capacity chart, the 15° figure and the reveal-zone chart;
  - the 15° study and the "half a million specks" note;
  - the Varini and Murphy sentence (Table 1 lists them).

**Checks.**
- `pdfinfo`: 4 pages. All fonts are embedded.
- Every page was viewed as an image after the last render: figures load, no table is clipped, and no page has a gap.
- 4 clickable links to 3 addresses (the gallery is linked twice: under the title and in the last line).
- Every number in the PDF text appears in `web/index.html`, except three: 0.86 and 0.84 (the article's 0.861 and
  0.839, rounded) and the "22" in the URL.
- An advisor review caught wording that ran ahead of the evidence in an earlier draft. That has been fixed: the jitter
  paragraph, the Table 3 footnote, the four-paintings caveat and the Mip-Splatting clause.
- Cold review (user's request): a fresh agent, given only the course PDF, the two staff statements and this PDF, put it
  in the top bucket (about 90/100, ±4), with every required item met. Three fixes that keep the length (the user turned down a fourth: naming the Trio scene in Fig 1):
  - the data section now names NCC as "our recognisability score";
  - "0.988 with one painting" is marked as a study cloud, separate from the gallery's;
  - the Pearl Earring sentence names its path (toward the Wave, 40° = halfway), so it no longer reads against Fig 3's
    35° view.

  Not taken up: a human test (ruled out), proposal-only items (timing, next steps) and a new schematic figure (no
  room). Still 4 pages, every page viewed, numbers re-checked.
- Emphasis trimmed to paper conventions (user's request):
  - The pull quote ("Depth can scramble a picture's columns. It barely touches its rows.") is gone; it repeated the
    sentence before it.
  - Bold went from 35 phrases to 14: kept on run-in labels (the four requirements, "What is ours", "The paintings.",
    "The clouds.", "The measurements.", the limitation lead-ins) and the two highlighted table cells.
  - Defined terms (3D Gaussian splatting, recognisability score, motion parallax, epipolar line, visual hull,
    view-dependent colour) became italic.
  - Italic emphasis was dropped except on terms where they are defined and on painting titles; the feedback quote is
    now in roman with quotation marks.
  - Still 4 pages, every page viewed, numbers re-checked.
- The italic subtitle under the title was removed (user's request): workshop papers have none.
- Two proposal answers added (user's decision, after re-reading the staff guidance): the Gradescope assignment
  "strongly recommend[s]" a write-up that answers the proposal questions, and the earlier cold review left two out.
  - Cost ("how long will it take"): the data section says each cloud is placed once, then fitted for 1,500 gsplat
    steps on a single Colab T4. Step count from each `web/scenes/*/scene.json`. Wall-clock time was never recorded, so
    the PDF gives none.
  - Next steps: a short paragraph after Limitations with two experiments: vary the speck budget, to test the
    capacity guess in "Four paintings fit", and place specks on a surface, to test whether a lone painting's side view
    stops reading as a tube. The tube limitation no longer repeats the second experiment.
  - Still 4 pages; every page viewed; the web article is unchanged.
- Not submitted: uploading to Gradescope, assigning pages and adding teammates are the user's step (due 12/15,
  11:59 PM, no late days).
