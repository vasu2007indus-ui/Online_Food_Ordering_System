import unittest
from decimal import Decimal

from app import create_app, db
from app.models import CartItem, FoodItem, Order, User


class OrderTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "test-secret-key",
                "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
                "WTF_CSRF_ENABLED": False,
                "DELIVERY_FEE": Decimal("50.00"),
            }
        )
        self.client = self.app.test_client()

        with self.app.app_context():
            user = User(
                full_name="Order Customer",
                email="order@example.com",
                phone="+91 98765 43210",
                address="42 Test Road, Sample City",
            )
            user.set_password("correct-horse-42")
            db.session.add(user)
            food = db.session.scalar(
                db.select(FoodItem).where(FoodItem.name == "Masala Dosa")
            )
            db.session.add(CartItem(user=user, food_item=food, quantity=2))
            db.session.commit()
            self.user_id = user.id

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
            db.engine.dispose()

    def sign_in(self, email="order@example.com"):
        return self.client.post(
            "/auth/login",
            data={"email": email, "password": "correct-horse-42"},
            follow_redirects=True,
        )

    def place_order(self, address="42 New Street, Sample City", phone="+91 91234 56789"):
        return self.client.post(
            "/checkout",
            data={
                "delivery_address": address,
                "delivery_phone": phone,
            },
            follow_redirects=True,
        )

    def test_checkout_creates_order_payment_snapshots_and_clears_cart(self):
        self.sign_in()
        response = self.place_order()

        self.assertIn(b"Order tracking", response.data)
        self.assertIn(b"Cash on Delivery", response.data)
        with self.app.app_context():
            order = db.session.scalar(
                db.select(Order).where(Order.user_id == self.user_id)
            )
            self.assertIsNotNone(order)
            self.assertEqual(order.status, "Pending")
            self.assertEqual(order.subtotal, Decimal("378.00"))
            self.assertEqual(order.delivery_fee, Decimal("50.00"))
            self.assertEqual(order.total_amount, Decimal("428.00"))
            self.assertEqual(order.delivery_address, "42 New Street, Sample City")
            self.assertEqual(order.delivery_phone, "+91 91234 56789")
            self.assertEqual(order.payment.method, "Cash on Delivery")
            self.assertEqual(order.payment.status, "Pending")
            self.assertEqual(order.payment.amount, Decimal("428.00"))
            self.assertEqual(len(order.details), 1)
            self.assertEqual(order.details[0].food_name, "Masala Dosa")
            self.assertEqual(order.details[0].unit_price, Decimal("189.00"))
            self.assertEqual(order.details[0].quantity, 2)
            self.assertEqual(CartItem.query.count(), 0)

    def test_checkout_prefills_saved_delivery_details(self):
        self.sign_in()
        response = self.client.get("/checkout")

        self.assertIn(b"42 Test Road, Sample City", response.data)
        self.assertIn(b"+91 98765 43210", response.data)

    def test_invalid_delivery_details_do_not_create_order_or_empty_cart(self):
        self.sign_in()
        response = self.place_order(address="Short", phone="not-a-phone")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"between 10 and 1000 characters", response.data)
        self.assertIn(b"Use digits and standard phone punctuation only.", response.data)
        with self.app.app_context():
            self.assertEqual(Order.query.count(), 0)
            self.assertEqual(CartItem.query.count(), 1)

    def test_empty_cart_cannot_be_checked_out(self):
        self.sign_in()
        with self.app.app_context():
            CartItem.query.delete()
            db.session.commit()

        response = self.client.get("/checkout", follow_redirects=True)
        self.assertIn(b"Your cart is empty", response.data)

    def test_order_history_and_tracking_are_customer_scoped(self):
        self.sign_in()
        self.place_order()
        with self.app.app_context():
            order = db.session.scalar(
                db.select(Order).where(Order.user_id == self.user_id)
            )
            order_id = order.id
            other_user = User(full_name="Other Customer", email="other@example.com")
            other_user.set_password("correct-horse-42")
            db.session.add(other_user)
            db.session.commit()

        history = self.client.get("/orders")
        self.assertIn(b"Track order", history.data)
        self.client.post("/auth/logout", follow_redirects=True)
        self.sign_in(email="other@example.com")

        self.assertEqual(self.client.get(f"/orders/{order_id}").status_code, 404)
        self.assertEqual(
            self.client.get(f"/orders/{order_id}/tracking").status_code,
            404,
        )


if __name__ == "__main__":
    unittest.main()
