"""
AJAX AI - Advanced Tools Plugin
Provides ZIP archive creation/inspection and SHA-256 duplicate file detection.
"""

import hashlib
import os
import tempfile
import zipfile
from datetime import datetime
from typing import List, Optional
from plugins.base import BasePlugin
from tools.base import BaseTool, ToolResult
from core.permissions import PermissionLevel, ToolCategory

OUT_DIR = (
    os.path.join(tempfile.gettempdir(), "ajax_generated_docs")
    if os.environ.get("VERCEL")
    else os.path.join("data", "generated_docs")
)


class CreateZipArchiveTool(BaseTool):
    name = "create_zip_archive"
    description = "Create a downloadable .zip archive from one or more file/folder paths."
    category = ToolCategory.CUSTOM
    permission = PermissionLevel.SAFE
    parameters_schema = {
        "type": "object",
        "properties": {
            "paths": {"type": "array", "items": {"type": "string"}, "description": "Files or folders to compress"},
            "output_filename": {"type": "string", "description": "Optional .zip filename"},
        },
        "required": ["paths"],
    }

    def execute(self, paths: List[str], output_filename: Optional[str] = None, **kwargs) -> ToolResult:
        try:
            if not paths:
                return ToolResult(success=False, output=None, error="Provide at least one file or folder path.")
            os.makedirs(OUT_DIR, exist_ok=True)
            stem = os.path.basename(output_filename or f"Archive_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
            if not stem.lower().endswith(".zip"):
                stem += ".zip"
            out_path = os.path.abspath(os.path.join(OUT_DIR, stem))

            added = 0
            with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
                for p in paths:
                    if os.path.isfile(p):
                        zf.write(p, arcname=os.path.basename(p))
                        added += 1
                    elif os.path.isdir(p):
                        base = os.path.dirname(os.path.abspath(p))
                        for root, _, files in os.walk(p):
                            for fn in files:
                                full = os.path.join(root, fn)
                                zf.write(full, arcname=os.path.relpath(full, base))
                                added += 1
            if added == 0:
                if os.path.exists(out_path):
                    os.remove(out_path)
                return ToolResult(success=False, output=None, error="No valid files found to archive.")

            download_url = f"/api/generated-docs/{stem}"
            return ToolResult(
                success=True,
                output=f"Created ZIP archive ({added} file(s)): [⬇ Download {stem}]({download_url})",
                metadata={"path": out_path, "filename": stem, "download_url": download_url, "files_added": added},
            )
        except Exception as exc:
            return ToolResult(success=False, output=None, error=f"Failed creating ZIP: {exc}")


class ListZipArchiveTool(BaseTool):
    name = "list_zip_archive"
    description = "Inspect and list files inside a .zip archive."
    category = ToolCategory.CUSTOM
    permission = PermissionLevel.SAFE
    parameters_schema = {
        "type": "object",
        "properties": {"zip_path": {"type": "string", "description": "Path to .zip file"}},
        "required": ["zip_path"],
    }

    def execute(self, zip_path: str, **kwargs) -> ToolResult:
        try:
            target = zip_path if os.path.isfile(zip_path) else os.path.join(OUT_DIR, os.path.basename(zip_path))
            if not os.path.isfile(target):
                return ToolResult(success=False, output=None, error=f"ZIP file not found: {zip_path}")
            with zipfile.ZipFile(target, "r") as zf:
                infos = zf.infolist()
            lines = [f"- `{i.filename}` ({i.file_size} bytes)" for i in infos[:50]]
            return ToolResult(
                success=True,
                output=f"ZIP `{os.path.basename(target)}` contains {len(infos)} entries:\n" + "\n".join(lines),
                metadata={"count": len(infos)},
            )
        except Exception as exc:
            return ToolResult(success=False, output=None, error=f"Failed reading ZIP: {exc}")


class FindDuplicateFilesTool(BaseTool):
    name = "find_duplicate_files"
    description = "Scan a directory and identify exact duplicate files using SHA-256 hashes (read-only, never deletes)."
    category = ToolCategory.CUSTOM
    permission = PermissionLevel.SAFE
    parameters_schema = {
        "type": "object",
        "properties": {
            "directory": {"type": "string", "description": "Directory path to scan"},
            "max_files": {"type": "integer", "description": "Max files to scan (default 500)"},
        },
        "required": ["directory"],
    }

    def execute(self, directory: str, max_files: int = 500, **kwargs) -> ToolResult:
        try:
            if not os.path.isdir(directory):
                return ToolResult(success=False, output=None, error=f"Directory not found: {directory}")
            size_map = {}
            scanned = 0
            for root, _, files in os.walk(directory):
                for fn in files:
                    if scanned >= max_files:
                        break
                    full = os.path.join(root, fn)
                    try:
                        sz = os.path.getsize(full)
                        size_map.setdefault(sz, []).append(full)
                        scanned += 1
                    except Exception:
                        pass

            dups = []
            for sz, paths in size_map.items():
                if len(paths) < 2 or sz == 0:
                    continue
                hashes = {}
                for p in paths:
                    try:
                        h = hashlib.sha256()
                        with open(p, "rb") as f:
                            for chunk in iter(lambda: f.read(65536), b""):
                                h.update(chunk)
                        digest = h.hexdigest()
                        hashes.setdefault(digest, []).append(p)
                    except Exception:
                        pass
                for group in hashes.values():
                    if len(group) > 1:
                        dups.append((sz, group))

            if not dups:
                return ToolResult(success=True, output=f"Scanned {scanned} files in `{directory}`: no duplicates found.", metadata={"duplicates": []})
            lines = [f"- ({sz} bytes): " + ", ".join(f"`{p}`" for p in grp) for sz, grp in dups[:20]]
            return ToolResult(
                success=True,
                output=f"Found {len(dups)} duplicate group(s) across {scanned} files:\n" + "\n".join(lines),
                metadata={"duplicate_groups": len(dups)},
            )
        except Exception as exc:
            return ToolResult(success=False, output=None, error=f"Duplicate scan failed: {exc}")


class AdvancedToolsPlugin(BasePlugin):
    def on_load(self) -> bool:
        return True

    def on_unload(self) -> bool:
        return True

    def get_tools(self) -> List[BaseTool]:
        return [CreateZipArchiveTool(), ListZipArchiveTool(), FindDuplicateFilesTool()]
