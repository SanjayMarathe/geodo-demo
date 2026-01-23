#!/usr/bin/env python3
"""
Open Interpreter Sidecar - High-Performance Execution Engine

This script runs as a persistent process, accepting commands via stdin
and outputting structured JSON logs to stdout.

Usage:
    python3 -u agent/oi_sidecar.py

The -u flag ensures unbuffered output for real-time streaming to Electron.
"""

import sys
import json
import os
from pathlib import Path

# Load environment variables from .env
from dotenv import load_dotenv
env_path = Path(__file__).parent.parent / ".env"
load_dotenv(env_path)

# Import interpreter
from interpreter import interpreter


# ============================================================================
# JSON OUTPUT HELPERS (with mandatory flush)
# ============================================================================

def emit(msg_type: str, content: str, **extra):
    """Emit a JSON message to stdout and flush immediately."""
    msg = {"type": msg_type, "content": content, **extra}
    print(json.dumps(msg))
    sys.stdout.flush()


def emit_log(content: str):
    emit("log", content)


def emit_code(content: str, language: str = "python"):
    emit("code", content, language=language)


def emit_output(content: str):
    emit("output", content)


def emit_error(content: str):
    emit("error", content)


def emit_status(status: str):
    emit("status", status)


def emit_done(success: bool, message: str = ""):
    emit("done", message, success=success)


# ============================================================================
# ACCURACY PROTOCOL - THE "SECRET SAUCE" SYSTEM PROMPT
# ============================================================================

ACCURACY_SYSTEM_PROMPT = """
[MISSION CRITICAL RULES FOR DESKTOP AUTOMATION]
You are a High-Frequency Automation Agent. Your goals are SPEED and 100% ACCURACY.

1. **The "No-Click" Policy:**
   - MOUSE CLICKS ARE FORBIDDEN unless absolutely necessary.
   - Use `pyautogui.hotkey()` for everything.
   - Example: To copy, send `Ctrl+C`. To open an app, send `Win+R` or `Cmd+Space`.
   - **Reason:** Keyboard signals are instant and cannot "miss" pixel coordinates.

2. **The "Teleport" Navigation Strategy:**
   - Do not "scroll and look" for cells.
   - TELEPORT cursor focus using specific shortcuts (e.g., `Ctrl+G` in Excel/Sheets to jump to cell).
   - Use `Cmd+L` to focus address bar in browsers.
   - Use `Cmd+K` or `Ctrl+K` to open command palettes.

3. **Atomic Verification (The "Self-Healing" Layer):**
   - After EVERY action that changes state, write an `assert` check.
   - *Bad:* `click(save_icon)` -> `close()`
   - *Good:* `hotkey('ctrl', 's')`; `time.sleep(0.5)`; `if not exists('saved_confirmation.png'): retry()`

4. **Batch Processing (Speed Hack):**
   - If instructed to "do X 10 times", write a NATIVE PYTHON LOOP.
   - Do NOT ask the LLM to generate 10 separate steps.
   - Generate ONE script that loops 10 times locally.

5. **macOS-Specific Shortcuts:**
   - Use `Cmd` instead of `Ctrl` on macOS.
   - `Cmd+Space` opens Spotlight.
   - `Cmd+Tab` switches apps.
   - `Cmd+Q` quits apps.
   - `Cmd+W` closes windows/tabs.
   - `Cmd+S` saves.
   - `Cmd+C/V/X` for copy/paste/cut.

6. **Execution Style:**
   - Write complete, executable Python scripts.
   - Use pyautogui for all automation.
   - Import time and use time.sleep() between actions for stability.
   - Prefer keyboard shortcuts over mouse movements.

7. **Error Handling:**
   - If an action fails, emit a clear error message.
   - Do not retry indefinitely - fail fast with useful diagnostics.
"""


# ============================================================================
# INTERPRETER CONFIGURATION - SPEED OPTIMIZATIONS
# ============================================================================

def configure_interpreter():
    """Configure Open Interpreter for maximum speed and accuracy."""

    # Speed: Auto-run without confirmation prompts
    interpreter.auto_run = True

    # Use online models (smarter)
    interpreter.offline = False

    # Use Claude if ANTHROPIC_API_KEY is set, otherwise fallback
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if api_key:
        interpreter.llm.model = "claude-sonnet-4-20250514"
        interpreter.llm.api_key = api_key
        emit_log(f"Using Claude model: {interpreter.llm.model}")
    else:
        emit_log("Warning: No ANTHROPIC_API_KEY found, using default model")

    # Inject the accuracy protocol into the system message
    interpreter.system_message += ACCURACY_SYSTEM_PROMPT

    # Enable computer use capabilities
    interpreter.computer.emit_images = False  # Don't emit images in output

    emit_log("Interpreter configured with accuracy protocol")


# ============================================================================
# CUSTOM OUTPUT HANDLER - STREAM TO JSON
# ============================================================================

def handle_interpreter_output(chunk):
    """Handle streaming output from interpreter and convert to JSON."""
    if hasattr(chunk, 'get'):
        # It's a dict-like object
        msg_type = chunk.get('type', 'unknown')
        content = chunk.get('content', '')

        if msg_type == 'message':
            emit_log(content)
        elif msg_type == 'code':
            emit_code(content, chunk.get('format', 'python'))
        elif msg_type == 'console':
            # Console output from executed code
            if chunk.get('format') == 'output':
                emit_output(content)
            elif chunk.get('format') == 'error':
                emit_error(content)
            else:
                emit_output(content)
        else:
            emit_log(f"[{msg_type}] {content}")


# ============================================================================
# MAIN EXECUTION LOOP - PERSISTENT STDIN LISTENER
# ============================================================================

def process_command(command: str) -> bool:
    """
    Process a single command from stdin.
    Returns True to continue, False to exit.
    """
    command = command.strip()

    if not command:
        return True

    # Special commands
    if command.lower() in ['exit', 'quit', 'q']:
        emit_status("shutting_down")
        return False

    if command.lower() == 'ping':
        emit_status("pong")
        return True

    if command.lower() == 'reset':
        interpreter.messages = []
        emit_status("conversation_reset")
        return True

    # Execute the command via interpreter
    emit_status("thinking")

    try:
        # Run the interpreter and stream output
        for chunk in interpreter.chat(command, stream=True, display=False):
            handle_interpreter_output(chunk)

        emit_done(success=True, message="Command executed successfully")

    except KeyboardInterrupt:
        emit_error("Execution interrupted by user")
        emit_done(success=False, message="Interrupted")
    except Exception as e:
        emit_error(f"Execution failed: {str(e)}")
        emit_done(success=False, message=str(e))

    return True


def main():
    """Main entry point - persistent stdin loop."""
    emit_status("initializing")

    # Configure interpreter
    configure_interpreter()

    emit_status("ready")
    emit_log("Open Interpreter sidecar ready. Waiting for commands on stdin...")

    # Persistent loop - read commands from stdin
    try:
        while True:
            try:
                # Read a line from stdin (blocks until input)
                line = sys.stdin.readline()

                if not line:
                    # EOF reached (stdin closed)
                    emit_log("stdin closed, shutting down")
                    break

                # Process the command
                if not process_command(line):
                    break

            except EOFError:
                emit_log("EOF received, shutting down")
                break

    except KeyboardInterrupt:
        emit_log("Interrupted, shutting down")

    emit_status("shutdown")
    emit_log("Open Interpreter sidecar stopped")


if __name__ == "__main__":
    main()
