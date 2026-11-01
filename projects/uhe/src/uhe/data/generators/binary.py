# Path: APEX/UHE/src/uhe/data/generators/binary.py
#
# Used by: data/dataset.py
# Uses:    data/modalities.py
#
# Description:
#   Binary data generators for UHE training. Every generator produces a
#   BinaryFrame with modality="file" and raw byte content in [0, 1].
#   Training uses structured byte patterns and real byte chunks sampled from
#   files on disk. RandomBytesGenerator is retained as a legacy utility, but
#   is not wired into the UHE training dataset.
#
# User intention:
#   UHE is a Universal Holographic Encoder -- it should learn to encode and
#   decode any binary data, not just images. Training on raw bytes trains the
#   model on the actual universal representation, not an image-specific proxy.
#
#   CLEAN: each generator is independent and produces complete BinaryFrames.
#     No shared state between generators or between generate() calls.
#   ADAPTIVE: FileSamplerGenerator scans a directory tree at init time --
#     adding files to the directory adds training data without code changes.
#     If no files exist, it falls back to structured synthetic bytes.
#   SMOOTH: byte values are normalised to [0, 1] by dividing by 255. No
#     discrete jumps -- value 128 becomes exactly 0.502, not a category.
#     This keeps the content loss (MSE) in a continuous regime throughout.

from __future__ import annotations

import random
from pathlib import Path

import torch

from uhe.data.modalities import BinaryFrame, build_binary_frame

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# File extensions that FileSamplerGenerator indexes.
# Intention: broad coverage so the model sees varied byte patterns --
# source code, config, compressed, data, markup.
_SAMPLER_EXTENSIONS: frozenset[str] = frozenset({
    ".py", ".toml", ".json", ".txt", ".md", ".yaml", ".yml",
    ".csv", ".xml", ".html", ".css", ".js", ".ts",
    ".c", ".cpp", ".h", ".rs", ".go", ".java",
    ".bin", ".dat", ".pkl", ".pt", ".pth",
})

# Maximum individual file size FileSamplerGenerator will index (bytes).
# Intention: cap memory; 8 MB is large enough to provide many chunk samples
# per file without letting a single huge binary dominate.
_MAX_FILE_BYTES: int = 8 * 1024 * 1024

# Maximum number of files to index in FileSamplerGenerator.
# Intention: keep startup time fast; 2000 files covers any typical project.
_MAX_INDEXED_FILES: int = 2000


# ---------------------------------------------------------------------------
# Shared helper
# ---------------------------------------------------------------------------

def _make_file_frame(raw_bytes: bytes, file_size: int, ext: str) -> BinaryFrame:
    """Wrap raw bytes into a BinaryFrame with 'file' modality.

    Args:
        raw_bytes: The actual byte chunk (length N).
        file_size: Total source file size (for metadata).
        ext:       File extension string (e.g. '.py', '.bin').

    Returns:
        BinaryFrame with content = bytes/255 in [0, 1].
    """
    n = len(raw_bytes)
    # torch.tensor(bytearray(...)) copies into a new owned tensor.
    # Intention: avoid the frombuffer non-writable-buffer warning while
    # keeping the conversion fast -- bytearray gives a writable view and
    # torch.tensor copies it cleanly into a float tensor without sharing.
    content = torch.tensor(bytearray(raw_bytes), dtype=torch.uint8).float() / 255.0

    # Deterministic extension hash so the metadata head can distinguish
    # file types. Normalised to [0, 1] via mod 1000 / 999.
    ext_hash = float(hash(ext) % 1000) / 999.0

    metadata = {
        "file_size": float(min(file_size, 1024 * 1024)),
        "extension_hash": ext_hash,
    }
    return build_binary_frame("file", metadata, content, (n,))


# ---------------------------------------------------------------------------
# RandomBytesGenerator
# ---------------------------------------------------------------------------

class RandomBytesGenerator:
    """Generates uniform random byte sequences as BinaryFrames.

    Each generate() call returns a chunk of random bytes with length drawn
    uniformly from [min_bytes, max_content_size]. This trains the model on
    the hardest case -- maximum-entropy content with no structure to exploit.

    The model cannot compress random bytes, but must still learn to route
    them through the holographic encoder correctly, preventing biases toward
    structured patterns only.

    Args:
        max_content_size: Maximum content length in bytes.
        min_bytes:        Minimum content length in bytes.
        seed:             RNG seed for reproducibility.
    """

    def __init__(
        self,
        max_content_size: int,
        min_bytes: int = 64,
        seed: int = 0,
    ) -> None:
        self._max = max_content_size
        self._min = max(1, min_bytes)
        self._rng = random.Random(seed)
        self._torch_rng = torch.Generator()
        self._torch_rng.manual_seed(seed)

    def generate(self) -> BinaryFrame:
        """Generate one random-bytes BinaryFrame."""
        n = self._rng.randint(self._min, self._max)
        # Uniform random bytes in [0, 255] -- normalised to [0, 1].
        content = torch.randint(
            0, 256, (n,), generator=self._torch_rng, dtype=torch.uint8
        ).float() / 255.0
        metadata = {
            "file_size": float(n),
            "extension_hash": 0.0,  # 0.0 = 'no extension' sentinel
        }
        return build_binary_frame("file", metadata, content, (n,))


# ---------------------------------------------------------------------------
# StructuredBytesGenerator
# ---------------------------------------------------------------------------

class StructuredBytesGenerator:
    """Generates binary data with simulated file structure.

    Real binary files are not random -- they have magic bytes, headers,
    repeated patterns, zero-padded regions, and data blocks. This generator
    produces synthetic-but-realistic binary patterns so the model encounters
    structured byte sequences even when no real files are available.

    Structure breakdown per generated chunk:
      - Header zone  (first 4-32 bytes): fixed magic + version-like values
      - Type zone    (next 4-16 bytes):  field IDs and flags
      - Data zone    (bulk):             interleaved runs, gradients, repeats
      - Padding zone (last 0-32 bytes):  zero fill (common in real formats)

    Intention: the model sees correlated, non-uniform byte distributions
    that it CAN partially predict -- giving the content loss a meaningful
    gradient even when real-file coverage is sparse.

    Args:
        max_content_size: Maximum content length in bytes.
        seed:             RNG seed.
    """

    def __init__(self, max_content_size: int, seed: int = 0) -> None:
        self._max = max_content_size
        self._rng = random.Random(seed)

    def generate(self) -> BinaryFrame:
        """Generate one structured-bytes BinaryFrame."""
        rng = self._rng
        n = rng.randint(max(64, self._max // 4), self._max)
        buf = bytearray(n)
        pos = 0

        # Header zone: magic bytes (high values, fixed patterns).
        # Intention: real file formats start with magic identifiers; this
        # teaches the model that the first bytes of a file are special.
        header_len = min(n, rng.randint(4, 32))
        magic_val = rng.randint(128, 255)
        for i in range(header_len):
            buf[pos] = (magic_val + i * 3) % 256
            pos += 1

        if pos >= n:
            content = torch.tensor(buf, dtype=torch.uint8).float() / 255.0
            return build_binary_frame(
                "file",
                {"file_size": float(n), "extension_hash": 0.333},
                content,
                (n,),
            )

        # Type zone: alternating low/high values (field separators, flags).
        type_len = min(n - pos, rng.randint(4, 16))
        for i in range(type_len):
            buf[pos] = 0xFF if i % 2 == 0 else 0x00
            pos += 1

        # Data zone: mixture of runs, gradients, repeating blocks, and
        # arithmetic byte patterns. Intention: realistic data sections
        # alternate between several learnable structures without injecting
        # pure random byte content.
        while pos < n - 32:
            zone_type = rng.randint(0, 3)
            zone_len = min(n - pos - 32, rng.randint(8, 128))

            if zone_type == 0:
                # Run: same byte value repeated.
                val = rng.randint(0, 255)
                for i in range(zone_len):
                    if pos < n:
                        buf[pos] = val
                        pos += 1

            elif zone_type == 1:
                # Gradient: smoothly increasing or decreasing byte values.
                start_val = rng.randint(0, 128)
                step = rng.choice([-1, 1])
                for i in range(zone_len):
                    if pos < n:
                        buf[pos] = max(0, min(255, start_val + i * step))
                        pos += 1

            elif zone_type == 2:
                # Repeating block: a short pattern tiled across the zone.
                pattern_len = rng.randint(2, 8)
                pattern = [rng.randint(0, 255) for _ in range(pattern_len)]
                for i in range(zone_len):
                    if pos < n:
                        buf[pos] = pattern[i % pattern_len]
                        pos += 1

            else:
                # Arithmetic pattern: structured high-entropy-looking bytes
                # without uniform random content.
                base = rng.randint(0, 255)
                step = rng.choice([3, 5, 7, 11, 13])
                mask = rng.randint(0, 255)
                for i in range(zone_len):
                    if pos < n:
                        buf[pos] = ((base + i * step) ^ (mask if i % 2 else 0)) & 0xFF
                        pos += 1

        # Padding zone: zeros at the end.
        # Intention: many binary formats zero-pad alignment regions.
        while pos < n:
            buf[pos] = 0
            pos += 1

        content = torch.tensor(buf, dtype=torch.uint8).float() / 255.0
        metadata = {
            "file_size": float(n),
            "extension_hash": 0.333,  # structured-binary sentinel
        }
        return build_binary_frame("file", metadata, content, (n,))


# ---------------------------------------------------------------------------
# FileSamplerGenerator
# ---------------------------------------------------------------------------

class FileSamplerGenerator:
    """Samples byte chunks from real files found in a directory tree.

    Indexes all files in scan_dirs with extensions in _SAMPLER_EXTENSIONS
    at construction time, then on each generate() call picks a random file
    and returns a random max_content_size-byte chunk from it.

    Real files have rich, learnable structure -- docstrings, indentation,
    bracket nesting, repeated keywords -- giving the model byte-level
    patterns it can genuinely compress and reconstruct. This is the primary
    signal source for meaningful content learning.

    Falls back to StructuredBytesGenerator if no files are found, keeping the
    training path free of pure random byte samples.

    Args:
        scan_dirs:        List of directory paths to index.
        max_content_size: Chunk length in bytes to sample per call.
        seed:             RNG seed.
    """

    def __init__(
        self,
        scan_dirs: list[str],
        max_content_size: int,
        seed: int = 0,
    ) -> None:
        self._max = max_content_size
        self._rng = random.Random(seed)
        self._fallback = StructuredBytesGenerator(max_content_size, seed=seed + 1)

        # Index all matching files across all scan dirs.
        self._file_paths: list[Path] = []
        seen: set[str] = set()
        for scan_dir in scan_dirs:
            root = Path(scan_dir)
            if not root.exists():
                continue
            for path in root.rglob("*"):
                if len(self._file_paths) >= _MAX_INDEXED_FILES:
                    break
                key = str(path.resolve())
                if key in seen:
                    continue
                seen.add(key)
                try:
                    stat = path.stat()
                except OSError:
                    continue
                if (
                    path.is_file()
                    and path.suffix.lower() in _SAMPLER_EXTENSIONS
                    and 0 < stat.st_size <= _MAX_FILE_BYTES
                ):
                    self._file_paths.append(path)

        if self._file_paths:
            print(
                f"[uhe] FileSamplerGenerator: indexed {len(self._file_paths)} files "
                f"from {scan_dirs}",
                flush=True,
            )
        else:
            print(
                f"[uhe] FileSamplerGenerator: no files found in {scan_dirs}, "
                "falling back to structured bytes.",
                flush=True,
            )

    def generate(self) -> BinaryFrame:
        """Sample a random chunk from a random indexed file."""
        if not self._file_paths:
            return self._fallback.generate()

        path = self._rng.choice(self._file_paths)
        ext = path.suffix.lower()

        try:
            data = path.read_bytes()
        except OSError:
            return self._fallback.generate()

        total = len(data)
        if total <= self._max:
            # File shorter than one chunk -- use the whole file.
            raw = data
        else:
            # Random-offset chunk: any position in the file.
            # Intention: smooth sampling over the file byte distribution;
            # each call visits a different region so the model sees all
            # parts of long files over many epochs, not just the start.
            start = self._rng.randint(0, total - self._max)
            raw = data[start : start + self._max]

        return _make_file_frame(raw, total, ext)
