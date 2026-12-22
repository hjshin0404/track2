"""ID 검사 — CATALOG · PRICING · COMMON. 검사 함수가 실제로 잡는지도 틀린 표본으로 확인한다."""

from django.test import SimpleTestCase

from catalog.tests import ids

DOMAINS = ("CATALOG", "PRICING", "COMMON")


class IdCheckTest(SimpleTestCase):
    def rows(self):
        rows = ids.parse_map(ids.MAP_PATH.read_text(encoding="utf-8"))
        self.assertTrue(rows, "매핑 표에서 행을 읽지 못함")
        return rows

    # 매핑의 ID 형식
    def test_id_format(self):
        self.assertEqual(ids.format_errors(self.rows()), [])

    # 매핑의 ID 중복
    def test_id_unique(self):
        self.assertEqual(ids.duplicate_errors(self.rows()), [])

    # 매핑과 테스트 주석의 어긋남
    def test_map_matches_test_comments(self):
        self.assertEqual(ids.link_errors(self.rows(), ids.read_sources(), DOMAINS), [])


# 아래는 검사 함수를 시험하는 표본이다(실제 파일을 읽지 않는다).
HEAD = "| 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID → 라벨) | 검증 기준 번호 |\n|---|---|---|---|---|\n"
LABEL = "catalog.tests.test_2_features.T.test_p1_x"
GOOD_ROW = f"| F-PRICING-001 | 기능 | a.py:f | T-PRICING-001-FUNC-001 → {LABEL} | 2:P1 |\n"
GOOD_COMMENT = "# 기능: 기능 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-001"


def source(comment, name="test_p1_x"):
    return f"class T:\n    {comment}\n    def {name}(self):\n        pass\n"


class IdCheckSampleTest(SimpleTestCase):
    def links(self, table, comment=GOOD_COMMENT, name="test_p1_x"):
        sources = {"catalog.tests.test_2_features": source(comment, name)}
        return ids.link_errors(ids.parse_map(HEAD + table), sources, DOMAINS)

    # 맞는 표본은 통과한다
    def test_good_sample_passes(self):
        rows = ids.parse_map(HEAD + GOOD_ROW)
        self.assertEqual(ids.format_errors(rows) + ids.duplicate_errors(rows) + self.links(GOOD_ROW), [])

    # 틀린 형식을 잡는다
    def test_bad_format_is_found(self):
        for bad in [
            GOOD_ROW.replace("F-PRICING-001", "F-PRICE-001"),
            GOOD_ROW.replace("F-PRICING-001", "F-PRICING-1"),
            GOOD_ROW.replace("-FUNC-001", "-UNIT-001"),
            GOOD_ROW.replace("T-PRICING-001", "T-PRICING-002"),  # 기능 번호와 다름
        ]:
            self.assertTrue(ids.format_errors(ids.parse_map(HEAD + bad)), bad)

    # 중복을 잡는다
    def test_duplicate_is_found(self):
        self.assertEqual(len(ids.duplicate_errors(ids.parse_map(HEAD + GOOD_ROW * 2))), 2)

    # 어긋남을 잡는다
    def test_mismatch_is_found(self):
        self.assertTrue(self.links(GOOD_ROW, comment="# 기능: 기능"), "주석에 ID 없음")
        self.assertTrue(self.links(GOOD_ROW, comment=GOOD_COMMENT.replace("F-PRICING-001 · ", "")), "기능 ID 없음")
        self.assertTrue(self.links(GOOD_ROW, comment=GOOD_COMMENT + " (덧말)"), "테스트 ID로 끝나지 않음")
        self.assertTrue(self.links(GOOD_ROW, name="test_p1_renamed"), "매핑의 테스트가 없음")
        self.assertTrue(self.links(""), "주석의 ID가 매핑에 없음")

    # 테스트 칸이 빈 행은 건너뛴다
    def test_empty_test_cell_is_skipped(self):
        empty = "| F-PRICING-002 | 기능 | a.py:f |  | 2:P2 |\n"
        rows = ids.parse_map(HEAD + GOOD_ROW + empty)
        self.assertEqual(ids.format_errors(rows) + self.links(GOOD_ROW + empty), [])
