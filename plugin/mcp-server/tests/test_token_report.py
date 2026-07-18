"""
Smoke test for plugin/scripts/token_report.py -- the token-usage report
built for cost measurement (see plugin/reference/token-cost-playbook.md).
Writes a tiny synthetic JSONL fixture with a known schema (matching real
Claude Code transcripts: assistant messages with message.usage and
tool_use blocks, user messages with tool_result blocks including one
image) and asserts the parsed totals match hand-computed values, so a
future schema-parsing regression is caught without needing a real
transcript on disk.
"""
import base64
import importlib.util
import json
import struct
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "plugin" / "scripts" / "token_report.py"

spec = importlib.util.spec_from_file_location("token_report", SCRIPT)
token_report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(token_report)


def _png_header_b64(width, height):
    """Build just enough of a PNG (8-byte signature + IHDR chunk length/type
    + width/height) for png_dimensions() to parse -- it only ever reads the
    first 24 raw bytes, so nothing past that needs to be valid PNG data."""
    raw = b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", width, height)
    return base64.b64encode(raw).decode("ascii")


def _assistant_line(input_tokens, output_tokens, cache_read, cache_creation, tool_uses=()):
    content = [{"type": "text", "text": "..."}]
    for tid, name in tool_uses:
        content.append({"type": "tool_use", "id": tid, "name": name, "input": {}})
    return {
        "type": "assistant",
        "message": {
            "type": "message",
            "role": "assistant",
            "content": content,
            "usage": {
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "cache_read_input_tokens": cache_read,
                "cache_creation_input_tokens": cache_creation,
            },
        },
    }


def _user_tool_result_line(tool_use_id, content):
    return {
        "type": "user",
        "message": {
            "type": "message",
            "role": "user",
            "content": [{"type": "tool_result", "tool_use_id": tool_use_id, "content": content}],
        },
    }


@pytest.fixture
def fixture_jsonl(tmp_path):
    lines = []
    # four assistant turns, monotonically increasing context (simulates growth)
    lines.append(_assistant_line(100, 50, 0, 10, tool_uses=[("t1", "Read")]))
    lines.append(_user_tool_result_line("t1", [{"type": "text", "text": "x" * 40}]))
    lines.append(_assistant_line(200, 60, 50, 0, tool_uses=[("t2", "Bash")]))
    lines.append(_user_tool_result_line("t2", [{"type": "text", "text": "y" * 80}]))
    lines.append(_assistant_line(300, 70, 100, 0, tool_uses=[("t3", "Screenshot")]))
    lines.append(_user_tool_result_line("t3", [{
        "type": "image",
        "source": {"type": "base64", "media_type": "image/png", "data": _png_header_b64(100, 50)},
    }]))
    lines.append(_assistant_line(400, 80, 150, 0))
    # noise: a non-message record and a malformed line, both must be tolerated
    lines.append({"type": "system", "subtype": "info"})

    path = tmp_path / "fixture.jsonl"
    with open(path, "w") as f:
        for obj in lines:
            f.write(json.dumps(obj) + "\n")
        f.write("{not valid json\n")
    return path


def test_totals_add_up(fixture_jsonl):
    stats = token_report.parse_transcript(str(fixture_jsonl))

    assert stats["n_assistant"] == 4
    assert stats["output_tokens"] == 50 + 60 + 70 + 80
    assert stats["input_tokens"] == 100 + 200 + 300 + 400
    assert stats["cache_read_input_tokens"] == 0 + 50 + 100 + 150
    assert stats["cache_creation_input_tokens"] == 10
    assert stats["parse_errors"] == 1


def test_per_tool_attribution(fixture_jsonl):
    stats = token_report.parse_transcript(str(fixture_jsonl))

    assert stats["per_tool_calls"]["Read"] == 1
    assert stats["per_tool_calls"]["Bash"] == 1
    assert stats["per_tool_calls"]["Screenshot"] == 1
    assert stats["per_tool_result_chars"]["Read"] == 40
    assert stats["per_tool_result_chars"]["Bash"] == 80


def test_image_dimensions_and_vision_tokens(fixture_jsonl):
    stats = token_report.parse_transcript(str(fixture_jsonl))

    assert stats["n_images"] == 1
    assert stats["image_tokens_unknown_count"] == 0
    expected_vision_tokens = (100 * 50) / 750.0
    assert stats["image_tokens_estimated"] == pytest.approx(expected_vision_tokens)
    assert stats["per_tool_image_tokens"]["Screenshot"] == pytest.approx(expected_vision_tokens)


def test_context_growth_quartiles(fixture_jsonl):
    stats = token_report.parse_transcript(str(fixture_jsonl))

    # turn_context = input_tokens + cache_read_input_tokens per assistant turn
    assert stats["turn_context"] == [100, 250, 400, 550]
    early = token_report.quartile_avg(stats["turn_context"], take_first=True)
    late = token_report.quartile_avg(stats["turn_context"], take_first=False)
    assert early == 100
    assert late == 550


def test_png_dimensions_helper():
    b64 = _png_header_b64(640, 480)
    assert token_report.png_dimensions(b64) == (640, 480)
    assert token_report.png_dimensions("not-a-png-at-all") is None


def test_cli_runs_end_to_end(fixture_jsonl):
    result = subprocess.run(
        [sys.executable, str(SCRIPT), str(fixture_jsonl)],
        check=True, capture_output=True, text=True,
    )
    assert "COMBINED SUMMARY" not in result.stdout  # single file: no combined section
    assert "context growth" in result.stdout
    assert "image cost" in result.stdout


def test_cli_combined_summary_with_two_files(fixture_jsonl, tmp_path):
    second = tmp_path / "fixture2.jsonl"
    second.write_text(fixture_jsonl.read_text())
    result = subprocess.run(
        [sys.executable, str(SCRIPT), str(fixture_jsonl), str(second)],
        check=True, capture_output=True, text=True,
    )
    assert "COMBINED SUMMARY" in result.stdout
