"""
AJAX AI - Windows Screen OCR Plugin (Jarvis-inspired)
Captures current desktop screen and reads visible text locally via Windows WinRT OCR.
"""

import os
import subprocess
import tempfile
from typing import List
from plugins.base import BasePlugin
from tools.base import BaseTool, ToolResult
from core.permissions import PermissionLevel, ToolCategory

PS_OCR_SCRIPT = r"""
param([string]$ImgPath)
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType=WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType=WindowsRuntime]
$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Await($WinRtTask, $ResultType) {
    $netTask = $asTaskGeneric.MakeGenericMethod($ResultType).Invoke($null, @($WinRtTask))
    $netTask.Wait(-1) | Out-Null
    return $netTask.Result
}
$file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($ImgPath)) ([Windows.Storage.StorageFile])
$stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
$decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
$bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
$result = Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
Write-Output $result.Text
"""


class ReadScreenOCRTool(BaseTool):
    name = "read_screen_ocr"
    description = "Capture the current screen and extract visible text locally using Windows OCR."
    category = ToolCategory.SYSTEM
    permission = PermissionLevel.SAFE
    parameters_schema = {"type": "object", "properties": {}}

    def execute(self, **kwargs) -> ToolResult:
        if os.name != "nt":
            return ToolResult(success=False, output=None, error="Windows OCR is only supported on Windows.")
        tmp_img = None
        tmp_ps1 = None
        try:
            from PIL import ImageGrab
            try:
                img = ImageGrab.grab()
            except Exception:
                import pyautogui
                img = pyautogui.screenshot()
            with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
                tmp_img = tf.name
            img.save(tmp_img, "PNG")

            with tempfile.NamedTemporaryFile(suffix=".ps1", delete=False, mode="w", encoding="utf-8") as psf:
                tmp_ps1 = psf.name
                psf.write(PS_OCR_SCRIPT)

            proc = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", tmp_ps1, "-ImgPath", tmp_img],
                capture_output=True,
                text=True,
                timeout=15,
            )
            if proc.returncode != 0:
                return ToolResult(success=False, output=None, error=(proc.stderr or "Windows OCR failed").strip())
            text = (proc.stdout or "").strip()
            if not text:
                return ToolResult(success=True, output="No readable text detected on screen.")
            return ToolResult(success=True, output=text[:3000])
        except Exception as exc:
            return ToolResult(success=False, output=None, error=f"Screen OCR failed: {exc}")
        finally:
            for p in (tmp_img, tmp_ps1):
                if p and os.path.exists(p):
                    try:
                        os.remove(p)
                    except OSError:
                        pass


class ScreenOCRPlugin(BasePlugin):
    def on_load(self) -> bool:
        return True

    def on_unload(self) -> bool:
        return True

    def get_tools(self) -> List[BaseTool]:
        return [ReadScreenOCRTool()]
