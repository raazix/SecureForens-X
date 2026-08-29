import React, { useState } from 'react';
import { FileText, Download, CheckCircle, Database } from 'lucide-react';
import StatusBadge from './StatusBadge';

export default function Reports({ 
  selectedCase, 
  caseExports, 
  isGeneratingExport, 
  onGenerateExport,
  onDownloadExport 
}) {
  const [exportMode, setExportMode] = useState('METADATA_ONLY'); // METADATA_ONLY or FULL_EVIDENCE

  if (!selectedCase) {
    return (
      <div className="flex flex-col items-center justify-center py-20 border border-dashed border-slate-700 rounded-2xl bg-slate-800/20 text-center">
        <FileText className="w-12 h-12 text-slate-600 mb-4" />
        <h3 className="text-xl font-bold text-white mb-2">No Case Selected</h3>
        <p className="text-slate-400">Select a case to view and generate reports.</p>
      </div>
    );
  }

  return (
    <div className="space-y-6 animate-in fade-in duration-500">
      <div className="flex items-center justify-between border-b border-slate-800 pb-4">
        <div>
          <h2 className="text-2xl font-black text-white tracking-tight">Investigation Reports</h2>
          <p className="text-slate-400 mt-1">Export and download final investigation results.</p>
        </div>
      </div>

      <div className="bg-slate-800 border border-slate-700 rounded-xl p-8 shadow-xl">
        <h3 className="text-xl font-bold text-white mb-6">Generate New Report</h3>
        
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-8">
          <div 
            onClick={() => setExportMode('METADATA_ONLY')}
            className={`cursor-pointer border rounded-xl p-6 transition-all ${
              exportMode === 'METADATA_ONLY' 
                ? 'bg-indigo-900/30 border-indigo-500 shadow-lg shadow-indigo-900/20' 
                : 'bg-slate-900/50 border-slate-700 hover:border-slate-500'
            }`}
          >
            <div className="flex justify-between items-start mb-4">
              <FileText className={`w-8 h-8 ${exportMode === 'METADATA_ONLY' ? 'text-indigo-400' : 'text-slate-500'}`} />
              {exportMode === 'METADATA_ONLY' && <CheckCircle className="w-5 h-5 text-indigo-400" />}
            </div>
            <h4 className="font-bold text-white text-lg">Metadata Only</h4>
            <p className="text-slate-400 text-sm mt-2">Recommended for normal investigation reports. Includes findings, audit trail, and chain of custody. Fast generation.</p>
          </div>

          <div 
            onClick={() => setExportMode('FULL_EVIDENCE')}
            className={`cursor-pointer border rounded-xl p-6 transition-all ${
              exportMode === 'FULL_EVIDENCE' 
                ? 'bg-indigo-900/30 border-indigo-500 shadow-lg shadow-indigo-900/20' 
                : 'bg-slate-900/50 border-slate-700 hover:border-slate-500'
            }`}
          >
            <div className="flex justify-between items-start mb-4">
              <Database className={`w-8 h-8 ${exportMode === 'FULL_EVIDENCE' ? 'text-indigo-400' : 'text-slate-500'}`} />
              {exportMode === 'FULL_EVIDENCE' && <CheckCircle className="w-5 h-5 text-indigo-400" />}
            </div>
            <h4 className="font-bold text-white text-lg">Full Evidence</h4>
            <p className="text-slate-400 text-sm mt-2">Includes the entire acquired evidence package and all recovered files. May be very large and slow to generate.</p>
          </div>
        </div>

        <button 
          onClick={() => onGenerateExport(selectedCase.id, exportMode === 'FULL_EVIDENCE')}
          disabled={isGeneratingExport}
          className="w-full bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 disabled:cursor-not-allowed text-white font-bold py-4 px-8 rounded-xl transition-colors shadow-lg shadow-indigo-900/20 text-lg flex justify-center items-center"
        >
          {isGeneratingExport ? (
            <>
              <div className="w-5 h-5 border-2 border-white border-t-transparent rounded-full animate-spin mr-3"></div>
              GENERATING EXPORT...
            </>
          ) : (
            'GENERATE EXPORT'
          )}
        </button>
      </div>

      <div className="mt-8">
        <h3 className="text-lg font-bold text-white mb-4">Available Reports</h3>
        
        {caseExports.length === 0 ? (
          <div className="bg-slate-800/50 border border-slate-700 rounded-xl p-8 text-center">
            <p className="text-slate-400">No reports generated for this case yet.</p>
          </div>
        ) : (
          <div className="space-y-4">
            {caseExports.map(exp => (
              <div key={exp.id} className="bg-slate-800 border border-slate-700 p-6 rounded-xl flex justify-between items-center hover:border-slate-500 transition-all">
                <div>
                  <h4 className="font-bold text-white flex items-center">
                    <FileText className="w-4 h-4 mr-2 text-indigo-400" />
                    {exp.export_type === 'FULL' ? 'Full Evidence Export' : 'Metadata Report'}
                  </h4>
                  <div className="text-slate-400 text-sm mt-1">Generated: {new Date(exp.created_at || Date.now()).toLocaleString()}</div>
                </div>
                
                <div className="flex items-center space-x-6">
                  <StatusBadge status={exp.status} />
                  
                  {exp.status === 'COMPLETED' && (
                    <button 
                      onClick={() => onDownloadExport(exp.id)}
                      className="flex items-center text-emerald-400 hover:text-emerald-300 font-bold bg-emerald-900/20 px-4 py-2 rounded-lg transition-colors"
                    >
                      <Download className="w-4 h-4 mr-2" />
                      DOWNLOAD
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
