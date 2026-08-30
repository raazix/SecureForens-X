import React from 'react';
import { ShieldAlert, Search, Trash2, CheckCircle, AlertTriangle } from 'lucide-react';

export default function Sanitization({ 
  targetPath, 
  setTargetPath,
  targetAnalysis,
  fileJobStatus,
  onAnalyze,
  onCreateJob,
  onExecuteJob
}) {
  return (
    <div className="space-y-6 animate-in fade-in duration-500 max-w-4xl">
      <div className="flex justify-between items-center border-b border-slate-800 pb-4">
        <div>
          <h2 className="text-2xl font-black text-white tracking-tight flex items-center gap-2">
            <ShieldAlert className="text-cyber-crimson w-8 h-8" />
            File Sanitization (Erasure)
          </h2>
          <p className="text-slate-400 mt-1">Permanently erase files or folders in a secure sandbox.</p>
        </div>
      </div>

      <div className="bg-slate-800/50 p-6 rounded-xl border border-slate-700 shadow-xl space-y-4">
        <h3 className="text-lg font-bold text-white">Target Selection</h3>
        <div className="flex gap-4">
          <input 
            type="text" 
            value={targetPath}
            onChange={(e) => setTargetPath(e.target.value)}
            placeholder="Enter absolute path (e.g., demo/my_test_sandbox/)"
            className="flex-1 bg-slate-900 border border-slate-700 rounded-lg px-4 py-2 text-white focus:outline-none focus:border-cyber-cyan"
            disabled={fileJobStatus && fileJobStatus.operation_status !== 'FAILED' && fileJobStatus.operation_status !== 'VERIFICATION_FAILED'}
          />
          <button 
            onClick={onAnalyze}
            disabled={!targetPath || (fileJobStatus && fileJobStatus.operation_status !== 'FAILED' && fileJobStatus.operation_status !== 'VERIFICATION_FAILED')}
            className="bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white font-bold py-2 px-6 rounded-lg transition-colors flex items-center gap-2"
          >
            <Search size={18} />
            Analyze
          </button>
        </div>
      </div>

      {targetAnalysis && (
        <div className={`p-6 rounded-xl border shadow-xl ${targetAnalysis.allowed ? 'bg-indigo-900/20 border-indigo-800/50' : 'bg-red-900/20 border-red-800/50'}`}>
          <div className="flex justify-between items-start mb-4">
            <div>
              <h3 className="text-lg font-bold text-white mb-2">Analysis Results</h3>
              <p className="text-sm text-slate-300 font-mono">Target: {targetAnalysis.path}</p>
              <p className="text-sm text-slate-300 font-mono">Type: {targetAnalysis.target_type}</p>
              {targetAnalysis.target_type === 'FOLDER' ? (
                <p className="text-sm text-slate-300 font-mono">Files: {targetAnalysis.file_count}</p>
              ) : null}
              <p className="text-sm text-slate-300 font-mono">Size: {(targetAnalysis.size / 1024).toFixed(2)} KB</p>
            </div>
            <div className={`px-3 py-1 rounded font-bold text-sm ${targetAnalysis.allowed ? 'bg-green-500/20 text-green-400' : 'bg-red-500/20 text-red-400'}`}>
              {targetAnalysis.allowed ? 'SAFE FOR DEMO' : 'BLOCKED'}
            </div>
          </div>
          
          {!targetAnalysis.allowed && (
            <p className="text-red-400 text-sm mt-2"><AlertTriangle className="inline w-4 h-4 mr-1"/> {targetAnalysis.reason}</p>
          )}

          {targetAnalysis.allowed && (!fileJobStatus || fileJobStatus.operation_status === 'FAILED') && (
             <div className="mt-6">
                <button 
                  onClick={onCreateJob}
                  className="bg-cyber-crimson/80 hover:bg-cyber-crimson text-white font-bold py-3 px-6 rounded-lg transition-colors w-full flex justify-center items-center gap-2"
                >
                  <ShieldAlert size={20} />
                  Confirm and Create Erasure Job
                </button>
             </div>
          )}
        </div>
      )}

      {fileJobStatus && (
        <div className="bg-slate-800/50 p-6 rounded-xl border border-slate-700 shadow-xl">
           <h3 className="text-lg font-bold text-white mb-4">Job Status</h3>
           <div className="grid grid-cols-2 gap-4 font-mono text-sm mb-6">
             <div className="text-slate-400">Job ID:</div>
             <div className="text-white">{fileJobStatus.sanitization_job_id || fileJobStatus.id}</div>
             <div className="text-slate-400">Status:</div>
             <div className={`font-bold ${
               fileJobStatus.operation_status === 'COMPLETED' ? 'text-green-400' :
               fileJobStatus.operation_status === 'FAILED' ? 'text-red-400' :
               'text-cyber-amber'
             }`}>
               {fileJobStatus.operation_status}
             </div>
             {fileJobStatus.verification_result && (
               <>
                 <div className="text-slate-400">Verification:</div>
                 <div className={fileJobStatus.verification_result === 'PASSED' ? 'text-green-400' : 'text-red-400'}>
                   {fileJobStatus.verification_result}
                 </div>
               </>
             )}
             {fileJobStatus.error_reason && (
               <>
                 <div className="text-slate-400">Error:</div>
                 <div className="text-red-400">{fileJobStatus.error_reason}</div>
               </>
             )}
           </div>
           
           {fileJobStatus.operation_status === 'AWAITING_CONFIRMATION' && (
             <button 
                onClick={onExecuteJob}
                className="bg-red-600 hover:bg-red-500 text-white font-bold py-3 px-6 rounded-lg transition-colors w-full flex justify-center items-center gap-2"
              >
                <Trash2 size={20} />
                EXECUTE PERMANENT ERASURE
              </button>
           )}
           
           {fileJobStatus.operation_status === 'COMPLETED' && (
             <div className="bg-green-900/20 border border-green-800/50 p-4 rounded-lg flex items-center gap-3 text-green-400">
               <CheckCircle size={24} />
               <div>
                 <p className="font-bold">Erasure Successfully Completed</p>
                 <p className="text-sm opacity-80">The target has been securely wiped and verified.</p>
               </div>
             </div>
           )}
        </div>
      )}
    </div>
  );
}
