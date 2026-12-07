"""
AJAX AI - Clipboard Suite Plugin (Jarvis-inspired)
Read, write, and clear system clipboard safely.
"""

from typing import List
import pyperclip
from plugins.base import BasePlugin
from tools.base import BaseTool, ToolResult
from core.permissions import PermissionLevel, ToolCategory


class ReadClipboardTool(BaseTool):
    name = "read_clipboard"
    description = "Read the current text contents from the system clipboard."
    category = ToolCategory.SYSTEM
    permission = PermissionLevel.SAFE
    parameters_schema = {"type": "object", "properties": {}}

    def execute(self, **kwargs) -> ToolResult:
        try:
            text = pyperclip.paste() or ""
            if not text.strip():
                return ToolResult(success=True, output="Clipboard is currently empty.")
            preview = text if len(text) <= 2000 else text[:2000] + "\n...(truncated)"
            return ToolResult(success=True, output=f"Clipboard contents:\n{preview}", metadata={"length": len(text)})
        except Exception as exc:
            return ToolResult(success=False, output=None, error=f"Could not read clipboard: {exc}")


class WriteClipboardTool(BaseTool):
    name = "write_clipboard"
    description = "Copy text into the system clipboard."
    category = ToolCategory.SYSTEM
    permission = PermissionLevel.SAFE
    parameters_schema = {
        "type": "object",
        "properties": {
            "text": {"type": "string", "description": "Text to copy to clipboard"}
        },
        "required": ["text"],
    }

    def execute(self, text: str, **kwargs) -> ToolResult:
        try:
            pyperclip.copy(str(text))
            return ToolResult(success=True, output=f"Copied {len(str(text))} character(s) to clipboard.")
        except Exception as exc:
            return ToolResult(success=False, output=None, error=f"Could not write clipboard: {exc}")


class ClearClipboardTool(BaseTool):
    name = "clear_clipboard"
    description = "Clear the system clipboard."
    category = ToolCategory.SYSTEM
    permission = PermissionLevel.SAFE
    parameters_schema = {"type": "object", "properties": {}}

    def execute(self, **kwargs) -> ToolResult:
        try:
            pyperclip.copy("")
            return ToolResult(success=True, output="Clipboard cleared successfully.")
        except Exception as exc:
            return ToolResult(success=False, output=None, error=f"Could not clear clipboard: {exc}")


class ClipboardPlugin(BasePlugin):
    def on_load(self) -> bool:
        return True

    def on_unload(self) -> bool:
        return True

    def get_tools(self) -> List[BaseTool]:
        return [ReadClipboardTool(), WriteClipboardTool(), ClearClipboardTool()]
