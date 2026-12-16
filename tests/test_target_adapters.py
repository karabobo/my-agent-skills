from __future__ import annotations
import os, subprocess, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from adapters.registry import get_adapter
from sync_skills import install_tree
from validate_dsh_skills import validate_tree
from lib.skill_ir import SkillIR


def _write(path: str, content: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(content)


class TestTargetAdapters(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        source_dir = os.path.join(self.tmp.name, "source", "demo")
        self.source = os.path.join(source_dir, "SKILL.md")
        _write(self.source, "---\nname: demo\ndescription: Demo skill\n---\n\nBody\n")
        _write(os.path.join(source_dir, "references", "note.md"), "note")
        _write(os.path.join(source_dir, "agents", "openai.yaml"), "interface:\n  display_name: Demo\n")
        self.record = SkillIR("demo", "Demo skill", "Body", when_to_use="Use for demos", model="demo-model", source=self.source)

    def tearDown(self):
        self.tmp.cleanup()

    def test_directory_targets_copy_resources(self):
        for name in ("antigravity", "codex", "cline", "gemini"):
            out = os.path.join(self.tmp.name, name)
            get_adapter(name).render_all([self.record], out)
            self.assertTrue(os.path.isfile(os.path.join(out, "demo", "SKILL.md")))
            self.assertTrue(os.path.isfile(os.path.join(out, "demo", "references", "note.md")))

    def test_antigravity_emits_clean_frontmatter_and_target_paths(self):
        from sync_skills import load_targets
        targets = load_targets()
        self.assertIn("antigravity", targets)
        self.assertEqual(targets["antigravity"]["output"], "agents/antigravity/skills")
        self.assertEqual(targets["antigravity"]["install_root"], "~/.gemini/config/skills")

    def test_every_target_has_its_own_visible_agent_folder(self):
        from sync_skills import load_targets
        targets = load_targets()
        self.assertEqual(
            sorted(t["output"].split("/")[1] for t in targets.values()),
            sorted(targets),
        )
        for name, spec in targets.items():
            for key in ("output", "prompt_output"):
                value = spec.get(key)
                if not value:
                    continue
                self.assertTrue(value.startswith(f"agents/{name}/"), f"{name}.{key}={value}")
                self.assertFalse(value.startswith("."), value)
        for hidden in (".agents", ".codex", ".cursor", ".dsh", ".cline", ".gemini", ".pi"):
            self.assertNotIn(hidden, open(os.path.join(ROOT, ".gitignore"), encoding="utf-8").read())

        out = os.path.join(self.tmp.name, "antigravity-clean")
        get_adapter("antigravity").render_all([self.record], out)
        with open(os.path.join(out, "demo", "SKILL.md"), encoding="utf-8") as handle:
            rendered = handle.read()
        self.assertIn("name: demo", rendered)
        self.assertIn('description: "Demo skill"', rendered)
        self.assertNotIn("whenToUse:", rendered)
        self.assertNotIn("model:", rendered)
        self.assertFalse(os.path.exists(os.path.join(out, "demo", "agents")))

    def test_codex_preserves_agents_dir_and_others_strip_it(self):
        codex_out = os.path.join(self.tmp.name, "codex-agents")
        get_adapter("codex").render_all([self.record], codex_out)
        self.assertTrue(os.path.isfile(os.path.join(codex_out, "demo", "agents", "openai.yaml")))

        for name in ("antigravity", "cline", "gemini", "pi"):
            out = os.path.join(self.tmp.name, f"{name}-agents")
            get_adapter(name).render_all([self.record], out)
            self.assertFalse(os.path.exists(os.path.join(out, "demo", "agents")))

    def test_cursor_rule_target(self):
        out = os.path.join(self.tmp.name, "cursor")
        get_adapter("cursor").render_all([self.record], out)
        self.assertTrue(os.path.isfile(os.path.join(out, "demo.mdc")))

    def test_pi_writes_skill_and_prompt(self):
        out, prompts = os.path.join(self.tmp.name, "pi"), os.path.join(self.tmp.name, "prompts")
        get_adapter("pi").render_all([self.record], out, prompt_output=prompts)
        self.assertTrue(os.path.isfile(os.path.join(out, "demo", "SKILL.md")))
        self.assertTrue(os.path.isfile(os.path.join(prompts, "demo.md")))

    def test_registry_has_initial_targets(self):
        for name in ("antigravity", "dsh", "codex", "cline", "cursor", "gemini", "pi"):
            self.assertIsNotNone(get_adapter(name))

    def test_install_tree_prunes_only_its_own_stale_skills(self):
        source = os.path.join(self.tmp.name, "rendered")
        _write(os.path.join(source, "demo", "SKILL.md"), "---\nname: demo\ndescription: Demo\n---\n\nBody\n")
        target = os.path.join(self.tmp.name, "installed")
        for name in ("demo", "old-pair-zh", "user-own"):
            _write(os.path.join(target, name, "SKILL.md"), "x")
        manifest = os.path.join(target, ".mycodex-manifest.json")
        _write(manifest, '{"skills": ["demo", "old-pair-zh"]}\n')
        self.assertEqual(install_tree(source, target), 1)
        self.assertTrue(os.path.isdir(os.path.join(target, "demo")))
        self.assertFalse(os.path.exists(os.path.join(target, "old-pair-zh")))
        self.assertTrue(os.path.isdir(os.path.join(target, "user-own")), "never delete skills we did not install")
        self.assertEqual(sorted(os.listdir(target)), [".mycodex-manifest.json", "demo", "user-own"])

    def test_validator_blocks_escape_outside_skill_root(self):
        root = os.path.join(self.tmp.name, "dsh-root")
        outside = os.path.join(self.tmp.name, "outside.md")
        _write(outside, "outside")
        _write(
            os.path.join(root, "demo", "SKILL.md"),
            "---\nname: demo\ndescription: >\n  Multiline description.\n---\n\nSee [out](../../outside.md).\n",
        )
        report = validate_tree(root)
        self.assertTrue(any("escapes skill root" in err for err in report.errors), report.errors)

    def test_sync_skills_sh_check_succeeds_without_rendered_tree(self):
        script = os.path.join(ROOT, "scripts", "sync-skills.sh")
        result = subprocess.run(["bash", script, "--check"], cwd=ROOT, capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("parsed cleanly", result.stdout)


if __name__ == "__main__":
    unittest.main()
