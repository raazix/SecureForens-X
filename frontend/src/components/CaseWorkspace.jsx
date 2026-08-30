import React, { useState } from 'react';
import { ArrowLeft, User, Building, Calendar, FileText } from 'lucide-react';
import WorkflowStepper from './WorkflowStepper';
import StatusBadge from './StatusBadge';

export default function CaseWorkspace({ 
  stance,
  selectedCase, 
  onClose,
  children
}) {
  // Demo states for the stepper based on the case status
  // In a real flow, this would be computed from the case status
  const steps = [
    { id: 'case', label: 'Case' },
    { id: 'evidence', label: 'Evidence' },
    { id: 'acquisition', label: 'Acquisition' },
    { id: 'analysis', label: 'Analysis' },
    { id: 'recovery', label: 'Recovery' },
    { id: 'review', label: 'Review' },
    { id: 'report', label: 'Report' }
  ];

  // Logic to determine current step index
  let currentStepIndex = 1;
  const status = selectedCase?.status || '';
  if (status.includes('ACQUIR')) currentStepIndex = 2;
  if (status.includes('ANALYZ') || status.includes('SCAN')) currentStepIndex = 3;
  if (status.includes('ANALYSIS COMPLETE') || status.includes('RECOVER')) currentStepIndex = 4;
  if (status.includes('REVIEW')) currentStepIndex = 5;
  if (status.includes('ARCHIVED') || status.includes('CLOSED')) currentStepIndex = 6;
  
  // Override for the demo: let's assume if it has evidence and is active, it's at least step 2.
  // Actually, we can let the parent override it if needed, or stick to this simple heuristic.

  return (
    <div className="space-y-6 animate-in fade-in duration-500">
      <button 
        onClick={onClose}
        className="flex items-center text-slate-400 hover:text-white transition-colors text-sm font-bold"
      >
        <ArrowLeft className="w-4 h-4 mr-2" />
        BACK TO CASES
      </button>

      <WorkflowStepper steps={steps} currentStepIndex={currentStepIndex} />

      <div className="bg-slate-800 border border-slate-700 rounded-xl p-6 shadow-xl relative overflow-hidden">
        <div className="absolute top-0 right-0 p-6 opacity-5">
          <FileText className="w-32 h-32 text-indigo-400" />
        </div>
        
        <div className="relative z-10 flex flex-col md:flex-row md:items-start justify-between gap-6">
          <div>
            <h2 className="text-[10px] font-black text-slate-500 uppercase tracking-widest mb-1">Investigation Overview</h2>
            <h1 className="text-3xl font-black text-white">{selectedCase.name || 'Employee Device Investigation'}</h1>
            <div className="text-indigo-400 font-mono mt-1 text-sm">{selectedCase.case_id}</div>
          </div>
          
          <div className="bg-slate-900/50 p-4 rounded-lg border border-slate-800 flex gap-8">
            <div>
              <div className="text-[10px] font-bold text-slate-500 uppercase mb-1">Status</div>
              <StatusBadge status={selectedCase.status || 'ANALYSIS COMPLETE'} type="dot" />
            </div>
            <div>
              <div className="text-[10px] font-bold text-slate-500 uppercase mb-1">Risk</div>
              <div className="font-bold text-emerald-400">LOW</div>
            </div>
          </div>
        </div>

        <div className="relative z-10 grid grid-cols-2 md:grid-cols-4 gap-6 mt-8 pt-6 border-t border-slate-700/50">
          <div>
            <div className="flex items-center text-slate-400 text-sm font-bold mb-1">
              <Calendar className="w-4 h-4 mr-2" />
              Created
            </div>
            <div className="text-white">29 Aug 2026</div>
          </div>
          <div>
            <div className="flex items-center text-slate-400 text-sm font-bold mb-1">
              <User className="w-4 h-4 mr-2" />
              Investigator
            </div>
            <div className="text-white">John Doe</div>
          </div>
          <div>
            <div className="flex items-center text-slate-400 text-sm font-bold mb-1">
              <Building className="w-4 h-4 mr-2" />
              Organization
            </div>
            <div className="text-white">Demo Organization</div>
          </div>
        </div>

        {stance === 'recovery' && (
          <div className="relative z-10 grid grid-cols-2 md:grid-cols-6 gap-4 mt-6 bg-slate-900/30 p-4 rounded-lg border border-slate-800/50">
            <div>
              <div className="text-[10px] font-bold text-slate-500 uppercase">Evidence</div>
              <div className="text-xl font-bold text-white mt-1">{selectedCase.evidence_count || 3}</div>
            </div>
            <div>
              <div className="text-[10px] font-bold text-slate-500 uppercase">Files Found</div>
              <div className="text-xl font-bold text-blue-400 mt-1">1,284</div>
            </div>
            <div>
              <div className="text-[10px] font-bold text-slate-500 uppercase">Deleted Files</div>
              <div className="text-xl font-bold text-amber-400 mt-1">421</div>
            </div>
            <div>
              <div className="text-[10px] font-bold text-slate-500 uppercase">Recoverable</div>
              <div className="text-xl font-bold text-emerald-400 mt-1">324</div>
            </div>
            <div>
              <div className="text-[10px] font-bold text-slate-500 uppercase">Corrupted</div>
              <div className="text-xl font-bold text-orange-400 mt-1">52</div>
            </div>
            <div>
              <div className="text-[10px] font-bold text-slate-500 uppercase">Unrecoverable</div>
              <div className="text-xl font-bold text-rose-400 mt-1">45</div>
            </div>
          </div>
        )}

        {stance === 'sanitization' && (
          <div className="relative z-10 mt-6 bg-rose-900/10 p-4 rounded-lg border border-rose-800/30 flex items-center justify-between">
            <div>
              <div className="text-[10px] font-bold text-slate-500 uppercase">Active Sanitization Task</div>
              <div className="text-sm font-mono text-rose-400 mt-1">Awaiting target selection below</div>
            </div>
            <div className="text-right">
              <div className="text-[10px] font-bold text-slate-500 uppercase">Safety Gate</div>
              <div className="text-sm font-bold text-slate-400 mt-1">PENDING</div>
            </div>
          </div>
        )}
      </div>

      {/* Renders the active sub-tab view (Evidence, Analysis, etc.) */}
      <div className="mt-8">
        {children}
      </div>
    </div>
  );
}
