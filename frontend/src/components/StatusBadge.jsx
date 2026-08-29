import React from 'react';

export default function StatusBadge({ status, type = 'default' }) {
  const normalized = (status || '').toUpperCase();
  
  let styles = 'bg-slate-800 text-slate-400 border-slate-700'; // default
  
  if (['PASS', 'VALID', 'HEALTHY', 'COMPLETED', 'ANALYSIS COMPLETE', 'FULLY RECOVERED', 'COMPLIANT', 'READ-ONLY', 'VERIFIED'].includes(normalized) || normalized.includes('COMPLETE') || normalized.includes('VERIFIED')) {
    styles = 'bg-emerald-900/30 text-emerald-400 border-emerald-800';
  } else if (['WARNING', 'DEGRADED', 'PARTIAL', 'PARTIALLY RECOVERED'].includes(normalized)) {
    styles = 'bg-amber-900/30 text-amber-400 border-amber-800';
  } else if (['FAIL', 'INVALID', 'CRITICAL', 'UNRECOVERABLE', 'CORRUPTED', 'ERROR'].includes(normalized)) {
    styles = 'bg-rose-900/30 text-rose-400 border-rose-800';
  } else if (['ACTIVE', 'IN PROGRESS', 'QUEUED'].includes(normalized) || normalized.includes('PROCESSING')) {
    styles = 'bg-indigo-900/30 text-indigo-400 border-indigo-800';
  }

  return (
    <span className={`px-2.5 py-1 rounded-full text-xs font-bold border inline-flex items-center ${styles}`}>
      {type === 'dot' && <span className="w-1.5 h-1.5 rounded-full bg-current mr-1.5 opacity-70"></span>}
      {status}
    </span>
  );
}
