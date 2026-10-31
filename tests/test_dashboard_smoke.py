"""Executes dashboard/app.py end-to-end against lightweight stand-ins for
Streamlit and Plotly (neither is needed to run the test-suite). It catches
NameErrors, bad column names and pandas errors in the app and chart code.
If the real packages are installed the stand-ins are still used - the goal is
to test OUR code, not the libraries."""
import runpy
import sys
import types
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import MagicMock

import pytest

ROOT = Path(__file__).resolve().parents[1]


class FakeSidebar:
    def __init__(self, ov):
        self.ov = ov

    def title(self, *a, **k): pass
    def caption(self, *a, **k): pass
    def date_input(self, label, value=None, **k): return self.ov.get("date", value)
    def slider(self, label, a=None, b=None, value=None, **k): return self.ov.get("rank", value)
    def multiselect(self, label, options=None, default=None, **k):
        key = {"Album type": "album", "Artist(s)": "artists", "Song(s)": "songs"}[label]
        return self.ov.get(key, list(default or []))
    def radio(self, label, options, **k): return self.ov.get("explicit", options[0])


class FakeSt(types.ModuleType):
    def __init__(self, ov):
        super().__init__("streamlit")
        self.ov = ov
        self.sidebar = FakeSidebar(ov)
        self.column_config = MagicMock()
        self.calls = []

    def cache_data(self, *a, **k):
        if a and callable(a[0]):
            return a[0]
        return lambda f: f

    def set_page_config(self, *a, **k): pass
    def tabs(self, labels): return [MagicMock() for _ in labels]
    def columns(self, spec):
        n = spec if isinstance(spec, int) else len(spec)
        return [MagicMock() for _ in range(n)]
    def expander(self, *a, **k): return MagicMock()
    def slider(self, label, a=None, b=None, value=None, **k): return value if value is not None else a
    def select_slider(self, label, options=None, value=None, **k): return value if value is not None else options[0]
    def multiselect(self, label, options=None, default=None, **k): return list(default or [])
    def stop(self): raise SystemExit("stopped")
    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        m = MagicMock()
        object.__setattr__(self, name, m)
        return m


def run_app(overrides):
    st = FakeSt(overrides)
    saved = {k: sys.modules.get(k) for k in ("streamlit", "plotly", "plotly.express", "plotly.graph_objects")}
    sys.modules["streamlit"] = st
    for k in ("plotly", "plotly.express", "plotly.graph_objects"):
        sys.modules[k] = MagicMock()
    sys.modules.pop("charts", None)
    try:
        runpy.run_path(str(ROOT / "dashboard" / "app.py"), run_name="__main__")
    finally:
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v
        sys.modules.pop("charts", None)
    return st


def test_default_view_runs():
    st = run_app({})
    assert st.title.called


def test_filtered_view_runs():
    st = run_app({"rank": (1, 10), "artists": ["Taylor Swift"], "explicit": "Non-explicit only"})
    assert st.title.called


def test_single_artist_single_type_runs():
    st = run_app({"artists": ["Benson Boone"], "album": ["single"]})
    assert st.title.called


def test_empty_view_stops_gracefully():
    with pytest.raises(SystemExit):
        run_app({"album": []})
