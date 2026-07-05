"""通义千问 Embedding 服务（OpenAI 兼容模式）。

用 langchain-openai 的 OpenAIEmbeddings，模型 text-embedding-v3。
"""

from langchain_openai import OpenAIEmbeddings

from app.core.config import get_settings


def get_embeddings() -> OpenAIEmbeddings:
    """获取 Embedding 实例。"""
    settings = get_settings()
    return OpenAIEmbeddings(
        model=settings.embedding_model,
        api_key=settings.llm_api_key,
        base_url=settings.llm_base_url,
        check_embedding_ctx_length=False,  # 通义千问不支持 tokenized input，直接发文本
    )
