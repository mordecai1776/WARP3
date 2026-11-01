# WARP2/projects/behemoth_eye/eye/heads/camera_record.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/heads/camera_record.py
#  Used by   : heads/readers.py (PictureReader.read); heads/tests.
#  Uses      : Pillow (EXIF, JPEG quantisation tables and sampling).
#  Description:
#    What a picture file says about how it was made, for its record: the lens
#    (focal length, its full-frame equal, f-number, its name), the camera (its
#    name, exposure, ISO, orientation, size) and the compression (the JPEG
#    quality worked out from its quantisation tables, and whether colour was
#    kept at half size). Only what the file has; a file with none gives an
#    empty record, so its record is as it was.
#  User intention (Andrew, 2026-10-27): "We should have an option to read
#    metadata for all of this"; "tell the lense the camera the compression
#    and any error and trace that back to reality". BUILD_LOG 816.
# ============================================================================
"""What a picture file says about its lens, camera and compression."""
from __future__ import annotations

# Intention: the EXIF tags read, by the name they get in the record (the numbers the picture head reads).
EXIF_NUMBERS = {"focal length": 0x920A, "focal length 35mm": 0xA405, "f number": 0x829D, "exposure": 0x829A,
                "iso": 0x8827}
# Intention: the EXIF tags kept as words.
EXIF_WORDS = {"lens": 0xA434, "camera": 0x0110, "maker": 0x010F}
# Intention: where the camera's own numbers are kept in a picture's EXIF.
EXIF_INNER = 0x8769
# Intention: the standard JPEG brightness table (quality 50), to tell a file's quality from its own table.
STANDARD_LUMA_MEAN = 57.625


class CameraRecord:
    """Intention: an open picture file's lens, camera and compression, as plain values for its record."""

    def of(self, picture) -> dict:
        """Intention: everything the file says of these (nothing it does not say)."""
        out = {}
        out.update(self._exif(picture))
        out.update(self._jpeg(picture))
        return out

    def _exif(self, picture) -> dict:
        """Intention: the lens and camera, from the file's EXIF."""
        try:
            exif = picture.getexif()
        except Exception:  # noqa: BLE001 — a file without readable EXIF simply has none
            return {}
        if not exif:
            return {}
        inner = exif.get_ifd(EXIF_INNER) if hasattr(exif, "get_ifd") else {}
        every = dict(exif)
        every.update(dict(inner or {}))
        out = {}
        for name, tag in EXIF_NUMBERS.items():
            value = _number(every.get(tag))
            if value is not None:
                out[name] = value
        for name, tag in EXIF_WORDS.items():
            word = str(every.get(tag, "") or "").strip("\x00 ").strip()
            if word:
                out[name] = word
        if "lens" in out:
            out["lens named"] = 1.0
        if "camera" in out:
            out["camera named"] = 1.0
        turned = _number(every.get(0x0112))
        if turned is not None:
            out["turned"] = turned
        if out:
            out["width"], out["height"] = float(picture.size[0]), float(picture.size[1])
        return out

    def _jpeg(self, picture) -> dict:
        """Intention: the compression — the quality its brightness table means, and whether colour was halved."""
        tables = getattr(picture, "quantization", None)
        if not tables:
            return {}
        luma = list(tables.get(0, []))
        out = {}
        if luma:
            scale = 100.0 * (sum(luma) / len(luma)) / STANDARD_LUMA_MEAN
            out["jpeg quality"] = round(max(1.0, min(100.0, (200.0 - scale) / 2.0 if scale <= 100.0 else 5000.0 / scale)), 1)
        try:
            from PIL import JpegImagePlugin
            out["chroma halved"] = 1.0 if JpegImagePlugin.get_sampling(picture) == 2 else 0.0
        except Exception:  # noqa: BLE001 — sampling unknown: not said
            pass
        out["width"], out["height"] = float(picture.size[0]), float(picture.size[1])
        return out


def _number(value):
    """Intention: an EXIF value (a whole number, a fraction, or a pair) as a plain float, or None."""
    if value is None:
        return None
    try:
        if isinstance(value, tuple) and len(value) == 2:
            return float(value[0]) / float(value[1]) if float(value[1]) else None
        return float(value)
    except (TypeError, ValueError, ZeroDivisionError):
        return None
