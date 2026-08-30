import { useState, useEffect } from 'react';

export function useTerminalStream(stance) {
  const [logs, setLogs] = useState([]);

  useEffect(() => {
    // Connect to the new real-time WebSocket endpoint
    const ws = new WebSocket('ws://localhost:8000/api/ws/logs');
    
    ws.onopen = () => {
      const timestamp = new Date().toISOString().split('T')[1].slice(0, 12);
      setLogs([`[${timestamp}] SYSTEM ONLINE. AWAITING LIVE TELEMETRY...`]);
    };
    
    ws.onmessage = (event) => {
      const msg = event.data;
      const timestamp = new Date().toISOString().split('T')[1].slice(0, 12);
      setLogs(prev => {
        const newLogs = [...prev, `[${timestamp}] ${msg}`];
        // Keep the last 100 logs to prevent memory issues
        return newLogs.slice(-100);
      });
    };

    return () => {
      if (ws) ws.close();
    };
  }, [stance]); // stance dependency keeps it refreshing if user switches modes

  return logs;
}
