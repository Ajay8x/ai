# AJAX AI – AI Agent & Plugin Guide

## Execution Pipeline
1. **Intent Classification:** 102-class ONNX model (`ai/neural/intent_classifier.py`) + `data/intent_variants.json` (English + Hindi + Hinglish).
2. **Fast-Path Direct Tools:** High-confidence (`>= 0.85`) intents execute registered tools immediately.
3. **Autonomous Multi-Step Tool Loop (`process_query_stream`):** Up to 3 tool-calling rounds (`tool_start` / `tool_result` SSE events) before final synthesis.
4. **Permission Guard:** Tools marked `PermissionLevel.CONFIRM_REQUIRED` (`delete_file`, `restore_encrypted_backup`) require user confirmation.

## Installed Plugins (`plugins/`)
`BriefingCalendar`, `ScientificCalculator`, `ClipboardSuite`, `DeepResearch`, `DesktopControl`, `DocumentCreator` (`create_document`, `merge_pdfs`, `split_pdf`, `watermark_pdf`), `EncryptedBackup`, `ProductivitySuite`, `SandboxPython`, `ScreenOCR`, `WeatherIntelligence`, `AdvancedTools` (`create_zip_archive`, `list_zip_archive`, `find_duplicate_files`).
