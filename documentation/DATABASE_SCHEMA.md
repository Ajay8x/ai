# AJAX AI – Database Schema

AJAX AI supports **MongoDB Atlas** (cloud primary when `MONGODB_URI` is configured) with automatic **SQLite** (`data/ajax_ai.db`) fallback.

## Core Collections / Tables
- `users`: User accounts, roles (`admin` / `user`), password hashes, demo flags (`is_demo`, `expires_at`)
- `conversations`: Chat sessions (`id`, `user_id`, `title`, `is_pinned`, `is_archived`, `created_at`, `updated_at`)
- `messages`: Chat messages (`id`, `user_id`, `conversation_id`, `role`, `content`, `modality`, `tokens`, `created_at`)
- `memories`: Long-term user facts & recall entries
- `rag_documents`: Indexed document chunks & 384-dim embeddings
- `generated_docs` (MongoDB Vercel cache): `filename`, `content_b64`, `created_at`
- `training_examples` / `qa_history`: Continuous intent learning records
