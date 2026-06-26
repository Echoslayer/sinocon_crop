"""MUST pass/fail grader for a box crop — no ground truth needed.

Grades only the two hard requirements (see README 驗收標準):
  1. top_intact — the box's TOP must not be clipped: blue rim present at the
                  top border. The bottom may be slightly clipped (allowed), so
                  it is reported but not required.
  2. single_box — no unrelated box above/below, and not grossly clipped: the
                  crop is one box, so its aspect is ~one box. A stacked
                  neighbour ~halves it; heavy clipping pushes it out of range.

SHOULD-level quality (left/right ground, rectangularity) is NOT graded here —
use the notebook's `edge_gap` for that.
"""

import crop

# A single core box is ~2.9:1 (w:h); two stacked boxes drop to ~1.45. The good
# crops measured 2.71–3.11, the neighbour-included ones 1.76–1.82, so this band
# separates cleanly. Recalibrate if the box design changes (like crop.BLUE_LO/HI).
BOX_ASPECT = (2.4, 3.4)
RIM_MIN = 0.5          # min blue fraction in the 4%-tall top/bottom border band


def grade(crop_bgr):
    """Return a dict: pass + per-MUST flags + the measured signals + reason."""
    m = crop.blue_mask(crop_bgr)
    h, w = m.shape
    row_blue = m.mean(1) / 255
    top = float(row_blue[:max(1, int(0.04 * h))].mean())
    bot = float(row_blue[int(0.96 * h):].mean())
    aspect = w / h

    top_intact = top >= RIM_MIN                           # MUST 1: top not clipped
    single = BOX_ASPECT[0] <= aspect <= BOX_ASPECT[1]     # MUST 2: one box, not grossly clipped

    reasons = []
    if not top_intact:
        reasons.append(f"top clipped: top rim={top:.2f} (need >= {RIM_MIN})")
    if not single:
        reasons.append(f"aspect {aspect:.2f} outside {BOX_ASPECT} (extra box or heavy clip)")
    return {
        "pass": top_intact and single,
        "top_intact": top_intact,
        "single_box": single,
        "aspect": round(aspect, 2),
        "top_rim": round(top, 2),
        "bot_rim": round(bot, 2),       # reported; a slight bottom clip is allowed
        "reason": "; ".join(reasons),
    }


if __name__ == "__main__":
    import cv2, numpy as np
    good = cv2.imread("data/BH-TA-2B/out/0-4.jpg")
    assert good is not None, "run the batch crop first"
    g = grade(good)
    assert g["pass"], g
    bad = np.vstack([good, good])          # two boxes stacked -> aspect halves
    b = grade(bad)
    assert not b["pass"] and not b["single_box"], b
    print(f"grade self-check ok: good aspect {g['aspect']} pass={g['pass']}; "
          f"doubled aspect {b['aspect']} pass={b['pass']}")
