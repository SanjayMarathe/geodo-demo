/**
 * Python bridge - spawns and communicates with the Python recording service
 */

import { spawn, ChildProcess } from 'child_process';
import * as path from 'path';
import * as http from 'http';

const PYTHON_PORT = 8765;
const PYTHON_HOST = '127.0.0.1';

interface StartResponse {
  session_id: string;
  message: string;
}

interface StopResponse {
  session_id: string;
  duration_ms: number;
  event_count: number;
  message: string;
}

interface StatusResponse {
  recording: boolean;
  session_id: string | null;
  screenshot_count: number;
  accessibility_permission: boolean;
}

interface SessionSummary {
  session_id: string;
  created_at: string;
  name: string | null;
  duration_ms: number;
  event_count: number;
}

interface AnalyzeResponse {
  workflow_id: string;
  name: string;
  description: string;
  steps_count: number;
}

interface ExecuteResponse {
  success: boolean;
  state: string;
  steps_completed: number;
  error: string | null;
}

export class PythonBridge {
  private process: ChildProcess | null = null;
  private baseUrl: string;

  constructor() {
    this.baseUrl = `http://${PYTHON_HOST}:${PYTHON_PORT}`;
  }

  async start(): Promise<void> {
    // Get the path to the recorder module
    const recorderPath = path.join(__dirname, '../../..');

    // Spawn Python process
    this.process = spawn('python3', ['-m', 'uvicorn', 'recorder.main:app', '--host', PYTHON_HOST, '--port', PYTHON_PORT.toString()], {
      cwd: recorderPath,
      env: { ...process.env, PYTHONUNBUFFERED: '1' },
    });

    // Log Python output
    this.process.stdout?.on('data', (data) => {
      console.log(`[Python] ${data}`);
    });

    this.process.stderr?.on('data', (data) => {
      console.error(`[Python] ${data}`);
    });

    this.process.on('exit', (code) => {
      console.log(`Python process exited with code ${code}`);
      this.process = null;
    });

    // Wait for server to be ready
    await this.waitForServer();
  }

  private async waitForServer(maxRetries = 30, delayMs = 500): Promise<void> {
    for (let i = 0; i < maxRetries; i++) {
      try {
        await this.request('GET', '/health');
        return;
      } catch {
        await new Promise((resolve) => setTimeout(resolve, delayMs));
      }
    }
    throw new Error('Python server failed to start');
  }

  async stop(): Promise<void> {
    if (this.process) {
      // Try graceful shutdown first
      try {
        const status = await this.getStatus();
        if (status.recording) {
          await this.stopRecording();
        }
      } catch {
        // Ignore errors during shutdown
      }

      this.process.kill('SIGTERM');
      this.process = null;
    }
  }

  private request<T>(method: string, path: string, body?: unknown): Promise<T> {
    return new Promise((resolve, reject) => {
      const url = new URL(path, this.baseUrl);
      const options: http.RequestOptions = {
        hostname: PYTHON_HOST,
        port: PYTHON_PORT,
        path: url.pathname,
        method,
        headers: {
          'Content-Type': 'application/json',
        },
      };

      const req = http.request(options, (res) => {
        let data = '';
        res.on('data', (chunk) => (data += chunk));
        res.on('end', () => {
          try {
            if (res.statusCode && res.statusCode >= 400) {
              reject(new Error(`HTTP ${res.statusCode}: ${data}`));
            } else {
              resolve(JSON.parse(data) as T);
            }
          } catch (e) {
            reject(e);
          }
        });
      });

      req.on('error', reject);

      if (body) {
        req.write(JSON.stringify(body));
      }
      req.end();
    });
  }

  async startRecording(name?: string, fps = 1.0): Promise<StartResponse> {
    return this.request<StartResponse>('POST', '/start', { name, fps });
  }

  async stopRecording(): Promise<StopResponse> {
    return this.request<StopResponse>('POST', '/stop');
  }

  async getStatus(): Promise<StatusResponse> {
    return this.request<StatusResponse>('GET', '/status');
  }

  async listSessions(): Promise<SessionSummary[]> {
    return this.request<SessionSummary[]>('GET', '/sessions');
  }

  async getSession(sessionId: string): Promise<unknown> {
    return this.request<unknown>('GET', `/sessions/${sessionId}`);
  }

  async analyzeSession(sessionId: string): Promise<AnalyzeResponse> {
    return this.request<AnalyzeResponse>('POST', '/analyze', { session_id: sessionId });
  }

  async executeWorkflow(workflowId: string, dryRun = false): Promise<ExecuteResponse> {
    return this.request<ExecuteResponse>('POST', '/execute', { workflow_id: workflowId, dry_run: dryRun });
  }

  async listWorkflows(): Promise<unknown[]> {
    return this.request<unknown[]>('GET', '/workflows');
  }

  async getWorkflow(workflowId: string): Promise<unknown> {
    return this.request<unknown>('GET', `/workflows/${workflowId}`);
  }
}
