"""문제 3 픽업 예약 — 문제 재현 테스트. 고치기 전에는 실패하는 것이 정상이다. 맞는 값은 docs/rules-3.md(RP1 · RP6 · 제약 1)로 정한 값이다."""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Reservation
from reservations.tests.flow import frozen_now, make_pickup_store, reserve
from reservations.tests.test_3_features import (
    BREAD, MSG_HOURS, MSG_OVER_2, MSG_QUANTITY, NOW, SAVED, outcome, rejected,
)

MSG_CLOSED_MAIN = "선택한 날(월요일)은 본점 휴무일입니다."
MSG_CLOSED_GANGNAM = "선택한 날(일요일)은 강남점 휴무일입니다."


class PickupProblemTest(TestCase):
    def setUp(self):
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        self.bread = make_product("호두 깜빠뉴", make_category("빵", "bread"), slug=BREAD)
        DailyCapacity.objects.create(store=self.store, product=self.bread, daily_limit=12)

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-001
    def test_c1_closed_weekday(self):
        gangnam = make_pickup_store("강남점", closed_weekday=6)
        rows = [
            (self.store, "2026-12-07", rejected(MSG_CLOSED_MAIN)),  # 본점, 월
            (self.store, "2026-12-06", SAVED),  # 본점, 일
            (gangnam, "2026-12-06", rejected(MSG_CLOSED_GANGNAM)),  # 강남점, 일
            (gangnam, "2026-12-05", SAVED),  # 강남점, 토
        ]
        with frozen_now(NOW):
            for store, date, expected in rows:
                with self.subTest(store=store.name, date=date):
                    # Given 본점은 월요일 휴무, 강남점은 일요일 휴무
                    # When
                    seen = outcome(self.client, store, date, "11:00")
                    # Then
                    self.assertEqual(seen, expected)

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-002
    def test_c1_closed_day_message_priority(self):
        rows = [
            ("2026-12-07", "19:45", 2, MSG_CLOSED_MAIN),  # 휴무가 영업시간보다 먼저
            ("2026-12-07", "11:00", 11, MSG_QUANTITY),  # 수량이 휴무보다 먼저
            ("2026-12-06", "19:45", 2, MSG_HOURS),  # 휴무가 아닌 일요일은 다음 규칙의 안내
        ]
        with frozen_now(NOW):
            for date, time, quantity, message in rows:
                with self.subTest(date=date, time=time, quantity=quantity):
                    # Given 본점은 월요일 휴무
                    # When
                    seen = outcome(self.client, self.store, date, time, quantity)
                    # Then
                    self.assertEqual(seen, rejected(message))

    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-001
    def test_c2_daily_capacity_across_times(self):
        rows = [
            ("2026-12-02", "11:00", 3, rejected(MSG_OVER_2)),  # 같은 날: 10 + 3 > 12
            ("2026-12-02", "11:00", 2, SAVED),  # 같은 날: 10 + 2 = 12
            ("2026-12-02", "08:00", 3, rejected(MSG_OVER_2)),  # 서울 08:00은 UTC로 전날이지만 같은 날
            ("2026-12-01", "19:00", 10, SAVED),  # 전날 예약은 세지 않는다
            ("2026-12-03", "08:00", 10, SAVED),  # 다음 날 예약은 세지 않는다(UTC로는 12-02)
        ]
        with frozen_now(NOW):
            for prior_date, prior_time, quantity, expected in rows:
                with self.subTest(prior=f"{prior_date} {prior_time}", quantity=quantity):
                    # Given 앞 행의 예약을 비우고, 먼저 10개
                    Reservation.objects.all().delete()
                    reserve(self.client, self.store, BREAD, 10, prior_date, prior_time)
                    # When 12-02(수) 12:00에 예약
                    seen = outcome(self.client, self.store, "2026-12-02", "12:00", quantity)
                    # Then
                    self.assertEqual(seen, expected)
