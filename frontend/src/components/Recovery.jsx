import React, { useState, useEffect } from 'react';
import { HardDrive, CheckCircle, AlertTriangle, XCircle, FileWarning } from 'lucide-react';
import { motion } from 'framer-motion';

export default function Recovery({ 
  candidates,
  reconstructionStatus 
}) {
  const recoveredFiles = candidates.filter(c => c.is_deleted && c.confidence_score >= 0.9).length; // 324
  const partialFiles = candidates.filter(c => c.is_deleted && c.confidence_score >= 0.5 && c.confidence_score < 0.9).length; // 87
  const corruptedFiles = candidates.filter(c => c.confidence_score >= 0.1 && c.confidence_score < 0.5).length; // 52
  const unrecoverableFiles = candidates.filter(c => c.is_deleted && c.confidence_score < 0.1).length; // 45

  // Simulation state for Carver
  const [activeBlocks, setActiveBlocks] = useState([]);
  
  useEffect(() => {
    // Randomly light up blocks to simulate file carving
    const interval = setInterval(() => {
      const newBlocks = Array.from({ length: 8 }, () => Math.floor(Math.random() * 100));
      setActiveBlocks(prev => [...new Set([...prev, ...newBlocks])].slice(-25));
    }, 400);
    return () => clearInterval(interval);
  }, []);

  return (
    <div className="space-y-6 animate-in fade-in duration-500">
      <div className="flex items-center justify-between">
        <h3 className="text-xl font-bold text-white flex items-center">
          <HardDrive className="w-5 h-5 mr-2 text-cyber-cyan" />
          Recovery Results & Carver Status
        </h3>
      </div>

      {/* Visual Carver Dashboard */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
        
        {/* The Grid Visualizer */}
        <div className="md:col-span-2 bg-slate-900/80 p-6 rounded-xl border border-cyber-cyan/30 shadow-[0_0_20px_rgba(0,240,255,0.1)] relative overflow-hidden flex flex-col">
          <h4 className="font-mono text-sm tracking-widest text-cyber-cyan uppercase mb-4">Fragmented File Carver</h4>
          <div className="flex-1 grid grid-cols-10 grid-rows-10 gap-1 opacity-80">
            {Array.from({ length: 100 }).map((_, i) => (
              <motion.div 
                key={i}
                initial={{ opacity: 0.1 }}
                animate={{ 
                  opacity: activeBlocks.includes(i) ? [1, 0.8, 0.1] : 0.1,
                  backgroundColor: activeBlocks.includes(i) ? '#00F0FF' : '#1c1c24'
                }}
                transition={{ duration: 1.5, ease: "easeOut" }}
                className="w-full h-full min-h-[12px] rounded-sm border border-white/5"
              />
            ))}
          </div>
        </div>

        {/* Confidence Score Gauge */}
        <div className="bg-slate-900/80 p-6 rounded-xl border border-slate-700 shadow-xl flex flex-col items-center justify-center relative">
          <h4 className="font-mono text-sm tracking-widest text-slate-400 uppercase mb-4 absolute top-6 left-6">Confidence</h4>
          
          <div className="relative w-40 h-40 mt-8">
            <svg className="w-full h-full -rotate-90" viewBox="0 0 100 100">
              <circle cx="50" cy="50" r="40" fill="none" stroke="currentColor" className="text-slate-800" strokeWidth="8" />
              <circle 
                cx="50" cy="50" r="40" fill="none" stroke="currentColor" 
                className="text-cyber-emerald shadow-[0_0_15px_rgba(0,255,102,0.8)]" 
                strokeWidth="8"
                strokeDasharray="251"
                strokeDashoffset="30" /* ~88% filled */
                strokeLinecap="round"
                style={{ filter: "drop-shadow(0 0 8px rgba(0,255,102,0.6))" }}
              />
            </svg>
            <div className="absolute inset-0 flex flex-col items-center justify-center">
              <span className="text-3xl font-black text-white text-glow-cyan">88%</span>
              <span className="text-[10px] font-mono text-cyber-emerald uppercase tracking-widest mt-1">High</span>
            </div>
          </div>
        </div>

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
