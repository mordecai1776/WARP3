# WARP3/projects/behemoth_eye/eye/made_of/tests/test_everything_is_shown_as_a_picture.py
# Pathway   : projects/behemoth_eye/eye/made_of/tests/test_everything_is_shown_as_a_picture.py
#
# Used by   : run_tests (PREFLIGHT), CHECK_FIXES.bat
# Uses      : projects/behemoth_eye/eye/made_of/as_a_picture.py, made_of/picture_changes.py (the one door)
#
# Description: holds the law that any array - whatever its kind, shape or size of value - is shown to the Eye as ONE
# picture of bytes, that the very same array comes back from it, and that the picture goes through the picture door.
#
# User intention (Andrew, 2026-12-17 02:36): "Everything was meant to be taken in as a picture and there is a
# universal systems for them". And 2026-11-10: "I have said everything as a picture since the creation of the eye".
import numpy as np

from projects.behemoth_eye.eye.made_of.as_a_picture import AsAPicture


def test_a_sound_a_volume_and_a_picture_are_all_shown_as_one_picture():
    """Intention: one way in for every kind - the picture is always rows, columns and one channel of bytes."""
    kinds = {"a sound": np.arange(-2000, 2000, dtype=np.int16),
             "a volume": (np.arange(8 * 9 * 10, dtype=np.uint8) % 7).reshape(8, 9, 10),
             "a picture": (np.arange(6 * 5 * 3, dtype=np.uint8) % 251).reshape(6, 5, 3)}
    for what, data in kinds.items():
        picture, how = AsAPicture.shown(data)
        assert picture.ndim == len(("rows", "columns", "channels")) and picture.dtype == np.uint8, what
        assert how["shape"] == list(data.shape) and how["dtype"] == str(data.dtype), what
        if what == "a picture":
            # Intention: a picture is already a picture - it is shown as itself, rows and columns untouched.
            assert picture.shape == data.shape, what
        else:
            assert picture.shape[2] == 1 and picture.shape[0] == picture.shape[1], what


def test_the_very_same_array_comes_back():
    """Intention: nothing is lost - the Eye is given a picture and the clip is still exactly recoverable."""
    for data in (np.arange(-3000, 3000, dtype=np.int16),
                 (np.arange(7 * 11, dtype=np.uint8) % 13).reshape(7, 11),
                 np.array([1, -1, 32767, -32768], dtype=np.int16),
                 np.zeros((3, 3, 3), dtype=np.uint8)):
        picture, how = AsAPicture.shown(data)
        assert np.array_equal(AsAPicture.back(picture, how), data)


def test_a_values_bytes_are_kept_in_planes_not_side_by_side():
    """Intention (measured 2026-12-17): side by side, a sound's noisy low bytes sat against its wave and the door
    refused the picture at 1.0748 of its own size. The top byte of every value comes first, as its own plane."""
    data = np.array([0x0102, 0x0304], dtype=np.int16)
    picture, _how = AsAPicture.shown(data)
    flat = picture.reshape(-1)[:data.size * data.dtype.itemsize]
    assert list(flat[:data.size]) == [0x01, 0x03]
    assert list(flat[data.size:data.size * 2]) == [0x02, 0x04]


def test_the_picture_goes_through_the_one_door():
    """Intention: what is shown is a picture to the picture form too - and the clip comes back through the door."""
    from projects.behemoth_eye.eye.made_of import picture_changes
    data = (np.arange(64 * 64, dtype=np.uint8) % 17).reshape(64, 64)
    picture, how = AsAPicture.shown(data)
    form = picture_changes.dehydrated(picture)
    assert len(form) < picture.nbytes
    again = np.asarray(picture_changes.PictureForm.read(form))
    assert np.array_equal(again, picture)
    assert np.array_equal(AsAPicture.back(again, how), data)
