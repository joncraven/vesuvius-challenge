# Vesuvius Content status page

`index.html` is the single source of truth for **what is happening in Vesuvius Content** (campaign objective and milestones toward prize filings, in flight, gate progress, awaiting human input). Bookmark:

`file:///path/to/vesuvius-challenge/campaign/index.html`

Link that path from the project-root `README.md` so a new contributor can find it. Do not treat kanban comments or worktree HTML as current.

## When to re-extract

Edit `campaign/_data/action-items.json` (there is no extractor script) after:

- any gate transition (open / close / requalify / Owner decision on G1–G7)
- any new action item, or a status/owner/due/blocker change (A*, F*, H*)
- any Vesuvius-tagged card created for human input or compute priority

Then rebuild. Never hand-edit `index.html`.

## Rebuild `index.html`

The baker reads `_data/action-items.json` (tracked on `vesuvius-challenge` `main` as of `8e130a8`). From the human checkout `/path/to/vesuvius-challenge`:

```
python3 campaign/build_index.py
```

Writes `campaign/index.html`. Optional flags: `--data PATH --out PATH`.

```
python3 -c "import json; json.load(open('campaign/_data/action-items.json'))"
python3 campaign/build_index.py
```

Open the bookmark (`file://`). Land `campaign/index.html` on `vesuvius-challenge` `main`.

## Human-input checklist (before bake)

The Awaiting Human Input section is **`gate_progress.remaining` plus `action_items` with `status: awaiting-human`**. Keep `gates[]` and `human_input_items[]` in sync with those.

- [ ] Closed gates moved from `gate_progress.remaining` to `completed`; counts match arrays
- [ ] Each remaining gate has `id`, `title`, `owner`, `ask`, `due`, `if_silent_default`, and `remaining_detail`
- [ ] Matching `human_input_items` (H*) resolution/status; do not leave UNRESOLVED if the gate is completed
- [ ] Each `awaiting-human` action has owner, due, description, `gate_dependencies`
- [ ] Status enum only: `in-flight` | `blocked` | `done` | `awaiting-human`
- [ ] `meta.extraction.counts` match the arrays
- [ ] New human-input or compute-priority cards tagged `vesuvius` on the board; store the id as `kanban_card`
