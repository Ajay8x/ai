"""
AJAX AI - Knowledge Vector Store & RAG Pipeline
Fast local document indexing and semantic retrieval.
"""

import os
import re
import math
import time
import hashlib
from typing import List, Dict, Any, Tuple, Optional
from ai.rag.loader import doc_loader
from database.db import is_mongo_active, get_mongo_db, SYSTEM_SCOPE
from core.logger import ajax_logger
from config.config_loader import config

def tokenize(text: str) -> List[str]:
    return re.findall(r'\w+', text.lower())


_PII_PATTERNS = [
    re.compile(r'\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b', re.IGNORECASE),
    re.compile(r'(?<!\d)(?:\+?\d[\d ()-]{8,}\d)(?!\d)'),
    re.compile(r'\b(?:\d[ -]*?){12,16}\b'),
]


def redact_confidential_info(text: str) -> str:
    """Mask phone numbers, emails, and ID/card numbers for non-owner document access."""
    cleaned = str(text or "")
    for pattern in _PII_PATTERNS:
        cleaned = pattern.sub("[CONFIDENTIAL_REDACTED]", cleaned)
    return cleaned


class EmbeddingProvider:
    """Optional multilingual embeddings with a dependency-free fallback.

    If sentence-transformers is installed and explicitly selected, the configured
    multilingual model is used. Otherwise a normalized character/word n-gram
    vector keeps spelling variants and Hinglish retrieval useful without adding a
    heavyweight dependency to Vercel builds.
    """

    DIMENSION = 384

    def __init__(self):
        self.provider = str(getattr(config, "rag_embedding_provider", "auto") or "auto").lower()
        self.model_name = str(getattr(config, "rag_embedding_model", "paraphrase-multilingual-MiniLM-L12-v2"))
        self._model = None
        self._model_checked = False
        self._cache: Dict[str, List[float]] = {}

    def _load_model(self):
        if self._model_checked:
            return self._model
        self._model_checked = True
        # "auto" deliberately stays dependency-free so a serverless cold start
        # never downloads a multi-hundred-MB model unexpectedly.
        if self.provider not in {"sentence_transformers", "sentence-transformers"}:
            return None
        try:
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(self.model_name)
            ajax_logger.info(f"RAG multilingual embedding model loaded: {self.model_name}")
        except Exception as e:
            if self.provider != "auto":
                ajax_logger.warning(f"RAG embedding model unavailable; using local fallback: {e}")
        return self._model

    def _embed_gemini(self, normalized: str) -> Optional[List[float]]:
        api_key = (getattr(config.llm, "gemini_api_key", "") or os.getenv("GEMINI_API_KEY", "")).strip()
        if not api_key or self.provider not in {"auto", "gemini"}:
            return None
        try:
            import requests
            resp = requests.post(
                "https://generativelanguage.googleapis.com/v1beta/models/gemini-embedding-001:embedContent",
                headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
                json={
                    "model": "models/gemini-embedding-001",
                    "content": {"parts": [{"text": normalized[:4000]}]},
                    "outputDimensionality": self.DIMENSION,
                },
                timeout=8,
            )
            if resp.status_code != 200:
                return None
            values = resp.json().get("embedding", {}).get("values")
            if not values or len(values) != self.DIMENSION:
                return None
            norm = math.sqrt(sum(v * v for v in values)) or 1.0
            return [float(v) / norm for v in values]
        except Exception:
            return None

    def embed(self, text: str, use_remote: bool = True) -> List[float]:
        normalized = " ".join(str(text or "").lower().split())
        if not normalized:
            return [0.0] * self.DIMENSION
        if normalized in self._cache:
            return self._cache[normalized]

        if use_remote:
            gemini_vec = self._embed_gemini(normalized)
            if gemini_vec is not None:
                if len(self._cache) >= 500:
                    self._cache.clear()
                self._cache[normalized] = gemini_vec
                return gemini_vec

        model = self._load_model()
        if model is not None:
            try:
                vector = model.encode(normalized, normalize_embeddings=True).tolist()
                vec = [float(value) for value in vector]
                self._cache[normalized] = vec
                return vec
            except Exception as e:
                ajax_logger.warning(f"RAG embedding inference fallback: {e}")

        vector = [0.0] * self.DIMENSION
        features = tokenize(normalized)
        compact = re.sub(r"\s+", " ", normalized)
        features.extend(compact[index:index + 3] for index in range(max(0, len(compact) - 2)))
        for feature in features:
            digest = hashlib.blake2b(str(feature).encode("utf-8"), digest_size=8).digest()
            bucket = int.from_bytes(digest, "big") % self.DIMENSION
            vector[bucket] += 1.0
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        vec = [value / norm for value in vector]
        if len(self._cache) >= 500:
            self._cache.clear()
        self._cache[normalized] = vec
        return vec

    @staticmethod
    def cosine(left: List[float], right: List[float]) -> float:
        if not left or not right or len(left) != len(right):
            return 0.0
        return sum(a * b for a, b in zip(left, right))

class RAGStore:
    def __init__(self):
        self.documents: List[Dict[str, Any]] = []
        self._initialized = False
        self.embedding_provider = EmbeddingProvider()

    @staticmethod
    def _source_key(source: Any) -> str:
        source_text = str(source or "")
        if not source_text or source_text == "mongodb_cloud":
            return source_text
        return os.path.normcase(os.path.abspath(source_text))

    def _remove_source_from_memory(self, source: str, user_id: str = SYSTEM_SCOPE) -> int:
        source_key = self._source_key(source)
        before = len(self.documents)
        self.documents = [
            doc for doc in self.documents
            if not (self._source_key(doc.get("source")) == source_key and doc.get("user_id", SYSTEM_SCOPE) == user_id)
        ]
        return before - len(self.documents)

    def _remove_source_from_mongo(self, source: str, user_id: str = SYSTEM_SCOPE):
        if not is_mongo_active():
            return
        try:
            get_mongo_db().rag_documents.delete_many({"source": source, "user_id": user_id})
        except Exception as e:
            ajax_logger.warning(f"Failed removing old RAG chunks from MongoDB: {e}")

    def _ensure_initialized(self):
        if self._initialized:
            return
        self._initialized = True
        
        # 1. Load documents from MongoDB Atlas if active
        if is_mongo_active():
            try:
                db = get_mongo_db()
                mongo_docs = list(db.rag_documents.find({}, {"_id": 0}))
                for doc in mongo_docs:
                    chunk = doc.get("chunk", "")
                    self.documents.append({
                        "id": doc.get("id"),
                        "source": doc.get("source", "mongodb_cloud"),
                        "title": doc.get("title", "Cloud Document"),
                        "file_name": doc.get("file_name", os.path.basename(doc.get("source", ""))),
                        "chunk": chunk,
                        "chunk_index": doc.get("chunk_index", 0),
                        "total_chunks": doc.get("total_chunks", 1),
                        "uploaded_at": doc.get("uploaded_at", 0.0),
                        "cloud_public_id": doc.get("cloud_public_id"),
                        "cloud_resource_type": doc.get("cloud_resource_type"),
                        "cloud_url": doc.get("cloud_url"),
                        "tokens": set(tokenize(chunk)),
                        "embedding": doc.get("embedding") or self.embedding_provider.embed(chunk, use_remote=False),
                        "user_id": doc.get("user_id", SYSTEM_SCOPE)
                    })
                if mongo_docs:
                    ajax_logger.info(f"Loaded {len(mongo_docs)} RAG document chunks from MongoDB Atlas.")
            except Exception as e:
                ajax_logger.warning(f"Failed loading RAG docs from MongoDB: {e}")

        # 2. Automatically index shared local knowledge and docs on startup.
        # User uploads are indexed explicitly by the authenticated upload
        # controller; treating data/uploads as SYSTEM_SCOPE would expose a
        # private upload to every user and also duplicate the fresh index.
        base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        local_dirs = [
            os.path.join(base_dir, "data", "knowledge"),
            os.path.join(base_dir, "data", "docs")
        ]

        files_indexed = 0
        for local_dir in local_dirs:
            if os.path.exists(local_dir):
                    files_indexed += self.index_directory(local_dir, user_id=SYSTEM_SCOPE)
            
        if files_indexed > 0 or len(self.documents) > 0:
            ajax_logger.info(f"RAG Knowledge Store initialized: {len(self.documents)} total chunks ready for instant retrieval.")

    def index_directory(self, dir_path: str, user_id: str = SYSTEM_SCOPE) -> int:
        if not os.path.exists(dir_path):
            return 0
        count = 0
        for root, dirs, files in os.walk(dir_path):
            for file in files:
                file_path = os.path.join(root, file)
                if self.index_file(file_path, user_id=user_id, use_remote=False):
                    count += 1
        return count

    def index_file(
        self,
        file_path: str,
        user_id: str = SYSTEM_SCOPE,
        display_name: Optional[str] = None,
        use_remote: bool = True,
        extra_meta: Optional[Dict[str, Any]] = None,
    ) -> bool:
        self._ensure_initialized()
        source = os.path.abspath(os.path.normpath(file_path))
        content = doc_loader.load_file(source)
        if not content:
            return False

        # Re-indexing is idempotent: replace old chunks for this source first.
        self._remove_source_from_memory(source, user_id=user_id)
        self._remove_source_from_mongo(source, user_id=user_id)

        chunks = doc_loader.chunk_text(content)
        clean_name = os.path.basename(display_name) if display_name else os.path.basename(source)
        title = os.path.splitext(clean_name)[0].replace("wiki_", "").replace("_", " ").title()
        uploaded_at = time.time()
        total_chunks = len(chunks)
        mongo_records = []
        for chunk_index, chunk in enumerate(chunks):
            chunk_id = hashlib.sha256(
                f"{source}:{chunk_index}:{chunk}".encode("utf-8")
            ).hexdigest()[:20]
            document = {
                "id": chunk_id,
                "user_id": user_id,
                "source": source,
                "file_name": clean_name,
                "title": title,
                "chunk": chunk,
                "chunk_index": chunk_index,
                "total_chunks": total_chunks,
                "uploaded_at": uploaded_at,
                "tokens": set(tokenize(chunk)),
                "embedding": self.embedding_provider.embed(chunk, use_remote=use_remote)
            }
            if extra_meta:
                for mk, mv in extra_meta.items():
                    if mv is not None:
                        document[mk] = mv
            self.documents.append(document)
            mongo_records.append({k: v for k, v in document.items() if k != "tokens"})

        # Save to MongoDB Atlas if active
        if is_mongo_active() and mongo_records:
            try:
                db = get_mongo_db()
                db.rag_documents.insert_many(mongo_records)
            except Exception as e:
                ajax_logger.warning(f"Failed saving RAG chunks to MongoDB: {e}")

        return True

    def index_text(
        self,
        content: str,
        source_key: str,
        display_name: str,
        user_id: str = SYSTEM_SCOPE,
        extra_meta: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """Index pre-extracted text (e.g. from Gemini Vision OCR) under a user's RAG scope."""
        self._ensure_initialized()
        if not content or not str(content).strip():
            return False
        source = os.path.abspath(os.path.normpath(source_key))
        self._remove_source_from_memory(source, user_id=user_id)
        self._remove_source_from_mongo(source, user_id=user_id)

        chunks = doc_loader.chunk_text(str(content))
        clean_name = os.path.basename(display_name)
        title = os.path.splitext(clean_name)[0].replace("wiki_", "").replace("_", " ").title()
        uploaded_at = time.time()
        total_chunks = len(chunks)
        mongo_records = []
        for chunk_index, chunk in enumerate(chunks):
            chunk_id = hashlib.sha256(f"{source}:{chunk_index}:{chunk}".encode("utf-8")).hexdigest()[:20]
            document = {
                "id": chunk_id,
                "user_id": user_id,
                "source": source,
                "file_name": clean_name,
                "title": title,
                "chunk": chunk,
                "chunk_index": chunk_index,
                "total_chunks": total_chunks,
                "uploaded_at": uploaded_at,
                "tokens": set(tokenize(chunk)),
                "embedding": self.embedding_provider.embed(chunk),
            }
            if extra_meta:
                for mk, mv in extra_meta.items():
                    if mv is not None:
                        document[mk] = mv
            self.documents.append(document)
            mongo_records.append({k: v for k, v in document.items() if k != "tokens"})

        if is_mongo_active() and mongo_records:
            try:
                db = get_mongo_db()
                db.rag_documents.insert_many(mongo_records)
            except Exception as e:
                ajax_logger.warning(f"Failed saving RAG chunks to MongoDB: {e}")
        return True

    def list_user_documents(self, user_id: Optional[str] = None, include_all: bool = False) -> List[Dict[str, Any]]:
        """List documents for a user, or all user-uploaded documents when include_all=True (admin only)."""
        self._ensure_initialized()
        if not include_all and (not user_id or user_id == SYSTEM_SCOPE):
            return []
        grouped: Dict[Tuple[str, str], Dict[str, Any]] = {}
        for doc in self.documents:
            doc_uid = doc.get("user_id", SYSTEM_SCOPE)
            if include_all:
                if doc_uid == SYSTEM_SCOPE:
                    continue
            elif doc_uid != user_id:
                continue
            src = doc.get("source") or doc.get("file_name") or ""
            key = (str(doc_uid), self._source_key(src))
            if key not in grouped:
                grouped[key] = {
                    "user_id": doc_uid,
                    "source": src,
                    "file_name": doc.get("file_name") or os.path.basename(src),
                    "chunks": 0,
                    "uploaded_at": float(doc.get("uploaded_at") or 0.0),
                    "cloud_url": doc.get("cloud_url"),
                }
            grouped[key]["chunks"] += 1
        return sorted(grouped.values(), key=lambda x: x["uploaded_at"], reverse=True)

    def _match_source_docs(self, source: str, user_id: str) -> Tuple[List[Dict[str, Any]], str, set]:
        """Find all in-memory chunks belonging to a document source for a given user."""
        target_key = self._source_key(source)
        matched_docs = [
            doc for doc in self.documents
            if doc.get("user_id", SYSTEM_SCOPE) == user_id
            and (
                doc.get("source") == source
                or self._source_key(doc.get("source")) == target_key
                or doc.get("file_name") == source
            )
        ]
        matched_sources = {doc.get("source") for doc in matched_docs if doc.get("source")}
        return matched_docs, target_key, matched_sources

    @staticmethod
    def _extract_cloud_targets(docs: List[Dict[str, Any]]) -> List[Tuple[str, str]]:
        """Extract unique (public_id, resource_type) pairs from matched chunks."""
        return list({
            (doc.get("cloud_public_id"), doc.get("cloud_resource_type") or "raw")
            for doc in docs
            if doc.get("cloud_public_id")
        })

    def get_cloud_targets_and_clear(
        self,
        source: str,
        user_id: str = SYSTEM_SCOPE,
        clear_meta: bool = True,
    ) -> Tuple[int, List[Tuple[str, str]]]:
        """Return Cloudinary targets for a document and optionally clear cloud metadata while keeping RAG chunks."""
        self._ensure_initialized()
        if not source:
            return 0, []
        matched_docs, _, matched_sources = self._match_source_docs(source, user_id)
        cloud_targets = self._extract_cloud_targets(matched_docs)
        if clear_meta and matched_docs:
            for doc in matched_docs:
                doc.pop("cloud_public_id", None)
                doc.pop("cloud_resource_type", None)
                doc.pop("cloud_url", None)
            if is_mongo_active():
                try:
                    mongo_targets = list({s for s in matched_sources if s} | {source})
                    get_mongo_db().rag_documents.update_many(
                        {
                            "user_id": user_id,
                            "$or": [
                                {"source": {"$in": mongo_targets}},
                                {"file_name": source},
                            ],
                        },
                        {"$unset": {"cloud_public_id": "", "cloud_resource_type": "", "cloud_url": ""}},
                    )
                except Exception as e:
                    ajax_logger.warning(f"Failed clearing Cloudinary metadata in MongoDB: {e}")
        return len(matched_docs), cloud_targets

    def remove_source_with_meta(self, source: str, user_id: str = SYSTEM_SCOPE) -> Tuple[int, List[Tuple[str, str]]]:
        """Remove all indexed chunks belonging to one document source for the owning user and return Cloudinary targets."""
        self._ensure_initialized()
        if not source:
            return 0, []
        matched_docs, target_key, matched_sources = self._match_source_docs(source, user_id)
        cloud_targets = self._extract_cloud_targets(matched_docs)
        before = len(self.documents)
        self.documents = [
            doc for doc in self.documents
            if not (
                doc.get("user_id", SYSTEM_SCOPE) == user_id
                and (
                    doc.get("source") in matched_sources
                    or doc.get("source") == source
                    or self._source_key(doc.get("source")) == target_key
                    or doc.get("file_name") == source
                )
            )
        ]
        removed = before - len(self.documents)
        if is_mongo_active():
            try:
                mongo_targets = list({s for s in matched_sources if s} | {source})
                get_mongo_db().rag_documents.delete_many({
                    "user_id": user_id,
                    "$or": [
                        {"source": {"$in": mongo_targets}},
                        {"file_name": source},
                    ],
                })
            except Exception as e:
                ajax_logger.warning(f"Failed removing RAG chunks from MongoDB: {e}")
        return removed, cloud_targets

    def remove_source(self, source: str, user_id: str = SYSTEM_SCOPE) -> int:
        """Remove all indexed chunks belonging to one document source for the owning user."""
        removed, _ = self.remove_source_with_meta(source, user_id=user_id)
        return removed

    def get_stats(self) -> Dict[str, Any]:
        """Return lightweight retrieval/index statistics for diagnostics."""
        self._ensure_initialized()
        sources = {self._source_key(doc.get("source")) for doc in self.documents}
        return {
            "chunks": len(self.documents),
            "sources": len(sources),
            "source_names": sorted({doc.get("file_name", "") for doc in self.documents if doc.get("file_name")})
        }

    def query(self, search_text: str, top_k: int = 3, user_id: str = SYSTEM_SCOPE, active_source: Optional[str] = None) -> List[Dict[str, Any]]:
        if active_source == "__none__":
            return []
        self._ensure_initialized()
        # Exclude common query stop words for cleaner matching
        stopwords = {"tell", "me", "about", "what", "is", "who", "was", "explain", "the", "a", "an", "of", "in", "and", "kya", "hai", "batao", "ke", "bare", "mein", "aur", "ko"}
        raw_tokens = tokenize(search_text)
        query_tokens = [t for t in raw_tokens if t not in stopwords] or raw_tokens
        
        if not query_tokens or not self.documents:
            return []

        # Document frequency for IDF
        visible_documents = [
            document for document in self.documents
            if document.get("user_id", SYSTEM_SCOPE) in {SYSTEM_SCOPE, user_id}
        ]
        # If user explicitly selected an active document in Chat, filter to that user-owned document
        if active_source and active_source != "__all__" and user_id != SYSTEM_SCOPE:
            selected_docs = [
                d for d in visible_documents
                if d.get("user_id") == user_id
                and (self._source_key(d.get("source")) == self._source_key(active_source) or d.get("file_name") == active_source)
            ]
            if selected_docs:
                visible_documents = selected_docs
        total_docs = len(visible_documents)
        doc_freq: Dict[str, int] = {}
        for t in set(query_tokens):
            doc_freq[t] = sum(1 for d in visible_documents if t in d["tokens"])

        query_lower = search_text.lower().strip()
        is_generic_doc_query = any(
            term in query_lower
            for term in (
                "pdf", "document", "doc", "file", "resume", "cv", "upload",
                "summarize", "summary", "isme", "is pdf", "this file", "read this",
                "kya likha", "kya hai", "details", "information", "all info",
                "email", "mail", "phone", "number", "mobile", "contact", "address",
                "name", "skills", "experience", "education"
            )
        )

        # Identify the user's most recently uploaded document so newly uploaded PDFs
        # naturally win over older uploads when asking about "this pdf" / "resume".
        latest_user_source = None
        if user_id != SYSTEM_SCOPE:
            user_docs = [d for d in visible_documents if d.get("user_id") == user_id]
            if user_docs:
                latest_doc = max(
                    enumerate(user_docs),
                    key=lambda pair: (float(pair[1].get("uploaded_at") or 0.0), pair[0])
                )[1]
                latest_user_source = self._source_key(latest_doc.get("source"))

        scored_docs: List[Tuple[float, Dict[str, Any]]] = []
        query_embedding = self.embedding_provider.embed(search_text)
        for doc in visible_documents:
            score = 0.0
            doc_tokens = doc["tokens"]
            title_tokens = set(tokenize(doc.get("title", "")))

            for t in query_tokens:
                if t in doc_tokens:
                    df = doc_freq.get(t, 1)
                    idf = math.log((total_docs + 1) / (df + 0.5)) + 1.0
                    score += idf
                if t in title_tokens:
                    score += 2.0  # Significant boost for exact title/topic match

            if len(query_tokens) > 1 and query_lower in doc.get("chunk", "").lower():
                score += 3.0

            semantic_score = self.embedding_provider.cosine(query_embedding, doc.get("embedding") or [])
            score += max(0.0, semantic_score) * 4.0

            is_user_owned = user_id != SYSTEM_SCOPE and doc.get("user_id") == user_id
            is_latest_upload = latest_user_source is not None and self._source_key(doc.get("source")) == latest_user_source

            if score > 0 or (is_generic_doc_query and is_latest_upload):
                # Normalize by chunk length
                length_norm = math.sqrt(len(doc_tokens) or 1)
                final_score = score / length_norm
                if is_user_owned:
                    final_score += 0.35
                if is_latest_upload:
                    final_score += 1.5 if is_generic_doc_query else 0.65
                scored_docs.append((final_score, doc))

        scored_docs.sort(key=lambda x: x[0], reverse=True)

        # If the user is asking about their latest uploaded document (or a generic doc query),
        # keep only chunks from that document so unrelated older PDFs (e.g. Apex.pdf) don't leak in.
        if is_generic_doc_query and latest_user_source is not None:
            latest_only = [(s, d) for s, d in scored_docs if self._source_key(d.get("source")) == latest_user_source]
            if latest_only:
                scored_docs = latest_only

        # Deduplicate identical chunk texts (e.g. when the same PDF was uploaded multiple times)
        deduped_docs: List[Tuple[float, Dict[str, Any]]] = []
        seen_chunks = set()
        for s, d in scored_docs:
            chunk_sig = " ".join(str(d.get("chunk", "")).split()).lower()
            if chunk_sig and chunk_sig in seen_chunks:
                continue
            seen_chunks.add(chunk_sig)
            deduped_docs.append((s, d))

        results = []
        for rank, (score, doc) in enumerate(deduped_docs[:top_k], 1):
            result = {k: v for k, v in doc.items() if k not in {"tokens", "embedding"}}
            is_owner = bool(user_id != SYSTEM_SCOPE and doc.get("user_id") == user_id)
            if not is_owner:
                result["chunk"] = redact_confidential_info(result.get("chunk", ""))
            source_name = result.get("file_name") or os.path.basename(result.get("source", ""))
            chunk_index = int(result.get("chunk_index", 0)) + 1
            total_chunks = int(result.get("total_chunks", 1))
            result["is_owner"] = is_owner
            result["score"] = round(score, 4)
            result["rank"] = rank
            result["citation"] = f"{result.get('title', 'Document')} - {source_name}, chunk {chunk_index}/{total_chunks}"
            results.append(result)
        return results


rag_store = RAGStore()
