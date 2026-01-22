"""
PlantMD Classifier - loads trained model for inference.
"""
import torch
import torch.nn.functional as F
from torchvision import transforms
from PIL import Image
import timm


class PlantMDClassifier:
    """Plant health classifier using trained ViT model."""

    LABELS = ["healthy", "stressed"]

    def __init__(self, checkpoint_path: str, device: str = None):
        """Load model from checkpoint."""
        self.device = torch.device(
            device if device else
            ("cuda" if torch.cuda.is_available() else
             "mps" if torch.backends.mps.is_available() else "cpu")
        )

        # Load checkpoint
        checkpoint = torch.load(
            checkpoint_path,
            map_location=self.device,
            weights_only=False
        )

        # Get model config
        model_name = checkpoint.get("model_name", "vit_small_patch16_224")
        self.image_size = checkpoint.get("image_size", 224)

        # Create and load model
        self.model = timm.create_model(model_name, pretrained=False, num_classes=2)
        self.model.load_state_dict(checkpoint["model_state_dict"])
        self.model = self.model.to(self.device)
        self.model.eval()

        # Setup transforms
        self.transform = transforms.Compose([
            transforms.Resize((self.image_size, self.image_size)),
            transforms.ToTensor(),
            transforms.Normalize(
                mean=[0.485, 0.456, 0.406],
                std=[0.229, 0.224, 0.225]
            ),
        ])

        # Log info
        val_acc = checkpoint.get("val_acc", "N/A")
        print(f"PlantMD Classifier loaded:")
        print(f"  Model: {model_name}")
        print(f"  Device: {self.device}")
        print(f"  Validation accuracy: {val_acc:.2f}%" if isinstance(val_acc, float) else f"  Validation accuracy: {val_acc}")

    def predict_from_pil(self, image: Image.Image) -> dict:
        """
        Predict plant health from PIL Image.

        Args:
            image: PIL Image object (RGB)

        Returns:
            dict with 'label', 'confidence', and 'probabilities'
        """
        # Ensure RGB
        if image.mode != "RGB":
            image = image.convert("RGB")

        # Transform and predict
        input_tensor = self.transform(image).unsqueeze(0).to(self.device)

        with torch.no_grad():
            outputs = self.model(input_tensor)
            # Temperature scaling to calibrate overconfident predictions
            temperature = 2.0  # Higher = softer probabilities (1.0 = no change)
            probabilities = F.softmax(outputs / temperature, dim=1).squeeze().cpu().numpy()

        predicted_idx = int(probabilities.argmax())
        predicted_label = self.LABELS[predicted_idx]
        confidence = float(probabilities[predicted_idx]) * 100

        return {
            "label": predicted_label,
            "confidence": round(confidence, 2),
            "probabilities": {
                "healthy": round(float(probabilities[0]) * 100, 2),
                "stressed": round(float(probabilities[1]) * 100, 2)
            }
        }

    def predict_from_path(self, image_path: str) -> dict:
        """Predict from image file path."""
        image = Image.open(image_path).convert("RGB")
        return self.predict_from_pil(image)

    def predict_batch(self, images: list[Image.Image]) -> list[dict]:
        """Predict for multiple images."""
        return [self.predict_from_pil(img) for img in images]
