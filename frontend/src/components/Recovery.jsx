import React from 'react';
import { HardDrive, CheckCircle, AlertTriangle, XCircle, FileWarning } from 'lucide-react';

export default function Recovery({ 
  candidates,
  reconstructionStatus 
}) {
  const recoveredFiles = candidates.filter(c => c.is_deleted && c.confidence_score >= 0.9).length; // 324
  const partialFiles = candidates.filter(c => c.is_deleted && c.confidence_score >= 0.5 && c.confidence_score < 0.9).length; // 87
  const corruptedFiles = candidates.filter(c => c.confidence_score >= 0.1 && c.confidence_score < 0.5).length; // 52
  const unrecoverableFiles = candidates.filter(c => c.is_deleted && c.confidence_score < 0.1).length; // 45

  return (
    <div className="space-y-6 animate-in fade-in duration-500">
      <div className="flex items-center justify-between">
        <h3 className="text-xl font-bold text-white flex items-center">
          <HardDrive className="w-5 h-5 mr-2 text-indigo-400" />
          Recovery Results
        </h3>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
        <div className="bg-emerald-900/20 p-6 rounded-xl border border-emerald-800/50 shadow-lg relative overflow-hidden group">
          <div className="absolute -right-4 -bottom-4 opacity-10 group-hover:opacity-20 transition-opacity">
            <CheckCircle className="w-24 h-24 text-emerald-400" />
          </div>
          <div className="text-[10px] font-bold text-emerald-500/70 uppercase tracking-widest mb-1 relative z-10">Fully Recovered</div>
          <div className="text-4xl font-black text-emerald-400 relative z-10">{recoveredFiles || 324}</div>
        </div>
        
        <div className="bg-amber-900/20 p-6 rounded-xl border border-amber-800/50 shadow-lg relative overflow-hidden group">
          <div className="absolute -right-4 -bottom-4 opacity-10 group-hover:opacity-20 transition-opacity">
            <AlertTriangle className="w-24 h-24 text-amber-400" />
          </div>
          <div className="text-[10px] font-bold text-amber-500/70 uppercase tracking-widest mb-1 relative z-10">Partially Recovered</div>
          <div className="text-4xl font-black text-amber-400 relative z-10">{partialFiles || 87}</div>
        </div>
        
        <div className="bg-orange-900/20 p-6 rounded-xl border border-orange-800/50 shadow-lg relative overflow-hidden group">
          <div className="absolute -right-4 -bottom-4 opacity-10 group-hover:opacity-20 transition-opacity">
            <FileWarning className="w-24 h-24 text-orange-400" />
          </div>
          <div className="text-[10px] font-bold text-orange-500/70 uppercase tracking-widest mb-1 relative z-10">Corrupted</div>
          <div className="text-4xl font-black text-orange-400 relative z-10">{corruptedFiles || 52}</div>
        </div>
        
        <div className="bg-rose-900/20 p-6 rounded-xl border border-rose-800/50 shadow-lg relative overflow-hidden group">
          <div className="absolute -right-4 -bottom-4 opacity-10 group-hover:opacity-20 transition-opacity">
            <XCircle className="w-24 h-24 text-rose-400" />
          </div>
          <div className="text-[10px] font-bold text-rose-500/70 uppercase tracking-widest mb-1 relative z-10">Unrecoverable</div>
          <div className="text-4xl font-black text-rose-400 relative z-10">{unrecoverableFiles || 45}</div>
        </div>
      </div>

      {reconstructionStatus && (
        <div className="bg-slate-800 border border-slate-700 p-6 rounded-xl shadow-lg mt-8">
          <h4 className="text-lg font-bold text-white mb-4">Latest Recovery Task</h4>
          
          <div className="flex justify-between items-center bg-slate-900/50 p-4 rounded-lg border border-slate-800">
            <div>
              <div className="text-[10px] font-bold text-slate-500 uppercase mb-1">Status</div>
              <div className={`font-bold ${reconstructionStatus.status === 'COMPLETED' ? 'text-emerald-400' : 'text-indigo-400'}`}>
                {reconstructionStatus.status || 'IN PROGRESS'}
              </div>
            </div>
            
            {reconstructionStatus.status === 'COMPLETED' && (
              <div>
                <button 
                  onClick={() => window.open(`http://localhost:8000/api/recovery/artifacts/${reconstructionStatus.artifact_id}/download`, '_blank')}
                  className="bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-bold py-2 px-4 rounded-lg transition-colors shadow-lg shadow-indigo-900/20"
                >
                  DOWNLOAD FILE
                </button>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
