/**
 * PlantMD API client
 */

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

export interface ClassificationResult {
  label: string;
  confidence: number;
  probabilities: {
    healthy: number;
    stressed: number;
  };
}

export interface StressArea {
  x: number;
  y: number;
  width: number;
  height: number;
  confidence: number;
}

export interface AnalysisResult {
  classification: ClassificationResult;
  analysis: {
    observations: string;
    indicators: string[];
    causes: string[];
  };
  stress_areas: StressArea[];
  treatment: string;
  severity: number;
  severity_description: string;
  diagnosis: string;
  diagnosis_category: string;
}

export interface ChatResponse {
  response: string;
}

export async function analyzeImage(file: File): Promise<AnalysisResult> {
  const formData = new FormData();
  formData.append('file', file);

  const response = await fetch(`${API_URL}/analyze`, {
    method: 'POST',
    body: formData,
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.detail || 'Analysis failed');
  }

  return response.json();
}

export async function classifyImage(file: File): Promise<ClassificationResult> {
  const formData = new FormData();
  formData.append('file', file);

  const response = await fetch(`${API_URL}/classify`, {
    method: 'POST',
    body: formData,
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.detail || 'Classification failed');
  }

  return response.json();
}

export async function sendChatMessage(
  message: string,
  imageBase64?: string,
  context?: Record<string, unknown>
): Promise<ChatResponse> {
  const response = await fetch(`${API_URL}/chat`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      message,
      image_base64: imageBase64,
      context,
    }),
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.detail || 'Chat failed');
  }

  return response.json();
}

export async function healthCheck(): Promise<{ status: string; message: string }> {
  const response = await fetch(`${API_URL}/health`);
  return response.json();
}
