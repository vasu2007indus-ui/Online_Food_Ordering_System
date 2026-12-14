import unittest

from app import create_app, db
from app.models import FoodItem, seed_initial_data


class MenuTests(unittest.TestCase):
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

    def test_menu_shows_seeded_food_and_local_image(self):
        response = self.client.get("/menu")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Masala Dosa", response.data)
        self.assertIn(b"189.00", response.data)
        image_response = self.client.get("/static/images/masala-dosa.svg")
        self.assertEqual(image_response.status_code, 200)
        self.assertIn(b"<svg", image_response.data)
        image_response.close()

    def test_food_without_custom_image_uses_valid_fallback_image(self):
        with self.app.app_context():
            food = FoodItem(
                name="Fallback Image Dish",
                description="A dish without a custom image.",
                price="12.00",
                image_url=None,
                is_available=True,
            )
            db.session.add(food)
            db.session.commit()
            food_id = food.id

        response = self.client.get("/menu")
        self.assertIn(b"images/food-default.svg", response.data)

        detail_response = self.client.get(f"/food/{food_id}")
        self.assertIn(b"images/food-default.svg", detail_response.data)
        image_response = self.client.get("/static/images/food-default.svg")
        self.assertEqual(image_response.status_code, 200)
        self.assertIn(b"<svg", image_response.data)
        image_response.close()

    def test_search_filters_by_food_name(self):
        response = self.client.get("/menu?q=chicken")

        self.assertIn(b"Herb Grilled Chicken", response.data)
        self.assertNotIn(b"Masala Dosa", response.data)

    def test_category_filters_food_items(self):
        response = self.client.get("/menu?category=vegetarian")

        self.assertIn(b"Paneer Tikka Bowl", response.data)
        self.assertNotIn(b"Herb Grilled Chicken", response.data)

    def test_categories_page_lists_seeded_categories(self):
        response = self.client.get("/categories")

        self.assertEqual(response.status_code, 200)
        for name in (
            b"Vegetarian",
            b"Non-Vegetarian",
            b"Breakfast",
            b"Lunch",
            b"Dinner",
            b"Snacks",
            b"Desserts",
            b"Beverages",
        ):
            self.assertIn(name, response.data)

    def test_food_details_and_unavailable_food(self):
        with self.app.app_context():
            food = db.session.scalar(
                db.select(FoodItem).where(FoodItem.name == "Masala Dosa")
            )
            food_id = food.id

        response = self.client.get(f"/food/{food_id}")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Crisp rice crepe", response.data)

        with self.app.app_context():
            food = db.session.get(FoodItem, food_id)
            food.is_available = False
            db.session.commit()

        self.assertEqual(self.client.get(f"/food/{food_id}").status_code, 404)

    def test_invalid_category_returns_not_found(self):
        self.assertEqual(
            self.client.get("/menu?category=not-a-category").status_code,
            404,
        )

    def test_deleted_starter_food_is_not_reseeded(self):
        with self.app.app_context():
            for food in FoodItem.query.all():
                db.session.delete(food)
            db.session.commit()

            seed_initial_data()

            self.assertEqual(FoodItem.query.count(), 0)

    def test_search_wildcards_are_treated_as_literal_text(self):
        response = self.client.get("/menu?q=%25")

        self.assertIn(b"No dishes found", response.data)
        self.assertNotIn(b"Masala Dosa", response.data)


if __name__ == "__main__":
    unittest.main()
