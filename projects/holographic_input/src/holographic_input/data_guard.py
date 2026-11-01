# Path: APEX/Holographic Input/src/holographic_input/data_guard.py
#
# Used by: trainer.py, cli.py
# Uses:    data.py (re-exports from adaptive_layers.data)
#
# Description:
#   Preflight data availability guard for co-training and single-dataset runs.
#   Checks each dataset in co_datasets (or the primary dataset) before training
#   begins, attempts auto-download for any that are missing and downloadable,
#   and returns a resolved list of datasets that are confirmed present.
#
#   If a dataset is missing and cannot be downloaded, it is removed from the
#   active list with a clear logged reason rather than crashing mid-training.
#   The trainer proceeds with whatever datasets are actually available.
#
# User intention (APEX principles):
#   CLEAN: all data lives under the single `root` path configured in data.toml.
#     The guard verifies this and never allows scattered data locations.
#     Nothing is downloaded to a temp directory or left in a partial state --
#     a failed download is cleaned up and reported, not silently half-present.
#   ADAPTIVE: no hard requirement that all listed datasets are present. The
#     design handles missing datasets by trying to fetch them, then by removing
#     them from the active set. Training proceeds with what is available.
#     The only hard stop is if zero datasets are resolvable (nothing to train on).
#   SMOOTH: the transition from missing to available (via download) is automatic.
#     The caller never sees a RuntimeError from a missing dataset -- they see a
#     DataGuardReport with a clear per-dataset status and the resolved list.

from __future__ import annotations

import traceback
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from holographic_input.data import (
    DATASETS,
    DatasetStatus,
    check_dataset_availability,
    download_dataset,
    get_dataset_spec,
)

# Datasets that torchvision can download automatically (just needs internet).
# TinyImageNet downloads from Stanford's external URL -- marked separately so
# the guard can attempt it but warn that it is slow (~240 MB) and may be
# unreliable depending on Stanford's server availability.
_AUTO_DOWNLOAD = frozenset({"cifar10", "cifar100", "mnist", "fashionmnist", "svhn"})
_SLOW_DOWNLOAD = frozenset({"tinyimagenet"})  # downloadable but external + large


@dataclass(slots=True)
class DatasetGuardEntry:
    # Per-dataset result from the preflight check.
    name: str
    # Status after all recovery attempts (check -> download -> re-check).
    available: bool
    # How the dataset became available (or why it isn't).
    # One of: "already_present", "downloaded", "download_failed",
    #         "not_downloadable", "unknown_dataset"
    resolution: str
    # Human-readable message explaining the resolution.
    message: str
    # Whether this dataset is included in the resolved active list.
    included: bool = False


@dataclass(slots=True)
class DataGuardReport:
    # Full report from resolve_co_datasets or resolve_primary_dataset.
    # The trainer logs this before building data loaders.
    entries: list[DatasetGuardEntry] = field(default_factory=list)
    # Final resolved list -- only datasets confirmed available.
    resolved_datasets: list[str] = field(default_factory=list)
    # Whether any datasets were dropped from the original requested list.
    any_dropped: bool = False
    # Whether any datasets were auto-downloaded.
    any_downloaded: bool = False

    def summary_lines(self) -> list[str]:
        # Return human-readable summary lines for logging / CLI output.
        lines = []
        for entry in self.entries:
            icon = "OK" if entry.available else "MISSING"
            lines.append(
                f"  [{icon}] {entry.name:<16} {entry.resolution:<20} -- {entry.message}"
            )
        if self.any_dropped:
            dropped = [e.name for e in self.entries if not e.included]
            lines.append(f"  Dropped from active list: {dropped}")
        lines.append(f"  Active datasets: {self.resolved_datasets}")
        return lines


def _check_one(name: str, root: Path, auto_download: bool) -> DatasetGuardEntry:
    # Check one dataset and attempt download if needed.
    # Returns a DataGuardEntry with the final status.

    name_lower = name.lower()

    # Unknown dataset name -- guard against typos in co_datasets.
    if name_lower not in DATASETS:
        return DatasetGuardEntry(
            name=name,
            available=False,
            resolution="unknown_dataset",
            message=(
                f"'{name}' is not a known dataset. "
                f"Supported: {', '.join(sorted(DATASETS))}."
            ),
        )

    # Check if already present.
    status: DatasetStatus = check_dataset_availability(name_lower, root)
    if status.available:
        return DatasetGuardEntry(
            name=name_lower,
            available=True,
            resolution="already_present",
            message=f"Found at {root}.",
        )

    # Not present. Decide whether to attempt download.
    if not auto_download:
        return DatasetGuardEntry(
            name=name_lower,
            available=False,
            resolution="not_downloadable",
            message=(
                f"Not found at {root} and auto_download=False. "
                "Run 'holographic-input download-datasets' to fetch it."
            ),
        )

    can_auto = name_lower in _AUTO_DOWNLOAD
    can_slow = name_lower in _SLOW_DOWNLOAD
    if not (can_auto or can_slow):
        return DatasetGuardEntry(
            name=name_lower,
            available=False,
            resolution="not_downloadable",
            message=(
                f"Not found at {root} and no auto-download available for '{name_lower}'. "
                "Obtain the dataset manually and place it in the data root."
            ),
        )

    # Attempt download.
    slow_note = " (large file ~240 MB, may be slow)" if can_slow else ""
    print(f"[data_guard] Downloading '{name_lower}'{slow_note}...", flush=True)
    try:
        download_dataset(name_lower, root)
        # Verify it actually landed correctly.
        status_after = check_dataset_availability(name_lower, root)
        if status_after.available:
            return DatasetGuardEntry(
                name=name_lower,
                available=True,
                resolution="downloaded",
                message=f"Downloaded to {root} successfully.",
            )
        return DatasetGuardEntry(
            name=name_lower,
            available=False,
            resolution="download_failed",
            message=(
                f"Download appeared to succeed but verification failed: "
                f"{status_after.message}"
            ),
        )
    except Exception:  # noqa: BLE001
        tb = traceback.format_exc(limit=3)
        return DatasetGuardEntry(
            name=name_lower,
            available=False,
            resolution="download_failed",
            message=f"Download raised an exception:\n{tb}",
        )


def resolve_co_datasets(
    co_datasets: list[str],
    root: str | Path,
    auto_download: bool = True,
    min_datasets: int = 1,
) -> DataGuardReport:
    """Check and resolve the list of co-training datasets before building loaders.

    For each dataset in co_datasets:
      1. Check if it is present at `root`.
      2. If missing and auto_download=True, attempt to download it.
      3. If still missing, remove it from the active list and log the reason.

    Returns a DataGuardReport with the resolved list of confirmed-available
    datasets and a full per-dataset status log.

    Args:
        co_datasets:   list of dataset names from config.data.co_datasets.
        root:          data root path from config.data.root.
        auto_download: if True, attempt to download missing datasets that
                       support auto-download (all except tinyimagenet which
                       requires a stable external URL).
        min_datasets:  minimum number of datasets that must be available.
                       Raises ValueError if fewer than this are resolved.
                       Default 1 -- co-training needs at least one dataset.

    Returns:
        DataGuardReport with .resolved_datasets ready to pass to
        build_co_dataloaders, and .entries for logging.

    Intention: the caller (trainer) replaces config.data.co_datasets with
    report.resolved_datasets before calling build_co_dataloaders. This means
    build_co_dataloaders never sees a dataset that isn't present -- no crash,
    no mid-training failure, no partial data state.
    """
    root_path = Path(root)
    entries: list[DatasetGuardEntry] = []

    for name in co_datasets:
        entry = _check_one(name, root_path, auto_download)
        entries.append(entry)

    resolved = [e.name for e in entries if e.available]
    for entry in entries:
        entry.included = entry.name in resolved

    dropped = len(co_datasets) - len(resolved)
    report = DataGuardReport(
        entries=entries,
        resolved_datasets=resolved,
        any_dropped=dropped > 0,
        any_downloaded=any(e.resolution == "downloaded" for e in entries),
    )

    if len(resolved) < min_datasets:
        lines = "\n".join(report.summary_lines())
        raise ValueError(
            f"data_guard: only {len(resolved)} of {len(co_datasets)} requested "
            f"datasets are available (minimum required: {min_datasets}).\n{lines}\n"
            "Download the missing datasets or adjust co_datasets in your config."
        )

    return report


def resolve_primary_dataset(
    dataset: str,
    root: str | Path,
    auto_download: bool = True,
) -> DataGuardReport:
    """Check and resolve a single primary dataset before building loaders.

    Same logic as resolve_co_datasets but for the non-co-training path.
    Raises ValueError if the dataset cannot be made available.

    Args:
        dataset:       dataset name from config.data.dataset.
        root:          data root path from config.data.root.
        auto_download: attempt download if missing.

    Returns:
        DataGuardReport with .resolved_datasets = [dataset] on success.
    """
    return resolve_co_datasets(
        co_datasets=[dataset],
        root=root,
        auto_download=auto_download,
        min_datasets=1,
    )


def check_all_known_datasets(root: str | Path) -> list[DatasetGuardEntry]:
    """Check availability of every known dataset without downloading anything.

    Used by the check-datasets CLI command to give a full picture of what
    is and is not present in the data root, without side effects.

    Args:
        root: data root to scan.

    Returns:
        List of DatasetGuardEntry, one per known dataset, sorted by name.
        resolution is always "already_present" or "not_downloadable"
        (auto_download=False so no download attempts are made).
    """
    root_path = Path(root)
    entries = []
    for name in sorted(DATASETS):
        entry = _check_one(name, root_path, auto_download=False)
        entry.included = entry.available
        entries.append(entry)
    return entries
