"""AWS Identity Center Account Auto-Register.

Entry point wrapper for the refactored application.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from src.app.main import main

if __name__ == "__main__":
    sys.exit(main())
