"""Computer Use API wrapper for executing desktop actions."""

import os
import base64
import time
from typing import Optional, Literal
from dataclasses import dataclass

import anthropic
import mss
import mss.tools
import pyautogui

# Disable pyautogui failsafe for automated execution
# (but we have our own safety controls)
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.1


@dataclass
class ScreenInfo:
    """Screen dimensions and scale."""
    width: int
    height: int
    scale: float = 1.0


@dataclass
class ActionResult:
    """Result of executing an action."""
    success: bool
    action_type: str
    error: Optional[str] = None


class ComputerUseClient:
    """Client for Anthropic Computer Use API."""

    def __init__(self, api_key: Optional[str] = None):
        """Initialize the client.

        Args:
            api_key: Anthropic API key. If not provided, uses ANTHROPIC_API_KEY env var.
        """
        self.api_key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        if not self.api_key:
            raise ValueError("Anthropic API key required. Set ANTHROPIC_API_KEY env var.")

        self.client = anthropic.Anthropic(api_key=self.api_key)
        self.model = "claude-sonnet-4-20250514"
        self.screen_info = self._get_screen_info()

    def _get_screen_info(self) -> ScreenInfo:
        """Get current screen dimensions."""
        with mss.mss() as sct:
            monitor = sct.monitors[1]  # Primary monitor
            return ScreenInfo(
                width=monitor["width"],
                height=monitor["height"],
                scale=1.0  # macOS might need adjustment
            )

    def capture_screenshot(self) -> str:
        """Capture current screen and return base64-encoded PNG.

        Returns:
            Base64-encoded PNG image
        """
        with mss.mss() as sct:
            screenshot = sct.grab(sct.monitors[1])
            png_bytes = mss.tools.to_png(screenshot.rgb, screenshot.size)
            return base64.standard_b64encode(png_bytes).decode("utf-8")

    def execute_action(
        self,
        action_type: Literal["click", "type", "scroll", "key", "move"],
        **kwargs
    ) -> ActionResult:
        """Execute a desktop action.

        Args:
            action_type: Type of action to perform
            **kwargs: Action-specific parameters

        Returns:
            ActionResult indicating success/failure
        """
        try:
            if action_type == "click":
                return self._execute_click(**kwargs)
            elif action_type == "type":
                return self._execute_type(**kwargs)
            elif action_type == "scroll":
                return self._execute_scroll(**kwargs)
            elif action_type == "key":
                return self._execute_key(**kwargs)
            elif action_type == "move":
                return self._execute_move(**kwargs)
            else:
                return ActionResult(
                    success=False,
                    action_type=action_type,
                    error=f"Unknown action type: {action_type}"
                )
        except Exception as e:
            return ActionResult(
                success=False,
                action_type=action_type,
                error=str(e)
            )

    def _execute_click(
        self,
        x: int,
        y: int,
        button: str = "left",
        clicks: int = 1
    ) -> ActionResult:
        """Execute a mouse click."""
        # Scale coordinates if needed
        x = int(x * self.screen_info.scale)
        y = int(y * self.screen_info.scale)

        pyautogui.click(x, y, clicks=clicks, button=button)
        return ActionResult(success=True, action_type="click")

    def _execute_type(self, text: str) -> ActionResult:
        """Type text."""
        pyautogui.typewrite(text, interval=0.02)
        return ActionResult(success=True, action_type="type")

    def _execute_scroll(
        self,
        x: int,
        y: int,
        dx: int = 0,
        dy: int = 0
    ) -> ActionResult:
        """Execute scroll action."""
        pyautogui.moveTo(x, y)
        pyautogui.scroll(dy)  # pyautogui scroll is vertical only
        return ActionResult(success=True, action_type="scroll")

    def _execute_key(self, key: str) -> ActionResult:
        """Execute keyboard shortcut or key press."""
        # Parse key combinations like "cmd+c"
        if "+" in key:
            keys = key.lower().split("+")
            # Map common key names
            key_map = {
                "cmd": "command",
                "ctrl": "ctrl",
                "alt": "alt",
                "shift": "shift",
                "enter": "return",
                "esc": "escape"
            }
            mapped_keys = [key_map.get(k, k) for k in keys]
            pyautogui.hotkey(*mapped_keys)
        else:
            pyautogui.press(key)

        return ActionResult(success=True, action_type="key")

    def _execute_move(self, x: int, y: int) -> ActionResult:
        """Move mouse to position."""
        x = int(x * self.screen_info.scale)
        y = int(y * self.screen_info.scale)
        pyautogui.moveTo(x, y)
        return ActionResult(success=True, action_type="move")

    def get_next_action(
        self,
        workflow_context: str,
        current_step: int,
        messages: list[dict]
    ) -> dict:
        """Ask Claude what action to take next.

        Args:
            workflow_context: Description of the workflow being executed
            current_step: Current step number
            messages: Conversation history

        Returns:
            Dict with action details from Claude
        """
        # Capture current screen
        screenshot_b64 = self.capture_screenshot()

        # Build the message
        user_content = [
            {
                "type": "text",
                "text": f"Current step: {current_step}\nWorkflow: {workflow_context}\n\nWhat action should I take next? Respond with a JSON action."
            },
            {
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": "image/png",
                    "data": screenshot_b64
                }
            }
        ]

        messages_with_screen = messages + [{"role": "user", "content": user_content}]

        response = self.client.messages.create(
            model=self.model,
            max_tokens=1024,
            system=self._get_agent_system_prompt(),
            messages=messages_with_screen
        )

        return self._parse_action_response(response)

    def _get_agent_system_prompt(self) -> str:
        """Get the system prompt for the execution agent."""
        return f"""You are a desktop automation agent. You can see the screen and must decide what action to take.

Screen dimensions: {self.screen_info.width}x{self.screen_info.height}

You can perform these actions:
1. click: Click at coordinates - {{"action": "click", "x": 100, "y": 200, "button": "left"}}
2. type: Type text - {{"action": "type", "text": "hello"}}
3. key: Press key/shortcut - {{"action": "key", "key": "cmd+c"}}
4. scroll: Scroll at position - {{"action": "scroll", "x": 100, "y": 200, "dy": -3}}
5. wait: Wait for something - {{"action": "wait", "ms": 1000}}
6. done: Mark workflow complete - {{"action": "done", "reason": "task completed"}}

IMPORTANT:
- Look at the screenshot carefully to find UI elements
- Use semantic understanding to find buttons, fields, etc.
- Respond with ONLY a JSON action object, no other text
- If stuck, try clicking or scrolling to find the right element"""

    def _parse_action_response(self, response) -> dict:
        """Parse Claude's response to extract the action."""
        import json
        import re

        text = response.content[0].text.strip()

        # Try to find JSON in the response
        json_match = re.search(r"\{[\s\S]*?\}", text)
        if json_match:
            try:
                return json.loads(json_match.group(0))
            except json.JSONDecodeError:
                pass

        # Default to done if can't parse
        return {"action": "error", "reason": "Could not parse action from response"}
