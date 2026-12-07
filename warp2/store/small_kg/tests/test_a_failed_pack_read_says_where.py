# WARP3/warp2/store/small_kg/tests/test_a_failed_pack_read_says_where.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/small_kg/tests/test_a_failed_pack_read_says_where.py
#  Used by   : CHECK_FIXES.bat, pytest.
#  Uses      : warp2/store/small_kg/pack.py.
#  Description:
#    A pack part read that fails (web receipt 129499: OSError 22 in kept())
#    must still fail with the same errno, but its message must name the pack
#    file, the part, where it starts, its length and the file's size now, so
#    the cause can be found the next time it happens (Grok 1047, Muse 3327).
#  User intention (Andrew, 2026-10-16): fix what goes wrong at its cause.
# ============================================================================
"""A failed pack read keeps its errno and says which file, part and offsets."""
from __future__ import annotations

import errno

import pytest

from warp2.equation_book.keep import keep_bytes
from warp2.store.small_kg.pack import Pack, PackWriter


class _Refusing:
    """Intention: a file handle whose read fails as the Windows one did (errno 22)."""

    def __init__(self, real) -> None:
        """Intention: wrap the real handle so seek, fileno and close still work."""
        self.real = real

    def seek(self, where, whence=0):
        """Intention: seek as the real handle does."""
        return self.real.seek(where, whence)

    def read(self, size=-1):
        """Intention: refuse every read with Invalid argument."""
        raise OSError(errno.EINVAL, "Invalid argument")

    def fileno(self):
        """Intention: the real handle's number, so the file's size can be read."""
        return self.real.fileno()

    def close(self):
        """Intention: let the real handle go."""
        self.real.close()


def _pack(tmp_path):
    """Intention: a small pack of three parts, opened for reading."""
    writer = PackWriter(tmp_path / "p.pack")
    for text in (b"one", b"two two", b"three three three"):
        writer.add_kept(keep_bytes(text))
    writer.close()
    return Pack(tmp_path / "p.pack")


def test_a_good_read_is_unchanged(tmp_path):
    """Intention: reading still gives the part back as before."""
    pack = _pack(tmp_path)
    assert pack.raw(1) == b"two two"
    pack.close()


def test_a_failed_read_keeps_its_errno(tmp_path):
    """Intention: the failure is not hidden or changed in kind."""
    pack = _pack(tmp_path)
    pack._handle = _Refusing(pack._handle)
    with pytest.raises(OSError) as caught:
        pack.kept(1)
    assert caught.value.errno == errno.EINVAL
    pack.close()


def test_a_failed_read_names_the_file_part_and_offsets(tmp_path):
    """Intention: the message says which pack, which part, where it starts, its length and the file size."""
    pack = _pack(tmp_path)
    pack._handle = _Refusing(pack._handle)
    with pytest.raises(OSError) as caught:
        pack.kept(1)
    said = str(caught.value)
    assert "p.pack" in said
    assert "part 1 of 3" in said
    assert f"starts at {int(pack.starts[1])}" in said
    assert f"length {int(pack.starts[2] - pack.starts[1])}" in said
    assert "open file size" in said
    pack.close()
