"""预算预估服务：交通 + 住宿 + 门票 + 餐饮 区间预估。

实时价格拿不到（设计砍了），用保守区间预估，诚实标注"预估"。
门票是真实数据（景点库），其他三项是预估。
"""


class BudgetService:
    """预算预估（区间，不假装实时）。"""

    # 预估单价（分）
    TRANSPORT_PER_DAY_PER_PERSON = 80 * 100    # 80 元/人/天（公交 + 打车）
    ACCOMMODATION_PER_NIGHT = 350 * 100        # 350 元/晚（区间 200-500）
    MEAL_PER_DAY_PER_PERSON = 150 * 100        # 150 元/人/天（3 餐）

    def estimate(self, itinerary, travelers_total: int = 2) -> dict:
        """返回预算明细（元）。

        itinerary: Itinerary（含 days + total_cost_cents 门票）
        travelers_total: 总人数
        """
        num_days = len(itinerary.days)
        num_nights = max(1, num_days - 1)

        ticket = itinerary.total_cost_cents  # 门票（真实）
        transport = num_days * self.TRANSPORT_PER_DAY_PER_PERSON * travelers_total
        accommodation = num_nights * self.ACCOMMODATION_PER_NIGHT
        meal = num_days * self.MEAL_PER_DAY_PER_PERSON * travelers_total

        total = ticket + transport + accommodation + meal
        return {
            "ticket_yuan": ticket // 100,
            "transport_yuan": transport // 100,
            "accommodation_yuan": accommodation // 100,
            "meal_yuan": meal // 100,
            "total_yuan": total // 100,
            "note": "门票为真实价格，交通/住宿/餐饮为区间预估，实际以预订时为准",
        }
