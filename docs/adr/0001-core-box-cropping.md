# ADR 0001 — Core-sample box cropping approach

Status: Accepted · Date: 2026-06-26

## Context

Photos show several blue plastic core-sample boxes stacked vertically (often
with the photographer's feet on the top one). We need to extract the **central**
box and rectify it to an upright rectangle, matching human-cropped ground truth.
Constraints: hug the blue rim tightly (rounded corners excepted), tolerate
broken/notched edges, and **don't overfit** to any single photo.

## Decision

Pipeline (all in `crop.py`):

1. **HSV blue mask** with *light* morphology (close+open, 5px).
2. **Central-band isolation** (`_central_band`): find row bands where both blue
   side-rails are present, pick the band straddling the image centre, then
   extend each edge over the box's own (possibly tilted) rim — capped at ~2% of
   image height.
3. **Contour nearest the image centre** within that band.
4. **Corners** = `minAreaRect` orientation, each corner **snapped to the nearest
   real point on the box outline** (`_box_corners`).
5. **`warpPerspective`** to an upright rectangle; rotate to landscape.

Evaluation (`crop_box.ipynb`): `edge_gap` registers each crop to its ground
truth with ORB features and reports 4-corner displacement as % of the GT
diagonal. On `data/BH-TA-2B/` (47 imgs): **median 0.6%, mean ~1.3%, 44/47 < 5%**.

## Alternatives rejected

- **YOLO / ML detector** — color segmentation suffices; no training data needed.
- **`minAreaRect` corners directly** — a bounding-box corner (rightmost ∧
  bottommost) lands in the background on a tilted box. Snapping to real outline
  points fixes this with no threshold.
- **4-line fit + intersection for corners** — overshot into the dirt when a
  side's mask was ragged.
- **Percentile-trimmed rotated rect** (`RIM_TRIM_PCT`) — a knob tuned to one
  image's aspect ratio; textbook overfitting. Removed.
- **Heavy morphology to fill row dividers** — bridged adjacent boxes into one
  blob (cropped the whole stack). The rim is already a closed loop, so light
  morphology is enough.
- **Side-rail band with `AND` only** — clipped the box's own tilted top rim
  (cut off the label). Hence the capped rim-extension step. `OR` instead of
  `AND`, or an uncapped extension, re-merged neighbouring boxes.

## Consequences

- One real calibration knob: `BLUE_LO/HI` (lighting). Geometry has no per-image
  thresholds.
- **Known limitation**: ~3 imgs (e.g. `116-120`, `120-124`, `124-128`) stack
  boxes so tightly there is no ground gap; the band slips one rim and includes a
  thin strip of the neighbour (~10% gap — right box, loose top edge). Fix path:
  segment tight stacks by the boxes' horizontal rim lines, not the side-rail
  gap. Not hand-tuned, to avoid overfitting.

## Follow-ups

- **Rim-line segmentation investigated** (`tight_stack_experiment.ipynb`).
  A hybrid of rim-pair (tight) + ground-gap (loose) boundaries fixes all 3
  tight-stack cases (~10% → ~1%) but regresses others (`52-56` 1.4% → 17.3%),
  so it is **not** a drop-in replacement. Decision: when implemented, use
  rim-pair boundaries to **trim** the side-rail band rather than replace it —
  keeps the loose-stack strength, adds the tight-stack fix. Deferred.
- **Downscale detection** (`crop_fast` in `crop_box.ipynb`): detect on a 1200px
  downscale, scale the quad back, warp the original. ~40× faster detection,
  <0.1% corner drift. Speed only — robustness is unchanged (the tight-stack
  failure is structural, not resolution-bound). Kept optional, not in the
  default pipeline.
