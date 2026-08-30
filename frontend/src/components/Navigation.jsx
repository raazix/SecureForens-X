import React from 'react';
import { Activity, FolderOpen, HardDrive, FileSearch, Database, Link, Award, Shield, FileText, ShieldAlert } from 'lucide-react';

export default function Navigation({ activeTab, setActiveTab }) {
  const mainNav = [
    { id: 'dashboard', icon: Activity, label: 'Dashboard' },
    { id: 'cases', icon: FolderOpen, label: 'Cases' },
    { id: 'evidence', icon: Database, label: 'Evidence' },
    { id: 'analysis', icon: FileSearch, label: 'Analysis' },
    { id: 'recovery', icon: HardDrive, label: 'Recovery' },
    { id: 'reports', icon: FileText, label: 'Reports' },
  ];

  const securityNav = [
    { id: 'custody', icon: Link, label: 'Chain of Custody' },
    { id: 'audit', icon: Shield, label: 'Audit' },
  ];

  const systemNav = [
    { id: 'devices', icon: HardDrive, label: 'Devices' },
    { id: 'sanitization', icon: ShieldAlert, label: 'Sanitization' },
    { id: 'health', icon: Activity, label: 'System Health' },
  ];

  const renderNavSection = (title, items) => (
    <div className="mb-6">
      <h3 className="text-[10px] font-black text-slate-500 uppercase tracking-widest mb-3 px-4">{title}</h3>
      <div className="space-y-1">
        {items.map(tab => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={`w-full flex items-center space-x-3 px-4 py-2.5 rounded-lg text-left transition-colors text-sm ${
              activeTab === tab.id 
                ? 'bg-indigo-600/10 text-indigo-400 font-bold border border-indigo-500/20 shadow-lg shadow-indigo-900/10' 
                : 'text-slate-400 hover:bg-slate-800/50 hover:text-slate-200 border border-transparent'
            }`}
          >
            <tab.icon className="w-4 h-4" />
            <span>{tab.label}</span>
          </button>
        ))}
      </div>
    </div>
  );

  return (
    <nav className="w-64 bg-slate-900/40 border-r border-slate-800 p-4 flex flex-col overflow-y-auto">
      {renderNavSection("Main", mainNav)}
      {renderNavSection("Security", securityNav)}
      {renderNavSection("System", systemNav)}
      
      <div className="mt-auto pt-6 border-t border-slate-800">
        <div className="px-4 text-xs">
          <div className="text-slate-400 font-bold mb-1">Current User</div>
          <div className="text-white truncate">investigator@demo.local</div>
          <div className="text-indigo-400 font-mono mt-1">Role: INVESTIGATOR</div>
          <div className="text-slate-500 font-mono mt-1">Org: DEMO</div>
          <button className="text-rose-400 hover:text-rose-300 font-bold mt-4 transition-colors">
            Logout
          </button>
        </div>
      </div>
    </nav>
  );
}
