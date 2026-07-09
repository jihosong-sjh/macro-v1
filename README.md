# macro — 네이버 쇼핑 키워드 순위·가격 추적기

키워드별 네이버 쇼핑 검색 순위, 가격을 주기적으로 수집(스냅샷)하고
순위/가격 변동을 엑셀 리포트로 만들어주는 도구.

**Phase 1** — 네이버 공식 쇼핑 검색 API만 사용 (합법·안정 구간).
리뷰 수집/키워드 분석은 Phase 2, 쿠팡·상용화는 Phase 3 예정.

## 설치

```bash
uv sync
```

## 네이버 API 키 발급

1. https://developers.naver.com/apps → 애플리케이션 등록
2. 사용 API에 **검색** 추가 (비로그인 방식, 일 25,000회 무료)
3. `.env.example`을 `.env`로 복사하고 Client ID / Secret 입력

## 사용법

```bash
uv run macro keyword add "캠핑 의자"   # 추적 키워드 등록
uv run macro track                     # 스냅샷 1회 수집
uv run macro report                    # 엑셀 리포트 생성 (reports/)
uv run macro report -k "캠핑 의자"     # 특정 키워드만
```

API 키 없이 파이프라인만 확인하려면 `uv run macro track --mock`.

### 주기 수집 (cron)

하루 3회(09/14/21시) 수집 예시:

```cron
0 9,14,21 * * * cd /Users/jihosong/workspace/macro-v1 && /opt/homebrew/bin/uv run macro track >> data/track.log 2>&1
```

## 리포트 구성

- **대시보드**: 키워드별 최신 순위표, 직전 수집 대비 순위 변동(▲▼/NEW)과 가격 변동
- **추이 · {키워드}**: 상위 20개 상품의 수집시각별 순위/가격 피벗

## 데이터 등급 원칙 (상용화 대비)

- **Green**: 공식 API(현재 전부) — 리스크 없음
- **Yellow**: 리뷰 수·평점 저빈도 수집 — Phase 2, 회색지대
- **Red**: 리뷰 본문 대량 수집 — 유료 출시 전 법률 자문 필수
