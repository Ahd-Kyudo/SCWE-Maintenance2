import unittest
from datetime import date, datetime
from io import BytesIO
from unittest.mock import MagicMock, patch

import app as maintenance_app
from openpyxl import load_workbook
from werkzeug.security import generate_password_hash


class MaintenanceAppTests(unittest.TestCase):
    def setUp(self):
        maintenance_app.app.config.update(TESTING=True, SECRET_KEY="test-secret")
        self.client = maintenance_app.app.test_client()
        self.accounts = {
            "user": {
                "id": 1,
                "username": "user",
                "display_name": "user",
                "password_hash": generate_password_hash("user123"),
                "role": "user",
            },
            "admin": {
                "id": 2,
                "username": "admin",
                "display_name": "admin",
                "password_hash": generate_password_hash("admin123"),
                "role": "admin",
            },
        }

    def login(self, role, password=None, selected_role=None):
        username = "admin" if role == "admin" else "user"
        account = self.accounts[username]
        cursor = MagicMock()
        cursor.fetchone.return_value = account
        connection = MagicMock()
        connection.cursor.return_value = cursor
        form = {
            "username": username,
            "password": password or ("admin123" if role == "admin" else "user123"),
            "role": selected_role or role,
        }
        with patch("app.mysql.connector.connect", return_value=connection):
            return self.client.post("/login", data=form)

    def set_logged_in(self, role):
        account = self.accounts[role]
        with self.client.session_transaction() as browser_session:
            browser_session["user_id"] = account["id"]
            browser_session["username"] = account["username"]
            browser_session["name"] = account["display_name"]
            browser_session["role"] = account["role"]

    def test_dashboard_redirects_to_login_without_a_session(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/login")

    def test_registered_accounts_authenticate_with_their_database_roles(self):
        response = self.login("user")
        self.assertEqual(response.status_code, 302)
        with self.client.session_transaction() as browser_session:
            self.assertEqual(browser_session["user_id"], 1)
            self.assertEqual(browser_session["name"], "user")
            self.assertEqual(browser_session["role"], "user")

        self.client.post("/logout")
        response = self.login("admin")
        self.assertEqual(response.status_code, 302)
        with self.client.session_transaction() as browser_session:
            self.assertEqual(browser_session["user_id"], 2)
            self.assertEqual(browser_session["name"], "admin")
            self.assertEqual(browser_session["role"], "admin")

    def test_login_rejects_wrong_password_and_role(self):
        response = self.login("user", password="wrong-password")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Username, password", response.data)
        response = self.login("user", selected_role="admin")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Username, password", response.data)

    def test_dashboard_uses_registered_account_name(self):
        self.login("user")
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'id="app" class="app"', response.data)

    def test_user_cannot_access_admin_endpoints_or_switch_roles(self):
        self.login("user")
        self.assertEqual(
            self.client.patch("/api/reports/MNT-2026-0148", json={"status": "Selesai"}).status_code,
            403,
        )
        self.assertEqual(self.client.delete("/api/reports/MNT-2026-0148").status_code, 403)
        self.assertEqual(self.client.post("/api/categories", json={"name": "Baru"}).status_code, 403)
        self.assertEqual(
            self.client.post(
                "/api/damages",
                json={"category_id": 1, "name": "Jenis baru"},
            ).status_code,
            403,
        )
        self.assertEqual(self.client.get("/api/users").status_code, 403)
        self.assertEqual(self.client.post("/switch-role").status_code, 404)

    def test_report_and_category_reads_require_login(self):
        self.assertEqual(self.client.get("/api/reports").status_code, 401)
        self.assertEqual(self.client.get("/api/categories").status_code, 401)

    def test_create_report_rejects_missing_fields_before_connecting(self):
        self.login("user")
        response = self.client.post("/api/reports", json={"category": "Listrik"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.get_json()["error"],
            "Lengkapi kategori, jenis kerusakan, dan lokasi.",
        )

    def test_create_report_only_accepts_supported_buildings_and_floors(self):
        self.login("user")
        response = self.client.post(
            "/api/reports",
            json={
                "category": "Listrik",
                "damage": "Lampu mati",
                "building": "Gedung 3",
                "floor": "Lantai 11",
                "room": "Kamar 101",
            },
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("lantai 1 sampai 10", response.get_json()["error"])

    def test_create_report_rejects_overlong_description(self):
        self.login("user")
        response = self.client.post(
            "/api/reports",
            json={
                "category": "Listrik",
                "damage": "Lampu mati",
                "building": "Gedung 1",
                "floor": "Lantai 2",
                "room": "Kamar 208",
                "description": "a" * 501,
            },
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.get_json()["error"],
            "Deskripsi/catatan maksimal 500 karakter.",
        )

    def test_mysql_connection_failure_returns_clear_service_error(self):
        self.set_logged_in("user")
        with patch(
            "app.mysql.connector.connect",
            side_effect=maintenance_app.mysql.connector.Error("connection refused"),
        ):
            response = self.client.get("/api/reports")
        self.assertEqual(response.status_code, 503)
        self.assertIn("Periksa konfigurasi MySQL", response.get_json()["error"])

    def test_maintenance_exports_are_admin_only_and_validate_parameters(self):
        response = self.client.get("/admin/maintenance/export?format=csv")
        self.assertEqual(response.status_code, 403)

        self.set_logged_in("admin")
        with patch("app.database_connection") as database:
            response = self.client.get("/admin/maintenance/export?format=doc&period=today")
        self.assertEqual(response.status_code, 400)
        database.assert_not_called()

        response = self.client.get("/admin/maintenance/export?format=csv&period=quarter")
        self.assertEqual(response.status_code, 400)

    def test_maintenance_export_formats_contain_the_same_filtered_records(self):
        self.set_logged_in("admin")
        record = {
            "id": "MNT-2026-0146",
            "damage": "=HYPERLINK(\"https://example.invalid\")",
            "category": "Furniture",
            "building": "Gedung 1",
            "floor": "Lantai 1",
            "room": "Kamar 105",
            "reporter": "Nama Penghuni",
            "reported_at": datetime(2026, 12, 20, 10, 20),
            "completed_at": datetime(2026, 12, 21, 8, 30),
        }

        for export_format in ("csv", "xlsx", "pdf"):
            cursor = MagicMock()
            cursor.fetchall.return_value = [record]
            connection = MagicMock()
            connection.cursor.return_value = cursor
            database_context = MagicMock()
            database_context.__enter__.return_value = connection
            with patch(
                "app.database_connection", return_value=database_context
            ):
                response = self.client.get(
                    f"/admin/maintenance/export?format={export_format}&period=week"
                )

            self.assertEqual(response.status_code, 200)
            self.assertIn("riwayat-maintenance-week", response.headers["Content-Disposition"])
            if export_format == "csv":
                self.assertTrue(response.data.startswith(b"\xef\xbb\xbf"))
                self.assertIn(b"'=HYPERLINK", response.data)
                self.assertEqual(response.mimetype, "text/csv")
            elif export_format == "xlsx":
                workbook = load_workbook(BytesIO(response.data), read_only=True)
                self.assertEqual(
                    workbook.active["B2"].value,
                    "'=HYPERLINK(\"https://example.invalid\")",
                )
                workbook.close()
            else:
                self.assertTrue(response.data.startswith(b"%PDF"))
                self.assertIn(b"/Title (Riwayat Maintenance)", response.data)
            query, parameters = cursor.execute.call_args.args
            self.assertIn("COALESCE(completion.completed_at, r.reported_at) >=", query)
            self.assertEqual(parameters[0].weekday(), 0)

    def test_report_rows_include_the_maintenance_completion_date(self):
        cursor = MagicMock()
        cursor.fetchall.side_effect = [
            [
                {
                    "id": "MNT-2026-0146",
                    "created_at": datetime(2026, 12, 20, 10, 20),
                    "completed_at": datetime(2026, 12, 21, 8, 30),
                }
            ],
            [],
        ]

        reports = maintenance_app.fetch_reports(cursor)

        self.assertEqual(reports[0]["completed_date"], "21 Dec 2026")
        self.assertEqual(reports[0]["completed_sort_date"], "2026-12-21 08:30:00")

    def test_maintenance_period_boundaries_start_on_expected_calendar_dates(self):
        today = date(2026, 12, 22)
        self.assertIsNone(maintenance_app.maintenance_period_bounds("all", today))
        self.assertEqual(
            maintenance_app.maintenance_period_bounds("today", today),
            (datetime(2026, 12, 22), datetime(2026, 12, 23)),
        )
        self.assertEqual(
            maintenance_app.maintenance_period_bounds("week", today),
            (datetime(2026, 12, 21), datetime(2026, 12, 23)),
        )
        self.assertEqual(
            maintenance_app.maintenance_period_bounds("month", today),
            (datetime(2026, 12, 1), datetime(2026, 12, 23)),
        )
        self.assertEqual(
            maintenance_app.maintenance_period_bounds("year", today),
            (datetime(2026, 1, 1), datetime(2026, 12, 23)),
        )


if __name__ == "__main__":
    unittest.main()
