# agent/knowledge.py
from pathlib import Path

import numpy as np
from fastembed import TextEmbedding

DEFAULT_MODEL = "BAAI/bge-small-en-v1.5"


def load_chunks(kb_dir: Path) -> list[dict]:
    chunks = []
    for path in sorted(Path(kb_dir).glob("*.md")):
        for block in path.read_text(encoding="utf-8").split("\n\n"):
            block = block.strip()
            if not block.startswith("## "):
                continue
            title, _, body = block.partition("\n")
            chunks.append({"title": title[3:].strip(), "text": body.strip()})
    return chunks


class KnowledgeBase:
    def __init__(self, kb_dir: Path, model_name: str = DEFAULT_MODEL):
        self.model = TextEmbedding(model_name=model_name)
        self.chunks = load_chunks(kb_dir)
        texts = [f"{c['title']}. {c['text']}" for c in self.chunks]
        vecs = np.array(list(self.model.embed(texts)))
        self.vecs = vecs / np.linalg.norm(vecs, axis=1, keepdims=True)

    def search(self, query: str, top_k: int = 2) -> list[dict]:
        qv = np.array(list(self.model.embed([query])))[0]
        qv = qv / np.linalg.norm(qv)
        scores = self.vecs @ qv
        order = np.argsort(scores)[::-1][:top_k]
        return [
            {
                "title": self.chunks[i]["title"],
                "text": self.chunks[i]["text"],
                "score": float(scores[i]),
            }
            for i in order
        ]