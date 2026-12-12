"""Validate and package the GitHub source tree without local data or secrets.

Usage: python scripts/build_release.py --check
       python scripts/build_release.py --write-manifest
       python scripts/build_release.py --output ../Support_Ticket_System_v1.0.zip
Only the explicit release areas below are included. No git history is required.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROOT_FILES = {
    "README.md",
    "LICENSE",
    "NOTICE.md",
    "SECURITY.md",
    "CONTRIBUTING.md",
    ".gitignore",
    ".gitattributes",
    "pyproject.toml",
    "requirements.txt",
    "requirements-dev.txt",
    "requirements-browser.txt",
    "requirements-lock.txt",
    "run.py",
    "app.py",
    ".streamlit/config.toml",
}
SOURCE_AREAS = {"supportdesk", "scripts", "tests", "docs", "artifacts", ".github"}
SKIP_PARTS = {"__pycache__", ".pytest_cache", ".git", ".venv", "node_modules"}
ALLOWED_SUFFIXES = {
    ".py",
    ".md",
    ".txt",
    ".toml",
    ".json",
    ".csv",
    ".npz",
    ".joblib",
    ".yml",
    ".yaml",
    ".png",
    ".svg",
    ".webp",
    ".gif",
}
REQUIRED = {
    "README.md",
    "LICENSE",
    ".gitignore",
    ".gitattributes",
    "requirements.txt",
    "requirements-dev.txt",
    "run.py",
    "app.py",
    "supportdesk/api.py",
    "supportdesk/__init__.py",
    "artifacts/classifier.joblib",
    "artifacts/model_report.json",
    "docs/SOURCE_NOTES.md",
    "docs/VALIDATION.md",
    "docs/QUICKSTART.md",
    "docs/CASE_STUDY.md",
    ".github/workflows/ci.yml",
    ".streamlit/config.toml",
}
SENSITIVE = re.compile(
    r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|\bgh[pousr]_[A-Za-z0-9]{30,}\b|\bgithub_pat_[A-Za-z0-9_]{50,}\b"
)


def release_files(root: Path) -> list[Path]:
    files = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        name = rel.as_posix()
        if any(part in SKIP_PARTS for part in rel.parts):
            continue
        if name not in ROOT_FILES and rel.parts[0] not in SOURCE_AREAS:
            continue
        if path.is_symlink():
            raise ValueError(f"Symlink is not allowed in the release: {rel}")
        if path.suffix not in ALLOWED_SUFFIXES and name not in ROOT_FILES:
            raise ValueError(f"Unexpected file type in release area: {rel}")
        if path.suffix in {".db", ".sqlite", ".sqlite3", ".pem", ".key"} or "_raw" in path.name:
            raise ValueError(f"Local or raw data must not be packaged: {rel}")
        files.append(path)
    return sorted(files, key=lambda p: p.relative_to(root).as_posix())


def check_release(root: Path, files: list[Path]) -> str:
    names = {path.relative_to(root).as_posix() for path in files}
    missing = REQUIRED - names
    if missing:
        raise ValueError("Missing release files: " + ", ".join(sorted(missing)))
    version = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"][
        "version"
    ]
    tree = ast.parse((root / "supportdesk/__init__.py").read_text(encoding="utf-8"))
    code_version = next(
        ast.literal_eval(node.value)
        for node in tree.body
        if isinstance(node, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "__version__" for t in node.targets)
    )
    if code_version != version:
        raise ValueError("Package and application versions differ.")
    for path in files:
        if path.suffix == ".py":
            ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        if path.suffix not in {".py", ".md", ".txt", ".toml", ".json", ".yml", ".yaml"}:
            continue
        content = path.read_text(encoding="utf-8")
        if SENSITIVE.search(content):
            raise ValueError(f"Potential private credential in {path.relative_to(root)}")
        if path.suffix == ".md":
            for target in re.findall(r"\]\(([^\s)]+)\)", content):
                if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", target) or target.startswith("#"):
                    continue
                target = target.split("#", 1)[0]
                if not target:
                    continue
                resolved = (path.parent / target).resolve()
                if not resolved.is_relative_to(root.resolve()) or not resolved.exists():
                    raise ValueError(f"Broken local link in {path.relative_to(root)}: {target}")
                if (
                    resolved.is_file()
                    and resolved.relative_to(root.resolve()).as_posix() not in names
                ):
                    raise ValueError(f"Linked file excluded from release: {target}")
    return version


def create_manifest(root: Path, files: list[Path], version: str) -> dict:
    """Describe the exact release contents without including the manifest itself."""
    return {
        "version": version,
        "files": [
            {
                "path": p.relative_to(root).as_posix(),
                "bytes": p.stat().st_size,
                "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
            }
            for p in files
        ],
    }


def verify_manifest(root: Path, files: list[Path], version: str) -> None:
    """Reject a missing, malformed or stale checked-in source manifest."""
    path = root / "RELEASE_MANIFEST.json"
    try:
        recorded = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("Release manifest is missing or unreadable.") from exc
    if recorded != create_manifest(root, files, version):
        raise ValueError(
            "Release manifest does not match the source files. "
            "Review the changes, then run scripts/build_release.py --write-manifest."
        )


def build_archive(root: Path, output: Path) -> dict:
    files = release_files(root)
    version = check_release(root, files)
    manifest = create_manifest(root, files, version)
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.resolve().is_relative_to(root.resolve()):
        raise ValueError("Write the archive outside the source folder.")
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in [(p.relative_to(root).as_posix(), p.read_bytes()) for p in files] + [
            ("RELEASE_MANIFEST.json", (json.dumps(manifest, indent=2) + "\n").encode())
        ]:
            info = zipfile.ZipInfo("support-ticket-system/" + name, date_time=(2026, 1, 1, 0, 0, 0))
            info.external_attr = 0o100644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, data)
    return {
        "version": version,
        "files": len(files) + 1,
        "bytes": output.stat().st_size,
        "sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
        "path": str(output.resolve()),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument(
        "--check",
        action="store_true",
        help="Validate source and its existing manifest; do not write files.",
    )
    actions.add_argument(
        "--write-manifest",
        action="store_true",
        help="Validate source and refresh RELEASE_MANIFEST.json after reviewed edits.",
    )
    parser.add_argument(
        "--output", type=Path, default=ROOT.parent / "Support_Ticket_System_Release.zip"
    )
    args = parser.parse_args()
    if args.check or args.write_manifest:
        files = release_files(ROOT)
        version = check_release(ROOT, files)
        if args.write_manifest:
            manifest = create_manifest(ROOT, files, version)
            path = ROOT / "RELEASE_MANIFEST.json"
            path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
            print(
                json.dumps({"written": str(path), "version": version, "source_files": len(files)})
            )
        else:
            verify_manifest(ROOT, files, version)
            print(
                json.dumps(
                    {
                        "valid": True,
                        "version": version,
                        "source_files": len(files),
                        "manifest_verified": True,
                    }
                )
            )
    else:
        print(json.dumps(build_archive(ROOT, args.output), indent=2))


if __name__ == "__main__":
    main()
