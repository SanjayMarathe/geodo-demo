/**
 * Open Interpreter Bridge - High-Performance Sidecar Communication
 *
 * Spawns a persistent Python process and communicates via stdin/stdout.
 * The Python process stays alive for the entire session (no respawn overhead).
 */

import { spawn, ChildProcess } from 'child_process';
import * as path from 'path';
import { EventEmitter } from 'events';

export interface OIMessage {
  type: 'log' | 'code' | 'output' | 'error' | 'status' | 'done';
  content: string;
  success?: boolean;
  language?: string;
}

export interface OIExecuteResult {
  success: boolean;
  messages: OIMessage[];
  error?: string;
}

export class OIBridge extends EventEmitter {
  private process: ChildProcess | null = null;
  private isReady: boolean = false;
  private pendingResolve: ((result: OIExecuteResult) => void) | null = null;
  private currentMessages: OIMessage[] = [];
  private buffer: string = '';

  constructor() {
    super();
  }

  /**
   * Start the Open Interpreter sidecar process.
   */
  async start(): Promise<void> {
    if (this.process) {
      console.log('[OI Bridge] Process already running');
      return;
    }

    const projectRoot = path.join(__dirname, '../../..');
    const sidecarScript = path.join(projectRoot, 'agent', 'oi_sidecar.py');

    console.log(`[OI Bridge] Starting sidecar: ${sidecarScript}`);

    // Spawn with -u flag for unbuffered output
    this.process = spawn('python3', ['-u', sidecarScript], {
      cwd: projectRoot,
      env: { ...process.env, PYTHONUNBUFFERED: '1' },
      stdio: ['pipe', 'pipe', 'pipe'],
    });

    // Handle stdout - parse JSON lines
    this.process.stdout?.on('data', (data: Buffer) => {
      this.handleStdout(data.toString());
    });

    // Handle stderr - log errors
    this.process.stderr?.on('data', (data: Buffer) => {
      const text = data.toString().trim();
      if (text) {
        console.error(`[OI Bridge] stderr: ${text}`);
        this.emit('stderr', text);
      }
    });

    // Handle process exit
    this.process.on('exit', (code) => {
      console.log(`[OI Bridge] Process exited with code ${code}`);
      this.isReady = false;
      this.process = null;
      this.emit('exit', code);
    });

    this.process.on('error', (err) => {
      console.error(`[OI Bridge] Process error: ${err.message}`);
      this.emit('error', err);
    });

    // Wait for ready status
    await this.waitForReady();
  }

  /**
   * Wait for the sidecar to be ready.
   */
  private waitForReady(): Promise<void> {
    return new Promise((resolve, reject) => {
      const timeout = setTimeout(() => {
        reject(new Error('Sidecar startup timeout'));
      }, 30000);

      const checkReady = (msg: OIMessage) => {
        if (msg.type === 'status' && msg.content === 'ready') {
          clearTimeout(timeout);
          this.isReady = true;
          this.removeListener('message', checkReady);
          resolve();
        }
      };

      this.on('message', checkReady);
    });
  }

  /**
   * Handle stdout data - parse JSON lines.
   */
  private handleStdout(data: string): void {
    this.buffer += data;

    // Process complete lines
    const lines = this.buffer.split('\n');
    this.buffer = lines.pop() || ''; // Keep incomplete line in buffer

    for (const line of lines) {
      if (!line.trim()) continue;

      try {
        const msg: OIMessage = JSON.parse(line);
        this.emit('message', msg);

        // Collect messages for current execution
        this.currentMessages.push(msg);

        // Check if execution is done
        if (msg.type === 'done' && this.pendingResolve) {
          const result: OIExecuteResult = {
            success: msg.success ?? false,
            messages: [...this.currentMessages],
            error: msg.success ? undefined : msg.content,
          };
          this.pendingResolve(result);
          this.pendingResolve = null;
          this.currentMessages = [];
        }
      } catch (e) {
        // Not valid JSON, emit as raw log
        console.log(`[OI Bridge] Raw output: ${line}`);
        this.emit('raw', line);
      }
    }
  }

  /**
   * Execute a command via the sidecar.
   */
  async execute(command: string): Promise<OIExecuteResult> {
    if (!this.process || !this.isReady) {
      throw new Error('Sidecar not ready');
    }

    return new Promise((resolve, reject) => {
      this.currentMessages = [];
      this.pendingResolve = resolve;

      // Set timeout for execution
      const timeout = setTimeout(() => {
        this.pendingResolve = null;
        reject(new Error('Execution timeout'));
      }, 300000); // 5 minute timeout

      // Clear timeout when done
      const originalResolve = this.pendingResolve;
      this.pendingResolve = (result) => {
        clearTimeout(timeout);
        originalResolve(result);
      };

      // Send command to stdin
      this.process!.stdin?.write(command + '\n');
    });
  }

  /**
   * Send a ping to check if sidecar is alive.
   */
  async ping(): Promise<boolean> {
    if (!this.process || !this.isReady) {
      return false;
    }

    return new Promise((resolve) => {
      const timeout = setTimeout(() => resolve(false), 5000);

      const checkPong = (msg: OIMessage) => {
        if (msg.type === 'status' && msg.content === 'pong') {
          clearTimeout(timeout);
          this.removeListener('message', checkPong);
          resolve(true);
        }
      };

      this.on('message', checkPong);
      this.process!.stdin?.write('ping\n');
    });
  }

  /**
   * Reset the conversation history.
   */
  async reset(): Promise<void> {
    if (!this.process || !this.isReady) {
      throw new Error('Sidecar not ready');
    }

    return new Promise((resolve) => {
      const checkReset = (msg: OIMessage) => {
        if (msg.type === 'status' && msg.content === 'conversation_reset') {
          this.removeListener('message', checkReset);
          resolve();
        }
      };

      this.on('message', checkReset);
      this.process!.stdin?.write('reset\n');
    });
  }

  /**
   * Stop the sidecar process.
   */
  async stop(): Promise<void> {
    if (!this.process) {
      return;
    }

    return new Promise((resolve) => {
      this.process!.on('exit', () => {
        this.process = null;
        this.isReady = false;
        resolve();
      });

      // Send exit command
      this.process!.stdin?.write('exit\n');

      // Force kill after timeout
      setTimeout(() => {
        if (this.process) {
          this.process.kill('SIGTERM');
        }
      }, 5000);
    });
  }

  /**
   * Check if the sidecar is running and ready.
   */
  get ready(): boolean {
    return this.isReady && this.process !== null;
  }
}

// Singleton instance
let oiBridge: OIBridge | null = null;

export function getOIBridge(): OIBridge {
  if (!oiBridge) {
    oiBridge = new OIBridge();
  }
  return oiBridge;
}
