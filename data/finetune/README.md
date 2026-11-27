# CPU LoRA fine-tuning data

Put one JSON object per line in `chat_dataset.jsonl`.

Supported field pairs:

```json
{"prompt":"Explain GraphRAG in Hindi.","response":"GraphRAG documents ko graph aur retrieval ke saath answer context me laata hai."}
{"instruction":"Write a short Python greeting.","output":"print('Hello Ajay')"}
```

Use the dataset only for behavior, style, formatting, or task patterns. For changing facts and uploaded documents, use AJAX RAG instead of fine-tuning.
