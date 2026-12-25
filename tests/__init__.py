"""Tyrion asboblari testlari (stdlib unittest).

Paket sifatida belgilangan — `python3 -m unittest discover -s tests -t .` ham,
`python3 -m unittest discover tests` ham, bitta modul (`python3 -m unittest tests.test_pulse`) ham ishlashi uchun.
"""

import sys
from pathlib import Path

_TOOLS = str(Path(__file__).resolve().parent.parent / "tools")
if _TOOLS not in sys.path:
    sys.path.insert(0, _TOOLS)
