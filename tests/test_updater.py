"""updater.py: follow GitHub releases, roll back one that keeps crashing."""
import os
import subprocess

import pytest

import updater


def sh(cwd, *args):
    return subprocess.run(list(args), cwd=cwd, check=True, stdout=subprocess.PIPE,
                          universal_newlines=True).stdout.strip()


def commit(repo, name, text):
    with open(os.path.join(repo, name), "w") as f:
        f.write(text)
    sh(repo, "git", "add", "-A")
    sh(repo, "git", "commit", "-qm", text)
    return sh(repo, "git", "rev-parse", "HEAD")


@pytest.fixture
def repos(tmp_path, monkeypatch):
    dev, origin, here = (str(tmp_path / n) for n in ("dev", "origin.git", "here"))
    os.environ.update(GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
    sh(str(tmp_path), "git", "init", "-q", "-b", "main", dev)
    commit(dev, "a.py", "one")
    sh(dev, "git", "tag", "v1")
    sh(str(tmp_path), "git", "clone", "-q", "--bare", dev, origin)
    sh(dev, "git", "remote", "add", "origin", origin)
    sh(str(tmp_path), "git", "clone", "-q", origin, here)
    monkeypatch.setattr(updater, "HERE", here)
    monkeypatch.setattr(updater, "_healthy_later", lambda path: None)
    restarts = []
    monkeypatch.setattr(updater, "restart", lambda: restarts.append(1))
    monkeypatch.delenv("HIKARI_NO_UPDATE", raising=False)
    return dev, here, str(tmp_path / "state.json"), restarts


def release(dev, text, tag):
    sha = commit(dev, "a.py", text)
    sh(dev, "git", "tag", tag)
    sh(dev, "git", "push", "-q", "origin", "main", "--tags")
    return sha


def head(repo):
    return sh(repo, "git", "rev-parse", "HEAD")


def test_updates_to_newest_release_and_keeps_local_edits(repos):
    dev, here, state, restarts = repos
    release(dev, "two", "v2")
    v3 = release(dev, "three", "v3")
    commit(dev, "a.py", "untested")  # on main but not released: not installed
    sh(dev, "git", "push", "-q", "origin", "main")
    with open(os.path.join(here, "local.txt"), "w") as f:
        f.write("mine")  # untracked: left alone
    updater.on_start(state, pip=False)
    assert head(here) == v3 and restarts == [1]
    assert "v3" in updater.pop_note(state) and updater.pop_note(state) == ""
    assert os.path.exists(os.path.join(here, "local.txt"))


def test_nothing_new_does_nothing(repos):
    dev, here, state, restarts = repos
    before = head(here)
    updater.on_start(state, pip=False)
    assert head(here) == before and restarts == []


def test_rolls_back_after_two_crashes_and_skips_that_release(repos):
    dev, here, state, restarts = repos
    v1 = head(here)
    release(dev, "bad", "v2")
    updater.on_start(state, pip=False)  # updates, restarts
    updater.on_start(state, pip=False)  # 1st start of v2: crashes
    updater.on_start(state, pip=False)  # 2nd: crashes
    assert head(here) != v1
    updater.on_start(state, pip=False)  # 3rd start: give up on v2
    assert head(here) == v1
    assert "previous version" in updater.pop_note(state)
    restarts.clear()
    updater.on_start(state, pip=False)  # v2 isn't tried again
    assert head(here) == v1 and restarts == []


def test_off_switch(repos, monkeypatch):
    dev, here, state, restarts = repos
    release(dev, "two", "v2")
    monkeypatch.setenv("HIKARI_NO_UPDATE", "1")
    before = head(here)
    updater.on_start(state, pip=False)
    assert head(here) == before


def test_own_edits_to_tracked_files_survive(repos):
    dev, here, state, restarts = repos
    commit(dev, "b.py", "b")
    sh(dev, "git", "push", "-q", "origin", "main")
    sh(here, "git", "pull", "-q")
    with open(os.path.join(here, "b.py"), "w") as f:
        f.write("my edit")
    v2 = release(dev, "two", "v2")
    updater.on_start(state, pip=False)
    assert head(here) == v2
    assert open(os.path.join(here, "b.py")).read() == "my edit"


def test_hub_waits_a_day_before_taking_a_release(repos):
    """C1 (Dec 3): the hub's nightly update skips releases younger than a day; the PC tries them first."""
    import time
    dev, here, state, restarts = repos
    v2 = release(dev, "two", "v2")
    assert updater.latest_release({}, min_age=86400) == (None, None) or \
        updater.latest_release({}, min_age=86400)[0] == "v1"
    assert updater.latest_release({}, min_age=86400, now=time.time() + 2 * 86400) == ("v2", v2)
    assert updater.latest_release({"bad": ["v2"]}, min_age=86400, now=time.time() + 2 * 86400)[0] == "v1"
    assert updater.update({}, pip=False, min_age=86400) == ""  # nothing old enough to move to


def test_backs_up_memory_before_updating(repos, tmp_path):
    dev, here, state, restarts = repos
    mem = tmp_path / "mem"
    mem.mkdir()
    (mem / "facts.json").write_text("{}")
    release(dev, "two", "v2")
    assert "v2" in updater.update({}, pip=False, backup_dir=str(mem))
    assert os.listdir(str(mem / "backups")) == ["pre-update-v2.zip"]
    for i in range(5):
        updater.backup(str(mem), "x{}".format(i))
    assert len(os.listdir(str(mem / "backups"))) == 3


def test_edited_copy_updates_without_a_git_identity(repos, monkeypatch, tmp_path):
    """Dec 21: a Nano has no git user.name/email, so `git stash` failed and an edited copy never updated."""
    dev, here, state, restarts = repos
    for k in ("GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL"):
        monkeypatch.delenv(k, raising=False)
    empty = tmp_path / "empty.gitconfig"
    empty.write_text("")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(empty))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("EMAIL", "")
    commit_env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
                      GIT_COMMITTER_EMAIL="t@t")
    with open(os.path.join(dev, "a.py"), "w") as f:
        f.write("two")
    subprocess.run(["git", "commit", "-qam", "two"], cwd=dev, check=True, env=commit_env)
    subprocess.run(["git", "tag", "v2"], cwd=dev, check=True, env=commit_env)
    subprocess.run(["git", "push", "-q", "origin", "main", "--tags"], cwd=dev, check=True, env=commit_env)
    v2 = sh(dev, "git", "rev-parse", "HEAD")
    with open(os.path.join(here, "a.py"), "w") as f:
        f.write("two")  # a file copied in by hand, same as the release
    assert updater.update({}, pip=False, backup_dir=str(tmp_path)) != ""
    assert head(here) == v2
