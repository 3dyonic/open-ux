# Scripts (contributors)

Catalog and repo maintenance; **not** offered to agents. Agents use **`Open-UX:*` MCP tools** plus optional LLM local **`open-ux rank-pack`** (`pip install open-ux`); see [`helpers/README.md`](../helpers/README.md).

| Script | Role |
| --- | --- |
| `apply_component_stamps.py` | Stamp Card/cite `component[]` from `component_stamps.json` |
| `component_stamps.json` | Stamp manifest (Card + cite → component ids) |
| `apply_cite_hints.py` | Apply cite `hints[]` from `cite_hints.json` |
| `cite_hints.json` | Cite hints manifest (host scan extras only) |
| `apply_stamped_catalog.py` | Apply stamped catalog generation |
| `apply_rule_names.py` | Rule name normalization |
| `split_rules.py` | Split bundled rule files |
| `fold_same_claim_rules.py` | Fold duplicate claims |
| `check_rationale_sources.py` | Check rationale passages and licenses against the live papers (network) |
| `drop_apple_nng_primary.py` | Source cleanup |

Run from repo root after `pip install -e "packages/mcp[dev]"`.

## Plugin manifests (agents)

| Script | Role |
| --- | --- |
| `validate-cursor-plugin.mjs` | Cursor marketplace + `.cursor-plugin/plugin.json` (adapted from [cursor/plugin-template](https://github.com/cursor/plugin-template)); `--strict` fails on warnings |

Claude: `claude plugin validate . --strict` and `claude plugin validate ./clients/plugin --strict`. Both run in CI (`.github/workflows/test.yml`).
