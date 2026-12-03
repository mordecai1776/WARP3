# WARP3/projects/behemoth_eye/eye/heads/readers.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/heads/readers.py
#  Used by   : heads/registry.py, heads/tests.
#  Uses      : heads/shapes.py, heads/metadata.py; numpy, torch (the
#              spectrogram), Pillow (pictures); (stdlib) json, wave;
#              warp2/tags/media/pictures.py (read_small) and
#              warp2/tags/media/clips.py (small_clip - sound read from the
#              small form first, BUILD_LOG 2209), when the warp is beside it.
#  Description:
#    One small reader per modality. Each turns its data into a
#    (channels, *axes) array of one of the seven shapes, with its metadata
#    record, and turns that array back into the data exactly. Compressed
#    files are always decoded first — the network never sees file bytes.
#  User intention (Andrew, 2026-09-19):
#    Pictures, text, previous actions ("an option for later to train on
#    conversations"), and sound: "We also need it to deal with sound."
#    Sound as agreed: a reversible spectrogram as the main head, raw samples
#    as a second head, the rest on the metadata side.
# ============================================================================
"""Readers: each modality to and from a lossless array."""
from __future__ import annotations

import json
import wave
from pathlib import Path

import numpy as np

from .metadata import Metadata, Origin
from .shapes import Shape


class PictureReader:
    """A picture file to (channels, height, width) and back.

    Intention: every channel the file has (grey, RGB, RGBA), at its own size
    and bit depth — nothing converted away.
    """

    modality, shape = "picture", Shape(2, False)
    # Intention (BUILD_LOG 816): the option to read what the file says of its lens, camera and compression (on).
    camera = True

    def read(self, path, origin: Origin | None = None) -> tuple:
        """Intention (Andrew, 2026-11-13 00:08: "Everything should be dehydrated and everything should run from
        that"; BUILD_LOG 1587): THE SMALL FORM FIRST. A picture that is kept small is read from the tensor book, with
        what was said beside it when it was kept, whether or not its file is still in the warp. Its file is read only
        when it is not kept small yet, or was changed since. The Eye stays whole on its own: with no warp beside it
        (the import fails) it reads files as before."""
        small = None
        try:
            from warp2.tags.media import pictures
            small = pictures.read_small(path)
        except ImportError:
            pass
        if small is not None:
            if origin is not None:
                small[1].origin = origin
            return small
        return self.read_file(path, origin)

    def read_file(self, path, origin: Origin | None = None) -> tuple:
        """Intention: decode the file itself (or its small form in MediaDoor when the file was sent to deep storage);
        the array is the picture, the record says what and whence. Asked for by name where the file is the point: to
        keep a picture small, and to check that its small form is the same picture."""
        if not Path(path).is_file():
            try:
                from warp2.tags.media.door import MEDIA_DOORS
                for door in MEDIA_DOORS.values():
                    got = door.read_picture(path)
                    if got is not None:
                        return got
            except ImportError:
                pass
        from PIL import Image

        from .camera_record import CameraRecord
        with Image.open(path) as picture:
            mode = picture.mode
            # Intention (Andrew, 2026-10-27: "an option to read metadata for all of this"; BUILD_LOG 816): what the
            # file says of its lens, camera and compression, read before it is decoded; none said, none kept.
            camera = CameraRecord().of(picture) if self.camera else {}
            data = np.asarray(picture)
        data = data[None, ...] if data.ndim == 2 else np.moveaxis(data, -1, 0)
        extra = {"mode": mode}
        if camera:
            extra["camera"] = camera
        meta = Metadata(self.modality, self.shape.name(), list(data.shape), str(data.dtype),
                        units="pixel", origin=origin or Origin(source=str(path), how="captured"),
                        extra=extra)
        return data, meta

    def write(self, data, meta: Metadata, path) -> None:
        """Intention: the array back into a picture file, in the mode it came in."""
        from PIL import Image
        array = data[0] if data.shape[0] == 1 else np.moveaxis(data, 0, -1)
        Image.fromarray(array, mode=meta.extra.get("mode")).save(path)


class TextReader:
    """Text to its UTF-8 bytes as a 1-D line, and back.

    Intention: bytes, not words — every language and every symbol, and
    nothing the text holds is lost to a vocabulary.
    """

    modality, shape = "text", Shape(1, False)

    def read(self, text: str, origin: Origin | None = None) -> tuple:
        """Intention: the text's bytes as one channel."""
        data = np.frombuffer(str(text).encode("utf-8"), dtype=np.uint8).reshape(1, -1)
        return data, Metadata(self.modality, self.shape.name(), list(data.shape), "uint8",
                              units="utf-8 byte", origin=origin or Origin())

    def write(self, data, meta: Metadata) -> str:
        """Intention: the same text back."""
        return np.asarray(data, dtype=np.uint8).reshape(-1).tobytes().decode("utf-8")


class ActionsReader:
    """Previous actions, one per time step, as a 1-D line of bytes over time.

    Intention: each action is a record, written as canonical JSON bytes; a
    step shorter than the longest is filled, and every step's true length is
    kept in the metadata so nothing is lost. Conversations can come in the
    same way later: one turn per step.
    """

    modality, shape = "previous actions", Shape(1, True)

    def read(self, actions: list, origin: Origin | None = None) -> tuple:
        """Intention: (1, longest action, steps) of bytes, with every step's length recorded."""
        lines = [json.dumps(a, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
                 for a in actions]
        longest = max((len(line) for line in lines), default=0)
        data = np.zeros((1, longest, len(lines)), dtype=np.uint8)
        for step, line in enumerate(lines):
            data[0, :len(line), step] = np.frombuffer(line, dtype=np.uint8)
        return data, Metadata(self.modality, self.shape.name(), list(data.shape), "uint8",
                              units="utf-8 byte per step", origin=origin or Origin(),
                              extra={"lengths": [len(line) for line in lines]})

    def write(self, data, meta: Metadata) -> list:
        """Intention: the same actions back, each cut to its recorded length."""
        return [json.loads(np.asarray(data)[0, :n, step].tobytes().decode("utf-8"))
                for step, n in enumerate(meta.extra["lengths"])]


class SoundSamplesReader:
    """Sound as its raw samples over time: (channels, samples).

    Intention: the second sound head, for where exact timing matters. WAV is
    read with the standard library; other formats are decoded to samples
    first by whatever decoder is installed, and are only added where needed.
    """

    modality, shape = "sound samples", Shape(0, True)

    def read(self, path, origin: Origin | None = None) -> tuple:
        """Intention: every channel, every sample, at the file's own rate and bit depth (or from MediaDoor when the
        WAV file is in deep storage). Intention (BUILD_LOG 2209; Andrew 2026-11-23: "warp2 has a system to make
        images dehydrated tags"): THE SMALL FORM FIRST, as the picture head - a sound kept small is read from the
        tensor book with the record said beside it; its file only when it is not kept small yet, or changed since.
        With no warp beside the Eye (the import fails) the file is read as before."""
        try:
            from warp2.tags.media.clips import small_clip
            small = small_clip(path)
        except ImportError:  # fault: ok - the Eye stands alone without the warp; it reads files then
            small = None
        if small is not None and small[1].modality == self.modality:
            if origin is not None:
                small[1].origin = origin
            return small
        if not Path(path).is_file():
            try:
                from warp2.tags.media.door import MEDIA_DOORS
                for door in MEDIA_DOORS.values():
                    got = door.read_media(path)
                    if got is not None:
                        arr, kept = got
                        meta_raw = kept.get("meta") or {}
                        rate = int((meta_raw.get("rates") or {}).get("sample_rate", 16000))
                        width = int((meta_raw.get("extra") or {}).get("sample_width", arr.dtype.itemsize))
                        return arr, Metadata(
                            self.modality,
                            self.shape.name(),
                            list(arr.shape),
                            str(arr.dtype),
                            rates={"sample_rate": rate},
                            units="sample",
                            origin=origin or Origin(source=str(path), how="media_small"),
                            extra={"sample_width": width},
                        )
            except ImportError:
                pass
        with wave.open(str(path), "rb") as sound:
            channels, width, rate = sound.getnchannels(), sound.getsampwidth(), sound.getframerate()
            raw = sound.readframes(sound.getnframes())
        kind = {1: np.uint8, 2: np.int16, 4: np.int32}.get(width)
        if kind is None:
            raise ValueError(f"{path}: {8 * width}-bit WAV needs its own decoder")
        data = np.frombuffer(raw, dtype=kind).reshape(-1, channels).T.copy()
        return data, Metadata(self.modality, self.shape.name(), list(data.shape), str(data.dtype),
                              rates={"sample_rate": rate}, units="sample",
                              origin=origin or Origin(source=str(path), how="captured"),
                              extra={"sample_width": width})

    def write(self, data, meta: Metadata, path) -> None:
        """Intention: the same samples back into a WAV file."""
        with wave.open(str(path), "wb") as sound:
            sound.setnchannels(int(data.shape[0]))
            sound.setsampwidth(int(meta.extra["sample_width"]))
            sound.setframerate(int(meta.rates["sample_rate"]))
            sound.writeframes(np.asarray(data).T.astype(np.dtype(meta.dtype)).tobytes())


# Intention: the spectrogram's window. 512 samples, moved on a quarter each
# step, with a Hann window: at 16,000 samples a second that is 125 steps a
# second, and it is exactly reversible.
FFT_SIZE = 512
HOP = FFT_SIZE // 4


class SoundSpectrumReader:
    """Sound as a reversible spectrogram: (2 x channels, frequencies, steps).

    Intention: the main sound head. Each channel becomes two — the real and
    imaginary parts of its short-time Fourier transform — so the phase is
    kept and the exact samples come back out. A line of frequencies over
    time is the "1-D in time" shape.
    """

    modality, shape = "sound spectrum", Shape(1, True)

    def from_samples(self, samples, meta: Metadata) -> tuple:
        """Intention: the spectrogram of samples already read, with their record carried on."""
        import torch
        samples = np.asarray(samples)
        signal = torch.from_numpy(samples.astype(np.float64))
        window = torch.hann_window(FFT_SIZE, dtype=torch.float64)
        spec = torch.stft(signal, FFT_SIZE, HOP, window=window, return_complex=True, center=True)
        data = torch.cat([spec.real, spec.imag], dim=0).numpy()
        out = Metadata(self.modality, self.shape.name(), list(data.shape), str(data.dtype),
                       rates={**meta.rates, "hop": HOP, "fft_size": FFT_SIZE},
                       units="stft real then imaginary", origin=meta.origin,
                       extra={"samples": int(samples.shape[1]), "sample_dtype": str(samples.dtype),
                              "channels": int(samples.shape[0]), **meta.extra})
        return data, out

    def to_samples(self, data, meta: Metadata) -> np.ndarray:
        """Intention: the exact samples back — the inverse transform, rounded to the sample type."""
        import torch
        half = int(meta.extra["channels"])
        spec = torch.complex(torch.from_numpy(np.asarray(data[:half], dtype=np.float64)),
                             torch.from_numpy(np.asarray(data[half:], dtype=np.float64)))
        window = torch.hann_window(FFT_SIZE, dtype=torch.float64)
        signal = torch.istft(spec, FFT_SIZE, HOP, window=window, center=True,
                             length=int(meta.extra["samples"])).numpy()
        kind = np.dtype(meta.extra["sample_dtype"])
        return np.rint(signal).astype(kind) if kind.kind in "iu" else signal.astype(kind)


class ArrayReader:
    """Any array already in (channels, *axes) form — video frames, volumes, sensor fields.

    Intention: the head for data that arrives already decoded, in any of the
    seven shapes, so a new kind of data needs no new code to come in.
    """

    def __init__(self, modality: str, shape: Shape) -> None:
        """Intention: the modality's name and shape are all it needs."""
        self.modality, self.shape = str(modality), shape

    def read(self, data, origin: Origin | None = None, rates: dict | None = None) -> tuple:
        """Intention: the array as it is, with its record."""
        data = np.asarray(data)
        return data, Metadata(self.modality, self.shape.name(), list(data.shape), str(data.dtype),
                              rates=dict(rates or {}), origin=origin or Origin())

    def write(self, data, meta: Metadata) -> np.ndarray:
        """Intention: the array back as its own type."""
        return np.asarray(data).astype(np.dtype(meta.dtype))
