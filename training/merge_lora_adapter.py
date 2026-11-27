"""Merge a CPU-trained LoRA adapter into its HuggingFace base model."""

from __future__ import annotations

import argparse
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Merge a LoRA adapter into a local HuggingFace model.")
    parser.add_argument("--base-model", required=True, help="Base HuggingFace model folder or model ID.")
    parser.add_argument("--adapter-dir", required=True, help="Directory produced by finetune_lora_cpu.py.")
    parser.add_argument("--output-dir", required=True, help="Directory for the merged HuggingFace model.")
    parser.add_argument("--allow-network", action="store_true", help="Allow downloading missing base files.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    base_model = str(Path(args.base_model).expanduser())
    adapter_dir = Path(args.adapter_dir).expanduser()
    output_dir = Path(args.output_dir).expanduser()
    adapter_config = adapter_dir / "adapter_config.json"
    if not adapter_config.is_file():
        raise SystemExit(
            "LoRA adapter is not ready: missing "
            f"{adapter_config}. Run train_lora_250.bat first and complete at least one batch."
        )
    output_dir.mkdir(parents=True, exist_ok=True)
    local_only = not args.allow_network

    model = AutoModelForCausalLM.from_pretrained(
        base_model,
        local_files_only=local_only,
        dtype="auto",
        low_cpu_mem_usage=True,
    )
    model = PeftModel.from_pretrained(model, str(adapter_dir), is_trainable=False)
    merged = model.merge_and_unload()
    merged.save_pretrained(str(output_dir), safe_serialization=True, max_shard_size="2GB")

    tokenizer = AutoTokenizer.from_pretrained(base_model, local_files_only=local_only, use_fast=True)
    tokenizer.save_pretrained(str(output_dir))
    print(f"[SUCCESS] Merged HuggingFace model saved to: {output_dir}")
    print("Next: convert this merged folder with llama.cpp's convert_hf_to_gguf.py, then quantize if desired.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
