# Geodo - Desktop Automation Platform

**Watch. Learn. Do.**

Geodo is a Learning from Demonstration (LfD) platform that records desktop actions, analyzes them with multimodal AI, and replays them via computer use APIs. Build automations by demonstration, not code.

---

## Table of Contents

- [Architecture](#architecture)
- [Data Flow](#data-flow)
- [Components](#components)
- [Installation](#installation)
- [Configuration](#configuration)
- [API Reference](#api-reference)
- [Data Schemas](#data-schemas)
- [Execution Engines](#execution-engines)
- [IPC Protocol](#ipc-protocol)
- [Performance](#performance)
- [Extending](#extending)
- [Troubleshooting](#troubleshooting)

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              ELECTRON APP                                    │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐                      │
│  │  Renderer   │◄──►│   Preload   │◄──►│    Main     │                      │
│  │  (React)    │    │ (IPC Bridge)│    │  Process    │                      │
│  └─────────────┘    └─────────────┘    └──────┬──────┘                      │
└─────────────────────────────────────────────────┼────────────────────────────┘
                                                  │
                    ┌─────────────────────────────┼─────────────────────────────┐
                    │                             │                             │
                    ▼                             ▼                             │
        ┌───────────────────┐         ┌───────────────────┐                    │
        │   Python Bridge   │         │    OI Bridge      │                    │
        │   (HTTP Client)   │         │  (stdin/stdout)   │                    │
        └─────────┬─────────┘         └─────────┬─────────┘                    │
                  │                             │                              │
                  ▼                             ▼                              │
        ┌───────────────────┐         ┌───────────────────┐                    │
        │  FastAPI Server   │         │   OI Sidecar      │                    │
        │  (uvicorn:8765)   │         │ (persistent proc) │                    │
        │                   │         │                   │                    │
        │  ┌─────────────┐  │         │  ┌─────────────┐  │                    │
        │  │  Recorder   │  │         │  │    Open     │  │                    │
        │  │  - capture  │  │         │  │ Interpreter │  │                    │
        │  │  - hooks    │  │         │  │  + Claude   │  │                    │
        │  │  - session  │  │         │  └─────────────┘  │                    │
        │  └─────────────┘  │         └───────────────────┘                    │
        │                   │                                                  │
        │  ┌─────────────┐  │                                                  │
        │  │  Analyzer   │  │                                                  │
        │  │  (Claude    │  │                                                  │
        │  │   Vision)   │  │                                                  │
        │  └─────────────┘  │                                                  │
        │                   │                                                  │
        │  ┌─────────────┐  │                                                  │
        │  │  Executor   │  │                                                  │
        │  │ (Computer   │  │                                                  │
        │  │  Use API)   │  │                                                  │
        │  └─────────────┘  │                                                  │
        └───────────────────┘                                                  │
                                                                               │
        ┌───────────────────┐                                                  │
        │  Next.js Dashboard│◄─────────HTTP────────────────────────────────────┘
        │  (localhost:3000) │
        └───────────────────┘
```

### Directory Structure

```
geodo/
├── recorder/                 # Python recording service
│   ├── __init__.py
│   ├── main.py              # FastAPI server + endpoints
│   ├── capture.py           # Screenshot capture (mss library)
│   ├── input_hooks.py       # Mouse/keyboard hooks (pynput)
│   ├── accessibility.py     # macOS window/app detection (pyobjc)
│   └── session.py           # Session CRUD + JSON storage
├── engine/                   # Workflow analysis
│   ├── __init__.py
│   ├── analyzer.py          # Claude vision pipeline
│   └── prompts.py           # System/user prompt templates
├── agent/                    # Execution engines
│   ├── __init__.py
│   ├── executor.py          # Standard workflow executor
│   ├── computer_use.py      # Anthropic Computer Use wrapper
│   └── oi_sidecar.py        # Open Interpreter sidecar
├── electron/                 # Desktop application
│   ├── main/
│   │   ├── index.ts         # App lifecycle + IPC handlers
│   │   ├── python-bridge.ts # HTTP client for FastAPI
│   │   └── oi-bridge.ts     # stdin/stdout bridge to sidecar
│   ├── renderer/
│   │   └── index.html       # Recording UI
│   └── preload/
│       └── index.ts         # Secure IPC exposure
├── dashboard/                # Web dashboard (Next.js)
│   └── src/
│       ├── app/             # App router pages
│       ├── components/      # React components
│       └── lib/api.ts       # API client
├── sessions/                 # Recorded session storage
│   └── {session_id}/
│       ├── session.json     # Metadata + events
│       └── screenshots/     # Captured frames
├── workflows/                # Generated workflow storage
│   └── {workflow_id}.json
├── requirements.txt          # Python dependencies
├── package.json             # Node dependencies (electron)
└── .env                     # Environment variables
```

---

## Data Flow

### Recording Flow

```
User Action → pynput hooks → InputEvent → Session.events[]
                                              ↓
Screen State → mss capture → ScreenshotEvent → Session.events[]
                                              ↓
                                      session.json (persisted)
```

### Analysis Flow

```
session.json → Sample Screenshots → Base64 Encode → Claude Vision API
                                                          ↓
                                                   Structured JSON
                                                          ↓
                                                   workflow.json
```

### Execution Flow (Standard)

```
workflow.json → Executor.execute() → For each step:
                                          ↓
                    Screenshot → Claude Computer Use → Action
                                          ↓
                                    pyautogui.click/type
                                          ↓
                                    Verify + Next Step
```

### Execution Flow (High-Performance Sidecar)

```
workflow.json → OI Bridge → stdin (command string)
                                   ↓
                           Open Interpreter
                                   ↓
                           stdout (JSON lines)
                                   ↓
                           Parse + Stream to UI
```

---

## Components

### Recorder Service (`recorder/`)

#### `capture.py` - Screenshot Capture

Uses `mss` for cross-platform screen capture with minimal overhead.

```python
# Key functions
start_capture(output_dir: str, fps: float, callback: Callable)
stop_capture()
get_screenshot_count() -> int
```

- **FPS**: Configurable (default 1.0). Higher = more data, better analysis.
- **Format**: PNG, saved to `sessions/{id}/screenshots/`
- **Threading**: Runs in background thread with precise timing

#### `input_hooks.py` - Input Event Capture

Uses `pynput` for global mouse/keyboard hooks.

```python
# Event types
InputEvent:
  - type: "mouse_click" | "mouse_scroll" | "key_press" | "key_release"
  - timestamp: int (ms since epoch)
  - x, y: int (mouse position)
  - button: str (mouse button)
  - key: str (key name)
  - modifiers: list[str] (cmd, shift, ctrl, alt)
```

- **Coordinate system**: Screen pixels from top-left
- **Modifier tracking**: Real-time state of Cmd/Ctrl/Shift/Alt

#### `accessibility.py` - macOS Window Detection

Uses `pyobjc` to query macOS accessibility APIs.

```python
get_focused_app() -> dict:
  {
    "app_name": "Google Chrome",
    "window_title": "GitHub - geodo",
    "bundle_id": "com.google.Chrome"
  }
```

- **Requires**: Accessibility permission in System Preferences
- **Fallback**: Returns empty dict if permission denied

#### `session.py` - Session Management

```python
create_session(name: str) -> Session
end_session() -> Session
add_input_event(event: InputEvent)
add_screenshot_event(event: ScreenshotEvent)
list_sessions() -> list[dict]
load_session(session_id: str) -> Session
delete_session(session_id: str) -> bool
```

### Analysis Engine (`engine/`)

#### `analyzer.py` - Workflow Generation

```python
class WorkflowAnalyzer:
    def analyze_session(session_path: str) -> dict:
        # 1. Load session.json
        # 2. Sample key screenshots (max 20)
        # 3. Build multimodal prompt with images
        # 4. Call Claude API (claude-sonnet-4-20250514)
        # 5. Parse response into workflow schema
        # 6. Return workflow dict
```

**Screenshot Sampling Strategy:**
- First and last screenshots always included
- Screenshots near input events prioritized
- Even distribution across session timeline
- Max 20 images per API call (token limit)

#### `prompts.py` - LLM Prompts

```python
ANALYSIS_SYSTEM_PROMPT  # Role + output format
ANALYSIS_USER_PROMPT    # Template with {events} placeholder
```

The prompts instruct Claude to:
1. Identify the user's high-level goal
2. Break down into discrete steps
3. Use semantic descriptions (not pixel coordinates)
4. Output valid JSON matching workflow schema

### Execution Agents (`agent/`)

#### `executor.py` - Standard Executor

```python
class WorkflowExecutor:
    def __init__(self, dry_run: bool = False)
    def execute(self, workflow: dict) -> ExecutionResult
```

**Execution Loop:**
```
1. Take screenshot of current state
2. Send to Claude with workflow context
3. Claude returns next action
4. Execute action via pyautogui
5. Wait for UI to settle
6. Repeat until done or max iterations
```

#### `computer_use.py` - Anthropic API Wrapper

```python
class ComputerUseClient:
    def execute_action(self, action: dict) -> bool
    def take_screenshot(self) -> str  # base64
```

Wraps Anthropic's Computer Use beta API for:
- `computer_20241022` tool type
- Screenshot capture
- Mouse/keyboard actions

#### `oi_sidecar.py` - Open Interpreter Sidecar

High-performance execution engine using Open Interpreter.

**Process Model:**
- Spawned once at app startup
- Persistent stdin/stdout communication
- No respawn overhead per command

**Protocol:**
```
→ stdin:  command string + newline
← stdout: JSON lines (one per message)
```

**Message Types:**
```json
{"type": "status", "content": "ready"}
{"type": "log", "content": "Starting automation..."}
{"type": "code", "content": "import pyautogui", "language": "python"}
{"type": "output", "content": "Clicked button"}
{"type": "error", "content": "Element not found"}
{"type": "done", "content": "Complete", "success": true}
```

**Accuracy Protocol (System Prompt):**

```
1. NO-CLICK POLICY
   - Keyboard shortcuts over mouse clicks
   - pyautogui.hotkey() preferred
   - Reason: Keyboard signals can't miss coordinates

2. TELEPORT NAVIGATION
   - Ctrl+G (Excel/Sheets) to jump to cell
   - Cmd+L (Browser) to focus address bar
   - Cmd+K for command palettes

3. ATOMIC VERIFICATION
   - Assert check after every state change
   - Retry logic for transient failures

4. BATCH PROCESSING
   - Native Python loops for repetition
   - Single script, not multiple LLM calls

5. macOS SHORTCUTS
   - Cmd instead of Ctrl
   - Cmd+Space (Spotlight), Cmd+Tab (switch)
   - Cmd+Q (quit), Cmd+W (close)
```

---

## Installation

### Prerequisites

| Requirement | Version | Notes |
|-------------|---------|-------|
| macOS | 12+ | Required for accessibility APIs |
| Python | 3.11+ | With pip |
| Node.js | 20+ | With npm |
| Anthropic API | - | API key required |

### Step-by-Step

```bash
# 1. Clone repository
git clone https://github.com/yourorg/geodo.git
cd geodo

# 2. Install Python dependencies
pip3 install -r requirements.txt

# 3. Install Electron dependencies
cd electron
npm install
cd ..

# 4. Install Dashboard dependencies (optional)
cd dashboard
npm install
cd ..

# 5. Configure environment
cp .env.example .env
# Edit .env with your ANTHROPIC_API_KEY

# 6. Grant macOS permissions
# System Preferences > Privacy & Security > Accessibility
# Add: Terminal, iTerm, or your IDE
```

### Verify Installation

```bash
# Test Python imports
python3 -c "from recorder.main import app; print('Recorder OK')"
python3 -c "from engine.analyzer import WorkflowAnalyzer; print('Analyzer OK')"
python3 -c "from agent.oi_sidecar import main; print('Sidecar OK')"

# Test Electron build
cd electron && npm run build:ts && echo "Electron OK"
```

---

## Configuration

### Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `ANTHROPIC_API_KEY` | Yes | API key from console.anthropic.com |

### Recording Settings

Configurable via API:

```json
POST /start
{
  "name": "My Recording",
  "fps": 2.0  // Screenshots per second (default: 1.0)
}
```

### Analyzer Settings

In `engine/analyzer.py`:

```python
MAX_SCREENSHOTS = 20      # Max images per API call
MODEL = "claude-sonnet-4-20250514"  # Claude model
MAX_TOKENS = 4096         # Response token limit
```

### Executor Settings

In `agent/executor.py`:

```python
MAX_ITERATIONS = 50       # Safety limit
ACTION_DELAY = 0.5        # Seconds between actions
SCREENSHOT_DELAY = 0.3    # Wait for UI to settle
```

### OI Sidecar Settings

In `agent/oi_sidecar.py`:

```python
interpreter.auto_run = True        # No confirmation prompts
interpreter.offline = False        # Use cloud models
interpreter.llm.model = "claude-sonnet-4-20250514"
```

---

## API Reference

Base URL: `http://127.0.0.1:8765`

### Recording

#### `POST /start`

Start a new recording session.

**Request:**
```json
{
  "name": "Optional session name",
  "fps": 1.0
}
```

**Response:**
```json
{
  "session_id": "550e8400-e29b-41d4-a716-446655440000",
  "message": "Recording started"
}
```

#### `POST /stop`

Stop the current recording.

**Response:**
```json
{
  "session_id": "550e8400-e29b-41d4-a716-446655440000",
  "duration_ms": 45000,
  "event_count": 127,
  "message": "Recording stopped"
}
```

#### `GET /status`

Get current recording status.

**Response:**
```json
{
  "recording": true,
  "session_id": "550e8400-e29b-41d4-a716-446655440000",
  "screenshot_count": 45,
  "accessibility_permission": true
}
```

### Sessions

#### `GET /sessions`

List all recorded sessions.

**Response:**
```json
[
  {
    "session_id": "550e8400-e29b-41d4-a716-446655440000",
    "created_at": "2024-01-15T10:30:00Z",
    "name": "Login flow",
    "duration_ms": 45000,
    "event_count": 127
  }
]
```

#### `GET /sessions/{session_id}`

Get full session details including all events.

#### `DELETE /sessions/{session_id}`

Delete a session and its files.

### Workflows

#### `POST /analyze`

Analyze a session and generate a workflow.

**Request:**
```json
{
  "session_id": "550e8400-e29b-41d4-a716-446655440000"
}
```

**Response:**
```json
{
  "workflow_id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
  "name": "Login to Dashboard",
  "description": "Logs into the admin dashboard with credentials",
  "steps_count": 5
}
```

#### `GET /workflows`

List all generated workflows.

#### `GET /workflows/{workflow_id}`

Get full workflow details including steps.

#### `DELETE /workflows/{workflow_id}`

Delete a workflow.

#### `POST /execute`

Execute a workflow.

**Request:**
```json
{
  "workflow_id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
  "dry_run": false
}
```

**Response:**
```json
{
  "success": true,
  "state": "completed",
  "steps_completed": 5,
  "error": null
}
```

### Health

#### `GET /health`

Health check endpoint.

**Response:**
```json
{
  "status": "healthy"
}
```

---

## Data Schemas

### Session Schema

```json
{
  "session_id": "uuid",
  "created_at": "ISO 8601 timestamp",
  "ended_at": "ISO 8601 timestamp",
  "name": "Optional name",
  "duration_ms": 45000,
  "events": [
    {
      "type": "screenshot",
      "timestamp": 1705312200000,
      "path": "screenshots/0001.png",
      "app_context": {
        "app_name": "Google Chrome",
        "window_title": "GitHub"
      }
    },
    {
      "type": "mouse_click",
      "timestamp": 1705312201500,
      "x": 540,
      "y": 320,
      "button": "left",
      "app_context": {
        "app_name": "Google Chrome",
        "window_title": "GitHub"
      }
    },
    {
      "type": "key_press",
      "timestamp": 1705312203000,
      "key": "a",
      "modifiers": ["cmd"]
    }
  ]
}
```

### Workflow Schema

```json
{
  "workflow_id": "uuid",
  "created_at": "ISO 8601 timestamp",
  "source_session": "session uuid",
  "name": "Human-readable name",
  "description": "What this workflow accomplishes",
  "steps": [
    {
      "action": "click",
      "target": "Login button in the top-right corner",
      "app_context": "Google Chrome"
    },
    {
      "action": "type",
      "target": "Username input field",
      "value": "admin@example.com"
    },
    {
      "action": "type",
      "target": "Password input field",
      "value": "{{password}}"
    },
    {
      "action": "click",
      "target": "Submit button"
    },
    {
      "action": "wait",
      "target": "Dashboard page to load",
      "value": "2000"
    }
  ]
}
```

### OI Message Schema

```json
{
  "type": "log | code | output | error | status | done",
  "content": "Message content",
  "success": true,       // Only for type=done
  "language": "python"   // Only for type=code
}
```

---

## Execution Engines

### Comparison

| Feature | Standard Executor | OI Sidecar |
|---------|------------------|------------|
| Speed | Slower (API per action) | Faster (batched) |
| Accuracy | Pixel-based | Keyboard-first |
| Startup | Per execution | Once at app start |
| Context | Stateless | Persistent conversation |
| Best for | Complex visual tasks | Repetitive automation |

### When to Use Which

**Standard Executor:**
- Tasks requiring visual verification
- Dynamic UIs where element positions vary
- First-time workflow execution (debugging)

**OI Sidecar:**
- High-frequency automation
- Repetitive tasks (data entry, form filling)
- Tasks with known keyboard shortcuts

### Switching Engines

In the Electron app, two IPC methods are available:

```typescript
// Standard executor (via FastAPI)
window.geodo.executeWorkflow(workflowId, dryRun)

// OI Sidecar (direct)
window.geodo.oiExecuteWorkflow(workflowId)
```

---

## IPC Protocol

### Electron ↔ Renderer

Uses Electron's `contextBridge` for secure IPC.

**Exposed API (`window.geodo`):**

```typescript
interface GeodoAPI {
  // Recording
  startRecording(options?: { name?: string; fps?: number }): Promise<StartResponse>
  stopRecording(): Promise<StopResponse>
  getStatus(): Promise<StatusResponse>

  // Sessions
  listSessions(): Promise<SessionSummary[]>
  getSession(sessionId: string): Promise<Session>

  // Workflows
  analyzeSession(sessionId: string): Promise<AnalyzeResponse>
  executeWorkflow(workflowId: string, dryRun?: boolean): Promise<ExecuteResponse>

  // OI Sidecar
  oiExecute(command: string): Promise<OIExecuteResult>
  oiExecuteWorkflow(workflowId: string): Promise<OIExecuteResult>
  oiPing(): Promise<boolean>
  oiReset(): Promise<void>
  oiStatus(): Promise<{ ready: boolean }>

  // Events
  onRecordingStopped(callback: () => void): () => void
  onOIMessage(callback: (msg: OIMessage) => void): () => void
  onOIError(callback: (error: string) => void): () => void
  onOIExit(callback: (code: number) => void): () => void
}
```

### Main Process ↔ Python Bridge

HTTP client to FastAPI server:

```typescript
class PythonBridge {
  private baseUrl = 'http://127.0.0.1:8765'

  async request<T>(method: string, path: string, body?: unknown): Promise<T>
  async startRecording(name?: string, fps?: number): Promise<StartResponse>
  async stopRecording(): Promise<StopResponse>
  // ... etc
}
```

### Main Process ↔ OI Sidecar

stdin/stdout with JSON line protocol:

```typescript
class OIBridge extends EventEmitter {
  private process: ChildProcess

  async start(): Promise<void>      // Spawn python3 -u oi_sidecar.py
  async stop(): Promise<void>       // Send 'exit\n' + SIGTERM
  async execute(command: string): Promise<OIExecuteResult>
  async ping(): Promise<boolean>    // Send 'ping\n', expect 'pong'
  async reset(): Promise<void>      // Send 'reset\n'
}
```

---

## Performance

### Recording Overhead

| Component | CPU Impact | Memory |
|-----------|------------|--------|
| Screenshot (1 FPS) | ~2% | ~50MB |
| Input hooks | <1% | ~10MB |
| Accessibility | <1% | ~5MB |

### Analysis Latency

| Session Length | Screenshots | API Time |
|---------------|-------------|----------|
| 30 seconds | 10-15 | ~5s |
| 2 minutes | 20 (max) | ~8s |
| 10 minutes | 20 (max) | ~10s |

### Execution Speed

| Engine | Actions/sec | Notes |
|--------|------------|-------|
| Standard | 0.5-1 | Includes screenshot + API |
| OI Sidecar | 2-5 | Batched, keyboard-first |

### Optimization Tips

1. **Recording**: Use lower FPS for longer sessions
2. **Analysis**: Session length doesn't significantly impact time (capped screenshots)
3. **Execution**: Use OI Sidecar for repetitive tasks
4. **Memory**: Sessions auto-cleanup after 30 days (configure in session.py)

---

## Extending

### Adding a New Action Type

1. Update `engine/prompts.py` to recognize the action
2. Add handler in `agent/executor.py`:

```python
def _execute_action(self, step: dict) -> bool:
    action = step.get('action')
    if action == 'my_new_action':
        return self._handle_my_new_action(step)
    # ...
```

3. Update workflow schema documentation

### Adding a New Execution Engine

1. Create `agent/my_engine.py`:

```python
class MyEngine:
    def execute(self, workflow: dict) -> ExecutionResult:
        # Implementation
        pass
```

2. Add IPC handler in `electron/main/index.ts`
3. Expose via preload script
4. Add UI controls in renderer

### Custom Analysis Prompts

Edit `engine/prompts.py`:

```python
ANALYSIS_SYSTEM_PROMPT = """
Your custom instructions here...
"""
```

Consider:
- Output format (must be valid JSON)
- Action vocabulary
- Domain-specific terminology

---

## Troubleshooting

### Common Errors

#### "Accessibility permission not granted"

```bash
# Check current permissions
tccutil reset Accessibility
# Then re-grant in System Preferences
```

#### "Client.__init__() got an unexpected keyword argument 'proxies'"

Version mismatch between httpx and anthropic:

```bash
pip3 install httpx==0.27.0
```

#### "ANTHROPIC_API_KEY not found"

```bash
# Verify .env exists and is loaded
cat .env | grep ANTHROPIC

# Check Python can read it
python3 -c "from dotenv import load_dotenv; load_dotenv('.env'); import os; print(os.environ.get('ANTHROPIC_API_KEY', 'NOT SET'))"
```

#### "Python process exited with code 1"

Check Python logs:

```bash
# Run server manually to see errors
cd geodo
python3 -m uvicorn recorder.main:app --host 127.0.0.1 --port 8765
```

#### "OI sidecar not ready"

```bash
# Test sidecar manually
cd geodo
python3 -u agent/oi_sidecar.py
# Type 'ping' and press Enter
# Should see: {"type": "status", "content": "pong"}
```

### Debug Mode

Enable verbose logging:

```python
# In recorder/main.py
logging.basicConfig(level=logging.DEBUG)
```

```typescript
// In electron/main/index.ts
process.env.NODE_ENV = 'development'
// Opens DevTools automatically
```

### Log Locations

| Component | Location |
|-----------|----------|
| FastAPI | stdout (visible in Electron console) |
| Electron Main | stdout + DevTools console |
| Electron Renderer | DevTools console |
| OI Sidecar | stderr → Electron console |

---

## License

MIT

---

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Run tests (when available)
5. Submit a pull request

### Code Style

- Python: Follow PEP 8
- TypeScript: ESLint defaults
- Commits: Conventional commits format
