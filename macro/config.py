import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

DB_PATH = Path(os.getenv("MACRO_DB_PATH", str(PROJECT_ROOT / "data" / "macro.db")))
REPORT_DIR = Path(os.getenv("MACRO_REPORT_DIR", str(PROJECT_ROOT / "reports")))

NAVER_CLIENT_ID = os.getenv("NAVER_CLIENT_ID", "")
NAVER_CLIENT_SECRET = os.getenv("NAVER_CLIENT_SECRET", "")

# 키워드당 추적할 상위 상품 수 (네이버 쇼핑 1페이지 = 40개)
TRACK_TOP_N = int(os.getenv("MACRO_TRACK_TOP_N", "40"))
