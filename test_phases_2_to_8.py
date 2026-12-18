"""Comprehensive pytest suite covering Phases 2-8 + all E2E requirements."""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

import ai_router
import assistant
import db
import i18n
from utils import maps, otp, qr


def _fresh_db(tmp_path: Path) -> Path:
    db_path = tmp_path / "e2e.db"
    db.bootstrap_db(db_path=db_path)
    return db_path


# ---------------------------------------------------------------------------
# Phase 2: OTP rules, masking, business Pending -> Approved
# ---------------------------------------------------------------------------

def test_otp_expiry_attempts_cooldown_and_masking(tmp_path: Path) -> None:
    db_path = _fresh_db(tmp_path)
    t0 = datetime(2026, 12, 18, 10, 0, 0, tzinfo=timezone.utc)

    res1 = otp.send_otp("9876543210", db_path=db_path, now=t0)
    assert res1["ok"] is True
    assert len(res1["code"]) == 6
    assert otp.mask_phone("9876543210") == "XXXXXX3210"

    # 30-second cooldown
    res_cool = otp.send_otp("9876543210", db_path=db_path, now=t0 + timedelta(seconds=10))
    assert res_cool["ok"] is False
    assert "wait" in res_cool["message"].lower()

    # 3 wrong attempts lock out
    for _ in range(3):
        bad = otp.verify_otp("9876543210", "000000", db_path=db_path, now=t0 + timedelta(seconds=20))
        assert bad["ok"] is False
    # Even right code fails after 3 attempts
    locked = otp.verify_otp("9876543210", res1["code"], db_path=db_path, now=t0 + timedelta(seconds=25))
    assert locked["ok"] is False

    # Send new OTP after 31s -> test 5-minute expiry
    res2 = otp.send_otp("9876543210", db_path=db_path, now=t0 + timedelta(seconds=31))
    assert res2["ok"] is True
    expired = otp.verify_otp("9876543210", res2["code"], db_path=db_path, now=t0 + timedelta(minutes=6))
    assert expired["ok"] is False
    assert "expired" in expired["message"].lower()

    # Happy path
    res3 = otp.send_otp("9876543210", db_path=db_path, now=t0 + timedelta(minutes=7))
    ok = otp.verify_otp("9876543210", res3["code"], db_path=db_path, now=t0 + timedelta(minutes=8))
    assert ok["ok"] is True


def test_business_pending_until_admin_approves(tmp_path: Path) -> None:
    db_path = _fresh_db(tmp_path)
    u = db.upsert_verified_user(phone="9876500001", name="DEMO Biz Owner", role="recycler", db_path=db_path)
    bp = db.register_business_profile(
        user_id=u["id"],
        business_name="DEMO Test Recycler",
        business_type="recycler",
        city="Ahmedabad",
        service_pincodes="380009",
        registration_no="CPCB-DEMO-999",
        db_path=db_path,
    )
    assert bp["approval_status"] == "Pending"

    # Pending business cannot trade yet
    refreshed = db.get_user_by_id(u["id"], db_path=db_path)
    ok, _ = db.is_verified_for_trading(refreshed)
    assert ok is False

    approved = db.approve_business_profile(bp["id"], decision="Approved", actor="admin", db_path=db_path)
    assert approved["approval_status"] == "Approved"
    refreshed2 = db.get_user_by_id(u["id"], db_path=db_path)
    ok2, _ = db.is_verified_for_trading(refreshed2)
    assert ok2 is True


# ---------------------------------------------------------------------------
# Phase 3: AI checks, Python route rules, failover crash switch
# ---------------------------------------------------------------------------

def test_python_route_rules_and_non_ewaste_rejection(tmp_path: Path) -> None:
    assert ai_router.recommend_route("working", "good", True)[0] == "RESALE"
    assert ai_router.recommend_route("working", "like-new", False)[0] == "DONATE"
    assert ai_router.recommend_route("partly working", "poor", False)[0] == "RECYCLE"
    assert ai_router.recommend_route("dead", "destroyed", False)[0] == "SCRAP"

    # Non-e-waste rejected politely
    rej = ai_router.analyze_listing_with_ai(
        declared_title="Banana peel and pizza box",
        catalog_id=None,
        category="General",
        is_student_corner=False,
        hazard_flags="none",
        wipe_data_needed="No",
        brand="",
        age_years=0,
        working_status="dead",
        condition="destroyed",
        wants_money=False,
    )
    assert rej.is_ewaste is False

    # Student corner skips e-waste check & passes safety check
    sc = ai_router.analyze_listing_with_ai(
        declared_title="Lab Coat (Chemistry)",
        catalog_id="LBC-001",
        category="Student Corner",
        is_student_corner=True,
        hazard_flags="none",
        wipe_data_needed="No",
        brand="CampusWear",
        age_years=1,
        working_status="working",
        condition="like-new",
        wants_money=True,
    )
    assert sc.is_ewaste is True
    assert sc.is_safe is True
    assert sc.recommended_route == "RESALE"


def test_failover_with_crash_switch(monkeypatch) -> None:
    ai_router.reset_circuit_breakers()
    ai_router.set_simulate_primary_crash(True)
    monkeypatch.setenv("GEMINI_API_KEY", "fake-demo-key")
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("BACKUP_API_KEY", raising=False)
    res = assistant.ask_buddy("I didn't get my OTP")
    assert res.provider == "offline rules"
    assert "primary failed" in res.failover_note.lower()
    ai_router.set_simulate_primary_crash(False)
    ai_router.reset_circuit_breakers()


# ---------------------------------------------------------------------------
# Phase 6: All 6 required Buddy tests
# ---------------------------------------------------------------------------

def test_buddy_phase6_suite(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("BACKUP_API_KEY", raising=False)
    db_path = _fresh_db(tmp_path)

    # (a) "I didn't get my OTP" answered from FAQ in Demo Mode with no keys
    r_otp = assistant.ask_buddy("I didn't get my OTP")
    assert r_otp.provider == "offline rules"
    assert "otp" in r_otp.text.lower() and "5 minute" in r_otp.text.lower()

    # (b) "Where can I give my old fridge?" returns ONLY recyclers.csv rows whose doorstep_pickup is Yes
    r_fridge = assistant.ask_buddy("Where can I give my old fridge?")
    assert "Madhav E-waste Management" in r_fridge.text
    assert "ECS Environment Limited" in r_fridge.text
    assert "Ecoli Waste Management" in r_fridge.text
    assert "Waste Drop Off - Recycling Point" not in r_fridge.text  # info_only excluded
    assert "recycle.GREEN" not in r_fridge.text  # doorstep_pickup = Not stated excluded

    # (c) Unrelated question declined politely
    r_off = assistant.ask_buddy("Write a pasta recipe for dinner")
    assert "only help with" in r_off.text.lower()

    # (d) Ticket created in chat appears in Admin list and can be resolved
    tkt = db.create_support_ticket("otp", "OTP box did not open", db_path=db_path)
    all_tkts = db.list_support_tickets(db_path=db_path)
    assert any(t["id"] == tkt["id"] and t["status"] == "open" for t in all_tkts)
    res_tkt = db.resolve_support_ticket(tkt["id"], actor="admin", db_path=db_path)
    assert res_tkt["status"] == "resolved"

    # (e) Hindi & Gujarati questions answered in that language
    r_hi = assistant.ask_buddy("मुझे मेरा OTP नहीं मिला", language="hi")
    assert "OTP" in r_hi.text and ("मिनट" in r_hi.text or "डेमो" in r_hi.text)
    r_gu = assistant.ask_buddy("મને મારો OTP મળ્યો નથી", language="gu")
    assert "OTP" in r_gu.text and ("મિનિટ" in r_gu.text or "ડેમો" in r_gu.text)

    # (f) Assistant's route for sample item matches Sell Flow route
    sell_res = ai_router.analyze_listing_with_ai(
        declared_title="Laptop",
        catalog_id="LPT-001",
        category="Computers & IT",
        is_student_corner=False,
        hazard_flags="lithium battery",
        wipe_data_needed="Yes",
        brand="Dell",
        age_years=2,
        working_status="working",
        condition="good",
        wants_money=True,
    )
    buddy_route, _, _ = assistant.suggest_where_to_go(
        catalog_id="LPT-001",
        working_status="working",
        condition="good",
        age_years=2,
        city="Ahmedabad",
        area="Navrangpura",
        pincode="380009",
        wants_money=True,
    )
    assert buddy_route == sell_res.recommended_route == "RESALE"


# ---------------------------------------------------------------------------
# Phase 7: i18n & Other-city Recycler Finder
# ---------------------------------------------------------------------------

def test_i18n_and_other_city_finder(tmp_path: Path) -> None:
    assert i18n.t("fab_sell", "en") == "Sell / Give"
    assert i18n.t("fab_sell", "hi") != "Sell / Give"
    assert i18n.t("fab_sell", "gu") != "Sell / Give"

    db_path = _fresh_db(tmp_path)
    amd = maps.find_recyclers_for_city("Ahmedabad", area="Vasna", db_path=db_path)
    assert amd["tier"].startswith("Tier 1")
    assert len(amd["centres"]) > 0

    surat = maps.find_recyclers_for_city("Surat", allow_web_research=False, db_path=db_path, cache_dir=tmp_path)
    assert surat["tier"].startswith("Tier 3")
    assert "google.com/maps/search" in surat["maps_search"]


# ---------------------------------------------------------------------------
# Phase 8: End-to-End Scenarios (Fridge Resale, Scrap Broadcast+Bulk, Earbuds Dropoff)
# ---------------------------------------------------------------------------

def test_e2e_fridge_resale_scrap_bulk_and_earbuds_dropoff(tmp_path: Path) -> None:
    db_path = _fresh_db(tmp_path)
    seed = db.seed_demo_data(db_path=db_path)
    assert seed["listings"] >= 25

    seller = db.get_user_by_phone("9898011111", db_path=db_path)
    buyer = db.get_user_by_phone("9898022222", db_path=db_path)
    kabadi = db.get_user_by_phone("9898044444", db_path=db_path)

    # (a) Fridge: AI check -> RESALE -> buyer requests -> seller notified -> accepted -> completed -> cert
    chk = ai_router.analyze_listing_with_ai(
        declared_title="Refrigerator (Single Door)",
        catalog_id="FRG-001",
        category="Large Appliances",
        is_student_corner=False,
        hazard_flags="refrigerant",
        wipe_data_needed="No",
        brand="LG",
        age_years=3,
        working_status="working",
        condition="good",
        wants_money=True,
    )
    assert chk.recommended_route == "RESALE"

    fid = db.generate_item_id("Ahmedabad", "FRG-001", db_path=db_path)
    db.create_listing(
        item_id=fid, owner_id=seller["id"], catalog_id="FRG-001",
        title="LG Fridge E2E", category="Large Appliances", size_class="heavy",
        working_status="working", condition="good", wants_money=True, price=4200,
        city="Ahmedabad", area="Navrangpura", pincode="380009", route="RESALE",
        db_path=db_path,
    )
    for st in ("AI_CHECKING", "ROUTE_SUGGESTED", "ROUTE_CONFIRMED", "LISTED"):
        db.transition_listing_status(fid, st, db_path=db_path)

    db.request_to_buy(fid, buyer["id"], db_path=db_path)
    seller_notifs = db.list_notifications(user_id=seller["id"], db_path=db_path)
    assert any(n["related_item_id"] == fid and "Buy Request" in n["title"] for n in seller_notifs)

    reserved = db.respond_buy_request(fid, seller["id"], accept=True, db_path=db_path)
    assert reserved["status"] == "RESERVED"
    completed, pdf_path = db.complete_listing(fid, actor="e2e", db_path=db_path)
    assert completed["status"] == "COMPLETED"
    assert Path(completed["certificate_path"]).exists()
    assert Path(pdf_path).exists()

    # (b) Scrap: broadcast + kabadiwala accept + Bulk alert (Demo Mode threshold = 3 in same area)
    for i in range(3):
        sid = db.generate_item_id("Ahmedabad", "MWV-001", db_path=db_path)
        db.create_listing(
            item_id=sid, owner_id=seller["id"], catalog_id="MWV-001",
            title=f"Dead Microwave #{i}", category="Kitchen & Small Appliances", size_class="heavy",
            working_status="dead", condition="destroyed", wants_money=False,
            city="Ahmedabad", area="BopalTestArea", pincode="380058", route="SCRAP",
            db_path=db_path,
        )
        for st in ("AI_CHECKING", "ROUTE_SUGGESTED", "ROUTE_CONFIRMED", "SCRAP_BROADCAST"):
            db.transition_listing_status(sid, st, db_path=db_path)
        disp = db.dispatch_route_notifications(sid, demo_mode=True, db_path=db_path)
        if i == 2:
            assert disp["bulk_alert"] is True

    kabadi_notifs = db.list_notifications(user_id=kabadi["id"], db_path=db_path)
    assert any(n["title"] == "Bulk collection alert" for n in kabadi_notifs)
    accepted_scrap = db.accept_collector_job(sid, kabadi["id"], db_path=db_path)
    assert accepted_scrap["status"] == "RESERVED"

    # (c) Earbuds: drop-off with QR tag photo decoded by OpenCV -> COMPLETED + certificate
    eid = db.generate_item_id("Ahmedabad", "ERB-001", db_path=db_path)
    lbl = qr.generate_printable_label(eid, "Wireless Earbuds (TWS)", size_class="small", output_dir=tmp_path / "lbl")
    db.create_listing(
        item_id=eid, owner_id=seller["id"], catalog_id="ERB-001",
        title="Wireless Earbuds (TWS)", category="Phones & Wearables", size_class="small",
        working_status="partly working", condition="poor", wants_money=False,
        city="Ahmedabad", area="Navrangpura", pincode="380009", route="RECYCLE",
        label_path=str(lbl), db_path=db_path,
    )
    for st in ("AI_CHECKING", "ROUTE_SUGGESTED", "ROUTE_CONFIRMED", "DROPOFF_PENDING"):
        db.transition_listing_status(eid, st, db_path=db_path)

    ok_drop, msg_drop, cert_pdf = db.submit_dropoff_proof(eid, str(lbl), db_path=db_path)
    assert ok_drop is True
    assert "COMPLETED" in msg_drop
    assert cert_pdf and Path(cert_pdf).exists()
