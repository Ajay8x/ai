"""
AJAX AI - Encrypted Backup Plugin (Jarvis-inspired)
Creates passphrase-locked AES-256 (Fernet + PBKDF2HMAC) backups of AJAX AI data files.
"""

import base64
import io
import os
import zipfile
from datetime import datetime
from typing import List
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from plugins.base import BasePlugin
from tools.base import BaseTool, ToolResult
from core.permissions import PermissionLevel, ToolCategory

BACKUP_DIR = os.path.join("data", "backups")
BACKUP_TARGETS = [
    os.path.join("data", "intents.json"),
    os.path.join("data", "intent_expansion.json"),
    os.path.join("data", "settings.json"),
    os.path.join("data", "quick_notes.txt"),
    os.path.join("data", "liked_answers.jsonl"),
    os.path.join("data", "qa_history.jsonl"),
]


def _derive_fernet_key(passphrase: str, salt: bytes) -> bytes:
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=200_000)
    return base64.urlsafe_b64encode(kdf.derive(passphrase.encode("utf-8")))


class ExportEncryptedBackupTool(BaseTool):
    name = "export_encrypted_backup"
    description = "Create a passphrase-locked AES-256 encrypted backup (.ajaxbak) of AJAX AI learned data & settings."
    category = ToolCategory.SYSTEM
    permission = PermissionLevel.SAFE
    parameters_schema = {
        "type": "object",
        "properties": {
            "passphrase": {"type": "string", "description": "Secret passphrase to encrypt the backup"}
        },
        "required": ["passphrase"],
    }

    def execute(self, passphrase: str, **kwargs) -> ToolResult:
        if not passphrase or len(passphrase) < 6:
            return ToolResult(success=False, output=None, error="Passphrase must be at least 6 characters.")
        try:
            buf = io.BytesIO()
            included: List[str] = []
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
                for rel in BACKUP_TARGETS:
                    if os.path.exists(rel):
                        zf.write(rel, arcname=rel)
                        included.append(rel)
            if not included:
                return ToolResult(success=False, output=None, error="No data files found to back up.")

            salt = os.urandom(16)
            key = _derive_fernet_key(passphrase, salt)
            token = Fernet(key).encrypt(buf.getvalue())

            os.makedirs(BACKUP_DIR, exist_ok=True)
            fname = f"ajax_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.ajaxbak"
            out_path = os.path.abspath(os.path.join(BACKUP_DIR, fname))
            with open(out_path, "wb") as f:
                f.write(b"AJAXBAK1" + salt + token)

            return ToolResult(
                success=True,
                output=f"Encrypted backup created ({len(included)} files): {out_path}",
                metadata={"path": out_path, "files": included},
            )
        except Exception as exc:
            return ToolResult(success=False, output=None, error=f"Encrypted backup failed: {exc}")


class ListEncryptedBackupsTool(BaseTool):
    name = "list_backups"
    description = "List available encrypted AJAX AI backup files."
    category = ToolCategory.SYSTEM
    permission = PermissionLevel.SAFE
    parameters_schema = {"type": "object", "properties": {}}

    def execute(self, **kwargs) -> ToolResult:
        if not os.path.exists(BACKUP_DIR):
            return ToolResult(success=True, output="No backups created yet.")
        files = sorted(f for f in os.listdir(BACKUP_DIR) if f.endswith(".ajaxbak"))
        if not files:
            return ToolResult(success=True, output="No backups created yet.")
        return ToolResult(success=True, output="\n".join(f"- {f}" for f in files))


class EncryptedBackupPlugin(BasePlugin):
    def on_load(self) -> bool:
        return True

    def on_unload(self) -> bool:
        return True

    def get_tools(self) -> List[BaseTool]:
        return [ExportEncryptedBackupTool(), ListEncryptedBackupsTool()]
