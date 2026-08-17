import React from 'react';
import { Clock, Database, FileSpreadsheet, Code, CheckCircle, Layers } from 'lucide-react';

export default function MetricsBar({ 
  result, 
  onExportCsv, 
  showSql, 
  onToggleSql 
}) {
  if (!result) return null;

  const isStructured = result.intent === 'structured';
  const rowCount = result.results?.length || 0;
  const execTime = Math.round(result.execution_time_ms || 0);

  return (
    <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-3.5 flex flex-wrap items-center justify-between gap-3 shadow-lg">
      
      {/* Left Badges */}
      <div className="flex items-center flex-wrap gap-2.5 text-xs font-medium">
        
        {/* Intent Badge */}
        {isStructured ? (
          <span className="flex items-center gap-1.5 px-3 py-1 bg-sky-500/15 text-sky-400 border border-sky-500/30 rounded-lg font-semibold tracking-wide uppercase">
            <Database className="w-3.5 h-3.5" />
            <span>SQL Structured</span>
          </span>
        ) : (
          <span className="flex items-center gap-1.5 px-3 py-1 bg-emerald-500/15 text-emerald-400 border border-emerald-500/30 rounded-lg font-semibold tracking-wide uppercase">
            <Layers className="w-3.5 h-3.5" />
            <span>Vector Semantic</span>
          </span>
        )}

        {/* Execution Time */}
        <span className="flex items-center gap-1.5 px-3 py-1 bg-slate-800 text-slate-300 border border-slate-700/60 rounded-lg">
          <Clock className="w-3.5 h-3.5 text-amber-400" />
          <span>{execTime} ms</span>
        </span>

        {/* Row Count */}
        <span className="flex items-center gap-1.5 px-3 py-1 bg-slate-800 text-slate-300 border border-slate-700/60 rounded-lg">
          <CheckCircle className="w-3.5 h-3.5 text-emerald-400" />
          <span>{rowCount} record{rowCount !== 1 ? 's' : ''}</span>
        </span>

        {/* Transcribed Audio Indicator (if applicable) */}
        {result.transcribed_text && (
          <span className="px-3 py-1 bg-indigo-500/15 text-indigo-300 border border-indigo-500/30 rounded-lg italic">
            🎙️ Voice Input: "{result.transcribed_text}"
          </span>
        )}
      </div>

      {/* Right Action Buttons */}
      <div className="flex items-center gap-2">
        
        {/* Toggle T-SQL Query */}
        {result.generated_sql && (
          <button
            type="button"
            onClick={onToggleSql}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold border transition-all cursor-pointer ${
              showSql
                ? 'bg-sky-500/20 text-sky-400 border-sky-500/40 shadow-sm shadow-sky-500/20'
                : 'bg-slate-800 hover:bg-slate-700 text-slate-300 border-slate-700'
            }`}
          >
            <Code className="w-3.5 h-3.5" />
            <span>{showSql ? 'Hide T-SQL' : 'Inspect T-SQL'}</span>
          </button>
        )}

        {/* Export to CSV */}
        {rowCount > 0 && onExportCsv && (
          <button
            type="button"
            onClick={onExportCsv}
            className="flex items-center gap-1.5 px-3 py-1.5 bg-emerald-600 hover:bg-emerald-500 text-white rounded-lg text-xs font-semibold transition-all shadow-md shadow-emerald-600/20 cursor-pointer"
          >
            <FileSpreadsheet className="w-3.5 h-3.5" />
            <span>Export CSV</span>
          </button>
        )}
      </div>

    </div>
  );
}
