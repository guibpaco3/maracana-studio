from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
CONFIG_PATH = DATA_DIR / "maracana_config.json"
DB_PATH = DATA_DIR / "maracana_studio.db"
COMPONENT_DIR = ROOT / "components" / "stadium"
COMPONENT_DATA_DIR = COMPONENT_DIR / "data"
