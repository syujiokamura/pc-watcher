"""PC-Watcher: Screen region change detection application."""

import logging
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

from pathlib import Path
from dotenv import load_dotenv

# exe実行時も .env を見つけられるようにexeの隣を探す
_base = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent
load_dotenv(_base / ".env")

from pc_watcher.ui.app import Application


def main():
    app = Application()
    app.run()


if __name__ == "__main__":
    main()
