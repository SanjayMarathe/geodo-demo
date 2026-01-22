"""Input hooks module for capturing mouse and keyboard events using pynput."""

import time
import threading
from typing import Callable, Optional, Set
from dataclasses import dataclass, field
from enum import Enum

from pynput import mouse, keyboard


class EventType(str, Enum):
    CLICK = "click"
    SCROLL = "scroll"
    KEYPRESS = "keypress"
    KEYRELEASE = "keyrelease"


@dataclass
class MouseEvent:
    """Represents a mouse event."""
    type: EventType
    timestamp: int  # milliseconds since session start
    x: int
    y: int
    button: Optional[str] = None  # "left", "right", "middle"
    pressed: Optional[bool] = None  # for click events
    dx: Optional[int] = None  # for scroll events
    dy: Optional[int] = None  # for scroll events


@dataclass
class KeyboardEvent:
    """Represents a keyboard event."""
    type: EventType
    timestamp: int  # milliseconds since session start
    key: str  # key name or character
    modifiers: list = field(default_factory=list)  # ["cmd", "shift", etc.]


@dataclass
class InputEvent:
    """Union type for input events."""
    event_type: str
    timestamp: int
    data: dict


class InputHooks:
    """Handles mouse and keyboard event capture."""

    def __init__(self):
        self._running = False
        self._start_time: float = 0
        self._callback: Optional[Callable[[InputEvent], None]] = None
        self._mouse_listener: Optional[mouse.Listener] = None
        self._keyboard_listener: Optional[keyboard.Listener] = None
        self._pressed_modifiers: Set[str] = set()

    def start(self, callback: Callable[[InputEvent], None]) -> None:
        """Start listening for input events.

        Args:
            callback: Function called for each input event
        """
        if self._running:
            raise RuntimeError("Input hooks already running")

        self._callback = callback
        self._start_time = time.time()
        self._pressed_modifiers = set()
        self._running = True

        # Start mouse listener
        self._mouse_listener = mouse.Listener(
            on_click=self._on_click,
            on_scroll=self._on_scroll
        )
        self._mouse_listener.start()

        # Start keyboard listener
        self._keyboard_listener = keyboard.Listener(
            on_press=self._on_key_press,
            on_release=self._on_key_release
        )
        self._keyboard_listener.start()

    def stop(self) -> None:
        """Stop listening for input events."""
        self._running = False

        if self._mouse_listener:
            self._mouse_listener.stop()
            self._mouse_listener = None

        if self._keyboard_listener:
            self._keyboard_listener.stop()
            self._keyboard_listener = None

    def _get_timestamp(self) -> int:
        """Get milliseconds since session start."""
        return int((time.time() - self._start_time) * 1000)

    def _on_click(self, x: int, y: int, button: mouse.Button, pressed: bool) -> None:
        """Handle mouse click events."""
        if not self._running or not self._callback:
            return

        # Only capture click (pressed=True), not release
        if not pressed:
            return

        button_name = {
            mouse.Button.left: "left",
            mouse.Button.right: "right",
            mouse.Button.middle: "middle"
        }.get(button, str(button))

        event = InputEvent(
            event_type="click",
            timestamp=self._get_timestamp(),
            data={
                "x": int(x),
                "y": int(y),
                "button": button_name
            }
        )
        self._callback(event)

    def _on_scroll(self, x: int, y: int, dx: int, dy: int) -> None:
        """Handle mouse scroll events."""
        if not self._running or not self._callback:
            return

        event = InputEvent(
            event_type="scroll",
            timestamp=self._get_timestamp(),
            data={
                "x": int(x),
                "y": int(y),
                "dx": int(dx),
                "dy": int(dy)
            }
        )
        self._callback(event)

    def _key_to_string(self, key) -> str:
        """Convert pynput key to string representation."""
        if hasattr(key, 'char') and key.char is not None:
            return key.char
        elif hasattr(key, 'name'):
            return key.name
        else:
            return str(key)

    def _is_modifier(self, key) -> bool:
        """Check if key is a modifier."""
        modifier_keys = {
            keyboard.Key.cmd, keyboard.Key.cmd_l, keyboard.Key.cmd_r,
            keyboard.Key.ctrl, keyboard.Key.ctrl_l, keyboard.Key.ctrl_r,
            keyboard.Key.alt, keyboard.Key.alt_l, keyboard.Key.alt_r,
            keyboard.Key.shift, keyboard.Key.shift_l, keyboard.Key.shift_r
        }
        return key in modifier_keys

    def _get_modifier_name(self, key) -> Optional[str]:
        """Get normalized modifier name."""
        modifier_map = {
            keyboard.Key.cmd: "cmd",
            keyboard.Key.cmd_l: "cmd",
            keyboard.Key.cmd_r: "cmd",
            keyboard.Key.ctrl: "ctrl",
            keyboard.Key.ctrl_l: "ctrl",
            keyboard.Key.ctrl_r: "ctrl",
            keyboard.Key.alt: "alt",
            keyboard.Key.alt_l: "alt",
            keyboard.Key.alt_r: "alt",
            keyboard.Key.shift: "shift",
            keyboard.Key.shift_l: "shift",
            keyboard.Key.shift_r: "shift"
        }
        return modifier_map.get(key)

    def _on_key_press(self, key) -> None:
        """Handle key press events."""
        if not self._running or not self._callback:
            return

        # Track modifier state
        if self._is_modifier(key):
            modifier = self._get_modifier_name(key)
            if modifier:
                self._pressed_modifiers.add(modifier)
            return  # Don't emit events for modifier-only presses

        # Build key string with modifiers
        key_str = self._key_to_string(key)
        modifiers = sorted(list(self._pressed_modifiers))

        # Format as "cmd+shift+c" style if modifiers present
        if modifiers:
            full_key = "+".join(modifiers + [key_str])
        else:
            full_key = key_str

        event = InputEvent(
            event_type="keypress",
            timestamp=self._get_timestamp(),
            data={
                "key": full_key,
                "modifiers": modifiers
            }
        )
        self._callback(event)

    def _on_key_release(self, key) -> None:
        """Handle key release events."""
        if not self._running:
            return

        # Update modifier state
        if self._is_modifier(key):
            modifier = self._get_modifier_name(key)
            if modifier:
                self._pressed_modifiers.discard(modifier)

    @property
    def is_running(self) -> bool:
        """Check if hooks are currently running."""
        return self._running


# Module-level singleton
_hooks = InputHooks()


def start_hooks(callback: Callable[[InputEvent], None]) -> None:
    """Start listening for input events."""
    _hooks.start(callback)


def stop_hooks() -> None:
    """Stop listening for input events."""
    _hooks.stop()


def is_hooking() -> bool:
    """Check if hooks are running."""
    return _hooks.is_running
