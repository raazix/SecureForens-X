import React, { useState } from 'react';
import { X, FileText, Server, Shield, Hash, ArrowDown } from 'lucide-react';
import StatusBadge from './StatusBadge';

export default function FileDetails({ candidate, onClose }) {
  const [showAdvanced, setShowAdvanced] = useState(false);

  if (!candidate) return null;

  const fileName = candidate.file_path ? candidate.file_path.split('\\').pop().split('/').pop() : 'Unknown File';
  const fileType = fileName.includes('.') ? fileName.split('.').pop().toUpperCase() : 'FILE';
  const fileSize = candidate.allocated_size ? (candidate.allocated_size / 1024 / 1024).toFixed(2) + ' MB' : 'Unknown';
  
  const isDeleted = candidate.is_deleted;
  const confidence = candidate.confidence_score;
  
  let recoveryStatus = 'N/A';
  let recoveryReason = '';
  let statusColor = 'text-slate-400';
  
  if (isDeleted) {
    if (confidence >= 0.9) {
      recoveryStatus = 'FULLY RECOVERED';
      recoveryReason = "The file structure and required data were successfully recovered.";
      statusColor = 'text-emerald-400';
    } else if (confidence >= 0.5) {
      recoveryStatus = 'PARTIAL';
      recoveryReason = "Some file fragments were recovered, but portions of the original data are missing.";
      statusColor = 'text-amber-400';
    } else {
      recoveryStatus = 'UNRECOVERABLE';
      recoveryReason = "No valid recoverable file structure or sufficient data remains in the analyzed evidence.";
      statusColor = 'text-rose-400';
    }
  }

  return (
    <div className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center z-50 p-4">
      <div className="bg-slate-900 border border-slate-700 rounded-2xl shadow-2xl w-full max-w-3xl overflow-hidden max-h-[90vh] flex flex-col">
        {/* Header */}
        <div className="flex justify-between items-center p-6 border-b border-slate-800 bg-slate-800/50">
          <h2 className="text-xl font-bold text-white flex items-center">
            <FileText className="w-5 h-5 mr-3 text-indigo-400" />
            File Information
          </h2>
          <button 
            onClick={onClose}
            className="text-slate-400 hover:text-white transition-colors"
          >
            <X className="w-6 h-6" />
          </button>
        </div>

        {/* Content */}
        <div className="p-6 overflow-y-auto flex-1 space-y-8">
          
          {/* Main Info */}
          <div>
            <h1 className="text-3xl font-black text-white mb-6 break-all">{fileName}</h1>
            
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4 bg-slate-800/50 p-4 rounded-xl border border-slate-700">
              <div>
                <div className="text-[10px] font-bold text-slate-500 uppercase mb-1">Type</div>
                <div className="text-white font-bold">{fileType}</div>
              </div>
              <div>
                <div className="text-[10px] font-bold text-slate-500 uppercase mb-1">Size</div>
                <div className="text-white font-mono">{fileSize}</div>
              </div>
              <div>
                <div className="text-[10px] font-bold text-slate-500 uppercase mb-1">Status</div>
                <StatusBadge status={isDeleted ? 'DELETED' : 'ACTIVE'} type="dot" />
              </div>
              {isDeleted && (
                <div>
                  <div className="text-[10px] font-bold text-slate-500 uppercase mb-1">Recovery</div>
                  <div className={`font-bold ${statusColor}`}>{recoveryStatus}</div>
                </div>
              )}
            </div>
          </div>

          {/* Recovery Explanation */}
          {isDeleted && (
            <div className={`p-5 rounded-xl border ${
              recoveryStatus === 'FULLY RECOVERED' ? 'bg-emerald-900/10 border-emerald-800/30' :
              recoveryStatus === 'PARTIAL' ? 'bg-amber-900/10 border-amber-800/30' :
              'bg-rose-900/10 border-rose-800/30'
            }`}>
              <h3 className={`text-sm font-bold uppercase tracking-wider mb-2 ${statusColor}`}>
                Recovery Status: {recoveryStatus}
              </h3>
              <p className="text-slate-300 text-sm leading-relaxed">
                {recoveryReason}
              </p>
            </div>
          )}

          {/* Provenance */}
          <div>
            <h3 className="text-sm font-bold text-slate-400 uppercase tracking-widest mb-4 flex items-center">
              <Server className="w-4 h-4 mr-2" />
              Provenance
            </h3>
            <div className="flex flex-col items-center justify-center space-y-2 bg-slate-800/30 p-6 rounded-xl border border-slate-700/50">
              <span className="text-slate-300 text-sm font-bold">Original Evidence</span>
              <ArrowDown className="w-4 h-4 text-slate-500" />
              <span className="text-slate-300 text-sm font-bold">Forensic Copy</span>
              <ArrowDown className="w-4 h-4 text-slate-500" />
              <span className="text-indigo-400 text-sm font-bold px-3 py-1 bg-indigo-900/30 rounded border border-indigo-500/20">Analysis</span>
              <ArrowDown className="w-4 h-4 text-slate-500" />
              <span className="text-emerald-400 text-sm font-bold">Recovered File</span>
            </div>
          </div>

          {/* Advanced Details Toggle */}
          <div>
            <button 
              onClick={() => setShowAdvanced(!showAdvanced)}
              className="text-slate-400 hover:text-white text-sm font-bold tracking-wider uppercase flex items-center transition-colors"
            >
              {showAdvanced ? 'Hide' : 'Show'} Advanced Forensic Details
            </button>
            
            {showAdvanced && (
              <div className="mt-4 grid grid-cols-1 md:grid-cols-2 gap-4 bg-slate-900 border border-slate-700 p-6 rounded-xl">
                <div>
                  <h4 className="text-[10px] font-bold text-slate-500 uppercase tracking-widest mb-3 flex items-center">
                    <Server className="w-3 h-3 mr-1" /> Filesystem
                  </h4>
                  <div className="space-y-2">
                    <div className="flex justify-between">
                      <span className="text-slate-400 text-xs">MFT Entry:</span>
                      <span className="text-slate-300 text-xs font-mono">{candidate.mft_record_number || 'N/A'}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-400 text-xs">Logical Size:</span>
                      <span className="text-slate-300 text-xs font-mono">{candidate.logical_size || '0'} bytes</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-400 text-xs">Confidence Score:</span>
                      <span className="text-slate-300 text-xs font-mono">{candidate.confidence_score}</span>
                    </div>
                  </div>
                </div>

                <div>
                  <h4 className="text-[10px] font-bold text-slate-500 uppercase tracking-widest mb-3 flex items-center">
                    <Hash className="w-3 h-3 mr-1" /> Data Streams
                  </h4>
                  <div className="space-y-2">
                    {candidate.data_runs ? candidate.data_runs.map((run, idx) => (
                      <div key={idx} className="flex justify-between border-b border-slate-800 pb-1">
                        <span className="text-slate-400 text-[10px]">Offset: {run.offset}</span>
                        <span className="text-slate-300 text-[10px] font-mono">Len: {run.length}</span>
                      </div>
                    )) : (
                      <span className="text-slate-500 text-xs">No runs available</span>
                    )}
                  </div>
                </div>
              </div>
            )}
          </div>

        </div>
      </div>
    </div>
  );
}
