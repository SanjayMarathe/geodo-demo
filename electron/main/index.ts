/**
 * Electron main process
 */

import { app, BrowserWindow, ipcMain, globalShortcut } from 'electron';
import * as path from 'path';
import { PythonBridge } from './python-bridge';

let mainWindow: BrowserWindow | null = null;
let pythonBridge: PythonBridge | null = null;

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
  // Start Python backend
  pythonBridge = new PythonBridge();

  try {
    await pythonBridge.start();
    console.log('Python backend started');
  } catch (error) {
    console.error('Failed to start Python backend:', error);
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
  // Stop Python backend
  if (pythonBridge) {
    await pythonBridge.stop();
  }

  // Unregister shortcuts
  globalShortcut.unregisterAll();
});
