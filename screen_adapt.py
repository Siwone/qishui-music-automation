# -*- coding: utf-8 -*-
"""Screen shape adaptation for Qishui automation.

All coordinates are fractions of the *content frame* (the app window on
Android, or the full display on iPhone), never absolute pixels.  The same
profile therefore works across resolutions and DPI values.
"""

# Baseline ROIs used on mainstream 19.5:9 / 20:9 phones.
# reward 的下边界给到 0.80：广告领奖弹窗在部分机型上会压到 0.7 附近，
# 原来切在 0.66 会把「领取奖励」按钮裁掉一半，导致到上限时误判「没有待领奖励」。
TOP = (0.62, 0.02, 1.00, 0.18)
REWARD = (0.08, 0.30, 0.92, 0.80)
FREE = (0.55, 0.73, 0.97, 0.90)
BOTTOM = (0.00, 0.80, 1.00, 0.99)


def _ratio(width, height):
    if width <= 0 or height <= 0:
        return 0.0
    return max(width, height) / float(min(width, height))


def classify(width, height):
    """Return a coarse screen class used to pick a ROI profile."""
    if width <= 0 or height <= 0:
        return "full"
    if width > height:
        return "landscape"
    ratio = height / float(width)
    if ratio >= 2.10:
        return "tall"
    if ratio >= 1.90:
        return "full"
    if ratio >= 1.60:
        return "classic"
    if ratio >= 1.15:
        return "tablet"
    return "square"


def profile(width, height):
    """Human readable profile for logs and the device panel."""
    mode = classify(width, height)
    ratio = _ratio(width, height)
    names = {
        "tall": "全面屏",
        "full": "常规全面屏",
        "classic": "16:9",
        "tablet": "平板/折叠屏",
        "square": "折叠屏内屏",
        "landscape": "横屏",
    }
    return {
        "mode": mode,
        "name": names.get(mode, mode),
        "aspect": round(ratio, 2),
    }


def rois(width, height):
    """Adaptive OCR regions for the current screen class."""
    mode = classify(width, height)
    if mode in ("tall", "full"):
        return {"top": TOP, "reward": REWARD, "free": FREE, "bottom": BOTTOM}
    if mode == "classic":
        return {
            "top": (0.55, 0.02, 1.00, 0.22),
            "reward": (0.08, 0.30, 0.92, 0.72),
            "free": (0.50, 0.70, 0.99, 0.95),
            "bottom": (0.00, 0.76, 1.00, 1.00),
        }
    if mode == "tablet":
        return {
            "top": (0.50, 0.02, 1.00, 0.30),
            "reward": (0.08, 0.30, 0.92, 0.72),
            "free": (0.35, 0.62, 0.99, 0.96),
            "bottom": (0.00, 0.62, 1.00, 1.00),
        }
    if mode == "square":
        return {
            "top": (0.45, 0.02, 1.00, 0.34),
            "reward": (0.06, 0.26, 0.94, 0.76),
            "free": (0.25, 0.56, 0.99, 0.97),
            "bottom": (0.00, 0.56, 1.00, 1.00),
        }
    return {
        "top": (0.50, 0.00, 1.00, 0.28),
        "reward": (0.15, 0.22, 0.85, 0.78),
        "free": (0.35, 0.62, 0.99, 0.98),
        "bottom": (0.00, 0.62, 1.00, 1.00),
    }


def _same(a, b):
    if not isinstance(a, (tuple, list)) or not isinstance(b, (tuple, list)):
        return False
    if len(a) != len(b):
        return False
    return all(abs(float(x) - float(y)) < 0.001 for x, y in zip(a, b))


def adapt_roi(roi, width, height):
    """Map one of the baseline ROIs to the current screen class.

    Unknown/custom ROIs are returned unchanged so callers can still scan
    hand-picked areas.
    """
    table = rois(width, height)
    for key, base in (("top", TOP), ("reward", REWARD),
                      ("free", FREE), ("bottom", BOTTOM)):
        if _same(roi, base):
            return table[key]
    return tuple(roi)
