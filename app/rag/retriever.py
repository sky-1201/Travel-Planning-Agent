"""攻略检索：查询 → embedding → ChromaDB 向量检索 → 相关片段。"""

from app.core.logging import get_logger
from app.rag.indexer import GuideIndexer, get_chroma_client
from app.services.embedding_service import get_embeddings

logger = get_logger("rag.retriever")


class GuideRetriever:
    """攻略检索器。"""

    COLLECTION = "guides"

    def __init__(self):
        self.embeddings = get_embeddings()
        self.client = get_chroma_client()
        self.collection = self.client.get_or_create_collection(name=self.COLLECTION)

    def search(self, query: str, top_k: int = 3) -> list[str]:
        """检索与 query 最相关的 top_k 个攻略片段。"""
        if self.collection.count() == 0:
            return []
        try:
            query_emb = self.embeddings.embed_query(query)
            results = self.collection.query(
                query_embeddings=[query_emb], n_results=top_k
            )
            docs = results.get("documents", [[]])
            return docs[0] if docs else []
        except Exception as e:
            logger.warning(f"检索失败: {e}")
            return []

    def search_for_attraction(self, attraction_name: str, city: str = "厦门") -> list[str]:
        """检索某景点相关攻略。"""
        query = f"{city} {attraction_name} 攻略 游玩 注意事项"
        return self.search(query, top_k=2)
