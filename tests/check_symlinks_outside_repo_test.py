from __future__ import annotations

import os

import pytest
from click.testing import CliRunner

from pre_commit_hooks.check_symlinks_outside_repo import main


def run(*args: str) -> int:
    return CliRunner().invoke(main, args).exit_code


xfail_symlink = pytest.mark.xfail(os.name == "nt", reason="No symlink support")


@xfail_symlink
@pytest.mark.parametrize(
    ("dest", "expected"),
    (
        ("d/f", 0),
        ("d/missing", 0),  # broken but inside: not this hook's job
        ("d/../d/f", 0),
        ("../outside", 1),
        ("d/../../outside", 1),
        ("/etc/hosts", 1),
    ),
)
def test_main(tmpdir, dest, expected):  # pragma: no cover (symlinks)
    repo = tmpdir.join("repo").ensure_dir()
    repo.join("d", "f").ensure()
    with repo.as_cwd():
        os.symlink(dest, "link")
        assert run("link") == expected


@xfail_symlink
def test_main_absolute_inside(tmpdir):  # pragma: no cover (symlinks)
    tmpdir.join("f").ensure()
    with tmpdir.as_cwd():
        os.symlink(str(tmpdir.join("f")), "link")
        assert run("link") == 0


@xfail_symlink
def test_main_chain_escapes(tmpdir):  # pragma: no cover (symlinks)
    repo = tmpdir.join("repo").ensure_dir()
    with repo.as_cwd():
        os.symlink("..", "up")
        os.symlink("up/outside", "link")
        assert run("link") == 1


def test_main_normal_file(tmpdir):
    with tmpdir.as_cwd():
        tmpdir.join("f").ensure()
        assert run("f") == 0


def invoke(*args: str):
    return CliRunner().invoke(main, args)


@xfail_symlink
@pytest.mark.parametrize(
    ("agent", "args", "expected"),
    (
        ("1", (), "file,target\nlink,../outside\n"),
        ("", (), "link: points outside repo -> ../outside\n"),
        ("", ("--format", "plain"), "link: points outside repo -> ../outside\n"),
        ("", ("--format", "csv"), "file,target\nlink,../outside\n"),
    ),
)
def test_main_format(tmpdir, no_agent_env, agent, args, expected):  # pragma: no cover (symlinks)
    no_agent_env.setenv("CLAUDECODE", agent)
    repo = tmpdir.join("repo").ensure_dir()
    with repo.as_cwd():
        os.symlink("../outside", "link")
        result = invoke(*args, "link")
    assert result.exit_code == 1
    assert expected in result.output


def test_main_clean_is_silent(tmpdir):
    with tmpdir.as_cwd():
        tmpdir.join("f").ensure()
        result = invoke("--format", "csv", "f")
    assert (result.exit_code, result.output) == (0, "")


@xfail_symlink
def test_main_other_drive(tmpdir, monkeypatch):  # pragma: no cover (symlinks)
    def other_drive(paths):
        raise ValueError("Paths don't have the same drive")

    monkeypatch.setattr(os.path, "commonpath", other_drive)
    with tmpdir.as_cwd():
        os.symlink("/etc/hosts", "link")
        assert run("link") == 1
