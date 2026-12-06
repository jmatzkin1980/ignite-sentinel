"""/doctor warns when LanceDB is in use on a FAT/exFAT workspace (no hard links)."""

from __future__ import annotations

import os
import unittest
from pathlib import Path
from unittest import mock

from sentinel.doctor import detect_filesystem_type, workspace_filesystem_check

ROOT = Path(".")


class WorkspaceFilesystemCheck(unittest.TestCase):
    def test_fat_family_warns(self) -> None:
        for fs in ("FAT32", "exFAT", "vfat", "msdos", "FAT"):
            check = workspace_filesystem_check(ROOT, fs_type=fs, lancedb_active=True)
            self.assertEqual(check["status"], "WARN", fs)
            self.assertIn("SENTINEL_MEMORY_BACKEND=json", check["detail"])
            self.assertIn("hard links", check["detail"])

    def test_hardlink_filesystems_pass(self) -> None:
        for fs in ("NTFS", "ext4", "apfs", "btrfs"):
            check = workspace_filesystem_check(ROOT, fs_type=fs, lancedb_active=True)
            self.assertEqual(check["status"], "PASS", fs)

    def test_unknown_filesystem_is_no_finding(self) -> None:
        for fs in ("", "   "):
            check = workspace_filesystem_check(ROOT, fs_type=fs, lancedb_active=True)
            self.assertEqual(check["status"], "PASS")
            self.assertIn("not detected", check["detail"])

    def test_skipped_when_lancedb_absent_or_disabled(self) -> None:
        check = workspace_filesystem_check(ROOT, fs_type="exfat", lancedb_active=False)
        self.assertEqual(check["status"], "PASS")
        self.assertIn("skipped", check["detail"])

    def test_disabled_by_env_is_skipped(self) -> None:
        with mock.patch.dict(os.environ, {"SENTINEL_MEMORY_BACKEND": "json"}):
            check = workspace_filesystem_check(ROOT, fs_type="exfat")
        self.assertIn("skipped", check["detail"])

    def test_real_detection_never_raises(self) -> None:
        self.assertIsInstance(detect_filesystem_type(Path.cwd()), str)


if __name__ == "__main__":
    unittest.main()
