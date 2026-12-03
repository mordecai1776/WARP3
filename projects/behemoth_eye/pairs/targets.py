# WARP3/projects/behemoth_eye/pairs/targets.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/pairs/targets.py
#  Used by   : pairs/pop_pair.py.
#  Uses      : torch.
#  Description:
#    What each network of a pair is taught. The normal network is taught what
#    a thing is. The inverse network is taught what it is not: every class
#    except the true one, shared equally.
#  User intention (Andrew, 2026-09-19):
#    "the negative trains on the negative examples as positive."
#    "One model is trained on said thing and the other trains on everything
#    that it sees that is not said thing."
# ============================================================================
"""Normal and inverse targets for the two networks of a pair."""
from __future__ import annotations

import torch


def normal(labels: torch.Tensor, classes: int) -> torch.Tensor:
    """Intention: all of the target on the true class."""
    return torch.nn.functional.one_hot(labels.long(), int(classes)).float()


def inverse(labels: torch.Tensor, classes: int) -> torch.Tensor:
    """All of the target on the classes it is NOT, shared equally.

    Intention: with two classes this is exactly the other one — "cat" is
    taught as "not cat". With more it is everything the example is not.
    """
    classes = int(classes)
    if classes < 2:
        raise ValueError("an inverse needs at least two classes")
    wrong = 1.0 - normal(labels, classes)
    return wrong / float(classes - 1)


def inverse_of(target: torch.Tensor) -> torch.Tensor:
    """The inverse of a spread target: what it is not, shared out.

    Intention: for a target that is already a spread (a worth between two
    bands, say), the inverse network is taught the rest of it — the same
    rule as `inverse`, which is this applied to a one-hot target.
    """
    classes = int(target.size(1))
    if classes < 2:
        raise ValueError("an inverse needs at least two classes")
    return (1.0 - target) / float(classes - 1)


def soft_loss(logits: torch.Tensor, target: torch.Tensor,
              weights: torch.Tensor | None = None) -> torch.Tensor:
    """Cross-entropy against a spread target, so one loss serves both networks.

    Intention: `weights` says how much each example counts. They are scaled
    to average one, so weighting changes WHICH examples pull, never how hard
    the batch pulls in total.
    """
    each = -(target * torch.log_softmax(logits, dim=1)).sum(dim=1)
    if weights is None:
        return each.mean()
    weights = weights.to(each.device).float().clamp(min=0.0)
    total = weights.sum()
    if total <= 0:
        return each.mean()
    return (each * weights * (len(weights) / total)).mean()
