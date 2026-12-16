"""Regression tests for the structured JSON log format."""

from __future__ import annotations

import json
import logging
import sys

import pytest

from affectlog.logging import JSONFormatter, configure_logging


def _record(message: str, *args: object, **attrs: object) -> logging.LogRecord:
    record = logging.LogRecord("affectlog.test", logging.INFO, __file__, 1, message, args, None)
    for name, value in attrs.items():
        setattr(record, name, value)
    return record


def test_fields_and_values() -> None:
    record = _record("run %s finished", "r1")
    formatter = JSONFormatter()
    assert json.loads(formatter.format(record)) == {
        "time": formatter.formatTime(record),
        "level": "INFO",
        "logger": "affectlog.test",
        "message": "run r1 finished",
    }


def test_exact_serialisation() -> None:
    """Compact, unescaped UTF-8 in a fixed field order, on a single line."""
    line = JSONFormatter(datefmt="T").format(
        _record('Umeå – 日本語 🎓 "quoted" \\ tab\t nul\x00\nnext', run_id="run_1")
    )
    assert line == (
        '{"time":"T","level":"INFO","logger":"affectlog.test",'
        '"message":"Umeå – 日本語 🎓 \\"quoted\\" \\\\ tab\\t nul\\u0000\\nnext",'
        '"run_id":"run_1"}'
    )


def test_exception_is_serialised_on_one_line() -> None:
    record = _record("failed")
    try:
        raise ValueError("ogiltigt värde")
    except ValueError:
        record.exc_info = sys.exc_info()
    line = JSONFormatter().format(record)
    entry = json.loads(line)
    assert "\n" not in line
    assert entry["exc_info"].startswith("Traceback (most recent call last):")
    assert entry["exc_info"].endswith("ValueError: ogiltigt värde")


def test_unlisted_record_attributes_are_not_logged() -> None:
    """Only the documented fields are emitted, so stray attributes cannot leak."""
    line = JSONFormatter().format(_record("login", password="s3cret", run_id="run_1"))
    assert "s3cret" not in line
    assert set(json.loads(line)) == {"time", "level", "logger", "message", "run_id"}


def test_configured_handler_writes_json_lines(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    root = logging.getLogger()
    monkeypatch.setattr(root, "handlers", root.handlers)
    monkeypatch.setattr(root, "level", root.level)
    configure_logging("INFO")
    logging.getLogger("affectlog.test").info("première ligne")
    logging.getLogger("affectlog.test").debug("hidden")
    lines = capsys.readouterr().out.splitlines()
    assert [json.loads(line)["message"] for line in lines] == ["première ligne"]
