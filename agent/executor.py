"""Workflow executor - runs workflows using Computer Use API."""

import os
import json
import time
import threading
from pathlib import Path
from typing import Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

from pynput import keyboard

from .computer_use import ComputerUseClient, ActionResult


class ExecutionState(str, Enum):
    """Execution state."""
    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    STOPPED = "stopped"


@dataclass
class ExecutionLog:
    """Log entry for an execution step."""
    timestamp: str
    step: int
    action: dict
    result: dict
    screenshot_path: Optional[str] = None


@dataclass
class ExecutionResult:
    """Result of workflow execution."""
    success: bool
    state: ExecutionState
    steps_completed: int
    total_steps: int
    logs: list[ExecutionLog] = field(default_factory=list)
    error: Optional[str] = None


class WorkflowExecutor:
    """Executes workflows using Computer Use API with safety controls."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        max_iterations: int = 100,
        dry_run: bool = False
    ):
        """Initialize the executor.

        Args:
            api_key: Anthropic API key
            max_iterations: Maximum iterations before stopping
            dry_run: If True, describe actions without executing
        """
        self.client = ComputerUseClient(api_key)
        self.max_iterations = max_iterations
        self.dry_run = dry_run

        self._state = ExecutionState.IDLE
        self._paused = threading.Event()
        self._paused.set()  # Start unpaused
        self._stop_requested = False
        self._keyboard_listener: Optional[keyboard.Listener] = None
        self._logs: list[ExecutionLog] = []

    def execute(
        self,
        workflow: dict,
        on_step: Optional[Callable[[int, dict], None]] = None,
        on_complete: Optional[Callable[[ExecutionResult], None]] = None
    ) -> ExecutionResult:
        """Execute a workflow.

        Args:
            workflow: Workflow definition dict
            on_step: Callback for each step (step_num, action)
            on_complete: Callback when execution completes

        Returns:
            ExecutionResult
        """
        self._state = ExecutionState.RUNNING
        self._stop_requested = False
        self._logs = []

        # Start keyboard listener for panic button
        self._start_panic_listener()

        try:
            result = self._execute_loop(workflow, on_step)
        except Exception as e:
            result = ExecutionResult(
                success=False,
                state=ExecutionState.FAILED,
                steps_completed=len(self._logs),
                total_steps=len(workflow.get("steps", [])),
                logs=self._logs,
                error=str(e)
            )
        finally:
            self._stop_panic_listener()

        if on_complete:
            on_complete(result)

        return result

    def _execute_loop(
        self,
        workflow: dict,
        on_step: Optional[Callable[[int, dict], None]]
    ) -> ExecutionResult:
        """Main execution loop."""
        steps = workflow.get("steps", [])
        workflow_context = self._build_context(workflow)
        messages = []
        iterations = 0

        print(f"Starting workflow: {workflow.get('name', 'Unnamed')}")
        print(f"Steps: {len(steps)}")
        print(f"Dry run: {self.dry_run}")
        print("-" * 40)

        while iterations < self.max_iterations:
            # Check for pause
            self._paused.wait()

            # Check for stop
            if self._stop_requested:
                self._state = ExecutionState.STOPPED
                return ExecutionResult(
                    success=False,
                    state=ExecutionState.STOPPED,
                    steps_completed=iterations,
                    total_steps=len(steps),
                    logs=self._logs,
                    error="Stopped by user"
                )

            # Get next action from Claude
            action = self.client.get_next_action(
                workflow_context=workflow_context,
                current_step=iterations,
                messages=messages
            )

            print(f"Step {iterations + 1}: {action}")

            # Check if done
            if action.get("action") == "done":
                self._state = ExecutionState.COMPLETED
                return ExecutionResult(
                    success=True,
                    state=ExecutionState.COMPLETED,
                    steps_completed=iterations,
                    total_steps=len(steps),
                    logs=self._logs
                )

            # Check for error
            if action.get("action") == "error":
                self._state = ExecutionState.FAILED
                return ExecutionResult(
                    success=False,
                    state=ExecutionState.FAILED,
                    steps_completed=iterations,
                    total_steps=len(steps),
                    logs=self._logs,
                    error=action.get("reason", "Unknown error")
                )

            # Callback
            if on_step:
                on_step(iterations, action)

            # Execute action (unless dry run)
            if self.dry_run:
                print(f"  [DRY RUN] Would execute: {action}")
                result = ActionResult(success=True, action_type=action.get("action", "unknown"))
            else:
                result = self._execute_action(action)
                print(f"  Result: {result}")

            # Log the step
            log_entry = ExecutionLog(
                timestamp=datetime.utcnow().isoformat() + "Z",
                step=iterations,
                action=action,
                result={"success": result.success, "error": result.error}
            )
            self._logs.append(log_entry)

            # Update conversation
            messages.append({
                "role": "assistant",
                "content": json.dumps(action)
            })
            messages.append({
                "role": "user",
                "content": f"Action executed. Success: {result.success}. What's next?"
            })

            # Handle wait action
            if action.get("action") == "wait":
                wait_ms = action.get("ms", 1000)
                time.sleep(wait_ms / 1000)

            iterations += 1

        # Max iterations reached
        self._state = ExecutionState.FAILED
        return ExecutionResult(
            success=False,
            state=ExecutionState.FAILED,
            steps_completed=iterations,
            total_steps=len(steps),
            logs=self._logs,
            error="Max iterations reached"
        )

    def _execute_action(self, action: dict) -> ActionResult:
        """Execute a single action."""
        action_type = action.get("action")

        if action_type == "click":
            return self.client.execute_action(
                "click",
                x=action.get("x", 0),
                y=action.get("y", 0),
                button=action.get("button", "left"),
                clicks=action.get("clicks", 1)
            )
        elif action_type == "type":
            return self.client.execute_action(
                "type",
                text=action.get("text", "")
            )
        elif action_type == "key":
            return self.client.execute_action(
                "key",
                key=action.get("key", "")
            )
        elif action_type == "scroll":
            return self.client.execute_action(
                "scroll",
                x=action.get("x", 0),
                y=action.get("y", 0),
                dy=action.get("dy", 0)
            )
        elif action_type == "move":
            return self.client.execute_action(
                "move",
                x=action.get("x", 0),
                y=action.get("y", 0)
            )
        elif action_type == "wait":
            # Wait is handled in the main loop
            return ActionResult(success=True, action_type="wait")
        else:
            return ActionResult(
                success=False,
                action_type=action_type or "unknown",
                error=f"Unknown action: {action_type}"
            )

    def _build_context(self, workflow: dict) -> str:
        """Build context string for the agent."""
        lines = [
            f"Workflow: {workflow.get('name', 'Unnamed')}",
            f"Description: {workflow.get('description', 'No description')}",
            "",
            "Steps to follow:"
        ]

        for i, step in enumerate(workflow.get("steps", [])):
            action = step.get("action", "unknown")
            target = step.get("target", "")
            lines.append(f"  {i + 1}. {action}: {target}")

        return "\n".join(lines)

    def pause(self) -> None:
        """Pause execution."""
        self._paused.clear()
        self._state = ExecutionState.PAUSED
        print("Execution paused")

    def resume(self) -> None:
        """Resume execution."""
        self._paused.set()
        self._state = ExecutionState.RUNNING
        print("Execution resumed")

    def stop(self) -> None:
        """Stop execution."""
        self._stop_requested = True
        self._paused.set()  # Unblock if paused
        print("Stop requested")

    def _start_panic_listener(self) -> None:
        """Start listening for Escape key to pause."""
        def on_press(key):
            if key == keyboard.Key.esc:
                if self._state == ExecutionState.RUNNING:
                    self.pause()
                elif self._state == ExecutionState.PAUSED:
                    self.stop()

        self._keyboard_listener = keyboard.Listener(on_press=on_press)
        self._keyboard_listener.start()

    def _stop_panic_listener(self) -> None:
        """Stop the keyboard listener."""
        if self._keyboard_listener:
            self._keyboard_listener.stop()
            self._keyboard_listener = None

    @property
    def state(self) -> ExecutionState:
        """Get current execution state."""
        return self._state


def execute_workflow(
    workflow_path: str,
    api_key: Optional[str] = None,
    dry_run: bool = False
) -> ExecutionResult:
    """Convenience function to execute a workflow file.

    Args:
        workflow_path: Path to workflow JSON file
        api_key: Optional Anthropic API key
        dry_run: If True, describe actions without executing

    Returns:
        ExecutionResult
    """
    with open(workflow_path, "r") as f:
        workflow = json.load(f)

    executor = WorkflowExecutor(api_key=api_key, dry_run=dry_run)
    return executor.execute(workflow)


# CLI interface
if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python -m agent.executor <workflow_path> [--dry-run]")
        sys.exit(1)

    workflow_path = sys.argv[1]
    dry_run = "--dry-run" in sys.argv

    try:
        result = execute_workflow(workflow_path, dry_run=dry_run)
        print("\n" + "=" * 40)
        print(f"Execution complete!")
        print(f"State: {result.state}")
        print(f"Steps completed: {result.steps_completed}")
        print(f"Success: {result.success}")
        if result.error:
            print(f"Error: {result.error}")
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)
