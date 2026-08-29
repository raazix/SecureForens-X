import React from 'react';
import { FolderOpen } from 'lucide-react';
import StatusBadge from './StatusBadge';
import EmptyState from './EmptyState';

export default function Cases({ cases, onOpenCase }) {
  if (!cases || cases.length === 0) {
    return (
      <EmptyState 
        icon={FolderOpen}
        title="No cases yet"
        message="Create your first forensic case to begin an investigation."
        actionLabel="CREATE CASE"
        onAction={() => {}} // Normally this would open a modal to create a case
      />
    );
  }

  return (
    <div className="space-y-6 animate-in fade-in duration-500">
      <div className="flex justify-between items-center border-b border-slate-800 pb-4">
        <div>
          <h2 className="text-2xl font-black text-white tracking-tight">Forensic Cases</h2>
          <p className="text-slate-400 mt-1">Manage and access your investigations.</p>
        </div>
        <button className="bg-indigo-600 hover:bg-indigo-500 text-white font-bold py-2.5 px-6 rounded-lg transition-colors shadow-lg shadow-indigo-900/20">
          CREATE CASE
        </button>
      </div>

      <div className="space-y-4">
        {cases.map((c) => (
          <div key={c.id} className="bg-slate-800/80 p-6 rounded-xl border border-slate-700 shadow-lg flex flex-col md:flex-row md:items-center justify-between gap-6 transition-all hover:border-slate-500">
            <div className="flex-1">
              <h4 className="text-xl font-bold text-white mb-1">{c.name || 'Employee Device Investigation'}</h4>
              <div className="text-slate-400 font-mono text-sm">{c.case_id}</div>
            </div>
            
            <div className="flex flex-wrap items-center gap-8 bg-slate-900/50 py-3 px-6 rounded-lg border border-slate-800">
              <div>
                <div className="text-[10px] text-slate-500 font-bold uppercase mb-1">Status</div>
                <StatusBadge status={c.status === 'ACTIVE' ? 'IN PROGRESS' : (c.status || 'ANALYSIS COMPLETE')} type="dot" />
              </div>
              
              <div>
                <div className="text-[10px] text-slate-500 font-bold uppercase mb-1">Evidence</div>
                <div className="text-white font-bold">{c.evidence_count || 0} items</div>
              </div>
              
              <div>
                <div className="text-[10px] text-slate-500 font-bold uppercase mb-1">Risk</div>
                <div className="text-emerald-400 font-bold">LOW</div>
              </div>
            </div>

            <button 
              onClick={() => onOpenCase(c)}
              className="bg-slate-700 hover:bg-slate-600 text-white font-bold py-3 px-8 rounded-lg transition-colors flex-shrink-0"
            >
              OPEN CASE
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}
