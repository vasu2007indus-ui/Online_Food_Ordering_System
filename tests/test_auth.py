import unittest

from app import create_app, db
from app.models import User


class AuthenticationTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "test-secret-key",
                "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
                "WTF_CSRF_ENABLED": False,
            }
        )
        self.client = self.app.test_client()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
            db.engine.dispose()

    def register(self, email="customer@example.com", password="correct-horse-42"):
        return self.client.post(
            "/auth/register",
            data={
                "full_name": "Test Customer",
                "email": email,
                "password": password,
                "confirm_password": password,
            },
            follow_redirects=True,
        )

    def test_registration_hashes_password_and_normalizes_email(self):
        response = self.register(email=" CUSTOMER@example.com ")

        self.assertEqual(response.status_code, 200)
        with self.app.app_context():
            user = db.session.scalar(
                db.select(User).where(User.email == "customer@example.com")
            )
            self.assertIsNotNone(user)
            self.assertTrue(user.check_password("correct-horse-42"))
            self.assertNotEqual(user.password_hash, "correct-horse-42")

    def test_duplicate_email_does_not_create_another_account(self):
        self.register()
        response = self.register()

        self.assertIn(b"already exists", response.data)
        with self.app.app_context():
            self.assertEqual(User.query.count(), 1)

    def test_registration_rejects_whitespace_only_name(self):
        response = self.client.post(
            "/auth/register",
            data={
                "full_name": "   ",
                "email": "blank-name@example.com",
                "password": "correct-horse-42",
                "confirm_password": "correct-horse-42",
            },
        )

        self.assertEqual(response.status_code, 200)
        with self.app.app_context():
            self.assertIsNone(
                db.session.scalar(
                    db.select(User).where(User.email == "blank-name@example.com")
                )
            )

    def test_login_and_post_logout(self):
        self.register()
        response = self.client.post(
            "/auth/login",
            data={
                "email": "customer@example.com",
                "password": "correct-horse-42",
            },
            follow_redirects=True,
        )
        self.assertIn(b"Welcome back", response.data)

        response = self.client.post("/auth/logout", follow_redirects=True)
        self.assertIn(b"You have been signed out.", response.data)
        self.assertIn(b"Sign in", response.data)

    def test_invalid_credentials_do_not_sign_in(self):
        self.register()
        response = self.client.post(
            "/auth/login",
            data={
                "email": "customer@example.com",
                "password": "incorrect-password",
            },
            follow_redirects=True,
        )

        self.assertIn(b"Invalid email address or password.", response.data)
        self.assertNotIn(b"Welcome back, Test Customer", response.data)

    def test_post_without_csrf_token_is_rejected(self):
        self.app.config["WTF_CSRF_ENABLED"] = True
        response = self.client.post("/auth/register", data={})

        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main()
