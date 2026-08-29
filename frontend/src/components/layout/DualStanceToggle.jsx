import React from 'react';
import { motion } from 'framer-motion';
import { ShieldAlert, Activity } from 'lucide-react';
import clsx from 'clsx';
import { twMerge } from 'tailwind-merge';

export function cn(...inputs) {
  return twMerge(clsx(inputs));
}

export default function DualStanceToggle({ stance, setStance }) {
  const isRecovery = stance === 'recovery';

  return (
    <div className="flex justify-center my-2 md:my-8 z-50 relative w-full md:w-auto overflow-hidden">
      <div className="relative flex items-center p-1 bg-obsidian-900 rounded-full border border-white/10 shadow-[0_0_20px_rgba(0,0,0,0.5)]">
        
        {/* Background Highlight that slides */}
        <motion.div
          className={cn(
            "absolute h-[calc(100%-8px)] w-[calc(50%-4px)] rounded-full",
            isRecovery 
              ? "bg-cyber-cyan/10 border border-cyber-cyan/30 shadow-[0_0_15px_rgba(0,240,255,0.2)]" 
              : "bg-cyber-crimson/10 border border-cyber-crimson/30 shadow-[0_0_15px_rgba(255,42,42,0.2)]"
          )}
          layout
          transition={{ type: "spring", stiffness: 300, damping: 25 }}
          style={{
            left: isRecovery ? "4px" : "calc(50%)",
          }}
        />

        {/* Recovery Button */}
        <button
          onClick={() => setStance('recovery')}
          className={cn(
            "relative z-10 flex items-center justify-center gap-2 px-4 md:px-8 py-2 md:py-3 w-32 md:w-48 rounded-full transition-colors duration-300",
            isRecovery ? "text-cyber-cyan text-glow-cyan" : "text-white/40 hover:text-white/80"
          )}
        >
          <Activity size={18} className={isRecovery ? "animate-pulse hidden sm:block" : "hidden sm:block"} />
          <span className="font-mono text-xs md:text-sm tracking-widest uppercase">Recovery</span>
        </button>

        {/* Sanitization Button */}
        <button
          onClick={() => setStance('sanitization')}
          className={cn(
            "relative z-10 flex items-center justify-center gap-2 px-4 md:px-8 py-2 md:py-3 w-36 md:w-48 rounded-full transition-colors duration-300",
            !isRecovery ? "text-cyber-crimson text-glow-crimson" : "text-white/40 hover:text-white/80"
          )}
        >
          <ShieldAlert size={18} className={!isRecovery ? "animate-pulse hidden sm:block" : "hidden sm:block"} />
          <span className="font-mono text-xs md:text-sm tracking-widest uppercase">Sanitization</span>
        </button>

      </div>
    </div>
  );
}
