import { useEffect, useState } from 'react';

function App() {
  const [backendStatus, setBackendStatus] = useState('Checking...');
  const [dbStatus, setDbStatus] = useState('Checking...');

  useEffect(() => {
    fetch('http://localhost:8000/health')
      .then(res => res.json())
      .then(data => {
        setBackendStatus(data.status === 'ok' ? 'Connected' : 'Error');
        setDbStatus(data.database === 'ok' ? 'Connected' : 'Error');
      })
      .catch(err => {
        setBackendStatus('Not Connected');
        setDbStatus('Not Connected');
      });
  }, []);

  return (
    <div className="min-h-screen flex flex-col items-center justify-center bg-slate-900 text-slate-50 p-6">
      <div className="max-w-md w-full bg-slate-800 rounded-xl shadow-2xl p-8 border border-slate-700">
        <h1 className="text-3xl font-bold text-center mb-2 bg-gradient-to-r from-blue-400 to-indigo-500 bg-clip-text text-transparent">
          SecureForens-X
        </h1>
        <p className="text-slate-400 text-center mb-8 text-sm">
          Secure Data Sanitization & Digital Forensics
        </p>

        <div className="space-y-4">
          <h2 className="text-lg font-semibold border-b border-slate-700 pb-2 mb-4">System Status</h2>
          
          <div className="flex justify-between items-center bg-slate-700/50 p-3 rounded-lg">
            <span className="font-medium">Backend:</span>
            <span className={`px-2 py-1 rounded text-sm font-semibold ${
              backendStatus === 'Connected' ? 'bg-emerald-500/20 text-emerald-400' :
              backendStatus === 'Checking...' ? 'bg-amber-500/20 text-amber-400' :
              'bg-rose-500/20 text-rose-400'
            }`}>
              {backendStatus}
            </span>
          </div>

          <div className="flex justify-between items-center bg-slate-700/50 p-3 rounded-lg">
            <span className="font-medium">Database:</span>
            <span className={`px-2 py-1 rounded text-sm font-semibold ${
              dbStatus === 'Connected' ? 'bg-emerald-500/20 text-emerald-400' :
              dbStatus === 'Checking...' ? 'bg-amber-500/20 text-amber-400' :
              'bg-rose-500/20 text-rose-400'
            }`}>
              {dbStatus}
            </span>
          </div>

          <div className="flex justify-between items-center bg-slate-700/50 p-3 rounded-lg">
            <span className="font-medium">Windows Agent:</span>
            <span className="px-2 py-1 rounded text-sm font-semibold bg-rose-500/20 text-rose-400">
              Not Connected
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}

export default App;
