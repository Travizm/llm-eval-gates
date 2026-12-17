# Evidence — recorded runs for release 0.1.1 (2026-12-17, AEST)

Machine: macOS 27.2 (arm64). Python 3.14.9 in the default `uv` venv; the suite also run on 3.11.15.
`uv 0.11.27`, `gitleaks 8.30.1`. Nothing here is a prediction: each line is output from the run.

| check | command | recorded output |
|---|---|---|
| install + tests | `uv venv && uv pip install -e '.[dev]' && uv run pytest -q` | `32 passed in 1.22s` |
| tests on 3.11 | `uv run --python 3.11 pytest -q` | `32 passed in 1.20s` |
| clean-clone install | `git clone <repo> /tmp/leg-clone && cd /tmp/leg-clone && uv venv && uv pip install -e '.[dev]' && uv run pytest -q` | `32 passed in 1.39s` |
| secrets (working tree) | `gitleaks dir .` | `no leaks found` (exit 0) |
| secrets (history) | `gitleaks git .` | `no leaks found` |
| private strings | `grep -rnE` for four internal strings (home-directory path, internal repo name, vault CLI, tooling dir) | 0 lines |
| demo | `uv run python -m evalgate.design --claim examples/vendor_claim.json` | `CLAIM REFUSED — n=3 pairs: floor p_min 0.25; n*=31 for 80% power`, exit 1 |
| demo, realistic example | `python -m evalgate.design --claim examples/realistic_claim.json` | `CLAIM REFUSED — n=200 pairs: floor p_min 0.0; n*=9804 for 80% power`, exit 1 |
| demo without install | `PYTHONPATH=src python3 -m evalgate.design --claim examples/vendor_claim.json` | same line, exit 1 |
| author identity in history | `git log --format='%an %ae' \| sort -u` | one line, noreply address only |

## Negative controls (each check was watched failing)

- **Floor tests can fail.** Changing `floor_ok = p_min < threshold` to `floor_ok = True` in
  `design.py` → `8 failed, 24 passed`; reverted → `32 passed`.
- **gitleaks finds a planted token.** A scratch file containing a synthetic high-entropy
  GitHub-PAT-shaped string → `leaks found: 1`, exit 1; file removed → exit 0. (A low-entropy
  `ghp_` + repeated-character string was *not* flagged; the rule set needs entropy.)
- **The path grep finds a planted path.** A scratch file containing the author's home-directory path
  → grep matched it; file removed → 0 lines.

## Notes

- `.pyc` files embed the absolute build path in `co_filename`; `__pycache__/` is gitignored and no
  `.pyc` is committed (`git status --short` clean).
- `gitleaks` 8.30.1 has no `--exclude-path` flag; the hidden `.venv` is not scanned by `gitleaks dir`.
