from pathlib import Path
import pytest
from core.paths import project_root


def make_project(path):
    for name in ("agent/config.yaml", "data/policy_pack/local_policy.yaml"):
        target = path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("{}", encoding="utf-8")
    return path.resolve()


def test_installed_entrypoint_uses_explicit_application_data(tmp_path, monkeypatch):
    root = make_project(tmp_path / "application")
    monkeypatch.setenv("GIGBID_ROOT", str(root))
    monkeypatch.chdir(tmp_path)
    installed = tmp_path / "site-packages/core/settings.py"
    assert project_root(installed) == root


def test_checkout_root_does_not_depend_on_working_directory(tmp_path, monkeypatch):
    root = make_project(tmp_path / "checkout")
    monkeypatch.delenv("GIGBID_ROOT", raising=False)
    monkeypatch.chdir(tmp_path)
    assert project_root(root / "core/settings.py") == root


def test_missing_installed_data_fails_with_actionable_message(tmp_path, monkeypatch):
    monkeypatch.delenv("GIGBID_ROOT", raising=False)
    with pytest.raises(RuntimeError, match="Set GIGBID_ROOT"):
        project_root(tmp_path / "site-packages/core/settings.py")


def test_relative_override_is_rejected(monkeypatch):
    monkeypatch.setenv("GIGBID_ROOT", "relative/path")
    with pytest.raises(RuntimeError, match="absolute"):
        project_root(Path(__file__))
