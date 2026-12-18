"""Phase 1 tests: schema, WAL mode, CSV loaders, catalog, Item IDs, QR, status machine."""

from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path

import pytest
from PIL import Image

import db
from utils import maps, qr


def _temp_db(tmp_path: Path) -> Path:
    db_path = tmp_path / "test_app.db"
    db.bootstrap_db(db_path=db_path)
    return db_path


def test_schema_tables_and_wal_mode(tmp_path: Path) -> None:
    db_path = _temp_db(tmp_path)
    expected = {
        "users",
        "business_profiles",
        "catalog",
        "listings",
        "notifications",
        "otp_codes",
        "audit_log",
        "support_tickets",
        "directory_centres",
        "amc_services",
    }
    with db.get_connection(db_path) as conn:
        mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]
        tables = {
            r[0]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
    assert mode.lower() == "wal"
    assert expected.issubset(tables)


def test_provided_csv_loaders_idempotent(tmp_path: Path) -> None:
    db_path = _temp_db(tmp_path)
    # Run loaders a second time — row counts must stay exact.
    assert db.load_recyclers_csv(db_path=db_path) == 13
    assert db.load_amc_services_csv(db_path=db_path) == 4
    centres = db.list_directory_centres(db_path=db_path)
    amc = db.list_amc_services(db_path=db_path)
    assert len(centres) == 13
    assert len(amc) == 4
    # Blank phone shows "Not available"
    paldi = next(c for c in centres if c["centre_id"] == "AMD-RC-001")
    assert db.format_blank(paldi["phone"]) == "Not available"
    # Verify filter by pipe-delimited app_route_fit
    pickup = db.list_directory_centres(route_fit="recycle_pickup", db_path=db_path)
    assert {c["centre_id"] for c in pickup} == {"AMD-RC-003", "AMD-RC-005", "AMD-RC-009"}


def test_missing_csv_column_raises_clear_error(tmp_path: Path) -> None:
    bad_csv = tmp_path / "bad_recyclers.csv"
    bad_csv.write_text("centre_id,name,city\nX-1,Test Centre,Ahmedabad\n", encoding="utf-8")
    db_path = tmp_path / "t.db"
    db.init_db(db_path)
    with pytest.raises(ValueError) as exc:
        db.load_recyclers_csv(csv_path=bad_csv, db_path=db_path)
    assert "missing required column" in str(exc.value).lower()
    assert "app_route_fit" in str(exc.value)


def test_catalog_count_items_and_student_corner(tmp_path: Path) -> None:
    db_path = _temp_db(tmp_path)
    items = db.list_catalog(db_path=db_path)
    assert len(items) >= 80

    names = {i["name"].lower() for i in items}
    for keyword in [
        "refrigerator",
        "washing machine",
        "air conditioner",
        "crt tv",
        "led / lcd tv",
        "laptop",
        "desktop",
        "monitor",
        "printer",
        "smartphone",
        "tablet",
        "earbuds",
        "charger",
        "power bank",
        "cables",
        "tv remote",
        "ac remote",
        "set-top box remote",
        "router",
        "mixer grinder",
        "fan",
        "geyser",
        "microwave",
        "ups",
        "inverter",
        "keyboard",
        "mouse",
        "bluetooth speaker",
        "smartwatch",
        "camera",
        "hard disk",
        "multimeter",
        "arduino",
        "raspberry pi",
        "lab coat (chemistry)",
        "lab coat (mechanical)",
        "safety goggles",
        "drafter",
        "scientific calculator",
        "engineering drawing kit",
    ]:
        assert any(keyword in n for n in names), f"Missing catalog keyword: {keyword}"

    hazards = {i["hazard_flags"] for i in items}
    for h in ["lithium battery", "refrigerant", "CRT (lead glass)", "mercury (tube lights)", "none"]:
        assert h in hazards


def test_item_id_format_and_uniqueness(tmp_path: Path) -> None:
    db_path = _temp_db(tmp_path)
    fixed_dt = datetime(2026, 12, 18, 12, 0, 0)
    id1 = db.generate_item_id("Ahmedabad", "FRG-001", db_path=db_path, when=fixed_dt)
    id2 = db.generate_item_id("Ahmedabad", "FRG-001", db_path=db_path, when=fixed_dt)
    id3 = db.generate_item_id("Surat", "LPT-001", db_path=db_path, when=fixed_dt)
    assert id1 == "EW-2612-AMD-FRG-0001"
    assert id2 == "EW-2612-AMD-FRG-0002"
    assert id3 == "EW-2612-SRT-LPT-0001"


def test_qr_label_and_opencv_decode_roundtrip(tmp_path: Path) -> None:
    item_id = "EW-2612-AMD-FRG-0001"
    qr_path = qr.generate_qr_png(item_id, output_dir=tmp_path / "qr")
    label_path = qr.generate_printable_label(
        item_id,
        "Refrigerator (Single Door)",
        category="Large Appliances",
        size_class="heavy",
        city="Ahmedabad",
        output_dir=tmp_path / "labels",
    )
    assert qr_path.exists()
    assert label_path.exists()
    assert qr.decode_qr_from_image(qr_path) == item_id
    assert qr.decode_qr_from_image(label_path) == item_id

    # Failure path: blank image returns None cleanly (no crash)
    blank_path = tmp_path / "blank.png"
    Image.new("RGB", (400, 400), "white").save(blank_path)
    assert qr.decode_qr_from_image(blank_path) is None
    assert qr.decode_qr_from_image(tmp_path / "missing.png") is None


def test_status_machine_and_audit_log(tmp_path: Path) -> None:
    db_path = _temp_db(tmp_path)
    item_id = db.generate_item_id("Ahmedabad", "FRG-001", db_path=db_path)
    created = db.create_listing(
        item_id=item_id,
        catalog_id="FRG-001",
        title="Refrigerator (Single Door)",
        category="Large Appliances",
        size_class="heavy",
        db_path=db_path,
    )
    assert created["status"] == "DRAFT"

    # Invalid jump from DRAFT directly to COMPLETED must fail cleanly
    with pytest.raises(ValueError) as exc:
        db.transition_listing_status(item_id, "COMPLETED", actor="tester", db_path=db_path)
    assert "cannot move" in str(exc.value).lower()

    # Valid chain
    for nxt in ["AI_CHECKING", "ROUTE_SUGGESTED", "ROUTE_CONFIRMED", "LISTED", "RESERVED", "COMPLETED"]:
        updated = db.transition_listing_status(item_id, nxt, actor="tester", db_path=db_path)
        assert updated["status"] == nxt

    logs = db.list_audit_log(entity_id=item_id, db_path=db_path)
    assert len(logs) == 7  # 1 create + 6 transitions
    assert logs[0]["new_status"] == "COMPLETED"
    assert logs[-1]["action"] == "create"


def test_maps_url_helper() -> None:
    url = maps.maps_search_url("e-waste recycler in Vandemataram Ahmedabad")
    assert url.startswith("https://www.google.com/maps/search/?api=1&query=")
    assert "Vandemataram" in url
