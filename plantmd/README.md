# PlantMD - AI Plant Health Diagnostic System

**Your AI Plant Doctor** - Instant plant health diagnosis with visual stress mapping and treatment recommendations.

Built for the **Gemini 3 Hackathon 2026**

## Features

- **Instant Health Classification** - Upload or capture a plant photo, get healthy/stressed classification with confidence scores
- **Visual Stress Mapping** - AI-powered segmentation highlights stressed areas on leaves
- **AI-Powered Explanations** - Gemini 3 analyzes symptoms, identifies causes, and explains the diagnosis
- **Treatment Recommendations** - Actionable steps to help your plant recover
- **Conversational Follow-up** - Chat with PlantMD about your plant's health

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        PlantMD Web App                          │
│                    (Next.js + TypeScript)                       │
├─────────────────────────────────────────────────────────────────┤
│  📷 Camera/Upload  │  📊 Results Display  │  💬 Chat Interface  │
└────────────────────┴─────────────────────┴──────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                      Python Backend (FastAPI)                    │
├──────────────────────┬──────────────────────────────────────────┤
│  Custom Classifier   │         Gemini 3 Integration             │
│  (PyTorch ViT)       │  • Stress area segmentation              │
│  - Trained on AGM_HS │  • Visual analysis explanation           │
│  - 95%+ accuracy     │  • Treatment recommendations             │
│                      │  • Conversational follow-up              │
└──────────────────────┴──────────────────────────────────────────┘
```

## Tech Stack

### Frontend
- Next.js 14 (App Router)
- TypeScript
- Tailwind CSS
- react-webcam, react-dropzone

### Backend
- FastAPI (Python)
- PyTorch + timm (Vision Transformer)
- Google Gemini 3 API (`gemini-3.8-flash` via the `google-genai` SDK; override with `GEMINI_MODEL`)

### ML Model
- **Architecture**: Vision Transformer (vit_small_patch16_224)
- **Dataset**: AGM_HS (6,127 plant images)
- **Task**: Binary classification (healthy/stressed)
- **Training**: Modal.com GPU cloud

## Quick Start

### 1. Clone and Install

```bash
# Frontend
cd plantmd/frontend
npm install

# Backend
cd plantmd/backend
pip install -r requirements.txt
```

### 2. Configure Environment

```bash
# Backend (.env)
MODEL_PATH=best_model.pth
GEMINI_API_KEY=your_gemini_api_key
```

### 3. Download Trained Model

```bash
cd plantmd/training
modal run train_modal.py --download
mv best_model.pth ../backend/
```

### 4. Run

```bash
# Terminal 1 - Backend
cd plantmd/backend
uvicorn main:app --reload

# Terminal 2 - Frontend
cd plantmd/frontend
npm run dev
```

Visit http://localhost:3000

## Training the Model

Train on Modal.com with GPU:

```bash
cd plantmd/training

# First time: authenticate
modal token new

# Train (20 epochs on T4 GPU)
modal run train_modal.py --epochs 20 --batch-size 32

# Download trained model
modal run train_modal.py --download
```

## Dataset

Using the [AGM_HS Dataset](https://huggingface.co/datasets/deep-plants/AGM_HS) from Hugging Face:
- 6,127 plant images (120x120 RGB)
- 2 classes: healthy (3,798) / stressed (2,329)
- 14 crop types from vertical farming

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/analyze` | POST | Full analysis with classification + Gemini explanation |
| `/classify` | POST | Quick classification only |
| `/chat` | POST | Conversational follow-up |
| `/segment` | POST | Stress area segmentation |
| `/health` | GET | Health check |

## Demo

[Add video link after recording]

## License

MIT

---

Built with ❤️ for the Gemini 3 Hackathon
