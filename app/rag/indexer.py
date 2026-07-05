"""攻略文档索引：切分 + embedding + ChromaDB 入库。

文档放 data/guides/（markdown/txt），index_guides.py 脚本调本模块入库。
"""

from urllib.parse import urlparse

import chromadb

from app.core.config import get_settings
from app.core.logging import get_logger
from app.services.embedding_service import get_embeddings

logger = get_logger("rag.indexer")


def get_chroma_client() -> chromadb.HttpClient:
    """获取 ChromaDB 客户端（连 chromadb 服务）。"""
    settings = get_settings()
    url = urlparse(settings.chroma_url)
    return chromadb.HttpClient(host=url.hostname, port=url.port)


class GuideIndexer:
    """攻略索引器：切分文档 → embedding → ChromaDB upsert。"""

    COLLECTION = "guides"

    def __init__(self):
        self.embeddings = get_embeddings()
        self.client = get_chroma_client()
        self.collection = self.client.get_or_create_collection(
            name=self.COLLECTION,
            metadata={"description": "旅游攻略文档"},
        )

    @staticmethod
    def split_text(text: str, chunk_size: int = 400, overlap: int = 50) -> list[str]:
        """简单切分：按固定大小 + 重叠。"""
        chunks = []
        start = 0
        while start < len(text):
            end = min(start + chunk_size, len(text))
            chunk = text[start:end].strip()
            if chunk:
                chunks.append(chunk)
            start += chunk_size - overlap
        return chunks

    def index(self, text: str, source: str = "wikivoyage") -> int:
        """索引一篇文档，返回切分数。"""
        chunks = self.split_text(text)
        if not chunks:
            return 0

        embeddings = [self.embeddings.embed_query(c) for c in chunks]
        ids = [f"{source}-{i}" for i in range(len(chunks))]
        metadatas = [{"source": source, "chunk": i} for i in range(len(chunks))]

        self.collection.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=chunks,
            metadatas=metadatas,
        )
        logger.info(f"索引 {source}：{len(chunks)} 个片段")
        return len(chunks)

    def count(self) -> int:
        """返回集合中文档数。"""
        return self.collection.count()
