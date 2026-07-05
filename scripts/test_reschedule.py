"""M4 重排测试：调 POST /trips/{id}/reschedule，验证新版本 + 鼓浪屿被移除。

用法：python scripts/test_reschedule.py
"""
import asyncio

import httpx

BASE = "http://localhost:8000/api/v1"
USER_ID = "00000000-0000-0000-0000-000000000001"


async def main():
    async with httpx.AsyncClient(timeout=180) as client:
        # 1. 查 trip_id
        resp = await client.get(f"{BASE}/trips", params={"user_id": USER_ID})
        trips = resp.json()["items"]
        if not trips:
            print("无行程，先跑 test_chat 创建一个")
            return
        trip_id = trips[0]["id"]
        print(f"trip_id={trip_id}")

        # 2. 重排前：查当前 itinerary 的景点
        resp = await client.get(f"{BASE}/trips/{trip_id}")
        old_itin = resp.json()["active_itinerary"]
        old_scheduled = [
            s["attraction_id"]
            for d in old_itin["days"]
            for s in d["segments"]
            if s["type"] == "attraction"
        ]
        print(f"重排前景点: {old_scheduled}")
        print(f"重排前 version: {old_itin['version']}")

        # 3. 触发重排：鼓浪屿 XM-001 不可用
        event = {
            "event_type": "attraction_closed",
            "payload": {"reason": "鼓浪屿临时关闭"},
            "unavailable_attractions": ["XM-001"],
            "outdoor_forbidden_dates": [],
        }
        print(f"\n触发重排：XM-001 鼓浪屿不可用...")
        resp = await client.post(f"{BASE}/trips/{trip_id}/reschedule", json=event)
        data = resp.json()
        if data.get("status") != "ok":
            print(f"重排无解: {data}")
            return
        new_itin = data["itinerary"]
        new_scheduled = [
            s["attraction_id"]
            for d in new_itin["days"]
            for s in d["segments"]
            if s["type"] == "attraction"
        ]
        print(f"重排后景点: {new_scheduled}")
        print(f"重排后 version: {new_itin['version']}")
        print(f"鼓浪屿 XM-001 是否被移除: {'XM-001' not in new_scheduled}")

        # 4. 查版本历史
        resp = await client.get(f"{BASE}/trips/{trip_id}/itineraries")
        versions = resp.json()["items"]
        print(f"\n版本历史（{len(versions)} 个）:")
        for v in versions:
            print(f"  v{v['version']} active={v['is_active']} cost={v['total_cost_cents']}分 可行性={v['feasibility_score']}")


if __name__ == "__main__":
    asyncio.run(main())
