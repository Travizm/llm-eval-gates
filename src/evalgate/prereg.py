"""prereg — git-stamp a pre-registration (D0) or amendment before the run.

A sha256 sidecar proves a file's content; only a git commit proves *when* that content existed.
`stamp()` checks (or writes) the sidecar, commits only the named files (a pathspec commit, so it is
safe in a working tree that holds other uncommitted work), re-computes the committed blob's sha256
against the sidecar, and appends a row to PREREG-LEDGER.md:

    | file | sha256 | commit | committed_at | mode |

Rules worth stating plainly: git timestamps are author-controlled (a commit can be back-dated), so
they evidence the ordering the author asserts, not priority. A ledger created after the fact marks
its rows `backfill-...`.

Usage:
  python -m evalgate.prereg D0-PREREGISTRATION.md
  python -m evalgate.prereg --verify
  python -m evalgate.prereg --ledger path/to/PREREG-LEDGER.md D0.md
"""
import argparse
import hashlib
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

HEADER = (
    "# Pre-registration ledger (git-stamped)\n\n"
    "Rule: a D0 or amendment is committed to git **before** the run it governs.\n"
    "The sha256 proves content; the commit timestamp carries the author's claimed time — git\n"
    "timestamps are author-controlled and are not evidence of priority.\n\n"
    "| file | sha256 | commit | committed_at | mode |\n|---|---|---|---|---|\n"
)


def run(*args, cwd=None, check=True):
    p = subprocess.run(args, cwd=cwd, capture_output=True, text=True, check=False)
    if check and p.returncode != 0:
        raise RuntimeError(f"{' '.join(args)}\n{p.stderr.strip()}")
    return p.stdout.strip()


def sha_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha_file(p: Path) -> str:
    return sha_bytes(Path(p).read_bytes())


def repo_root(cwd=None) -> Path:
    p = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=cwd or os.getcwd(),
                       capture_output=True, text=True, check=False)
    if p.returncode != 0:
        raise SystemExit("not inside a git repository")
    return Path(p.stdout.strip()).resolve()


def ensure_sidecar(p: Path) -> Path:
    """Return the sidecar path for p (existing, verified) or write <name>.sha256.

    Legacy sidecars are named <stem>.sha256; either name is accepted. Raises if an existing
    sidecar's hash differs from the file."""
    p = Path(p)
    h = sha_file(p)
    cands = [p.with_name(p.name + ".sha256"), p.with_name(p.stem + ".sha256")]
    for side in cands:
        if side.exists():
            toks = side.read_text().split()
            token = toks[0] if toks else ""
            if token != h:
                raise SystemExit(f"REFUSE: {p} sha256 {h[:12]}… != sidecar {token[:12]}… "
                                 f"(the file changed since its sidecar was written)")
            return side
    side = cands[0]
    side.write_text(f"{h}  {p.name}\n")
    print(f"wrote sidecar {side.name}")
    return side


def ledger_rows(ledger: Path):
    if not Path(ledger).exists():
        return []
    rows = []
    for line in Path(ledger).read_text().splitlines():
        if line.startswith("| ") and "sha256" not in line and "---" not in line:
            cells = [c.strip() for c in line.strip("|").split("|")]
            if len(cells) == 5:
                rows.append(cells)
    return rows


def append_ledger(ledger: Path, rows):
    ledger = Path(ledger)
    if not ledger.exists():
        ledger.write_text(HEADER)
    with ledger.open("a") as f:
        for r in rows:
            f.write("| " + " | ".join(r) + " |\n")


def _ledger_for(root: Path, ledger=None) -> Path:
    return Path(ledger) if ledger else root / "PREREG-LEDGER.md"


def stamp(files, mode=None, ledger=None, cwd=None):
    root = repo_root(cwd)
    if mode is None:
        mode = "pre-run " + datetime.now(UTC).strftime("%Y-%m-%d")
    rel = []
    for f in files:
        p = Path(f).resolve()
        if not p.is_file():
            raise SystemExit(f"not a file: {f}")
        side = ensure_sidecar(p)
        h = sha_file(p)
        r = p.relative_to(root).as_posix()
        rel.append((p, side, h, r))
    paths = [x[3] for x in rel] + [x[1].relative_to(root).as_posix() for x in rel]
    run("git", "add", "--", *paths, cwd=root)
    names = ", ".join(Path(x[3]).name for x in rel)
    msg = f"prereg: {names}" if len(rel) == 1 else f"prereg: {len(rel)} files"
    run("git", "commit", "-q", "-m", msg, "--", *paths, cwd=root)
    commit = run("git", "rev-parse", "HEAD", cwd=root)
    committed_at = run("git", "log", "-1", "--format=%cI", commit, cwd=root)
    got = set(run("git", "show", "--name-only", "--format=", commit, cwd=root).splitlines())
    if not got or not got.issubset(set(paths)):
        run("git", "reset", "--soft", "HEAD~1", cwd=root, check=False)
        raise SystemExit(f"REFUSE: commit carried paths outside the request: {sorted(got)}")
    rows = []
    for p, side, h, r in rel:
        blob = subprocess.run(["git", "show", f"{commit}:{r}"], cwd=root, capture_output=True, check=False).stdout
        if sha_bytes(blob) != h:
            raise SystemExit(f"REFUSE: committed blob of {r} does not match sidecar")
        rows.append([r, h, commit, committed_at, mode])
        print(f"[OK] {r} sha256 {h[:12]}… commit {commit[:12]} at {committed_at}")
    lp = _ledger_for(root, ledger)
    append_ledger(lp, rows)
    run("git", "add", "--", lp.relative_to(root).as_posix(), cwd=root)
    run("git", "commit", "-q", "-m", f"prereg ledger: {len(rows)} row(s)", "--",
        lp.relative_to(root).as_posix(), cwd=root)
    print(f"ledger: {lp} (+{len(rows)} rows, committed)")
    return 0


def verify(ledger=None, cwd=None):
    root = repo_root(cwd)
    lp = _ledger_for(root, ledger)
    rows = ledger_rows(lp)
    if not rows:
        print("ledger is empty")
        return 1
    bad = 0
    for r in rows:
        f, h, commit, at, mode = r
        blob = subprocess.run(["git", "show", f"{commit}:{f}"], cwd=root, capture_output=True, check=False).stdout
        ok = sha_bytes(blob) == h
        wp = root / f
        wok = wp.exists() and sha_file(wp) == h
        if not ok or not wok:
            bad += 1
        print(f"[{'OK ' if ok and wok else 'FAIL'}] {f} {h[:12]}… commit {commit[:12]} {at} ({mode})"
              f"{'' if ok else ' — commit blob mismatch'}{'' if wok else ' — working file differs'}")
    print(f"PREREG LEDGER: {'PASS' if bad == 0 else 'FAIL'} ({len(rows)} rows)")
    return 0 if bad == 0 else 1


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="python -m evalgate.prereg",
        description="git-stamp a pre-registration file (sha256 sidecar + commit + ledger row)")
    ap.add_argument("files", nargs="*")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--ledger", help="ledger path (default <git root>/PREREG-LEDGER.md)")
    ap.add_argument("--mode", help="free-text mode recorded in the ledger row (default 'pre-run <date>')")
    a = ap.parse_args(sys.argv[1:] if argv is None else argv)
    if a.verify:
        return verify(ledger=a.ledger)
    if not a.files:
        ap.error("give at least one file to stamp, or --verify")
    return stamp(a.files, mode=a.mode, ledger=a.ledger)


if __name__ == "__main__":
    sys.exit(main())
