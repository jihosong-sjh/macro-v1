from dataclasses import dataclass


@dataclass(slots=True)
class ProductRank:
    """수집기 종류와 무관하게 통일된 수집 결과 한 건."""

    platform: str
    product_id: str
    name: str
    mall_name: str
    url: str
    brand: str
    category: str
    price: int
    rank: int
    # 네이버 쇼핑 검색 API는 리뷰 수를 제공하지 않음 (Phase 2에서 별도 수집)
    review_count: int | None = None
    rating: float | None = None
