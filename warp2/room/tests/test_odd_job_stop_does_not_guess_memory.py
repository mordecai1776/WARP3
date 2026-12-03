"""A stop flag alone does not say the machine was short of memory."""
from warp2.room.odd_jobs import Slot, run


def test_a_priority_stop_does_not_claim_memory_was_short(tmp_path):
    """Intention: a higher-priority job uses this same stop flag, with ample RAM."""
    class Job:
        name = "waiting_job"

        def work(self, state, stop, say):
            Slot(state).ask_stop()
            assert stop()

    said = []
    run(tmp_path, Job.name, jobs=[Job()], say=said.append)
    assert said[-1] == "odd job waiting_job: stopped - stop requested"


def test_a_job_that_finishes_without_a_stop_says_so(tmp_path):
    """Intention: an ordinary finish stays distinct from a requested stop."""
    class Job:
        name = "finished_job"

        def work(self, state, stop, say):
            assert not stop()

    said = []
    run(tmp_path, Job.name, jobs=[Job()], say=said.append)
    assert said[-1] == "odd job finished_job: nothing left to do now"
