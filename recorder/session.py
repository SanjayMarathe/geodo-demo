"""Session storage module for managing recording sessions."""

import json
import uuid
import time
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, field, asdict

from .capture import ScreenshotEvent
from .input_hooks import InputEvent
from .accessibility import get_focused_app


# Base directory for all sessions
SESSIONS_DIR = Path(__file__).parent.parent / "sessions"


@dataclass
class SessionEvent:
    """A single event in the session timeline."""
    type: str  # "screenshot", "click", "keypress", "scroll"
    timestamp: int  # milliseconds since session start
    data: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Session:
    """A recorded session containing events and metadata."""
    session_id: str
    created_at: str  # ISO timestamp
    name: Optional[str] = None
    duration_ms: int = 0
    events: List[SessionEvent] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert session to dictionary for JSON serialization."""
        return {
            "session_id": self.session_id,
            "created_at": self.created_at,
            "name": self.name,
            "duration_ms": self.duration_ms,
            "events": [
                {"type": e.type, "timestamp": e.timestamp, **e.data}
                for e in self.events
            ]
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Session":
        """Create session from dictionary."""
        events = []
        for e in data.get("events", []):
            event_type = e.pop("type")
            timestamp = e.pop("timestamp")
            events.append(SessionEvent(type=event_type, timestamp=timestamp, data=e))

        return cls(
            session_id=data["session_id"],
            created_at=data["created_at"],
            name=data.get("name"),
            duration_ms=data.get("duration_ms", 0),
            events=events
        )


class SessionManager:
    """Manages recording sessions."""

    def __init__(self, base_dir: Optional[Path] = None):
        self.base_dir = base_dir or SESSIONS_DIR
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self._current_session: Optional[Session] = None
        self._session_dir: Optional[Path] = None
        self._start_time: float = 0

    def create_session(self, name: Optional[str] = None) -> Session:
        """Create a new recording session.

        Args:
            name: Optional name for the session

        Returns:
            The newly created Session
        """
        session_id = str(uuid.uuid4())
        created_at = datetime.utcnow().isoformat() + "Z"

        self._current_session = Session(
            session_id=session_id,
            created_at=created_at,
            name=name
        )

        # Create session directory
        self._session_dir = self.base_dir / session_id
        self._session_dir.mkdir(parents=True, exist_ok=True)

        self._start_time = time.time()

        return self._current_session

    def add_screenshot_event(self, event: ScreenshotEvent) -> None:
        """Add a screenshot event to the current session."""
        if not self._current_session:
            return

        session_event = SessionEvent(
            type="screenshot",
            timestamp=event.timestamp,
            data={
                "path": event.path,
                "width": event.width,
                "height": event.height
            }
        )
        self._current_session.events.append(session_event)

    def add_input_event(self, event: InputEvent) -> None:
        """Add an input event to the current session with app context."""
        if not self._current_session:
            return

        # Get current focused app info
        app_info = get_focused_app()

        # Merge input event data with app context
        data = {
            **event.data,
            "app_name": app_info.app_name,
            "window_title": app_info.window_title
        }

        session_event = SessionEvent(
            type=event.event_type,
            timestamp=event.timestamp,
            data=data
        )
        self._current_session.events.append(session_event)

    def end_session(self) -> Optional[Session]:
        """End the current session and save it.

        Returns:
            The completed Session or None if no session active
        """
        if not self._current_session:
            return None

        # Calculate duration
        self._current_session.duration_ms = int((time.time() - self._start_time) * 1000)

        # Sort events by timestamp
        self._current_session.events.sort(key=lambda e: e.timestamp)

        # Save to JSON
        self._save_session(self._current_session)

        session = self._current_session
        self._current_session = None
        self._session_dir = None

        return session

    def _save_session(self, session: Session) -> None:
        """Save session to JSON file."""
        session_dir = self.base_dir / session.session_id
        session_file = session_dir / "session.json"

        with open(session_file, "w") as f:
            json.dump(session.to_dict(), f, indent=2)

    def load_session(self, session_id: str) -> Optional[Session]:
        """Load a session by ID.

        Args:
            session_id: UUID of the session

        Returns:
            Session or None if not found
        """
        session_file = self.base_dir / session_id / "session.json"

        if not session_file.exists():
            return None

        with open(session_file, "r") as f:
            data = json.load(f)

        return Session.from_dict(data)

    def list_sessions(self) -> List[Dict[str, Any]]:
        """List all available sessions.

        Returns:
            List of session metadata dicts
        """
        sessions = []

        for session_dir in self.base_dir.iterdir():
            if not session_dir.is_dir():
                continue

            session_file = session_dir / "session.json"
            if not session_file.exists():
                continue

            try:
                with open(session_file, "r") as f:
                    data = json.load(f)

                sessions.append({
                    "session_id": data["session_id"],
                    "created_at": data["created_at"],
                    "name": data.get("name"),
                    "duration_ms": data.get("duration_ms", 0),
                    "event_count": len(data.get("events", []))
                })
            except Exception:
                continue

        # Sort by created_at descending
        sessions.sort(key=lambda s: s["created_at"], reverse=True)

        return sessions

    def delete_session(self, session_id: str) -> bool:
        """Delete a session by ID.

        Args:
            session_id: UUID of the session

        Returns:
            True if deleted, False if not found
        """
        import shutil

        session_dir = self.base_dir / session_id

        if not session_dir.exists():
            return False

        shutil.rmtree(session_dir)
        return True

    @property
    def current_session(self) -> Optional[Session]:
        """Get the current recording session."""
        return self._current_session

    @property
    def session_dir(self) -> Optional[Path]:
        """Get the current session directory."""
        return self._session_dir

    @property
    def is_recording(self) -> bool:
        """Check if a session is currently being recorded."""
        return self._current_session is not None


# Module-level singleton
_manager = SessionManager()


def create_session(name: Optional[str] = None) -> Session:
    """Create a new recording session."""
    return _manager.create_session(name)


def add_screenshot_event(event: ScreenshotEvent) -> None:
    """Add a screenshot event."""
    _manager.add_screenshot_event(event)


def add_input_event(event: InputEvent) -> None:
    """Add an input event."""
    _manager.add_input_event(event)


def end_session() -> Optional[Session]:
    """End the current session."""
    return _manager.end_session()


def load_session(session_id: str) -> Optional[Session]:
    """Load a session by ID."""
    return _manager.load_session(session_id)


def list_sessions() -> List[Dict[str, Any]]:
    """List all sessions."""
    return _manager.list_sessions()


def delete_session(session_id: str) -> bool:
    """Delete a session."""
    return _manager.delete_session(session_id)


def get_session_dir() -> Optional[Path]:
    """Get current session directory."""
    return _manager.session_dir


def is_recording() -> bool:
    """Check if recording is active."""
    return _manager.is_recording
