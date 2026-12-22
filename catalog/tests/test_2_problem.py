"""문제 2 회원가 — 재현 테스트. 고치기 전에는 실패가 정상이고, 고친 뒤에는 통과해야 한다.

G1 · G2는 측정과 같은 잣대(harness/problems/p2_member_price.py)를 쓴다.
"""

from django.test import TestCase, override_settings

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import screen_prices
from harness.problems.p2_member_price import follow_report, source_report


class MemberPriceProblemTest(TestCase):
    # 기능: 장바구니 단가도 상세 화면의 회원가와 같다 (C1) · F-PRICING-005 · T-PRICING-005-REG-001
    def test_c1_cart_price_matches_detail(self):
        # Given
        make_product("호두 깜빠뉴", make_category(), price=4350, slug="walnut-campagne")
        # When
        seen = screen_prices(self.client, "walnut-campagne", quantity=2, tier="gold")
        # Then
        self.assertEqual(
            [seen[key] for key in ("detail", "cart_unit", "cart_total", "order_total")],
            ["3,910원", "3,910원", "7,820원", "7,820원"],
        )

    # 기능: 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 (G1) · F-PRICING-006 · T-PRICING-006-REG-001
    def test_g1_all_screens_follow_setting(self):
        # Given
        make_product("호두 깜빠뉴", make_category(), price=4350, slug="walnut-campagne")
        # When
        with override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": 15}):
            report = follow_report(screen_prices(self.client, "walnut-campagne", quantity=2, tier="gold"))
        # Then
        self.assertEqual({name: value for name, (ok, value) in report.items() if not ok}, {}, "15%를 따르지 않는 화면")

    # 기능: 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 (G2) · F-PRICING-007 · T-PRICING-007-REG-001
    def test_g2_rate_is_read_in_one_place(self):
        # Given: 지금의 앱 코드
        # When
        found = source_report()
        # Then
        self.assertEqual(len(found["setting_reads"]), 1, f"설정 참조: {found['setting_reads']}")
        self.assertEqual(found["literals"], [], "하드코딩")
