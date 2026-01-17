"""
AGM_HS Dataset loader for PyTorch training.
"""
import os
from pathlib import Path
from typing import Optional, Tuple, List
import torch
from torch.utils.data import Dataset, DataLoader
from torchvision import transforms
from PIL import Image
import pandas as pd
from sklearn.model_selection import train_test_split


class AGMHSDataset(Dataset):
    """Dataset class for AGM_HS plant health classification."""

    LABEL_TO_IDX = {"healthy": 0, "stressed": 1}
    IDX_TO_LABEL = {0: "healthy", 1: "stressed"}

    def __init__(
        self,
        image_paths: List[str],
        labels: List[str],
        transform: Optional[transforms.Compose] = None
    ):
        self.image_paths = image_paths
        self.labels = labels
        self.transform = transform

    def __len__(self) -> int:
        return len(self.image_paths)

    def __getitem__(self, idx: int) -> Tuple[torch.Tensor, int]:
        image_path = self.image_paths[idx]
        label = self.labels[idx]

        # Load image
        image = Image.open(image_path).convert("RGB")

        # Apply transforms
        if self.transform:
            image = self.transform(image)

        # Convert label to index
        label_idx = self.LABEL_TO_IDX[label]

        return image, label_idx


def get_transforms(image_size: int = 224, is_training: bool = True) -> transforms.Compose:
    """Get image transforms for training or validation."""

    if is_training:
        return transforms.Compose([
            transforms.Resize((image_size, image_size)),
            transforms.RandomHorizontalFlip(p=0.5),
            transforms.RandomVerticalFlip(p=0.5),
            transforms.RandomRotation(degrees=15),
            transforms.ColorJitter(brightness=0.2, contrast=0.2, saturation=0.2),
            transforms.ToTensor(),
            transforms.Normalize(
                mean=[0.485, 0.456, 0.406],
                std=[0.229, 0.224, 0.225]
            ),
        ])
    else:
        return transforms.Compose([
            transforms.Resize((image_size, image_size)),
            transforms.ToTensor(),
            transforms.Normalize(
                mean=[0.485, 0.456, 0.406],
                std=[0.229, 0.224, 0.225]
            ),
        ])


def load_dataset_from_folder(
    data_dir: str,
    test_size: float = 0.2,
    random_state: int = 42
) -> Tuple[List[str], List[str], List[str], List[str]]:
    """
    Load image paths and labels from folder structure:
    data_dir/
        healthy/
            image1.png
            ...
        stressed/
            image1.png
            ...
    """
    image_paths = []
    labels = []

    data_path = Path(data_dir)

    for label in ["healthy", "stressed"]:
        label_dir = data_path / "images" / label
        if label_dir.exists():
            for img_file in label_dir.glob("*.png"):
                image_paths.append(str(img_file))
                labels.append(label)

    # Split into train and validation
    train_paths, val_paths, train_labels, val_labels = train_test_split(
        image_paths,
        labels,
        test_size=test_size,
        random_state=random_state,
        stratify=labels
    )

    return train_paths, val_paths, train_labels, val_labels


def create_dataloaders(
    data_dir: str,
    batch_size: int = 32,
    image_size: int = 224,
    num_workers: int = 4,
    test_size: float = 0.2
) -> Tuple[DataLoader, DataLoader]:
    """Create training and validation dataloaders."""

    # Load paths and labels
    train_paths, val_paths, train_labels, val_labels = load_dataset_from_folder(
        data_dir, test_size=test_size
    )

    print(f"Training samples: {len(train_paths)}")
    print(f"Validation samples: {len(val_paths)}")
    print(f"Training class distribution:")
    print(f"  Healthy: {train_labels.count('healthy')}")
    print(f"  Stressed: {train_labels.count('stressed')}")

    # Create datasets
    train_dataset = AGMHSDataset(
        train_paths,
        train_labels,
        transform=get_transforms(image_size, is_training=True)
    )

    val_dataset = AGMHSDataset(
        val_paths,
        val_labels,
        transform=get_transforms(image_size, is_training=False)
    )

    # Create dataloaders
    train_loader = DataLoader(
        train_dataset,
        batch_size=batch_size,
        shuffle=True,
        num_workers=num_workers,
        pin_memory=True
    )

    val_loader = DataLoader(
        val_dataset,
        batch_size=batch_size,
        shuffle=False,
        num_workers=num_workers,
        pin_memory=True
    )

    return train_loader, val_loader


if __name__ == "__main__":
    # Test dataset loading
    data_dir = "../agm_hs_dataset"
    train_loader, val_loader = create_dataloaders(data_dir, batch_size=32)

    # Test a batch
    images, labels = next(iter(train_loader))
    print(f"\nBatch shape: {images.shape}")
    print(f"Labels: {labels}")
