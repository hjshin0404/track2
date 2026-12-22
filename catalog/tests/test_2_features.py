"""문제 2 회원가 — 지킬 기능(회귀 테스트). 맞는 값은 docs/rules-2.md(P1~P4)로 계산한 값이다.

골드 장바구니 단가가 상세와 다른 것은 이번에 고칠 문제라서 test_2_problem.py(C1)가 맡는다.
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import _rows, _text, screen_prices, set_tier

GOLD_BANNER = "골드 회원 10% 할인"
PRICE_KEYS = ("list", "detail", "cart_unit", "order_unit")


class MemberPriceFeatureTest(TestCase):
    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-001
    def test_p1_basic_sees_list_price(self):
        cake = make_category()
        for price, quantity, unit, line in [(4350, 2, "4,350원", "8,700원"), (2995, 3, "2,995원", "8,985원")]:
            with self.subTest(price=price, quantity=quantity):
                # Given
                make_product("빵", cake, price=price, slug=f"p1-{price}")
                # When
                seen = screen_prices(self.client, f"p1-{price}", quantity=quantity, tier="basic")
                # Then
                self.assertEqual([seen[key] for key in PRICE_KEYS], [unit] * 4)
                self.assertEqual([seen[key] for key in ("cart_line", "cart_total", "order_total")], [line] * 3)
                self.assertEqual(seen["banner"], "")

    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-002
    def test_p1_gold_does_not_see_list_price(self):
        cake = make_category()
        for price, expected in [(4350, "3,910원")]:
            with self.subTest(price=price):
                # Given
                make_product("빵", cake, price=price, slug=f"p1g-{price}")
                # When
                seen = screen_prices(self.client, f"p1g-{price}", tier="gold")
                # Then
                self.assertEqual([seen[key] for key in ("list", "detail", "order_unit")], [expected] * 3)

    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-001
    def test_p2_gold_price(self):
        cake = make_category()
        for price, expected in [(4350, "3,910원"), (5000, "4,500원")]:
            with self.subTest(price=price):
                # Given
                make_product("빵", cake, price=price, slug=f"p2-{price}")
                # When
                seen = screen_prices(self.client, f"p2-{price}")
                # Then
                self.assertEqual([seen[key] for key in ("list", "detail", "order_unit")], [expected] * 3)

    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-001
    def test_p3_line_and_total(self):
        cake = make_category()
        # 회원가 3,910원 상품은 정가 4,345원으로 만든다(장바구니의 알려진 버그 C1과 섞이지 않는다)
        make_product("빵", cake, price=4345, slug="p3-a")
        make_product("케이크", cake, price=5000, slug="p3-b")
        for items, lines, total in [
            ([("p3-a", 2)], ["7,820원"], "7,820원"),
            ([("p3-a", 2), ("p3-b", 1)], ["7,820원", "4,500원"], "12,320원"),
        ]:
            with self.subTest(items=items):
                # Given
                set_tier(self.client, "gold")
                self.client.post("/cart/clear/")
                for slug, quantity in items:
                    self.client.post(f"/cart/add/{slug}/", {"quantity": quantity})
                # When
                cart = self.client.get("/cart/").content.decode("utf-8")
                order = self.client.post("/order/", follow=True).content.decode("utf-8")
                # Then
                self.assertEqual([row["line_total"] for row in _rows(cart, "data-line")], lines)
                self.assertEqual(_text(cart, "cart-total"), total)
                self.assertEqual([row["line_total"] for row in _rows(order, "data-line")], lines)
                self.assertEqual(_text(order, "order-total"), total)

    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-001
    def test_p4_banner_rate(self):
        make_product("빵", make_category(), price=4350, slug="p4-bread")
        for tier, expected in [("gold", GOLD_BANNER)]:
            with self.subTest(tier=tier):
                # Given
                set_tier(self.client, tier)
                # When
                urls = ["/", "/products/", "/products/p4-bread/", "/cart/", "/reservations/new/"]
                banners = {url: _text(self.client.get(url).content.decode("utf-8"), "member-banner") for url in urls}
                # Then
                self.assertEqual(banners, {url: expected for url in urls})

    # 기능: 머리글의 회원 등급 선택과 장바구니 개수가 고른 등급 · 담은 수량대로 보인다 (P5) · F-COMMON-001 · T-COMMON-001-FUNC-001
    def test_p5_tier_select_and_cart_count(self):
        cake = make_category()
        make_product("빵", cake, slug="p5-a")
        make_product("케이크", cake, slug="p5-b")
        for tier, label in [("gold", "골드"), ("basic", "일반")]:
            with self.subTest(tier=tier):
                # Given
                set_tier(self.client, tier)
                self.client.post("/cart/clear/")
                self.client.post("/cart/add/p5-a/", {"quantity": 2})
                self.client.post("/cart/add/p5-b/", {"quantity": 1})
                # When
                response = self.client.get("/cart/")
                # Then
                self.assertContains(response, f'value="{tier}" selected>{label}')
                self.assertContains(response, f"({label} 회원)")
                self.assertEqual(_text(response.content.decode("utf-8"), "nav-cart"), "장바구니 (3)")
