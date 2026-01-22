'use client';

import { useState } from 'react';
import { Camera, Leaf, Sparkles, MessageCircle, Github } from 'lucide-react';
import { ImageUpload } from '@/components/ImageUpload';
import { CameraCapture } from '@/components/CameraCapture';
import { ResultsDisplay } from '@/components/ResultsDisplay';
import { ChatInterface } from '@/components/ChatInterface';
import { analyzeImage, type AnalysisResult } from '@/lib/api';
import { cn } from '@/lib/utils';

type ViewState = 'home' | 'camera' | 'analyzing' | 'results';

export default function Home() {
  const [view, setView] = useState<ViewState>('home');
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [imageUrl, setImageUrl] = useState<string>('');
  const [imageBase64, setImageBase64] = useState<string>('');
  const [result, setResult] = useState<AnalysisResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);

  const handleImageSelect = async (file: File) => {
    setSelectedFile(file);
    setError(null);

    // Create preview URL
    const url = URL.createObjectURL(file);
    setImageUrl(url);

    // Convert to base64 for chat
    const reader = new FileReader();
    reader.onload = () => {
      const base64 = (reader.result as string).split(',')[1];
      setImageBase64(base64);
    };
    reader.readAsDataURL(file);

    // Analyze
    setIsLoading(true);
    setView('analyzing');

    try {
      const analysisResult = await analyzeImage(file);
      setResult(analysisResult);
      setView('results');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Analysis failed');
      setView('home');
    } finally {
      setIsLoading(false);
    }
  };

  const handleCameraCapture = (file: File) => {
    setView('home');
    handleImageSelect(file);
  };

  const resetApp = () => {
    setView('home');
    setSelectedFile(null);
    setImageUrl('');
    setImageBase64('');
    setResult(null);
    setError(null);
  };

  // Camera view
  if (view === 'camera') {
    return (
      <CameraCapture
        onCapture={handleCameraCapture}
        onClose={() => setView('home')}
      />
    );
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-green-50 via-white to-emerald-50">
      {/* Header */}
      <header className="sticky top-0 z-40 bg-white/80 backdrop-blur-md border-b border-green-100">
        <div className="max-w-6xl mx-auto px-4 py-4 flex items-center justify-between">
          <button onClick={resetApp} className="flex items-center gap-2">
            <div className="w-10 h-10 bg-gradient-to-br from-green-500 to-emerald-600 rounded-xl flex items-center justify-center">
              <Leaf className="w-6 h-6 text-white" />
            </div>
            <span className="text-xl font-bold text-gray-800">PlantMD</span>
          </button>
          <div className="flex items-center gap-2 text-sm text-gray-500">
            <Sparkles className="w-4 h-4 text-amber-500" />
            Powered by Gemini 3
          </div>
        </div>
      </header>

      <main className="max-w-6xl mx-auto px-4 py-8">
        {/* Hero Section */}
        {view === 'home' && !isLoading && (
          <div className="text-center mb-12">
            <h1 className="text-4xl md:text-5xl font-bold text-gray-800 mb-4">
              Your AI Plant Doctor
            </h1>
            <p className="text-lg text-gray-600 max-w-xl mx-auto">
              Upload a photo of your plant and get instant health diagnosis,
              stress detection, and treatment recommendations.
            </p>
          </div>
        )}

        {/* Error Message */}
        {error && (
          <div className="mb-8 p-4 bg-red-50 border border-red-200 rounded-xl text-red-700 text-center">
            {error}
          </div>
        )}

        {/* Main Content */}
        {view === 'home' && (
          <div className="space-y-8">
            {/* Upload Section */}
            <ImageUpload onImageSelect={handleImageSelect} isLoading={isLoading} />

            {/* OR Divider */}
            <div className="flex items-center gap-4 max-w-md mx-auto">
              <div className="flex-1 h-px bg-gray-200" />
              <span className="text-sm text-gray-400">or</span>
              <div className="flex-1 h-px bg-gray-200" />
            </div>

            {/* Camera Button */}
            <div className="text-center">
              <button
                onClick={() => setView('camera')}
                className="inline-flex items-center gap-2 px-6 py-3 bg-gray-800 hover:bg-gray-700 text-white rounded-full font-medium transition-colors"
              >
                <Camera className="w-5 h-5" />
                Take Photo
              </button>
            </div>

            {/* Features */}
            <div className="grid md:grid-cols-3 gap-6 mt-16">
              <FeatureCard
                icon={<Leaf className="w-6 h-6" />}
                title="Health Detection"
                description="Instantly classify your plant as healthy or stressed with AI-powered analysis"
              />
              <FeatureCard
                icon={<Sparkles className="w-6 h-6" />}
                title="Visual Mapping"
                description="See exactly which areas of your plant show signs of stress"
              />
              <FeatureCard
                icon={<MessageCircle className="w-6 h-6" />}
                title="AI Chat"
                description="Ask follow-up questions and get personalized care recommendations"
              />
            </div>
          </div>
        )}

        {/* Analyzing State */}
        {view === 'analyzing' && (
          <div className="flex flex-col items-center justify-center py-16">
            <div className="relative">
              {imageUrl && (
                <img
                  src={imageUrl}
                  alt="Analyzing"
                  className="w-64 h-64 object-cover rounded-2xl shadow-lg"
                />
              )}
              <div className="absolute inset-0 bg-black/40 rounded-2xl flex items-center justify-center">
                <div className="text-center text-white">
                  <div className="animate-spin rounded-full h-12 w-12 border-4 border-white border-t-transparent mx-auto mb-4" />
                  <p className="font-medium">Analyzing your plant...</p>
                  <p className="text-sm text-white/80">This may take a moment</p>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Results View */}
        {view === 'results' && result && (
          <div className="space-y-8">
            {/* Back Button */}
            <button
              onClick={resetApp}
              className="text-green-600 hover:text-green-700 font-medium flex items-center gap-1"
            >
              ← Analyze another plant
            </button>

            {/* Results Grid */}
            <div className="grid lg:grid-cols-2 gap-8">
              <ResultsDisplay result={result} imageUrl={imageUrl} />
              <ChatInterface context={result} imageBase64={imageBase64} />
            </div>
          </div>
        )}
      </main>

      {/* Footer */}
      <footer className="mt-16 py-8 border-t border-gray-100">
        <div className="max-w-6xl mx-auto px-4 text-center text-sm text-gray-500">
          <p>Built for the Gemini 3 Hackathon 2026</p>
          <p className="mt-1">
            Powered by Vision Transformer + Google Gemini 3
          </p>
        </div>
      </footer>
    </div>
  );
}

function FeatureCard({
  icon,
  title,
  description,
}: {
  icon: React.ReactNode;
  title: string;
  description: string;
}) {
  return (
    <div className="p-6 bg-white rounded-2xl shadow-sm border border-gray-100 hover:shadow-md transition-shadow">
      <div className="w-12 h-12 bg-green-100 rounded-xl flex items-center justify-center text-green-600 mb-4">
        {icon}
      </div>
      <h3 className="font-semibold text-gray-800 mb-2">{title}</h3>
      <p className="text-sm text-gray-600">{description}</p>
    </div>
  );
}
