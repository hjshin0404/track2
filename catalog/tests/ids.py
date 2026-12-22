"""ID 검사의 공통 로직. 매핑(notes/FEATURE_MAP.md)과 테스트 파일을 글로만 읽는다(DB를 쓰지 않는다).

ID 형식은 CLAUDE.md 「ID 규칙」을 따른다. 각 함수는 어긋난 곳을 설명하는 글의 목록을 돌려준다(없으면 빈 목록).
"""

import ast
import re
from collections import Counter

from harness import APP

MAP_PATH = APP / "notes" / "FEATURE_MAP.md"
TEST_DIRS = ("catalog/tests", "reservations/tests")
# 베이스라인으로 고정된 문제 1의 테스트는 주석에 ID가 없다. 라벨이 실제로 있는지만 본다.
NO_COMMENT_IDS = "test_1_"

DOMAIN = r"(CATALOG|PRICING|PICKUP|COMMON)"
NNN = r"(?!000)(\d{3})"
FEATURE_ID = re.compile(rf"F-{DOMAIN}-{NNN}")
TEST_ID = re.compile(rf"T-{DOMAIN}-{NNN}-(FUNC|REG|INT|PERF)-{NNN}")
ID_LIKE = re.compile(r"(?<![A-Za-z0-9])[FT]-[A-Za-z]+-[A-Za-z0-9-]*\d[A-Za-z0-9-]*")  # 틀리게 쓴 ID까지 찾는다


def parse_map(text):
    """매핑 표의 행: [{"feature": 기능 ID, "tests": [(테스트 ID, 라벨)]}]. 머리 줄과 구분 줄은 뺀다."""
    rows = []
    for line in text.splitlines():
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if cells[0] == "기능 ID" or all(set(cell) <= set("-: ") for cell in cells):
            continue
        tests = []
        for entry in (cells[3] if len(cells) > 3 else "").split("<br>"):
            if entry.strip():
                test_id, _, label = entry.partition("→")
                tests.append((test_id.strip(), label.strip()))
        rows.append({"feature": cells[0], "tests": tests})
    return rows


def format_errors(rows):
    errors = []
    for row in rows:
        feature = FEATURE_ID.fullmatch(row["feature"])
        if not feature:
            errors.append(f"기능 ID 형식: {row['feature']!r}")
        for test_id, label in row["tests"]:
            test = TEST_ID.fullmatch(test_id)
            if not test:
                errors.append(f"테스트 ID 형식: {test_id!r} ({row['feature']})")
            elif feature and test.group(1, 2) != feature.group(1, 2):
                errors.append(f"테스트 ID의 DOMAIN · 번호가 기능과 다름: {test_id} ({row['feature']})")
            if not label:
                errors.append(f"테스트 라벨이 없음: {test_id} ({row['feature']})")
    return errors


def duplicate_errors(rows):
    features = Counter(row["feature"] for row in rows)
    tests = Counter(test_id for row in rows for test_id, _ in row["tests"])
    return [f"중복 ID: {key} ({count}번)" for key, count in [*features.items(), *tests.items()] if count > 1]


def comments_above(source):
    """{"클래스.테스트 함수": 바로 위 주석 줄(없으면 "")}."""
    lines = source.splitlines()
    found = {}
    for cls in ast.parse(source).body:
        if not isinstance(cls, ast.ClassDef):
            continue
        for func in cls.body:
            if isinstance(func, ast.FunctionDef) and func.name.startswith("test"):
                first = min([func.lineno, *(d.lineno for d in func.decorator_list)])
                above = lines[first - 2].strip() if first > 1 else ""
                found[f"{cls.name}.{func.name}"] = above if above.startswith("#") else ""
    return found


def read_sources():
    """{"catalog.tests.test_1_features": 파일 내용} — 테스트 폴더의 test_*.py 전부."""
    return {
        f"{folder.replace('/', '.')}.{path.stem}": path.read_text(encoding="utf-8")
        for folder in TEST_DIRS
        for path in sorted((APP / folder).glob("test_*.py"))
    }


def link_errors(rows, sources, domains):
    """매핑과 테스트 주석이 어긋나는 곳. domains의 ID만 본다. 테스트 칸이 빈 행은 건너뛴다."""
    errors = []
    comments = {module: comments_above(source) for module, source in sources.items()}
    checked = {module for module in comments if not module.rsplit(".", 1)[-1].startswith(NO_COMMENT_IDS)}

    mapped = {}  # 테스트 ID → 라벨
    for row in rows:
        feature = FEATURE_ID.fullmatch(row["feature"])
        for test_id, label in row["tests"]:
            mapped[test_id] = label
            if not (feature and feature.group(1) in domains) or not label:
                continue
            module, _, name = label.rpartition(".")
            module, _, cls = module.rpartition(".")
            comment = comments.get(module, {}).get(f"{cls}.{name}")
            if comment is None:
                errors.append(f"매핑의 테스트가 없음: {test_id} → {label}")
            elif module in checked:
                if not comment.endswith(test_id):
                    errors.append(f"주석이 테스트 ID로 끝나지 않음: {label} (기대 {test_id})")
                if row["feature"] not in {found.group(0) for found in FEATURE_ID.finditer(comment)}:
                    errors.append(f"주석에 기능 ID가 없음: {label} (기대 {row['feature']})")

    features = {row["feature"] for row in rows}
    seen = Counter()
    for module in sorted(checked):
        for name, comment in comments[module].items():
            for found in ID_LIKE.findall(comment):
                label = f"{module}.{name}"
                test, feature = TEST_ID.fullmatch(found), FEATURE_ID.fullmatch(found)
                if not (test or feature):
                    errors.append(f"주석의 ID 형식: {found!r} ({label})")
                elif (test or feature).group(1) not in domains:
                    continue
                elif feature and found not in features:
                    errors.append(f"매핑에 없는 기능 ID: {found} ({label})")
                elif test:
                    seen[found] += 1
                    if mapped.get(found) != label:
                        errors.append(f"매핑에 없거나 다른 테스트를 가리키는 ID: {found} ({label})")
    errors += [f"중복 ID(주석): {key} ({count}번)" for key, count in seen.items() if count > 1]
    return errors
