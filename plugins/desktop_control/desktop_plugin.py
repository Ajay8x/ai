"""
AJAX AI - Desktop & Window Control Plugin (Jarvis-inspired)
Windows enumeration, window focus, media keys, volume, and screenshot tools.
"""

import os
from typing import List, Tuple
from plugins.base import BasePlugin
from tools.base import BaseTool, ToolResult
from core.permissions import PermissionLevel, ToolCategory
from tools.system_tools import VolumeControlTool, TakeScreenshotTool


def _enum_visible_windows() -> List[Tuple[int, str]]:
    if os.name != "nt":
        return []
    import ctypes
    user32 = ctypes.windll.user32
    windows: List[Tuple[int, str]] = []
    EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int))

    def foreach_window(hwnd, _lparam):
        if user32.IsWindowVisible(hwnd):
            length = user32.GetWindowTextLengthW(hwnd)
            if length > 0:
                buf = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buf, length + 1)
                title = buf.value.strip()
                if title:
                    windows.append((ctypes.cast(hwnd, ctypes.c_void_p).value or 0, title))
        return True

    user32.EnumWindows(EnumWindowsProc(foreach_window), 0)
    return windows


class ListWindowsTool(BaseTool):
    name = "list_windows"
    description = "List currently open visible desktop windows."
    category = ToolCategory.SYSTEM
    permission = PermissionLevel.SAFE
    parameters_schema = {"type": "object", "properties": {}}

    def execute(self, **kwargs) -> ToolResult:
        try:
            wins = _enum_visible_windows()
            if not wins:
                return ToolResult(success=True, output="No visible desktop windows found.")
            lines = [f"- {title}" for _, title in wins[:30]]
            return ToolResult(success=True, output="\n".join(lines), metadata={"count": len(wins)})
        except Exception as exc:
            return ToolResult(success=False, output=None, error=f"Window listing failed: {exc}")


class FocusWindowTool(BaseTool):
    name = "focus_window"
    description = "Bring an open desktop window matching a title substring to the foreground."
    category = ToolCategory.SYSTEM
    permission = PermissionLevel.SAFE
    parameters_schema = {
        "type": "object",
        "properties": {
            "title_query": {"type": "string", "description": "Window title or app name to focus"}
        },
        "required": ["title_query"],
    }

    def execute(self, title_query: str, **kwargs) -> ToolResult:
        if os.name != "nt":
            return ToolResult(success=False, output=None, error="Window focus is supported on Windows only.")
        try:
            import ctypes
            q = (title_query or "").strip().lower()
            for hwnd, title in _enum_visible_windows():
                if q in title.lower():
                    user32 = ctypes.windll.user32
                    user32.ShowWindow(hwnd, 9)  # SW_RESTORE
                    user32.SetForegroundWindow(hwnd)
                    return ToolResult(success=True, output=f"Focused window: {title}")
            return ToolResult(success=False, output=None, error=f"No open window matching '{title_query}'.")
        except Exception as exc:
            return ToolResult(success=False, output=None, error=f"Could not focus window: {exc}")


class MediaControlTool(BaseTool):
    name = "media_control"
    description = "Control system media playback: play_pause, next, previous, stop."
    category = ToolCategory.SYSTEM
    permission = PermissionLevel.SAFE
    parameters_schema = {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": ["play_pause", "next", "previous", "stop"]}
        },
        "required": ["action"],
    }

    def execute(self, action: str, **kwargs) -> ToolResult:
        key_map = {
            "play_pause": "playpause",
            "next": "nexttrack",
            "previous": "prevtrack",
            "stop": "stop",
        }
        key = key_map.get((action or "").strip().lower())
        if not key:
            return ToolResult(success=False, output=None, error=f"Unsupported media action: {action}")
        try:
            import pyautogui
            pyautogui.press(key)
            return ToolResult(success=True, output=f"Executed media action: {action}")
        except Exception as exc:
            return ToolResult(success=False, output=None, error=f"Media control failed: {exc}")


class DesktopControlPlugin(BasePlugin):
    def on_load(self) -> bool:
        return True

    def on_unload(self) -> bool:
        return True

    def get_tools(self) -> List[BaseTool]:
        return [
            ListWindowsTool(),
            FocusWindowTool(),
            MediaControlTool(),
            VolumeControlTool(),
            TakeScreenshotTool(),
        ]
