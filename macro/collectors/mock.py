"""API 키 없이 전체 파이프라인을 테스트하기 위한 가짜 수집기.

키워드별로 고정된 상품 풀을 만들고, 실행할 때마다 순위와 가격을
조금씩 흔들어서 실제 추적 데이터처럼 보이게 한다.
"""

import random
import zlib

from macro.collectors.base import ProductRank

_MALLS = ["스토어팜A", "캠핑랜드", "리빙마켓", "홈앤샵", "아웃도어원", "베스트딜"]


def search_keyword(keyword: str, top_n: int) -> list[ProductRank]:
    pool = random.Random(keyword)  # 상품 풀은 키워드별로 고정
    products = []
    for i in range(top_n + 10):
        products.append(
            {
                # hash()는 프로세스마다 시드가 달라지므로 crc32로 고정
                "product_id": f"mock-{zlib.crc32(keyword.encode()) % 10000}-{i}",
                "name": f"{keyword} 상품 {i + 1}",
                "mall_name": pool.choice(_MALLS),
                "base_price": pool.randrange(10000, 90000, 100),
            }
        )

    shaker = random.Random()  # 실행마다 다른 순위/가격 변동
    shaker.shuffle(products)
    results = []
    for rank, p in enumerate(products[:top_n], start=1):
        results.append(
            ProductRank(
                platform="naver",
                product_id=p["product_id"],
                name=p["name"],
                mall_name=p["mall_name"],
                url=f"https://example.com/{p['product_id']}",
                brand="",
                category="목업 > 테스트",
                price=p["base_price"] + shaker.randrange(-2000, 2000, 100),
                rank=rank,
            )
        )
    return results
