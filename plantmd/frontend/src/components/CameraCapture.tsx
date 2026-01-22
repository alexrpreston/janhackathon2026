'use client';

import { useRef, useCallback, useState } from 'react';
import Webcam from 'react-webcam';
import { Camera, RotateCcw, Check, X } from 'lucide-react';
import { cn } from '@/lib/utils';

interface CameraCaptureProps {
  onCapture: (file: File) => void;
  onClose: () => void;
}

export function CameraCapture({ onCapture, onClose }: CameraCaptureProps) {
  const webcamRef = useRef<Webcam>(null);
  const [captured, setCaptured] = useState<string | null>(null);
  const [facingMode, setFacingMode] = useState<'user' | 'environment'>('environment');

  const capture = useCallback(() => {
    const imageSrc = webcamRef.current?.getScreenshot();
    if (imageSrc) {
      setCaptured(imageSrc);
    }
  }, []);

  const retake = () => {
    setCaptured(null);
  };

  const confirm = async () => {
    if (captured) {
      // Convert base64 to File
      const res = await fetch(captured);
      const blob = await res.blob();
      const file = new File([blob], 'capture.jpg', { type: 'image/jpeg' });
      onCapture(file);
    }
  };

  const toggleCamera = () => {
    setFacingMode(prev => prev === 'user' ? 'environment' : 'user');
  };

  const videoConstraints = {
    width: 720,
    height: 720,
    facingMode,
  };

  return (
    <div className="fixed inset-0 bg-black z-50 flex flex-col">
      {/* Header */}
      <div className="flex items-center justify-between p-4 bg-black/50">
        <button
          onClick={onClose}
          className="p-2 text-white hover:bg-white/10 rounded-full transition-colors"
        >
          <X className="w-6 h-6" />
        </button>
        <h2 className="text-white font-medium">Take Photo</h2>
        <button
          onClick={toggleCamera}
          className="p-2 text-white hover:bg-white/10 rounded-full transition-colors"
        >
          <RotateCcw className="w-6 h-6" />
        </button>
      </div>

      {/* Camera / Preview */}
      <div className="flex-1 flex items-center justify-center bg-black">
        {captured ? (
          <img
            src={captured}
            alt="Captured"
            className="max-w-full max-h-full object-contain"
          />
        ) : (
          <Webcam
            ref={webcamRef}
            audio={false}
            screenshotFormat="image/jpeg"
            videoConstraints={videoConstraints}
            className="max-w-full max-h-full object-contain"
          />
        )}
      </div>

      {/* Controls */}
      <div className="p-6 bg-black/50 flex items-center justify-center gap-8">
        {captured ? (
          <>
            <button
              onClick={retake}
              className="p-4 bg-gray-600 hover:bg-gray-500 rounded-full text-white transition-colors"
            >
              <RotateCcw className="w-6 h-6" />
            </button>
            <button
              onClick={confirm}
              className="p-5 bg-green-600 hover:bg-green-500 rounded-full text-white transition-colors"
            >
              <Check className="w-8 h-8" />
            </button>
          </>
        ) : (
          <button
            onClick={capture}
            className="p-5 bg-white hover:bg-gray-100 rounded-full transition-colors"
          >
            <Camera className="w-8 h-8 text-gray-800" />
          </button>
        )}
      </div>
    </div>
  );
}
