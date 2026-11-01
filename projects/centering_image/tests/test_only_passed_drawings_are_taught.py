# WARP2/projects/centering_image/tests/test_only_passed_drawings_are_taught.py
#
# ============================================================================
#  Pathway   : WARP2/projects/centering_image/tests/test_only_passed_drawings_are_taught.py
#  Used by   : pytest (the centering_image test run).
#  Uses      : projects/centering_image/experiment.py (taught_if_passed).
#  Description:
#    A drawing goes into the training block — where any score above nought
#    is taught as "this is the subject" — only when the readers passed it.
#  User intention (Andrew, 2026-10-09): "ok lets get it done" — fix 3.5 of
#    claude/warp2_fix_plan_2026_10_09.md (check B6: a 0.2 attempt was taught).
# ============================================================================


class _Block:
    """Intention: a training block that only remembers what was added."""

    def __init__(self):
        self.added = []

    def add(self, tag, path, score, readers, sample=None):
        self.added.append(score)
        return {'score': score}


def test_a_refused_drawing_is_not_taught_and_a_passed_one_is():
    """Intention: the 0.2 drawing stays out; the passed one goes in at its own score."""
    from experiment import taught_if_passed
    block = _Block()
    assert taught_if_passed(block, {}, 'a.png', {'passed': False, 'training_score': 0.2}, [], None) is None
    taught_if_passed(block, {}, 'b.png', {'passed': True, 'training_score': 0.9}, [], None)
    assert block.added == [0.9]
