"""SmileyyHub contract: --settings and --language are taken out of the arguments."""

import unittest

from windowhop.hub import parse


class HubArgsTest(unittest.TestCase):
    def test_nothing(self):
        args = parse([])
        self.assertFalse(args.settings)
        self.assertIsNone(args.language)
        self.assertEqual(args.rest, [])

    def test_settings_and_language(self):
        args = parse(["--language", "pl", "--settings"])
        self.assertTrue(args.settings)
        self.assertEqual(args.language, "pl")
        self.assertEqual(args.rest, [])

    def test_equals_form_and_case(self):
        self.assertEqual(parse(["--language=EN"]).language, "en")

    def test_unknown_language_is_ignored(self):
        args = parse(["--language", "de", "--settings"])
        self.assertIsNone(args.language)
        self.assertTrue(args.settings)

    def test_language_without_value(self):
        args = parse(["--language"])
        self.assertIsNone(args.language)
        self.assertEqual(args.rest, [])

    def test_other_arguments_stay(self):
        args = parse(["-psn_0_123", "--settings", "song.mp3"])
        self.assertEqual(args.rest, ["-psn_0_123", "song.mp3"])



class ApplyHubArgsTest(unittest.TestCase):
    """main(): --language trafia do config.json zanim powstanie okno."""

    def test_language_is_saved(self):
        import tempfile

        from windowhop.app import apply_hub_args
        from windowhop.config import Config

        with tempfile.TemporaryDirectory() as folder:
            config = Config(folder)
            hub = apply_hub_args(["--language", "pl", "--settings"], config)
            self.assertTrue(hub.settings)
            self.assertEqual(Config(folder).get("language"), "pl")
            self.assertFalse(apply_hub_args([], config).settings)
            self.assertEqual(Config(folder).get("language"), "pl")


if __name__ == "__main__":
    unittest.main()
