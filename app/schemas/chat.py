"""Chat 接口请求/响应 schema。"""

from pydantic import BaseModel


class ChatRequest(BaseModel):
    session_id: str | None = None  # 可选，首次不传则用 user_id
    user_id: str = "00000000-0000-0000-0000-000000000001"
    message: str
    trip_id: str | None = None  # 关联已有行程（重排用）
