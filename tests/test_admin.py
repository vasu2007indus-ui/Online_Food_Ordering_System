import unittest
from decimal import Decimal

from app import create_app, db
from app.models import (
    CartItem,
    Category,
    FoodItem,
    Order,
    OrderDetail,
    Payment,
    User,
)


class AdminTests(unittest.TestCase):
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
            customer = User(
                full_name="Test Customer",
                email="customer@example.com",
            )
            customer.set_password("customer-password")
            db.session.add_all([admin, customer])
            category = db.session.scalar(
                db.select(Category).where(Category.slug == "vegetarian")
            )
            food = db.session.scalar(
                db.select(FoodItem).where(FoodItem.name == "Masala Dosa")
            )
            self.category_id = category.id
            self.food_id = food.id
            self.customer_id = customer.id
            db.session.commit()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
            db.engine.dispose()

    def sign_in_admin(self):
        return self.client.post(
            "/admin/login",
            data={
                "email": "admin@example.com",
                "password": "strong-admin-password",
            },
            follow_redirects=True,
        )

    def create_order(self, status="Pending", order_number="ORD-ADMIN-TEST"):
        with self.app.app_context():
            customer = db.session.scalar(
                db.select(User).where(User.email == "customer@example.com")
            )
            order = Order(
                order_number=order_number,
                user_id=customer.id,
                status=status,
                subtotal=Decimal("100.00"),
                delivery_fee=Decimal("50.00"),
                total_amount=Decimal("150.00"),
                delivery_address="42 Test Road, Sample City",
                delivery_phone="+91 98765 43210",
            )
            order.details.append(
                OrderDetail(
                    food_item_id=self.food_id,
                    food_name="Admin Test Dish",
                    unit_price=Decimal("100.00"),
                    quantity=1,
                )
            )
            order.payment = Payment(
                method="Cash on Delivery",
                status="Pending",
                amount=Decimal("150.00"),
            )
            db.session.add(order)
            db.session.commit()
            return order.id, order.payment.id

    def test_admin_pages_require_an_admin_account(self):
        guest_response = self.client.get("/admin/")
        self.assertEqual(guest_response.status_code, 302)
        self.assertIn("/admin/login", guest_response.headers["Location"])

        self.client.post(
            "/auth/login",
            data={
                "email": "customer@example.com",
                "password": "customer-password",
            },
        )
        self.assertEqual(self.client.get("/admin/").status_code, 403)

    def test_admin_login_rejects_customer_accounts(self):
        response = self.client.post(
            "/admin/login",
            data={
                "email": "customer@example.com",
                "password": "customer-password",
            },
            follow_redirects=True,
        )

        self.assertIn(b"Invalid admin email address or password.", response.data)
        self.assertNotIn(b"Restaurant management", response.data)

    def test_customer_registration_cannot_grant_admin_privileges(self):
        response = self.client.post(
            "/auth/register",
            data={
                "full_name": "Public Customer",
                "email": "public@example.com",
                "password": "customer-password-123",
                "confirm_password": "customer-password-123",
                "is_admin": "true",
            },
        )
        self.assertEqual(response.status_code, 302)
        with self.app.app_context():
            user = db.session.scalar(
                db.select(User).where(User.email == "public@example.com")
            )
            self.assertFalse(user.is_admin)

    def test_admin_management_pages_render(self):
        self.sign_in_admin()
        order_id, _ = self.create_order()
        paths = (
            "/admin/",
            "/admin/foods",
            "/admin/foods/new",
            f"/admin/foods/{self.food_id}/edit",
            "/admin/categories",
            "/admin/categories/new",
            f"/admin/categories/{self.category_id}/edit",
            "/admin/customers",
            f"/admin/customers/{self.customer_id}",
            "/admin/orders",
            f"/admin/orders/{order_id}",
            "/admin/payments",
            "/admin/reports",
        )
        for path in paths:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)

    def test_customer_deactivation_invalidates_existing_customer_session(self):
        customer_client = self.app.test_client()
        customer_client.post(
            "/auth/login",
            data={
                "email": "customer@example.com",
                "password": "customer-password",
            },
        )
        self.sign_in_admin()

        response = self.client.post(
            f"/admin/customers/{self.customer_id}/toggle-status",
            follow_redirects=True,
        )

        self.assertIn(b"Customer account deactivated.", response.data)
        cart_response = customer_client.get("/cart/")
        self.assertEqual(cart_response.status_code, 302)
        self.assertIn("/auth/login", cart_response.headers["Location"])
        with self.app.app_context():
            customer = db.session.get(User, self.customer_id)
            self.assertFalse(customer.is_active)

    def test_admin_can_update_order_and_payment_statuses(self):
        order_id, payment_id = self.create_order()
        self.sign_in_admin()

        response = self.client.post(
            f"/admin/orders/{order_id}/status",
            data={"status": "Delivered"},
            follow_redirects=True,
        )
        self.assertIn(b"Order status updated.", response.data)
        with self.app.app_context():
            order = db.session.get(Order, order_id)
            self.assertEqual(order.status, "Delivered")

        response = self.client.post(
            f"/admin/orders/{order_id}/status",
            data={"status": "Unknown"},
            follow_redirects=True,
        )
        self.assertIn(b"Choose a valid order status.", response.data)
        with self.app.app_context():
            order = db.session.get(Order, order_id)
            self.assertEqual(order.status, "Delivered")

        response = self.client.post(
            f"/admin/payments/{payment_id}/status",
            data={"status": "Paid"},
            follow_redirects=True,
        )
        self.assertIn(b"Payment status updated.", response.data)
        with self.app.app_context():
            payment = db.session.get(Payment, payment_id)
            self.assertEqual(payment.status, "Paid")
            self.assertIsNotNone(payment.paid_at)

        self.client.post(
            f"/admin/payments/{payment_id}/status",
            data={"status": "Failed"},
        )
        with self.app.app_context():
            payment = db.session.get(Payment, payment_id)
            self.assertEqual(payment.status, "Failed")
            self.assertIsNone(payment.paid_at)

    def test_sales_report_uses_delivered_orders_and_paid_delivered_payments(self):
        self.create_order(status="Delivered")
        _, payment_id = self.create_order(
            status="Delivered",
            order_number="ORD-ADMIN-UNPAID",
        )
        with self.app.app_context():
            payment = db.session.get(Payment, payment_id)
            payment.status = "Paid"
            db.session.commit()

        self.sign_in_admin()
        response = self.client.get("/admin/reports")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"300.00", response.data)
        self.assertIn(b"150.00", response.data)
        self.assertIn(b"2", response.data)
        self.assertIn(b"Admin Test Dish", response.data)

    def test_admin_can_create_update_and_delete_food_items(self):
        self.sign_in_admin()
        response = self.client.post(
            "/admin/foods/new",
            data={
                "name": "Admin Created Dish",
                "description": "A test dish created by an admin.",
                "price": "125.50",
                "image_url": "images/masala-dosa.svg",
                "category_ids": [str(self.category_id)],
                "is_available": "y",
            },
            follow_redirects=True,
        )
        self.assertIn(b"Admin Created Dish", response.data)

        with self.app.app_context():
            food = db.session.scalar(
                db.select(FoodItem).where(FoodItem.name == "Admin Created Dish")
            )
            self.assertEqual(food.price, Decimal("125.50"))
            food_id = food.id

        response = self.client.post(
            f"/admin/foods/{food_id}/edit",
            data={
                "name": "Updated Dish",
                "description": "Updated description.",
                "price": "135.00",
                "image_url": "",
                "category_ids": [str(self.category_id)],
                "is_available": "y",
            },
            follow_redirects=True,
        )
        self.assertIn(b"Updated Dish", response.data)

        response = self.client.post(
            f"/admin/foods/{food_id}/delete",
            follow_redirects=True,
        )
        self.assertNotIn(b"Updated Dish", response.data)
        with self.app.app_context():
            self.assertIsNone(db.session.get(FoodItem, food_id))

    def test_invalid_food_image_location_is_rejected(self):
        self.sign_in_admin()
        response = self.client.post(
            "/admin/foods/new",
            data={
                "name": "Bad Image Dish",
                "description": "Invalid image path test.",
                "price": "25.00",
                "image_url": "images/missing-file.jpg",
                "category_ids": [str(self.category_id)],
                "is_available": "y",
            },
            follow_redirects=True,
        )
        self.assertIn(b"existing file inside app/static/images", response.data)
        with self.app.app_context():
            self.assertIsNone(
                db.session.scalar(
                    db.select(FoodItem).where(FoodItem.name == "Bad Image Dish")
                )
            )

    def test_deleting_food_keeps_order_snapshot_and_removes_cart_entry(self):
        self.sign_in_admin()
        with self.app.app_context():
            food = db.session.get(FoodItem, self.food_id)
            customer = db.session.scalar(
                db.select(User).where(User.email == "customer@example.com")
            )
            order = Order(
                order_number="ORD-ADMIN-DELETE",
                user_id=customer.id,
                subtotal=food.price,
                delivery_fee=Decimal("50.00"),
                total_amount=food.price + Decimal("50.00"),
                delivery_address="42 Test Road, Sample City",
                delivery_phone="+91 98765 43210",
            )
            detail = OrderDetail(
                order=order,
                food_item=food,
                food_name=food.name,
                unit_price=food.price,
                quantity=1,
            )
            cart_item = CartItem(
                user=customer,
                food_item=food,
                quantity=1,
            )
            db.session.add_all([order, detail, cart_item])
            db.session.commit()
            detail_id = detail.id
            cart_item_id = cart_item.id

        response = self.client.post(
            f"/admin/foods/{self.food_id}/delete",
            follow_redirects=True,
        )
        self.assertIn(b"Food item deleted.", response.data)
        with self.app.app_context():
            detail = db.session.get(OrderDetail, detail_id)
            self.assertEqual(detail.food_name, "Masala Dosa")
            self.assertIsNone(detail.food_item_id)
            self.assertIsNone(db.session.get(CartItem, cart_item_id))

    def test_admin_can_manage_categories_and_deletion_keeps_food(self):
        self.sign_in_admin()
        response = self.client.post(
            "/admin/categories/new",
            data={
                "name": "Late Night",
                "description": "Late night dishes.",
            },
            follow_redirects=True,
        )
        self.assertIn(b"late-night", response.data)
        with self.app.app_context():
            category = db.session.scalar(
                db.select(Category).where(Category.slug == "late-night")
            )
            category_id = category.id

        response = self.client.post(
            f"/admin/categories/{category_id}/edit",
            data={
                "name": "After Hours",
                "description": "Updated category.",
            },
            follow_redirects=True,
        )
        self.assertIn(b"after-hours", response.data)

        response = self.client.post(
            f"/admin/categories/{category_id}/delete",
            follow_redirects=True,
        )
        self.assertNotIn(b"After Hours", response.data)
        with self.app.app_context():
            food = db.session.get(FoodItem, self.food_id)
            self.assertIsNotNone(food)

    def test_admin_creation_command_hides_password_and_hashes_it(self):
        result = self.app.test_cli_runner().invoke(
            args=["create-admin"],
            input=(
                "new-admin@example.com\n"
                "New Admin\n"
                "A-very-strong-admin-password-123\n"
                "A-very-strong-admin-password-123\n"
            ),
        )

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("Admin account created.", result.output)
        self.assertNotIn("A-very-strong-admin-password-123", result.output)
        with self.app.app_context():
            user = db.session.scalar(
                db.select(User).where(User.email == "new-admin@example.com")
            )
            self.assertTrue(user.is_admin)
            self.assertTrue(user.check_password("A-very-strong-admin-password-123"))
            self.assertNotEqual(user.password_hash, "A-very-strong-admin-password-123")


if __name__ == "__main__":
    unittest.main()
