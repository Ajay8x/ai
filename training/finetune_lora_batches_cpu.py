"""Resumable CPU LoRA training in small record batches."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict

BASE_DIR = Path(__file__).resolve().parents[1]
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from training.finetune_lora_cpu import (
    DEFAULT_DATASET,
    DEFAULT_OUTPUT,
    build_training_args,
    discover_target_modules,
    load_chat_records,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train CPU LoRA in resumable batches.")
    parser.add_argument("--model-path", required=True, help="Local HuggingFace model folder or model ID.")
    parser.add_argument("--dataset", default=str(DEFAULT_DATASET))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--batch-records", type=int, default=250)
    parser.add_argument("--batches-per-run", type=int, default=1)
    parser.add_argument("--epochs-per-batch", type=float, default=1.0)
    parser.add_argument("--gradient-accumulation-steps", type=int, default=8)
    parser.add_argument("--learning-rate", type=float, default=2e-4)
    parser.add_argument("--max-length", type=int, default=512)
    parser.add_argument("--lora-r", type=int, default=16)
    parser.add_argument("--lora-alpha", type=int, default=32)
    parser.add_argument("--lora-dropout", type=float, default=0.05)
    parser.add_argument("--target-modules", default="")
    parser.add_argument("--threads", type=int, default=max(1, (os.cpu_count() or 4) - 1))
    parser.add_argument("--allow-network", action="store_true")
    return parser.parse_args()


def _load_manifest(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def main() -> int:
    args = parse_args()
    if args.batch_records < 1 or args.batches_per_run < 1:
        raise SystemExit("--batch-records and --batches-per-run must be at least 1.")

    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    os.environ.setdefault("OMP_NUM_THREADS", str(args.threads))
    os.environ.setdefault("MKL_NUM_THREADS", str(args.threads))

    import torch
    from peft import LoraConfig, PeftModel, TaskType, get_peft_model
    from transformers import AutoModelForCausalLM, AutoTokenizer, DataCollatorForLanguageModeling, Trainer, TrainingArguments

    texts = load_chat_records(Path(args.dataset).expanduser())
    output_dir = Path(args.output_dir).expanduser()
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = output_dir / "batch_training_manifest.json"
    manifest = _load_manifest(manifest_path)
    start_index = min(int(manifest.get("completed_records", 0) or 0), len(texts))
    end_index = min(len(texts), start_index + args.batch_records * args.batches_per_run)

    if start_index >= len(texts):
        print(f"[AJAX] Training already complete: {len(texts)} records.")
        return 0

    torch.set_num_threads(args.threads)
    base_model = str(Path(args.model_path).expanduser())
    local_only = not args.allow_network
    tokenizer = AutoTokenizer.from_pretrained(base_model, local_files_only=local_only, use_fast=True)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    model = AutoModelForCausalLM.from_pretrained(
        base_model,
        local_files_only=local_only,
        dtype=torch.float32,
        low_cpu_mem_usage=True,
    )
    model.to("cpu")
    model.config.use_cache = False

    if (output_dir / "adapter_config.json").exists():
        model = PeftModel.from_pretrained(model, str(output_dir), is_trainable=True)
        target_modules = manifest.get("target_modules", [])
    else:
        target_modules = discover_target_modules(model, args.target_modules)
        model = get_peft_model(model, LoraConfig(
            task_type=TaskType.CAUSAL_LM,
            r=args.lora_r,
            lora_alpha=args.lora_alpha,
            lora_dropout=args.lora_dropout,
            target_modules=target_modules,
            bias="none",
        ))

    print(f"[AJAX] Batch range: {start_index + 1}-{end_index} of {len(texts)}")
    print(f"[AJAX] Batch size: {args.batch_records}; batches this run: {args.batches_per_run}")

    for batch_start in range(start_index, end_index, args.batch_records):
        batch_end = min(end_index, batch_start + args.batch_records)
        encoded = [tokenizer(text, truncation=True, max_length=args.max_length, padding=False) for text in texts[batch_start:batch_end]]

        class TokenizedDataset(torch.utils.data.Dataset):
            def __len__(self) -> int:
                return len(encoded)

            def __getitem__(self, index: int) -> Dict[str, Any]:
                item = dict(encoded[index])
                item["labels"] = list(item["input_ids"])
                return item

        train_args = argparse.Namespace(
            epochs=args.epochs_per_batch,
            batch_size=1,
            gradient_accumulation_steps=args.gradient_accumulation_steps,
            learning_rate=args.learning_rate,
        )
        trainer_args = build_training_args(TrainingArguments, train_args, output_dir)
        trainer_args.save_strategy = "no"
        trainer = Trainer(
            model=model,
            args=trainer_args,
            train_dataset=TokenizedDataset(),
            data_collator=DataCollatorForLanguageModeling(tokenizer=tokenizer, mlm=False),
        )
        trainer.train()
        trainer.save_model(str(output_dir))
        tokenizer.save_pretrained(str(output_dir))

        manifest = {
            "method": "LoRA",
            "device": "cpu",
            "base_model": base_model,
            "dataset": str(Path(args.dataset).expanduser()),
            "total_records": len(texts),
            "completed_records": batch_end,
            "batch_records": args.batch_records,
            "target_modules": target_modules,
            "status": "complete" if batch_end >= len(texts) else "paused_after_batch",
            "next_command": "Run train_lora_250.bat again to continue." if batch_end < len(texts) else "Merge the adapter with merge_lora_adapter.bat.",
        }
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        print(f"[AJAX] Saved progress: {batch_end}/{len(texts)} records")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
