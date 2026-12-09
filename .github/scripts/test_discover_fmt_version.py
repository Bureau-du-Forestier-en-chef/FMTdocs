import unittest

from discover_fmt_version import newest_stable_tag, should_refresh, version_tuple


class VersionDiscoveryTests(unittest.TestCase):
    def test_uses_numeric_semantic_version_order(self):
        output = "\\n".join(
            [
                f"{'a' * 40}\\trefs/tags/v1.9.0",
                f"{'b' * 40}\\trefs/tags/v1.10.0",
                f"{'c' * 40}\\trefs/tags/v1.11.0-rc.1",
            ]
        )
        self.assertEqual(newest_stable_tag(output), ("v1.10.0", "b" * 40))

    def test_uses_peeled_commit_for_annotated_tag(self):
        output = "\\n".join(
            [
                f"{'a' * 40}\\trefs/tags/v2.0.0",
                f"{'b' * 40}\\trefs/tags/v2.0.0^{{}}",
            ]
        )
        self.assertEqual(newest_stable_tag(output), ("v2.0.0", "b" * 40))

    def test_ignores_prereleases_and_non_version_tags(self):
        output = "\\n".join(
            [
                f"{'a' * 40}\\trefs/tags/v1.5.0-rc.1",
                f"{'b' * 40}\\trefs/tags/release-2.0",
            ]
        )
        with self.assertRaises(RuntimeError):
            newest_stable_tag(output)

    def test_refreshes_on_first_run_or_newer_version(self):
        self.assertTrue(should_refresh("v1.5.0", "a" * 40, None))
        self.assertTrue(should_refresh("v1.10.0", "b" * 40, ("v1.9.0", "a" * 40)))

    def test_is_idempotent_for_same_tag_and_commit(self):
        sha = "a" * 40
        self.assertFalse(should_refresh("v1.5.0", sha, ("v1.5.0", sha)))

    def test_refreshes_if_same_version_tag_moves(self):
        self.assertTrue(should_refresh("v1.5.0", "b" * 40, ("v1.5.0", "a" * 40)))

    def test_does_not_downgrade_documented_version(self):
        self.assertFalse(should_refresh("v1.4.0", "b" * 40, ("v1.5.0", "a" * 40)))

    def test_version_parser_requires_exact_stable_triplet(self):
        self.assertEqual(version_tuple("v1.10.2"), (1, 10, 2))
        self.assertIsNone(version_tuple("v1.10.2-rc.1"))
        self.assertIsNone(version_tuple("1.10.2"))


if __name__ == "__main__":
    unittest.main()
