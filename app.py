import csv
import html
import os
import re
import secrets
import certifi
import pymysql
import os
import ssl
from contextlib import contextmanager
from datetime import date, datetime, time, timedelta
from io import BytesIO, StringIO
from uuid import uuid4

from flask import (
    Flask,
    Response,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
from openpyxl import Workbook
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    LongTable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    TableStyle,
)
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "scwe-maintenance-demo-key")
app.config["MAX_CONTENT_LENGTH"] = 7 * 1024 * 1024

VALID_STATUSES = {"Menunggu", "Diproses", "Selesai", "Ditolak"}
VALID_BUILDINGS = {"Gedung 1", "Gedung 2"}
VALID_FLOORS = {f"Lantai {number}" for number in range(1, 11)}
NIM_PATTERN = re.compile(r"^\d{6,20}$")


def normalize_name(value):
    return " ".join(str(value).lower().split())

@contextmanager
def database_connection():
    ssl_context = ssl.create_default_context(
        cafile=certifi.where()
    )

    connection = pymysql.connect(
        host=os.environ["DB_HOST"],
        port=int(os.environ.get("DB_PORT", "4000")),
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        database=os.environ["DB_NAME"],
        ssl=ssl_context,
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=False,
        connect_timeout=20
    )

    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()

def current_role():
    return session.get("role")


def api_error(message, status=400):
    return jsonify({"error": message}), status


def format_datetime(value):
    return value.strftime("%d %b %Y") if value else ""


def fetch_report(cursor, ticket_code):
    cursor.execute(
        """
        SELECT r.ticket_code AS id, c.name AS category, d.name AS damage,
               r.building, r.floor, r.room, r.reporter,
               r.reported_at AS created_at, r.status,
               r.rejection_reason AS reason, r.description, r.image,
               (SELECT MAX(u.created_at)
                FROM report_updates AS u
                WHERE u.report_id = r.id AND u.title = 'Selesai diperbaiki')
                   AS completed_at
        FROM reports AS r
        JOIN categories AS c ON c.id = r.category_id
        JOIN damage_types AS d ON d.id = r.damage_type_id
        WHERE r.ticket_code = %s
        """,
        (ticket_code,),
    )
    report = cursor.fetchone()
    if not report:
        return None

    created_at = report.pop("created_at")
    completed_at = report.pop("completed_at") or created_at
    report["date"] = format_datetime(created_at)
    report["sort_date"] = created_at.isoformat(sep=" ") if created_at else ""
    report["completed_date"] = format_datetime(completed_at)
    report["completed_sort_date"] = (
        completed_at.isoformat(sep=" ") if completed_at else ""
    )
    cursor.execute(
        """
        SELECT title, note, created_at
        FROM report_updates
        WHERE report_id = (SELECT id FROM reports WHERE ticket_code = %s)
        ORDER BY created_at, id
        """,
        (ticket_code,),
    )
    report["updates"] = [
        {
            "title": update["title"],
            "note": update["note"],
            "date": update["created_at"].strftime("%d %b %Y · %H:%M"),
        }
        for update in cursor.fetchall()
    ]
    return report


def fetch_reports(cursor, reporter_id=None):
    query = """
        SELECT r.ticket_code AS id, c.name AS category, d.name AS damage,
               r.building, r.floor, r.room, r.reporter,
               r.reported_at AS created_at, r.status,
               r.rejection_reason AS reason, r.description, r.image,
               (SELECT MAX(u.created_at)
                FROM report_updates AS u
                WHERE u.report_id = r.id AND u.title = 'Selesai diperbaiki')
                   AS completed_at
        FROM reports AS r
        JOIN categories AS c ON c.id = r.category_id
        JOIN damage_types AS d ON d.id = r.damage_type_id
    """
    parameters = ()
    if reporter_id is not None:
        query += " WHERE r.users_id = %s"
        parameters = (reporter_id,)
    query += " ORDER BY r.reported_at DESC, r.id DESC"
    cursor.execute(query, parameters)
    reports = cursor.fetchall()
    if not reports:
        return []

    report_ids = [report["id"] for report in reports]
    placeholders = ", ".join(["%s"] * len(report_ids))
    cursor.execute(
        f"""
        SELECT u.title, u.note, u.created_at, r.ticket_code
        FROM report_updates AS u
        JOIN reports AS r ON r.id = u.report_id
        WHERE r.ticket_code IN ({placeholders})
        ORDER BY u.created_at, u.id
        """,
        tuple(report_ids),
    )
    updates_by_report = {report_id: [] for report_id in report_ids}
    for update in cursor.fetchall():
        updates_by_report[update["ticket_code"]].append(
            {
                "title": update["title"],
                "note": update["note"],
                "date": update["created_at"].strftime("%d %b %Y · %H:%M"),
            }
        )

    for report in reports:
        created_at = report.pop("created_at")
        completed_at = report.pop("completed_at") or created_at
        report["date"] = format_datetime(created_at)
        report["sort_date"] = created_at.isoformat(sep=" ") if created_at else ""
        report["completed_date"] = format_datetime(completed_at)
        report["completed_sort_date"] = (
            completed_at.isoformat(sep=" ") if completed_at else ""
        )
        report["updates"] = updates_by_report[report["id"]]
    return reports


MAINTENANCE_EXPORT_COLUMNS = (
    ("id", "ID Laporan"),
    ("damage", "Jenis Kerusakan"),
    ("category", "Kategori"),
    ("building", "Gedung"),
    ("floor", "Lantai"),
    ("room", "Lokasi"),
    ("reporter", "Pelapor"),
    ("reported_at", "Tanggal Laporan"),
    ("completed_at", "Tanggal Selesai"),
)
MAINTENANCE_PERIODS = {"all", "today", "week", "month", "year"}


def maintenance_period_bounds(period, today=None):
    today = today or date.today()
    if period == "all":
        return None
    if period == "today":
        start = today
    elif period == "week":
        start = today - timedelta(days=today.weekday())
    elif period == "month":
        start = today.replace(day=1)
    elif period == "year":
        start = today.replace(month=1, day=1)
    else:
        raise ValueError("Periode ekspor tidak valid.")
    return (
        datetime.combine(start, time.min),
        datetime.combine(today + timedelta(days=1), time.min),
    )


def fetch_maintenance_records(cursor, period):
    bounds = maintenance_period_bounds(period)
    query = """
        SELECT r.ticket_code AS id, d.name AS damage, c.name AS category,
               r.building, r.floor, r.room, r.reporter,
               r.reported_at AS reported_at,
               COALESCE(completion.completed_at, r.reported_at) AS completed_at
        FROM reports AS r
        JOIN categories AS c ON c.id = r.category_id
        JOIN damage_types AS d ON d.id = r.damage_type_id
        LEFT JOIN (
            SELECT report_id, MAX(created_at) AS completed_at
            FROM report_updates
            WHERE title = 'Selesai diperbaiki'
            GROUP BY report_id
        ) AS completion ON completion.report_id = r.id
        WHERE r.status = 'Selesai'
    """
    parameters = ()
    if bounds:
        query += """
          AND COALESCE(completion.completed_at, r.reported_at) >= %s
          AND COALESCE(completion.completed_at, r.reported_at) < %s
        """
        parameters = bounds
    query += " ORDER BY completed_at DESC, r.id DESC"
    cursor.execute(query, parameters)
    return cursor.fetchall()


def export_cell(value):
    value = "" if value is None else str(value)
    if value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def display_export_datetime(value):
    return value.strftime("%d-%m-%Y %H:%M") if value else ""


def maintenance_export_rows(records):
    rows = []
    for record in records:
        rows.append(
            [
                export_cell(
                    display_export_datetime(record[column])
                    if column.endswith("_at")
                    else record[column]
                )
                for column, _ in MAINTENANCE_EXPORT_COLUMNS
            ]
        )
    return rows


def fetch_categories(cursor):
    cursor.execute("SELECT id, name, icon FROM categories ORDER BY name")
    categories = cursor.fetchall()
    if not categories:
        return []
    category_ids = [category["id"] for category in categories]
    placeholders = ", ".join(["%s"] * len(category_ids))
    cursor.execute(
        f"""
        SELECT id, category_id, name
        FROM damage_types
        WHERE category_id IN ({placeholders})
        ORDER BY name
        """,
        tuple(category_ids),
    )
    damages_by_category = {category_id: [] for category_id in category_ids}
    damage_records_by_category = {category_id: [] for category_id in category_ids}
    for damage in cursor.fetchall():
        damages_by_category[damage["category_id"]].append(damage["name"])
        damage_records_by_category[damage["category_id"]].append(
            {"id": damage["id"], "name": damage["name"]}
        )
    return [
        {
            "id": category["id"],
            "name": category["name"],
            "icon": category["icon"],
            "damages": damages_by_category[category["id"]],
            "damage_records": damage_records_by_category[category["id"]],
        }
        for category in categories
    ]


def add_report_update(cursor, ticket_code, title, note):
    cursor.execute(
        """
        INSERT INTO report_updates (report_id, title, note)
        SELECT id, %s, %s FROM reports WHERE ticket_code = %s
        """,
        (title, note, ticket_code),
    )


@app.errorhandler(pymysql.MySQLError)
def handle_database_error(error):
    app.logger.exception("MySQL database operation failed: %s", error)
    if request.path.startswith("/api/"):
        return api_error("Database tidak dapat diakses. Periksa konfigurasi MySQL.", 503)
    return "Database tidak dapat diakses. Periksa konfigurasi MySQL.", 503


@app.get("/")
def home():
    if not current_role():
        return redirect(url_for("login"))
    return render_template("index.html", role=current_role(), name=session.get("name", ""))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        selected_role = request.form.get("role")
        if not username or not password or selected_role not in ("user", "admin"):
            return render_template(
                "login.html",
                error="Masukkan NIM/username, password, dan role yang valid.",
            )
        with database_connection() as connection:
            cursor = connection.cursor(dictionary=True)
            try:
                cursor.execute(
                    """
                    SELECT id, username, display_name, password_hash, role,
                           is_active, status
                    FROM users
                    WHERE username = %s
                    """,
                    (username,),
                )
                account = cursor.fetchone()
            finally:
                cursor.close()
        if (
            not account
            or account["role"] != selected_role
            or not check_password_hash(account["password_hash"], password)
        ):
            return render_template(
                "login.html", error="NIM/username, password, atau jenis akun tidak sesuai."
            )
        if account["status"] == "pending":
            return render_template(
                "login.html", error="Akun Anda masih menunggu persetujuan admin."
            )
        if account["status"] == "rejected" or not account["is_active"]:
            return render_template(
                "login.html", error="Akun tidak aktif. Hubungi pengelola asrama."
            )
        session.clear()
        session["user_id"] = account["id"]
        session["username"] = account["username"]
        session["role"] = account["role"]
        session["name"] = account["display_name"]
        return redirect(url_for("home"))
    return render_template("login.html")


@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/change-password", methods=["GET", "POST"])
def change_password():
    if not current_role() or not session.get("user_id"):
        return redirect(url_for("login"))
    if request.method == "GET":
        return render_template("change_password.html")

    old_password = request.form.get("old_password", "")
    new_password = request.form.get("new_password", "")
    confirm_password = request.form.get("confirm_password", "")
    if len(new_password) < 8:
        return render_template(
            "change_password.html", error="Password baru minimal 8 karakter."
        )
    if new_password != confirm_password:
        return render_template(
            "change_password.html", error="Konfirmasi password baru tidak sama."
        )

    with database_connection() as connection:
        cursor = connection.cursor(dictionary=True)
        try:
            cursor.execute(
                "SELECT password_hash FROM users WHERE id = %s",
                (session["user_id"],),
            )
            account = cursor.fetchone()
            if not account or not check_password_hash(
                account["password_hash"], old_password
            ):
                return render_template(
                    "change_password.html", error="Password lama tidak sesuai."
                )
            cursor.execute(
                "UPDATE users SET password_hash = %s WHERE id = %s",
                (
                    generate_password_hash(new_password),
                    session["user_id"],
                ),
            )
        finally:
            cursor.close()

    return render_template(
        "change_password.html", success="Password berhasil diperbarui."
    )


@app.get("/api/reports")
def get_reports():
    if not current_role():
        return api_error("Silakan masuk terlebih dahulu.", 401)
    reporter_id = session["user_id"] if current_role() == "user" else None
    with database_connection() as connection:
        cursor = connection.cursor(dictionary=True)
        try:
            return jsonify(fetch_reports(cursor, reporter_id))
        finally:
            cursor.close()


@app.get("/admin/maintenance/export")
def export_maintenance():
    if current_role() != "admin":
        return api_error("Hanya admin yang dapat mengekspor riwayat maintenance.", 403)

    export_format = request.args.get("format", "").lower()
    period = request.args.get("period", "all").lower()
    if export_format not in {"csv", "xlsx", "pdf"}:
        return api_error("Format ekspor tidak valid.", 400)
    if period not in MAINTENANCE_PERIODS:
        return api_error("Periode ekspor tidak valid.", 400)

    with database_connection() as connection:
        cursor = connection.cursor(dictionary=True)
        try:
            records = fetch_maintenance_records(cursor, period)
        finally:
            cursor.close()

    rows = maintenance_export_rows(records)
    headers = [label for _, label in MAINTENANCE_EXPORT_COLUMNS]
    period_labels = {
        "all": "Semua",
        "today": "Hari Ini",
        "week": "Minggu Ini",
        "month": "Bulan Ini",
        "year": "Tahun Ini",
    }
    extension = "xlsx" if export_format == "xlsx" else export_format
    filename = f"riwayat-maintenance-{period}.{extension}"

    if export_format == "csv":
        output = StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow(headers)
        writer.writerows(rows)
        return Response(
            output.getvalue().encode("utf-8-sig"),
            mimetype="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    output = BytesIO()
    if export_format == "xlsx":
        workbook = Workbook()
        worksheet = workbook.active
        worksheet.title = "Riwayat Maintenance"
        worksheet.append(headers)
        for row in rows:
            worksheet.append(row)
        worksheet.freeze_panes = "A2"
        worksheet.auto_filter.ref = worksheet.dimensions
        for column_cells in worksheet.columns:
            width = max(len(str(cell.value or "")) for cell in column_cells)
            worksheet.column_dimensions[column_cells[0].column_letter].width = min(
                max(width + 2, 14), 36
            )
        workbook.save(output)
        mimetype = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    else:
        document = SimpleDocTemplate(
            output,
            pagesize=landscape(A4),
            rightMargin=10 * mm,
            leftMargin=10 * mm,
            topMargin=12 * mm,
            bottomMargin=12 * mm,
            title="Riwayat Maintenance",
        )
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "ExportTitle",
            parent=styles["Title"],
            alignment=TA_CENTER,
            fontSize=15,
            leading=19,
        )
        cell_style = ParagraphStyle(
            "ExportCell", parent=styles["BodyText"], fontSize=7, leading=9
        )
        table_data = [[Paragraph(html.escape(value), cell_style) for value in headers]]
        table_data.extend(
            [
                [Paragraph(html.escape(value), cell_style) for value in row]
                for row in rows
            ]
        )
        table = LongTable(
            table_data,
            repeatRows=1,
            colWidths=[
                22 * mm,
                34 * mm,
                31 * mm,
                22 * mm,
                17 * mm,
                29 * mm,
                34 * mm,
                31 * mm,
                31 * mm,
            ],
        )
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#183153")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#d8e0e8")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [colors.white, colors.HexColor("#f3f6f9")],
                    ),
                    ("LEFTPADDING", (0, 0), (-1, -1), 4),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        document.build(
            [
                Paragraph("Rekap Riwayat Maintenance", title_style),
                Paragraph(f"Periode: {period_labels[period]}", styles["Normal"]),
                Spacer(1, 5 * mm),
                table,
            ]
        )
        mimetype = "application/pdf"
    output.seek(0)
    return send_file(
        output,
        mimetype=mimetype,
        as_attachment=True,
        download_name=filename,
    )


@app.post("/api/reports")
def create_report():
    if not current_role():
        return api_error("Silakan masuk terlebih dahulu.", 401)
    payload = request.get_json(silent=True) or {}
    required = ("category", "damage", "building", "floor", "room")
    values = {field: str(payload.get(field, "")).strip() for field in required}
    if any(not value for value in values.values()):
        return api_error("Lengkapi kategori, jenis kerusakan, dan lokasi.")
    if values["building"] not in VALID_BUILDINGS or values["floor"] not in VALID_FLOORS:
        return api_error("Pilih gedung 1 atau 2 dan lantai 1 sampai 10.")
    description = str(payload.get("description", "")).strip()
    if len(description) > 500:
        return api_error("Deskripsi/catatan maksimal 500 karakter.")

    with database_connection() as connection:
        cursor = connection.cursor(dictionary=True)
        try:
            cursor.execute(
                """
                SELECT c.id AS category_id, d.id AS damage_type_id
                FROM categories AS c
                JOIN damage_types AS d ON d.category_id = c.id
                WHERE c.name = %s AND d.name = %s
                """,
                (values["category"], values["damage"]),
            )
            selection = cursor.fetchone()
            if not selection:
                return api_error("Jenis kerusakan tidak sesuai dengan kategori.")

            ticket_code = f"MNT-{datetime.now():%Y}-{uuid4().hex[:6].upper()}"
            image = payload.get("image", "")
            if not isinstance(image, str) or len(image) > 6_000_000:
                return api_error("Ukuran foto melebihi batas yang diizinkan.")
            cursor.execute(
                """
                INSERT INTO reports
                    (ticket_code, category_id, damage_type_id, building, floor,
                     room, users_id, reporter, status, description, image)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'Menunggu', %s, %s)
                """,
                (
                    ticket_code,
                    selection["category_id"],
                    selection["damage_type_id"],
                    values["building"],
                    values["floor"],
                    values["room"],
                    session["user_id"],
                    session["name"],
                    description,
                    image,
                ),
            )
            add_report_update(
                cursor,
                ticket_code,
                "Laporan dikirim",
                description or "Laporan berhasil diterima sistem",
            )
            report = fetch_report(cursor, ticket_code)
            return jsonify(report), 201
        finally:
            cursor.close()


@app.patch("/api/reports/<report_id>")
def update_report(report_id):
    if current_role() != "admin":
        return api_error("Hanya admin yang dapat mengubah laporan.", 403)
    payload = request.get_json(silent=True) or {}
    with database_connection() as connection:
        cursor = connection.cursor(dictionary=True)
        try:
            report = fetch_report(cursor, report_id)
            if not report:
                return api_error("Laporan tidak ditemukan.", 404)

            values = {
                field: str(payload.get(field, report[field])).strip()
                for field in ("category", "damage", "building", "floor", "room")
            }
            if any(not values[field] for field in values):
                return api_error("Kategori, jenis kerusakan, dan lokasi wajib diisi.")
            if (
                "building" in payload and values["building"] not in VALID_BUILDINGS
            ) or ("floor" in payload and values["floor"] not in VALID_FLOORS):
                return api_error("Pilih gedung 1 atau 2 dan lantai 1 sampai 10.")

            cursor.execute(
                """
                SELECT c.id AS category_id, d.id AS damage_type_id
                FROM categories AS c
                JOIN damage_types AS d ON d.category_id = c.id
                WHERE c.name = %s AND d.name = %s
                """,
                (values["category"], values["damage"]),
            )
            selection = cursor.fetchone()
            if not selection:
                return api_error("Jenis kerusakan tidak sesuai dengan kategori.")

            status = payload.get("status", report["status"])
            reason = str(payload.get("reason", report.get("reason") or "")).strip()
            admin_note = str(payload.get("note", "")).strip()
            if len(admin_note) > 500:
                return api_error("Catatan maksimal 500 karakter.")
            description = str(payload.get("description", report.get("description") or "")).strip()
            if len(description) > 500:
                return api_error("Deskripsi/catatan maksimal 500 karakter.")
            if not isinstance(status, str) or status not in VALID_STATUSES:
                return api_error("Status laporan tidak valid.")
            if status == "Ditolak" and not reason:
                return api_error("Alasan penolakan wajib diisi.")
            status_changed = status != report["status"] or (
                status == "Ditolak" and reason != (report.get("reason") or "")
            )
            cursor.execute(
                """
                UPDATE reports
                SET category_id = %s, damage_type_id = %s, building = %s,
                    floor = %s, room = %s, status = %s, rejection_reason = %s,
                    description = %s
                WHERE ticket_code = %s
                """,
                (
                    selection["category_id"],
                    selection["damage_type_id"],
                    values["building"],
                    values["floor"],
                    values["room"],
                    status,
                    reason if status == "Ditolak" else None,
                    description,
                    report_id,
                ),
            )
            if status_changed:
                note = reason if status == "Ditolak" else {
                    "Menunggu": "Laporan menunggu pemeriksaan petugas",
                    "Diproses": "Petugas sedang memeriksa atau mengerjakan laporan",
                    "Selesai": "Perbaikan telah diselesaikan oleh tim maintenance",
                }[status]
                if admin_note:
                    note = f"{note}. Catatan admin: {admin_note}"
                title = {
                    "Menunggu": "Status diperbarui",
                    "Diproses": "Sedang diproses",
                    "Selesai": "Selesai diperbaiki",
                    "Ditolak": "Laporan ditolak",
                }[status]
                add_report_update(cursor, report_id, title, note)
            elif admin_note:
                add_report_update(cursor, report_id, "Catatan admin", admin_note)
            return jsonify(fetch_report(cursor, report_id))
        finally:
            cursor.close()


@app.delete("/api/reports/<report_id>")
def delete_report(report_id):
    if current_role() != "admin":
        return api_error("Hanya admin yang dapat menghapus laporan.", 403)
    with database_connection() as connection:
        cursor = connection.cursor()
        try:
            cursor.execute("DELETE FROM reports WHERE ticket_code = %s", (report_id,))
            if cursor.rowcount == 0:
                return api_error("Laporan tidak ditemukan.", 404)
            return jsonify({"message": "Laporan berhasil dihapus."})
        finally:
            cursor.close()


@app.get("/api/categories")
def get_categories():
    if not current_role():
        return api_error("Silakan masuk terlebih dahulu.", 401)
    with database_connection() as connection:
        cursor = connection.cursor(dictionary=True)
        try:
            return jsonify(fetch_categories(cursor))
        finally:
            cursor.close()


@app.get("/api/users")
def get_users():
    if current_role() != "admin":
        return api_error("Hanya admin yang dapat melihat daftar pengguna.", 403)
    with database_connection() as connection:
        cursor = connection.cursor(dictionary=True)
        try:
            cursor.execute(
                """
                SELECT u.id, u.username, u.display_name, u.role, u.is_active,
                       COUNT(r.id) AS report_count
                FROM users AS u
                LEFT JOIN reports AS r ON r.users_id = u.id
                GROUP BY u.id, u.username, u.display_name, u.role, u.is_active
                ORDER BY u.role, u.username
                """
            )
            return jsonify(cursor.fetchall())
        finally:
            cursor.close()


@app.post("/api/categories")
def create_category():
    if current_role() != "admin":
        return api_error("Hanya admin yang dapat mengelola kategori.", 403)
    payload = request.get_json(silent=True) or {}
    name = str(payload.get("name", "")).strip()
    icon = str(payload.get("icon", "🔧")).strip() or "🔧"
    if not name:
        return api_error("Nama kategori wajib diisi.")
    with database_connection() as connection:
        cursor = connection.cursor()
        try:
            cursor.execute(
                "INSERT INTO categories (name, icon) VALUES (%s, %s)",
                (name, icon),
            )
            return jsonify({"id": cursor.lastrowid, "name": name, "icon": icon, "damages": []}), 201
        except pymysql.err.IntegrityError:
            return api_error("Kategori tersebut sudah tersedia.")
        finally:
            cursor.close()


@app.patch("/api/categories/<int:category_id>")
def update_category(category_id):
    if current_role() != "admin":
        return api_error("Hanya admin yang dapat mengelola kategori.", 403)
    payload = request.get_json(silent=True) or {}
    name = str(payload.get("name", "")).strip()
    icon = str(payload.get("icon", "🔧")).strip() or "🔧"
    if not name:
        return api_error("Nama kategori wajib diisi.")
    with database_connection() as connection:
        cursor = connection.cursor()
        try:
            cursor.execute(
                "UPDATE categories SET name = %s, icon = %s WHERE id = %s",
                (name, icon, category_id),
            )
            if cursor.rowcount == 0:
                cursor.execute("SELECT id FROM categories WHERE id = %s", (category_id,))
                if not cursor.fetchone():
                    return api_error("Kategori tidak ditemukan.", 404)
            return jsonify({"id": category_id, "name": name, "icon": icon})
        except pymysql.err.IntegrityError:
            return api_error("Kategori tersebut sudah tersedia.")
        finally:
            cursor.close()


@app.delete("/api/categories/<int:category_id>")
def delete_category(category_id):
    if current_role() != "admin":
        return api_error("Hanya admin yang dapat mengelola kategori.", 403)
    with database_connection() as connection:
        cursor = connection.cursor()
        try:
            cursor.execute("DELETE FROM categories WHERE id = %s", (category_id,))
            if cursor.rowcount == 0:
                return api_error("Kategori tidak ditemukan.", 404)
            return jsonify({"message": "Kategori berhasil dihapus."})
        except pymysql.err.IntegrityError:
            return api_error("Kategori yang sudah dipakai laporan tidak dapat dihapus.", 409)
        finally:
            cursor.close()


@app.post("/api/damages")
def create_damage():
    if current_role() != "admin":
        return api_error("Hanya admin yang dapat mengelola jenis kerusakan.", 403)
    payload = request.get_json(silent=True) or {}
    category_id = payload.get("category_id")
    name = str(payload.get("name", "")).strip()
    if not name:
        return api_error("Nama kerusakan wajib diisi.")
    with database_connection() as connection:
        cursor = connection.cursor(dictionary=True)
        try:
            cursor.execute("SELECT id, name FROM categories WHERE id = %s", (category_id,))
            category = cursor.fetchone()
            if not category:
                return api_error("Kategori tidak ditemukan.", 404)
            cursor.execute(
                "INSERT INTO damage_types (category_id, name) VALUES (%s, %s)",
                (category_id, name),
            )
            return jsonify(
                {"id": cursor.lastrowid, "category_id": category_id, "category": category["name"], "name": name}
            ), 201
        except pymysql.err.IntegrityError:
            return api_error("Jenis kerusakan tersebut sudah tersedia.")
        finally:
            cursor.close()


@app.patch("/api/damages/<int:damage_id>")
def update_damage(damage_id):
    if current_role() != "admin":
        return api_error("Hanya admin yang dapat mengelola jenis kerusakan.", 403)
    payload = request.get_json(silent=True) or {}
    category_id = payload.get("category_id")
    name = str(payload.get("name", "")).strip()
    if not name:
        return api_error("Nama kerusakan wajib diisi.")
    with database_connection() as connection:
        cursor = connection.cursor(dictionary=True)
        try:
            cursor.execute(
                """
                SELECT c.name AS category
                FROM categories AS c
                WHERE c.id = %s
                """,
                (category_id,),
            )
            category = cursor.fetchone()
            if not category:
                return api_error("Kategori tidak ditemukan.", 404)
            cursor.execute(
                """
                UPDATE damage_types
                SET category_id = %s, name = %s
                WHERE id = %s
                """,
                (category_id, name, damage_id),
            )
            if cursor.rowcount == 0:
                cursor.execute("SELECT id FROM damage_types WHERE id = %s", (damage_id,))
                if not cursor.fetchone():
                    return api_error("Jenis kerusakan tidak ditemukan.", 404)
            return jsonify({"id": damage_id, "category_id": category_id, "category": category["category"], "name": name})
        except pymysql.err.IntegrityError:
            return api_error("Jenis kerusakan tersebut sudah tersedia.")
        finally:
            cursor.close()


@app.delete("/api/damages/<int:damage_id>")
def delete_damage(damage_id):
    if current_role() != "admin":
        return api_error("Hanya admin yang dapat mengelola jenis kerusakan.", 403)
    with database_connection() as connection:
        cursor = connection.cursor()
        try:
            cursor.execute("DELETE FROM damage_types WHERE id = %s", (damage_id,))
            if cursor.rowcount == 0:
                return api_error("Jenis kerusakan tidak ditemukan.", 404)
            return jsonify({"message": "Jenis kerusakan berhasil dihapus."})
        except pymysql.err.IntegrityError:
            return api_error(
                "Jenis kerusakan yang sudah digunakan laporan tidak dapat dihapus.",
                409,
            )
        finally:
            cursor.close()


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        return render_template("register.html")

    full_name = " ".join(request.form.get("full_name", "").split())
    nim = request.form.get("nim", "").strip()
    password = request.form.get("password", "")
    confirm = request.form.get("confirm_password", "")

    def fail(message):
        return render_template(
            "register.html", error=message, full_name=full_name, nim=nim
        )

    if not full_name or len(full_name) > 120:
        return fail("Nama lengkap wajib diisi (maksimal 120 karakter).")
    if not NIM_PATTERN.match(nim):
        return fail("NIM tidak valid. Gunakan angka saja, 6 sampai 20 digit.")
    if len(password) < 8:
        return fail("Password minimal 8 karakter.")
    if password != confirm:
        return fail("Konfirmasi password tidak sama.")

    with database_connection() as connection:
        cursor = connection.cursor(dictionary=True)
        try:
            cursor.execute(
                "SELECT id FROM users WHERE nim = %s OR username = %s", (nim, nim)
            )
            if cursor.fetchone():
                return fail(
                    "NIM tersebut sudah terdaftar. Silakan masuk atau hubungi admin."
                )

            cursor.execute("SELECT full_name FROM residents WHERE nim = %s", (nim,))
            resident = cursor.fetchone()
            verified = bool(
                resident
                and normalize_name(resident["full_name"]) == normalize_name(full_name)
            )
            status = "active" if verified else "pending"
            display_name = resident["full_name"] if verified else full_name

            try:
                cursor.execute(
                    """
                    INSERT INTO users
                        (username, nim, display_name, password_hash, role, status)
                    VALUES (%s, %s, %s, %s, 'user', %s)
                    """,
                    (
                        nim,
                        nim,
                        display_name,
                        generate_password_hash(password),
                        status,
                    ),
                )
            except pymysql.err.IntegrityError:
                return fail("NIM tersebut sudah terdaftar.")
        finally:
            cursor.close()

    if status == "active":
        success = "Pendaftaran berhasil. Anda sudah bisa masuk dengan NIM dan password."
    else:
        success = (
            "Pendaftaran diterima, tetapi data Anda belum cocok dengan daftar penghuni. "
            "Akun akan aktif setelah disetujui admin."
        )
    return render_template("register.html", success=success)


@app.get("/admin/registrations")
def registrations_page():
    if current_role() != "admin":
        return redirect(url_for("login"))
    return render_template("admin_registrations.html")


@app.get("/api/registrations")
def get_registrations():
    if current_role() != "admin":
        return api_error("Hanya admin yang dapat melihat pendaftaran.", 403)
    with database_connection() as connection:
        cursor = connection.cursor(dictionary=True)
        try:
            cursor.execute(
                """
                SELECT id, nim, display_name, created_at
                FROM users
                WHERE role = 'user' AND status = 'pending'
                ORDER BY created_at, id
                """
            )
            rows = cursor.fetchall()
            for row in rows:
                row["created_at"] = row["created_at"].strftime("%d %b %Y · %H:%M")
            return jsonify(rows)
        finally:
            cursor.close()


@app.patch("/api/users/<int:user_id>/status")
def update_user_status(user_id):
    if current_role() != "admin":
        return api_error("Hanya admin yang dapat memproses pendaftaran.", 403)
    payload = request.get_json(silent=True) or {}
    status = payload.get("status")
    if status not in ("active", "rejected"):
        return api_error("Status harus 'active' atau 'rejected'.")
    with database_connection() as connection:
        cursor = connection.cursor()
        try:
            cursor.execute(
                """
                UPDATE users SET status = %s
                WHERE id = %s AND role = 'user' AND status = 'pending'
                """,
                (status, user_id),
            )
            if cursor.rowcount == 0:
                return api_error("Pendaftaran tidak ditemukan atau sudah diproses.", 404)
            return jsonify({"message": "Status akun diperbarui."})
        finally:
            cursor.close()


@app.post("/api/users/reset-password")
def reset_user_password():
    if current_role() != "admin":
        return api_error("Hanya admin yang dapat mereset password penghuni.", 403)
    payload = request.get_json(silent=True) or {}
    nim = str(payload.get("nim", "")).strip()
    if not NIM_PATTERN.fullmatch(nim):
        return api_error("NIM tidak valid.")

    with database_connection() as connection:
        cursor = connection.cursor(dictionary=True)
        try:
            cursor.execute(
                """
                SELECT id, display_name
                FROM users
                WHERE username = %s AND role = 'user'
                """,
                (nim,),
            )
            account = cursor.fetchone()
            if not account:
                return api_error("Akun penghuni dengan NIM tersebut tidak ditemukan.", 404)

            temporary_password = secrets.token_urlsafe(9)
            cursor.execute(
                "UPDATE users SET password_hash = %s WHERE id = %s",
                (
                    generate_password_hash(temporary_password),
                    account["id"],
                ),
            )
            return jsonify(
                {"name": account["display_name"], "password": temporary_password}
            )
        finally:
            cursor.close()


@app.post("/api/residents/import")
def import_residents():
    if current_role() != "admin":
        return api_error("Hanya admin yang dapat mengimpor data penghuni.", 403)
    payload = request.get_json(silent=True) or {}
    lines = str(payload.get("text", "")).splitlines()
    if len(lines) > 5000:
        return api_error("Maksimal 5000 baris per impor.")
    rows, skipped = [], 0
    for line in lines:
        if not line.strip():
            continue
        parts = [part.strip() for part in re.split(r"[,;\t]", line, maxsplit=1)]
        if len(parts) != 2 or not NIM_PATTERN.match(parts[0]) or not parts[1]:
            skipped += 1
            continue
        rows.append((parts[0], " ".join(parts[1].split())[:120]))
    if not rows:
        return api_error("Tidak ada baris valid. Gunakan format: NIM,Nama.")
    with database_connection() as connection:
        cursor = connection.cursor()
        try:
            cursor.executemany(
                """
                INSERT INTO residents (nim, full_name) VALUES (%s, %s)
                ON DUPLICATE KEY UPDATE full_name = VALUES(full_name)
                """,
                rows,
            )
            return jsonify({"imported": len(rows), "skipped": skipped})
        finally:
            cursor.close()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("FLASK_PORT", "5001")), debug=True)
