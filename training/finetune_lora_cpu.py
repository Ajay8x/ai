"""CPU LoRA fine-tuning for an instruction/chat model.

This script trains only a LoRA adapter. The base model stays unchanged, which
makes CPU training much more practical than full-weight fine-tuning. The base
model must be available in HuggingFace/Transformers format while training; the
finished adapter can later be merged and exported to GGUF for AJAX runtime use.

Dataset format: JSONL records with any of these common field pairs:
  {"prompt": "...", "response": "..."}
  {"instruction": "...", "output": "..."}
  {"question": "...", "answer": "..."}
"""

from __future__ import annotations

import argparse
import json
import os
import random
from pathlib import Path
from typing import Any, Dict, Iterable, List


BASE_DIR = Path(__file__).resolve().parents[1]
DEFAULT_DATASET = BASE_DIR / "data" / "finetune" / "chat_dataset.jsonl"
DEFAULT_OUTPUT = BASE_DIR / "models" / "adapters" / "ajax_chat_core_lora"


def _record_to_text(record: Dict[str, Any]) -> str:
    prompt = (
        record.get("prompt")
        or record.get("instruction")
        or record.get("question")
        or record.get("input")
    )
    response = record.get("response") or record.get("output") or record.get("answer")
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("Each record needs prompt, instruction, question, or input text.")
    if not isinstance(response, str) or not response.strip():
        raise ValueError("Each record needs response, output, or answer text.")
    return f"### Instruction:\n{prompt.strip()}\n\n### Response:\n{response.strip()}"


def load_chat_records(dataset_path: Path) -> List[str]:
    if not dataset_path.exists():
        raise FileNotFoundError(f"Fine-tuning dataset not found: {dataset_path}")

    texts: List[str] = []
    with dataset_path.open("r", encoding="utf-8") as handle:
        for line_number, raw_line in enumerate(handle, 1):
            if not raw_line.strip():
                continue
            try:
                record = json.loads(raw_line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSONL at line {line_number}: {exc}") from exc
            if not isinstance(record, dict):
                raise ValueError(f"Line {line_number} must contain a JSON object.")
            texts.append(_record_to_text(record))

    if not texts:
        raise ValueError("Fine-tuning dataset is empty.")
    return texts


def discover_target_modules(model: Any, requested: str) -> List[str]:
    if requested.strip():
        return [item.strip() for item in requested.split(",") if item.strip()]

    preferred = ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]
    available = {
        name.rsplit(".", 1)[-1]
        for name, module in model.named_modules()
        if module.__class__.__name__ == "Linear"
    }
    targets = [name for name in preferred if name in available]
    if not targets:
        raise RuntimeError(
            "Could not auto-detect transformer projection layers. "
            "Pass --target-modules explicitly, for example q_proj,k_proj,v_proj,o_proj."
        )
    return targets


def build_training_args(training_args_cls: Any, args: argparse.Namespace, output_dir: Path) -> Any:
    common = {
        "output_dir": str(output_dir),
        "num_train_epochs": args.epochs,
        "per_device_train_batch_size": args.batch_size,
        "gradient_accumulation_steps": args.gradient_accumulation_steps,
        "learning_rate": args.learning_rate,
        "logging_steps": 1,
        "save_strategy": "epoch",
        "save_total_limit": 2,
        "report_to": [],
        "remove_unused_columns": False,
        "dataloader_num_workers": 0,
        "fp16": False,
        "bf16": False,
        "no_cuda": True,
    }
    # Transformers 4.57+ prefers use_cpu; retain the fallback for older
    # versions so the training helper remains portable.
    common.pop("no_cuda", None)
    common["use_cpu"] = True
    try:
        return training_args_cls(**common)
    except TypeError:
        common.pop("use_cpu", None)
        common["no_cuda"] = True
        return training_args_cls(**common)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fine-tune a local chat model with CPU LoRA.")
    parser.add_argument("--model-path", required=True, help="Local HuggingFace model folder or model ID.")
    parser.add_argument("--dataset", default=str(DEFAULT_DATASET), help="JSONL instruction/response dataset.")
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT), help="Where the LoRA adapter is saved.")
    parser.add_argument("--epochs", type=float, default=1.0)
    parser.add_argument("--batch-size", type=int, default=1)
    parser.add_argument("--gradient-accumulation-steps", type=int, default=8)
    parser.add_argument("--learning-rate", type=float, default=2e-4)
    parser.add_argument("--max-length", type=int, default=512)
    parser.add_argument("--lora-r", type=int, default=16)
    parser.add_argument("--lora-alpha", type=int, default=32)
    parser.add_argument("--lora-dropout", type=float, default=0.05)
    parser.add_argument("--target-modules", default="", help="Comma-separated projection names; auto-detected by default.")
    parser.add_argument("--threads", type=int, default=max(1, (os.cpu_count() or 4) - 1))
    parser.add_argument("--allow-network", action="store_true", help="Allow Transformers to download a model from Hugging Face.")
    parser.add_argument("--seed", type=int, default=42)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    os.environ.setdefault("OMP_NUM_THREADS", str(args.threads))
    os.environ.setdefault("MKL_NUM_THREADS", str(args.threads))
    random.seed(args.seed)

    import torch
    from peft import LoraConfig, TaskType, get_peft_model
    from transformers import (
        AutoModelForCausalLM,
        AutoTokenizer,
        DataCollatorForLanguageModeling,
        Trainer,
        TrainingArguments,
    )

    torch.set_num_threads(args.threads)
    model_path = str(Path(args.model_path).expanduser())
    local_only = not args.allow_network
    texts = load_chat_records(Path(args.dataset).expanduser())
    output_dir = Path(args.output_dir).expanduser()
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"[AJAX] CPU LoRA fine-tuning: {len(texts)} records")
    print(f"[AJAX] Base model: {model_path}")
    print(f"[AJAX] Adapter output: {output_dir}")
    print(f"[AJAX] CPU threads: {args.threads}")

    tokenizer = AutoTokenizer.from_pretrained(model_path, local_files_only=local_only, use_fast=True)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    model = AutoModelForCausalLM.from_pretrained(
        model_path,
        local_files_only=local_only,
        dtype=torch.float32,
        low_cpu_mem_usage=True,
    )
    model.to("cpu")
    model.config.use_cache = False

    target_modules = discover_target_modules(model, args.target_modules)
    peft_config = LoraConfig(
        task_type=TaskType.CAUSAL_LM,
        r=args.lora_r,
        lora_alpha=args.lora_alpha,
        lora_dropout=args.lora_dropout,
        target_modules=target_modules,
        bias="none",
    )
    model = get_peft_model(model, peft_config)
    model.print_trainable_parameters()

    encoded_records = [
        tokenizer(text, truncation=True, max_length=args.max_length, padding=False)
        for text in texts
    ]

    class TokenizedDataset(torch.utils.data.Dataset):
        def __len__(self) -> int:
            return len(encoded_records)

        def __getitem__(self, index: int) -> Dict[str, Any]:
            item = dict(encoded_records[index])
            item["labels"] = list(item["input_ids"])
            return item

    data_collator = DataCollatorForLanguageModeling(tokenizer=tokenizer, mlm=False)
    train_args = build_training_args(TrainingArguments, args, output_dir)
    trainer = Trainer(
        model=model,
        args=train_args,
        train_dataset=TokenizedDataset(),
        data_collator=data_collator,
    )
    trainer.train()
    trainer.save_model(str(output_dir))
    tokenizer.save_pretrained(str(output_dir))

    manifest = {
        "method": "LoRA",
        "device": "cpu",
        "base_model": model_path,
        "dataset": str(Path(args.dataset).expanduser()),
        "records": len(texts),
        "epochs": args.epochs,
        "max_length": args.max_length,
        "lora_r": args.lora_r,
        "lora_alpha": args.lora_alpha,
        "target_modules": target_modules,
        "next_step": "Merge this adapter with the base HuggingFace model, then export the merged model to GGUF.",
    }
    (output_dir / "training_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"[SUCCESS] LoRA adapter saved to: {output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
