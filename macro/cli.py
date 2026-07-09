from datetime import datetime
from pathlib import Path

import typer

from macro import config
from macro.report.excel import build_report
from macro.storage import db

app = typer.Typer(help="네이버 쇼핑 키워드 순위·가격 추적기", no_args_is_help=True)
keyword_app = typer.Typer(help="추적 키워드 관리", no_args_is_help=True)
app.add_typer(keyword_app, name="keyword")


def _conn():
    return db.connect(config.DB_PATH)


@keyword_app.command("add")
def keyword_add(text: str):
    """추적할 키워드를 등록한다."""
    conn = _conn()
    if db.add_keyword(conn, text):
        typer.echo(f"등록됨: {text}")
    else:
        typer.echo(f"이미 등록된 키워드: {text}")


@keyword_app.command("list")
def keyword_list():
    """등록된 키워드 목록을 보여준다."""
    conn = _conn()
    rows = db.list_keywords(conn)
    if not rows:
        typer.echo("등록된 키워드가 없습니다. `macro keyword add <키워드>`로 추가하세요.")
        return
    for r in rows:
        typer.echo(f"[{r['id']}] {r['text']}  (등록: {r['created_at']})")


@keyword_app.command("remove")
def keyword_remove(text: str):
    """키워드와 그 스냅샷 이력을 삭제한다."""
    conn = _conn()
    if db.remove_keyword(conn, text):
        typer.echo(f"삭제됨: {text}")
    else:
        typer.echo(f"키워드를 찾을 수 없음: {text}")
        raise typer.Exit(code=1)


@app.command()
def track(
    mock: bool = typer.Option(False, "--mock", help="API 키 없이 가짜 데이터로 테스트"),
    top_n: int = typer.Option(None, "--top-n", help=f"키워드당 수집 상품 수 (기본 {config.TRACK_TOP_N})"),
):
    """등록된 모든 키워드의 순위/가격 스냅샷을 1회 수집한다."""
    conn = _conn()
    keywords = db.list_keywords(conn)
    if not keywords:
        typer.echo("등록된 키워드가 없습니다. `macro keyword add <키워드>`로 추가하세요.")
        raise typer.Exit(code=1)

    n = top_n or config.TRACK_TOP_N
    # 마이크로초까지 포함해 같은 초에 실행돼도 수집 회차가 구분되게 한다
    captured_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")

    for kw in keywords:
        if mock:
            from macro.collectors import mock as collector

            items = collector.search_keyword(kw["text"], n)
        else:
            from macro.collectors import naver_api

            items = naver_api.search_keyword(
                kw["text"], n, config.NAVER_CLIENT_ID, config.NAVER_CLIENT_SECRET
            )
        db.save_snapshots(conn, kw["id"], items, captured_at)
        typer.echo(f"수집 완료: '{kw['text']}' — {len(items)}개 상품 ({captured_at})")


@app.command()
def report(
    keyword: str = typer.Option(None, "--keyword", "-k", help="특정 키워드만 리포트"),
    out: Path = typer.Option(None, "--out", "-o", help="출력 파일 경로 (.xlsx)"),
    days: int = typer.Option(30, "--days", help="추이에 포함할 기간(일)"),
):
    """수집된 데이터로 엑셀 리포트를 생성한다."""
    conn = _conn()
    if out is None:
        stamp = datetime.now().strftime("%Y%m%d-%H%M")
        out = config.REPORT_DIR / f"report-{stamp}.xlsx"
    try:
        path = build_report(conn, out, keyword_filter=keyword, days=days)
    except ValueError as e:
        typer.echo(str(e))
        raise typer.Exit(code=1)
    typer.echo(f"리포트 생성: {path}")


if __name__ == "__main__":
    app()
