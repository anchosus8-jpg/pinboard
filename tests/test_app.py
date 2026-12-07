import tempfile
import unittest
from pathlib import Path

import app as pinboard


class PinBoardTestCase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_db_name = pinboard.DB_NAME
        pinboard.DB_NAME = Path(self.temp_dir.name) / "test.db"
        pinboard.init_db()
        self.client = pinboard.app.test_client()

    def tearDown(self):
        pinboard.DB_NAME = self.original_db_name
        self.temp_dir.cleanup()

    def test_search_includes_description_and_is_case_insensitive(self):
        response = self.client.get("/api/pins?q=НАТУРАЛЬНЫМ")

        self.assertEqual(response.status_code, 200)
        pins = response.get_json()
        self.assertEqual(len(pins), 1)
        self.assertEqual(pins[0]["title"], "Тёплый минимализм")

    def test_search_strips_leading_hashtag(self):
        response = self.client.get("/api/pins?q=%23%D0%9F%D0%A0%D0%98%D0%A0%D0%9E%D0%94%D0%90")

        self.assertEqual(response.status_code, 200)
        pins = response.get_json()
        self.assertTrue(pins)
        self.assertTrue(any(pin["tag"] == "Природа" for pin in pins))

    def test_auth_forms_validate_and_explain_demo_state(self):
        invalid = self.client.post(
            "/register",
            data={
                "username": "Андрей",
                "email": "andrey@example.com",
                "password": "short",
                "demo_ack": "on",
            },
        )
        self.assertIn("не менее 8 символов", invalid.get_data(as_text=True))

        valid = self.client.post(
            "/register",
            data={
                "username": "Андрей",
                "email": "andrey@example.com",
                "password": "long-enough-password",
                "demo_ack": "on",
            },
        )
        self.assertIn("аккаунт не создан", valid.get_data(as_text=True))

    def test_login_validates_fields_without_claiming_success(self):
        invalid = self.client.post(
            "/login",
            data={"email": "not-an-email", "password": "password"},
        )
        self.assertIn("корректный адрес", invalid.get_data(as_text=True))

        valid = self.client.post(
            "/login",
            data={"email": "andrey@example.com", "password": "password"},
        )
        self.assertEqual(valid.status_code, 200)
        self.assertIn("учётных записей", valid.get_data(as_text=True))

    def test_forgot_password_does_not_claim_to_send_email(self):
        response = self.client.post(
            "/forgot-password",
            data={"email": "andrey@example.com"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("письмо не отправлено", response.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
