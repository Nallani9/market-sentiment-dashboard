import json
from pathlib import Path

import pytest

from portfolios import load_portfolios, save_portfolios


def test_missing_and_existing_files(tmp_path):
    path = tmp_path / "output" / "saved_portfolios.json"
    assert load_portfolios(path) == {}
    assert not path.parent.exists()
    portfolios = {"Énergie": ["XOM", "CVX"]}
    save_portfolios(path, {}, portfolios)
    assert load_portfolios(path) == portfolios
    with pytest.raises(ValueError):
        save_portfolios(path, {}, {"other": ["IBM"]})
    assert load_portfolios(path) == portfolios


@pytest.mark.parametrize("contents", ["{", "null", "[]", '{"x": 0}', '{"x": [null]}'])
def test_invalid_input_preserved(tmp_path, contents):
    path = tmp_path / "saved_portfolios.json"
    path.write_text(contents)
    with pytest.raises(ValueError):
        save_portfolios(path, {}, {"new": ["IBM"]})
    assert path.read_text() == contents


def test_failed_replace_retains_original_and_removes_temporary_file(tmp_path, monkeypatch):
    path = tmp_path / "saved_portfolios.json"
    original = {"Existing": ["MSFT"]}
    path.write_text(json.dumps(original))

    def deny(*args):
        raise PermissionError

    monkeypatch.setattr(Path, "replace", deny)
    with pytest.raises(PermissionError):
        save_portfolios(path, original, {})
    assert list(tmp_path.iterdir()) == [path]
    assert load_portfolios(path) == original
