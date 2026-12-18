# WARP3/warp2/progress/tests/test_the_health_card_counts_vault_lookups_remade.py
# Pathway   : WARP3 / progress / vault look-ups set aside and made again.
# Used by   : pytest; CHECK_FIXES.bat.
# Uses      : progress/health.py, progress/vault_remakes.py, app/parts/health_card.py.
# Description: the health card counts vault look-ups found broken and made again; zero reads as zero,
#   and only a missing vault reads as not measured (BUILD_LOG 3002).
# User intention: a thing that can go wrong with no sign is counted on a face Andrew reads.
import os


# Intention: the health record as read, with free RAM and commit held steady so only the vault line varies.
def _health(tmp_path, monkeypatch):
    from warp2.progress.health import Health
    from warp2.work import memory_gate
    monkeypatch.setattr(memory_gate, "free_physical_bytes", lambda: 6000 * 2**20)
    monkeypatch.setattr(memory_gate, "free_commit_bytes", lambda: 900 * 2**20)
    return Health(tmp_path, clock=lambda: 100).read()


# Intention: checks that: no vault reads as not measured.
def test_no_vault_reads_as_not_measured(tmp_path, monkeypatch):
    from warp2.progress.vault_remakes import remakes_words
    health = _health(tmp_path, monkeypatch)
    assert health["vault_remakes"] is None
    assert remakes_words(health["vault_remakes"]) == "not measured"


# Intention: checks that: a whole vault reads zero not a missing line.
def test_a_whole_vault_reads_zero_not_a_missing_line(tmp_path, monkeypatch):
    from warp2.progress.vault_remakes import remakes_words
    (tmp_path / "vault" / "mined").mkdir(parents=True)
    health = _health(tmp_path, monkeypatch)
    assert health["vault_remakes"] == {"count": 0, "last": ""}
    assert remakes_words(health["vault_remakes"]) == "0"


# Intention: checks that: each set aside lookup is counted with the last time.
def test_each_set_aside_lookup_is_counted_with_the_last_time(tmp_path, monkeypatch):
    from warp2.progress.vault_remakes import remakes_words
    from warp2.vault.mined import small
    broken = tmp_path / "vault" / "mined" / "broken"
    broken.mkdir(parents=True)
    for name in ("look-207943.bin.20261216-060500", "blocks-207943.bin.20261216-060500",
                 "look-000012.bin.20261217-010000"):
        (broken / name).write_bytes(b"x")
    os.utime(broken / "look-000012.bin.20261217-010000", (1797500000, 1797500000))
    health = _health(tmp_path, monkeypatch)
    assert health["vault_remakes"]["count"] == 2
    assert small.BROKEN == "broken" and small.LOOK.startswith("look-")
    line = remakes_words(health["vault_remakes"])
    assert line.startswith("2 · last ")


# Intention: checks that: the card carries the line.
def test_the_card_carries_the_line(tmp_path, monkeypatch):
    import pytest
    pytest.importorskip("PySide6")
    from warp2.app.parts.health_card import health_lines
    (tmp_path / "vault" / "mined").mkdir(parents=True)
    assert dict(health_lines(_health(tmp_path, monkeypatch), {}))["Vault look-ups remade"] == "0"
