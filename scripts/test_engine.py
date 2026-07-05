"""M2 引擎真实数据验证：用厦门 12 景点跑一次规划，打印行程。

不依赖 DB，直接读种子 JSON。距离矩阵简化为全 30 分钟（M3 接高德真实矩阵）。
用法：python scripts/test_engine.py
"""
import asyncio
import json
import sys
from datetime import date, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.logging import get_logger, setup_logging  # noqa: E402
from app.engine import PlanningEngine, PlanningRequest, Preferences, Travelers  # noqa: E402
from app.engine.models import Attraction, OpenHour, SpecialDate  # noqa: E402

SEED = Path(__file__).resolve().parent.parent / "data" / "seed" / "xiamen_attractions.json"


def _time(s: str | None) -> time | None:
    if not s:
        return None
    return time(int(s[:2]), int(s[3:5]))


def _date(s: str):
    return date(int(s[:4]), int(s[5:7]), int(s[8:10]))


def load_attractions() -> list[Attraction]:
    data = json.loads(SEED.read_text(encoding="utf-8"))
    result = []
    for item in data:
        open_hours = [
            OpenHour(
                day_of_week=oh["day_of_week"],
                open_time=_time(oh["open_time"]),
                close_time=_time(oh["close_time"]),
                is_closed=oh["is_closed"],
            )
            for oh in item["open_hours"]
        ]
        special = [
            SpecialDate(
                date=_date(sd["date"]),
                is_closed=sd["is_closed"],
                open_time=_time(sd.get("open_time")),
                close_time=_time(sd.get("close_time")),
                note=sd.get("note"),
            )
            for sd in item.get("special_dates", [])
        ]
        result.append(Attraction(
            id=item["code"],
            name=item["name"],
            city=item["city"],
            district=item["district"],
            address=item.get("address"),
            longitude=item["longitude"],
            latitude=item["latitude"],
            category=item["category"],
            indoor_outdoor=item["indoor_outdoor"],
            ticket_price_cents=item["ticket_price_cents"],
            reservation_required=item["reservation_required"],
            recommended_duration_min=item["recommended_duration_min"],
            rating=item["rating"],
            tags=item["tags"],
            description=item.get("description", ""),
            open_hours=open_hours,
            special_dates=special,
            pref_score=item["rating"],  # 用 rating 作为偏好分
        ))
    return result


def print_itinerary(itin) -> None:
    for day in itin.days:
        print(f"\n=== 第{day.day_index}天 {day.date} ===")
        for seg in day.segments:
            if seg.type == "attraction":
                print(f"  {seg.start_time}-{seg.end_time}  景点 {seg.attraction_id} {seg.note}")
            elif seg.type == "meal":
                print(f"  {seg.start_time}-{seg.end_time}  用餐")
            else:
                print(f"  {seg.start_time}-{seg.end_time}  {seg.type}")
    print(f"\n总花费：{itin.total_cost_cents} 分（{itin.total_cost_cents/100:.0f} 元）")


async def main() -> None:
    setup_logging()
    logger = get_logger("test_engine")
    attractions = load_attractions()
    logger.info(f"加载 {len(attractions)} 个厦门景点")

    # 距离矩阵简化：所有景点间 30 分钟（M3 用高德真实矩阵替换）
    ids = [a.id for a in attractions]
    dm = {a: {b: (30 if a != b else 0) for b in ids} for a in ids}

    request = PlanningRequest(
        destination="厦门",
        start_date=date(2026, 8, 1),
        end_date=date(2026, 8, 3),  # 3 天
        travelers=Travelers(adults=2),
        budget_cents=50000,
        preferences=Preferences(must_see=["XM-001"], style=["人文"]),  # 必去鼓浪屿
        candidate_attractions=attractions,
        distance_matrix=dm,
    )

    engine = PlanningEngine()
    result = engine.plan(request)
    if hasattr(result, "days"):
        logger.info("求解成功，行程如下：")
        print_itinerary(result)
    else:
        logger.error(f"无解：{result.reason}")
        for s in result.suggestions:
            print(f"  建议：{s}")


if __name__ == "__main__":
    asyncio.run(main())
