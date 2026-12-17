"""Tests for evalgate.prereg — hermetic git repo per test (no host config, no global identity)."""
import subprocess
import sys

import pytest

from evalgate import prereg


@pytest.fixture
def gitrepo(tmp_path, monkeypatch):
    """A fresh repo with git fully isolated from host/user config and identity."""
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    monkeypatch.setenv("GIT_CONFIG_SYSTEM", "/dev/null")
    monkeypatch.setenv("GIT_AUTHOR_NAME", "Test")
    monkeypatch.setenv("GIT_AUTHOR_EMAIL", "test@example.invalid")
    monkeypatch.setenv("GIT_COMMITTER_NAME", "Test")
    monkeypatch.setenv("GIT_COMMITTER_EMAIL", "test@example.invalid")
    monkeypatch.chdir(tmp_path)
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=tmp_path, check=True)
    return tmp_path


def test_stamp_creates_sidecar_and_row(gitrepo):
    (gitrepo / "D0-TEST.md").write_text("frozen text\n")
    rc = prereg.stamp(["D0-TEST.md"])
    assert rc == 0
    h = prereg.sha_file(gitrepo / "D0-TEST.md")
    assert (gitrepo / "D0-TEST.md.sha256").read_text().split()[0] == h
    rows = prereg.ledger_rows(gitrepo / "PREREG-LEDGER.md")
    assert len(rows) == 1
    assert rows[0][0] == "D0-TEST.md" and rows[0][1] == h


def test_tamper_refused(gitrepo):
    p = gitrepo / "D0-TEST.md"
    p.write_text("frozen text\n")
    prereg.stamp(["D0-TEST.md"])
    p.write_text("tampered text\n")
    with pytest.raises(SystemExit) as e:
        prereg.ensure_sidecar(p)
    assert "REFUSE" in str(e.value)


def test_verify_fails_on_bad_row(gitrepo):
    lp = gitrepo / "PREREG-LEDGER.md"
    lp.write_text(prereg.HEADER +
                  "| D0-TEST.md | " + "0" * 64 + " | deadbeef | x | test |\n")
    assert prereg.verify() == 1


def test_commit_contains_only_named_paths(gitrepo):
    (gitrepo / "D0-TEST.md").write_text("frozen text\n")
    (gitrepo / "other.txt").write_text("untracked neighbour\n")
    prereg.stamp(["D0-TEST.md"])
    first = subprocess.run(["git", "rev-list", "--max-parents=0", "HEAD"], cwd=gitrepo,
                           capture_output=True, text=True, check=False).stdout.split()[0]
    # the commit before the ledger commit is the prereg commit (HEAD~1)
    names = subprocess.run(["git", "show", "--name-only", "--format=", "HEAD~1"], cwd=gitrepo,
                           capture_output=True, text=True, check=False).stdout.split()
    assert set(names) <= {"D0-TEST.md", "D0-TEST.md.sha256"}
    status = subprocess.run(["git", "status", "--porcelain"], cwd=gitrepo,
                            capture_output=True, text=True, check=False).stdout
    assert "?? other.txt" in status
    assert first  # sanity: initial commit exists


def test_prereg_cli_help():
    r = subprocess.run([sys.executable, "-m", "evalgate.prereg", "--help"],
                       capture_output=True, text=True, check=False)
    assert r.returncode == 0
    assert "--verify" in r.stdout


def test_legacy_stem_sidecar_is_stamped(gitrepo):
    p = gitrepo / "D0-TEST.md"
    p.write_text("frozen text\n")
    legacy = gitrepo / "D0-TEST.sha256"
    legacy.write_text(f"{prereg.sha_file(p)}  D0-TEST.md\n")
    rc = prereg.stamp(["D0-TEST.md"])
    assert rc == 0
    # the legacy sidecar was used; no second sidecar was created
    assert ("D0-TEST.md.sha256" in [x.name for x in gitrepo.iterdir()]) is False
    names = subprocess.run(["git", "show", "--name-only", "--format=", "HEAD~1"],
                           cwd=gitrepo, capture_output=True, text=True, check=False).stdout.split()
    assert set(names) == {"D0-TEST.md", "D0-TEST.sha256"}
