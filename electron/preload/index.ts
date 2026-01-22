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

  // Event listeners
  onRecordingStopped: (callback: () => void) => {
    ipcRenderer.on('recording-stopped', callback);
    return () => ipcRenderer.removeListener('recording-stopped', callback);
  },
});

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
      onRecordingStopped: (callback: () => void) => () => void;
    };
  }
}
