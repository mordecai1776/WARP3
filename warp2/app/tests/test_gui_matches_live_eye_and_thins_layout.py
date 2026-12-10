"""Tests for Build 2848: GUI matches live Eye features (change-form lessons, depth, nanny-model graduation,
speech, actions, delta saves, paused steps), hides superseded web-tag rows, and provides glanceable cards."""
from __future__ import annotations

import json


def test_eye_learning_reads_matches_live_program_and_hides_superseded_web_tags(tmp_path):
    from warp2.app.parts import eye_learning_reads

    eye = tmp_path / "models" / "eye"
    eye.mkdir(parents=True)
    (eye / "door.json").write_text(json.dumps({"dehydrated": {"web": 500}, "not_dehydrated": {}}))
    (eye / "parts.json").write_text(json.dumps({"p1": {}, "p2": {}}))
    (eye / "speaking.json").write_text(json.dumps({"longest": 9, "watched": [{"words": ["hi"]}], "to_say": []}))
    (eye / "answers.json").write_text(json.dumps({"depth": {"times": 10, "did": 2}}))
    (eye / "hierarchy.json").write_text("{}")
    (eye / "hierarchy.delta.jsonl").write_text('{"key":"k1"}\n')

    sounds = tmp_path / "sound_learning" / "esc50"
    sounds.mkdir(parents=True)
    # Both legacy web tags and new change forms exist -> legacy web-tag row must be suppressed.
    (sounds / "progress_web_tags.json").write_text(json.dumps({"taught": 3}))
    (sounds / "progress_changes.json").write_text(json.dumps({"taught": 12, "held_answers": {"a": True}}))

    vis = tmp_path / "visual_learning"
    vis.mkdir(parents=True)
    (vis / "depth_progress.json").write_text(json.dumps({"taught": 5, "before_lesson": [{"off_m": 0.42}]}))

    tr = tmp_path / "training"
    tr.mkdir(parents=True)
    (tr / "eye_from_models.json").write_text(json.dumps({
        "taught": ["o1", "o2"],
        "kinds": {"code": {"taught": 15, "asked": 15, "right": 14}},
    }))

    ctrl = tmp_path / "control"
    ctrl.mkdir(parents=True)
    (ctrl / "training_focus.json").write_text(json.dumps({"paused_steps": ["learn_true_image"]}))

    said = dict(eye_learning_reads.rows(tmp_path))
    assert "Sound lessons as web tags" not in said
    assert "Sound lessons as change forms" in said
    assert "Depth lessons (picture changes)" in said and "0.42 m" in said["Depth lessons (picture changes)"]
    assert "Learning from nanny models" in said and "graduated: code" in said["Learning from nanny models"]
    assert "Speech" in said and "up to 9 words" in said["Speech"]
    assert "Eye actions" in said and "2 acted" in said["Eye actions"]
    assert "Derived snapshots" in said and "+1 delta" in said["Derived snapshots"]
    assert said["Paused training steps"] == "1 (learn_true_image)"

    card_map = {c["key"]: c for c in eye_learning_reads.cards(tmp_path)}
    assert set(card_map) == {"door", "parts", "models", "speech", "changes"}
    assert card_map["door"]["tone"] == "good"
    assert card_map["changes"]["value"] == "17"

    val, cap, tone = eye_learning_reads.home_eye_summary(tmp_path)
    assert val == "2 parts" and "93% judging" in cap and tone == "good"
