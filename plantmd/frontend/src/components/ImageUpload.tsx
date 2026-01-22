'use client';

import { useCallback, useState } from 'react';
import { useDropzone } from 'react-dropzone';
import { Upload, Image as ImageIcon, X } from 'lucide-react';
import { cn } from '@/lib/utils';

interface ImageUploadProps {
  onImageSelect: (file: File) => void;
  isLoading?: boolean;
}

export function ImageUpload({ onImageSelect, isLoading }: ImageUploadProps) {
  const [preview, setPreview] = useState<string | null>(null);

  const onDrop = useCallback((acceptedFiles: File[]) => {
    const file = acceptedFiles[0];
    if (file) {
      const reader = new FileReader();
      reader.onload = () => {
        setPreview(reader.result as string);
      };
      reader.readAsDataURL(file);
      onImageSelect(file);
    }
  }, [onImageSelect]);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      'image/*': ['.png', '.jpg', '.jpeg', '.webp', '.heic', '.heif']
    },
    maxFiles: 1,
    disabled: isLoading,
  });

  const clearPreview = () => {
    setPreview(null);
  };

  if (preview) {
    return (
      <div className="relative w-full max-w-md mx-auto">
        <img
          src={preview}
          alt="Preview"
          className="w-full h-auto rounded-xl shadow-lg"
        />
        {!isLoading && (
          <button
            onClick={clearPreview}
            className="absolute top-2 right-2 p-2 bg-black/50 hover:bg-black/70 rounded-full transition-colors"
          >
            <X className="w-5 h-5 text-white" />
          </button>
        )}
        {isLoading && (
          <div className="absolute inset-0 bg-black/30 rounded-xl flex items-center justify-center">
            <div className="flex flex-col items-center gap-2">
              <div className="animate-spin rounded-full h-10 w-10 border-4 border-white border-t-transparent" />
              <span className="text-white font-medium">Analyzing...</span>
            </div>
          </div>
        )}
      </div>
    );
  }

  return (
    <div
      {...getRootProps()}
      className={cn(
        "w-full max-w-md mx-auto p-8 border-2 border-dashed rounded-xl cursor-pointer transition-all",
        isDragActive
          ? "border-green-500 bg-green-500/10"
          : "border-gray-300 hover:border-green-400 hover:bg-green-50",
        isLoading && "opacity-50 cursor-not-allowed"
      )}
    >
      <input {...getInputProps()} />
      <div className="flex flex-col items-center gap-4 text-center">
        <div className="p-4 bg-green-100 rounded-full">
          {isDragActive ? (
            <ImageIcon className="w-8 h-8 text-green-600" />
          ) : (
            <Upload className="w-8 h-8 text-green-600" />
          )}
        </div>
        <div>
          <p className="text-lg font-medium text-gray-700">
            {isDragActive ? "Drop your plant photo here" : "Upload a plant photo"}
          </p>
          <p className="text-sm text-gray-500 mt-1">
            Drag and drop or click to select
          </p>
        </div>
        <p className="text-xs text-gray-400">
          Supports PNG, JPG, WEBP, HEIC
        </p>
      </div>
    </div>
  );
}
