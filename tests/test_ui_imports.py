"""Regression: Streamlit puts the entry script's folder first on sys.path.

If that folder holds a file named like the top-level package (as app/ui/app.py once did), every page's
`from app.ui...` import resolves to that file instead of the package and the UI fails to start.
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UI_DIR = ROOT / "app" / "ui"


def test_ui_imports_work_with_streamlit_sys_path() -> None:
    code = (
        f"import sys; sys.path.insert(0, {str(UI_DIR)!r}); import app.ui.common, app.ui.api_client"
    )
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
