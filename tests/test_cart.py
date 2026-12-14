import unittest

from app import create_app, db
from app.models import CartItem, FoodItem, User


class CartTests(unittest.TestCase):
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
            user = User(full_name="Cart Customer", email="cart@example.com")
            user.set_password("correct-horse-42")
            db.session.add(user)
            food = db.session.scalar(
                db.select(FoodItem).where(FoodItem.name == "Masala Dosa")
            )
            self.food_id = food.id
            db.session.commit()
            self.user_id = user.id

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
            db.engine.dispose()

    def sign_in(self, email="cart@example.com"):
        return self.client.post(
            "/auth/login",
            data={"email": email, "password": "correct-horse-42"},
            follow_redirects=True,
        )

    def add_item(self, quantity=1):
        return self.client.post(
            f"/cart/add/{self.food_id}",
            data={"quantity": str(quantity)},
            follow_redirects=True,
        )

    def test_guest_must_sign_in_to_view_cart_or_add_food(self):
        self.assertEqual(self.client.get("/cart/").status_code, 302)
        response = self.client.post(f"/cart/add/{self.food_id}")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/auth/login", response.headers["Location"])

    def test_add_existing_item_increments_quantity_and_subtotal(self):
        self.sign_in()
        self.add_item(quantity=2)
        response = self.add_item(quantity=3)

        self.assertIn(b"945.00", response.data)
        with self.app.app_context():
            item = db.session.scalar(
                db.select(CartItem).where(CartItem.user_id == self.user_id)
            )
            self.assertEqual(item.quantity, 5)

    def test_quantity_must_be_between_one_and_one_hundred(self):
        self.sign_in()
        self.add_item()
        with self.app.app_context():
            item = db.session.scalar(
                db.select(CartItem).where(CartItem.user_id == self.user_id)
            )
            item_id = item.id

        response = self.client.post(
            f"/cart/update/{item_id}",
            data={"quantity": "101"},
            follow_redirects=True,
        )
        self.assertIn(b"Choose a whole-number quantity from 1 to 100.", response.data)
        with self.app.app_context():
            item = db.session.get(CartItem, item_id)
            self.assertEqual(item.quantity, 1)

    def test_add_does_not_allow_combined_quantity_over_limit(self):
        self.sign_in()
        response = self.add_item(quantity=100)
        self.assertEqual(response.status_code, 200)

        response = self.add_item(quantity=1)
        self.assertIn(b"at most 100", response.data)
        with self.app.app_context():
            item = db.session.scalar(
                db.select(CartItem).where(CartItem.user_id == self.user_id)
            )
            self.assertEqual(item.quantity, 100)

    def test_remove_cart_item(self):
        self.sign_in()
        self.add_item()
        with self.app.app_context():
            item = db.session.scalar(
                db.select(CartItem).where(CartItem.user_id == self.user_id)
            )
            item_id = item.id

        response = self.client.post(
            f"/cart/remove/{item_id}",
            follow_redirects=True,
        )
        self.assertIn(b"Your cart is empty", response.data)
        with self.app.app_context():
            self.assertIsNone(db.session.get(CartItem, item_id))

    def test_cart_item_cannot_be_changed_by_another_user(self):
        self.sign_in()
        self.add_item()
        with self.app.app_context():
            item = db.session.scalar(
                db.select(CartItem).where(CartItem.user_id == self.user_id)
            )
            item_id = item.id
            other_user = User(full_name="Other Customer", email="other@example.com")
            other_user.set_password("correct-horse-42")
            db.session.add(other_user)
            db.session.commit()

        self.client.post(
            "/auth/logout",
            follow_redirects=True,
        )
        self.sign_in(email="other@example.com")
        response = self.client.post(
            f"/cart/update/{item_id}",
            data={"quantity": "2"},
        )
        self.assertEqual(response.status_code, 404)

    def test_unavailable_food_cannot_be_added(self):
        with self.app.app_context():
            food = db.session.get(FoodItem, self.food_id)
            food.is_available = False
            db.session.commit()
        self.sign_in()

        self.assertEqual(self.client.post(f"/cart/add/{self.food_id}").status_code, 404)


if __name__ == "__main__":
    unittest.main()
