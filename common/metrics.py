import math
import numpy as np


def wilson(hit: int, n: int, z=1.96):
    """95% range for a share. Needed because danger cases are few."""
    if n == 0:
        return (0.0, 1.0)
    p = hit / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def safe_automation(conf, correct, floor=0.95, min_n=30):
    """Lowest confidence threshold (chosen on validation) that keeps accuracy at or above floor."""
    conf, correct = np.asarray(conf, float), np.asarray(correct, float)
    best = None
    for t in np.unique(conf):
        m = conf >= t
        if m.sum() >= min_n and correct[m].mean() >= floor:
            best = float(t)
            break
    return best


def recall_threshold(prob, y, target):
    """Highest threshold that still catches `target` of danger cases on validation."""
    pos = np.sort(np.asarray(prob)[np.asarray(y, bool)])
    if len(pos) == 0:
        return 0.0
    return float(pos[int(math.floor((1 - target) * len(pos) + 1e-9))])
