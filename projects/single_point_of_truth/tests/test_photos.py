"""THE PHOTOGRAPHS ARE A LOOK, AND THE CODE HAS TO KEEP THEM THAT WAY.

Real images are the most persuasive thing that can appear in this window and
the only thing in it with no ground truth. A photograph has no target mask, so
there is no AUC, no excess and no p-value — and this project has three times
been misled by a number that looked like evidence. A picture is worse.

So these tests pin two things: the view produces NO score that could leak into
a result, and it is stable enough across rungs that a change in it is the model
changing rather than the picture.
"""
import numpy as np
import pytest

from spot import photos


def _fake_photo(tmp_path, name="a.png", size=(90, 70)):
    from PIL import Image
    rng = np.random.default_rng(abs(hash(name)) % 2**31)
    a = (rng.random((size[1], size[0], 3)) * 255).astype("uint8")
    p = tmp_path / name
    Image.fromarray(a).save(p)
    return p


def test_no_photos_folder_is_not_an_error(monkeypatch, tmp_path):
    """A missing folder means an empty tab, never a stopped run."""
    monkeypatch.setattr(photos, "PHOTO_DIR", tmp_path / "nope")
    assert photos.available() == []
    got = photos.look_with_control(None, None)
    assert got["photos"] == []


def test_the_order_is_fixed(monkeypatch, tmp_path):
    """The same picture must sit in the same place at every rung, or watching
    it across depth is impossible."""
    for n in ("c.png", "a.png", "b.png"):
        _fake_photo(tmp_path, n)
    monkeypatch.setattr(photos, "PHOTO_DIR", tmp_path)
    assert [p.name for p in photos.available()] == ["a.png", "b.png", "c.png"]


def test_only_image_files_are_picked_up(monkeypatch, tmp_path):
    _fake_photo(tmp_path, "a.png")
    (tmp_path / "notes.txt").write_text("not an image")
    (tmp_path / "model.pt").write_bytes(b"\x00")
    monkeypatch.setattr(photos, "PHOTO_DIR", tmp_path)
    assert [p.name for p in photos.available()] == ["a.png"]


def test_a_photo_is_shown_at_the_training_canvas_scale(tmp_path):
    """The long side is the training canvas, so a 2-4 px stroke in a photo is
    2-4 px to the filters — the scale they were tuned on."""
    p = _fake_photo(tmp_path, "wide.png", size=(800, 400))
    x, im = photos.load(p)
    assert max(im.size) == photos.WORK_PX
    assert x.shape[0] == 1 and x.shape[1] == 3
    assert -1.0 <= float(x.min()) and float(x.max()) <= 1.0


def test_the_map_thumbnail_is_strided_not_interpolated():
    """Interpolation invents values the model never produced, and on a
    per-pixel map those are precisely what is being looked at."""
    m = np.arange(256 * 256, dtype=np.float64).reshape(256, 256) / (256 * 256)
    t = np.asarray(photos._thumb_map(m, px=64))
    assert t.shape[0] <= 256 and t.shape[1] <= 256
    # every value in the thumbnail is a value that was in the map
    assert set(np.round(t.ravel(), 4)).issubset(set(np.round(m.ravel(), 4)))


def test_the_view_carries_no_score(monkeypatch, tmp_path):
    """THE LOAD-BEARING TEST. Nothing from this tab may be mistakable for a
    result: no AUC, no excess, no p-value, no grade, no reform."""
    torch = pytest.importorskip("torch")
    from spot import model as M
    from spot.config import SpotConfig
    _fake_photo(tmp_path, "a.png")
    monkeypatch.setattr(photos, "PHOTO_DIR", tmp_path)
    cfg = SpotConfig(n_nodes=1, image_size=16, aug_context_canvas_multiplier=3)
    net = M.build(cfg)
    got = photos.look_with_control(net, M.build(cfg))
    assert got["photos"], "no panel produced"
    banned = ("auc", "excess", "grade", "reform", "p_value", "sigma",
              "significant", "score")
    def walk(o, path=""):
        if isinstance(o, dict):
            for k, v in o.items():
                assert not any(b in str(k).lower() for b in banned), \
                    f"a scored-looking key reached the photo view: {path}{k}"
                walk(v, path + str(k) + ".")
    walk(got)


def test_the_untrained_control_is_carried_beside_the_trained_map(monkeypatch,
                                                                tmp_path):
    """A fresh network is not blank. Without its map beside the trained one a
    striking picture proves nothing."""
    pytest.importorskip("torch")
    from spot import model as M
    from spot.config import SpotConfig
    _fake_photo(tmp_path, "a.png")
    monkeypatch.setattr(photos, "PHOTO_DIR", tmp_path)
    cfg = SpotConfig(n_nodes=1, image_size=16, aug_context_canvas_multiplier=3)
    got = photos.look_with_control(M.build(cfg), M.build(cfg))
    shot = got["photos"][0]
    assert "untrained_map" in shot and "untrained_stats" in shot


def test_the_run_writes_the_view_into_viz(monkeypatch, tmp_path):
    """It has to be IN the program — computed by the run at every measured
    rung, not by a script somebody remembers to launch."""
    import pathlib
    src = (pathlib.Path(__file__).resolve().parent.parent
           / "spot" / "train.py").read_text(encoding="utf-8")
    assert "photo_mod.look_with_control" in src
    assert '"photo_view": photo_view' in src
    gui = (pathlib.Path(__file__).resolve().parent.parent
           / "spot" / "gui.py").read_text(encoding="utf-8")
    assert '"PHOTOS"' in gui and "def draw_photos" in gui


def test_a_missing_pillow_is_named_not_silent(monkeypatch, tmp_path):
    """Pillow is the only dependency this project has beyond torch and numpy,
    and it arrived with this file. Without a named check its absence is SILENT:
    every image raises inside `look`, gets skipped, and the tab reads "no
    images yet" while five photographs sit in the folder. Someone would
    conclude the feature is broken rather than that one package is missing.
    """
    import builtins
    _fake_photo(tmp_path, "a.png")
    monkeypatch.setattr(photos, "PHOTO_DIR", tmp_path)
    real_import = builtins.__import__

    def no_pil(name, *a, **k):
        if name.startswith("PIL"):
            raise ImportError("No module named 'PIL'")
        return real_import(name, *a, **k)

    monkeypatch.setattr(builtins, "__import__", no_pil)
    ok, why = photos.readable()
    assert not ok
    assert "pip install pillow" in why
    got = photos.look_with_control(None, None)
    assert got["photos"] == []
    assert "pip install pillow" in got["note"]
    # and it still says WHICH images are waiting, so the folder is not doubted
    assert got["found"] == ["a.png"]


def test_pillow_present_reports_readable():
    pytest.importorskip("PIL")
    ok, why = photos.readable()
    assert ok and why == ""


def test_the_empty_note_distinguishes_no_images_from_unreadable(monkeypatch,
                                                                tmp_path):
    monkeypatch.setattr(photos, "PHOTO_DIR", tmp_path)   # genuinely empty
    got = photos.look_with_control(None, None)
    assert "no images" in got["note"]
    assert "found" not in got


def test_the_run_announces_the_photos_at_startup():
    """Loud at the door, not discovered later by opening a tab."""
    import pathlib
    src = (pathlib.Path(__file__).resolve().parent.parent
           / "spot" / "deep.py").read_text(encoding="utf-8")
    assert "NOT READABLE" in src and "_photo_mod.readable()" in src
