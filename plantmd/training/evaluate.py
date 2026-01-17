"""
Evaluation and inference utilities for PlantMD classifier.
"""
import argparse
from pathlib import Path

import torch
import torch.nn.functional as F
from torchvision import transforms
from PIL import Image
import timm
import numpy as np


class PlantMDClassifier:
    """PlantMD classifier for inference."""

    LABELS = ["healthy", "stressed"]

    def __init__(self, checkpoint_path: str, device: str = None):
        """Load model from checkpoint."""
        self.device = torch.device(
            device if device else
            ("cuda" if torch.cuda.is_available() else
             "mps" if torch.backends.mps.is_available() else "cpu")
        )

        # Load checkpoint
        checkpoint = torch.load(checkpoint_path, map_location=self.device, weights_only=False)
        model_name = checkpoint.get("model_name", "vit_small_patch16_224")
        image_size = checkpoint.get("image_size", 224)

        # Create model
        self.model = timm.create_model(model_name, pretrained=False, num_classes=2)
        self.model.load_state_dict(checkpoint["model_state_dict"])
        self.model = self.model.to(self.device)
        self.model.eval()

        # Setup transforms
        self.transform = transforms.Compose([
            transforms.Resize((image_size, image_size)),
            transforms.ToTensor(),
            transforms.Normalize(
                mean=[0.485, 0.456, 0.406],
                std=[0.229, 0.224, 0.225]
            ),
        ])

        print(f"Model loaded from {checkpoint_path}")
        print(f"Device: {self.device}")
        print(f"Validation accuracy: {checkpoint.get('val_acc', 'N/A'):.2f}%")

    def predict(self, image_path: str) -> dict:
        """
        Predict plant health from an image.

        Returns:
            dict with 'label', 'confidence', and 'probabilities'
        """
        # Load and preprocess image
        image = Image.open(image_path).convert("RGB")
        input_tensor = self.transform(image).unsqueeze(0).to(self.device)

        # Inference
        with torch.no_grad():
            outputs = self.model(input_tensor)
            probabilities = F.softmax(outputs, dim=1).squeeze().cpu().numpy()

        predicted_idx = int(np.argmax(probabilities))
        predicted_label = self.LABELS[predicted_idx]
        confidence = float(probabilities[predicted_idx]) * 100

        return {
            "label": predicted_label,
            "confidence": confidence,
            "probabilities": {
                "healthy": float(probabilities[0]) * 100,
                "stressed": float(probabilities[1]) * 100
            }
        }

    def predict_batch(self, image_paths: list) -> list:
        """Predict for multiple images."""
        return [self.predict(path) for path in image_paths]


def export_for_inference(checkpoint_path: str, output_path: str = None):
    """
    Export model for inference (removes optimizer state, etc.)
    """
    checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=False)

    inference_checkpoint = {
        "model_state_dict": checkpoint["model_state_dict"],
        "model_name": checkpoint.get("model_name", "vit_small_patch16_224"),
        "image_size": checkpoint.get("image_size", 224),
        "val_acc": checkpoint.get("val_acc"),
        "labels": ["healthy", "stressed"]
    }

    if output_path is None:
        output_path = checkpoint_path.replace(".pth", "_inference.pth")

    torch.save(inference_checkpoint, output_path)
    print(f"Inference model saved to: {output_path}")

    # Print file size
    size_mb = Path(output_path).stat().st_size / (1024 * 1024)
    print(f"Model size: {size_mb:.2f} MB")

    return output_path


def main():
    parser = argparse.ArgumentParser(description="Evaluate PlantMD classifier")
    parser.add_argument("--checkpoint", type=str, required=True,
                        help="Path to model checkpoint")
    parser.add_argument("--image", type=str,
                        help="Path to image for prediction")
    parser.add_argument("--export", action="store_true",
                        help="Export model for inference")

    args = parser.parse_args()

    if args.export:
        export_for_inference(args.checkpoint)
    elif args.image:
        classifier = PlantMDClassifier(args.checkpoint)
        result = classifier.predict(args.image)
        print(f"\nPrediction for: {args.image}")
        print(f"  Label: {result['label']}")
        print(f"  Confidence: {result['confidence']:.2f}%")
        print(f"  Probabilities:")
        print(f"    Healthy: {result['probabilities']['healthy']:.2f}%")
        print(f"    Stressed: {result['probabilities']['stressed']:.2f}%")
    else:
        print("Please specify --image for prediction or --export to export model")


if __name__ == "__main__":
    main()
