"""
Modal-based training script for PlantMD classifier.
Run with: modal run train_modal.py
"""
import modal

# Create Modal app
app = modal.App("plantmd-training")

# Create image with all dependencies
training_image = modal.Image.debian_slim(python_version="3.11").pip_install(
    "torch",
    "torchvision",
    "timm",
    "pillow",
    "pandas",
    "scikit-learn",
    "tqdm",
    "numpy",
    "datasets",
    "huggingface_hub",
)

# Volume for storing checkpoints
volume = modal.Volume.from_name("plantmd-checkpoints", create_if_missing=True)


@app.function(
    image=training_image,
    gpu="T4",  # Use T4 GPU (cost-effective)
    timeout=3600,  # 1 hour timeout
    volumes={"/checkpoints": volume},
)
def train_model(
    model_name: str = "vit_small_patch16_224",
    batch_size: int = 32,
    epochs: int = 20,
    learning_rate: float = 1e-4,
    image_size: int = 224,
):
    """Train the PlantMD classifier on Modal GPU."""
    import os
    from pathlib import Path
    from datetime import datetime
    import json

    import torch
    import torch.nn as nn
    import torch.optim as optim
    from torch.optim.lr_scheduler import CosineAnnealingLR
    from torch.utils.data import Dataset, DataLoader
    from torchvision import transforms
    from PIL import Image
    from tqdm import tqdm
    import timm
    from sklearn.metrics import classification_report, confusion_matrix
    from sklearn.model_selection import train_test_split
    import numpy as np
    from datasets import load_dataset

    # Set device
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Using device: {device}")
    if torch.cuda.is_available():
        print(f"GPU: {torch.cuda.get_device_name(0)}")

    # Load dataset from Hugging Face
    print("\nLoading AGM_HS dataset from Hugging Face...")
    hf_dataset = load_dataset("deep-plants/AGM_HS", split="train")
    print(f"Dataset loaded: {len(hf_dataset)} samples")

    # Prepare data
    images = []
    labels = []
    for item in tqdm(hf_dataset, desc="Processing images"):
        images.append(item['image'])
        labels.append(item['label'])

    # Split dataset
    train_images, val_images, train_labels, val_labels = train_test_split(
        images, labels, test_size=0.2, random_state=42, stratify=labels
    )
    print(f"Train: {len(train_images)}, Val: {len(val_images)}")

    # Define transforms
    train_transform = transforms.Compose([
        transforms.Resize((image_size, image_size)),
        transforms.RandomHorizontalFlip(p=0.5),
        transforms.RandomVerticalFlip(p=0.5),
        transforms.RandomRotation(degrees=15),
        transforms.ColorJitter(brightness=0.2, contrast=0.2, saturation=0.2),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
    ])

    val_transform = transforms.Compose([
        transforms.Resize((image_size, image_size)),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
    ])

    # Custom dataset class
    class PlantDataset(Dataset):
        LABEL_TO_IDX = {"healthy": 0, "stressed": 1}

        def __init__(self, images, labels, transform):
            self.images = images
            self.labels = labels
            self.transform = transform

        def __len__(self):
            return len(self.images)

        def __getitem__(self, idx):
            image = self.images[idx].convert("RGB")
            label = self.LABEL_TO_IDX[self.labels[idx]]
            if self.transform:
                image = self.transform(image)
            return image, label

    # Create dataloaders
    train_dataset = PlantDataset(train_images, train_labels, train_transform)
    val_dataset = PlantDataset(val_images, val_labels, val_transform)

    train_loader = DataLoader(train_dataset, batch_size=batch_size, shuffle=True, num_workers=4, pin_memory=True)
    val_loader = DataLoader(val_dataset, batch_size=batch_size, shuffle=False, num_workers=4, pin_memory=True)

    # Create model
    print(f"\nCreating model: {model_name}")
    model = timm.create_model(model_name, pretrained=True, num_classes=2)
    model = model.to(device)

    # Loss and optimizer
    criterion = nn.CrossEntropyLoss()
    optimizer = optim.AdamW(model.parameters(), lr=learning_rate, weight_decay=0.01)
    scheduler = CosineAnnealingLR(optimizer, T_max=epochs, eta_min=1e-6)

    # Training history
    history = {"train_loss": [], "train_acc": [], "val_loss": [], "val_acc": []}
    best_acc = 0.0

    print(f"\nStarting training for {epochs} epochs...")
    print("=" * 60)

    for epoch in range(epochs):
        # Training phase
        model.train()
        running_loss = 0.0
        correct = 0
        total = 0

        pbar = tqdm(train_loader, desc=f"Epoch {epoch+1}/{epochs} [Train]")
        for images_batch, labels_batch in pbar:
            images_batch, labels_batch = images_batch.to(device), labels_batch.to(device)

            optimizer.zero_grad()
            outputs = model(images_batch)
            loss = criterion(outputs, labels_batch)
            loss.backward()
            optimizer.step()

            running_loss += loss.item()
            _, predicted = outputs.max(1)
            total += labels_batch.size(0)
            correct += predicted.eq(labels_batch).sum().item()

            pbar.set_postfix({"loss": f"{loss.item():.4f}", "acc": f"{100.*correct/total:.2f}%"})

        train_loss = running_loss / len(train_loader)
        train_acc = 100. * correct / total

        # Validation phase
        model.eval()
        running_loss = 0.0
        correct = 0
        total = 0
        all_preds = []
        all_labels = []

        with torch.no_grad():
            pbar = tqdm(val_loader, desc=f"Epoch {epoch+1}/{epochs} [Val]")
            for images_batch, labels_batch in pbar:
                images_batch, labels_batch = images_batch.to(device), labels_batch.to(device)

                outputs = model(images_batch)
                loss = criterion(outputs, labels_batch)

                running_loss += loss.item()
                _, predicted = outputs.max(1)
                total += labels_batch.size(0)
                correct += predicted.eq(labels_batch).sum().item()

                all_preds.extend(predicted.cpu().numpy())
                all_labels.extend(labels_batch.cpu().numpy())

                pbar.set_postfix({"loss": f"{loss.item():.4f}", "acc": f"{100.*correct/total:.2f}%"})

        val_loss = running_loss / len(val_loader)
        val_acc = 100. * correct / total

        scheduler.step()

        # Log results
        history["train_loss"].append(train_loss)
        history["train_acc"].append(train_acc)
        history["val_loss"].append(val_loss)
        history["val_acc"].append(val_acc)

        print(f"\nEpoch {epoch+1}/{epochs}")
        print(f"  Train Loss: {train_loss:.4f}, Train Acc: {train_acc:.2f}%")
        print(f"  Val Loss: {val_loss:.4f}, Val Acc: {val_acc:.2f}%")

        # Save best model
        if val_acc > best_acc:
            best_acc = val_acc
            checkpoint = {
                "epoch": epoch,
                "model_state_dict": model.state_dict(),
                "optimizer_state_dict": optimizer.state_dict(),
                "val_acc": val_acc,
                "val_loss": val_loss,
                "model_name": model_name,
                "image_size": image_size,
                "labels": ["healthy", "stressed"]
            }
            torch.save(checkpoint, "/checkpoints/best_model.pth")
            print(f"  New best model saved! (acc: {val_acc:.2f}%)")

    print("\n" + "=" * 60)
    print("Training completed!")
    print(f"Best validation accuracy: {best_acc:.2f}%")

    # Final evaluation
    print("\nClassification Report:")
    print(classification_report(all_labels, all_preds, target_names=["healthy", "stressed"]))

    # Save history
    with open("/checkpoints/history.json", "w") as f:
        json.dump(history, f, indent=2)

    # Commit volume changes
    volume.commit()

    return {"best_accuracy": best_acc, "epochs_trained": epochs, "model_name": model_name}


@app.function(
    image=training_image,
    volumes={"/checkpoints": volume},
)
def download_model():
    """Download the trained model from Modal volume."""
    import os

    model_path = "/checkpoints/best_model.pth"
    if os.path.exists(model_path):
        with open(model_path, "rb") as f:
            return f.read()
    return None


@app.local_entrypoint()
def main(
    epochs: int = 20,
    batch_size: int = 32,
    model_name: str = "vit_small_patch16_224",
    download: bool = False,
):
    """Main entry point for Modal training."""
    if download:
        print("Downloading trained model...")
        model_bytes = download_model.remote()
        if model_bytes:
            with open("best_model.pth", "wb") as f:
                f.write(model_bytes)
            print("Model saved to best_model.pth")
        else:
            print("No model found. Train first with: modal run train_modal.py")
    else:
        print(f"Starting training on Modal...")
        print(f"  Model: {model_name}")
        print(f"  Epochs: {epochs}")
        print(f"  Batch size: {batch_size}")

        result = train_model.remote(
            model_name=model_name,
            batch_size=batch_size,
            epochs=epochs,
        )

        print(f"\nTraining complete!")
        print(f"Results: {result}")
        print("\nTo download the model, run: modal run train_modal.py --download")
