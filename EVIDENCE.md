# Evidence — recorded runs for release 0.1.0 (2026-12-17, AEST)

Machine: macOS 27.2 (arm64). Python 3.14.9 in the `uv` venv; the test suite also run under 3.11.15.
`uv 0.11.27`, `gitleaks 8.30.1`. Nothing here is a prediction: each line is output from the run.

| check | command | recorded output |
|---|---|---|
| install + tests | `uv venv && uv pip install -e '.[dev]' && uv run pytest -q` | `25 passed in 0.86s` |
| tests on 3.11 | `PYTHONPATH=src ~/.hermes/hermes-agent/venv/bin/python3 -m pytest -q` | `25 passed in 0.82s` |
| clean-clone install | `git clone <repo> /tmp/leg-clone && cd /tmp/leg-clone && uv venv && uv pip install -e '.[dev]' && uv run pytest -q` | `25 passed in 0.88s` |
| secrets (working tree) | `gitleaks dir .` | `scanned ~241 KB … no leaks found` (exit 0) |
| secrets (history) | `gitleaks git .` | `2 commits scanned … no leaks found` |
| private strings | `grep -rnE '<home-dir>|travops|vaultw|\.hermes' . --exclude-dir={.git,.venv}` (literal redacted here) | 0 lines |
| demo | `uv run python -m evalgate.design --claim examples/vendor_claim.json` | `CLAIM REFUSED — n=3 pairs: floor p_min 0.25; n*=31 for 80% power`, exit 1 |
| demo without install | `PYTHONPATH=src python3 -m evalgate.design --claim examples/vendor_claim.json` | same line, exit 1 |
| author identity in history | `git log --format='%an %ae' \| sort -u` | one line, noreply address only |

## Negative controls (each check was watched failing)

- **Floor tests can fail.** Changing `floor_ok = p_min < threshold` to `floor_ok = True` in
  `design.py` → `6 failed, 19 passed`; reverted → `25 passed`.
- **gitleaks finds a planted token.** A scratch file containing a synthetic high-entropy
  GitHub-PAT-shaped string → `leaks found: 1`, exit 1; file removed → exit 0. (A low-entropy
  `ghp_` + repeated-character string was *not* flagged; the rule set needs entropy.)
- **The path grep finds a planted path.** A scratch file containing the author's home-directory path
  → grep matched it (2 hits incl. a `.pyc`); file removed → 0 lines.

## Notes

- `.pyc` files embed the absolute build path in `co_filename`; `__pycache__/` is gitignored and no
  `.pyc` is committed (`git status --short` clean).
- `gitleaks` 8.30.1 has no `--exclude-path` flag; the hidden `.venv` is not scanned by `gitleaks dir`.
