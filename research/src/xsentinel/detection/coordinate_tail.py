"""Experimental view-independent reference score for absolute TreeSHAP."""
import numpy as np


def _matrix(phi):
    x = np.asarray(phi, dtype=float)
    if x.ndim != 2 or min(x.shape) < 1 or not np.isfinite(x).all():
        raise ValueError("Expected nonempty finite attributions without bias")
    return np.abs(x)


class CoordinateTail:
    """Mean negative log benign survival for the ten largest contributions.

    Break ties by coordinate index. Include reference ties in the upper tail.
    This is a ranking statistic, not an estimated probability of compromise.
    """
    def __init__(self, reference_phi):
        self.reference = np.sort(_matrix(reference_phi), axis=0)
        self.reference.setflags(write=False)

    def score(self, phi):
        a = _matrix(phi)
        n, dim = self.reference.shape
        if a.shape[1] != dim:
            raise ValueError("Attribution dimension mismatch")
        top = np.argsort(-a, axis=1, kind="stable")[:, :10]
        result = np.empty(len(a))
        for i, cols in enumerate(top):
            exceed = (self.reference[:, cols] >= a[i, cols]).sum(axis=0)
            result[i] = -np.log((1 + exceed) / (n + 1)).mean()
        return result


def dominant_view(shares):
    """Return a unique dominant view only when attribution mass exists."""
    names = list(shares)
    if not names:
        raise ValueError("Missing view shares")
    a = np.column_stack(list(shares.values()))
    if not np.isfinite(a).all() or np.any(a < 0):
        raise ValueError("Invalid view shares")
    largest = a.max(axis=1)
    out = np.asarray(names, dtype=object)[a.argmax(axis=1)]
    out[(a == largest[:, None]).sum(axis=1) > 1] = "tie"
    out[largest == 0] = "none"
    return out
