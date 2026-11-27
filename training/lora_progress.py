"""Show progress for resumable 250-record LoRA training."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="Show CPU LoRA batch progress.")
    parser.add_argument("--output-dir", default="models/adapters/ajax_chat_core_lora")
    parser.add_argument("--batch-records", type=int, default=250)
    args = parser.parse_args()

    output_dir = Path(args.output_dir).expanduser()
    manifest_path = output_dir / "batch_training_manifest.json"
    if not manifest_path.exists():
        print("STATUS: No completed batch saved yet.")
        print("Run train_lora_250.bat; progress appears after the first 250 records finish.")
        return 0

    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    completed = int(data.get("completed_records", 0) or 0)
    total = int(data.get("total_records", 0) or 0)
    batch_records = int(data.get("batch_records", args.batch_records) or args.batch_records)
    batches = (completed + batch_records - 1) // batch_records if completed else 0
    total_batches = (total + batch_records - 1) // batch_records if total else 0
    print(f"STATUS: {data.get('status', 'unknown')}")
    print(f"BATCHES COMPLETED: {batches}/{total_batches}")
    print(f"RECORDS COMPLETED: {completed}/{total}")
    print(f"NEXT RECORD RANGE: {completed + 1}-{min(total, completed + batch_records)}")
    print(f"ADAPTER FOLDER: {output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
