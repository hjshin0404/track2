"""ID 검사 — PICKUP. 공통 로직은 catalog/tests/ids.py에 있다."""

from django.test import SimpleTestCase

from catalog.tests import ids

DOMAINS = ("PICKUP",)


class IdCheckTest(SimpleTestCase):
    def rows(self):
        return ids.parse_map(ids.MAP_PATH.read_text(encoding="utf-8"))

    # 매핑의 ID 형식
    def test_id_format(self):
        self.assertEqual(ids.format_errors(self.rows()), [])

    # 매핑의 ID 중복
    def test_id_unique(self):
        self.assertEqual(ids.duplicate_errors(self.rows()), [])

    # 매핑과 테스트 주석의 어긋남
    def test_map_matches_test_comments(self):
        self.assertEqual(ids.link_errors(self.rows(), ids.read_sources(), DOMAINS), [])
