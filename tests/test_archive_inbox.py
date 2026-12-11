"""收件箱超期归档脚本。只对临时目录操作。"""

import os
import subprocess
import time
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "dev" / "archive-inbox.ps1"


def test_archive_script_moves_only_files_older_than_14_days(tmp_path: Path) -> None:
    inbox = tmp_path / "00-Inbox"
    inbox.mkdir()
    old = inbox / "stale.md"
    fresh = inbox / "fresh.md"
    old.write_text("old\n", encoding="utf-8")
    fresh.write_text("fresh\n", encoding="utf-8")
    stale_time = time.time() - 15 * 24 * 60 * 60
    os.utime(old, (stale_time, stale_time))

    completed = subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-File",
            str(SCRIPT),
            "-KbRoot",
            str(tmp_path),
            "-Days",
            "14",
        ],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )

    assert completed.returncode == 0, completed.stderr
    assert not old.exists()
    assert (tmp_path / "_Archive" / "stale.md").is_file()
    assert fresh.is_file()
    assert "moved 1" in completed.stdout


def test_archive_script_never_moves_readme(tmp_path: Path) -> None:
    inbox = tmp_path / "00-Inbox"
    inbox.mkdir()
    readme = inbox / "README.md"
    stale = inbox / "old-note.md"
    readme.write_text("keep\n", encoding="utf-8")
    stale.write_text("move\n", encoding="utf-8")
    stale_time = time.time() - 20 * 24 * 60 * 60
    os.utime(readme, (stale_time, stale_time))
    os.utime(stale, (stale_time, stale_time))

    completed = subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-File",
            str(SCRIPT),
            "-KbRoot",
            str(tmp_path),
            "-Days",
            "14",
        ],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )

    assert completed.returncode == 0, completed.stderr
    assert readme.is_file()
    assert not stale.exists()
    assert (tmp_path / "_Archive" / "old-note.md").is_file()
    assert not (tmp_path / "_Archive" / "README.md").exists()
