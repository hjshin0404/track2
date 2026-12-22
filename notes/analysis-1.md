# 문제 1 상품 목록 — 원인 분석

분석만 했고 앱 코드는 고치지 않았다.

## 결론

상품 목록은 상품 1개를 그릴 때마다 쿼리를 5번 보낸다(N+1 쿼리). 코드에서 계산한 `5 × 상품 수 + 고정 2~3`이 측정값 103 · 603 · 3,002와 정확히 맞는다.

## 요청을 따라간 순서

1. 주소: `/products/` → `catalog/urls.py:9` → `views.product_list`
2. 뷰: `catalog/views.py:27-40`
   - `:29` 상품 목록을 만든다. `select_related` · `prefetch_related`가 없다.
   - `:33` 종류를 고르면 `Category`를 slug로 한 번 읽는다.
   - `:37` `category_nav()`(`:9-13`)는 쿼리 1번이다.
3. 템플릿: `templates/catalog/product_list.html`
   - `:5` `products|length`가 상품 목록을 한 번에 읽는다(쿼리 1번).
   - `:17-28` 상품마다 아래 표의 속성을 읽는다.
4. 모델: `catalog/models.py:51-72`

### 상품 1개마다 나가는 쿼리

| 템플릿 줄 | 읽는 것 | 코드 | 쿼리 |
|---|---|---|---|
| `product_list.html:20` | `product.category.name` | 외래 키를 그때 읽는다 | 1 |
| `product_list.html:23` | `ingredient_names` | `models.py:54` `self.ingredients.order_by("name")` | 1 |
| `product_list.html:24` | `stock_total` (`with`로 한 번) | `models.py:62` `self.stocks.filter(...).aggregate` | 1 |
| `product_list.html:27` | `rating_summary` (class 판단) | `models.py:68` `self.reviews.filter(...).aggregate` | 1 |
| `product_list.html:27` | `rating_summary` (글자 출력) | 위와 같다. `property`라 다시 계산한다 | 1 |
| 합계 | | | **5** |

머리글(`context_processors.py`)과 `member_price` 필터는 세션과 설정만 읽어 쿼리가 없다. 세션은 서명 쿠키다(`settings.py:31`).

## 계산과 측정의 대조

| 화면 | 상품 수 | 계산 | 측정 |
|---|---|---|---|
| 케이크 | 20 | 20×5 + 3(상품 · 종류 메뉴 · 선택 종류) = 103 | 103 |
| 식빵·하드빵 | 120 | 120×5 + 3 = 603 | 603 |
| 전체 | 600 | 600×5 + 2 = 3,002 | 3,002 |

케이크 화면의 `?sql=1` 패턴별 횟수: 리뷰 합계 40 · 종류(id) 20 · 재료 20 · 재고 합계 20 · 종류(slug) 1 · 상품 1 · 종류 메뉴 1 = 103.

시간(1,331ms)이 모두 쿼리 때문인지는 나눠 재지 않았다. 600줄 템플릿을 그리는 시간도 포함된다(추측: 대부분은 쿼리와 ORM 객체 생성이다).

## 고치는 방법 두 가지

### 방법 A (추천): 한꺼번에 미리 읽고, 모델 속성은 읽어 둔 값으로 계산한다

- `views.py`: `select_related("category")` + `prefetch_related("ingredients", 영업 매장 재고, "reviews")`
- `models.py`
  - `ingredient_names`: `self.ingredients.all()`을 Python에서 이름순 정렬한다.
  - `stock_total`: 미리 읽은 영업 매장 재고를 더한다. 미리 읽지 않았으면 지금처럼 DB에서 더한다.
  - `rating_summary`: `self.reviews.all()`에서 숨김 리뷰를 빼고 계산한다.
- 영업 매장 조건(`store__is_open=True`)은 `models.py`에 둔 채 뷰가 그것을 가져다 쓴다. 규칙이 한 곳에 남고, 뮤테이션 `closed-store-stock`도 계속 적용된다.
- 템플릿은 바꾸지 않는다.
- 예상 쿼리: 전체 5번, 종류 선택 6번(G1의 8개 이하).

### 방법 B: 뷰에서 DB 집계(`annotate` · `Subquery`)로 값을 계산한다

- `views.py`에서 재고 합계 · 별점 합계 · 리뷰 수를 붙이고, 재료는 따로 미리 읽는다.
- `property`와 같은 이름으로는 값을 붙일 수 없어 템플릿의 이름도 바꿔야 한다.
- 「외 N개」와 `ROUND_HALF_UP` 표시 규칙을 상세 화면(모델)과 겹치지 않게 다시 나눠야 한다.
- 재고와 리뷰를 한 쿼리에서 JOIN하면 합계가 부풀려진다(뮤테이션 `inflated-aggregate`가 그 실수다).

### 비교

| 항목 | 방법 A | 방법 B |
|---|---|---|
| 바꾸는 파일 | 2개(`views.py` · `models.py`) | 3개(+ `product_list.html`) |
| 화면 값 | 템플릿 그대로, 표시 규칙 그대로 | 템플릿과 표시 코드를 다시 쓴다 |
| 쿼리 수 | 5~6 | 더 적게 만들 수 있으나 상품 수와 무관한 것은 같다 |
| DB에서 읽는 양 | 리뷰 · 재고 행을 모두 읽는다(현재 리뷰 2,093 · 재고 2,792행) | 합계만 읽는다 |

A의 약점은 리뷰가 아주 많아지면 읽는 행이 늘어난다는 점이다. 지금 규모에서는 파일이 적고 화면이 바뀔 위험이 낮은 A를 추천한다.

제약 1(페이지를 나누지 않는다)과 제약 2(화면 결과를 저장하지 않는다)는 A가 지킨다. 미리 읽기는 그 요청 안에서만 유효해 R7에도 맞는다.

## 영향 범위

| 바꿀 코드 | 함께 영향받는 곳 |
|---|---|
| `views.py:product_list` | 상품 목록의 모든 칸 · 나열 순서 · 판매 중 상품만 · 종류 선택 · 개수 표시 · 골드 회원가 칸 |
| `models.py:ingredient_names` | 목록의 주요 재료 칸만. 상세의 재료 줄은 `shop_views.py:24`가 따로 읽는다 |
| `models.py:stock_total` | 목록의 재고 칸만. 상세의 매장별 재고는 `shop_views.py:25`가 따로 읽는다 |
| `models.py:rating_summary` | 목록의 별점 칸 + **상품 상세의 리뷰 머리 별점**(`product_detail.html:21`) |

바뀌지 않는 곳: 홈(`category_nav`는 그대로 둔다), 장바구니, 주문, 픽업 예약(이 속성들을 쓰지 않는다).

## 테스트를 만들 때 볼 것

- 지금 `notes/keep-1.md`에는 「품절」 예시 하나뿐이다. 나머지 영향 기능은 빠져 있다.
- R3: 재료를 가나다순이 아닌 순서로 넣어야 정렬 누락이 잡힌다. 3개와 4개를 모두 둔다.
- R4: 영업 매장과 휴업 매장 재고를 섞는다. 영업 0 + 휴업 5 → 「품절」.
- R5: 4 · 4 · 5 · 4 + 숨김 1 → 「4.3 (4)」. 목록과 상세 둘 다 확인한다. 리뷰가 숨김뿐이면 「리뷰 없음」.
- R7: 재고와 리뷰를 바꾼 뒤 다시 요청한다.
