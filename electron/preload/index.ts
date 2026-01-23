/**
 * Preload script - secure bridge between renderer and main process
 */

import { contextBridge, ipcRenderer } from 'electron';

// Expose a limited API to the renderer
contextBridge.exposeInMainWorld('geodo', {
  // Recording controls
  startRecording: (options?: { name?: string; fps?: number }) =>
    ipcRenderer.invoke('start-recording', options),

  stopRecording: () =>
    ipcRenderer.invoke('stop-recording'),

  getStatus: () =>
    ipcRenderer.invoke('get-status'),

  // Session management
  listSessions: () =>
    ipcRenderer.invoke('list-sessions'),

  getSession: (sessionId: string) =>
    ipcRenderer.invoke('get-session', sessionId),

  // Workflow analysis and execution
  analyzeSession: (sessionId: string) =>
    ipcRenderer.invoke('analyze-session', sessionId),

  executeWorkflow: (workflowId: string, dryRun?: boolean) =>
    ipcRenderer.invoke('execute-workflow', workflowId, dryRun),

  // =========================================================================
  // OI Sidecar - High-Performance Execution
  // =========================================================================

  // Execute a raw command via OI sidecar
  oiExecute: (command: string) =>
    ipcRenderer.invoke('oi-execute', command),

  // Check if OI sidecar is alive
  oiPing: () =>
    ipcRenderer.invoke('oi-ping'),

  // Reset OI conversation history
  oiReset: () =>
    ipcRenderer.invoke('oi-reset'),

  // Get OI sidecar status
  oiStatus: () =>
    ipcRenderer.invoke('oi-status'),

  // Execute a workflow via OI sidecar (high-performance path)
  oiExecuteWorkflow: (workflowId: string) =>
    ipcRenderer.invoke('oi-execute-workflow', workflowId),

  // Event listeners
  onRecordingStopped: (callback: () => void) => {
    ipcRenderer.on('recording-stopped', callback);
    return () => ipcRenderer.removeListener('recording-stopped', callback);
  },

  // OI message listener (for live streaming updates)
  onOIMessage: (callback: (msg: { type: string; content: string; success?: boolean; language?: string }) => void) => {
    const handler = (_: unknown, msg: { type: string; content: string; success?: boolean; language?: string }) => callback(msg);
    ipcRenderer.on('oi-message', handler);
    return () => ipcRenderer.removeListener('oi-message', handler);
  },

  // OI error listener
  onOIError: (callback: (error: string) => void) => {
    const handler = (_: unknown, error: string) => callback(error);
    ipcRenderer.on('oi-error', handler);
    return () => ipcRenderer.removeListener('oi-error', handler);
  },

  // OI exit listener
  onOIExit: (callback: (code: number) => void) => {
    const handler = (_: unknown, code: number) => callback(code);
    ipcRenderer.on('oi-exit', handler);
    return () => ipcRenderer.removeListener('oi-exit', handler);
  },
});

// Type declarations for OI messages
interface OIMessage {
  type: 'log' | 'code' | 'output' | 'error' | 'status' | 'done';
  content: string;
  success?: boolean;
  language?: string;
}

interface OIExecuteResult {
  success: boolean;
  messages: OIMessage[];
  error?: string;
}

// Type declaration for the exposed API
declare global {
  interface Window {
    geodo: {
      startRecording: (options?: { name?: string; fps?: number }) => Promise<{ session_id: string; message: string }>;
      stopRecording: () => Promise<{ session_id: string; duration_ms: number; event_count: number; message: string }>;
      getStatus: () => Promise<{ recording: boolean; session_id: string | null; screenshot_count: number; accessibility_permission: boolean }>;
      listSessions: () => Promise<Array<{ session_id: string; created_at: string; name: string | null; duration_ms: number; event_count: number }>>;
      getSession: (sessionId: string) => Promise<unknown>;
      analyzeSession: (sessionId: string) => Promise<{ workflow_id: string; name: string; description: string; steps_count: number }>;
      executeWorkflow: (workflowId: string, dryRun?: boolean) => Promise<{ success: boolean; state: string; steps_completed: number; error: string | null }>;
      // OI Sidecar methods
      oiExecute: (command: string) => Promise<OIExecuteResult>;
      oiPing: () => Promise<boolean>;
      oiReset: () => Promise<void>;
      oiStatus: () => Promise<{ ready: boolean }>;
      oiExecuteWorkflow: (workflowId: string) => Promise<OIExecuteResult>;
      // Event listeners
      onRecordingStopped: (callback: () => void) => () => void;
      onOIMessage: (callback: (msg: OIMessage) => void) => () => void;
      onOIError: (callback: (error: string) => void) => () => void;
      onOIExit: (callback: (code: number) => void) => () => void;
    };
  }
}
