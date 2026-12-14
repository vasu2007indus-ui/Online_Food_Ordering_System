import unittest

from app import create_app


class AppConfigurationTests(unittest.TestCase):
    def test_application_rejects_missing_or_example_secret_keys(self):
        invalid_keys = (
            None,
            "",
            "   ",
            "replace-with-a-random-secret-before-running",
        )
        for secret_key in invalid_keys:
            with self.subTest(secret_key=secret_key):
                with self.assertRaisesRegex(RuntimeError, "SECRET_KEY"):
                    create_app({"SECRET_KEY": secret_key})


if __name__ == "__main__":
    unittest.main()
