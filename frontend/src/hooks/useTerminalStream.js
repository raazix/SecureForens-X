import { useState, useEffect, useRef } from 'react';

// Simulated log generators based on stance
const recoveryLogs = [
  "Initializing IEEE 2883 Purge protocols...",
  "Bypassing NTFS volume shadows...",
  "[OK] Sector 4092 mapped successfully.",
  "Warning: Encrypted block detected at 0x90A.",
  "Carving signature: JPEG (ffd8ffe0)...",
  "Assembling fragments [||||||||  ] 80%",
  "Fragment assembled. Initiating hash verification.",
];

const sanitizationLogs = [
  "ARMING WIPE PROTOCOL...",
  "WARNING: Destructive action initiated.",
  "Overwriting sector 0-1024 with 0x00...",
  "Overwriting sector 0-1024 with 0xFF...",
  "Overwriting sector 0-1024 with random data...",
  "[SUCCESS] DoD 5220.22-M Pass 1 Complete.",
  "Verifying destruction entropy...",
];

export function useTerminalStream(stance) {
  const [logs, setLogs] = useState([]);
  const indexRef = useRef(0);
  const timeoutRef = useRef(null);

  useEffect(() => {
    // Reset logs when stance changes
    setLogs([]);
    indexRef.current = 0;
    
    const sourceLogs = stance === 'recovery' ? recoveryLogs : sanitizationLogs;

    const streamNextLog = () => {
      if (indexRef.current < sourceLogs.length) {
        const nextLog = sourceLogs[indexRef.current];
        const timestamp = new Date().toISOString().split('T')[1].slice(0, 12);
        
        setLogs(prev => [...prev, `[${timestamp}] ${nextLog}`]);
        indexRef.current += 1;
        
        // Random delay between 400ms and 1500ms
        const nextDelay = Math.random() * 1100 + 400;
        timeoutRef.current = setTimeout(streamNextLog, nextDelay);
      }
    };

    // Initial delay before streaming starts
    timeoutRef.current = setTimeout(streamNextLog, 1000);

    return () => {
      if (timeoutRef.current) clearTimeout(timeoutRef.current);
    };
  }, [stance]);

  return logs;
}
