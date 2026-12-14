import unittest

from app import create_app, db
from app.models import ContactMessage, User


class ContactTests(unittest.TestCase):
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
        with self.app.app_context():
            admin = User(
                full_name="Test Admin",
                email="admin@example.com",
                is_admin=True,
            )
            admin.set_password("strong-admin-password")
            db.session.add(admin)
            db.session.commit()
            self.admin_id = admin.id

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
            db.engine.dispose()

    def test_about_and_contact_pages_render(self):
        self.assertEqual(self.client.get("/about").status_code, 200)
        response = self.client.get("/contact/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Send message", response.data)

    def test_contact_message_is_validated_saved_and_available_to_admin(self):
        response = self.client.post(
            "/contact/",
            data={
                "name": "  Sam Customer ",
                "email": " SAM@example.com ",
                "subject": "Order question",
                "message": "Could you please check my delivery status?",
            },
            follow_redirects=True,
        )
        self.assertIn(b"Your message has been received.", response.data)

        with self.app.app_context():
            message = db.session.scalar(db.select(ContactMessage))
            self.assertEqual(message.name, "Sam Customer")
            self.assertEqual(message.email, "sam@example.com")
            self.assertEqual(message.subject, "Order question")
            self.assertFalse(message.is_read)
            message_id = message.id

        guest_response = self.client.get("/admin/messages")
        self.assertEqual(guest_response.status_code, 302)

        self.client.post(
            "/admin/login",
            data={
                "email": "admin@example.com",
                "password": "strong-admin-password",
            },
        )
        inbox_response = self.client.get("/admin/messages")
        self.assertEqual(inbox_response.status_code, 200)
        self.assertIn(b"Could you please check my delivery status?", inbox_response.data)

        response = self.client.post(
            f"/admin/messages/{message_id}/toggle-status",
            follow_redirects=True,
        )
        self.assertIn(b"Contact message marked as read.", response.data)
        with self.app.app_context():
            message = db.session.get(ContactMessage, message_id)
            self.assertTrue(message.is_read)

    def test_invalid_contact_message_is_not_saved(self):
        response = self.client.post(
            "/contact/",
            data={
                "name": "Sam",
                "email": "not-an-email",
                "subject": "Hi",
                "message": "Too short",
            },
        )
        self.assertEqual(response.status_code, 200)
        with self.app.app_context():
            self.assertEqual(db.session.scalar(db.select(ContactMessage.id)), None)


if __name__ == "__main__":
    unittest.main()
