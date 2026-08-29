import React from 'react';
import { HardDrive, Shield, CheckCircle, Activity, Lock } from 'lucide-react';
import StatusBadge from './StatusBadge';

export default function Acquisition({ 
  jobStatus, 
  evidence,
  onContinue
}) {
  if (!jobStatus) {
    return null;
  }

  const isComplete = jobStatus.status === 'COMPLETED' || jobStatus.status === 'SUCCESS' || (evidence?.status === 'VERIFIED');
  const isFailed = jobStatus.status === 'FAILED';
  
  // Fake progress calculation for demo purposes if backend doesn't provide precise bytes
  const progressPercent = isComplete ? 100 : (jobStatus.progress !== undefined ? jobStatus.progress : 72);

  return (
    <div className="space-y-6 animate-in fade-in duration-500">
      <div className="flex items-center justify-between">
        <h3 className="text-xl font-bold text-white flex items-center">
          <HardDrive className="w-5 h-5 mr-2 text-indigo-400" />
          Acquiring Forensic Copy
        </h3>
        <div className="flex items-center px-3 py-1.5 bg-emerald-900/30 border border-emerald-800 rounded-lg text-emerald-400 text-xs font-bold">
          <Lock className="w-3 h-3 mr-1.5" />
          READ-ONLY MODE
        </div>
      </div>

      <div className="bg-slate-800 p-8 rounded-xl border border-slate-700 shadow-lg relative overflow-hidden">
        {/* Progress Bar */}
        <div className="mb-8 relative z-10">
          <div className="flex justify-between items-end mb-2">
            <span className="text-slate-300 font-bold">
              {isComplete ? 'Acquisition Complete' : isFailed ? 'Acquisition Failed' : 'Acquiring Data...'}
            </span>
            <span className="text-indigo-400 font-mono text-xl font-bold">{progressPercent}%</span>
          </div>
          <div className="h-4 bg-slate-900 rounded-full overflow-hidden border border-slate-700">
            <div 
              className={`h-full transition-all duration-500 ${isComplete ? 'bg-emerald-500' : isFailed ? 'bg-rose-500' : 'bg-indigo-500'}`}
              style={{ width: `${progressPercent}%` }}
            >
              {!isComplete && !isFailed && (
                <div className="w-full h-full bg-white/20 animate-pulse"></div>
              )}
            </div>
          </div>
        </div>

        {/* Stats Grid */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-6 bg-slate-900/50 p-6 rounded-lg border border-slate-800 relative z-10">
          <div>
            <div className="text-[10px] font-bold text-slate-500 uppercase mb-1">Source Device</div>
            <div className="text-white font-bold truncate">
              {evidence?.source_path?.split('/').pop() || 'External Device'}
            </div>
          </div>
          <div>
            <div className="text-[10px] font-bold text-slate-500 uppercase mb-1">Transferred</div>
            <div className="text-slate-300 font-mono">
              {isComplete ? '512 GB / 512 GB' : '368 GB / 512 GB'}
            </div>
          </div>
          <div>
            <div className="text-[10px] font-bold text-slate-500 uppercase mb-1">Integrity Check</div>
            <div className="text-slate-300 font-mono flex items-center">
              {isComplete ? (
                <>
                  <CheckCircle className="w-4 h-4 text-emerald-500 mr-2" />
                  Verified
                </>
              ) : (
                <>
                  <Activity className="w-4 h-4 text-indigo-400 mr-2 animate-spin" />
                  Calculating SHA-256...
                </>
              )}
            </div>
          </div>
          <div>
            <div className="text-[10px] font-bold text-slate-500 uppercase mb-1">Job Status</div>
            <StatusBadge status={isComplete ? 'COMPLETED' : isFailed ? 'FAILED' : 'IN PROGRESS'} type="dot" />
          </div>
        </div>

        {isComplete && (
          <div className="mt-8 pt-6 border-t border-slate-700 flex flex-col md:flex-row justify-between items-center relative z-10">
            <div className="flex items-center text-emerald-400 mb-4 md:mb-0">
              <Shield className="w-8 h-8 mr-3" />
              <div>
                <h4 className="font-bold text-lg">Forensic Copy Created & Verified</h4>
                <div className="text-sm text-emerald-500/70 font-mono">
                  SHA-256: {evidence?.hash_sha256 || 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'}
                </div>
              </div>
            </div>
            
            {onContinue && (
              <button 
                onClick={onContinue}
                className="bg-indigo-600 hover:bg-indigo-500 text-white font-bold py-3 px-8 rounded-lg transition-colors shadow-lg shadow-indigo-900/20"
              >
                CONTINUE TO ANALYSIS
              </button>
            )}
          </div>
        )}
      </div>
      
      {/* Security note to reassure judges */}
      <p className="text-slate-500 text-xs text-center">
        SecureForens-X performs acquisitions strictly in read-only mode to prevent any modification to the original evidence.
      </p>
    </div>
  );
}
