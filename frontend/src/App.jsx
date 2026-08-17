import React, { useState, useEffect, useRef } from 'react';
import Navbar from './components/Navbar';
import QueryInput from './components/QueryInput';
import MetricsBar from './components/MetricsBar';
import DataGrid from './components/DataGrid';
import ErrorBanner from './components/ErrorBanner';
import Sidebar from './components/Sidebar';
import { executeQuery, executeAudioQuery, checkSystemHealth } from './services/api';

export default function App() {
  const [health, setHealth] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);
  const [pipelineResult, setPipelineResult] = useState(null);
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [history, setHistory] = useState(() => {
    try {
      const saved = localStorage.getItem('adv_rag_history');
      return saved ? JSON.parse(saved) : [];
    } catch {
      return [];
    }
  });

  const gridRef = useRef(null);

  // Poll system health once on startup
  useEffect(() => {
    checkSystemHealth().then(setHealth).catch(() => setHealth({ status: 'offline' }));
  }, []);

  // Save history to localStorage
  useEffect(() => {
    try {
      localStorage.setItem('adv_rag_history', JSON.stringify(history));
    } catch (e) {
      console.warn('Unable to persist query history to localStorage', e);
    }
  }, [history]);

  const addToHistory = (queryText) => {
    setHistory((prev) => {
      const filtered = prev.filter((item) => item.query !== queryText);
      return [{ query: queryText, timestamp: new Date().toISOString() }, ...filtered].slice(0, 15);
    });
  };

  const handleTextSubmit = async (queryText) => {
    setIsLoading(true);
    setError(null);
    try {
      const data = await executeQuery(queryText);
      setPipelineResult(data);
      addToHistory(queryText);
    } catch (err) {
      setError(err.message || 'Failed to execute query');
    } finally {
      setIsLoading(false);
    }
  };

  const handleAudioSubmit = async (audioBlob) => {
    setIsLoading(true);
    setError(null);
    try {
      const data = await executeAudioQuery(audioBlob);
      setPipelineResult(data);
      if (data.transcribed_text) {
        addToHistory(data.transcribed_text);
      }
    } catch (err) {
      setError(err.message || 'Failed to process voice query');
    } finally {
      setIsLoading(false);
    }
  };

  const handleClearHistory = () => {
    setHistory([]);
    try {
      localStorage.removeItem('adv_rag_history');
    } catch {}
  };

  const handleExportCsv = () => {
    if (gridRef.current && gridRef.current.exportCsv) {
      gridRef.current.exportCsv();
    }
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col selection:bg-sky-500/30 selection:text-white">
      {/* Top Navigation with Widescreen Layout & Sidebar Toggle */}
      <Navbar 
        health={health} 
        sidebarOpen={sidebarOpen} 
        onToggleSidebar={() => setSidebarOpen((prev) => !prev)} 
      />

      {/* Main Container - Expands to Widescreen Canvas */}
      <main className="flex-1 w-full max-w-[1800px] mx-auto px-4 sm:px-6 lg:px-8 py-5 space-y-5">
        
        {/* Top Query & Voice Input Bar */}
        <QueryInput
          onSubmit={handleTextSubmit}
          onAudioSubmit={handleAudioSubmit}
          isLoading={isLoading}
        />

        {/* Error Notification Banner */}
        {error && (
          <ErrorBanner error={error} onDismiss={() => setError(null)} />
        )}

        {/* Studio Content Grid */}
        <div className="flex flex-col lg:flex-row gap-5 items-start">
          
          {/* Main Left/Center Tabular Studio (Spans full width when sidebar is collapsed) */}
          <div className="flex-1 w-full min-w-0 space-y-4">
            
            {/* Execution Metrics & Toolbar */}
            {pipelineResult && (
              <MetricsBar
                result={pipelineResult}
                onExportCsv={handleExportCsv}
              />
            )}

            {/* Primary Tabular Data Studio */}
            <DataGrid
              ref={gridRef}
              rawResults={pipelineResult?.results || []}
              intent={pipelineResult?.intent}
            />

          </div>

          {/* Right Sidebar: History & Presets (Collapsible) */}
          {sidebarOpen && (
            <Sidebar
              history={history}
              onSelectQuery={handleTextSubmit}
              onClearHistory={handleClearHistory}
            />
          )}

        </div>

      </main>

      {/* Subtle Footer */}
      <footer className="border-t border-slate-900 bg-slate-950 py-3.5 text-center text-xs text-slate-600">
        Advanced RAG System (SQL-based) • Real-time Natural Language Data Studio
      </footer>
    </div>
  );
}
