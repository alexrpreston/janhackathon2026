'use client';

import { useState, useEffect } from 'react';
import { Heart, AlertTriangle, CheckCircle, Info, Leaf, X, ZoomIn, Bot, Sparkles } from 'lucide-react';
import { cn } from '@/lib/utils';
import type { AnalysisResult, StressArea } from '@/lib/api';
import ReactMarkdown from 'react-markdown';

interface ResultsDisplayProps {
  result: AnalysisResult;
  imageUrl: string;
}

export function ResultsDisplay({ result, imageUrl }: ResultsDisplayProps) {
  const isHealthy = result.classification.label === 'healthy';
  const severityColor = getSeverityColor(result.severity);
  const [isFullscreen, setIsFullscreen] = useState(false);

  // Close on escape key
  useEffect(() => {
    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setIsFullscreen(false);
    };
    if (isFullscreen) {
      document.addEventListener('keydown', handleEscape);
      document.body.style.overflow = 'hidden';
    }
    return () => {
      document.removeEventListener('keydown', handleEscape);
      document.body.style.overflow = '';
    };
  }, [isFullscreen]);

  return (
    <>
      {/* Fullscreen Image Modal */}
      {isFullscreen && (
        <div
          className="fixed inset-0 z-50 bg-black/90 flex items-center justify-center p-4"
          onClick={() => setIsFullscreen(false)}
        >
          <button
            className="absolute top-4 right-4 p-2 text-white hover:bg-white/20 rounded-full transition-colors z-10"
            onClick={() => setIsFullscreen(false)}
          >
            <X className="w-8 h-8" />
          </button>
          <div
            className="relative max-w-full max-h-full"
            onClick={(e) => e.stopPropagation()}
          >
            <img
              src={imageUrl}
              alt="Plant full view"
              className="max-w-full max-h-[90vh] object-contain rounded-lg"
            />
            {/* Stress Area Overlays on fullscreen */}
            {result.stress_areas.map((area, idx) => (
              <div
                key={idx}
                className="absolute border-2 border-red-500 bg-red-500/30 rounded pointer-events-none"
                style={{
                  left: `${area.x}%`,
                  top: `${area.y}%`,
                  width: `${area.width}%`,
                  height: `${area.height}%`,
                }}
              />
            ))}
          </div>
        </div>
      )}
    <div className="w-full max-w-2xl mx-auto space-y-6">
      {/* Main Result Card */}
      <div className={cn(
        "rounded-2xl overflow-hidden shadow-lg",
        isHealthy ? "bg-gradient-to-br from-green-50 to-emerald-100" : "bg-gradient-to-br from-amber-50 to-orange-100"
      )}>
        {/* Image with Overlay */}
        <div className="relative group">
          <img
            src={imageUrl}
            alt="Analyzed plant"
            className="w-full h-64 object-cover cursor-pointer transition-opacity group-hover:opacity-90"
            onClick={() => setIsFullscreen(true)}
          />
          {/* Zoom hint */}
          <div className="absolute bottom-4 left-4 px-3 py-1.5 bg-black/50 text-white text-sm rounded-full flex items-center gap-1.5 opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none">
            <ZoomIn className="w-4 h-4" />
            Click to enlarge
          </div>
          {/* Stress Area Overlays */}
          {result.stress_areas.map((area, idx) => (
            <div
              key={idx}
              className="absolute border-2 border-red-500 bg-red-500/20 rounded"
              style={{
                left: `${area.x}%`,
                top: `${area.y}%`,
                width: `${area.width}%`,
                height: `${area.height}%`,
              }}
            />
          ))}
          {/* Status Badge */}
          <div className={cn(
            "absolute top-4 right-4 px-4 py-2 rounded-full font-semibold flex items-center gap-2",
            isHealthy ? "bg-green-500 text-white" : "bg-amber-500 text-white"
          )}>
            {isHealthy ? (
              <>
                <CheckCircle className="w-5 h-5" />
                Healthy
              </>
            ) : (
              <>
                <AlertTriangle className="w-5 h-5" />
                Stressed
              </>
            )}
          </div>
        </div>

      </div>

      {/* Model Prediction Section */}
      <div className="bg-white rounded-2xl shadow-lg p-6">
        <div className="flex items-center gap-2 mb-4">
          <Bot className="w-5 h-5 text-blue-600" />
          <h3 className="font-semibold text-gray-800">Model Prediction</h3>
          <span className="text-xs text-gray-400 ml-auto">ViT Classifier</span>
        </div>

        <div className="flex items-center gap-4 mb-4">
          {/* Status Badge */}
          <div className={cn(
            "px-4 py-2 rounded-full font-semibold flex items-center gap-2",
            isHealthy ? "bg-green-500 text-white" : "bg-amber-500 text-white"
          )}>
            {isHealthy ? (
              <>
                <CheckCircle className="w-5 h-5" />
                Healthy
              </>
            ) : (
              <>
                <AlertTriangle className="w-5 h-5" />
                Stressed
              </>
            )}
          </div>
          <div>
            <p className="text-sm text-gray-500">Confidence</p>
            <p className="text-xl font-bold text-gray-800">
              {result.classification.confidence.toFixed(1)}%
            </p>
          </div>
        </div>

        {/* Probability Bars */}
        <div className="space-y-3 pt-3 border-t">
          <ProbabilityBar
            label="Healthy"
            probability={result.classification.probabilities.healthy}
            color="bg-green-500"
          />
          <ProbabilityBar
            label="Stressed"
            probability={result.classification.probabilities.stressed}
            color="bg-amber-500"
          />
        </div>
      </div>

      {/* Claude Analysis Section */}
      <div className="bg-white rounded-2xl shadow-lg p-6 space-y-6">
        <div className="flex items-center gap-2">
          <Sparkles className="w-5 h-5 text-purple-600" />
          <h3 className="font-semibold text-gray-800">Claude Analysis</h3>
          <span className="text-xs text-gray-400 ml-auto">Powered by Claude</span>
        </div>

        {/* Primary Diagnosis */}
        {result.diagnosis && result.diagnosis !== "Unknown" && (
          <section className="bg-purple-50 border border-purple-200 rounded-xl p-4">
            <p className="text-sm text-purple-600 mb-1">Primary Diagnosis</p>
            <p className="text-xl font-bold text-purple-800">{result.diagnosis}</p>
            {result.diagnosis_category && result.diagnosis_category !== "Unknown" && (
              <span className="inline-block mt-2 px-3 py-1 bg-purple-100 text-purple-700 text-sm rounded-full">
                {result.diagnosis_category}
              </span>
            )}
          </section>
        )}

        {/* Severity */}
        <section className="bg-gray-50 rounded-xl p-4">
          <div className="flex items-center justify-between mb-2">
            <p className="text-sm text-gray-600">Severity Assessment</p>
            <div className="flex items-center gap-2">
              <span className={cn("text-xl font-bold", severityColor)}>
                {result.severity}/10
              </span>
              <span className="text-sm text-gray-500">
                {result.severity_description}
              </span>
            </div>
          </div>
          <div className="h-2 bg-gray-200 rounded-full overflow-hidden">
            <div
              className={cn(
                "h-full transition-all duration-500",
                result.severity <= 3 ? "bg-green-500" :
                result.severity <= 6 ? "bg-amber-500" : "bg-red-500"
              )}
              style={{ width: `${result.severity * 10}%` }}
            />
          </div>
        </section>

        {/* Observations */}
        <section>
          <div className="flex items-center gap-2 mb-3">
            <Leaf className="w-5 h-5 text-green-600" />
            <h3 className="font-semibold text-gray-800">Observations</h3>
          </div>
          <div className="text-gray-600 leading-relaxed prose prose-sm max-w-none prose-headings:text-gray-800 prose-p:text-gray-600 prose-li:text-gray-600 prose-strong:text-gray-700">
            <ReactMarkdown>{result.analysis.observations}</ReactMarkdown>
          </div>
        </section>

        {/* Stress Indicators */}
        {result.analysis.indicators.length > 0 && (
          <section>
            <div className="flex items-center gap-2 mb-3">
              <AlertTriangle className="w-5 h-5 text-amber-600" />
              <h3 className="font-semibold text-gray-800">Stress Indicators</h3>
            </div>
            <ul className="space-y-2">
              {result.analysis.indicators.map((indicator, idx) => (
                <li key={idx} className="flex items-start gap-2 text-gray-600">
                  <span className="w-2 h-2 rounded-full bg-amber-500 mt-2 shrink-0" />
                  {indicator}
                </li>
              ))}
            </ul>
          </section>
        )}

        {/* How This Spreads */}
        {result.analysis.causes.length > 0 && (
          <section>
            <div className="flex items-center gap-2 mb-3">
              <Info className="w-5 h-5 text-blue-600" />
              <h3 className="font-semibold text-gray-800">How This Spreads</h3>
            </div>
            <ul className="space-y-2">
              {result.analysis.causes.map((cause, idx) => (
                <li key={idx} className="flex items-start gap-2 text-gray-600">
                  <span className="w-2 h-2 rounded-full bg-blue-500 mt-2 shrink-0" />
                  {cause}
                </li>
              ))}
            </ul>
          </section>
        )}

        {/* Treatment Recommendations */}
        <section className="pt-4 border-t">
          <div className="flex items-center gap-2 mb-3">
            <Heart className="w-5 h-5 text-red-500" />
            <h3 className="font-semibold text-gray-800">Treatment Plan</h3>
          </div>
          <div className="bg-green-50 rounded-xl p-4">
            <div className="text-gray-700 leading-relaxed prose prose-sm max-w-none prose-headings:text-gray-800 prose-p:text-gray-700 prose-li:text-gray-700 prose-strong:text-gray-800">
              <ReactMarkdown>{result.treatment}</ReactMarkdown>
            </div>
          </div>
        </section>
      </div>

    </div>
    </>
  );
}

function ProbabilityBar({
  label,
  probability,
  color,
}: {
  label: string;
  probability: number;
  color: string;
}) {
  return (
    <div>
      <div className="flex justify-between text-sm mb-1">
        <span className="text-gray-600">{label}</span>
        <span className="font-medium text-gray-800">{probability.toFixed(1)}%</span>
      </div>
      <div className="h-2 bg-gray-200 rounded-full overflow-hidden">
        <div
          className={cn("h-full transition-all duration-500", color)}
          style={{ width: `${probability}%` }}
        />
      </div>
    </div>
  );
}

function getSeverityColor(severity: number): string {
  if (severity <= 2) return "text-green-600";
  if (severity <= 4) return "text-lime-600";
  if (severity <= 6) return "text-amber-600";
  if (severity <= 8) return "text-orange-600";
  return "text-red-600";
}
