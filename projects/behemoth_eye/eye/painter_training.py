"""Round validation and source balance without discarding training references."""
from __future__ import annotations

from collections import Counter, deque
import math
from pathlib import Path

import numpy as np

from . import picture_files


def image_errors(actual, wanted):
    """Pixel, pooled and edge errors for finished HWC images, in 0..1 units."""
    pixel = float(np.mean((actual - wanted) ** 2))
    edges = [float(np.mean((np.diff(actual, axis=a) - np.diff(wanted, axis=a)) ** 2))
             for a in (0, 1) if actual.shape[a] > 1]
    coarse = []
    for scale in (2, 4):
        h, w = actual.shape[0] // scale, actual.shape[1] // scale
        if h and w:
            def pool(image):
                return image[:h*scale, :w*scale].reshape(h, scale, w, scale, -1).mean((1, 3))
            coarse.append(float(np.mean((pool(actual) - pool(wanted)) ** 2)))
    return {"pixel": pixel, "edge": sum(edges) / max(1, len(edges)),
            "coarse": sum(coarse) / max(1, len(coarse))}


def validation_paths(paths, round_no=0):
    """Rotate one fifth of content groups out of this round's painter lessons.

    This is a round holdout, not a never-seen test set: older checkpoints may
    already know these pictures. Byte-identical copies stay on the same side.
    Small collections keep every lesson and report no holdout.
    """
    groups = {}
    for path in dict.fromkeys(map(str, paths)):
        # Intention (BUILD_LOG 1596c): the digest is of the picture's own bytes, asked of the small form.
        digest = picture_files.digest_of(path)
        if digest is not None:
            groups.setdefault(digest, []).append(path)
    if len(groups) < 10:
        return []
    return [path for i, digest in enumerate(sorted(groups)) if i % 5 == int(round_no) % 5
            for path in sorted(groups[digest])]


def frozen_paths(paths, known_paths=(), existing=()):
    """Choose a permanent one-tenth corpus from content never used for training.

    Existing membership is immutable.  Byte-identical aliases stay together,
    and content already present anywhere in the model's learned history cannot
    enter the corpus.  Small collections are left entirely available for
    training rather than claiming that a tiny holdout is representative.
    """
    existing = list(dict.fromkeys(map(str, existing)))
    if existing:
        return [path for path in existing if Path(path).is_file()]

    def grouped(candidates):
        groups = {}
        for path in dict.fromkeys(map(str, candidates)):
            digest = picture_files.digest_of(path)
            if digest is not None:
                groups.setdefault(digest, []).append(path)
        return groups

    known = set(grouped(known_paths))
    eligible = {digest: members for digest, members in grouped(paths).items()
                if digest not in known}
    if len(eligible) < 10:
        return []
    count = max(1, math.ceil(len(eligible) / 10))
    chosen = sorted(eligible)[:count]
    return [path for digest in chosen for path in sorted(eligible[digest])]


def balanced(items):
    """Interleave every subject/source; soften count imbalance, retaining confidence.

    Inverse-square-root count weights are bounded to avoid a tiny source
    dominating. Total learning weight and within-source confidence ratios are
    preserved. Every item is still taught, including the tail of large sources.
    """
    if not items:
        return []
    keys = [(str(i.get('subject', '')), str(i.get('source') or 'unknown')) for i in items]
    counts = Counter(keys)
    mean = len(items) / len(counts)
    factors = [min(4.0, max(0.25, math.sqrt(mean / counts[k]))) for k in keys]
    old = sum(float(i.get('rate', 1.0)) for i in items)
    new = sum(float(i.get('rate', 1.0)) * f for i, f in zip(items, factors))
    scale = old / new if new > 0 else 1.0
    groups = {}
    for item, key, factor in zip(items, keys, factors):
        groups.setdefault(key, deque()).append({**item, 'rate': float(item.get('rate', 1.0)) * factor * scale})
    result = []
    while groups:
        for key in list(groups):
            result.append(groups[key].popleft())
            if not groups[key]:
                del groups[key]
    return result
