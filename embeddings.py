import json
import os
from pathlib import Path
from threading import Lock


QUERY_INSTRUCTION = "为这个句子生成表示以用于检索相关文章："


class BookEmbedding:
    def __init__(self, model_dir):
        self.model_dir = Path(model_dir).expanduser()
        self._model = None
        self._lock = Lock()

    def encode(self, texts):
        if not texts:
            return []
        with self._lock:
            if self._model is None:
                if not (self.model_dir / "config.json").is_file():
                    raise FileNotFoundError(f"找不到本地 BGE 模型目录：{self.model_dir}")
                os.environ.setdefault("HF_HUB_OFFLINE", "1")
                os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
                os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
                import torch
                from sentence_transformers import SentenceTransformer

                torch.set_num_threads(min(4, os.cpu_count() or 1))
                self._model = SentenceTransformer(
                    str(self.model_dir), device="cpu", local_files_only=True
                )
                if self._model.get_embedding_dimension() != 512:
                    raise ValueError("实验模型必须生成 512 维向量")
            vectors = self._model.encode(
                texts, normalize_embeddings=True, show_progress_bar=False
            )
        return [json.dumps(row.tolist(), separators=(",", ":"), allow_nan=False) for row in vectors]

    def query(self, text):
        return self.encode([QUERY_INSTRUCTION + text])[0]

    def books(self, records):
        return self.encode(
            [f"{book['title']}。{book['topics']}。{book['summary']}" for book in records]
        )
