import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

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
        response = self.client.get(
            "/api/pins?q=%23%D0%9F%D0%A0%D0%98%D0%A0%D0%9E%D0%94%D0%90"
        )

        self.assertEqual(response.status_code, 200)
        pins = response.get_json()
        self.assertTrue(pins)
        self.assertTrue(any(pin["tag"] == "Природа" for pin in pins))

    def test_catalog_has_100_unique_cc0_images_with_source_links(self) -> None:
        pins = pinboard.get_pins()

        self.assertEqual(len(pins), 100)
        self.assertEqual(len({pin["image_url"] for pin in pins}), 100)
        self.assertTrue(all(pin["license"] == "CC0 1.0" for pin in pins))
        self.assertTrue(all(pin["source_url"].startswith("https://") for pin in pins))

    def test_catalog_does_not_repeat_met_museum_artwork(self) -> None:
        museum_pins = [
            pin for pin in pinboard.get_pins()
            if pin["creator"] == "The Metropolitan Museum of Art"
        ]

        self.assertEqual(
            len(museum_pins),
            len({pin["source_title"] for pin in museum_pins}),
        )

    def test_init_db_replaces_legacy_picsum_seed_records(self) -> None:
        connection = sqlite3.connect(pinboard.DB_NAME)
        try:
            connection.execute(
                """
                INSERT INTO pins (title, description, image_url, tag, height_class)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    "Old sample",
                    "",
                    "https://picsum.photos/id/999/500/500",
                    "Test",
                    "medium",
                ),
            )
            connection.commit()
        finally:
            connection.close()

        pinboard.init_db()
        pins = pinboard.get_pins()

        self.assertEqual(len(pins), 100)
        self.assertFalse(
            any(pin["image_url"].startswith("https://picsum.photos/") for pin in pins)
        )

    def test_init_db_removes_records_retired_from_catalog(self) -> None:
        connection = sqlite3.connect(pinboard.DB_NAME)
        try:
            connection.execute(
                """
                INSERT INTO pins (
                    title, description, image_url, tag, height_class, source_url
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    "Retired duplicate",
                    "",
                    "https://example.test/retired-duplicate.jpg",
                    "Дизайн",
                    "tall",
                    "https://www.rawpixel.com/image/9977089/image-background-art-pattern",
                ),
            )
            connection.commit()
        finally:
            connection.close()

        pinboard.init_db()
        pins = pinboard.get_pins()

        self.assertEqual(len(pins), 100)
        self.assertFalse(
            any(
                pin["source_url"]
                == "https://www.rawpixel.com/image/9977089/image-background-art-pattern"
                for pin in pins
            )
        )

    def test_init_db_updates_catalog_image_urls_without_duplicating_pins(self) -> None:
        original_pin = pinboard.get_pins()[0]
        connection = sqlite3.connect(pinboard.DB_NAME)
        try:
            connection.execute(
                "UPDATE pins SET image_url = ? WHERE source_url = ?",
                ("https://example.test/old-preview.jpg", original_pin["source_url"]),
            )
            connection.commit()
        finally:
            connection.close()

        pinboard.init_db()
        pins = pinboard.get_pins()
        updated_pin = next(
            pin for pin in pins if pin["source_url"] == original_pin["source_url"]
        )

        self.assertEqual(len(pins), 100)
        self.assertEqual(updated_pin["image_url"], original_pin["image_url"])

    def test_vercel_runtime_initializes_database_in_writable_temp_storage(self) -> None:
        with (
            patch.dict("os.environ", {"VERCEL": "1"}),
            patch("app.tempfile.gettempdir", return_value=self.temp_dir.name),
        ):
            pinboard.DB_NAME = pinboard.get_database_path()
            pinboard.initialize_vercel_database()
            response = self.client.get("/api/pins")

        self.assertEqual(pinboard.DB_NAME.parent, Path(self.temp_dir.name))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.get_json()), 100)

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
