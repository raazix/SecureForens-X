import React, { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import DualStanceToggle from './components/layout/DualStanceToggle';
import LiveTerminal from './components/shared/LiveTerminal';

export default function App() {
  const [stance, setStance] = useState('recovery'); // 'recovery' or 'sanitization'

  return (
    <div className="relative min-h-screen w-full bg-obsidian-900 overflow-hidden font-sans text-white">
      
      {/* Background Animated Crossfade based on Stance */}
      <AnimatePresence mode="wait">
        {stance === 'recovery' ? (
          <motion.div
            key="bg-recovery"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.8 }}
            className="absolute inset-0 bg-[radial-gradient(ellipse_at_top,_var(--tw-gradient-stops))] from-cyber-cyan/10 via-obsidian-900 to-obsidian-900 pointer-events-none"
          />
        ) : (
          <motion.div
            key="bg-sanitization"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.8 }}
            className="absolute inset-0 bg-[radial-gradient(ellipse_at_top,_var(--tw-gradient-stops))] from-cyber-crimson/15 via-obsidian-900 to-obsidian-900 pointer-events-none"
          />
        )}
      </AnimatePresence>

      {/* Main UI Container */}
      <div className="relative z-10 h-screen flex flex-col p-6">
        
        {/* Header / Global Toggle */}
        <header className="flex justify-between items-center w-full max-w-7xl mx-auto">
          <div className="flex items-center gap-4">
            <div className="w-10 h-10 border border-white/20 rounded-md flex items-center justify-center bg-white/5">
              <span className="font-mono font-bold tracking-tighter text-xl">SF</span>
            </div>
            <div>
              <h1 className="font-mono text-lg font-semibold tracking-wider">SECUREFORENS-X</h1>
              <p className="text-xs text-white/40 uppercase tracking-widest font-mono">Unified Command Center</p>
            </div>
          </div>

          <DualStanceToggle stance={stance} setStance={setStance} />
          
          <div className="w-[200px] flex justify-end">
            <span className="px-3 py-1 bg-obsidian-800 border border-white/10 rounded-full text-xs font-mono text-white/50 flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-cyber-emerald animate-pulse" />
              SYSTEM ONLINE
            </span>
          </div>
        </header>

        {/* Dashboard Grid */}
        <main className="flex-1 w-full max-w-7xl mx-auto mt-8 grid grid-cols-12 gap-6 pb-6">
          
          {/* Left Column (Hardware & Action Space) */}
          <div className="col-span-8 flex flex-col gap-6 h-full">
            
            {/* Visualizer Placeholder */}
            <div className={`flex-1 glass-panel rounded-xl flex items-center justify-center border-l-4 ${stance === 'recovery' ? 'border-cyber-cyan border-glow-recovery' : 'border-cyber-crimson border-glow-sanitization'}`}>
              <div className="text-center">
                <p className="font-mono text-white/30 tracking-widest uppercase mb-2">Primary Visualization Space</p>
                <h2 className={`text-2xl font-mono ${stance === 'recovery' ? 'text-cyber-cyan' : 'text-cyber-crimson'}`}>
                  {stance === 'recovery' ? 'Fragmented Carver Active' : 'Wipe Protocol Armed'}
                </h2>
              </div>
            </div>

            {/* Live Terminal */}
            <div className="h-64 shrink-0">
              <LiveTerminal stance={stance} />
            </div>

          </div>

          {/* Right Column (Sidebars / Audit) */}
          <div className="col-span-4 flex flex-col gap-6 h-full">
            <div className="flex-1 glass-panel rounded-xl p-6">
              <h3 className="font-mono text-sm tracking-widest text-white/50 uppercase border-b border-white/10 pb-4 mb-4">Chain of Custody</h3>
              {/* Custody panel stub */}
              <div className="space-y-4">
                {[1, 2, 3].map(i => (
                  <div key={i} className="flex gap-4 items-start">
                    <div className="mt-1 w-2 h-2 rounded-full bg-cyber-emerald" />
                    <div>
                      <p className="font-mono text-xs text-white/70">Block #{4928 + i}</p>
                      <p className="font-mono text-[10px] text-white/40">SHA-256 Verified</p>
                    </div>
                  </div>
                ))}
              </div>
            </div>
            
            <div className="h-48 shrink-0 glass-panel rounded-xl p-6">
              <h3 className="font-mono text-sm tracking-widest text-white/50 uppercase border-b border-white/10 pb-4 mb-4">Device Status</h3>
               <div className="flex items-center gap-4 mt-4">
                  <div className="w-12 h-12 rounded-full border-2 border-cyber-cyan/30 flex items-center justify-center relative">
                    <div className="absolute inset-0 rounded-full border-t-2 border-cyber-cyan animate-spin" />
                  </div>
                  <div>
                    <p className="font-mono text-sm">NVMe_Drive_01</p>
                    <p className="font-mono text-xs text-cyber-cyan">Reading Sectors...</p>
                  </div>
               </div>
            </div>
          </div>

        </main>
      </div>
    </div>
  );
}
