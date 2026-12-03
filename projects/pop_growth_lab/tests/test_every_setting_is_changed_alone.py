# WARP3/projects/pop_growth_lab/tests/test_every_setting_is_changed_alone.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/tests/test_every_setting_is_changed_alone.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : pop_growth_lab/lab (settings, settings_run, path_run, modalities).
#  Description:
#    Every setting the pop network is born with is found by walking its own config - none listed by hand - and
#    each is changed alone: every one is either varied or said as left with its reason, so none is missed. A
#    network is really born from a changed config, taught and watched, and set beside the usual run.
#  User intention (Andrew, 2026-11-27 18:53): "as long as we cover all the variables".
# ============================================================================
"""No setting is missed: each is varied or its reason for being left is said."""
from __future__ import annotations

import dataclasses

import pytest

torch = pytest.importorskip("torch")

from pop_growth_lab.lab.path_run import task_named
from pop_growth_lab.lab.settings import all_settings, born_config, network_with, variants


def _count(thing) -> int:
    return sum(_count(getattr(thing, f.name)) if dataclasses.is_dataclass(getattr(thing, f.name)) else 1 for f in dataclasses.fields(thing))


def test_every_field_of_the_networks_own_config_is_found_and_none_is_missed():
    task = task_named("3_band")
    config = born_config(task)
    found = all_settings(config)
    assert len(found) == _count(config) and len(found) > 80                      # every field, walked - not a list kept by hand
    for part in ("train.learning_rate", "train.weight_decay", "graph.max_levels", "grouping.merge_threshold",
                 "signals.promote_threshold", "growth_penalty.base_cost", "automation.accept_loss_increase",
                 "factor_adaptation.learning_rate", "model.dropout"):
        assert part in found, part
    made, left = variants(config)
    varied = {name.split(":")[0] for name, _cfg in made}
    said_left = {line.split(" = ")[0] for line in left}
    assert varied | said_left == set(found)                                      # each setting is varied, or its reason is said
    assert not (varied & said_left)


def test_a_variant_changes_only_its_own_setting():
    task = task_named("3_band")
    config = born_config(task)
    before = all_settings(config)
    made, _left = variants(config)
    for name, changed in made:
        after = all_settings(changed)
        differs = [key for key in before if after[key] != before[key]]
        assert differs == [name.split(":")[0]], (name, differs)
    assert all_settings(config) == before                                        # the config it started from is untouched
    names = [name for name, _cfg in made]
    assert any("train.learning_rate" in n and "halved" in n for n in names) and any("train.learning_rate" in n and "doubled" in n for n in names)
    assert any(n.startswith("train.optimizer: adamw -> sgd") for n in names)


def test_a_network_is_born_from_a_changed_config_for_a_plain_task_and_a_concept_task():
    from pop_growth_lab.lab.modalities import ConceptRung
    from pop_growth_lab.lab.tasks import LADDER
    task = task_named("3_band")
    config = born_config(task)
    made, _left = variants(config)
    changed = next(cfg for name, cfg in made if name.startswith("train.learning_rate") and "doubled" in name)
    net = network_with(task, "t", "cpu", changed)
    assert abs(net.optimizer.param_groups[0]["lr"] - 2 * config.train.learning_rate) < 1e-12
    concept = ConceptRung(LADDER[1], pool=8)
    eyes, mine = concept.network("t", "cpu"), network_with(concept, "t", "cpu", None)
    assert type(eyes) is type(mine) and eyes.width == mine.width and eyes.classes == mine.classes == 2 and eyes.name == mine.name
    assert all_settings(eyes.config) == all_settings(mine.config)


def test_the_run_sets_each_variant_beside_the_usual_run(tmp_path):
    from pop_growth_lab.lab import settings_run
    said = []
    rows = settings_run.main(24.0, 1, "3_band", say=said.append, only=("train.learning_rate:", "signals.promote_threshold:"))
    assert [row["setting"] for row in rows][0] == "usual" and len(rows) == 5
    assert all("settings_start" in row and "settings_end" in row for row in rows if "readings" in row)
    text = "\n".join(str(line) for line in said)
    assert "Every setting changed alone" in text and "train.learning_rate" in text and "## Not varied" in text
    assert (settings_run.RESULTS.parent / "SETTINGS.md").is_file()
