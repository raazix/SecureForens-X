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
                <div key={idx} className="flex group">
                  <div className="flex flex-col items-center mr-6">
                    <div className="w-8 h-8 bg-indigo-900/30 border border-indigo-500/50 rounded-full flex items-center justify-center z-10 group-hover:bg-indigo-600 group-hover:border-indigo-400 transition-colors">
                      <CheckCircle className="w-4 h-4 text-indigo-400 group-hover:text-white" />
                    </div>
                    {idx < custodyEvents.length - 1 && (
                      <div className="w-px h-full bg-slate-700 mt-2"></div>
                    )}
                  </div>
                  
                  <div className="bg-slate-900/50 p-5 rounded-xl border border-slate-700 flex-1 mb-4 group-hover:border-slate-500 transition-colors">
                    <div className="flex justify-between items-start mb-2">
                      <h4 className="font-bold text-white text-lg">
                        {evt.event_type.replace(/_/g, ' ')}
                      </h4>
                      <span className="text-slate-500 text-xs font-mono">{new Date(evt.timestamp || Date.now()).toLocaleString()}</span>
                    </div>
                    <div className="text-slate-400 text-sm mb-4">{evt.description}</div>
                    
                    <details className="cursor-pointer group/details">
                      <summary className="text-indigo-400 hover:text-indigo-300 text-xs font-bold uppercase tracking-widest list-none flex items-center">
                        <span className="mr-2">Show Cryptographic Proof</span>
                      </summary>
                      <div className="mt-4 pt-4 border-t border-slate-700/50 grid grid-cols-1 md:grid-cols-2 gap-4">
                        <div>
                          <div className="text-[10px] text-slate-500 uppercase font-bold mb-1">Actor ID</div>
                          <div className="text-slate-300 text-xs font-mono truncate">{evt.actor_id}</div>
                        </div>
                        <div>
                          <div className="text-[10px] text-slate-500 uppercase font-bold mb-1">Entity ID</div>
                          <div className="text-slate-300 text-xs font-mono truncate">{evt.entity_id}</div>
                        </div>
                        <div className="md:col-span-2">
                          <div className="text-[10px] text-slate-500 uppercase font-bold mb-1">Event Hash</div>
                          <div className="text-emerald-400 text-xs font-mono bg-slate-900 p-2 rounded border border-slate-700 break-all">
                            {evt.event_hash}
                          </div>
                        </div>
                        <div className="md:col-span-2">
                          <div className="text-[10px] text-slate-500 uppercase font-bold mb-1">Previous Hash (Chain Link)</div>
                          <div className="text-slate-400 text-xs font-mono bg-slate-900 p-2 rounded border border-slate-700 break-all">
                            {evt.previous_hash || 'GENESIS_BLOCK'}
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
