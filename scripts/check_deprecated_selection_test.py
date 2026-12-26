    def test_indented_bash_fence_is_scanned(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(
                root / "qcloud-x-ops" / "SKILL.md",
                "1. Step:\n\n   ```bash\n   tccli tke CreateCluster --ContainerRuntime=docker\n   ```\n",
            )
            result = run_gate(root)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
    def test_unterminated_fence_does_not_swallow_prose(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(
                root / "qcloud-x-ops" / "SKILL.md",
                "```bash\ntccli cvm DescribeInstances --region ap-guangzhou\n\n"
                "Prose mentions ContainerRuntime=docker outside any fence.\n",
            )
            result = run_gate(root)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_lowercase_not_does_not_excuse_a_line(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(
                root / "qcloud-x-ops" / "SKILL.md",
                "```bash\ntccli tke CreateCluster --ContainerRuntime=docker # not checked\n```\n",
            )
            result = run_gate(root)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)

    def test_agsx_references_are_still_scanned(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(
                root / "qcloud-agsx-ops" / "references" / "prompt-templates.md",
                "```bash\ntccli tke CreateCluster --ContainerRuntime=docker\n```\n",
            )
            result = run_gate(root)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("qcloud-agsx-ops/references/prompt-templates.md", result.stdout)

