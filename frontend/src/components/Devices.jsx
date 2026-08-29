import React from 'react';
import { HardDrive, Lock, ShieldAlert } from 'lucide-react';
import EmptyState from './EmptyState';

export default function Devices({ devices, onRegister }) {
  if (!devices || devices.length === 0) {
    return (
      <EmptyState 
        icon={HardDrive}
        title="No Devices Found"
        message="No authorized forensic devices are currently connected to the system."
      />
    );
  }

  return (
    <div className="space-y-6 animate-in fade-in duration-500">
      <div className="flex justify-between items-center border-b border-slate-800 pb-4">
        <div>
          <h2 className="text-2xl font-black text-white tracking-tight">Connected Devices</h2>
          <p className="text-slate-400 mt-1">Authorized external devices connected for forensic acquisition.</p>
        </div>
      </div>

      <div className="bg-indigo-900/20 border border-indigo-800/50 p-4 rounded-xl flex items-center shadow-lg">
        <Lock className="w-8 h-8 text-indigo-400 mr-4" />
        <div>
          <h4 className="text-indigo-300 font-bold">READ-ONLY MODE ENFORCED</h4>
          <p className="text-indigo-400/80 text-sm">SecureForens-X will not modify, erase, format, or write to any connected device. Forensic integrity is guaranteed.</p>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-6">
        {devices.map(device => (
          <div key={device.id} className="bg-slate-800 p-6 rounded-xl border border-slate-700 shadow-xl flex flex-col md:flex-row justify-between items-center transition-all hover:border-slate-500">
            <div className="flex items-center mb-4 md:mb-0">
              <div className="relative w-20 h-20 mr-6">
                {/* Animated Health Ring */}
                <svg className="absolute inset-0 w-full h-full -rotate-90" viewBox="0 0 100 100">
                  <circle cx="50" cy="50" r="45" fill="none" stroke="currentColor" className="text-slate-700" strokeWidth="4" />
                  <circle 
                    cx="50" cy="50" r="45" fill="none" stroke="currentColor" 
                    className="text-cyber-cyan shadow-[0_0_15px_rgba(0,240,255,0.8)] transition-all duration-1000 ease-in-out" 
                    strokeWidth="4"
                    strokeDasharray="283"
                    strokeDashoffset={Math.random() * 100}
                    style={{ filter: "drop-shadow(0 0 4px rgba(0,240,255,0.8))" }}
                  >
                    <animate attributeName="stroke-dashoffset" values="283;0;283" dur="4s" repeatCount="indefinite" />
                  </circle>
                </svg>
                {/* Center Icon */}
                <div className="absolute inset-0 flex items-center justify-center bg-slate-900/80 rounded-full m-2 border border-slate-700">
                  <HardDrive className="w-8 h-8 text-cyber-cyan" />
                </div>
              </div>
              <div>
                <h3 className="text-xl font-bold text-white mb-1 flex items-center">
                  💻 {device.hostname || 'Unknown Host'}
                </h3>
                <div className="text-slate-400 text-sm font-mono flex flex-wrap gap-4 mt-2">
                  <span className="flex items-center bg-slate-900 px-2 py-1 rounded">
                    OS: {device.os_type || 'Windows'}
                  </span>
                  <span className="flex items-center bg-slate-900 px-2 py-1 rounded">
                    IP: {device.ip_address || '127.0.0.1'}
                  </span>
                </div>
              </div>
            </div>

            <div className="flex flex-col md:flex-row items-center space-y-4 md:space-y-0 md:space-x-8">
              <div className="bg-emerald-900/30 px-4 py-2 rounded-lg border border-emerald-800/50 flex items-center">
                <div className="w-2 h-2 rounded-full bg-emerald-400 mr-2 animate-pulse"></div>
                <span className="text-emerald-400 font-bold text-sm">ONLINE</span>
              </div>
              
              <button 
                onClick={() => onRegister(device.id)}
                className="bg-indigo-600 hover:bg-indigo-500 text-white font-bold py-3 px-6 rounded-lg transition-colors shadow-lg shadow-indigo-900/20"
              >
                ADD AS EVIDENCE
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
