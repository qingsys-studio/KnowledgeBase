"""收件箱归档脚本已退役。只对临时目录操作。"""

import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "dev" / "archive-inbox.ps1"


def test_archive_script_is_retired_and_moves_nothing(tmp_path: Path) -> None:
    inbox = tmp_path / "00-Inbox"
    inbox.mkdir()
    stale = inbox / "stale.md"
    stale.write_text("old\n", encoding="utf-8")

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
    assert stale.is_file()
    assert "已退役" in completed.stdout
    assert "moved 0" in completed.stdout
    assert not (tmp_path / "_Archive").exists()
    assert not (tmp_path / "99-archive").exists()
