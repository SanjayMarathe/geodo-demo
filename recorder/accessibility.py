"""macOS accessibility module for getting focused app and window information."""

from typing import Optional
from dataclasses import dataclass

# Import macOS-specific frameworks
try:
    from AppKit import NSWorkspace
    from Quartz import (
        CGWindowListCopyWindowInfo,
        kCGWindowListOptionOnScreenOnly,
        kCGNullWindowID,
        kCGWindowOwnerName,
        kCGWindowName,
        kCGWindowLayer,
        kCGWindowOwnerPID
    )
    MACOS_AVAILABLE = True
except ImportError:
    MACOS_AVAILABLE = False


@dataclass
class FocusedAppInfo:
    """Information about the currently focused application."""
    app_name: str
    window_title: Optional[str]
    bundle_id: Optional[str]
    pid: Optional[int]


def get_focused_app() -> FocusedAppInfo:
    """Get information about the currently focused application.

    Returns:
        FocusedAppInfo with app name, window title, bundle ID, and PID

    Note:
        Requires Accessibility permissions on macOS.
        If not available, returns placeholder data.
    """
    if not MACOS_AVAILABLE:
        return FocusedAppInfo(
            app_name="Unknown",
            window_title=None,
            bundle_id=None,
            pid=None
        )

    try:
        # Get the frontmost application
        workspace = NSWorkspace.sharedWorkspace()
        active_app = workspace.frontmostApplication()

        if not active_app:
            return FocusedAppInfo(
                app_name="Unknown",
                window_title=None,
                bundle_id=None,
                pid=None
            )

        app_name = active_app.localizedName() or "Unknown"
        bundle_id = active_app.bundleIdentifier()
        pid = active_app.processIdentifier()

        # Get window title from window list
        window_title = _get_window_title(pid)

        return FocusedAppInfo(
            app_name=app_name,
            window_title=window_title,
            bundle_id=bundle_id,
            pid=pid
        )

    except Exception as e:
        print(f"Error getting focused app: {e}")
        return FocusedAppInfo(
            app_name="Unknown",
            window_title=None,
            bundle_id=None,
            pid=None
        )


def _get_window_title(pid: int) -> Optional[str]:
    """Get the title of the frontmost window for a given PID.

    Args:
        pid: Process ID of the application

    Returns:
        Window title or None if not found
    """
    if not MACOS_AVAILABLE:
        return None

    try:
        # Get all on-screen windows
        window_list = CGWindowListCopyWindowInfo(
            kCGWindowListOptionOnScreenOnly,
            kCGNullWindowID
        )

        if not window_list:
            return None

        # Find windows belonging to this PID
        for window in window_list:
            window_pid = window.get(kCGWindowOwnerPID)
            window_layer = window.get(kCGWindowLayer, 0)

            # Match PID and only consider normal windows (layer 0)
            if window_pid == pid and window_layer == 0:
                title = window.get(kCGWindowName)
                if title:
                    return str(title)

        return None

    except Exception as e:
        print(f"Error getting window title: {e}")
        return None


def check_accessibility_permission() -> bool:
    """Check if the app has accessibility permissions.

    Returns:
        True if accessibility permissions are granted
    """
    if not MACOS_AVAILABLE:
        return False

    try:
        from ApplicationServices import AXIsProcessTrusted
        return AXIsProcessTrusted()
    except ImportError:
        # If we can't check, assume it's granted
        return True
    except Exception:
        return False


def request_accessibility_permission() -> None:
    """Request accessibility permissions from the user.

    Note:
        This will open System Preferences to the Accessibility pane.
    """
    if not MACOS_AVAILABLE:
        return

    try:
        from ApplicationServices import AXIsProcessTrustedWithOptions
        from CoreFoundation import kCFBooleanTrue

        # This will prompt the user if not already trusted
        options = {
            "AXTrustedCheckOptionPrompt": kCFBooleanTrue
        }
        AXIsProcessTrustedWithOptions(options)
    except Exception as e:
        print(f"Error requesting accessibility permission: {e}")
