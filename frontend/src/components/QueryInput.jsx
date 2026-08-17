import React, { useState, useRef } from 'react';
import { Search, Mic, MicOff, Sparkles, CornerDownLeft, Loader2 } from 'lucide-react';

const PRESETS = [
  { label: '📊 Top 5 Accessories', query: 'What are the top 5 most popular accessories?' },
  { label: '📑 Revenue in 2013', query: 'What is the total sales revenue (TotalDue) for all orders placed in the year 2013?' },
  { label: '🗂️ Total Stock in Inventory', query: 'What is the total quantity of products currently in stock across all inventory locations?' },
  { label: '🔍 Long-Distance Touring Bikes', query: 'What products or bikes are good for long distance touring and travel?' },
  { label: '🪖 Lightweight Helmets', query: 'Tell me about lightweight helmets with good ventilation' }
];

export default function QueryInput({ onSubmit, onAudioSubmit, isLoading }) {
  const [query, setQuery] = useState('');
  const [isRecording, setIsRecording] = useState(false);
  const [recordDuration, setRecordDuration] = useState(0);

  const mediaRecorderRef = useRef(null);
  const audioChunksRef = useRef([]);
  const timerRef = useRef(null);

  const handleFormSubmit = (e) => {
    e.preventDefault();
    if (query.trim() && !isLoading) {
      onSubmit(query.trim());
    }
  };

  const handlePresetClick = (presetQuery) => {
    setQuery(presetQuery);
    onSubmit(presetQuery);
  };

  const startRecording = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      mediaRecorderRef.current = new MediaRecorder(stream);
      audioChunksRef.current = [];

      mediaRecorderRef.current.ondataavailable = (event) => {
        if (event.data.size > 0) {
          audioChunksRef.current.push(event.data);
        }
      };

      mediaRecorderRef.current.onstop = () => {
        const audioBlob = new Blob(audioChunksRef.current, { type: 'audio/wav' });
        // Stop all audio tracks
        stream.getTracks().forEach((track) => track.stop());
        if (audioChunksRef.current.length > 0) {
          onAudioSubmit(audioBlob);
        }
      };

      mediaRecorderRef.current.start();
      setIsRecording(true);
      setRecordDuration(0);

      timerRef.current = setInterval(() => {
        setRecordDuration((prev) => prev + 1);
      }, 1000);
    } catch (err) {
      console.error('Microphone Access Error:', err);
      alert('Unable to access microphone. Please grant permission in browser settings.');
    }
  };

  const stopRecording = () => {
    if (mediaRecorderRef.current && isRecording) {
      mediaRecorderRef.current.stop();
      setIsRecording(false);
      if (timerRef.current) {
        clearInterval(timerRef.current);
      }
    }
  };

  return (
    <div className="w-full bg-slate-900/60 backdrop-blur-xl border border-slate-800 rounded-2xl p-4 sm:p-5 shadow-2xl shadow-black/40">
      
      {/* Search & Voice Input Box */}
      <form onSubmit={handleFormSubmit} className="relative flex items-center">
        <div className="absolute left-4 pointer-events-none text-slate-400">
          <Search className="w-5 h-5" />
        </div>

        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          disabled={isLoading || isRecording}
          placeholder="Ask anything in natural language... (e.g. 'List top 5 products by revenue in 2013')"
          className="w-full pl-12 pr-32 py-3.5 bg-slate-950/80 border border-slate-800 focus:border-sky-500 rounded-xl text-slate-100 placeholder-slate-500 text-sm sm:text-base outline-none transition-all duration-200 focus:ring-2 focus:ring-sky-500/20 shadow-inner"
        />

        <div className="absolute right-2 flex items-center space-x-2">
          
          {/* Microphone Recording Button */}
          {!isRecording ? (
            <button
              type="button"
              onClick={startRecording}
              disabled={isLoading}
              title="Speak query via microphone"
              className="p-2.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 hover:text-sky-400 transition-colors border border-slate-700/60 disabled:opacity-50"
            >
              <Mic className="w-4 h-4" />
            </button>
          ) : (
            <button
              type="button"
              onClick={stopRecording}
              className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-rose-500 hover:bg-rose-600 text-white font-medium text-xs transition-all shadow-lg shadow-rose-500/30 animate-pulse"
            >
              <MicOff className="w-4 h-4" />
              <span>Stop ({recordDuration}s)</span>
            </button>
          )}

          {/* Submit Button */}
          <button
            type="submit"
            disabled={!query.trim() || isLoading || isRecording}
            className="flex items-center gap-1.5 px-4 py-2 bg-gradient-to-r from-sky-500 to-indigo-600 hover:from-sky-400 hover:to-indigo-500 text-white font-medium text-sm rounded-lg transition-all shadow-md shadow-sky-500/20 disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer"
          >
            {isLoading ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <>
                <span>Run</span>
                <CornerDownLeft className="w-3.5 h-3.5 opacity-70" />
              </>
            )}
          </button>
        </div>
      </form>

      {/* Preset Chips */}
      <div className="mt-3.5 flex items-center gap-2 flex-wrap text-xs">
        <span className="text-slate-400 font-medium flex items-center gap-1">
          <Sparkles className="w-3.5 h-3.5 text-amber-400" />
          Presets:
        </span>
        {PRESETS.map((p, idx) => (
          <button
            key={idx}
            type="button"
            onClick={() => handlePresetClick(p.query)}
            disabled={isLoading}
            className="px-2.5 py-1 bg-slate-800/80 hover:bg-slate-700/80 border border-slate-700/60 hover:border-sky-500/40 rounded-lg text-slate-300 hover:text-white transition-all duration-150 cursor-pointer disabled:opacity-50"
          >
            {p.label}
          </button>
        ))}
      </div>

    </div>
  );
}
