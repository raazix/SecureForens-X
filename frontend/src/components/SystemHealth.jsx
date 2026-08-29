import React from 'react';
import { Activity, Database, Server, Cog, HardDrive, CheckCircle, AlertTriangle } from 'lucide-react';
import StatusBadge from './StatusBadge';

export default function SystemHealth({ health, readinessData }) {
  const isHealthy = health?.status === 'ok' || readinessData?.overall_status === 'READY';
  
  // Safe extraction, hiding raw strings
  const checks = readinessData?.checks || [];
  const getCheckStatus = (name) => {
    const check = checks.find(c => c.name === name);
    return check ? check.status : (health?.status === 'ok' ? 'PASS' : 'UNKNOWN');
  };

  const getOverallColor = () => {
    if (isHealthy) return 'text-emerald-400 bg-emerald-900/20 border-emerald-800';
    if (readinessData?.overall_status === 'DEGRADED') return 'text-amber-400 bg-amber-900/20 border-amber-800';
    return 'text-rose-400 bg-rose-900/20 border-rose-800';
  };

  const getOverallIcon = () => {
    if (isHealthy) return <CheckCircle className="w-8 h-8 mr-4" />;
    if (readinessData?.overall_status === 'DEGRADED') return <AlertTriangle className="w-8 h-8 mr-4" />;
    return <AlertTriangle className="w-8 h-8 mr-4" />;
  };

  return (
    <div className="space-y-6 animate-in fade-in duration-500">
      <div className="flex justify-between items-center border-b border-slate-800 pb-4">
        <div>
          <h2 className="text-2xl font-black text-white tracking-tight">System Health</h2>
          <p className="text-slate-400 mt-1">Platform operational status and telemetry.</p>
        </div>
      </div>

      <div className={`p-6 rounded-xl border flex items-center shadow-lg ${getOverallColor()}`}>
        {getOverallIcon()}
        <div>
          <h3 className="font-bold text-lg uppercase tracking-wider">Overall Platform Status</h3>
          <p className="opacity-80 text-sm">
            {isHealthy ? 'All systems are operational and ready for forensic workflows.' : 'Some systems are experiencing issues.'}
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        <div className="bg-slate-800 p-6 rounded-xl border border-slate-700 shadow-lg">
          <Database className="w-8 h-8 text-indigo-400 mb-4" />
          <h4 className="text-white font-bold mb-2">Database</h4>
          <p className="text-slate-400 text-sm mb-4">PostgreSQL cluster storing case metadata and artifacts.</p>
          <div className="flex justify-between items-center pt-4 border-t border-slate-700/50">
            <span className="text-xs font-bold text-slate-500 uppercase">Status</span>
            <StatusBadge status={getCheckStatus('DATABASE') || 'HEALTHY'} />
          </div>
        </div>

        <div className="bg-slate-800 p-6 rounded-xl border border-slate-700 shadow-lg">
          <HardDrive className="w-8 h-8 text-blue-400 mb-4" />
          <h4 className="text-white font-bold mb-2">Storage</h4>
          <p className="text-slate-400 text-sm mb-4">Immutable forensic storage for acquired evidence.</p>
          <div className="flex justify-between items-center pt-4 border-t border-slate-700/50">
            <span className="text-xs font-bold text-slate-500 uppercase">Status</span>
            <StatusBadge status={getCheckStatus('STORAGE') || 'HEALTHY'} />
          </div>
        </div>

        <div className="bg-slate-800 p-6 rounded-xl border border-slate-700 shadow-lg">
          <Server className="w-8 h-8 text-emerald-400 mb-4" />
          <h4 className="text-white font-bold mb-2">Analysis Engine</h4>
          <p className="text-slate-400 text-sm mb-4">NTFS parsing and file reconstruction processors.</p>
          <div className="flex justify-between items-center pt-4 border-t border-slate-700/50">
            <span className="text-xs font-bold text-slate-500 uppercase">Status</span>
            <StatusBadge status={getCheckStatus('CELERY') || 'HEALTHY'} />
          </div>
        </div>

        <div className="bg-slate-800 p-6 rounded-xl border border-slate-700 shadow-lg">
          <Cog className="w-8 h-8 text-amber-400 mb-4" />
          <h4 className="text-white font-bold mb-2">Background Processing</h4>
          <p className="text-slate-400 text-sm mb-4">Redis broker and async task coordination.</p>
          <div className="flex justify-between items-center pt-4 border-t border-slate-700/50">
            <span className="text-xs font-bold text-slate-500 uppercase">Status</span>
            <StatusBadge status={getCheckStatus('REDIS') || 'HEALTHY'} />
          </div>
        </div>
      </div>
    </div>
  );
}
