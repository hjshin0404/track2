"""회원가 계산(업무 규칙 docs/rules-2.md). 할인율 설정은 이 파일에서만 읽는다."""

from django.conf import settings


def discount_rate(tier):
    """회원 등급의 할인율(%)."""
    return settings.MEMBER_DISCOUNT_RATES[tier]


def unit_price(price, tier):
    """정가와 회원 등급으로 화면에 보이고 주문에 저장할 단가(원)를 계산한다."""
    rate = discount_rate(tier)
    if not rate:
        return price  # 할인이 없으면 끝자리를 버리지 않고 정가 그대로
    discounted = price * (100 - rate) // 100
    return discounted - discounted % 10  # 10원 미만 버림
