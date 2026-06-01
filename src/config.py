import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")
DATA_DIR = PROJECT_ROOT / "data"
OUTPUT_DIR = PROJECT_ROOT / "output"

SUBSCRIPTIONS_CSV = DATA_DIR / "subscriptions.csv"
MONTHLY_METRICS_CSV = DATA_DIR / "monthly_metrics.csv"
REPORT_MD = OUTPUT_DIR / "report.md"

NUM_USERS = 1000
NUM_MONTHS = 12
PLANS = {"basic": 9.99, "premium": 19.99}

DEFAULT_SEED = int(os.getenv("SEED", "42"))
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_MODEL = os.getenv(
    "OPENROUTER_MODEL", "qwen/qwen3-next-80b-a3b-instruct:free"
)
OPENROUTER_BASE_URL = os.getenv(
    "OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"
)
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.2"))
PROXY_URL = os.getenv("PROXY_URL", "").strip()

REVENUE_SPIKE_THRESHOLD = 0.35
