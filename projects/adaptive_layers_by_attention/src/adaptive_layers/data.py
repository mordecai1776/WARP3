from __future__ import annotations

import random
import urllib.request
import warnings
import zipfile
from dataclasses import dataclass, replace
from pathlib import Path

import torch
from torch.utils.data import DataLoader, Subset
from torchvision import datasets, transforms

from adaptive_layers.config import DataConfig


@dataclass(frozen=True, slots=True)
class DatasetSpec:
    name: str
    num_classes: int
    image_size: int
    mean: tuple[float, float, float] | None
    std: tuple[float, float, float] | None
    dataset_class: type[datasets.VisionDataset]
    input_channels: int = 3
    split_style: str = "train_test"
    train_split: str = "train"
    test_split: str = "test"
    horizontal_flip: bool = True
    # Approximate top-1 accuracy ceiling for a well-tuned model on this dataset.
    # Used to normalise accuracy across datasets so a strong CIFAR-100 result
    # is not penalised relative to a strong CIFAR-10 result.
    expected_ceiling: float = 0.95


@dataclass(frozen=True, slots=True)
class DatasetStatus:
    name: str
    root: str
    train_available: bool
    test_available: bool
    available: bool
    message: str


class TinyImageNet(datasets.ImageFolder):
    """Tiny ImageNet — 200 classes, 64×64 real images.

    Downloads and extracts the dataset on first use.  The val split ships as a
    flat directory + annotation file; this class reorganises it into per-class
    subdirectories so ImageFolder can read it like the train split.
    """

    URL = "http://cs231n.stanford.edu/tiny-imagenet-200.zip"
    FILENAME = "tiny-imagenet-200.zip"
    ROOT_DIR = "tiny-imagenet-200"

    def __init__(
        self,
        root: str | Path,
        train: bool = True,
        transform=None,
        download: bool = False,
    ) -> None:
        self._base_root = Path(root)
        if download:
            self._download()
        split_dir = self._base_root / self.ROOT_DIR / ("train" if train else "val")
        if not train:
            self._reorganize_val(split_dir)
        super().__init__(str(split_dir), transform=transform)

    def _download(self) -> None:
        extract_path = self._base_root / self.ROOT_DIR
        if extract_path.exists():
            return
        zip_path = self._base_root / self.FILENAME
        self._base_root.mkdir(parents=True, exist_ok=True)
        print(f"Downloading Tiny ImageNet (~240 MB) …")
        urllib.request.urlretrieve(self.URL, zip_path)
        print("Extracting …")
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(self._base_root)
        zip_path.unlink()
        print("Done.")

    @staticmethod
    def _reorganize_val(val_dir: Path) -> None:
        """Move val images from flat dir into per-class subdirectories."""
        images_dir = val_dir / "images"
        annotations = val_dir / "val_annotations.txt"
        if not images_dir.exists():
            return  # Already reorganised
        label_map: dict[str, str] = {}
        with open(annotations) as f:
            for line in f:
                parts = line.strip().split("\t")
                if len(parts) >= 2:
                    label_map[parts[0]] = parts[1]
        for filename, class_id in label_map.items():
            class_dir = val_dir / class_id
            class_dir.mkdir(exist_ok=True)
            src = images_dir / filename
            if src.exists():
                src.rename(class_dir / filename)
        # Clean up flat structure now that images are moved
        try:
            images_dir.rmdir()
        except OSError:
            pass
        try:
            annotations.unlink()
        except OSError:
            pass


DATASETS: dict[str, DatasetSpec] = {
    "cifar10": DatasetSpec(
        name="cifar10",
        num_classes=10,
        image_size=32,
        mean=(0.4914, 0.4822, 0.4465),
        std=(0.2470, 0.2435, 0.2616),
        dataset_class=datasets.CIFAR10,
        expected_ceiling=0.95,
    ),
    "cifar100": DatasetSpec(
        name="cifar100",
        num_classes=100,
        image_size=32,
        mean=(0.5071, 0.4867, 0.4408),
        std=(0.2675, 0.2565, 0.2761),
        dataset_class=datasets.CIFAR100,
        expected_ceiling=0.82,
    ),
    "mnist": DatasetSpec(
        name="mnist",
        num_classes=10,
        image_size=32,
        mean=(0.1307, 0.1307, 0.1307),
        std=(0.3081, 0.3081, 0.3081),
        dataset_class=datasets.MNIST,
        input_channels=1,
        horizontal_flip=False,
        expected_ceiling=0.998,
    ),
    "fashionmnist": DatasetSpec(
        name="fashionmnist",
        num_classes=10,
        image_size=32,
        mean=(0.2860, 0.2860, 0.2860),
        std=(0.3530, 0.3530, 0.3530),
        dataset_class=datasets.FashionMNIST,
        input_channels=1,
        horizontal_flip=False,
        expected_ceiling=0.94,
    ),
    "svhn": DatasetSpec(
        name="svhn",
        num_classes=10,
        image_size=32,
        mean=(0.4377, 0.4438, 0.4728),
        std=(0.1980, 0.2010, 0.1970),
        dataset_class=datasets.SVHN,
        split_style="split",
        train_split="train",
        test_split="test",
        horizontal_flip=False,
        expected_ceiling=0.97,
    ),
    "tinyimagenet": DatasetSpec(
        name="tinyimagenet",
        num_classes=200,
        image_size=64,
        mean=(0.4802, 0.4481, 0.3975),
        std=(0.2770, 0.2691, 0.2821),
        dataset_class=TinyImageNet,
        split_style="train_test",
        expected_ceiling=0.65,
    ),
}


def get_dataset_spec(name: str) -> DatasetSpec:
    normalized = name.lower()
    if normalized not in DATASETS:
        supported = ", ".join(sorted(DATASETS))
        raise ValueError(f"Unsupported dataset '{name}'. Supported datasets: {supported}")
    return DATASETS[normalized]


def _instantiate_dataset(
    spec: DatasetSpec,
    root: str | Path,
    train: bool,
    transform: transforms.Compose | None,
    download: bool,
) -> datasets.VisionDataset:
    data_root = Path(root)
    kwargs: dict[str, object] = {
        "root": str(data_root),
        "download": download,
        "transform": transform,
    }
    if spec.split_style == "train_test":
        kwargs["train"] = train
    elif spec.split_style == "split":
        kwargs["split"] = spec.train_split if train else spec.test_split
    else:
        raise ValueError(f"Unsupported dataset split style '{spec.split_style}'.")
    with warnings.catch_warnings():
        warnings.filterwarnings(
            "ignore",
            message=r"dtype\(\): align should be passed as Python or NumPy boolean.*",
        )
        # TinyImageNet uses train=bool like standard datasets but is not a
        # torchvision built-in, so it needs its own constructor path.
        if spec.dataset_class is TinyImageNet:
            return TinyImageNet(
                root=str(data_root),
                train=bool(kwargs.get("train", True)),
                transform=kwargs.get("transform"),
                download=bool(kwargs.get("download", False)),
            )
        return spec.dataset_class(**kwargs)


def _dataset_split_available(spec: DatasetSpec, root: str | Path, train: bool) -> tuple[bool, str]:
    try:
        _instantiate_dataset(spec, root, train=train, transform=None, download=False)
    except (RuntimeError, FileNotFoundError) as error:
        return False, str(error)
    return True, ""


def check_dataset_availability(name: str, root: str | Path) -> DatasetStatus:
    spec = get_dataset_spec(name)
    train_available, train_message = _dataset_split_available(spec, root, train=True)
    test_available, test_message = _dataset_split_available(spec, root, train=False)
    available = train_available and test_available
    if available:
        message = "ready"
    else:
        missing_parts: list[str] = []
        if not train_available:
            missing_parts.append("train")
        if not test_available:
            missing_parts.append("test")
        error_message = train_message or test_message or "dataset files were not found"
        message = f"missing {', '.join(missing_parts)} split(s): {error_message}"
    return DatasetStatus(
        name=spec.name,
        root=str(Path(root)),
        train_available=train_available,
        test_available=test_available,
        available=available,
        message=message,
    )


def list_dataset_statuses(root: str | Path) -> list[DatasetStatus]:
    return [check_dataset_availability(name, root) for name in sorted(DATASETS)]


def require_dataset_available(name: str, root: str | Path) -> DatasetStatus:
    status = check_dataset_availability(name, root)
    if not status.available:
        raise FileNotFoundError(
            f"Dataset '{name}' is not available in '{Path(root)}'. "
            f"Download it first. Details: {status.message}"
        )
    return status


def build_transforms(
    spec: DatasetSpec,
    train: bool,
    data_config: DataConfig | None = None,
    target_size: int | None = None,
) -> transforms.Compose:
    # target_size lets co-training sets resize all datasets to the largest
    # image size in the group, so every dataset feeds the same input resolution.
    size = target_size if target_size is not None else spec.image_size
    ops: list[object] = [transforms.Resize((size, size))]
    if train:
        crop_padding = max(4, size // 8)
        ops.append(transforms.RandomCrop(size, padding=crop_padding))
        if spec.horizontal_flip:
            ops.append(transforms.RandomHorizontalFlip())
        # Extra augmentations from the trial's data config (PIL-based ops before ToTensor).
        if data_config is not None:
            if data_config.augment_vflip:
                ops.append(transforms.RandomVerticalFlip(p=0.5))
            if data_config.augment_rotation_deg > 0.0:
                ops.append(transforms.RandomRotation(degrees=data_config.augment_rotation_deg))
            if data_config.augment_color_jitter > 0.0:
                s = data_config.augment_color_jitter
                ops.append(
                    transforms.ColorJitter(
                        brightness=s, contrast=s, saturation=s, hue=min(s * 0.5, 0.5)
                    )
                )
    if spec.input_channels == 1:
        ops.append(transforms.Grayscale(num_output_channels=3))
    ops.append(transforms.ToTensor())
    if spec.mean is not None and spec.std is not None:
        ops.append(transforms.Normalize(spec.mean, spec.std))
    # RandomErasing operates on tensors — must come after ToTensor (and Normalize).
    if train and data_config is not None and data_config.augment_cutout_prob > 0.0:
        ops.append(transforms.RandomErasing(p=data_config.augment_cutout_prob, scale=(0.02, 0.2)))
    return transforms.Compose(ops)


def download_dataset(name: str, root: str | Path) -> DatasetSpec:
    spec = get_dataset_spec(name)
    data_root = Path(root)
    data_root.mkdir(parents=True, exist_ok=True)
    _instantiate_dataset(spec, data_root, train=True, transform=None, download=True)
    _instantiate_dataset(spec, data_root, train=False, transform=None, download=True)
    return spec


def _split_indices(dataset_length: int, val_split: float, seed: int) -> tuple[list[int], list[int]]:
    if val_split <= 0:
        return list(range(dataset_length)), []

    val_size = max(1, int(dataset_length * val_split))
    train_size = dataset_length - val_size
    permutation = torch.randperm(
        dataset_length, generator=torch.Generator().manual_seed(seed)
    ).tolist()
    train_indices = permutation[:train_size]
    val_indices = permutation[train_size:]
    return train_indices, val_indices


def _get_dataset_targets(dataset: torch.utils.data.Dataset) -> list[int]:
    """Return integer labels for every sample in a (non-Subset) dataset.

    Handles the varying attribute names across torchvision datasets:
    - .targets  — CIFAR-10/100, MNIST, FashionMNIST
    - .labels   — SVHN
    """
    if hasattr(dataset, "targets"):
        t = dataset.targets
        return t.tolist() if hasattr(t, "tolist") else list(t)
    if hasattr(dataset, "labels"):
        t = dataset.labels
        return t.tolist() if hasattr(t, "tolist") else list(t)
    # Slow fallback — avoids crashing on unexpected dataset types.
    return [int(dataset[i][1]) for i in range(len(dataset))]  # type: ignore[arg-type]


def _select_classes(num_classes: int, n_keep: int, seed: int) -> tuple[int, ...]:
    """Return a sorted tuple of *n_keep* class indices drawn without replacement.

    The selection is seeded so different trials explore different class subsets
    while remaining fully reproducible within a trial.  When n_keep == num_classes
    all classes are returned (no randomness needed).
    """
    if n_keep >= num_classes:
        return tuple(range(num_classes))
    rng = random.Random(seed ^ 0xC1A55)
    return tuple(sorted(rng.sample(range(num_classes), n_keep)))


class _MappedClassSubset(torch.utils.data.Dataset):
    """Filters a dataset to a selected subset of classes and remaps labels.

    Given a tuple of original class indices (e.g. (3, 7, 42)), samples whose
    label is NOT in that set are discarded and surviving labels are remapped to
    the contiguous range 0..len(kept_classes)-1 in sorted order.  This keeps
    the model head correctly sized and avoids sparse label spaces.

    For example kept_classes=(3, 7, 42):
        original label 3  → new label 0
        original label 7  → new label 1
        original label 42 → new label 2
    """

    def __init__(
        self,
        dataset: torch.utils.data.Dataset,
        kept_classes: tuple[int, ...],
        targets: list[int],
    ) -> None:
        self._dataset = dataset
        # Build O(1) lookup: old_label → new_label
        self._label_map: dict[int, int] = {c: i for i, c in enumerate(kept_classes)}
        self._indices = [i for i, t in enumerate(targets) if t in self._label_map]

    def __len__(self) -> int:
        return len(self._indices)

    def __getitem__(self, idx: int):
        image, label = self._dataset[self._indices[idx]]
        return image, self._label_map[int(label)]


def _data_fraction_indices(indices: list[int], fraction: float, seed: int) -> list[int]:
    """Down-sample *indices* to *fraction* of its length (min 1).

    Uses a seeded RNG so results are reproducible per trial.
    """
    if fraction >= 1.0:
        return indices
    n_keep = max(1, int(fraction * len(indices)))
    rng = random.Random(seed ^ 0xBEEF)
    return sorted(rng.sample(indices, n_keep))


def build_dataloaders(
    config: DataConfig, seed: int, pin_memory: bool
) -> tuple[DataLoader, DataLoader, DataLoader, DatasetSpec]:
    spec = get_dataset_spec(config.dataset)
    data_root = Path(config.root)
    require_dataset_available(spec.name, data_root)

    train_dataset_raw = _instantiate_dataset(
        spec,
        data_root,
        train=True,
        transform=build_transforms(spec, train=True, data_config=config),
        download=False,
    )
    val_dataset_base_raw = _instantiate_dataset(
        spec,
        data_root,
        train=True,
        transform=build_transforms(spec, train=False),
        download=False,
    )
    test_dataset_raw = _instantiate_dataset(
        spec,
        data_root,
        train=False,
        transform=build_transforms(spec, train=False),
        download=False,
    )

    # --- category subsetting ---
    n_keep = max(2, int(config.category_fraction * spec.num_classes))
    if n_keep < spec.num_classes:
        # Seeded-random class selection: different trials explore different subsets.
        # Seed derives from the trial seed so it varies across trials but is
        # reproducible when the same trial is re-run.
        kept = _select_classes(spec.num_classes, n_keep, seed)
        train_dataset: torch.utils.data.Dataset = _MappedClassSubset(
            train_dataset_raw, kept, _get_dataset_targets(train_dataset_raw)
        )
        val_dataset_base: torch.utils.data.Dataset = _MappedClassSubset(
            val_dataset_base_raw, kept, _get_dataset_targets(val_dataset_base_raw)
        )
        test_dataset: torch.utils.data.Dataset = _MappedClassSubset(
            test_dataset_raw, kept, _get_dataset_targets(test_dataset_raw)
        )
        spec = replace(spec, num_classes=n_keep)
    else:
        train_dataset = train_dataset_raw
        val_dataset_base = val_dataset_base_raw
        test_dataset = test_dataset_raw

    # --- train / val split (on class-filtered dataset) ---
    train_indices, val_indices = _split_indices(len(train_dataset), config.val_split, seed)

    # --- data fraction (training only) ---
    train_indices = _data_fraction_indices(train_indices, config.data_fraction, seed)

    train_sub = Subset(train_dataset, train_indices)
    val_sub = Subset(val_dataset_base, val_indices) if val_indices else test_dataset

    common_loader_kwargs = {
        "batch_size": config.batch_size,
        "num_workers": config.num_workers,
        "pin_memory": pin_memory,
        "persistent_workers": config.num_workers > 0,
    }

    train_loader = DataLoader(train_sub, shuffle=True, **common_loader_kwargs)
    val_loader = DataLoader(val_sub, shuffle=False, **common_loader_kwargs)
    test_loader = DataLoader(test_dataset, shuffle=False, **common_loader_kwargs)
    return train_loader, val_loader, test_loader, spec


class _TaggedDataset(torch.utils.data.Dataset):
    """Wraps a dataset and appends a fixed integer dataset_index to each label.

    Returns (image, (original_label, dataset_index)) so the co-training loop
    can route each batch to the correct classification head.
    """

    def __init__(self, dataset: torch.utils.data.Dataset, dataset_index: int) -> None:
        self._dataset = dataset
        self._dataset_index = dataset_index

    def __len__(self) -> int:
        return len(self._dataset)  # type: ignore[arg-type]

    def __getitem__(self, idx: int) -> tuple:
        image, label = self._dataset[idx]
        return image, (label, self._dataset_index)


def build_co_dataloaders(
    config: DataConfig,
    seed: int,
    pin_memory: bool,
) -> tuple[DataLoader, DataLoader, DataLoader, list[DatasetSpec]]:
    """Build interleaved dataloaders for co-training on multiple datasets.

    Each sample is tagged with its dataset index so the trainer can route it
    to the correct classification head.  Returns loaders and the list of
    DatasetSpec in the same order as config.co_datasets.

    All datasets are resized to the largest native resolution in the group so
    every dataset feeds the model at a consistent input size.
    """
    names = config.co_datasets
    if not names:
        raise ValueError("build_co_dataloaders requires co_datasets to be non-empty.")

    specs = [get_dataset_spec(name) for name in names]
    data_root = Path(config.root)
    for spec in specs:
        require_dataset_available(spec.name, data_root)

    # All datasets in a co-training set are resized to the largest native
    # resolution so every dataset feeds the model at the same input size.
    target_size = max(s.image_size for s in specs)

    train_parts: list[torch.utils.data.Dataset] = []
    val_parts: list[torch.utils.data.Dataset] = []
    test_parts: list[torch.utils.data.Dataset] = []

    for ds_idx, spec in enumerate(specs):
        train_ds = _instantiate_dataset(
            spec,
            data_root,
            train=True,
            transform=build_transforms(spec, train=True, data_config=config, target_size=target_size),
            download=False,
        )
        val_ds_base = _instantiate_dataset(
            spec,
            data_root,
            train=True,
            transform=build_transforms(spec, train=False, target_size=target_size),
            download=False,
        )
        test_ds = _instantiate_dataset(
            spec,
            data_root,
            train=False,
            transform=build_transforms(spec, train=False, target_size=target_size),
            download=False,
        )

        train_indices, val_indices = _split_indices(len(train_ds), config.val_split, seed + ds_idx)

        # --- category subsetting per dataset ---
        n_keep_ds = max(2, int(config.category_fraction * spec.num_classes))
        if n_keep_ds < spec.num_classes:
            # Seeded-random class selection — seed is offset by ds_idx so each
            # dataset in a co-training trial gets its own independent class draw.
            kept_ds = _select_classes(spec.num_classes, n_keep_ds, seed + ds_idx)
            raw_tr = _get_dataset_targets(train_ds)
            raw_va = _get_dataset_targets(val_ds_base)
            raw_te = _get_dataset_targets(test_ds)
            train_mapped = _MappedClassSubset(train_ds, kept_ds, raw_tr)
            # Apply data fraction on the filtered index list directly
            frac_indices = _data_fraction_indices(
                list(range(len(train_mapped))), config.data_fraction, seed + ds_idx
            )
            train_ds_used: torch.utils.data.Dataset = Subset(train_mapped, frac_indices)
            val_mapped = _MappedClassSubset(val_ds_base, kept_ds, raw_va)
            val_ds_used: torch.utils.data.Dataset = (
                val_mapped if len(val_mapped) > 0 else _MappedClassSubset(test_ds, kept_ds, raw_te)
            )
            test_ds_used: torch.utils.data.Dataset = _MappedClassSubset(test_ds, kept_ds, raw_te)
            specs[ds_idx] = replace(spec, num_classes=n_keep_ds)
        else:
            frac_tr = _data_fraction_indices(train_indices, config.data_fraction, seed + ds_idx)
            train_ds_used = Subset(train_ds, frac_tr)
            val_ds_used = Subset(val_ds_base, val_indices) if val_indices else test_ds
            test_ds_used = test_ds

        train_parts.append(_TaggedDataset(train_ds_used, ds_idx))
        val_parts.append(_TaggedDataset(val_ds_used, ds_idx))
        test_parts.append(_TaggedDataset(test_ds_used, ds_idx))

    combined_train = torch.utils.data.ConcatDataset(train_parts)
    combined_val = torch.utils.data.ConcatDataset(val_parts)
    combined_test = torch.utils.data.ConcatDataset(test_parts)

    common_loader_kwargs = {
        "batch_size": config.batch_size,
        "num_workers": config.num_workers,
        "pin_memory": pin_memory,
        "persistent_workers": config.num_workers > 0,
    }

    train_loader = DataLoader(combined_train, shuffle=True, **common_loader_kwargs)
    val_loader = DataLoader(combined_val, shuffle=False, **common_loader_kwargs)
    test_loader = DataLoader(combined_test, shuffle=False, **common_loader_kwargs)
    return train_loader, val_loader, test_loader, specs
