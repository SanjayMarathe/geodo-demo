# Geodo - Desktop Automation Platform

**Watch. Learn. Do.**

Geodo records your desktop actions, analyzes them with AI, and replays them automatically. Build automations by demonstration, not code.

## Architecture

```
geodo/
├── recorder/          # Python FastAPI service
│   ├── main.py        # HTTP API (start/stop/analyze/execute)
│   ├── capture.py     # Screenshot capture (mss)
│   ├── input_hooks.py # Mouse/keyboard logging (pynput)
│   ├── accessibility.py # macOS window/app detection
│   └── session.py     # Session storage
├── engine/            # Workflow analysis
│   ├── analyzer.py    # Claude vision analysis
│   └── prompts.py     # LLM prompt templates
├── agent/             # Execution engine
│   ├── executor.py    # Workflow executor
│   ├── computer_use.py # Anthropic Computer Use API
│   └── oi_sidecar.py  # Open Interpreter sidecar (high-performance)
├── electron/          # Desktop app
│   ├── main/          # Main process
│   ├── renderer/      # UI
│   └── preload/       # IPC bridge
├── dashboard/         # Next.js web dashboard
├── sessions/          # Recorded sessions
└── workflows/         # Generated workflows
```

## Quick Start

### Prerequisites

- macOS (for accessibility APIs)
- Python 3.11+
- Node.js 20+
- Anthropic API key

### Installation

1. **Clone and install Python dependencies:**
   ```bash
   cd geodo
   pip3 install -r requirements.txt
   ```

2. **Install Node dependencies:**
   ```bash
   cd electron
   npm install
   ```

3. **Set up environment:**
   ```bash
   cp .env.example .env
   # Edit .env and add your ANTHROPIC_API_KEY
   ```

4. **Grant macOS permissions:**
   - System Preferences > Privacy & Security > Accessibility
   - Add Terminal (or your IDE)

### Running

**Electron App:**
```bash
cd electron
npm start
```

**Dashboard (optional):**
```bash
cd dashboard
npm install
npm run dev
# Open http://localhost:3000
```

## Usage

### Recording a Workflow

1. Click **Start Recording** in the Electron app
2. Perform the actions you want to automate
3. Click **Stop Recording**
4. Click **Analyze** to generate a workflow

### Executing a Workflow

From the dashboard or Electron app:
- **Run** - Execute the workflow
- **Dry Run** - Preview without executing

### API Endpoints

The recorder service runs on `http://127.0.0.1:8765`:

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/start` | POST | Start recording |
| `/stop` | POST | Stop recording |
| `/status` | GET | Recording status |
| `/sessions` | GET | List sessions |
| `/sessions/{id}` | GET | Get session |
| `/analyze` | POST | Analyze session |
| `/workflows` | GET | List workflows |
| `/workflows/{id}` | GET | Get workflow |
| `/execute` | POST | Execute workflow |

## How It Works

### 1. Recording
- Screenshots captured at configurable FPS (default: 1)
- Mouse clicks and keyboard events logged with timestamps
- Active app/window context captured via macOS accessibility APIs

### 2. Analysis
- Session screenshots sent to Claude with vision
- LLM identifies user intent and generates structured workflow
- Output: JSON workflow with semantic action descriptions

### 3. Execution
Two execution paths available:

**Standard (Computer Use API):**
- Uses Anthropic's Computer Use API
- Good for complex visual tasks

**High-Performance (Open Interpreter):**
- Persistent Python sidecar process
- Keyboard-first automation (faster, more reliable)
- Uses `pyautogui` with accuracy protocol

## Configuration

### Environment Variables

```bash
ANTHROPIC_API_KEY=sk-ant-...  # Required
```

### Accuracy Protocol

The Open Interpreter sidecar uses a "keyboard-first" approach:
- Prefers `Cmd+C`, `Cmd+V`, `Cmd+Tab` over mouse clicks
- Uses "teleport" navigation (e.g., `Ctrl+G` to jump to cell)
- Atomic verification after each action

## Development

### Project Structure

- **recorder/** - Python FastAPI backend
- **engine/** - LLM analysis pipeline
- **agent/** - Execution engines
- **electron/** - Desktop app (TypeScript)
- **dashboard/** - Web UI (Next.js)

### Building

```bash
# Build Electron app
cd electron
npm run build

# Build for distribution
npm run dist
```

### Testing

```bash
# Test recorder API
curl http://127.0.0.1:8765/health

# Test analysis
curl -X POST http://127.0.0.1:8765/analyze \
  -H "Content-Type: application/json" \
  -d '{"session_id": "your-session-id"}'
```

## Troubleshooting

### "Accessibility permission not granted"
Grant permission in System Preferences > Privacy & Security > Accessibility

### "Analysis failed: proxies error"
Version mismatch. Run:
```bash
pip3 install httpx==0.27.0
```

### "ANTHROPIC_API_KEY not found"
Ensure `.env` file exists in project root with your API key.

## License

MIT
