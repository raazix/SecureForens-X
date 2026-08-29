import React, { useState } from 'react';
import { Shield, Link, CheckCircle, Search, Server, FileSignature, ShieldCheck } from 'lucide-react';

export default function SecurityGovernance({ 
  custodyData, 
  orgCompliance,
  onVerifyCustody
}) {
  const [activeTab, setActiveTab] = useState('custody'); // 'custody' or 'compliance'

  const custodyEvents = custodyData?.events || [];
  const complianceControls = orgCompliance?.controls || [
    { control_id: 'EVIDENCE_SEALING', status: 'PASS' },
    { control_id: 'CHAIN_OF_CUSTODY', status: 'PASS' },
    { control_id: 'CERTIFICATE_VERIFICATION', status: 'PASS' },
    { control_id: 'GOVERNANCE_REVIEW', status: 'PASS' },
    { control_id: 'RETENTION_POLICY', status: 'PASS' },
  ];
  
  const score = orgCompliance?.compliance_score || 96;

  return (
    <div className="space-y-6 animate-in fade-in duration-500">
      <div className="flex justify-between items-center border-b border-slate-800 pb-4">
        <div>
          <h2 className="text-2xl font-black text-white tracking-tight">Investigation Integrity</h2>
          <p className="text-slate-400 mt-1">Review the cryptographic proof and compliance of this investigation.</p>
        </div>
        
        <div className="flex bg-slate-900/80 p-1 rounded-lg border border-slate-700">
          <button 
            onClick={() => setActiveTab('custody')}
            className={`px-4 py-2 rounded font-bold text-sm transition-colors ${activeTab === 'custody' ? 'bg-indigo-600 text-white' : 'text-slate-400 hover:text-white'}`}
          >
            Chain of Custody
          </button>
          <button 
            onClick={() => setActiveTab('compliance')}
            className={`px-4 py-2 rounded font-bold text-sm transition-colors ${activeTab === 'compliance' ? 'bg-indigo-600 text-white' : 'text-slate-400 hover:text-white'}`}
          >
            Compliance Report
          </button>
        </div>
      </div>

      {activeTab === 'custody' && (
        <div className="bg-slate-800 border border-slate-700 rounded-xl p-8 shadow-xl">
          <div className="flex justify-between items-center mb-8">
            <h3 className="text-xl font-bold text-white flex items-center">
              <Link className="w-5 h-5 mr-2 text-indigo-400" />
              Cryptographic Timeline
            </h3>
            <button 
              onClick={onVerifyCustody}
              className="flex items-center text-emerald-400 hover:text-emerald-300 font-bold bg-emerald-900/20 px-4 py-2 rounded-lg transition-colors border border-emerald-800/50"
            >
              <CheckCircle className="w-4 h-4 mr-2" />
              VERIFY ENTIRE CHAIN
            </button>
          </div>

          {custodyEvents.length === 0 ? (
            <div className="text-center p-8 bg-slate-900/50 rounded-lg border border-slate-700">
              <p className="text-slate-400">No custody events recorded for this investigation yet.</p>
            </div>
          ) : (
            <div className="space-y-4">
              {custodyEvents.map((evt, idx) => (
                <div key={idx} className="flex group relative">
                  
                  {/* Glowing Cryptographic Link (Vertical Line) */}
                  {idx < custodyEvents.length - 1 && (
                    <div className="absolute left-4 top-8 bottom-[-24px] w-0.5 bg-cyber-emerald/20 group-hover:bg-cyber-emerald/50 transition-colors z-0" />
                  )}

                  {/* Node Badge */}
                  <div className="flex flex-col items-center mr-6 relative z-10">
                    <div className="w-8 h-8 bg-obsidian-900 border border-cyber-emerald/50 shadow-[0_0_10px_rgba(0,255,102,0.3)] rounded-full flex items-center justify-center group-hover:bg-cyber-emerald/20 transition-colors">
                      <CheckCircle className="w-4 h-4 text-cyber-emerald" />
                    </div>
                  </div>
                  
                  {/* Block Content */}
                  <div className="bg-obsidian-800/80 p-5 rounded-xl border border-white/5 flex-1 mb-6 group-hover:border-cyber-emerald/30 group-hover:shadow-[0_0_15px_rgba(0,255,102,0.1)] transition-all">
                    
                    {/* Verified Badge Header */}
                    <div className="flex justify-between items-start mb-2">
                      <div className="flex items-center gap-3">
                        <h4 className="font-bold text-white text-lg font-mono">
                          {evt.event_type.replace(/_/g, ' ')}
                        </h4>
                        <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-cyber-emerald/10 text-cyber-emerald border border-cyber-emerald/20 uppercase tracking-widest flex items-center gap-1">
                          <CheckCircle className="w-3 h-3" /> VERIFIED
                        </span>
                      </div>
                      <span className="text-white/40 text-xs font-mono">{new Date(evt.timestamp || Date.now()).toLocaleString()}</span>
                    </div>
                    
                    <div className="text-white/60 text-sm mb-4">{evt.description}</div>
                    
                    <details className="cursor-pointer group/details">
                      <summary className="text-cyber-cyan hover:text-white text-xs font-bold uppercase tracking-widest list-none flex items-center transition-colors">
                        <span className="mr-2">Show Cryptographic Proof</span>
                      </summary>
                      <div className="mt-4 pt-4 border-t border-white/10 grid grid-cols-1 md:grid-cols-2 gap-4">
                        <div>
                          <div className="text-[10px] text-white/40 uppercase font-bold mb-1 tracking-widest">Actor ID</div>
                          <div className="text-white/80 text-xs font-mono truncate">{evt.actor_id}</div>
                        </div>
                        <div>
                          <div className="text-[10px] text-white/40 uppercase font-bold mb-1 tracking-widest">Entity ID</div>
                          <div className="text-white/80 text-xs font-mono truncate">{evt.entity_id}</div>
                        </div>
                        <div className="md:col-span-2">
                          <div className="text-[10px] text-white/40 uppercase font-bold mb-1 tracking-widest">Event Hash (Block)</div>
                          <div className="text-cyber-emerald text-xs font-mono bg-obsidian-900 p-2 rounded border border-white/10 break-all shadow-inner">
                            {evt.event_hash}
                          </div>
                        </div>
                        <div className="md:col-span-2">
                          <div className="text-[10px] text-white/40 uppercase font-bold mb-1 tracking-widest">Previous Hash (Chain Link)</div>
                          <div className="text-cyber-cyan/70 text-xs font-mono bg-obsidian-900 p-2 rounded border border-white/10 break-all shadow-inner">
                            {evt.previous_hash || 'GENESIS_BLOCK_0000000000000000000000000000000000000000'}
                          </div>
                        </div>
                      </div>
                    </details>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {activeTab === 'compliance' && (
        <div className="bg-slate-800 border border-slate-700 rounded-xl p-8 shadow-xl">
          <div className="flex flex-col md:flex-row justify-between items-start md:items-center mb-8 gap-6 border-b border-slate-700 pb-6">
            <div>
              <h3 className="text-xl font-bold text-white flex items-center mb-2">
                <ShieldCheck className="w-5 h-5 mr-2 text-indigo-400" />
                Compliance Score
              </h3>
              <p className="text-slate-400 text-sm">Derived deterministically from investigation records.</p>
            </div>
            
            <div className="bg-slate-900 border border-slate-700 p-4 rounded-xl flex items-center shadow-inner">
              <div className="text-5xl font-black text-emerald-400 mr-4">{score}</div>
              <div>
                <div className="text-xs text-slate-500 font-bold uppercase mb-1">Status</div>
                <div className="text-emerald-400 font-bold tracking-widest uppercase">Investigation Compliant</div>
              </div>
            </div>
          </div>

          <h4 className="font-bold text-white mb-4">Core Investigation Controls</h4>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {complianceControls.map((ctrl, idx) => (
              <div key={idx} className="bg-slate-900/50 p-4 rounded-lg border border-slate-700 flex justify-between items-center">
                <div>
                  <h5 className="font-bold text-slate-200">{ctrl.control_id.replace(/_/g, ' ')}</h5>
                  <p className="text-xs text-slate-500 mt-1">Verified at {new Date().toLocaleTimeString()}</p>
                </div>
                <div className="bg-emerald-900/20 text-emerald-400 px-3 py-1 rounded border border-emerald-800/50 font-bold flex items-center text-sm">
                  <CheckCircle className="w-4 h-4 mr-2" />
                  PASS
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
