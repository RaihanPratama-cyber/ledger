"""HTML audit report: turns the JSONL audit log into a readable page."""

from __future__ import annotations

import html
import json

ROW_COLORS = {
    "CLASSIFY": "#e8f0fe", "ROUTE": "#fef7e0", "ACT": "#e6f4ea",
    "OVERRIDE": "#fce8e6", "UNDO": "#f3e8fd", "KILL_SWITCH": "#fce8e6",
}


def render_report(entries: list[dict], title: str = "Ledger — Audit Report") -> str:
    rows = []
    for e in entries:
        detail = html.escape(json.dumps(e["details"], ensure_ascii=False))
        color = ROW_COLORS.get(e["type"], "#ffffff")
        rows.append(
            f'<tr style="background:{color}"><td>{e["seq"]}</td>'
            f'<td>{html.escape(e["ts"])}</td><td><b>{e["type"]}</b></td>'
            f'<td style="font-family:monospace;font-size:12px">{detail}</td>'
            f'<td style="font-family:monospace;font-size:11px">'
            f'{e["hash"][:12]}…</td></tr>'
        )
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>{html.escape(title)}</title>
<style>body{{font-family:sans-serif;margin:24px}}table{{border-collapse:collapse;width:100%}}
th,td{{border:1px solid #ccc;padding:6px 8px;text-align:left;vertical-align:top}}
th{{background:#222;color:#fff}}</style></head>
<body><h1>{html.escape(title)}</h1>
<p>Every decision the agent made, in order, with a hash chain linking
each entry to the previous one. Edit any line and the chain breaks.</p>
<table><tr><th>#</th><th>Time (UTC)</th><th>Decision</th><th>Details</th><th>Hash</th></tr>
{''.join(rows)}
</table></body></html>"""


def build_report(log_path: str, out_path: str) -> int:
    entries = []
    with open(log_path, encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                entries.append(json.loads(line))
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(render_report(entries))
    return len(entries)
