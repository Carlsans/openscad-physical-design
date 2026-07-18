#!/usr/bin/env python3
"""
token_report.py -- aggregate token-usage report for Claude Code JSONL
session transcripts (main session transcripts and subagent transcripts
share the same schema).

Usage:
    token_report.py <transcript.jsonl> [more.jsonl ...]

Prints a compact per-file report plus a combined summary. Reads each file
line by line with stdlib json only -- never loads whole-file text into a
single string, never prints message content. All numbers below are
aggregate counts; no conversation text is ever emitted.

Schema notes (discovered by inspecting real transcripts programmatically):
  - Each line is one JSON object with a "type": "user" | "assistant" | ...
  - Assistant messages carry message.usage: input_tokens, output_tokens,
    cache_creation_input_tokens, cache_read_input_tokens.
  - Assistant message.content is a list of blocks; tool calls are
    {"type": "tool_use", "id": ..., "name": ..., "input": ...}.
  - User messages carry the corresponding results:
    {"type": "tool_result", "tool_use_id": ..., "content": ...} where
    content is either a string, or a list of blocks
    ({"type": "text", "text": ...} or {"type": "image", "source":
    {"media_type": "image/png", "data": <base64>}}).

Heuristics used (clearly labeled in the output):
  - Tool-result text size: len(chars) / 4 as an approximate token count.
  - Image vision-token cost: real pixel width x height (decoded from the
    PNG header of the first 24 bytes only -- NOT the full image, so this
    never touches actual pixel data) divided by 750, per Anthropic's
    published image-tokenizing rule of thumb. Falls back to "count only"
    if dimensions can't be recovered (e.g. non-PNG image).
"""

import argparse
import base64
import json
import sys
from collections import defaultdict


def png_dimensions(b64data):
    """Decode only the first 24 bytes of a base64 PNG to recover width/height
    from the IHDR chunk, without decoding (or touching) the rest of the
    image payload."""
    try:
        prefix = b64data[:32]
        pad = len(prefix) % 4
        if pad:
            prefix += "=" * (4 - pad)
        raw = base64.b64decode(prefix, validate=False)
        if len(raw) >= 24 and raw[:8] == b"\x89PNG\r\n\x1a\n":
            width = int.from_bytes(raw[16:20], "big")
            height = int.from_bytes(raw[20:24], "big")
            return width, height
    except Exception:
        pass
    return None


def content_text_len(item):
    """Character length of a tool_result content item's textual payload,
    or None if it isn't textual (e.g. an image)."""
    if isinstance(item, str):
        return len(item)
    if isinstance(item, dict):
        if item.get("type") == "text":
            return len(item.get("text") or "")
        if item.get("type") == "tool_reference":
            # small structured pointer, not conversation text
            return len(json.dumps(item.get("input", {})))
    return None


def parse_transcript(path):
    stats = {
        "path": path,
        "parse_errors": 0,
        "n_lines": 0,
        "n_assistant": 0,
        "n_user": 0,
        "output_tokens": 0,
        "input_tokens": 0,
        "cache_creation_input_tokens": 0,
        "cache_read_input_tokens": 0,
        "per_tool_calls": defaultdict(int),
        "per_tool_result_chars": defaultdict(int),
        "per_tool_image_tokens": defaultdict(int),
        "per_tool_image_count": defaultdict(int),
        "n_images": 0,
        "image_tokens_estimated": 0,
        "image_tokens_unknown_count": 0,
        "turn_context": [],  # (input_tokens + cache_read_input_tokens) per assistant turn, in order
    }

    tool_use_id_to_name = {}

    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            stats["n_lines"] += 1
            try:
                obj = json.loads(line)
            except Exception:
                stats["parse_errors"] += 1
                continue
            if not isinstance(obj, dict):
                continue

            msg_type = obj.get("type")
            msg = obj.get("message")

            if msg_type == "assistant" and isinstance(msg, dict):
                stats["n_assistant"] += 1
                usage = msg.get("usage") or {}
                out_tok = usage.get("output_tokens") or 0
                in_tok = usage.get("input_tokens") or 0
                cache_creation = usage.get("cache_creation_input_tokens") or 0
                cache_read = usage.get("cache_read_input_tokens") or 0
                stats["output_tokens"] += out_tok
                stats["input_tokens"] += in_tok
                stats["cache_creation_input_tokens"] += cache_creation
                stats["cache_read_input_tokens"] += cache_read
                stats["turn_context"].append(in_tok + cache_read)

                content = msg.get("content")
                if isinstance(content, list):
                    for block in content:
                        if not isinstance(block, dict):
                            continue
                        if block.get("type") == "tool_use":
                            tid = block.get("id")
                            name = block.get("name") or "unknown"
                            if tid:
                                tool_use_id_to_name[tid] = name
                            stats["per_tool_calls"][name] += 1

            elif msg_type == "user" and isinstance(msg, dict):
                stats["n_user"] += 1
                content = msg.get("content")
                if isinstance(content, list):
                    for block in content:
                        if not isinstance(block, dict):
                            continue
                        if block.get("type") != "tool_result":
                            continue
                        tid = block.get("tool_use_id")
                        tool_name = tool_use_id_to_name.get(tid, "unknown")
                        tr_content = block.get("content")

                        items = tr_content if isinstance(tr_content, list) else [tr_content]
                        for item in items:
                            if isinstance(item, dict) and item.get("type") == "image":
                                stats["n_images"] += 1
                                stats["per_tool_image_count"][tool_name] += 1
                                src = item.get("source") or {}
                                data = src.get("data")
                                dims = png_dimensions(data) if data else None
                                if dims:
                                    w, h = dims
                                    vision_tokens = (w * h) / 750.0
                                    stats["image_tokens_estimated"] += vision_tokens
                                    stats["per_tool_image_tokens"][tool_name] += vision_tokens
                                else:
                                    stats["image_tokens_unknown_count"] += 1
                                continue
                            n = content_text_len(item)
                            if n is not None:
                                stats["per_tool_result_chars"][tool_name] += n

    return stats


def fmt_int(n):
    return f"{int(n):,}"


def quartile_avg(seq, take_first):
    if not seq:
        return 0.0
    q = max(1, len(seq) // 4)
    window = seq[:q] if take_first else seq[-q:]
    return sum(window) / len(window)


def print_file_report(stats):
    print(f"\n=== {stats['path']} ===")
    print(f"lines: {fmt_int(stats['n_lines'])}  parse_errors: {stats['parse_errors']}")
    print(f"assistant turns: {fmt_int(stats['n_assistant'])}  user messages: {fmt_int(stats['n_user'])}")
    print("-- totals --")
    print(f"  output_tokens:              {fmt_int(stats['output_tokens'])}")
    print(f"  fresh input_tokens:         {fmt_int(stats['input_tokens'])}")
    print(f"  cache_creation_input_tokens:{fmt_int(stats['cache_creation_input_tokens'])}")
    print(f"  cache_read_input_tokens:    {fmt_int(stats['cache_read_input_tokens'])}")

    print("-- per-tool attribution (estimate: result chars/4) --")
    all_tools = set(stats["per_tool_calls"]) | set(stats["per_tool_result_chars"]) | set(stats["per_tool_image_tokens"])
    rows = []
    for name in all_tools:
        calls = stats["per_tool_calls"].get(name, 0)
        chars = stats["per_tool_result_chars"].get(name, 0)
        est_tokens_text = chars / 4.0
        img_tokens = stats["per_tool_image_tokens"].get(name, 0.0)
        total_est = est_tokens_text + img_tokens
        rows.append((total_est, name, calls, chars, est_tokens_text, img_tokens))
    rows.sort(reverse=True)
    for total_est, name, calls, chars, est_tokens_text, img_tokens in rows:
        extra = f"  (+{fmt_int(img_tokens)} est. vision tokens)" if img_tokens else ""
        print(f"  {name:<20} calls={calls:<5} result_chars={fmt_int(chars):<10} "
              f"est_tokens~={fmt_int(est_tokens_text)}{extra}")

    print("-- image cost (pixels/750 heuristic, dims from PNG header only) --")
    print(f"  image tool_results: {stats['n_images']}")
    print(f"  estimated vision tokens: {fmt_int(stats['image_tokens_estimated'])}")
    if stats["image_tokens_unknown_count"]:
        print(f"  ({stats['image_tokens_unknown_count']} images: dimensions not recoverable, count only)")

    print("-- context growth (avg fresh_input+cache_read per assistant turn) --")
    early = quartile_avg(stats["turn_context"], take_first=True)
    late = quartile_avg(stats["turn_context"], take_first=False)
    ratio = (late / early) if early else float("inf") if late else 0.0
    print(f"  early (first quartile of turns): {fmt_int(early)}")
    print(f"  late  (last quartile of turns):  {fmt_int(late)}")
    print(f"  late/early ratio: {ratio:.2f}x")


def print_combined(all_stats):
    print("\n=== COMBINED SUMMARY ===")
    totals = {
        "output_tokens": 0,
        "input_tokens": 0,
        "cache_creation_input_tokens": 0,
        "cache_read_input_tokens": 0,
        "n_assistant": 0,
        "n_user": 0,
        "n_images": 0,
        "image_tokens_estimated": 0.0,
    }
    per_tool_calls = defaultdict(int)
    per_tool_chars = defaultdict(int)
    per_tool_img_tokens = defaultdict(float)

    for s in all_stats:
        for k in ("output_tokens", "input_tokens", "cache_creation_input_tokens",
                   "cache_read_input_tokens", "n_assistant", "n_user", "n_images"):
            totals[k] += s[k]
        totals["image_tokens_estimated"] += s["image_tokens_estimated"]
        for name, c in s["per_tool_calls"].items():
            per_tool_calls[name] += c
        for name, c in s["per_tool_result_chars"].items():
            per_tool_chars[name] += c
        for name, c in s["per_tool_image_tokens"].items():
            per_tool_img_tokens[name] += c

    print(f"files combined: {len(all_stats)}")
    print(f"assistant turns: {fmt_int(totals['n_assistant'])}  user messages: {fmt_int(totals['n_user'])}")
    print("-- totals --")
    print(f"  output_tokens:              {fmt_int(totals['output_tokens'])}")
    print(f"  fresh input_tokens:         {fmt_int(totals['input_tokens'])}")
    print(f"  cache_creation_input_tokens:{fmt_int(totals['cache_creation_input_tokens'])}")
    print(f"  cache_read_input_tokens:    {fmt_int(totals['cache_read_input_tokens'])}")

    print("-- per-tool attribution across all files (estimate: result chars/4 + image vision tokens) --")
    all_tools = set(per_tool_calls) | set(per_tool_chars) | set(per_tool_img_tokens)
    rows = []
    for name in all_tools:
        calls = per_tool_calls.get(name, 0)
        chars = per_tool_chars.get(name, 0)
        img_tokens = per_tool_img_tokens.get(name, 0.0)
        total_est = chars / 4.0 + img_tokens
        rows.append((total_est, name, calls, chars, img_tokens))
    rows.sort(reverse=True)
    for total_est, name, calls, chars, img_tokens in rows:
        extra = f"  (+{fmt_int(img_tokens)} est. vision tokens)" if img_tokens else ""
        print(f"  {name:<20} calls={calls:<5} result_chars={fmt_int(chars):<10} "
              f"est_tokens~={fmt_int(total_est)}{extra}")

    print("-- image cost --")
    print(f"  total image tool_results: {fmt_int(totals['n_images'])}")
    print(f"  total estimated vision tokens: {fmt_int(totals['image_tokens_estimated'])}")

    print("-- context growth --")
    print("  (reported per-file above; files are separate sessions/agents so turn order")
    print("   isn't meaningfully combinable across them.)")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("paths", nargs="+", help="one or more JSONL transcript files")
    args = parser.parse_args()

    all_stats = []
    for path in args.paths:
        try:
            stats = parse_transcript(path)
        except FileNotFoundError:
            print(f"ERROR: not found: {path}", file=sys.stderr)
            continue
        all_stats.append(stats)
        print_file_report(stats)

    if len(all_stats) > 1:
        print_combined(all_stats)


if __name__ == "__main__":
    main()
