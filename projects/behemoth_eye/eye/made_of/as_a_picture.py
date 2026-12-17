# WARP3/projects/behemoth_eye/eye/made_of/as_a_picture.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/made_of/as_a_picture.py
#  Used by   : warp2/work/side/change_form.py (AsChanges.lessons - every clip shown to the Eye as a picture);
#              made_of/tests/test_everything_is_shown_as_a_picture.py.
#  Uses      : numpy only. The picture it makes goes through made_of/picture_changes.py, the one door.
#  Description:
#    EVERYTHING THE EYE IS GIVEN IS A PICTURE. Any array - a sound, a volume, a video, a picture - becomes one
#    picture of bytes, and the very same array comes back from it. A value's bytes are laid out PLANE BY PLANE: every
#    value's top byte first, then every value's next byte, and so on, all in one picture as square as the data
#    allows. So the plane that carries the shape of the thing (a sound's top bytes, a wave) is smooth and whole,
#    and a noisy plane is only itself.
#    Nothing is set here: the side of the picture is the whole root of how many bytes there are, and there are as
#    many planes as a value takes bytes. A short last row is filled with zeros, and `back` cuts them off by the
#    count of values, so nothing of the data is guessed.
#    A PICTURE IS ALREADY A PICTURE and is shown as itself, untouched - laying it out as planes would scatter its
#    rows and columns, which are the very thing the Eye reads. Anything else (a sound, a volume, a video) becomes a
#    picture of planes as above.
#    Measured 2026-12-17, the first clip of each kind: a sound 470x470x2 with its bytes side by side came back
#    exactly but its form was 1.0748 of the picture - REFUSED by the door's size law, because a value's low byte is
#    near enough noise and noise does not compress. Kept plane by plane it passes, and the clip still comes back
#    byte for byte. A volume is 118x118 either way (its values are one byte each).
#  User intention (Andrew, 2026-12-17 02:32: "All the inputs for the eye should be universal"; 02:36: "Everything was
#    meant to be taken in as a picture and there is a universal systems for them"; 2026-11-10 14:28: "I have said
#    everything as a picture since the creation of the eye why have you ignored that"; muse-473: "the entire network
#    is built around pictures and everything it interfaces with should be built into a form of a picture").
# ============================================================================
"""Any array shown to the Eye as one picture, and the very same array back from it."""
from __future__ import annotations

import numpy as np


class AsAPicture:
    """One array shown as a picture of bytes, plane by plane, and read back exactly."""

    @staticmethod
    def planes(data: np.ndarray) -> np.ndarray:
        """Intention: the array's bytes, every value's top byte first, then every value's next byte, and so on. A
        value of one byte is already that, so nothing is moved."""
        deep = int(data.dtype.itemsize)
        flat = data.reshape(-1).view(np.uint8)
        if deep <= 1:
            return flat
        # Intention: a value is written low byte first on this machine, so its top byte is its last.
        laid = flat.reshape(-1, deep)
        return np.concatenate([laid[:, deep - 1 - which] for which in range(deep)])

    @staticmethod
    def already_a_picture(data: np.ndarray) -> bool:
        """Intention: whether this is a picture as it stands - rows and columns of bytes, with or without channels.
        Such a thing is shown as itself; its rows and columns are what the Eye reads."""
        if data.dtype.itemsize != 1 or data.ndim not in (len(("rows", "columns")), len(("rows", "columns", "deep"))):
            return False
        return data.ndim == len(("rows", "columns")) or int(data.shape[-1]) in (1, 3, 4)

    @classmethod
    def shown(cls, array) -> tuple:
        """Intention: the picture and what is needed to read the array back from it - the picture itself when it is
        one already, else a picture of the array's byte planes (rows, columns, 1)."""
        data = np.ascontiguousarray(np.asarray(array))
        if cls.already_a_picture(data):
            picture = data if data.ndim == len(("rows", "columns", "deep")) else data[:, :, None]
            return picture, {"dtype": str(data.dtype), "shape": [int(x) for x in data.shape],
                             "values": int(data.size), "a picture already": True}
        flat = cls.planes(data)
        side = int(np.ceil(np.sqrt(max(1, flat.size))))
        room = side * side
        if flat.size < room:
            flat = np.concatenate([flat, np.zeros(room - flat.size, dtype=np.uint8)])
        return flat[:room].reshape(side, side, 1), {"dtype": str(data.dtype),
                                                   "shape": [int(x) for x in data.shape],
                                                   "values": int(data.size)}

    @staticmethod
    def back(picture, how: dict) -> np.ndarray:
        """Intention: the very same array again - the planes put back into values, the filling cut off by count; a
        picture that went in as itself comes back in the shape it had."""
        if how.get("a picture already"):
            return np.asarray(picture, dtype=np.uint8).reshape(tuple(how["shape"]))
        kind = np.dtype(how["dtype"])
        deep = int(kind.itemsize)
        values = int(how["values"])
        flat = np.ascontiguousarray(np.asarray(picture, dtype=np.uint8)).reshape(-1)[:values * deep]
        if deep > 1:
            planes = flat.reshape(deep, values)
            out = np.empty((values, deep), dtype=np.uint8)
            for which in range(deep):
                out[:, deep - 1 - which] = planes[which]
            flat = out.reshape(-1)
        return flat.view(kind).reshape(tuple(how["shape"]))
