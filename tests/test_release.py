"""Release packaging must exclude local state and catch accidental secrets."""

import hashlib
import json
import sys
import zipfile
from pathlib import Path

import pytest

from scripts import build_release
from scripts.build_release import (
    REQUIRED,
    build_archive,
    check_release,
    create_manifest,
    release_files,
    verify_manifest,
)


def fixture_tree(root: Path) -> None:
    for name in REQUIRED | {"pyproject.toml", "supportdesk/db.py"}:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("")
    (root / "pyproject.toml").write_text('[project]\nversion="1.0.0"\n')
    (root / "supportdesk/__init__.py").write_text('__version__="1.0.0"\n')


def test_package_excludes_private_state_and_has_verified_manifest(tmp_path):
    root = tmp_path / "source"
    fixture_tree(root)
    for name in [
        "data/supportdesk.db",
        "data/raw/issues.csv",
        ".env",
        ".venv/private.txt",
        "supportdesk/__pycache__/auth.pyc",
        ".streamlit/secrets.toml",
    ]:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("private local state")
    first, second = tmp_path / "first.zip", tmp_path / "second.zip"
    build_archive(root, first)
    build_archive(root, second)
    assert first.read_bytes() == second.read_bytes(), (
        "Unchanged inputs must give reproducible release bytes."
    )
    with zipfile.ZipFile(first) as archive:
        assert "support-ticket-system/.gitattributes" in archive.namelist()
        assert "support-ticket-system/.streamlit/config.toml" in archive.namelist()
        assert "support-ticket-system/.streamlit/secrets.toml" not in archive.namelist()
        assert all(
            "data/" not in name and ".env" not in name and "__pycache__" not in name
            for name in archive.namelist()
        )
        manifest = json.loads(archive.read("support-ticket-system/RELEASE_MANIFEST.json"))
        for record in manifest["files"]:
            payload = archive.read("support-ticket-system/" + record["path"])
            assert len(payload) == record["bytes"]
            assert hashlib.sha256(payload).hexdigest() == record["sha256"]


def test_release_rejects_broken_links_and_private_keys(tmp_path):
    root = tmp_path / "source"
    fixture_tree(root)
    readme = root / "README.md"
    readme.write_text("[Missing document](docs/does-not-exist.md)")
    with pytest.raises(ValueError, match="Broken local link"):
        check_release(root, release_files(root))
    readme.write_text("-----BEGIN " + "PRIVATE KEY-----")
    with pytest.raises(ValueError, match="private credential"):
        check_release(root, release_files(root))


def test_release_rejects_version_mismatch_and_unexpected_local_file(tmp_path):
    root = tmp_path / "source"
    fixture_tree(root)
    (root / "supportdesk/__init__.py").write_text('__version__="0.0.0"\n')
    with pytest.raises(ValueError, match="versions differ"):
        check_release(root, release_files(root))
    (root / "docs/private.db").write_text("local database")
    with pytest.raises(ValueError, match="Unexpected file type|Local or raw data"):
        release_files(root)


@pytest.mark.parametrize(
    "change", ["hash", "size", "missing_entry", "extra_entry", "duplicate_entry", "version"]
)
def test_source_manifest_rejects_tampered_or_incomplete_records(tmp_path, change):
    root = tmp_path / "source"
    fixture_tree(root)
    files = release_files(root)
    manifest = create_manifest(root, files, "1.0.0")
    if change == "hash":
        manifest["files"][0]["sha256"] = "0" * 64
    elif change == "size":
        manifest["files"][0]["bytes"] += 1
    elif change == "missing_entry":
        manifest["files"].pop()
    elif change == "extra_entry":
        manifest["files"].append({"path": "missing.py", "bytes": 0, "sha256": "0" * 64})
    elif change == "duplicate_entry":
        manifest["files"].append(manifest["files"][0])
    else:
        manifest["version"] = "0.0.0"
    (root / "RELEASE_MANIFEST.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="manifest does not match"):
        verify_manifest(root, files, "1.0.0")


@pytest.mark.parametrize("content", [None, "{unfinished", "\udcff"])
def test_source_manifest_rejects_missing_or_unreadable_document(tmp_path, content):
    root = tmp_path / "source"
    fixture_tree(root)
    if content is not None:
        (root / "RELEASE_MANIFEST.json").write_bytes(
            content.encode("utf-8", errors="surrogateescape")
        )
    with pytest.raises(ValueError, match="manifest is missing or unreadable"):
        verify_manifest(root, release_files(root), "1.0.0")


def test_manifest_cli_requires_explicit_refresh_after_source_change(tmp_path, monkeypatch, capsys):
    root = tmp_path / "source"
    fixture_tree(root)
    monkeypatch.setattr(build_release, "ROOT", root)
    monkeypatch.setattr(sys, "argv", ["build_release.py", "--write-manifest"])
    build_release.main()
    capsys.readouterr()
    monkeypatch.setattr(sys, "argv", ["build_release.py", "--check"])
    build_release.main()
    assert json.loads(capsys.readouterr().out)["manifest_verified"] is True

    manifest_path = root / "RELEASE_MANIFEST.json"
    original_manifest = manifest_path.read_bytes()
    (root / "README.md").write_text("Reviewed documentation change.\n", encoding="utf-8")
    with pytest.raises(ValueError, match="manifest does not match"):
        build_release.main()
    assert manifest_path.read_bytes() == original_manifest, (
        "Verification must never rewrite evidence."
    )

    monkeypatch.setattr(sys, "argv", ["build_release.py", "--write-manifest"])
    build_release.main()
    capsys.readouterr()
    verify_manifest(root, release_files(root), "1.0.0")


def test_triage_chart_matches_held_out_predictions():
    from scripts.triage_chart import OUTPUT, render

    assert OUTPUT.read_text(encoding="utf8") == render()
