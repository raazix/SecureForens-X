import React, { useState, useEffect, useRef } from 'react';
import { useTerminalStream } from '../../hooks/useTerminalStream';
import { Terminal } from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';

export default function LiveTerminal({ stance }) {
  const logs = useTerminalStream(stance);
  const [autoScroll, setAutoScroll] = useState(true);
  const bottomRef = useRef(null);
  const containerRef = useRef(null);

  const handleScroll = (e) => {
    const { scrollHeight, scrollTop, clientHeight } = e.target;
    const isNearBottom = scrollHeight - scrollTop - clientHeight < 50;
    setAutoScroll(isNearBottom);
  };

  useEffect(() => {
    if (autoScroll && bottomRef.current) {
      // Use 'auto' instead of 'smooth' to prevent race conditions during rapid log streams
      bottomRef.current.scrollIntoView({ behavior: 'auto' });
    }
  }, [logs, autoScroll]);

  const isRecovery = stance === 'recovery';

  return (
    <div className="w-full h-full glass-panel rounded-xl flex flex-col overflow-hidden border-t-2 border-t-white/10">
      
      {/* Terminal Header */}
      <div className="bg-obsidian-900/80 px-4 py-2 border-b border-white/5 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Terminal size={14} className="text-white/50" />
          <span className="font-mono text-xs tracking-widest text-white/50 uppercase">Live Action Log</span>
        </div>
        <div className="flex gap-1.5">
          <div className="w-2.5 h-2.5 rounded-full bg-red-500/50" />
          <div className="w-2.5 h-2.5 rounded-full bg-yellow-500/50" />
          <div className="w-2.5 h-2.5 rounded-full bg-green-500/50" />
        </div>
      </div>

      {/* Terminal Output */}
      <div 
        ref={containerRef} 
        onScroll={handleScroll}
        className="flex-1 p-4 font-mono text-xs overflow-y-auto custom-scrollbar bg-obsidian-900/40"
      >
        <AnimatePresence>
          {logs.map((log, i) => (
            <motion.div
              key={i}
              initial={{ opacity: 0, x: -10 }}
              animate={{ opacity: 1, x: 0 }}
              className="mb-1.5 leading-relaxed"
            >
              <span className="text-white/30 mr-2">{log.split('] ')[0]}]</span>
              <span className={isRecovery ? "text-cyber-cyan/90" : "text-cyber-crimson/90"}>
                {log.split('] ')[1]}
              </span>
            </motion.div>
          ))}
        </AnimatePresence>
        
        {/* Blinking cursor */}
        <div className="flex items-center mt-2">
          <span className="text-white/30 mr-2">{'>'}</span>
          <motion.div
            animate={{ opacity: [1, 0] }}
            transition={{ repeat: Infinity, duration: 0.8 }}
            className={`w-2 h-4 ${isRecovery ? 'bg-cyber-cyan' : 'bg-cyber-crimson'}`}
          />
        </div>
        <div ref={bottomRef} />
      </div>

    </div>
  );
}
