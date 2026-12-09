#!/usr/bin/env python3
"""Bake vesuvius/index.html from _data/action-items.json (file://-safe, no CDN)."""

from __future__ import annotations

import argparse
import html
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
DEFAULT_DATA = HERE / "_data" / "action-items.json"
DEFAULT_OUT = HERE / "index.html"
PARIS = ZoneInfo("Europe/Paris")

STATUS_LABEL = {
    "in-flight": "In flight",
    "blocked": "Blocked",
    "done": "Done",
    "awaiting-human": "Awaiting human",
    "not-started": "Not started",
}


def esc(value: object) -> str:
    if value is None:
        return ""
    return html.escape(str(value), quote=True)


def gate_display_status(gate: dict, progress: dict) -> str:
    gid = gate.get("id")
    if gid in (progress.get("completed") or []):
        return "done"
    remaining = progress.get("remaining_detail") or {}
    if gid in remaining:
        detail = remaining[gid].lower()
        if "requalif" in detail:
            return "awaiting-human"
        if "todo" in detail or "human" in detail:
            return "awaiting-human"
    return gate.get("status") or "awaiting-human"


def human_unresolved(data: dict) -> list[dict]:
    """Gates/actions that still need a human decision (prefer progress over stale enums)."""
    progress = data.get("gate_progress") or {}
    remaining = progress.get("remaining") or []
    remaining_detail = progress.get("remaining_detail") or {}
    gates_by_id = {g["id"]: g for g in data.get("gates") or []}
    items: list[dict] = []
    for gid in remaining:
        gate = gates_by_id.get(gid, {"id": gid, "title": gid})
        items.append(
            {
                "id": gid,
                "title": gate.get("title") or gid,
                "owner": gate.get("owner") or "Owner (human)",
                "ask": gate.get("ask") or remaining_detail.get(gid, ""),
                "detail": remaining_detail.get(gid, ""),
                "decision": gate.get("decision_2026_12_04") or "",
                "if_silent_default": gate.get("if_silent_default") or "",
                "due": gate.get("due") or "",
                "kanban_card": gate.get("kanban_card") or "",
            }
        )
    for action in data.get("action_items") or []:
        if action.get("status") != "awaiting-human":
            continue
        items.append(
            {
                "id": action.get("id"),
                "title": action.get("title") or "",
                "owner": action.get("owner") or "",
                "ask": action.get("description") or "",
                "detail": "Action still waiting on a human (not a gate).",
                "decision": "",
                "if_silent_default": "",
                "due": action.get("due") or "",
                "kanban_card": action.get("kanban_card") or "",
            }
        )
    return items


def active_actions(data: dict) -> list[dict]:
    rows = []
    for action in data.get("action_items") or []:
        status = action.get("status")
        if status == "done":
            continue
        rows.append(action)
    order = {"in-flight": 0, "blocked": 1, "awaiting-human": 2}
    rows.sort(key=lambda a: (order.get(a.get("status"), 9), a.get("id") or ""))
    return rows


def fmt_due(value: object) -> str:
    if not value:
        return "—"
    return str(value)


def gates_cell(action: dict) -> str:
    deps = action.get("gate_dependencies") or []
    if not deps:
        return '<span class="muted">none</span>'
    return " ".join(f'<span class="chip">{esc(g)}</span>' for g in deps)


def note_of(action: dict) -> str:
    bits = []
    if action.get("kanban_card"):
        bits.append(f"card {action['kanban_card']}")
    if action.get("note"):
        bits.append(str(action["note"]))
    if action.get("blocked_by"):
        bits.append(f"Blocked by {action['blocked_by']}")
    return " ".join(bits)


def build_html(data: dict, built_at: datetime) -> str:
    meta = data.get("meta") or {}
    extraction = meta.get("extraction") or {}
    progress = data.get("gate_progress") or {}
    gates = data.get("gates") or []
    actions = active_actions(data)
    waiting = human_unresolved(data)

    extracted_at = extraction.get("extracted_at") or ""
    built_stamp = built_at.strftime("%Y-%m-%d %H:%M %Z")
    completed = progress.get("completed") or []
    remaining = progress.get("remaining") or []
    completed_count = progress.get("completed_count", len(completed))
    remaining_count = progress.get("remaining_count", len(remaining))
    total_gates = progress.get("gates_total") or len(gates) or 1
    pct = int(round(100 * completed_count / total_gates)) if total_gates else 0

    in_flight_n = sum(1 for a in actions if a.get("status") == "in-flight")
    blocked_n = sum(1 for a in actions if a.get("status") == "blocked")
    wait_n = len(waiting)

    campaign = data.get("campaign") or {}
    campaign_html = ""
    if campaign:
        objective = campaign.get("objective") or ""
        invariant = campaign.get("invariant") or ""
        volume = campaign.get("volume") or ""
        prizes = campaign.get("prizes") or []
        prize_bits = " · ".join(str(p) for p in prizes) if prizes else ""
        ms_rows = []
        for m in campaign.get("milestones") or []:
            st = m.get("status") or "not-started"
            note = m.get("note") or ""
            card = m.get("kanban_card") or ""
            extra = " ".join(
                x
                for x in (
                    f"card {card}" if card else "",
                    note,
                )
                if x
            )
            extra_html = f'<div class="row-note">{esc(extra)}</div>' if extra else ""
            ms_rows.append(
                f"""
            <tr>
              <td class="mono">{esc(m.get("id"))}</td>
              <td>
                <div class="title-cell">{esc(m.get("title"))}</div>
                {extra_html}
              </td>
              <td><span class="badge badge-{esc(st)}">{esc(STATUS_LABEL.get(st, st))}</span></td>
              <td class="nowrap">{esc(m.get("window") or "—")}</td>
              <td>{esc(m.get("exit") or "")}</td>
            </tr>"""
            )
        if not ms_rows:
            ms_rows.append('<tr><td colspan="5" class="muted">No milestones recorded.</td></tr>')
        campaign_html = f"""
    <section id="campaign" aria-labelledby="campaign-h">
      <h2 id="campaign-h">Objective &amp; milestones</h2>
      <p class="title-cell">{esc(objective)}</p>
      <p class="muted">{esc(prize_bits)}</p>
      <p class="muted">Volume {esc(volume)}. {esc(invariant)}</p>
      <table>
        <thead>
          <tr>
            <th>Phase</th>
            <th>Milestone</th>
            <th>Status</th>
            <th>Window</th>
            <th>Exit</th>
          </tr>
        </thead>
        <tbody>
          {''.join(ms_rows)}
        </tbody>
      </table>
    </section>
"""

    action_rows = []
    for a in actions:
        status = a.get("status") or ""
        note = note_of(a)
        note_html = f'<div class="row-note">{esc(note)}</div>' if note else ""
        action_rows.append(
            f"""
            <tr>
              <td class="mono">{esc(a.get("id"))}</td>
              <td>
                <div class="title-cell">{esc(a.get("title"))}</div>
                {note_html}
              </td>
              <td><span class="badge badge-{esc(status)}">{esc(STATUS_LABEL.get(status, status))}</span></td>
              <td>{esc(a.get("owner") or "—")}</td>
              <td class="nowrap">{esc(fmt_due(a.get("due")))}</td>
              <td>{gates_cell(a)}</td>
            </tr>"""
        )
    if not action_rows:
        action_rows.append(
            '<tr><td colspan="6" class="muted">No active actions.</td></tr>'
        )

    gate_cards = []
    remaining_detail = progress.get("remaining_detail") or {}
    for gate in gates:
        gid = gate.get("id")
        st = gate_display_status(gate, progress)
        done = st == "done"
        detail = remaining_detail.get(gid) or gate.get("decision_2026_12_04") or ""
        if gate.get("kanban_card"):
            detail = (detail + " · " if detail else "") + f"card {gate['kanban_card']}"
        counts = "completed" if done else "remaining"
        gate_cards.append(
            f"""
            <tr class="{'gate-done' if done else 'gate-open'}">
              <td class="mono">{esc(gid)}</td>
              <td>
                <div class="title-cell">{esc(gate.get("title"))}</div>
                <div class="row-note">{esc(detail)}</div>
              </td>
              <td><span class="badge badge-{esc(st)}">{esc(STATUS_LABEL.get(st, st))}</span></td>
              <td class="nowrap">{counts}</td>
            </tr>"""
        )

    wait_items = []
    for item in waiting:
        silent = item.get("if_silent_default")
        silent_html = (
            f'<p class="silent">If silent: {esc(silent)}</p>' if silent else ""
        )
        due = item.get("due")
        due_html = f'<span class="nowrap">Due {esc(due)}</span>' if due else ""
        extra = item.get("decision") or item.get("detail") or ""
        card = item.get("kanban_card") or ""
        card_html = f'<span class="chip">{esc(card)}</span>' if card else ""
        wait_items.append(
            f"""
            <li>
              <div class="wait-head">
                <span class="mono">{esc(item.get("id"))}</span>
                <strong>{esc(item.get("title"))}</strong>
                {card_html}
                {due_html}
              </div>
              {silent_html}
              <p class="muted">{esc(extra)}</p>
            </li>"""
        )
    if not wait_items:
        wait_items.append("<li class='muted'>Nothing waiting on a human.</li>")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Vesuvius Content — status</title>
  <style>
    :root {{
      --bg: #16110e;
      --bg-2: #201914;
      --ink: #f4ece3;
      --muted: #b7a593;
      --line: #3a2e24;
      --lava: #c45c26;
      --amber: #d4a017;
      --olive: #6b8f71;
      --clay: #c44c3a;
      --card: #241c16;
      --callout: #2a1a12;
    }}
    * {{ box-sizing: border-box; }}
    html, body {{ margin: 0; padding: 0; background: var(--bg); color: var(--ink); }}
    body {{
      font-family: "Avenir Next", "Segoe UI", sans-serif;
      font-size: 15px;
      line-height: 1.45;
    }}
    h1, h2, h3 {{
      font-family: "Iowan Old Style", Palatino, "Palatino Linotype", Georgia, serif;
      font-weight: 600;
      letter-spacing: 0.01em;
      margin: 0;
    }}
    .wrap {{
      width: min(1400px, calc(100% - 48px));
      margin: 0 auto;
      padding: 20px 0 32px;
    }}
    header.mast {{
      display: flex;
      justify-content: space-between;
      align-items: flex-end;
      gap: 24px;
      padding-bottom: 12px;
    }}
    header.mast p {{ margin: 6px 0 0; color: var(--muted); font-size: 13px; }}
    .kicker {{
      text-transform: uppercase;
      letter-spacing: 0.14em;
      font-size: 11px;
      color: var(--lava);
      margin-bottom: 6px;
    }}
    .stamp {{
      text-align: right;
      color: var(--muted);
      font-size: 13px;
    }}
    .stamp time {{ color: var(--ink); font-variant-numeric: tabular-nums; }}
    .stats {{
      display: flex;
      gap: 18px;
      margin-top: 8px;
      justify-content: flex-end;
    }}
    .stat {{
      border: 1px solid var(--line);
      background: var(--card);
      padding: 8px 12px;
      min-width: 92px;
    }}
    .stat b {{ display: block; font-size: 20px; font-variant-numeric: tabular-nums; }}
    .stat span {{ color: var(--muted); font-size: 11px; text-transform: uppercase; letter-spacing: 0.08em; }}
    .layout {{
      display: grid;
      grid-template-columns: minmax(0, 1.55fr) minmax(320px, 0.9fr);
      gap: 22px;
      align-items: start;
    }}
    section {{
      background: var(--bg-2);
      border: 1px solid var(--line);
      padding: 18px 18px 8px;
    }}
    section h2 {{
      font-size: 20px;
      margin-bottom: 12px;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 14px;
    }}
    th {{
      text-align: left;
      font-size: 11px;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: var(--muted);
      font-weight: 600;
      padding: 8px 8px 8px 0;
      border-bottom: 1px solid var(--line);
    }}
    td {{
      padding: 7px 8px 7px 0;
      border-bottom: 1px solid var(--line);
      vertical-align: top;
    }}
    .title-cell {{ font-weight: 600; }}
    .row-note {{ color: var(--muted); font-size: 12px; margin-top: 4px; }}
    .mono {{ font-family: "SF Mono", Menlo, Consolas, monospace; font-size: 12px; }}
    .nowrap {{ white-space: nowrap; }}
    .muted {{ color: var(--muted); }}
    .badge {{
      display: inline-block;
      padding: 2px 8px;
      font-size: 11px;
      letter-spacing: 0.04em;
      text-transform: uppercase;
      border: 1px solid var(--line);
      font-weight: 600;
    }}
    .badge-in-flight {{ color: #1a1408; background: var(--amber); border-color: var(--amber); }}
    .badge-blocked {{ color: #fff; background: var(--clay); border-color: var(--clay); }}
    .badge-done {{ color: #102012; background: var(--olive); border-color: var(--olive); }}
    .badge-awaiting-human {{ color: #fff; background: var(--lava); border-color: var(--lava); }}
    .badge-not-started {{ color: var(--muted); background: transparent; border-color: var(--line); }}
    #campaign {{ margin-bottom: 22px; }}
    #campaign > p {{ margin: 0 0 8px; }}
    .chip {{
      display: inline-block;
      border: 1px solid var(--line);
      padding: 0 6px;
      font-family: "SF Mono", Menlo, Consolas, monospace;
      font-size: 11px;
      margin: 0 4px 4px 0;
    }}
    .progress-head {{
      display: flex;
      justify-content: space-between;
      align-items: baseline;
      gap: 12px;
      margin-bottom: 10px;
    }}
    .bar {{
      height: 8px;
      background: #3a2c22;
      margin-bottom: 10px;
    }}
    .bar > i {{
      display: block;
      height: 100%;
      width: {pct}%;
      background: var(--olive);
    }}
    .gate-done {{ opacity: 0.78; }}
    .callout {{
      background: var(--callout);
      border: 1px solid var(--lava);
      padding: 12px 14px 4px;
      margin-top: 14px;
    }}
    .callout h2 {{ color: #f3d3c0; margin-bottom: 8px; }}
    .callout ol {{ margin: 0 0 8px; padding-left: 18px; }}
    .callout li {{ margin-bottom: 8px; }}
    .callout p {{ margin: 2px 0 0; }}
    .wait-head {{
      display: flex;
      gap: 10px;
      align-items: baseline;
      flex-wrap: wrap;
    }}
    .wait-head strong {{ font-size: 15px; }}
    .silent {{ font-size: 12px; color: #e7c3a8; margin: 4px 0; }}
    footer.legend {{
      margin: 0 0 16px;
      padding: 10px 0 14px;
      border-top: 1px solid var(--line);
      border-bottom: 1px solid var(--line);
      display: flex;
      flex-wrap: wrap;
      gap: 10px 18px;
      align-items: center;
      color: var(--muted);
      font-size: 12px;
    }}
    footer.legend .swatch {{
      display: inline-flex;
      align-items: center;
      gap: 8px;
    }}
    @media (max-width: 980px) {{
      .layout {{ grid-template-columns: 1fr; }}
      header.mast, .stats {{ flex-direction: column; align-items: flex-start; }}
      .stamp, .stats {{ text-align: left; }}
    }}
  </style>
</head>
<body>
  <div class="wrap">
    <header class="mast">
      <div>
        <div class="kicker">Status</div>
        <h1>Vesuvius Content</h1>
        <p>Win Vesuvius Challenge prizes. Campaign milestones, actions in flight, gate progress, and items waiting on a human.</p>
      </div>
      <div class="stamp">
        <div>Last updated <time datetime="{esc(built_at.isoformat())}">{esc(built_stamp)}</time></div>
        <div>Catalog extracted {esc(extracted_at)} · baked from _data/action-items.json</div>
        <div class="stats">
          <div class="stat"><b>{in_flight_n}</b><span>In flight</span></div>
          <div class="stat"><b>{blocked_n}</b><span>Blocked</span></div>
          <div class="stat"><b>{wait_n}</b><span>Human</span></div>
          <div class="stat"><b>{completed_count}/{total_gates}</b><span>Gates done</span></div>
        </div>
      </div>
    </header>

    <footer class="legend" id="legend">
      <span>Status colours</span>
      <span class="swatch"><span class="badge badge-in-flight">In flight</span> scheduled, not finished</span>
      <span class="swatch"><span class="badge badge-blocked">Blocked</span> unmet precondition</span>
      <span class="swatch"><span class="badge badge-awaiting-human">Awaiting human</span> owner decision</span>
      <span class="swatch"><span class="badge badge-done">Done</span> closed or greenlit</span>
      <span class="swatch"><span class="badge badge-not-started">Not started</span> later phase</span>
    </footer>

    {campaign_html}

    <div class="layout">
      <section id="in-flight" aria-labelledby="in-flight-h">
        <h2 id="in-flight-h">In Flight</h2>
        <table>
          <thead>
            <tr>
              <th>ID</th>
              <th>Action</th>
              <th>Status</th>
              <th>Owner</th>
              <th>Due</th>
              <th>Gates</th>
            </tr>
          </thead>
          <tbody>
            {''.join(action_rows)}
          </tbody>
        </table>
      </section>

      <div>
        <section id="progress" aria-labelledby="progress-h">
          <div class="progress-head">
            <h2 id="progress-h">Progress</h2>
            <span class="muted">{esc(completed_count)} completed · {esc(remaining_count)} remaining</span>
          </div>
          <div class="bar" aria-hidden="true"><i></i></div>
          <table>
            <thead>
              <tr>
                <th>Gate</th>
                <th>Item</th>
                <th>Status</th>
                <th>Count</th>
              </tr>
            </thead>
            <tbody>
              {''.join(gate_cards)}
            </tbody>
          </table>
        </section>

        <aside class="callout" id="awaiting-human" aria-labelledby="awaiting-h">
          <h2 id="awaiting-h">Awaiting Human Input</h2>
          <ol>
            {''.join(wait_items)}
          </ol>
        </aside>
      </div>
    </div>
  </div>
</body>
</html>
"""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    data = json.loads(args.data.read_text(encoding="utf-8"))
    built_at = datetime.now(tz=PARIS)
    html_out = build_html(data, built_at)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(html_out, encoding="utf-8")
    print(f"wrote {args.out} ({len(html_out)} bytes) from {args.data}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
