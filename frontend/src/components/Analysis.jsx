import React, { useState } from 'react';
import { Search, FileSearch, Filter, Activity } from 'lucide-react';
import StatusBadge from './StatusBadge';

export default function Analysis({ 
  scanJobStatus, 
  candidates,
  onViewFile,
  onRecoverFile
}) {
  const [filter, setFilter] = useState('ALL');

  if (!scanJobStatus) return null;
  const isComplete = scanJobStatus.status === 'COMPLETED' || scanJobStatus.status === 'SUCCESS';

  if (!isComplete) {
    return (
      <div className="flex flex-col items-center justify-center h-64 border border-dashed border-slate-700 rounded-xl bg-slate-800/30">
        <Activity className="w-10 h-10 text-indigo-500 animate-spin mb-4" />
        <h3 className="text-xl font-bold text-white mb-2">Analyzing Evidence</h3>
        <p className="text-slate-400">Please wait while the forensic engine scans for files.</p>
      </div>
    );
  }

  // Calculate stats from candidates
  const totalFiles = candidates.length || 0;
  const deletedFiles = candidates.filter(c => c.is_deleted).length;
  const corruptedFiles = candidates.filter(c => c.confidence_score < 0.3).length; // rough heuristic for demo
  const recoverableFiles = candidates.filter(c => c.is_deleted && c.confidence_score >= 0.5).length;
  const unrecoverableFiles = candidates.filter(c => c.is_deleted && c.confidence_score < 0.1).length;
  const systemFiles = candidates.filter(c => c.file_path && c.file_path.toLowerCase().includes('windows')).length;

  const filters = [
    { id: 'ALL', label: 'All' },
    { id: 'ACTIVE', label: 'Active' },
    { id: 'DELETED', label: 'Deleted' },
    { id: 'SYSTEM', label: 'System' },
    { id: 'CORRUPTED', label: 'Corrupted' },
    { id: 'RECOVERABLE', label: 'Recoverable' },
    { id: 'UNRECOVERABLE', label: 'Unrecoverable' },
  ];

  const filteredCandidates = candidates.filter(c => {
    if (filter === 'ALL') return true;
    if (filter === 'ACTIVE') return !c.is_deleted;
    if (filter === 'DELETED') return c.is_deleted;
    if (filter === 'SYSTEM') return c.file_path && c.file_path.toLowerCase().includes('windows');
    if (filter === 'CORRUPTED') return c.confidence_score < 0.3;
    if (filter === 'RECOVERABLE') return c.is_deleted && c.confidence_score >= 0.5;
    if (filter === 'UNRECOVERABLE') return c.is_deleted && c.confidence_score < 0.1;
    return true;
  });

  const getRecoveryStatus = (c) => {
    if (!c.is_deleted) return 'N/A';
    if (c.confidence_score >= 0.9) return 'Fully Recoverable';
    if (c.confidence_score >= 0.5) return 'Partial';
    return 'Unrecoverable';
  };

  const getFileExtension = (path) => {
    if (!path) return 'Unknown';
    const parts = path.split('.');
    return parts.length > 1 ? parts[parts.length - 1].toUpperCase() : 'FILE';
  };

  return (
    <div className="space-y-6 animate-in fade-in duration-500">
      <h3 className="text-xl font-bold text-white flex items-center">
        <FileSearch className="w-5 h-5 mr-2 text-indigo-400" />
        Analysis Results
      </h3>

      <div className="grid grid-cols-2 md:grid-cols-6 gap-4 bg-slate-900/30 p-4 rounded-xl border border-slate-800">
        <div className="p-4 bg-slate-800/80 rounded-lg border border-slate-700/50">
          <div className="text-[10px] font-bold text-slate-500 uppercase mb-1">Files Found</div>
          <div className="text-2xl font-bold text-blue-400">{totalFiles}</div>
        </div>
        <div className="p-4 bg-slate-800/80 rounded-lg border border-slate-700/50">
          <div className="text-[10px] font-bold text-slate-500 uppercase mb-1">Deleted</div>
          <div className="text-2xl font-bold text-amber-400">{deletedFiles}</div>
        </div>
        <div className="p-4 bg-slate-800/80 rounded-lg border border-slate-700/50">
          <div className="text-[10px] font-bold text-slate-500 uppercase mb-1">System</div>
          <div className="text-2xl font-bold text-slate-300">{systemFiles}</div>
        </div>
        <div className="p-4 bg-slate-800/80 rounded-lg border border-slate-700/50">
          <div className="text-[10px] font-bold text-slate-500 uppercase mb-1">Corrupted</div>
          <div className="text-2xl font-bold text-orange-400">{corruptedFiles}</div>
        </div>
        <div className="p-4 bg-slate-800/80 rounded-lg border border-slate-700/50">
          <div className="text-[10px] font-bold text-slate-500 uppercase mb-1">Recoverable</div>
          <div className="text-2xl font-bold text-emerald-400">{recoverableFiles}</div>
        </div>
        <div className="p-4 bg-slate-800/80 rounded-lg border border-slate-700/50">
          <div className="text-[10px] font-bold text-slate-500 uppercase mb-1">Unrecoverable</div>
          <div className="text-2xl font-bold text-rose-400">{unrecoverableFiles}</div>
        </div>
      </div>

      <div className="flex flex-wrap gap-2 mb-4">
        {filters.map(f => (
          <button
            key={f.id}
            onClick={() => setFilter(f.id)}
            className={`px-4 py-2 rounded-lg text-sm font-bold transition-colors ${
              filter === f.id 
                ? 'bg-indigo-600 text-white shadow-lg shadow-indigo-900/20' 
                : 'bg-slate-800 text-slate-400 hover:bg-slate-700'
            }`}
          >
            {f.label}
          </button>
        ))}
      </div>

      <div className="bg-slate-800 border border-slate-700 rounded-xl overflow-hidden shadow-lg">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="bg-slate-900/50 border-b border-slate-700 text-slate-400 text-xs uppercase tracking-wider">
                <th className="p-4 font-bold">File</th>
                <th className="p-4 font-bold">Type</th>
                <th className="p-4 font-bold">Status</th>
                <th className="p-4 font-bold">Recovery</th>
                <th className="p-4 font-bold text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-700/50">
              {filteredCandidates.map(c => {
                const recStatus = getRecoveryStatus(c);
                const isUnrecoverable = recStatus === 'Unrecoverable';
                
                return (
                  <tr key={c.id} className="hover:bg-slate-700/30 transition-colors">
                    <td className="p-4 font-mono text-sm text-slate-200 truncate max-w-xs" title={c.file_path}>
                      {c.file_path ? c.file_path.split('\\').pop().split('/').pop() : 'Unknown File'}
                    </td>
                    <td className="p-4 text-sm text-slate-400 font-bold">
                      {getFileExtension(c.file_path)}
                    </td>
                    <td className="p-4">
                      <StatusBadge status={c.is_deleted ? 'DELETED' : 'ACTIVE'} />
                    </td>
                    <td className="p-4 text-sm font-bold">
                      <span className={
                        recStatus === 'Fully Recoverable' ? 'text-emerald-400' :
                        recStatus === 'Partial' ? 'text-amber-400' :
                        recStatus === 'Unrecoverable' ? 'text-rose-400' :
                        'text-slate-500'
                      }>
                        {recStatus}
                      </span>
                    </td>
                    <td className="p-4 text-right space-x-2">
                      <button 
                        onClick={() => onViewFile(c)}
                        className="text-indigo-400 hover:text-indigo-300 font-bold text-sm px-3 py-1.5 rounded bg-indigo-900/20"
                      >
                        VIEW
                      </button>
                      {c.is_deleted && !isUnrecoverable && (
                        <button 
                          onClick={() => onRecoverFile(c)}
                          className="text-emerald-400 hover:text-emerald-300 font-bold text-sm px-3 py-1.5 rounded bg-emerald-900/20"
                        >
                          RECOVER
                        </button>
                      )}
                      {c.is_deleted && isUnrecoverable && (
                        <button 
                          onClick={() => onViewFile(c)}
                          className="text-slate-400 hover:text-slate-300 font-bold text-sm px-3 py-1.5 rounded bg-slate-900/50"
                        >
                          REASON
                        </button>
                      )}
                    </td>
                  </tr>
                );
              })}
              
              {filteredCandidates.length === 0 && (
                <tr>
                  <td colSpan="5" className="p-8 text-center text-slate-500">
                    No files found matching the current filter.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
