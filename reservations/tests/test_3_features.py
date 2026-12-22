"""문제 3 픽업 예약 — 지킬 기능(회귀 테스트). 맞는 값은 docs/rules-3.md(RP2~RP6 · 제약 사항)로 정한 값이다.

지금 = 2026-12-01(화) 14:00 서울 시각. 휴무 요일 판단은 재현 테스트가 맡으므로 픽업 날짜는 화~토다.
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity
from reservations.tests.flow import frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"
BREAD = "walnut-campagne"
DONE = "예약 완료"
MSG_HOURS = "픽업 시각은 08:00~19:30 사이여야 합니다."
MSG_LEAD = "픽업은 지금부터 2시간 뒤부터 예약할 수 있습니다."
MSG_DAYS = "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다."
MSG_QUANTITY = "한 번에 1~10개까지 예약할 수 있습니다."
MSG_OVER_2 = "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 2개)."
MSG_OVER_0 = "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 0개)."
SAVED = (DONE, 1, 1)  # (화면 결과, 늘어난 예약 수, 늘어난 알림 수)


def rejected(message):
    return (message, 0, 0)


def outcome(client, store, date, time, quantity=2, bread=BREAD):
    """예약을 한 번 보내고 (화면 결과, 늘어난 예약 수, 늘어난 알림 수)를 돌려준다. 확인 번호는 떼고 「예약 완료」만 남긴다."""
    before = saved_counts()
    result = reserve(client, store, bread, quantity, date, time)
    after = saved_counts()
    shown = DONE if result["ok"] else result["message"]
    return (shown, after["reservations"] - before["reservations"], after["notifications"] - before["notifications"])


class PickupFeatureTest(TestCase):
    def setUp(self):
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        self.category = make_category("빵", "bread")
        self.bread = make_product("호두 깜빠뉴", self.category, slug=BREAD)

    # 기능: 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 (OK) · F-PICKUP-001 · T-PICKUP-001-FUNC-001
    def test_ok_saves_reservation_and_notification(self):
        with frozen_now(NOW):
            for date, time, quantity in [("2026-12-02", "11:00", 2)]:
                with self.subTest(date=date, time=time, quantity=quantity):
                    # Given 빈 예약
                    # When
                    result = reserve(self.client, self.store, BREAD, quantity, date, time)
                    # Then
                    self.assertRegex(result["message"], r"^예약 완료: 확인 번호 P\d{5}$")
                    self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 1})

    # 기능: 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 (RP2) · F-PICKUP-002 · T-PICKUP-002-FUNC-001
    def test_rp2_business_hours(self):
        rows = [
            ("19:30", SAVED),
            ("19:31", rejected(MSG_HOURS)),
            ("08:00", SAVED),
            ("07:59", rejected(MSG_HOURS)),
        ]
        with frozen_now(NOW):
            for time, expected in rows:
                with self.subTest(time=time):
                    # Given 12-02(수) 픽업
                    # When
                    seen = outcome(self.client, self.store, "2026-12-02", time)
                    # Then
                    self.assertEqual(seen, expected)

    # 기능: 픽업은 지금부터 2시간 뒤부터 받는다 (RP3) · F-PICKUP-003 · T-PICKUP-003-FUNC-001
    def test_rp3_lead_time(self):
        with frozen_now(NOW):
            for time, expected in [("16:00", SAVED), ("15:59", rejected(MSG_LEAD))]:
                with self.subTest(time=time):
                    # Given 지금이 14:00인 오늘(화) 픽업
                    # When
                    seen = outcome(self.client, self.store, "2026-12-01", time)
                    # Then
                    self.assertEqual(seen, expected)

    # 기능: 픽업 날짜는 오늘부터 7일 이내만 받는다 (RP4) · F-PICKUP-004 · T-PICKUP-004-FUNC-001
    def test_rp4_date_range(self):
        rows = [
            ("2026-12-01", "16:00", SAVED),  # 오늘
            ("2026-12-08", "11:00", SAVED),  # 7일째(화)
            ("2026-12-09", "11:00", rejected(MSG_DAYS)),  # 8일째(수)
            ("2026-11-28", "11:00", rejected(MSG_DAYS)),  # 지난 날짜(토)
        ]
        with frozen_now(NOW):
            for date, time, expected in rows:
                with self.subTest(date=date):
                    # Given 오늘이 12-01
                    # When
                    seen = outcome(self.client, self.store, date, time)
                    # Then
                    self.assertEqual(seen, expected)

    # 기능: 한 번에 1~10개만 받는다 (RP5) · F-PICKUP-005 · T-PICKUP-005-FUNC-001
    def test_rp5_quantity(self):
        rows = [(1, SAVED), (10, SAVED), (0, rejected(MSG_QUANTITY)), (11, rejected(MSG_QUANTITY))]
        with frozen_now(NOW):
            for quantity, expected in rows:
                with self.subTest(quantity=quantity):
                    # Given 12-02(수) 11:00 픽업
                    # When
                    seen = outcome(self.client, self.store, "2026-12-02", "11:00", quantity)
                    # Then
                    self.assertEqual(seen, expected)

    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-001
    def test_rp6_same_time_capacity(self):
        limited = make_product("한도 12 빵", self.category, slug="limit-12")
        DailyCapacity.objects.create(store=self.store, product=limited, daily_limit=12)
        unlimited = make_product("한도 행이 없는 빵", self.category, slug="limit-default")
        rows = [
            (limited.slug, 3, rejected(MSG_OVER_2)),  # 10 + 3 > 12
            (limited.slug, 2, SAVED),  # 10 + 2 = 12
            (limited.slug, 1, rejected(MSG_OVER_0)),  # 12 + 1 > 12
            (unlimited.slug, 10, SAVED),  # 10 + 10 = 20 (기본 한도)
            (unlimited.slug, 1, rejected(MSG_OVER_0)),  # 20 + 1 > 20
        ]
        with frozen_now(NOW):
            # Given 두 상품 모두 12-02 11:00에 10개
            for slug in (limited.slug, unlimited.slug):
                reserve(self.client, self.store, slug, 10, "2026-12-02", "11:00")
            for slug, quantity, expected in rows:
                with self.subTest(bread=slug, quantity=quantity):
                    # When
                    seen = outcome(self.client, self.store, "2026-12-02", "11:00", quantity, slug)
                    # Then
                    self.assertEqual(seen, expected)

    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-002
    def test_rp6_other_store_and_product_not_counted(self):
        other_store = make_pickup_store("강남점", closed_weekday=6)
        other_bread = make_product("다른 빵", self.category, slug="other-bread")
        for store, bread in [(self.store, self.bread), (self.store, other_bread), (other_store, self.bread)]:
            DailyCapacity.objects.create(store=store, product=bread, daily_limit=12)
        with frozen_now(NOW):
            # Given 본점 호두 깜빠뉴 12-02 11:00에 10개
            reserve(self.client, self.store, BREAD, 10, "2026-12-02", "11:00")
            for store, slug in [(other_store, BREAD), (self.store, other_bread.slug)]:
                with self.subTest(store=store.name, bread=slug):
                    # When
                    seen = outcome(self.client, store, "2026-12-02", "11:00", 10, slug)
                    # Then
                    self.assertEqual(seen, SAVED)

    # 기능: 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-001
    def test_prio_first_message_only(self):
        DailyCapacity.objects.create(store=self.store, product=self.bread, daily_limit=12)
        # Given 오늘 15:00에 10개(2시간 규칙을 지키던 09:00에 받은 예약)
        with frozen_now("2026-12-01 09:00"):
            reserve(self.client, self.store, BREAD, 10, "2026-12-01", "15:00")
        rows = [
            ("수량 · 날짜 범위", "2026-12-09", "11:00", 11, MSG_QUANTITY),
            ("수량 · 영업시간 · 2시간", "2026-12-01", "07:00", 11, MSG_QUANTITY),
            ("날짜 범위 · 영업시간", "2026-12-09", "19:45", 2, MSG_DAYS),
            ("영업시간 · 2시간", "2026-12-01", "07:00", 2, MSG_HOURS),
            ("2시간 · 한도", "2026-12-01", "15:00", 3, MSG_LEAD),
        ]
        with frozen_now(NOW):
            for broken, date, time, quantity, message in rows:
                with self.subTest(broken=broken):
                    # When
                    seen = outcome(self.client, self.store, date, time, quantity)
                    # Then
                    self.assertEqual(seen, rejected(message))
