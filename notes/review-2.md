**결론: 필수 수정은 없습니다. 문제 2의 완료 조건 두 가지를 모두 채웠고, 바뀐 앱 파일은 승인한 수정 파일 안에만 있습니다.**

## 확인한 결과

아래 결과는 `.venv/Scripts/python.exe harness/check.py 2 --label after`를 한 번 실행하고 `baseline-2`부터의 diff를 직접 읽어 확인했습니다.

| 구분 | 항목 | 결과 | 근거 |
|---|---|---|---|
| 약속한 범위 | 바뀐 앱 파일 | 수정 파일 5개 안에만 있음 | `git status`: `catalog/context_processors.py`, `catalog/shop_views.py`, `catalog/templatetags/member.py`, `templates/partials/header_extra.html`, 새 파일 `catalog/pricing.py`. 그 밖의 변경은 `notes/`뿐 |
| 약속한 범위 | 테스트 · 제공 도구 · 검증 도구 · seed · 검증 기준 · 설정 | 그대로 | `[범위] 통과 — baseline-2 뒤 수정 파일 5개 중 5개 바뀜 · 범위 밖 0개 · 테스트와 검증 도구 그대로`. `bakery/settings.py:69`는 10% 그대로 |
| 기능 유지 | 「영향 범위」 표의 기능 | 통과 | `[영향 범위] 바꿀 코드 7곳 → 영향을 받는 기능 8개 · 그중 테스트가 없는 기능 0개` |
| 기능 유지 | P1~P5 | 통과 | `[회귀 테스트] 5개 중 5개 통과` |
| 기능 유지 | 그 밖의 테스트 | 통과 | `[그 밖의 테스트] test_2_ids.py — 8개 중 8개 통과` |
| 기능 유지 | 바뀐 함수 · 템플릿을 쓰는 곳 | 표에서 빠진 화면은 찾지 못함 | `member_price`, `unit_price`, `discount_rate`, `header_extra`, context processor를 검색 |
| 요청 완료 | 재현 테스트 | 통과 | `[재현 테스트] 3개 중 3개 통과` |
| 요청 완료 | 골드 금액이 모든 화면에서 P1~P4대로 같음 | 충족 | 목록 · 상세 3,910원, 장바구니 3,910원 / 7,820원, 주문 7,820원, 배너 10%. P1~P3 테스트 통과, 계산은 `catalog/pricing.py:11-17` |
| 요청 완료 | 설정 한 곳만 바꾸면 다섯 화면이 따라감 | 충족 | `설정 반영 화면 5/5`, `설정 참조 1곳: ['catalog/pricing.py:8']`, `하드코딩 0곳: []` |
| 고친 방법 | 제약 1~4 | 지킴 | 설정은 `pricing.py`에서만 읽음. 뷰와 템플릿에 할인 숫자나 버림 규칙 없음. 설정값과 금액 표시 형식은 그대로 |
| 고친 방법 | 공통 규칙(일반적인 코드) | 지킴 | 테스트 값에 맞춘 분기나 상수 없음 |

## 지적

| 구분 | 파일:줄 | 무엇이 문제인가 | 고칠 방법 |
|---|---|---|---|
| 필수 수정 | 없음 | | |
| 참고 | `catalog/pricing.py:14-15` | 할인율이 0이면 등급과 상관없이 정가를 그대로 돌려줍니다. 골드 할인율을 0%로 설정하면 정가 2,995원이 2,995원이 됩니다. P2를 글자 그대로 적용하면 2,990원입니다. 지금 설정(10%)과 예정된 15%에는 영향이 없습니다. | 0%는 정가로 본다는 해석이 맞는지만 확인하면 됩니다. |
| 참고 | `catalog/context_processors.py:14` | 모든 화면이 `discount_rate(tier)`를 부릅니다. 설정에 없는 등급이 세션에 있으면 모든 화면에서 `KeyError`가 납니다. 지금은 `set_tier`가 `basic`과 `gold`만 저장하므로 생기지 않습니다. 설정에서 등급 키를 빼는 경우에만 해당합니다. | 지금은 고치지 않아도 됩니다. |
| 참고 | `catalog/pricing.py:11` | 이번 검사는 문제 2만 돌렸습니다. 목록 회원가 칸(1:R10)처럼 문제 1 테스트가 지키는 기능도 이 코드를 쓰는데, 이 리뷰에서는 실행하지 않았습니다. | 마무리할 때 `harness\check.py all`로 확인하세요. |

`check.py`는 측정 기록 `harness/results/2/measure-after.json`을 저장했습니다. 그 밖에 제가 만들거나 고친 파일은 없습니다.

---

# 두 번째 리뷰 (`code-review`, `baseline-2...fixed-2`)

**결론: 문제 2(`baseline-2...fixed-2`, 커밋 `1381c9b` 1건)에는 필수 수정이 없고, 참고 지적만 Standards 2건 · Spec 1건입니다.**

확인한 것:
- `manage.py test`: `Ran 44 tests … OK`. 리뷰 시점의 작업 트리에서 돌렸고, `catalog/` · `templates/` · `bakery/`는 `fixed-2`와 같습니다.
- 바뀐 앱 파일 5개가 CONTRACT-2 「수정 파일」 5개와 같습니다.
- 범위 안에서 테스트, `harness/`, `docs/`는 바뀌지 않았습니다.
- `notes/review-*.md`는 읽지 않았고, 파일은 고치지 않았습니다. `check.py --label`과 `measure.py`는 실행하지 않았습니다.

## Standards

**필수 수정:** 없음.

- 제약 1: 할인율 설정은 `catalog/pricing.py:8` 한 곳에서만 읽습니다.
- 제약 2: 뷰와 템플릿에 할인 숫자나 10원 미만 버림 식이 남아 있지 않습니다.
- 제약 3 · 4: `bakery/settings.py`와 금액 표시 형식은 그대로입니다.
- `notes/FEATURE_MAP.md`는 `pricing.py`를 반영해 갱신됐고 「공용」 표시도 있습니다.

**참고**

1. **possible Duplicated Code** (판단 사항)
   - 위치: `catalog/shop_views.py:14, 55, 71`, `catalog/context_processors.py:9`
   - 근거: 같은 `request.session.get("member_tier", "basic")`가 네 곳에 있습니다. `show_member_price`의 `tier != "basic"`도 `shop_views.py:18`과 `context_processors.py:13`에 두 번 있습니다. 대부분 이번 변경 전부터 있던 코드입니다.
   - 고칠 방법: 등급을 읽는 함수 하나로 모읍니다. 상세 뷰의 `show_member_price`는 context processor 값과 겹치므로 뺄 수 있습니다. 이번 수정 범위에서 꼭 할 일은 아닙니다.
2. **possible Middle Man** (판단 사항)
   - 위치: `catalog/templatetags/member.py:15-17`
   - 근거: `member_price` 필터가 `return unit_price(price, tier)`로 넘기기만 합니다.
   - 고칠 방법: 템플릿 필터에 필요한 어댑터라 그대로 두는 것을 권합니다.

## Spec

**필수 수정:** 없음.

- P1~P3: 목록, 상세, 장바구니, 주문이 모두 `unit_price`를 씁니다. 장바구니의 반올림과 `0.9`는 없어졌고, 줄 금액과 합계는 단가 × 수량의 합입니다.
- P4: 배너는 `discount_rate(tier)` 값을 보여 줍니다(`templates/partials/header_extra.html:11`).
- 완료 조건: "할인율 설정 한 곳만 바꾸면 다섯 화면이 모두 따라간다"를 코드상 충족하고, C1 · G1 · G2가 든 테스트도 통과합니다.
- 범위 초과: 요청하지 않은 동작은 찾지 못했습니다.

**참고**

1. **골드 할인율을 0%로 두면 10원 미만을 버리지 않습니다**
   - 위치: `catalog/pricing.py:14-15` (`if not rate: return price`)
   - 근거: P2는 "골드 회원가 = 정가 × (100 − 할인율) ÷ 100, **10원 미만 버림**"입니다. 할인율 0%인 골드에게 정가 2,995원은 규칙상 2,990원인데 코드는 2,995원을 냅니다. 이때 배너는 「골드 회원 0% 할인」이 됩니다. 현재 설정(10%)과 예정 설정(15%)에는 영향이 없고, 명세는 0% 골드를 다루지 않습니다.
   - 고칠 방법: 필요하다면 `rate` 대신 `tier == "basic"`으로 분기합니다. 운영팀이 0%를 쓸 일이 없으면 그대로 둬도 됩니다.

**요약:** Standards 2건(필수 0, 참고 2)에서 가장 큰 것은 등급 읽기 중복입니다. Spec 1건(필수 0, 참고 1)에서 가장 큰 것은 0% 골드일 때 버림이 빠지는 경계 사례입니다.
