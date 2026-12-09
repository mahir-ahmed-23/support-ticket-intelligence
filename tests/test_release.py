"""Release packaging must exclude local state and catch accidental secrets."""
from pathlib import Path
import hashlib
import json
import zipfile

import pytest

from scripts.build_release import build_archive, check_release, release_files, REQUIRED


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
    for name in ["data/supportdesk.db", "data/raw/issues.csv", ".env", ".venv/private.txt", "supportdesk/__pycache__/auth.pyc"]:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("private local state")
    first, second = tmp_path / "first.zip", tmp_path / "second.zip"
    build_archive(root, first)
    build_archive(root, second)
    assert first.read_bytes() == second.read_bytes(), "Unchanged inputs must give reproducible release bytes."
    with zipfile.ZipFile(first) as archive:
        assert all("data/" not in name and ".env" not in name and "__pycache__" not in name for name in archive.namelist())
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
