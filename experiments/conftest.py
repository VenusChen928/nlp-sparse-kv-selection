"""Collect each standalone campaign with the same sibling imports as its launcher."""
import sys

import pytest


@pytest.hookimpl(wrapper=True)
def pytest_make_collect_report(collector):
    if not isinstance(collector, pytest.Module):
        return (yield)

    folder = collector.path.parent
    # Different campaigns use the same short names for their local entry points.
    names = {p.stem for p in folder.glob("*.py") if not p.name.startswith("test_")}
    previous = {name: sys.modules.pop(name) for name in names if name in sys.modules}
    search = sys.path[:]
    sys.path.insert(0, str(folder))
    try:
        return (yield)
    finally:
        sys.path[:] = search
        for name in names:
            sys.modules.pop(name, None)
        sys.modules.update(previous)
