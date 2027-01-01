"""Package-relative paths. Runtime outputs stay under data/ and are gitignored."""
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
CONFIG_DIR = PACKAGE_DIR / "config"
DATA_DIR = PACKAGE_DIR / "data"
DEFAULT_MAP = CONFIG_DIR / "bot-payment-map.json"
DEFAULT_TRIGGERS = CONFIG_DIR / "triggers.yaml"
EXAMPLE_PAYMENTS = CONFIG_DIR / "example-payments.json"
EXAMPLE_MANUAL_CSV = CONFIG_DIR / "example-manual-payments.csv"
EXAMPLE_OUTREACH = CONFIG_DIR / "example-outreach.json"
DEFAULT_BRAIN_DIR = DATA_DIR / "brain"
DEFAULT_SCOREBOARD_DIR = DATA_DIR / "scoreboard"
DEFAULT_QUEUE_PATH = DATA_DIR / "queued-actions.json"
DEFAULT_SEEN_PAYMENTS = DATA_DIR / "seen-payments.json"
