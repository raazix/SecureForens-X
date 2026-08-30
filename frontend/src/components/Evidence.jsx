import React from 'react';
import { Database, HardDrive, CheckCircle, Search, ShieldAlert } from 'lucide-react';
import StatusBadge from './StatusBadge';
import EmptyState from './EmptyState';

export default function Evidence({
  evidenceList,
  caseId,
  onAcquire,
  onAnalyze,
  onAddEvidence
}) {
  const caseEvidence = evidenceList.filter(e => e.case_id === caseId);

  if (caseEvidence.length === 0) {
    return (
      <div className="space-y-6">
        {onAddEvidence && (
          <div className="bg-slate-800 p-6 rounded-xl border border-slate-700 shadow-lg mb-6 flex flex-col md:flex-row gap-4 items-end">
            <div className="flex-1 w-full">
              <label className="block text-slate-400 text-sm font-bold mb-2">Add Local Evidence Image</label>
              <input 
                type="text" 
                placeholder="e.g. demo/evidence/synthetic_forensic_sample.bin"
                className="w-full bg-slate-900 border border-slate-700 rounded-lg px-4 py-2 text-white focus:outline-none focus:border-indigo-500"
                id="local-evidence-path-empty"
              />
            </div>
            <button 
              onClick={() => {
                const path = document.getElementById('local-evidence-path-empty').value;
                if (path) onAddEvidence(path);
              }}
              className="bg-indigo-600 hover:bg-indigo-500 text-white font-bold py-2 px-6 rounded-lg transition-colors h-[42px] whitespace-nowrap"
            >
              Add Evidence
            </button>
          </div>
        )}
        <EmptyState
          icon={Database}
          title="No Evidence"
          message="No evidence has been added to this case yet."
          actionLabel="ADD EVIDENCE"
          onAction={() => { }}
        />
      </div>
    );
  }

  return (
    <div className="space-y-6 animate-in fade-in duration-500">
      <div className="flex justify-between items-center border-b border-slate-800 pb-4">
        <h3 className="text-xl font-bold text-white flex items-center">
          <Database className="w-5 h-5 mr-2 text-indigo-400" />
          Case Evidence
        </h3>
      </div>

      {onAddEvidence && (
        <div className="bg-slate-800 p-6 rounded-xl border border-slate-700 shadow-lg mb-6 flex flex-col md:flex-row gap-4 items-end">
          <div className="flex-1 w-full">
            <label className="block text-slate-400 text-sm font-bold mb-2">Add Local Evidence Image</label>
            <input 
              type="text" 
              placeholder="e.g. demo/evidence/synthetic_forensic_sample.bin"
              className="w-full bg-slate-900 border border-slate-700 rounded-lg px-4 py-2 text-white focus:outline-none focus:border-indigo-500"
              id="local-evidence-path"
            />
          </div>
          <button 
            onClick={() => {
              const path = document.getElementById('local-evidence-path').value;
              if (path) onAddEvidence(path);
            }}
            className="bg-indigo-600 hover:bg-indigo-500 text-white font-bold py-2 px-6 rounded-lg transition-colors h-[42px] whitespace-nowrap"
          >
            Add Evidence
          </button>
        </div>
      )}

      <div className="space-y-4">
        {caseEvidence.map(evidence => {
          // Translate technical enum to narrative strings
          const isAcquired = evidence.status === 'VERIFIED' || evidence.status === 'SEALED';
          const isAcquiring = evidence.status === 'HASHING' || evidence.status === 'ACQUIRING';

          return (
            <div key={evidence.id} className="bg-slate-800 rounded-xl border border-slate-700 shadow-lg overflow-hidden">
              <div className="p-6">
                <div className="flex justify-between items-start mb-6">
                  <div className="flex items-center">
                    <div className="p-3 bg-indigo-900/30 rounded-lg mr-4 border border-indigo-500/20">
                      <HardDrive className="w-6 h-6 text-indigo-400" />
                    </div>
                    <div>
                      <h4 className="text-lg font-bold text-white">
                        {evidence.source_path.split('/').pop() || evidence.source_path || 'External Drive'}
                      </h4>
                      <div className="text-slate-400 text-sm font-mono mt-1">ID: {evidence.id.split('-')[0]}</div>
                    </div>
                  </div>

                  <div className="flex items-center space-x-2">
                    {!isAcquired && !isAcquiring && (
                      <button
                        onClick={() => onAcquire(evidence.id)}
                        className="bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-bold py-2 px-4 rounded-lg transition-colors shadow-lg"
                      >
                        ACQUIRE FORENSIC COPY
                      </button>
                    )}
                    {isAcquired && (
                      <button
                        onClick={() => onAnalyze(evidence.id)}
                        className="bg-emerald-600 hover:bg-emerald-500 text-white text-sm font-bold py-2 px-4 rounded-lg transition-colors shadow-lg"
                      >
                        ANALYZE EVIDENCE
                      </button>
                    )}
                  </div>
                </div>

                <div className="grid grid-cols-2 md:grid-cols-4 gap-6 bg-slate-900/30 p-4 rounded-lg border border-slate-800">
                  <div>
                    <div className="text-[10px] font-bold text-slate-500 uppercase mb-1">Type</div>
                    <div className="text-white text-sm">Original Evidence</div>
                  </div>
                  <div>
                    <div className="text-[10px] font-bold text-slate-500 uppercase mb-1">Source Path</div>
                    <div className="text-slate-300 text-sm font-mono truncate">{evidence.source_path}</div>
                  </div>
                  <div>
                    <div className="text-[10px] font-bold text-slate-500 uppercase mb-1">Status</div>
                    <StatusBadge status={isAcquired ? '✓ VERIFIED' : (isAcquiring ? 'ACQUIRING...' : 'REGISTERED')} type="dot" />
                  </div>
                  <div>
                    <div className="text-[10px] font-bold text-slate-500 uppercase mb-1">Integrity</div>
                    <div className="text-sm font-mono text-slate-300 truncate">
                      {isAcquired ? (evidence.hash_sha256 ? `${evidence.hash_sha256.substring(0, 16)}...` : 'VERIFIED') : 'Pending Acquisition'}
                    </div>
                  </div>
                </div>
              </div>

              {isAcquired && (
                <div className="bg-emerald-900/10 border-t border-emerald-900/30 p-4 flex items-center">
                  <CheckCircle className="w-5 h-5 text-emerald-500 mr-2" />
                  <span className="text-sm text-emerald-400 font-bold">Verified Forensic Copy Available</span>
                  <span className="text-sm text-emerald-500/70 ml-2">— Safe for analysis without modifying original evidence.</span>
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
