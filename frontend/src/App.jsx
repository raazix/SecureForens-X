import React, { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import DualStanceToggle from './components/layout/DualStanceToggle';
import LiveTerminal from './components/shared/LiveTerminal';
import { Shield, HardDrive, FolderOpen, FileSearch, Search, Activity, AlertTriangle, CheckCircle, Database, Link, Award, FileText, Download, Terminal } from 'lucide-react';
import Navigation from './components/Navigation';
import Dashboard from './components/Dashboard';
import Cases from './components/Cases';
import CaseWorkspace from './components/CaseWorkspace';
import Evidence from './components/Evidence';
import Acquisition from './components/Acquisition';
import Analysis from './components/Analysis';
import Recovery from './components/Recovery';
import SecurityGovernance from './components/SecurityGovernance';
import Devices from './components/Devices';
import SystemHealth from './components/SystemHealth';
import Reports from './components/Reports';
import FileDetails from './components/FileDetails';
import Sanitization from './components/Sanitization';
function App() {
  const [activeTab, setActiveTab] = useState('dashboard');
  const [intelligenceOverview, setIntelligenceOverview] = useState(null);
  const [pendingActions, setPendingActions] = useState([]);
  const [caseIntelligence, setCaseIntelligence] = useState(null);
  const [stance, setStance] = useState('recovery'); // Added Stance State

  // State
  const [health, setHealth] = useState({ status: 'unknown', db: 'unknown' });
  const [devices, setDevices] = useState([]);
  const [cases, setCases] = useState([]);
  const [evidenceList, setEvidenceList] = useState([]);
  
  // Case Workflow State
  const [selectedCase, setSelectedCase] = useState(null);
  const [evidenceCaseId, setEvidenceCaseId] = useState('');
  const [evidenceSourcePath, setEvidenceSourcePath] = useState('');
  const [scanJobStatus, setScanJobStatus] = useState(null);
  const [scanCandidates, setScanCandidates] = useState([]);
  const [selectedCandidate, setSelectedCandidate] = useState(null);
  const [reconstructionStatus, setReconstructionStatus] = useState(null);
  
  // Case Governance State
  const [reviewChecklist, setReviewChecklist] = useState(null);
  const [isSubmittingReview, setIsSubmittingReview] = useState(false);
  const [governanceData, setGovernanceData] = useState(null);
  const [custodyData, setCustodyData] = useState(null);

  // Sanitization State
  const [targetPath, setTargetPath] = useState('');
  const [targetAnalysis, setTargetAnalysis] = useState(null);
  const [fileJobStatus, setFileJobStatus] = useState(null);

  // Audit State
  const [auditChain, setAuditChain] = useState(null);
  const [auditEvents, setAuditEvents] = useState([]);
  const [selectedAudit, setSelectedAudit] = useState(null);

  // Certificates State
  const [certificatesList, setCertificatesList] = useState([]);
  const [selectedCertificate, setSelectedCertificate] = useState(null);
  const [isGeneratingCert, setIsGeneratingCert] = useState(false);
  const [certVerificationResult, setCertVerificationResult] = useState(null);

  // Exports State
  const [caseExports, setCaseExports] = useState([]);
  const [isGeneratingExport, setIsGeneratingExport] = useState(false);

  // Compliance & Readiness State
  const [orgCompliance, setOrgCompliance] = useState(null);
  const [readinessData, setReadinessData] = useState(null);
  const [isFetchingCompliance, setIsFetchingCompliance] = useState(false);

  useEffect(() => {
    fetchHealth();
    fetchDevices();
    fetchCases();
    fetchEvidence();
    if (activeTab === 'dashboard') {
      fetchIntelligence();
    }
    if (activeTab === 'audit') {
      fetchAudit();
    }
    if (activeTab === 'compliance') {
      fetchComplianceData();
    }
    if (activeTab === 'certificates') {
      fetchCertificates();
    }
    
    // Poll dashboard
    const interval = setInterval(() => {
      if (activeTab === 'dashboard') {
        fetchIntelligence();
      }
    }, 15000);
    return () => clearInterval(interval);
  }, [activeTab]);

  const fetchHealth = async () => {
    try {
      const res = await fetch('http://localhost:8000/health');
      if (res.ok) setHealth({ status: 'ok', db: 'connected' });
      else setHealth({ status: 'error', db: 'error' });
    } catch {
      setHealth({ status: 'error', db: 'error' });
    }
  };

  const fetchIntelligence = async () => {
    try {
      const token = "mock-token"; // We would use actual auth in real implementation
      const headers = { 'Authorization': `Bearer ${token}` }; // Just a placeholder to ensure it works if auth is disabled
      
      const [ovRes, actionsRes] = await Promise.all([
        fetch('http://localhost:8000/api/intelligence/overview', { headers }).catch(() => ({ ok: false })),
        fetch('http://localhost:8000/api/intelligence/pending-actions', { headers }).catch(() => ({ ok: false }))
      ]);
      
      if (ovRes.ok) {
        const ovData = await ovRes.json();
        setIntelligenceOverview(ovData);
      }
      if (actionsRes.ok) {
        const actData = await actionsRes.json();
        setPendingActions(actData);
      }
    } catch (err) {
      console.error(err);
    }
  };

  const fetchDevices = async () => {
    try {
      const res = await fetch('http://localhost:8000/api/devices');
      const data = await res.json();
      setDevices(data);
    } catch (err) {
      console.error(err);
    }
  };

  const fetchCases = async () => {
    try {
      const res = await fetch('http://localhost:8000/api/cases');
      const data = await res.json();
      setCases(data);
    } catch (err) {
      console.error(err);
    }
  };

  const fetchEvidence = async () => {
    try {
      const res = await fetch('http://localhost:8000/api/evidence');
      const data = await res.json();
      setEvidenceList(data);
    } catch (err) {
      console.error(err);
    }
  };

  const fetchAudit = async () => {
    try {
      const verifyRes = await fetch('http://localhost:8000/api/audit/verify');
      const verifyData = await verifyRes.json();
      setAuditChain(verifyData);
      
      const eventsRes = await fetch('http://localhost:8000/api/audit?limit=50');
      const eventsData = await eventsRes.json();
      // Reverse to show chronological order if needed, or keep descending
      setAuditEvents(eventsData.reverse()); 
    } catch (err) {
      console.error(err);
    }
  };

  const fetchCertificates = async () => {
    try {
      const res = await fetch('http://localhost:8000/api/certificates');
      const data = await res.json();
      setCertificatesList(data);
    } catch (err) {
      console.error(err);
    }
  };

  const fetchCaseGovernance = async (caseId) => {
    try {
      const token = "mock-token";
      const headers = { 'Authorization': `Bearer ${token}` };
      const govRes = await fetch(`http://localhost:8000/api/cases/${caseId}/governance`, { headers });
      if (govRes.ok) {
        setGovernanceData(await govRes.json());
      }
      const custRes = await fetch(`http://localhost:8000/api/cases/${caseId}/custody/verify`, { headers });
      if (custRes.ok) {
        setCustodyData(await custRes.json());
      }
    } catch(err) {
      console.error(err);
    }
  };

  const fetchComplianceData = async () => {
    setIsFetchingCompliance(true);
    try {
      const token = "mock-token";
      const headers = { 'Authorization': `Bearer ${token}` };
      
      const orgRes = await fetch('http://localhost:8000/api/compliance/organization', { headers });
      if (orgRes.ok) {
        const orgData = await orgRes.json();
        setOrgCompliance(orgData[0] || null); // assuming taking the first org
      }
      
      const readRes = await fetch('http://localhost:8000/api/compliance/readiness', { headers });
      if (readRes.ok) {
        setReadinessData(await readRes.json());
      }
    } catch (err) {
      console.error(err);
    } finally {
      setIsFetchingCompliance(false);
    }
  };

  // ---------------- Evidence & Scanning Actions ----------------

  const handleRegisterEvidence = async (customCaseId, customPath) => {
    const cid = customCaseId || evidenceCaseId;
    const path = customPath || evidenceSourcePath;
    try {
      const res = await fetch('http://localhost:8000/api/evidence', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ case_id: cid, source_path: path })
      });
      const data = await res.json();
      if (!res.ok) {
        alert(data.detail || "Registration failed");
        return;
      }
      setEvidenceSourcePath('');
      fetchEvidence();
    } catch (err) {
      console.error(err);
    }
  };

  const handleVerifyEvidence = async (id) => {
    try {
      const res = await fetch(`http://localhost:8000/api/evidence/${id}/verify`, {
        method: 'POST'
      });
      const data = await res.json();
      alert(`Integrity Result: ${data.result}\nObserved Hash: ${data.observed_sha256}`);
      fetchEvidence();
    } catch (err) {
      console.error(err);
    }
  };

  const handleAcquireImage = async (id) => {
    try {
      const res = await fetch(`http://localhost:8000/api/acquisition/start`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ evidence_id: id })
      });
      let jobData = await res.json();
      
      if (!res.ok) {
        alert(jobData.detail || "Acquisition failed to start");
        return;
      }
      
      alert(`Acquisition job started: ${jobData.operation_id || jobData.id}. UI will poll in background.`);
      
      // Polling loop
      while (jobData.status !== 'COMPLETED' && jobData.status !== 'FAILED') {
        await new Promise(resolve => setTimeout(resolve, 3000));
        const pollRes = await fetch(`http://localhost:8000/api/acquisition/${jobData.id}`);
        jobData = await pollRes.json();
      }
      
      if (jobData.status === 'COMPLETED') {
        alert(`Acquisition complete for evidence ${id}. Image verified.`);
        fetchEvidence();
      } else {
        alert(`Acquisition failed: ${jobData.error_message || 'Unknown error'}`);
      }
    } catch (err) {
      console.error(err);
    }
  };

  const handleRunScan = async (evidenceId) => {
    try {
      const sjId = `SCAN-${Math.random().toString(36).substr(2, 6).toUpperCase()}`;
      const createRes = await fetch('http://localhost:8000/api/scan-jobs', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ scan_job_id: sjId, evidence_id: evidenceId })
      });
      const createData = await createRes.json();
      if (!createRes.ok) {
        alert(createData.detail || "Scan creation failed");
        return;
      }
      setScanJobStatus(createData);
      
      const execRes = await fetch(`http://localhost:8000/api/scan-jobs/${createData.id}/execute`, {
        method: 'POST'
      });
      let execData = await execRes.json();
      if (!execRes.ok) {
        alert(execData.detail || "Scan execution failed");
        setScanJobStatus(execData);
        return;
      }
      setScanJobStatus(execData);
      
      // Polling loop
      while (execData.status !== 'COMPLETED' && execData.status !== 'FAILED') {
        await new Promise(resolve => setTimeout(resolve, 2000));
        const pollRes = await fetch(`http://localhost:8000/api/scan-jobs/${createData.id}`);
        execData = await pollRes.json();
        setScanJobStatus(execData);
      }
      
      if (execData.status === 'COMPLETED') {
        const candRes = await fetch(`http://localhost:8000/api/scan-jobs/${createData.id}/candidates`);
        const candData = await candRes.json();
        setScanCandidates(candData);
      } else {
        alert(`Scan failed: ${execData.error_information}`);
      }
    } catch (err) {
      console.error(err);
    }
  };

  const openCandidateDetails = (c) => {
    setSelectedCandidate(c);
    setReconstructionStatus(null);
  };

  const handleReconstruct = async (candidateId) => {
    try {
      setReconstructionStatus({ loading: true });
      const res = await fetch(`http://localhost:8000/api/recovery/candidates/${candidateId}/reconstruct`, {
        method: 'POST'
      });
      const data = await res.json();
      if (!res.ok) {
        setReconstructionStatus({ failed: true, reason: data.detail || "Compatible fragment sequence could not be established." });
        return;
      }
      setReconstructionStatus({ success: true, data });
    } catch (err) {
      console.error(err);
      setReconstructionStatus({ failed: true, reason: "Network error" });
    }
  };

  // ---------------- Sanitization Actions ----------------

  const handleAnalyzeTarget = async () => {
    if (!targetPath) return;
    try {
      const res = await fetch('http://localhost:8000/api/file-sanitization/analyze', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ target_path: targetPath })
      });
      const data = await res.json();
      if (!res.ok) {
        alert(data.detail || "Analysis failed");
        return;
      }
      setTargetAnalysis(data);
      setFileJobStatus(null);
    } catch (err) {
      console.error(err);
    }
  };

  const handleCreateFileJob = async () => {
    if (!targetAnalysis || !targetAnalysis.is_safe) return;
    try {
      const res = await fetch('http://localhost:8000/api/file-sanitization/jobs', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          sanitization_job_id: `SJ-${Math.random().toString(36).substr(2, 6).toUpperCase()}`,
          target_path: targetAnalysis.target_path,
          target_type: targetAnalysis.target_type,
          pre_operation_hash: targetAnalysis.target_hash || null,
          execution_mode: "DEMO"
        })
      });
      const data = await res.json();
      if (!res.ok) {
        alert(data.detail || "Job creation failed");
        return;
      }
      setFileJobStatus(data);
    } catch (err) {
      console.error(err);
    }
  };

  const handleExecuteFileJob = async () => {
    if (!fileJobStatus || !fileJobStatus.id) return;
    try {
      const res = await fetch(`http://localhost:8000/api/file-sanitization/jobs/${fileJobStatus.id}/execute`, {
        method: 'POST'
      });
      const data = await res.json();
      if (!res.ok) {
        alert(data.detail || "Execution failed");
        return;
      }
      setFileJobStatus(data);
    } catch (err) {
      console.error(err);
    }
  };

  // Case Lifecycle Handlers
  const fetchReviewChecklist = async (caseId) => {
    try {
      const res = await fetch(`http://localhost:8000/api/cases/${caseId}/review-checklist`);
      if (res.ok) {
        const data = await res.json();
        setReviewChecklist(data);
      }
      // Also fetch intelligence for this specific case
      const token = "mock-token";
      const headers = { 'Authorization': `Bearer ${token}` };
      const intRes = await fetch(`http://localhost:8000/api/intelligence/cases/${caseId}`, { headers });
      if (intRes.ok) {
        const intData = await intRes.json();
        setCaseIntelligence(intData);
      }
    } catch (err) {
      console.error(err);
    }
  };

  const fetchCaseExports = async (caseId) => {
    try {
      const res = await fetch(`http://localhost:8000/api/cases/${caseId}/exports`);
      if (res.ok) {
        const data = await res.json();
        setCaseExports(data);
      }
    } catch (err) {
      console.error(err);
    }
  };

  const handleCaseTransition = async (caseId, action) => {
    setIsSubmittingReview(true);
    try {
      const res = await fetch(`http://localhost:8000/api/cases/${caseId}/${action}`, {
        method: 'POST'
      });
      if (res.ok) {
        const updatedCase = await res.json();
        setSelectedCase(updatedCase);
        // update cases list
        setCases(cases.map(c => c.id === updatedCase.id ? updatedCase : c));
        fetchReviewChecklist(caseId);
      } else {
        const err = await res.json();
        alert(`Failed to ${action} case: ${err.detail}`);
      }
    } catch (err) {
      console.error(err);
    } finally {
      setIsSubmittingReview(false);
    }
  };

  // ---------------- RENDER ----------------

  const handleVerifyCertificate = async (certId) => {
    try {
      const res = await fetch(`http://localhost:8000/api/certificates/${certId}/verify`);
      const data = await res.json();
      setCertVerificationResult(data);
      fetchCertificates();
    } catch (err) {
      console.error(err);
    }
  };

  const handleGenerateCertificate = async (caseId, evidenceId) => {
    setIsGeneratingCert(true);
    try {
      const res = await fetch('http://localhost:8000/api/certificates', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ case_id: caseId, evidence_id: evidenceId })
      });
      if (!res.ok) {
        const err = await res.json();
        alert('Generation failed: ' + err.detail);
      } else {
        await fetchCertificates();
        setActiveTab('certificates');
      }
    } catch (err) {
      console.error(err);
    } finally {
      setIsGeneratingCert(false);
    }
  };

  const handleGenerateExport = async (caseId, includeContent = false) => {
    setIsGeneratingExport(true);
    try {
      const res = await fetch(`http://localhost:8000/api/cases/${caseId}/exports`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          case_id: caseId,
          include_evidence_content: includeContent
        })
      });
      const data = await res.json();
      if (!res.ok) {
        alert(data.detail || "Export generation failed");
        return;
      }
      
      // Update lists immediately
      setCaseExports(prev => [data, ...prev]);
      
      // Start polling
      let exportData = data;
      while (exportData.status !== 'COMPLETED' && exportData.status !== 'FAILED') {
        await new Promise(resolve => setTimeout(resolve, 3000));
        const pollRes = await fetch(`http://localhost:8000/api/exports/${exportData.id}`);
        if (pollRes.ok) {
          exportData = await pollRes.json();
          setCaseExports(prev => prev.map(e => e.id === exportData.id ? exportData : e));
        }
      }
      
    } catch (err) {
      console.error(err);
    } finally {
      setIsGeneratingExport(false);
    }
  };

  const handleDownloadExport = (exportId) => {
    window.open(`http://localhost:8000/api/exports/${exportId}/download`, '_blank');
  };

  return (
    <div className="relative h-screen bg-obsidian-900 text-white font-sans flex flex-col overflow-hidden">
      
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

      <header className="bg-white/5 border-b border-white/10 p-4 flex flex-col md:flex-row justify-between items-center gap-4 z-20 backdrop-blur-md">
        <div className="flex items-center justify-center md:justify-start space-x-3 w-full md:w-[300px]">
          <Shield className={`w-8 h-8 ${stance === 'recovery' ? 'text-cyber-cyan' : 'text-cyber-crimson'}`} />
          <h1 className="text-xl font-mono font-bold tracking-tight">SecureForens-X</h1>
        </div>

        {/* Global Dual-Stance Toggle */}
        <DualStanceToggle stance={stance} setStance={setStance} />

        <div className="flex items-center justify-center md:justify-end w-full md:w-[300px]">
          <span className="px-3 py-1 bg-obsidian-800 border border-white/10 rounded-full text-xs font-mono text-white/50 flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-cyber-emerald animate-pulse" />
            SYSTEM ONLINE
          </span>
        </div>
      </header>

      <div className="flex flex-1 overflow-hidden z-10 relative">
        <Navigation activeTab={activeTab} setActiveTab={setActiveTab} />
        
        <main className="flex-1 overflow-y-auto p-8 relative">
          {activeTab === 'dashboard' && (
            <Dashboard 
              stance={stance}
              intelligenceOverview={intelligenceOverview} 
              pendingActions={pendingActions}
              onOpenCase={(caseData) => {
                setSelectedCase(caseData);
                setActiveTab('cases');
              }}
            />
          )}

          {activeTab === 'cases' && (
            selectedCase ? (
              <CaseWorkspace stance={stance} selectedCase={selectedCase} onClose={() => setSelectedCase(null)}>
                {stance === 'recovery' && (
                  <>
                    <Evidence 
                      evidenceList={evidenceList} 
                      caseId={selectedCase.id} 
                      onAcquire={handleAcquireImage}
                      onAnalyze={handleRunScan}
                      onAddEvidence={(path) => handleRegisterEvidence(selectedCase.id, path)}
                    />
                    
                    {(scanJobStatus || scanCandidates.length > 0) && (
                      <div className="mt-8">
                        <Analysis 
                          scanJobStatus={scanJobStatus} 
                          candidates={scanCandidates}
                          onViewFile={(c) => setSelectedCandidate(c)}
                          onRecoverFile={(c) => handleReconstruct(c.id)}
                        />
                      </div>
                    )}
                    
                    {(reconstructionStatus || (scanCandidates && scanCandidates.filter(c => c.confidence_score >= 0.5).length > 0)) && (
                      <div className="mt-8">
                        <Recovery 
                          candidates={scanCandidates} 
                          reconstructionStatus={reconstructionStatus} 
                        />
                      </div>
                    )}
                  </>
                )}

                {stance === 'sanitization' && (
                  <div className="mt-8">
                    <Sanitization 
                      targetPath={targetPath} 
                      setTargetPath={setTargetPath}
                      targetAnalysis={targetAnalysis}
                      fileJobStatus={fileJobStatus}
                      onAnalyze={handleAnalyzeTarget}
                      onCreateJob={handleCreateFileJob}
                      onExecuteJob={handleExecuteFileJob}
                    />
                  </div>
                )}
              </CaseWorkspace>
            ) : (
              <Cases 
                cases={cases} 
                onOpenCase={(c) => setSelectedCase(c)} 
              />
            )
          )}

          {activeTab === 'evidence' && (
            <div className="space-y-6">
              <h2 className="text-2xl font-black text-white tracking-tight">Global Evidence</h2>
              <Evidence 
                evidenceList={evidenceList} 
                caseId={selectedCase?.id || ''} 
                onAcquire={handleAcquireImage}
                onAnalyze={handleRunScan}
                onAddEvidence={selectedCase ? ((path) => handleRegisterEvidence(selectedCase.id, path)) : undefined}
              />
            </div>
          )}

          {activeTab === 'devices' && (
            <Devices 
              devices={devices} 
              onRegister={(id) => {
                setEvidenceSourcePath(`/dev/nvme0n1`); 
                handleRegisterEvidence();
              }} 
            />
          )}

          {activeTab === 'sanitization' && (
            <Sanitization 
              targetPath={targetPath} 
              setTargetPath={setTargetPath}
              targetAnalysis={targetAnalysis}
              fileJobStatus={fileJobStatus}
              onAnalyze={handleAnalyzeTarget}
              onCreateJob={handleCreateFileJob}
              onExecuteJob={handleExecuteFileJob}
            />
          )}

          {(activeTab === 'custody' || activeTab === 'audit') && (
            <SecurityGovernance 
              custodyData={custodyData} 
              orgCompliance={orgCompliance}
              onVerifyCustody={() => {}}
            />
          )}

          {activeTab === 'health' && (
            <SystemHealth health={health} readinessData={readinessData} />
          )}

          {activeTab === 'reports' && (
            <Reports 
              selectedCase={selectedCase}
              caseExports={caseExports}
              isGeneratingExport={isGeneratingExport}
              onGenerateExport={handleGenerateExport}
              onDownloadExport={handleDownloadExport}
            />
          )}
        </main>
      </div>

      {/* Persistent Live Action Terminal at bottom */}
      <div className="h-56 shrink-0 z-20 px-8 pb-4 pt-2">
        <LiveTerminal stance={stance} />
      </div>

      {selectedCandidate && (
        <FileDetails 
          candidate={selectedCandidate} 
          onClose={() => setSelectedCandidate(null)} 
        />
      )}
    </div>
  );
}
export default App;
