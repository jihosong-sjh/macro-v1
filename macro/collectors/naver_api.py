"""네이버 쇼핑 검색 API 수집기 (공식 API — Green 등급).

https://developers.naver.com/docs/serviceapi/search/shopping/shopping.md
검색 결과 순서를 쇼핑 검색 순위의 근사치로 사용한다.
"""

import html
import re
import time

import httpx

from macro.collectors.base import ProductRank

API_URL = "https://openapi.naver.com/v1/search/shop.json"
_TAG_RE = re.compile(r"</?b>")


class NaverApiError(RuntimeError):
    pass


def _clean_title(title: str) -> str:
    return html.unescape(_TAG_RE.sub("", title)).strip()


def search_keyword(
    keyword: str,
    top_n: int,
    client_id: str,
    client_secret: str,
) -> list[ProductRank]:
    if not client_id or not client_secret:
        raise NaverApiError(
            "네이버 API 키가 없습니다. .env에 NAVER_CLIENT_ID / NAVER_CLIENT_SECRET을 "
            "설정하세요 (발급: https://developers.naver.com/apps)"
        )

    headers = {
        "X-Naver-Client-Id": client_id,
        "X-Naver-Client-Secret": client_secret,
    }
    results: list[ProductRank] = []

    with httpx.Client(headers=headers, timeout=10.0) as client:
        while len(results) < top_n:
            display = min(100, top_n - len(results))
            resp = client.get(
                API_URL,
                params={
                    "query": keyword,
                    "display": display,
                    "start": len(results) + 1,
                    "sort": "sim",
                },
            )
            if resp.status_code != 200:
                raise NaverApiError(
                    f"API 오류 (HTTP {resp.status_code}): {resp.text[:200]}"
                )
            items = resp.json().get("items", [])
            if not items:
                break
            for item in items:
                results.append(
                    ProductRank(
                        platform="naver",
                        product_id=str(item["productId"]),
                        name=_clean_title(item["title"]),
                        mall_name=item.get("mallName", ""),
                        url=item.get("link", ""),
                        brand=item.get("brand", ""),
                        category=" > ".join(
                            c
                            for c in (
                                item.get("category1"),
                                item.get("category2"),
                                item.get("category3"),
                            )
                            if c
                        ),
                        price=int(item.get("lprice") or 0),
                        rank=len(results) + 1,
                    )
                )
            time.sleep(0.2)

    return results
