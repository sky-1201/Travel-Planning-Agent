"""M3 端到端测试：调 /api/v1/chat，看 SSE 流。

用法：python scripts/test_chat.py
"""
import asyncio
import json

import httpx

URL = "http://localhost:8000/api/v1/chat"


async def main():
    payload = {
        "message": "我想2026年8月1日到8月3日去厦门玩3天，2个大人，预算5000元，喜欢人文风景",
    }
    print(f"请求：{payload['message']}\n" + "=" * 40)

    async with httpx.AsyncClient(timeout=180) as client:
        async with client.stream("POST", URL, json=payload) as resp:
            event = None
            async for line in resp.aiter_lines():
                line = line.strip()
                if not line:
                    continue
                if line.startswith("event:"):
                    event = line[6:].strip()
                elif line.startswith("data:"):
                    data = line[5:].strip()
                    try:
                        obj = json.loads(data)
                    except json.JSONDecodeError:
                        obj = data
                    if event == "token":
                        content = obj.get("content", "") if isinstance(obj, dict) else str(obj)
                        print(content, end="", flush=True)
                    elif event == "progress":
                        print(f"\n[进度] {obj}", flush=True)
                    elif event == "itinerary":
                        days = obj.get("days", []) if isinstance(obj, dict) else []
                        print(f"\n[收到行程：{len(days)} 天]", flush=True)
                    elif event == "error":
                        print(f"\n[错误] {obj}", flush=True)
                    elif event == "done":
                        print("\n[完成]", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
