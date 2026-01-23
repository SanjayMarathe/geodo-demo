/**
 * Electron main process
 */

import { app, BrowserWindow, ipcMain, globalShortcut } from 'electron';
import * as path from 'path';
import { PythonBridge } from './python-bridge';
import { OIBridge, getOIBridge, OIMessage } from './oi-bridge';

let mainWindow: BrowserWindow | null = null;
let pythonBridge: PythonBridge | null = null;
let oiBridge: OIBridge | null = null;

function createWindow(): void {
  mainWindow = new BrowserWindow({
    width: 400,
    height: 500,
    webPreferences: {
      preload: path.join(__dirname, '../preload/index.js'),
      contextIsolation: true,
      nodeIntegration: false,
    },
    titleBarStyle: 'hiddenInset',
    resizable: false,
  });

  // Load the renderer HTML
  mainWindow.loadFile(path.join(__dirname, '../renderer/index.html'));

  // Open DevTools in development
  if (process.env.NODE_ENV === 'development') {
    mainWindow.webContents.openDevTools({ mode: 'detach' });
  }

  mainWindow.on('closed', () => {
    mainWindow = null;
  });
}

async function initialize(): Promise<void> {
  // Start Python backend (for recording/analysis)
  pythonBridge = new PythonBridge();

  try {
    await pythonBridge.start();
    console.log('Python backend started');
  } catch (error) {
    console.error('Failed to start Python backend:', error);
  }

  // Start OI sidecar (for high-performance execution)
  oiBridge = getOIBridge();

  // Forward OI messages to renderer for live updates
  oiBridge.on('message', (msg: OIMessage) => {
    mainWindow?.webContents.send('oi-message', msg);
  });

  oiBridge.on('stderr', (text: string) => {
    console.error('[OI stderr]', text);
  });

  oiBridge.on('error', (err: Error) => {
    console.error('[OI error]', err);
    mainWindow?.webContents.send('oi-error', err.message);
  });

  oiBridge.on('exit', (code: number) => {
    console.log(`[OI] Process exited with code ${code}`);
    mainWindow?.webContents.send('oi-exit', code);
  });

  try {
    await oiBridge.start();
    console.log('OI sidecar started and ready');
  } catch (error) {
    console.error('Failed to start OI sidecar:', error);
  }

  // Register global shortcut for panic button (Cmd+Shift+Esc)
  globalShortcut.register('CommandOrControl+Shift+Escape', async () => {
    console.log('Panic button pressed!');
    if (pythonBridge) {
      try {
        const status = await pythonBridge.getStatus();
        if (status.recording) {
          await pythonBridge.stopRecording();
          mainWindow?.webContents.send('recording-stopped');
        }
      } catch (error) {
        console.error('Error handling panic button:', error);
      }
    }
  });
}

// IPC handlers
function setupIpcHandlers(): void {
  ipcMain.handle('start-recording', async (_, options?: { name?: string; fps?: number }) => {
    if (!pythonBridge) {
      throw new Error('Python backend not initialized');
    }
    return pythonBridge.startRecording(options?.name, options?.fps);
  });

  ipcMain.handle('stop-recording', async () => {
    if (!pythonBridge) {
      throw new Error('Python backend not initialized');
    }
    return pythonBridge.stopRecording();
  });

  ipcMain.handle('get-status', async () => {
    if (!pythonBridge) {
      throw new Error('Python backend not initialized');
    }
    return pythonBridge.getStatus();
  });

  ipcMain.handle('list-sessions', async () => {
    if (!pythonBridge) {
      throw new Error('Python backend not initialized');
    }
    return pythonBridge.listSessions();
  });

  ipcMain.handle('get-session', async (_, sessionId: string) => {
    if (!pythonBridge) {
      throw new Error('Python backend not initialized');
    }
    return pythonBridge.getSession(sessionId);
  });

  ipcMain.handle('analyze-session', async (_, sessionId: string) => {
    if (!pythonBridge) {
      throw new Error('Python backend not initialized');
    }
    return pythonBridge.analyzeSession(sessionId);
  });

  ipcMain.handle('execute-workflow', async (_, workflowId: string, dryRun?: boolean) => {
    if (!pythonBridge) {
      throw new Error('Python backend not initialized');
    }
    return pythonBridge.executeWorkflow(workflowId, dryRun);
  });

  // =========================================================================
  // OI Bridge IPC Handlers - High-Performance Execution
  // =========================================================================

  ipcMain.handle('oi-execute', async (_, command: string) => {
    if (!oiBridge || !oiBridge.ready) {
      throw new Error('OI sidecar not ready');
    }
    return oiBridge.execute(command);
  });

  ipcMain.handle('oi-ping', async () => {
    if (!oiBridge) {
      return false;
    }
    return oiBridge.ping();
  });

  ipcMain.handle('oi-reset', async () => {
    if (!oiBridge || !oiBridge.ready) {
      throw new Error('OI sidecar not ready');
    }
    return oiBridge.reset();
  });

  ipcMain.handle('oi-status', async () => {
    return {
      ready: oiBridge?.ready ?? false,
    };
  });

  // Execute a workflow using OI sidecar (high-performance path)
  ipcMain.handle('oi-execute-workflow', async (_, workflowId: string) => {
    if (!oiBridge || !oiBridge.ready) {
      throw new Error('OI sidecar not ready');
    }
    if (!pythonBridge) {
      throw new Error('Python backend not initialized');
    }

    // Get workflow from Python backend
    const workflows = await pythonBridge.listWorkflows() as any[];
    const workflow = workflows.find((w) => w.workflow_id === workflowId) as any;

    if (!workflow) {
      throw new Error('Workflow not found');
    }

    // Build command from workflow steps
    const stepsDescription = (workflow.steps || [])
      .map((s: any, i: number) => `${i + 1}. ${s.action}: ${s.target}${s.value ? ` (value: "${s.value}")` : ''}`)
      .join('\n');

    const command = `Execute this automation workflow step by step:
Workflow: ${workflow.name || 'Unnamed'}
Description: ${workflow.description || 'No description'}

Steps:
${stepsDescription}

Execute each step in order. Use keyboard shortcuts whenever possible (Cmd+C, Cmd+V, Cmd+Tab, etc). Avoid mouse clicks unless absolutely necessary.`;

    return oiBridge.execute(command);
  });
}

// App lifecycle
app.whenReady().then(async () => {
  setupIpcHandlers();
  await initialize();
  createWindow();

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      createWindow();
    }
  });
});

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') {
    app.quit();
  }
});

app.on('will-quit', async () => {
  // Stop OI sidecar
  if (oiBridge) {
    await oiBridge.stop();
  }

  // Stop Python backend
  if (pythonBridge) {
    await pythonBridge.stop();
  }

  // Unregister shortcuts
  globalShortcut.unregisterAll();
});
