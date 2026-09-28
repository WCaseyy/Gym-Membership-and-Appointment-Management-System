"""Build a source-only handoff archive, excluding credentials and runtimes."""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parent.parent
DESTINATION = ROOT / "output" / "gym-v0.1-source.zip"
ROOT_FILES = ("README.md", ".gitignore", ".editorconfig", "compose.yaml")
SOURCE_DIRS = ("backend", "frontend", "docs", "scripts", "sql", ".github")
EXCLUDED_DIRS = {"node_modules", "dist", "__pycache__", "test-results", "playwright-report", "staticfiles"}


def main():
    files = [ROOT / name for name in ROOT_FILES]
    for directory in SOURCE_DIRS:
        for path in (ROOT / directory).rglob("*"):
            if not path.is_file() or any(part in EXCLUDED_DIRS for part in path.relative_to(ROOT).parts):
                continue
            if path.name == ".env" or path.suffix in {".pyc", ".pyo", ".log"}:
                continue
            files.append(path)
    DESTINATION.parent.mkdir(exist_ok=True)
    with ZipFile(DESTINATION, "w", ZIP_DEFLATED) as archive:
        for path in sorted(files):
            archive.write(path, path.relative_to(ROOT).as_posix())
    with ZipFile(DESTINATION) as archive:
        assert archive.testzip() is None
        assert not any(Path(name).name == ".env" for name in archive.namelist())
    print(f"Created {DESTINATION.name}: {len(files)} source/document files; {DESTINATION.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
