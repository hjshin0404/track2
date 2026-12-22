"""문제 1 상품 목록 — 문제 재현 테스트. 고치기 전에는 실패가 정상이다."""

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from catalog.tests.factories import make_category, make_products, make_store


class ProductListQueryTest(TestCase):
    # 기능: 목록을 여는 쿼리 수가 상품 수와 무관하다
    def test_g1_query_count_does_not_grow(self):
        category = make_category()
        stores = [make_store(), make_store(), make_store(is_open=False)]

        def queries():
            with CaptureQueriesContext(connection) as captured:
                self.assertEqual(self.client.get("/products/").status_code, 200)
            return len(captured.captured_queries)

        make_products(5, category, stores)
        small = queries()
        make_products(20, category, stores)
        large = queries()
        message = f"상품 5개 → 쿼리 {small}개, 상품 25개 → 쿼리 {large}개({large - small}개 증가, 허용 8개 이하)"
        self.assertEqual(small, large, message)
        self.assertLessEqual(large, 8, message)
