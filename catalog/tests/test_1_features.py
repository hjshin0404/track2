"""문제 1 상품 목록 — 지킬 기능(회귀 테스트). 맞는 값은 docs/rules-1.md · rules-2.md(P2)로 계산한 값이다."""

import re

from django.test import TestCase

from catalog.models import Review, Stock
from catalog.tests.factories import make_category, make_product, make_products, make_store
from catalog.tests.pages import by_name, names, read_rows


class ListTestCase(TestCase):
    def html(self, url="/products/"):
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, f"{url} 응답 코드")
        return response.content.decode("utf-8")

    def rows(self, url="/products/"):
        return read_rows(self.html(url))

    def detail_rating(self, slug):
        found = re.search(r"<h2>리뷰\s*<span[^>]*>(.*?)</span>", self.html(f"/products/{slug}/"), re.S)
        self.assertIsNotNone(found, "상세 화면에 리뷰 머리의 별점이 없음")
        return " ".join(found.group(1).split())


class ProductListFeatureTest(ListTestCase):
    # 기능: 판매 중인 상품만 목록에 보인다
    def test_r1_only_active_products(self):
        cake = make_category("케이크", "cake")
        for i in range(1, 6):
            make_product(f"판매 {i}", cake)
        make_product("중지 상품", cake, is_active=False)
        for url in ["/products/", "/products/?category=cake"]:
            self.assertEqual(
                names(self.rows(url)), [f"판매 {i}" for i in range(1, 6)], f"{url}: 판매 중 5개 + 중지 1개 → 5줄"
            )

    # 기능: 판매 중인 상품만 목록에 보인다
    def test_r1_all_products_on_one_page(self):
        make_products(101)
        self.assertEqual(len(self.rows()), 101, "판매 중 101개 → 101줄(페이지를 나누지 않는다)")

    # 기능: 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다
    def test_r2_order(self):
        # 등록 순서 · 종류 이름 가나다순(식빵 < 케이크)이 모두 표시 순서와 다르다
        bread = make_category("식빵", "bread", display_order=2)
        cake = make_category("케이크", "cake", display_order=1)
        make_product("우유 식빵", bread)
        make_product("호두 롤", cake)
        make_product("밤 식빵", bread)
        make_product("녹차 롤", cake)
        self.assertEqual(names(self.rows()), ["녹차 롤", "호두 롤", "밤 식빵", "우유 식빵"], "종류 순서 → 상품명 가나다순")

    # 기능: 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_ingredient_limit_and_order(self):
        cake = make_category()
        # 재료를 만든 순서(= id 순서)가 가나다순과 다르다
        make_product("다섯", cake, ingredients=["호두", "버터", "밀가루", "설탕", "달걀"])
        make_product("넷", cake, ingredients=["호두", "버터", "밀가루", "달걀"])
        make_product("셋", cake, ingredients=["호두", "버터", "밀가루"])
        make_product("없음", cake)
        rows = by_name(self.rows())
        expected = {
            "셋": "밀가루, 버터, 호두",
            "넷": "달걀, 밀가루, 버터 외 1개",
            "다섯": "달걀, 밀가루, 버터 외 2개",
            "없음": "",
        }
        for name, value in expected.items():
            self.assertEqual(rows[name]["ingredients"], value, f"재료 칸({name}개)")

    # 기능: 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_stock_of_open_stores(self):
        cake = make_category()
        main, gangnam = make_store("본점"), make_store("강남점")
        closed = make_store("수원점", is_open=False)
        # 리뷰를 함께 넣어, 재고 합계가 리뷰 수만큼 부풀려지는 실수도 드러나게 한다
        reviews = [4, 5]
        make_product("영업 0", cake, stocks=[(main, 0)], reviews=reviews)
        make_product("영업 1", cake, stocks=[(main, 1)], reviews=reviews)
        make_product("섞임", cake, stocks=[(main, 3), (gangnam, 4), (closed, 10)], reviews=reviews)
        make_product("휴업만", cake, stocks=[(closed, 5)], reviews=reviews)
        make_product("재고 행 없음", cake)
        rows = by_name(self.rows())
        expected = {"영업 0": "품절", "영업 1": "1개", "섞임": "7개", "휴업만": "품절", "재고 행 없음": "품절"}
        for name, value in expected.items():
            self.assertEqual(rows[name]["stock"], value, f"재고 칸({name})")

    # 기능: 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_rating_in_list_and_detail(self):
        cake = make_category()
        cases = [
            # (상품명, 리뷰, 정답)
            ("경계 올림", [4, 4, 5, 4, (1, True)], "4.3 (4)"),  # 17 ÷ 4 = 4.25
            ("경계 아래", [4] * 19 + [5] * 6, "4.2 (25)"),  # 106 ÷ 25 = 4.24
            ("리뷰 0개", [], "리뷰 없음"),
            ("숨김만", [(5, True)], "리뷰 없음"),
            ("리뷰 1개", [5], "5.0 (1)"),
        ]
        products = [make_product(name, cake, reviews=reviews) for name, reviews, _ in cases]
        rows = by_name(self.rows())
        for product, (name, _, value) in zip(products, cases):
            self.assertEqual(rows[name]["rating"], value, f"목록 별점({name})")
            self.assertEqual(self.detail_rating(product.slug), value, f"상세 별점({name})")

    # 기능: 상품명을 누르면 그 상품의 상세 화면으로 간다
    def test_r6_link_to_detail(self):
        cake = make_category()
        make_product("호두 롤", cake, slug="cake-001")
        make_product("녹차 롤", cake, slug="cake-002")
        rows = by_name(self.rows())
        for name, slug in [("호두 롤", "cake-001"), ("녹차 롤", "cake-002")]:
            self.assertEqual(rows[name]["href"], f"/products/{slug}/", f"{name}의 링크")
            self.assertIn(f'<h1 id="product-name">{name}</h1>', self.html(rows[name]["href"]), f"{name}의 상세 화면")

    # 기능: 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_changes_show_on_next_request(self):
        cake = make_category()
        main, gangnam = make_store("본점"), make_store("강남점")
        product = make_product("호두 롤", cake, stocks=[(main, 3), (gangnam, 4)], reviews=[4])
        self.rows()  # 첫 요청은 쿠키가 없어 캐시되지 않을 수 있다. 쿠키를 받은 뒤의 화면으로 확인한다
        first = self.rows()[0]
        self.assertEqual((first["stock"], first["rating"]), ("7개", "4.0 (1)"), "바꾸기 전")

        Stock.objects.filter(product=product, store=main).update(quantity=8)
        added = Review.objects.create(product=product, rating=5)
        after = self.rows()[0]
        self.assertEqual((after["stock"], after["rating"]), ("12개", "4.5 (2)"), "재고 8 + 4, 리뷰 4 · 5")

        Review.objects.filter(pk=added.pk).update(is_hidden=True)
        self.assertEqual(self.rows()[0]["rating"], "4.0 (1)", "리뷰를 숨긴 뒤")

    # 기능: 목록의 종류 칸과 정가 칸
    def test_r8_category_and_price(self):
        cake = make_category("케이크", "cake", display_order=1)
        bread = make_category("식빵", "bread", display_order=2)
        make_product("호두 롤", cake, price=4350)
        make_product("우유 식빵", bread, price=900)
        rows = by_name(self.rows())
        self.assertEqual((rows["호두 롤"]["category"], rows["호두 롤"]["price"]), ("케이크", "4,350원"))
        self.assertEqual((rows["우유 식빵"]["category"], rows["우유 식빵"]["price"]), ("식빵", "900원"))

    # 기능: 종류를 고르면 그 종류만 보이고, 상품 개수가 맞게 표시된다
    def test_r9_category_filter_and_counts(self):
        cake = make_category("케이크", "cake", display_order=1)
        bread = make_category("식빵", "bread", display_order=2)
        make_category("쿠키", "cookie", display_order=3)
        make_product("호두 롤", cake)
        make_product("녹차 롤", cake)
        make_product("중지 롤", cake, is_active=False)
        make_product("우유 식빵", bread)

        def count(html):
            return re.search(r'id="row-count">(.*?)</span>', html).group(1)

        whole, filtered = self.html(), self.html("/products/?category=cake")
        self.assertEqual(count(whole), "3개", "전체 개수")
        self.assertEqual(count(filtered), "2개", "케이크 개수")
        self.assertEqual(names(read_rows(filtered)), ["녹차 롤", "호두 롤"], "케이크만")
        for label in ["케이크 (2)", "식빵 (1)", "쿠키 (0)"]:
            self.assertIn(label, filtered, f"종류 필터의 개수 {label}")
        self.assertIn("판매 중인 상품이 없습니다.", self.html("/products/?category=cookie"), "빈 종류")
        self.assertEqual(self.client.get("/products/?category=none").status_code, 404, "없는 종류")

    # 기능: 골드 회원이면 목록에 회원가 칸이 보인다
    def test_r10_member_price_column(self):
        cake = make_category()
        make_product("호두 깜빠뉴", cake, price=4350)
        make_product("소금빵", cake, price=2990)
        for row in self.rows():
            self.assertNotIn("member_price", row, "일반 등급에는 회원가 칸이 없다")
        self.client.post("/member/tier/", {"tier": "gold"})
        rows = by_name(self.rows())
        self.assertEqual(rows["호두 깜빠뉴"]["member_price"], "3,910원", "4,350 × 90% = 3,915 → 10원 미만 버림")
        self.assertEqual(rows["소금빵"]["member_price"], "2,690원", "2,990 × 90% = 2,691 → 10원 미만 버림")
