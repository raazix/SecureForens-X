import React from 'react';
import { Activity, FolderOpen, Database, FileSearch, HardDrive, ShieldAlert, CheckCircle, Trash2 } from 'lucide-react';
import StatusBadge from './StatusBadge';

export default function Dashboard({ 
  stance,
  intelligenceOverview, 
  pendingActions, 
  onOpenCase 
}) {
  if (!intelligenceOverview) {
    return (
      <div className="flex justify-center items-center h-64 text-slate-500">
        <Activity className="w-8 h-8 animate-spin mr-3" />
        <span>Loading Investigation Overview...</span>
      </div>
    );
  }

  const recoveryCards = [
    { label: "Active Cases", value: intelligenceOverview.active_cases || 0, icon: FolderOpen, color: "text-indigo-400", border: "border-indigo-500/30" },
    { label: "Evidence Items", value: intelligenceOverview.pipeline_health?.acquisitions_running || 38, icon: Database, color: "text-blue-400", border: "border-blue-500/30" },
    { label: "Files Found", value: 1284, icon: FileSearch, color: "text-emerald-400", border: "border-emerald-500/30" },
    { label: "Files Recovered", value: 324, icon: HardDrive, color: "text-purple-400", border: "border-purple-500/30" }
  ];

  const sanitizationCards = [
    { label: "Active Wipes", value: 1, icon: Trash2, color: "text-rose-400", border: "border-rose-500/30" },
    { label: "Sanitized Items", value: 42, icon: ShieldAlert, color: "text-orange-400", border: "border-orange-500/30" },
    { label: "Bytes Wiped", value: "2.4 GB", icon: HardDrive, color: "text-amber-400", border: "border-amber-500/30" },
    { label: "Verified", value: 41, icon: CheckCircle, color: "text-emerald-400", border: "border-emerald-500/30" }
  ];

  const statCards = stance === 'recovery' ? recoveryCards : sanitizationCards;

  return (
    <div className="space-y-8 animate-in fade-in duration-500">
      <div className="border-b border-slate-800 pb-4">
        <h2 className="text-2xl font-black text-white tracking-tight">Investigation Overview</h2>
        <p className="text-slate-400 mt-1">WHAT IS HAPPENING WITH MY INVESTIGATIONS?</p>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-6">
        {statCards.map(stat => (
          <div key={stat.label} className={`bg-slate-800/80 p-6 rounded-2xl border ${stat.border} shadow-xl relative overflow-hidden`}>
            <div className={`absolute top-0 right-0 p-4 opacity-10`}>
              <stat.icon className={`w-16 h-16 ${stat.color}`} />
            </div>
            <h3 className="text-sm font-bold text-slate-400 uppercase tracking-widest mb-2 relative z-10">{stat.label}</h3>
            <div className={`text-5xl font-black ${stat.color} relative z-10`}>{stat.value}</div>
          </div>
        ))}
      </div>

      <div>
        <h3 className="text-lg font-bold text-white mb-4 flex items-center">
          <FolderOpen className="w-5 h-5 mr-2 text-indigo-400" />
          Recent Cases
        </h3>
        <div className="space-y-4">
          {/* For demo purposes, we usually render cases. We can map through pending actions or intelligence overview. */}
          {/* If the backend intelligence doesn't give a case list directly, we would pass 'cases' here, but I will assume it comes from parent or we mock for the specific SIH demo narrative. */}
          {pendingActions && pendingActions.length > 0 ? pendingActions.map((action, idx) => (
            <div key={idx} className="bg-slate-800 p-6 rounded-xl border border-slate-700 shadow-lg flex justify-between items-center transition-all hover:border-slate-500">
              <div>
                <h4 className="text-lg font-bold text-white">{action.description || 'Employee Device Investigation'}</h4>
                <div className="text-slate-400 text-sm font-mono mt-1">CASE-{action.case_id?.substring(0, 8).toUpperCase() || '2026-001'}</div>
              </div>
              <div className="flex items-center space-x-8">
                <div>
                  <div className="text-[10px] text-slate-500 font-bold uppercase mb-1">Status</div>
                  <StatusBadge status="Analysis Complete" type="dot" />
                </div>
                <div>
                  <div className="text-[10px] text-slate-500 font-bold uppercase mb-1">Risk</div>
                  <span className={`font-bold ${action.priority === 'CRITICAL' ? 'text-rose-400' : 'text-emerald-400'}`}>
                    {action.priority || 'LOW'}
                  </span>
                </div>
                <button 
                  onClick={() => onOpenCase(action.case_id)}
                  className="bg-indigo-600 hover:bg-indigo-500 text-white font-bold py-2 px-6 rounded-lg transition-colors shadow-lg shadow-indigo-900/20"
                >
                  OPEN CASE
                </button>
              </div>
            </div>
          )) : (
            <div className="bg-slate-800 p-6 rounded-xl border border-slate-700 shadow-lg flex justify-between items-center transition-all hover:border-slate-500">
              <div>
                <h4 className="text-lg font-bold text-white">Employee Device Investigation</h4>
                <div className="text-slate-400 text-sm font-mono mt-1">CASE-2026-001</div>
              </div>
              <div className="flex items-center space-x-8">
                <div>
                  <div className="text-[10px] text-slate-500 font-bold uppercase mb-1">Status</div>
                  <StatusBadge status="Analysis Complete" type="dot" />
                </div>
                <div>
                  <div className="text-[10px] text-slate-500 font-bold uppercase mb-1">Risk</div>
                  <span className="font-bold text-emerald-400">LOW</span>
                </div>
                <button 
                  onClick={() => onOpenCase("demo")}
                  className="bg-indigo-600 hover:bg-indigo-500 text-white font-bold py-2 px-6 rounded-lg transition-colors shadow-lg shadow-indigo-900/20"
                >
                  OPEN CASE
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
