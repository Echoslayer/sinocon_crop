"""Find the central blue core-sample box and perspective-correct it to a rectangle.

The box is bright blue plastic, so HSV color segmentation finds it. Of all blue
blobs we keep the one whose center is nearest the image center (the photo may
catch the edge of neighbouring boxes — we only want the middle one).
"""

import cv2
import numpy as np

# Blue plastic in HSV. Tune these on the calibration cell in the notebook if a
# new batch of photos is shot under different light.
BLUE_LO = np.array([90, 60, 40])
BLUE_HI = np.array([130, 255, 255])


def _order_corners(pts):
    """Return 4 points as top-left, top-right, bottom-right, bottom-left."""
    pts = pts.reshape(4, 2).astype("float32")
    s = pts.sum(1)
    d = np.diff(pts, axis=1).ravel()
    return np.array([
        pts[np.argmin(s)],   # tl: smallest x+y
        pts[np.argmin(d)],   # tr: smallest y-x
        pts[np.argmax(s)],   # br: largest x+y
        pts[np.argmax(d)],   # bl: largest y-x
    ], dtype="float32")


def blue_mask(bgr):
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, BLUE_LO, BLUE_HI)
    # Light morphology only. A photo often stacks several boxes a thin gap
    # apart; heavy closing bridges them into one blob and we crop the whole
    # stack. The blue rim is already a closed loop, so a small close (seal rim
    # nicks) + open (drop speckle) is enough and keeps the boxes separate.
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, k)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, k)
    return mask


def _box_corners(c):
    """The 4 corners of the box, ordered tl, tr, br, bl.

    The top and right edges MUST NOT be clipped, so those corners use the
    box's outer extent (minAreaRect), which sits on the rim's outer edge and
    keeps the full rim incl. the rounded corner (at the cost of a little
    background there). The bottom-left may be clipped a little, so it hugs the
    real outline (nearest hull point) to avoid extra ground."""
    hull = cv2.convexHull(c).reshape(-1, 2).astype(float)
    rect = _order_corners(cv2.boxPoints(cv2.minAreaRect(c)))
    bl = hull[np.argmin(np.linalg.norm(hull - rect[3], axis=1))]
    return np.array([rect[0], rect[1], rect[2], bl], dtype="float32")


def _rim_seams(mask):
    """Row positions where two box rims abut (a tight stack with no ground gap
    between boxes). Boxes are bounded by full-width horizontal blue bars
    (rims/dividers) spaced ~one row apart; a gap much smaller than that is two
    rims touching = a box boundary. Returns those midpoint rows."""
    h, w = mask.shape
    hor = cv2.morphologyEx(mask, cv2.MORPH_OPEN,
                           cv2.getStructuringElement(cv2.MORPH_RECT, (int(w * 0.5), 1)))
    on = (hor.mean(1) / 255) > 0.45
    lines, s = [], None
    for i, v in enumerate(list(on) + [False]):
        if v and s is None:
            s = i
        elif not v and s is not None:
            lines.append((s + i) // 2); s = None
    merged = []                                   # fuse peaks within a thick rim
    for y in lines:
        if merged and y - merged[-1] < 0.02 * w:
            merged[-1] = (merged[-1] + y) // 2
        else:
            merged.append(y)
    if len(merged) < 3:
        return []
    g = np.diff(merged); med = np.median(g)
    return [(merged[i] + merged[i + 1]) // 2 for i, x in enumerate(g) if x < 0.5 * med]


def _central_band(mask):
    """A photo stacks several boxes whose blue rims can touch, so they don't
    split into separate contours. Each box has blue side-rails down its left
    and right edges; the ground gap between boxes does not.

    Detect bands where *both* rails are present (robustly separates boxes),
    pick the one straddling the image centre, then extend its edges outward
    while *either* rail is still present — that recovers a tilted top/bottom
    rim (one side leads the other) without merging into the neighbour box,
    whose gap has no rail at all."""
    h = mask.shape[0]
    xs = np.where(mask.any(0))[0]
    if len(xs) == 0:
        return 0, h
    x0, x1 = xs.min(), xs.max(); m = max(1, int(0.06 * (x1 - x0)))
    left = mask[:, x0:x0 + m].any(1)
    right = mask[:, x1 - m:x1].any(1)
    k = max(1, h // 250)                                  # light smoothing only
    both = np.convolve((left & right).astype(float), np.ones(k) / k, "same") > 0.5
    bands, s = [], None
    for i, v in enumerate(list(both) + [False]):
        if v and s is None:
            s = i
        elif not v and s is not None:
            if i - s > 0.08 * h:
                bands.append((s, i))
            s = None
    if not bands:
        return 0, h
    y0, y1 = min(bands, key=lambda b: abs((b[0] + b[1]) / 2 - h / 2))
    frac = mask.mean(1) / 255
    cap = int(0.02 * h)
    cy = h / 2
    # Tight stacks have no ground gap, so the rail band can span into a
    # neighbour box. Use abutting-rim seams bracketing the centre to bound it.
    seams = _rim_seams(mask)
    above = [t for t in seams if y0 < t < cy]
    below = [t for t in seams if cy < t < y1]

    # Bottom edge: a slight clip is acceptable. Clamp to the seam to drop the
    # box below; otherwise extend a little over a tilted bottom rim.
    if below:
        y1 = min(below)
    else:
        b = y1
        while y1 < h and frac[y1] > 0.1 and y1 - b < cap:
            y1 += 1

    # Top edge: MUST NOT be clipped. With a box abutting above, start at the
    # seam then walk up through the touching top-rim blue so the target's whole
    # top rim is kept (at worst we include the neighbour's bottom-rim strip,
    # never its cores -- blue stops there). Loose stacks just recover a tilted
    # rim, capped.
    if above:
        y0 = max(above)
        while y0 > 0 and frac[y0 - 1] > 0.5:
            y0 -= 1
    else:
        a = y0
        while y0 > 0 and frac[y0 - 1] > 0.1 and a - y0 < cap:
            y0 -= 1
    return y0, y1


def find_box_quad(bgr, min_area_frac=0.05):
    """Return the 4 ordered corners of the central box, or None if not found."""
    mask = blue_mask(bgr)
    y0, y1 = _central_band(mask)        # isolate the central box from the stack
    mask[:y0] = 0; mask[y1:] = 0
    cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    h, w = bgr.shape[:2]
    img_center = np.array([w / 2, h / 2])
    min_area = min_area_frac * w * h

    best, best_dist = None, np.inf
    for c in cnts:
        if cv2.contourArea(c) < min_area:
            continue
        M = cv2.moments(c)
        center = np.array([M["m10"] / M["m00"], M["m01"] / M["m00"]])
        dist = np.linalg.norm(center - img_center)
        if dist < best_dist:
            best, best_dist = c, dist

    if best is None:
        return None
    return _order_corners(_box_corners(best))


def crop_box(bgr, quad=None):
    """Warp the detected box to an upright rectangle. Returns the cropped image."""
    if quad is None:
        quad = find_box_quad(bgr)
    if quad is None:
        raise ValueError("no blue box found")
    tl, tr, br, bl = quad
    out_w = int(max(np.linalg.norm(tr - tl), np.linalg.norm(br - bl)))
    out_h = int(max(np.linalg.norm(bl - tl), np.linalg.norm(br - tr)))
    dst = np.array([[0, 0], [out_w - 1, 0], [out_w - 1, out_h - 1], [0, out_h - 1]],
                   dtype="float32")
    Mwarp = cv2.getPerspectiveTransform(quad, dst)
    out = cv2.warpPerspective(bgr, Mwarp, (out_w, out_h))
    # Core boxes are wider than tall; rotate if we caught it portrait.
    if out_h > out_w:
        out = cv2.rotate(out, cv2.ROTATE_90_CLOCKWISE)
    return out


def crop_fast(bgr, det_w=1200):
    """Like crop_box but detect on a downscaled copy and warp the original.
    ~40x faster detection, <0.1% corner drift — detection is scale-tolerant."""
    s = det_w / bgr.shape[1]
    small = cv2.resize(bgr, (det_w, int(bgr.shape[0] * s)))
    quad = find_box_quad(small)
    if quad is None:
        raise ValueError("no blue box found")
    return crop_box(bgr, quad / s)


if __name__ == "__main__":
    img = cv2.imread("data/sample/0-4.jpg")
    assert img is not None, "sample image missing"
    quad = find_box_quad(img)
    assert quad is not None, "failed to find the central box"
    out = crop_box(img, quad)
    # The central box should be landscape and a real chunk of the frame.
    assert out.shape[1] > out.shape[0], f"expected landscape crop, got {out.shape}"
    assert out.size > 0.1 * img.size, "crop suspiciously small"
    cv2.imwrite("data/sample/0-4_crop.jpg", out)
    print("ok:", out.shape, "-> data/sample/0-4_crop.jpg")
