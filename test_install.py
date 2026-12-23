import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class InstallTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)

    def install(self, *args):
        script = Path(__file__).with_name("install.py")
        subprocess.run([sys.executable, script, *args], env={"HOME": str(self.home)}, check=True, capture_output=True)

    def test_force_keeps_your_instructions_and_settings(self):
        for agent, mine in (
            ("claude", [".claude/AGENTS.md", ".claude/CLAUDE.md", ".claude/settings.json"]),
            ("codex", [".codex/AGENTS.md", ".codex/hooks.json"]),
        ):
            for name in mine:
                path = self.home / name
                path.parent.mkdir(exist_ok=True)
                path.write_text("mine")
            self.install(agent, "--force")
            for name in mine:
                self.assertEqual((self.home / name).read_text(), "mine")
                self.assertTrue((self.home / f"{name}.new").exists())

    def test_edited_file_needs_force(self):
        hook = self.home / ".claude/hooks/prose-check.sh"
        hook.parent.mkdir(parents=True)
        hook.write_text("edited")
        self.install("claude")
        self.assertEqual(hook.read_text(), "edited")
        self.install("claude", "--force")
        self.assertNotEqual(hook.read_text(), "edited")
        self.assertTrue(os.access(hook, os.X_OK))

    def test_codex_files_never_point_at_claude_paths(self):
        self.install("codex")
        files = [p for root in (".codex", ".agents") for p in (self.home / root).rglob("*") if p.is_file()]
        reviewer = (self.home / ".codex/agents/test-coverage-reviewer.toml").read_text()
        self.assertIn("~/.agents/skills/writing-tests/SKILL.md", reviewer)
        self.assertEqual([p for p in files if ".claude/" in p.read_text()], [])


if __name__ == "__main__":
    unittest.main()
