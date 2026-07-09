"""엑셀 리포트 생성.

시트 구성:
- 대시보드: 키워드별 최신 순위표 + 직전 수집 대비 순위/가격 변동
- 추이 · {키워드}: 상품 × 수집시각 피벗 (순위 블록, 가격 블록)
"""

import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from macro.storage import db

HEADER_FILL = PatternFill("solid", fgColor="1F3864")
HEADER_FONT = Font(color="FFFFFF", bold=True)
UP_FONT = Font(color="1E7B34", bold=True)      # 순위 상승
DOWN_FONT = Font(color="C0392B", bold=True)    # 순위 하락
NEW_FONT = Font(color="1F618D", bold=True)

# 추이 피벗에 포함할 상품 수 (최신 순위 기준 상위)
TREND_TOP_N = 20


def _write_header(ws: Worksheet, row: int, headers: list[str]) -> None:
    for col, name in enumerate(headers, start=1):
        cell = ws.cell(row=row, column=col, value=name)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center")


def _rank_change_cell(ws: Worksheet, row: int, col: int, prev_rank: int | None, rank: int):
    if prev_rank is None:
        cell = ws.cell(row=row, column=col, value="NEW")
        cell.font = NEW_FONT
    elif prev_rank == rank:
        ws.cell(row=row, column=col, value="-")
    elif prev_rank > rank:
        cell = ws.cell(row=row, column=col, value=f"▲{prev_rank - rank}")
        cell.font = UP_FONT
    else:
        cell = ws.cell(row=row, column=col, value=f"▼{rank - prev_rank}")
        cell.font = DOWN_FONT
    ws.cell(row=row, column=col).alignment = Alignment(horizontal="center")


def _dashboard_sheet(ws: Worksheet, conn: sqlite3.Connection, keywords) -> None:
    headers = [
        "키워드", "순위", "변동", "상품명", "판매처", "가격", "가격변동",
        "브랜드", "카테고리", "링크",
    ]
    _write_header(ws, 1, headers)
    ws.freeze_panes = "A2"
    row = 2

    for kw in keywords:
        runs = db.list_runs(conn, kw["id"])
        if not runs:
            continue
        latest = db.snapshots_at(conn, kw["id"], runs[-1])
        prev = (
            {r["product_pk"]: r for r in db.snapshots_at(conn, kw["id"], runs[-2])}
            if len(runs) >= 2
            else {}
        )
        for item in latest:
            before = prev.get(item["product_pk"])
            ws.cell(row=row, column=1, value=kw["text"])
            ws.cell(row=row, column=2, value=item["rank"]).alignment = Alignment(
                horizontal="center"
            )
            _rank_change_cell(ws, row, 3, before["rank"] if before else None, item["rank"])
            ws.cell(row=row, column=4, value=item["name"])
            ws.cell(row=row, column=5, value=item["mall_name"])
            price_cell = ws.cell(row=row, column=6, value=item["price"])
            price_cell.number_format = "#,##0"
            if before and before["price"] != item["price"]:
                diff = item["price"] - before["price"]
                diff_cell = ws.cell(row=row, column=7, value=diff)
                diff_cell.number_format = "+#,##0;-#,##0"
                diff_cell.font = DOWN_FONT if diff > 0 else UP_FONT
            ws.cell(row=row, column=8, value=item["brand"])
            ws.cell(row=row, column=9, value=item["category"])
            ws.cell(row=row, column=10, value=item["url"])
            row += 1

    widths = [16, 6, 8, 50, 16, 12, 10, 12, 28, 40]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w


def _trend_sheet(ws: Worksheet, conn: sqlite3.Connection, keyword_id: int, since: str) -> None:
    rows = db.history(conn, keyword_id, since)
    if not rows:
        return

    run_times = sorted({r["captured_at"] for r in rows})
    # 최신 실행에서 상위 TREND_TOP_N 상품을 피벗 대상으로 선정
    latest_time = run_times[-1]
    targets = [
        (r["product_pk"], r["name"])
        for r in rows
        if r["captured_at"] == latest_time and r["rank"] <= TREND_TOP_N
    ]
    values: dict[tuple[int, str], sqlite3.Row] = {
        (r["product_pk"], r["captured_at"]): r for r in rows
    }
    time_labels = [t[5:16] for t in run_times]  # "MM-DD HH:MM"

    def pivot_block(start_row: int, title: str, field: str, number_format: str | None):
        ws.cell(row=start_row, column=1, value=title).font = Font(bold=True, size=12)
        header_row = start_row + 1
        _write_header(ws, header_row, ["상품명"] + time_labels)
        for i, (pk, name) in enumerate(targets):
            r = header_row + 1 + i
            ws.cell(row=r, column=1, value=name)
            for j, t in enumerate(run_times, start=2):
                snap = values.get((pk, t))
                if snap is not None:
                    cell = ws.cell(row=r, column=j, value=snap[field])
                    cell.alignment = Alignment(horizontal="center")
                    if number_format:
                        cell.number_format = number_format
        return header_row + 1 + len(targets) + 2  # 다음 블록 시작 행

    next_row = pivot_block(1, "순위 추이", "rank", None)
    pivot_block(next_row, "가격 추이", "price", "#,##0")

    ws.column_dimensions["A"].width = 50
    for i in range(2, len(run_times) + 2):
        ws.column_dimensions[get_column_letter(i)].width = 13
    ws.freeze_panes = "B3"


def _safe_sheet_name(text: str) -> str:
    for ch in "[]:*?/\\":
        text = text.replace(ch, " ")
    return text[:24]


def build_report(
    conn: sqlite3.Connection,
    out_path: Path,
    keyword_filter: str | None = None,
    days: int = 30,
) -> Path:
    keywords = db.list_keywords(conn)
    if keyword_filter:
        keywords = [k for k in keywords if k["text"] == keyword_filter]
    if not keywords:
        raise ValueError("리포트를 만들 키워드가 없습니다.")

    since = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")

    wb = Workbook()
    dashboard = wb.active
    dashboard.title = "대시보드"
    _dashboard_sheet(dashboard, conn, keywords)

    for kw in keywords:
        ws = wb.create_sheet(f"추이 · {_safe_sheet_name(kw['text'])}")
        _trend_sheet(ws, conn, kw["id"], since)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out_path)
    return out_path
