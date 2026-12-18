"""Kabadiwala Connect — Complete Gradio 6 Web Application (Phases 1-8).

Traceable e-waste and Student Corner reuse platform (SIH26229).
Demo Mode is ON by default so everything runs without internet or API keys.
"""

from __future__ import annotations

import html
import os
import socket
from pathlib import Path
from typing import Any

import gradio as gr
from dotenv import load_dotenv

import ai_router
import assistant
import db
import i18n
from utils import maps, otp, qr, tts

load_dotenv()

PROJECT_NAME = "Kabadiwala Connect"
DEMO_MODE = os.getenv("DEMO_MODE", "true").strip().lower() in ("1", "true", "yes", "on")
ADMIN_PIN = os.getenv("ADMIN_PIN", "1234").strip() or "1234"
BASE_DIR = Path(__file__).resolve().parent

GOOGLE_FONTS_HEAD = """
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+Devanagari:wght@400;600;700&family=Noto+Sans+Gujarati:wght@400;600;700&display=swap" rel="stylesheet">
"""

CUSTOM_CSS = """
:root, body, .gradio-container {
    font-family: 'Inter', 'Noto Sans Devanagari', 'Noto Sans Gujarati', 'Nirmala UI', 'Mangal', 'Shruti', system-ui, sans-serif !important;
}
.kc-hero {
    background: linear-gradient(135deg, #14532d 0%, #166534 55%, #15803d 100%);
    color: #ffffff;
    padding: 16px 20px;
    border-radius: 14px;
    margin-bottom: 10px;
}
.kc-hero h1 { margin: 0 0 4px 0; font-size: 1.5rem; color: #ffffff; line-height: 1.2; }
.kc-hero p { margin: 0; color: #dcfce7; font-size: 0.92rem; }
.kc-badge {
    display: inline-block;
    background: #dcfce7;
    color: #14532d;
    font-weight: 700;
    font-size: 0.76rem;
    padding: 2px 9px;
    border-radius: 999px;
    margin-right: 5px;
    vertical-align: middle;
}
.kc-badge-amber { background: #fef3c7; color: #92400e; }
.kc-badge-blue { background: #dbeafe; color: #1e40af; }
.kc-badge-red { background: #fee2e2; color: #991b1b; }
.kc-card {
    border: 1px solid #bbf7d0;
    border-left: 5px solid #16a34a;
    border-radius: 10px;
    padding: 13px 15px;
    margin-bottom: 10px;
    background: #f0fdf4;
    color: #111827;
}
.kc-card-warn {
    border-color: #fde68a;
    border-left-color: #d97706;
    background: #fffbeb;
    color: #111827;
}
.kc-card-danger {
    border-color: #fecaca;
    border-left-color: #dc2626;
    background: #fef2f2;
    color: #111827;
}
.kc-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
    gap: 12px;
    margin-top: 8px;
}
.kc-item-card {
    border: 1px solid #e5e7eb;
    border-top: 4px solid #166534;
    border-radius: 10px;
    padding: 12px 14px;
    background: #ffffff;
    color: #111827;
    font-size: 0.9rem;
    line-height: 1.45;
}
.kc-item-card a { color: #15803d; font-weight: 600; text-decoration: underline; }
.kc-meta { color: #4b5563; font-size: 0.83rem; }
.kc-greenest-banner {
    background: #ecfdf5;
    border: 2px solid #10b981;
    color: #064e3b;
    padding: 10px 14px;
    border-radius: 10px;
    font-weight: 600;
    margin-bottom: 10px;
}
/* Floating Bottom-Right Quick Navigation Buttons (>= 48px accessible hit area) */
.kc-fab-wrap {
    position: fixed;
    right: 16px;
    bottom: 16px;
    z-index: 9999;
    display: flex;
    flex-direction: column;
    gap: 8px;
}
.kc-fab-btn {
    min-height: 48px;
    min-width: 128px;
    padding: 10px 14px;
    border-radius: 999px;
    border: 2px solid #ffffff;
    background: #15803d;
    color: #ffffff;
    font-weight: 700;
    font-size: 0.9rem;
    cursor: pointer;
    box-shadow: 0 4px 14px rgba(0, 0, 0, 0.28);
    text-align: center;
}
.kc-fab-btn:hover, .kc-fab-btn:focus-visible {
    background: #14532d;
    outline: 3px solid #fde047;
    outline-offset: 2px;
}
.kc-fab-buddy { background: #0f766e; }
.kc-hidden-nav { position: absolute !important; left: -9999px !important; width: 1px !important; height: 1px !important; overflow: hidden !important; }

/* Accessibility toggles */
body.kc-high-contrast, body.kc-high-contrast .gradio-container {
    background: #000000 !important;
    color: #ffffff !important;
}
body.kc-high-contrast .kc-card,
body.kc-high-contrast .kc-item-card,
body.kc-high-contrast .kc-card-warn,
body.kc-high-contrast .kc-greenest-banner {
    background: #111111 !important;
    color: #ffffff !important;
    border: 2px solid #fde047 !important;
}
body.kc-high-contrast .kc-meta { color: #e5e7eb !important; }
body.kc-high-contrast a { color: #fde047 !important; }
body.kc-large-text, body.kc-large-text .gradio-container * {
    font-size: 1.08rem !important;
}
@media (max-width: 480px) {
    .kc-hero { padding: 12px 12px; }
    .kc-hero h1 { font-size: 1.2rem; }
    .kc-grid { grid-template-columns: 1fr; }
    .kc-fab-wrap { right: 10px; bottom: 10px; }
    .kc-fab-btn { min-width: 112px; font-size: 0.84rem; padding: 8px 12px; }
}
"""


# ---------------------------------------------------------------------------
# Helpers for choices & formatting
# ---------------------------------------------------------------------------

def _catalog_categories() -> list[str]:
    return ["All"] + sorted({r["category"] for r in db.list_catalog()})


def _catalog_choices() -> list[tuple[str, str]]:
    out = []
    for r in db.list_catalog():
        suffix = " [Student Corner]" if r["category"] == "Student Corner" else ""
        out.append((f"{r['name']} ({r['catalog_id']}){suffix}", r["catalog_id"]))
    return out


def _user_status_banner(user: dict[str, Any] | None, lang: str = "en") -> str:
    if not user:
        return (
            "<div class='kc-card kc-card-warn'>"
            "<b>Not logged in yet.</b> Log in with your 10-digit mobile + Demo OTP (or click a Quick DEMO Account) "
            "in <b>Tab 1</b> before listing or buying.</div>"
        )
    unread = db.count_unread_notifications(user_id=user["id"], phone=user["phone"])
    bp = user.get("business_profile")
    verified_badge = "<span class='kc-badge'>Verified Account</span>" if user.get("verified") else ""
    if bp:
        st = bp["approval_status"]
        b_cls = "kc-badge" if st == "Approved" else ("kc-badge kc-badge-amber" if st == "Pending" else "kc-badge kc-badge-red")
        biz_badge = f"<span class='{b_cls}'>{html.escape(bp['business_type'].title())}: {html.escape(st)}</span>"
    else:
        biz_badge = ""
    demo_badge = "<span class='kc-badge kc-badge-amber'>DEMO</span>" if user.get("is_demo") else ""
    bell = f"🔔 <b>{unread}</b> unread" if unread else "🔔 0 unread"
    return (
        f"<div class='kc-card'>"
        f"{demo_badge}{verified_badge}{biz_badge}"
        f"<b>{html.escape(user['name'])}</b> ({html.escape(otp.mask_phone(user['phone']))}) &nbsp;|&nbsp; "
        f"Role: <b>{html.escape(user['role'])}</b> &nbsp;|&nbsp; "
        f"Area: {html.escape(user.get('area') or user.get('city', 'Ahmedabad'))} &nbsp;|&nbsp; "
        f"Green Points: <b>{int(user.get('green_points') or 0)}</b> &nbsp;|&nbsp; {bell}"
        f"</div>"
    )


def _format_bell_badge(user: dict[str, Any] | None) -> str:
    if not user:
        return "🔔 **0** unread | Guest"
    unread = db.count_unread_notifications(user_id=user["id"], phone=user["phone"])
    return f"🔔 **{unread}** unread | {user['name']} ({user['role']})"


def _notifications_rows(user: dict[str, Any] | None, channel: str | None = None) -> list[list[str]]:
    if not user:
        rows = db.list_notifications(channel=channel, limit=25)
    else:
        rows = db.list_notifications(user_id=user["id"], phone=user["phone"], channel=channel, limit=30)
    return [
        [
            str(r["id"]),
            r["created_at"],
            r["channel"].upper(),
            r["title"],
            r["message"],
            r.get("related_item_id") or "—",
            "Read" if r["is_read"] else "Unread",
        ]
        for r in rows
    ]


def _sms_rows(phone: str = "", user: dict[str, Any] | None = None) -> list[list[str]]:
    target_phone = ""
    if (phone or "").strip():
        try:
            target_phone = otp.normalize_indian_phone(phone)
        except ValueError:
            target_phone = phone.strip()
    elif user:
        target_phone = user["phone"]
    rows = db.list_notifications(phone=target_phone, channel="sms", limit=30)
    return [
        [str(r["id"]), r["created_at"], otp.mask_phone(r["phone"]), r["title"], r["message"]]
        for r in rows
    ]


def _extract_id(val: str | None) -> str:
    if not val:
        return ""
    return val.split(" — ", 1)[0].strip()


def _user_listings_choices(user: dict[str, Any] | None) -> list[str]:
    if not user:
        return []
    rows = [r for r in db.list_listings() if r.get("owner_id") == user["id"]]
    return [f"{r['item_id']} — {r['title']} [{r['status']}]" for r in rows]


def _buy_item_choices(rows: list[dict[str, Any]]) -> list[str]:
    return [f"{r['item_id']} — {r['title']} (Rs {int(r.get('price') or 0)})" for r in rows]


def _collector_job_choices(user: dict[str, Any] | None) -> list[str]:
    rows = db.list_listings()
    if not user:
        return []
    role = user.get("role", "citizen")
    relevant = []
    for r in rows:
        if role == "kabadiwala" and r["status"] in ("SCRAP_BROADCAST", "RESERVED"):
            relevant.append(r)
        elif role == "recycler" and r["status"] in ("PICKUP_REQUESTED", "RESERVED"):
            relevant.append(r)
        elif role == "admin" and r["status"] in ("SCRAP_BROADCAST", "PICKUP_REQUESTED", "DROPOFF_PENDING", "RESERVED"):
            relevant.append(r)
    return [f"{r['item_id']} — {r['title']} [{r['status']}] ({r.get('area', '')})" for r in relevant]


def _dropoff_choices(user: dict[str, Any] | None) -> list[str]:
    rows = db.list_listings()
    out = []
    for r in rows:
        if r["status"] == "DROPOFF_PENDING" and (not user or r.get("owner_id") == user["id"] or user.get("role") == "admin"):
            out.append(f"{r['item_id']} — {r['title']} ({r.get('area', '')})")
    return out


# ---------------------------------------------------------------------------
# Tab 1: Account, OTP Demo & Notifications
# ---------------------------------------------------------------------------

def handle_send_otp(phone: str, user: dict[str, Any] | None) -> tuple[str, list[list[str]], str]:
    try:
        res = otp.send_otp(phone)
        if res["ok"]:
            gr.Info(res["message"])
            status = f"<div class='kc-card'><b>DEMO OTP Sent:</b> <code>{html.escape(res['code'])}</code> (also shown in Demo SMS Inbox below; expires in 5 min, max 3 tries).</div>"
        else:
            gr.Warning(res["message"])
            status = f"<div class='kc-card kc-card-warn'>{html.escape(res['message'])}</div>"
        return status, _sms_rows(phone, user), res["message"]
    except ValueError as exc:
        return f"<div class='kc-card kc-card-warn'>{html.escape(str(exc))}</div>", _sms_rows(phone, user), str(exc)
    except Exception as exc:
        return f"<div class='kc-card kc-card-warn'>Could not send OTP: {html.escape(str(exc))}</div>", _sms_rows(phone, user), ""


def handle_verify_login(
    phone: str,
    code: str,
    name: str,
    role: str,
    city: str,
    area: str,
    pincode: str,
    college: str,
    lang: str,
) -> tuple[dict[str, Any] | None, str, str, str, str, list[list[str]], list[list[str]], dict, dict]:
    try:
        res = otp.verify_otp(phone, code)
        if not res["ok"]:
            gr.Warning(res["message"])
            return (
                None,
                f"<div class='kc-card kc-card-warn'>{html.escape(res['message'])}</div>",
                _user_status_banner(None, lang),
                _format_bell_badge(None),
                lang,
                _notifications_rows(None),
                _sms_rows(phone, None),
                gr.update(choices=[]),
                gr.update(choices=[]),
            )
        user = db.upsert_verified_user(
            phone=res["phone"],
            name=name or f"Citizen {res['phone'][-4:]}",
            role=role,
            city=city or "Ahmedabad",
            area=area,
            pincode=pincode,
            college=college,
            language=lang,
            is_demo=True,
        )
        user = db.get_user_by_id(int(user["id"]))
        gr.Info(f"Verified & logged in as {user['name']}!")
        return (
            user,
            f"<div class='kc-card'><b>Success!</b> Verified & logged in as <b>{html.escape(user['name'])}</b>.</div>",
            _user_status_banner(user, lang),
            _format_bell_badge(user),
            user.get("language") or lang,
            _notifications_rows(user),
            _sms_rows(user["phone"], user),
            gr.update(choices=_user_listings_choices(user)),
            gr.update(choices=_collector_job_choices(user)),
        )
    except Exception as exc:
        return (
            None,
            f"<div class='kc-card kc-card-warn'>{html.escape(str(exc))}</div>",
            _user_status_banner(None, lang),
            _format_bell_badge(None),
            lang,
            _notifications_rows(None),
            _sms_rows(phone, None),
            gr.update(),
            gr.update(),
        )


def quick_demo_login(preset_phone: str) -> tuple[dict[str, Any] | None, str, str, str, str, list[list[str]], list[list[str]], dict, dict, dict]:
    user = db.get_user_by_phone(preset_phone)
    if not user:
        db.seed_demo_data()
        user = db.get_user_by_phone(preset_phone)
    if not user:
        return None, "<div class='kc-card kc-card-warn'>Demo user not found. Click Reset Demo in Admin tab.</div>", _user_status_banner(None), _format_bell_badge(None), "en", [], [], gr.update(), gr.update(), gr.update()
    lang = user.get("language") or "en"
    gr.Info(f"Switched to {user['name']}")
    return (
        user,
        f"<div class='kc-card'>Logged in as <b>{html.escape(user['name'])}</b> ({html.escape(user['role'])}).</div>",
        _user_status_banner(user, lang),
        _format_bell_badge(user),
        lang,
        _notifications_rows(user),
        _sms_rows(user["phone"], user),
        gr.update(choices=_user_listings_choices(user)),
        gr.update(choices=_collector_job_choices(user)),
        gr.update(choices=_dropoff_choices(user)),
    )


def handle_business_submit(
    user: dict[str, Any] | None,
    biz_type: str,
    biz_name: str,
    biz_city: str,
    biz_pins: str,
    reg_no: str,
    delivers_to: str,
    doc_path: str | None,
) -> tuple[dict[str, Any] | None, str, str]:
    if not user or not user.get("verified"):
        return user, "<div class='kc-card kc-card-warn'>Log in with OTP first before registering a business account.</div>", _user_status_banner(user)
    try:
        bp = db.register_business_profile(
            user_id=int(user["id"]),
            business_name=biz_name,
            business_type=biz_type,
            city=biz_city,
            service_pincodes=biz_pins,
            registration_no=reg_no,
            delivers_to=delivers_to,
            document_path=doc_path or "",
        )
        updated_user = db.get_user_by_id(int(user["id"]))
        gr.Info(f"Submitted '{bp['business_name']}' — status is Pending Admin approval.")
        return (
            updated_user,
            f"<div class='kc-card'><b>Submitted!</b> Status is <b>{html.escape(bp['approval_status'])}</b>. An Admin must approve it in Tab 9 before you receive Verified badge or jobs.</div>",
            _user_status_banner(updated_user),
        )
    except Exception as exc:
        return user, f"<div class='kc-card kc-card-warn'>{html.escape(str(exc))}</div>", _user_status_banner(user)


def poll_notifications(user: dict[str, Any] | None, sms_phone_filter: str) -> tuple[str, str, list[list[str]], list[list[str]]]:
    return (
        _format_bell_badge(user),
        _user_status_banner(user),
        _notifications_rows(user),
        _sms_rows(sms_phone_filter, user),
    )


def handle_mark_read(user: dict[str, Any] | None, sms_phone_filter: str) -> tuple[str, str, list[list[str]], list[list[str]]]:
    if user:
        db.mark_all_notifications_read(user_id=int(user["id"]), phone=user["phone"])
    return poll_notifications(user, sms_phone_filter)


# ---------------------------------------------------------------------------
# Tab 2: Sell / Give E-Waste (Phase 3 + My Listings Route Actions)
# ---------------------------------------------------------------------------

def run_sell_ai_check(
    user: dict[str, Any] | None,
    photo_path: str | None,
    catalog_id: str | None,
    free_text_name: str,
    brand: str,
    age_years: float | None,
    working_status: str,
    condition: str,
    quantity: int,
    city: str,
    area: str,
    pincode: str,
    wants_money_choice: str,
    price: float | None,
) -> tuple[dict[str, Any] | None, str, str, dict, dict, dict, dict, dict, str, str]:
    ok, err_msg = db.is_verified_for_trading(user)
    if not ok:
        warn = f"<div class='kc-card kc-card-warn'>{html.escape(err_msg)}</div>"
        return None, warn, "", gr.update(visible=False), gr.update(visible=False), gr.update(visible=False), gr.update(), gr.update(visible=False), "", ""

    cat = db.get_catalog_item(catalog_id) if catalog_id else None
    declared_title = (free_text_name or "").strip() or (cat["name"] if cat else "")
    if not declared_title:
        return None, "<div class='kc-card kc-card-warn'>Select a product from the catalog or enter an item name.</div>", "", gr.update(visible=False), gr.update(visible=False), gr.update(visible=False), gr.update(), gr.update(visible=False), "", ""

    is_student = bool(cat and cat["category"] == "Student Corner")
    wants_money = wants_money_choice.startswith("Yes")

    result = ai_router.analyze_listing_with_ai(
        declared_title=declared_title,
        catalog_id=cat["catalog_id"] if cat else None,
        category=cat["category"] if cat else "General",
        is_student_corner=is_student,
        hazard_flags=cat["hazard_flags"] if cat else "none",
        wipe_data_needed=cat["wipe_data_needed"] if cat else "No",
        brand=brand,
        age_years=age_years,
        working_status=working_status,
        condition=condition,
        wants_money=wants_money,
        photo_path=photo_path,
    )

    provider_badge = f"<span class='kc-badge kc-badge-blue'>Checked by: {html.escape(result.provider)} ({html.escape(result.model)})</span>"
    if not result.is_safe or not result.is_ewaste:
        # Check 1 failed -> politely reject & never publish
        rej_id = db.generate_item_id(city or "Ahmedabad", cat["catalog_id"] if cat else "OTH")
        db.create_listing(
            item_id=rej_id,
            owner_id=int(user["id"]),
            catalog_id=cat["catalog_id"] if cat else None,
            title=declared_title,
            category=cat["category"] if cat else "Rejected",
            city=city or "Ahmedabad",
            area=area,
            pincode=pincode,
            working_status=working_status,
            condition=condition,
            ai_provider_used=result.provider,
            ai_notes=result.rejection_reason,
            is_student_corner=is_student,
            actor=f"user:{user['id']}",
        )
        db.transition_listing_status(rej_id, "AI_CHECKING", actor="ai_router", details=result.provider)
        db.transition_listing_status(rej_id, "REJECTED", actor="ai_router", details=result.rejection_reason)
        rej_html = (
            f"<div class='kc-card kc-card-danger'>{provider_badge}"
            f"<span class='kc-badge kc-badge-red'>REJECTED</span>"
            f"<h3 style='margin:6px 0;'>Listing Not Accepted ({html.escape(rej_id)})</h3>"
            f"<p>{html.escape(result.rejection_reason or result.two_sentence_explanation)}</p></div>"
        )
        return None, rej_html, "", gr.update(visible=False), gr.update(visible=False), gr.update(visible=False), gr.update(), gr.update(visible=False), "", ""

    # Counter-questions (up to 3 radio groups)
    cqs = result.counter_questions
    q_updates = []
    for idx in range(3):
        if idx < len(cqs):
            q = cqs[idx]
            q_updates.append(gr.update(visible=True, label=q["label"], choices=q["options"], value=q["default"]))
        else:
            q_updates.append(gr.update(visible=False, choices=[], value=None))

    # Impact nudge card + verified official fact
    impact = db.get_impact_for_item(cat["catalog_id"] if cat else None, cat["size_class"] if cat else "small", is_student)
    fact = db.VERIFIED_WHY_RECYCLE_FACTS[0 if result.recommended_route in ("RECYCLE", "SCRAP") else 1]

    mismatch_html = ""
    if not result.photo_matches_declared:
        mismatch_html = (
            f"<div class='kc-card kc-card-warn'><b>Check 2 — Photo Confirmation Needed:</b> "
            f"{html.escape(result.photo_mismatch_note or 'Please confirm your photo matches the declared item.')}</div>"
        )

    route_cards = []
    for r_code, r_desc in [
        ("RESALE", "Sell to a verified buyer in Buy tab"),
        ("DONATE", "Give free to a DEMO NGO"),
        ("RECYCLE", "Greenest choice for damaged/end-of-life electronics"),
        ("SCRAP", "Broadcast to approved DEMO kabadiwalas"),
    ]:
        is_rec = r_code == result.recommended_route
        star = "⭐ RECOMMENDED: " if is_rec else ""
        style = "border:2px solid #16a34a;background:#dcfce7;" if is_rec else "border:1px solid #d1d5db;background:#fff;"
        route_cards.append(f"<div style='padding:8px 10px;border-radius:8px;margin-bottom:6px;{style}'><b>{star}{r_code}</b> — {r_desc}</div>")

    summary_html = (
        f"<div class='kc-card'>{provider_badge}"
        f"<span class='kc-badge'>Check 1 Passed</span>"
        f"<p style='margin:6px 0;'>{html.escape(result.two_sentence_explanation)}</p>"
        f"<p><b>Route rule reason:</b> {html.escape(result.route_reason)}</p>"
        f"{''.join(route_cards)}"
        f"<div style='margin-top:8px;padding:10px;border-radius:8px;background:#ecfdf5;border:1px solid #6ee7b7;'>"
        f"<b>Approximate Impact Nudge:</b> ~<b>{impact['approx_kg_recovered']} kg</b> materials recovered &amp; "
        f"~<b>{impact['approx_co2e_kg_avoided']} kg CO2e</b> avoided <i>({html.escape(impact['label_note'])})</i>.<br>"
        f"<b>Why recycle:</b> {html.escape(fact['fact'])} "
        f"(<a href='{html.escape(fact['url'], quote=True)}' target='_blank' rel='noopener noreferrer'>{html.escape(fact['source'])} ↗</a>)"
        f"</div></div>"
        f"{mismatch_html}"
    )

    draft = {
        "catalog_id": cat["catalog_id"] if cat else None,
        "title": declared_title,
        "category": cat["category"] if cat else "General E-Waste",
        "size_class": cat["size_class"] if cat else "medium",
        "hazard_flags": cat["hazard_flags"] if cat else "none",
        "wipe_data_needed": cat["wipe_data_needed"] if cat else "No",
        "brand": brand,
        "age_years": age_years,
        "working_status": working_status,
        "condition": condition,
        "quantity": int(quantity or 1),
        "wants_money": wants_money,
        "price": float(price or 0) if wants_money else 0.0,
        "city": (city or "Ahmedabad").strip() or "Ahmedabad",
        "area": (area or "").strip(),
        "pincode": (pincode or "").strip(),
        "recommended_route": result.recommended_route,
        "photo_path": photo_path or "",
        "photo_matches_declared": result.photo_matches_declared,
        "provider": result.provider,
        "ai_notes": result.two_sentence_explanation,
        "is_student_corner": is_student,
    }
    return (
        draft,
        summary_html,
        f"Recommended: {result.recommended_route}",
        q_updates[0],
        q_updates[1],
        q_updates[2],
        gr.update(value=result.recommended_route),
        gr.update(visible=not result.photo_matches_declared, value=result.photo_matches_declared),
        result.two_sentence_explanation,
        cat["indicative_value_range"] if cat else "DEMO indicative: agree with buyer",
    )


def confirm_register_listing(
    user: dict[str, Any] | None,
    draft: dict[str, Any] | None,
    chosen_route: str,
    override_confirmed: bool,
    photo_confirmed: bool,
    checklist: list[str],
    q1: str | None,
    q2: str | None,
    q3: str | None,
    sc_branch: str,
    sc_size: str,
    sc_college: str,
    sc_year: str,
    sc_washed: bool,
    sc_stained: bool,
) -> tuple[str, str | None, str | None, dict, dict, str, str]:
    ok, err_msg = db.is_verified_for_trading(user)
    if not ok:
        return f"<div class='kc-card kc-card-warn'>{html.escape(err_msg)}</div>", None, None, gr.update(), gr.update(), _format_bell_badge(user), ""
    if not draft:
        return "<div class='kc-card kc-card-warn'>Click <b>Run AI Check &amp; Questions</b> first.</div>", None, None, gr.update(), gr.update(), _format_bell_badge(user), ""

    if not draft.get("photo_matches_declared") and not photo_confirmed:
        return "<div class='kc-card kc-card-warn'>Please confirm that your photo matches the item (Check 2).</div>", None, None, gr.update(), gr.update(), _format_bell_badge(user), ""

    if chosen_route != draft["recommended_route"] and not override_confirmed:
        return (
            f"<div class='kc-card kc-card-warn'>You changed the route from <b>{draft['recommended_route']}</b> to <b>{chosen_route}</b>. "
            "Tick <b>Confirm route override</b> before submitting.</div>",
            None,
            None,
            gr.update(),
            gr.update(),
            _format_bell_badge(user),
            "",
        )

    required_checks = {"Data wiped", "Battery safe", "Photo clear", "Hand over only to verified collectors"}
    if not required_checks.issubset(set(checklist or [])):
        return (
            "<div class='kc-card kc-card-warn'>Please check all 4 safety &amp; quality checklist boxes before registering.</div>",
            None,
            None,
            gr.update(),
            gr.update(),
            _format_bell_badge(user),
            "",
        )

    cid = draft.get("catalog_id") or "OTH-001"
    item_id = db.generate_item_id(draft["city"], cid)
    qr_p = qr.generate_qr_png(item_id)
    lbl_p = qr.generate_printable_label(
        item_id,
        draft["title"],
        category=draft["category"],
        size_class=draft["size_class"],
        city=draft["city"],
        is_student_corner=bool(draft["is_student_corner"]),
    )

    sc_meta = {}
    if draft["is_student_corner"]:
        sc_meta = {
            "branch": sc_branch,
            "size": sc_size,
            "college": sc_college or user.get("college", ""),
            "year": sc_year,
            "washed": bool(sc_washed),
            "stained": bool(sc_stained),
        }

    notes = f"{draft['ai_notes']} | Answers: {q1 or '-'}, {q2 or '-'}, {q3 or '-'}"
    db.create_listing(
        item_id=item_id,
        owner_id=int(user["id"]),
        catalog_id=draft.get("catalog_id"),
        title=draft["title"],
        category=draft["category"],
        size_class=draft["size_class"],
        hazard_flags=draft["hazard_flags"],
        wipe_data_needed=draft["wipe_data_needed"],
        brand=draft["brand"],
        age_years=draft["age_years"],
        working_status=draft["working_status"],
        condition=draft["condition"],
        quantity=draft["quantity"],
        wants_money=(chosen_route == "RESALE"),
        price=draft["price"] if chosen_route == "RESALE" else 0.0,
        city=draft["city"],
        area=draft["area"],
        pincode=draft["pincode"],
        route=chosen_route,
        photos=[draft["photo_path"]] if draft.get("photo_path") else [],
        ai_provider_used=draft["provider"],
        ai_notes=notes,
        qr_path=str(qr_p),
        label_path=str(lbl_p),
        is_student_corner=bool(draft["is_student_corner"]),
        student_meta=sc_meta,
        is_demo=True,
        actor=f"user:{user['id']}",
    )

    active_status = db.route_to_active_status(chosen_route, draft["size_class"])
    for st in ("AI_CHECKING", "ROUTE_SUGGESTED", "ROUTE_CONFIRMED", active_status):
        db.transition_listing_status(item_id, st, actor=f"user:{user['id']}", details=f"Confirmed route {chosen_route}")

    dispatch = db.dispatch_route_notifications(item_id, demo_mode=DEMO_MODE)
    db.award_green_points(int(user["id"]), 20 if chosen_route in ("RECYCLE", "DONATE") else 10)
    gr.Info(f"Registered {item_id} -> {active_status}!")

    extra_html = ""
    if chosen_route == "DONATE":
        ngos = assistant._rank_ngos(area=draft["area"], pincode=draft["pincode"])[:3]
        ngo_list = "".join(
            f"<li><b>{html.escape(n['name'])}</b> ({html.escape(n['area'])}) — {html.escape(n['phone'])} — "
            f"<a href='{html.escape(n['maps_search_link'], quote=True)}' target='_blank' rel='noopener noreferrer'>Maps ↗</a></li>"
            for n in ngos
        )
        extra_html = f"<p><b>Nearest DEMO NGOs:</b></p><ul>{ngo_list}</ul>"
    elif chosen_route == "RECYCLE":
        fit = "recycle_pickup" if draft["size_class"] in ("heavy", "medium") else "recycle_dropoff"
        centres = assistant._rank_centres(fit, city=draft["city"], area=draft["area"], pincode=draft["pincode"])[:3]
        c_list = "".join(
            f"<li><b>{html.escape(c['name'])}</b> ({html.escape(c['area'])}) — Phone: {html.escape(db.format_blank(c['phone']))} — "
            f"<a href='{html.escape(c['maps_search_link'], quote=True)}' target='_blank' rel='noopener noreferrer'>Maps ↗</a></li>"
            for c in centres
        )
        extra_html = f"<p><b>Directory {fit.replace('_', ' ')} options:</b></p><ul>{c_list}</ul>" if c_list else ""

    bulk_msg = "<br><span class='kc-badge kc-badge-amber'>Bulk collection alert sent to area collectors!</span>" if dispatch["bulk_alert"] else ""
    out_card = (
        f"<div class='kc-card'><span class='kc-badge'>REGISTERED</span>"
        f"<span class='kc-badge'>{html.escape(active_status)}</span>{bulk_msg}"
        f"<h3 style='margin:6px 0;'>{html.escape(draft['title'])} — <code>{html.escape(item_id)}</code></h3>"
        f"<p>Route: <b>{html.escape(chosen_route)}</b> &nbsp;|&nbsp; Notified collectors: <b>{dispatch['notified_collectors']}</b></p>"
        f"{extra_html}</div>"
    )
    speech_txt = f"Item registered with ID {item_id} under route {chosen_route}."
    return (
        out_card,
        str(qr_p),
        str(lbl_p),
        gr.update(choices=_user_listings_choices(user), value=f"{item_id} — {draft['title']} [{active_status}]"),
        gr.update(choices=_dropoff_choices(user)),
        _format_bell_badge(user),
        speech_txt,
    )


def handle_my_listing_action(
    user: dict[str, Any] | None,
    selected: str | None,
    action: str,
    new_price: float | None,
) -> tuple[str, dict, str | None, str | None]:
    if not user:
        return "<div class='kc-card kc-card-warn'>Please log in first.</div>", gr.update(), None, None
    item_id = _extract_id(selected)
    if not item_id:
        return "<div class='kc-card kc-card-warn'>Select one of your listings first.</div>", gr.update(), None, None
    try:
        if action == "accept_buyer":
            updated = db.respond_buy_request(item_id, int(user["id"]), accept=True)
            gr.Info("Accepted buyer! Full phone numbers shared in Notifications & Demo SMS.")
            return f"<div class='kc-card'>Accepted buyer for <code>{item_id}</code> -> <b>{updated['status']}</b>.</div>", gr.update(choices=_user_listings_choices(user)), None, None
        if action == "decline_buyer":
            updated = db.respond_buy_request(item_id, int(user["id"]), accept=False)
            return f"<div class='kc-card'>Declined buyer request; <code>{item_id}</code> stays <b>{updated['status']}</b>.</div>", gr.update(choices=_user_listings_choices(user)), None, None
        if action == "lower_price":
            updated = db.lower_price_or_switch_recycle(item_id, int(user["id"]), new_price=new_price)
            return f"<div class='kc-card'>Updated price for <code>{item_id}</code> to <b>Rs {int(updated.get('price') or 0)}</b>.</div>", gr.update(choices=_user_listings_choices(user)), None, None
        if action == "switch_recycle":
            updated = db.lower_price_or_switch_recycle(item_id, int(user["id"]), switch_to_recycle=True)
            return f"<div class='kc-card'>Switched <code>{item_id}</code> to <b>RECYCLE</b> ({updated['status']}).</div>", gr.update(choices=_user_listings_choices(user)), None, None
        if action == "porter":
            db.create_notification(
                user_id=int(user["id"]),
                phone=user["phone"],
                channel="bell",
                title="DEMO Porter Request Simulated",
                message=f"[DEMO placeholder] Simulated porter booking submitted for {item_id}.",
                related_item_id=item_id,
            )
            return f"<div class='kc-card'><b>DEMO Placeholder:</b> Simulated porter booking sent for <code>{item_id}</code>.</div>", gr.update(), None, None
        if action == "complete":
            updated, pdf_path = db.complete_listing(item_id, actor=f"user:{user['id']}")
            gr.Info(f"{item_id} completed! Certificate generated.")
            return (
                f"<div class='kc-card'><b>Completed!</b> Responsible Disposal Certificate generated for <code>{item_id}</code>.</div>",
                gr.update(choices=_user_listings_choices(user)),
                updated.get("certificate_path"),
                pdf_path,
            )
        return "<div class='kc-card kc-card-warn'>Unknown action.</div>", gr.update(), None, None
    except Exception as exc:
        return f"<div class='kc-card kc-card-warn'>{html.escape(str(exc))}</div>", gr.update(), None, None


# ---------------------------------------------------------------------------
# Tab 3 & Tab 4: Buy / Browse & Student Corner (Phase 5)
# ---------------------------------------------------------------------------

def _render_cards_html(rows: list[dict[str, Any]], empty_msg: str) -> str:
    if not rows:
        return f"<div class='kc-card kc-card-warn'>{html.escape(empty_msg)}</div>"
    cards = []
    for r in rows:
        price_val = r.get("price") or 0
        price_badge = "FREE / Donate" if (r.get("route") == "DONATE" or price_val <= 0) else f"Rs {int(price_val)}"
        ver_badge = "<span class='kc-badge'>Verified Seller</span>" if r.get("seller_verified") else ""
        demo_badge = "<span class='kc-badge kc-badge-amber'>DEMO</span>" if r.get("is_demo") else ""
        sc_badge = "<span class='kc-badge kc-badge-blue'>Student Corner</span>" if r.get("is_student_corner") else ""
        hygiene = ""
        meta = r.get("student_meta") or {}
        if r.get("is_student_corner"):
            washed_txt = "Washed / Dry-cleaned" if meta.get("washed") else "Unwashed (wash before use)"
            stained_warn = "<br><span class='kc-badge kc-badge-red'>Hygiene note: stained coat — wash thoroughly before lab use</span>" if meta.get("stained") else ""
            hygiene = (
                f"<div class='kc-meta'>College: {html.escape(meta.get('college') or 'Not set')} | "
                f"Branch: {html.escape(meta.get('branch') or '-')} | Size: {html.escape(meta.get('size') or '-')} | "
                f"{washed_txt}{stained_warn}</div>"
            )
        masked = otp.mask_phone(r.get("seller_phone"))
        cards.append(
            f"<div class='kc-item-card'>"
            f"<div>{demo_badge}{ver_badge}{sc_badge}<span class='kc-badge'>{html.escape(r['status'])}</span></div>"
            f"<h4 style='margin:6px 0 4px 0;'>{html.escape(r['title'])}</h4>"
            f"<div><code>{html.escape(r['item_id'])}</code> &nbsp;|&nbsp; <b>{price_badge}</b></div>"
            f"<div class='kc-meta'>Condition: {html.escape(r.get('condition', ''))} | Size: {html.escape(r.get('size_class', ''))} | "
            f"Area: {html.escape(db.format_blank(r.get('area')))}, {html.escape(r.get('city', 'Ahmedabad'))} ({html.escape(db.format_blank(r.get('pincode')))})</div>"
            f"<div class='kc-meta'>Seller contact: {html.escape(masked)} (revealed after accept)</div>"
            f"{hygiene}</div>"
        )
    return f"<p>Showing <b>{len(rows)}</b> item(s):</p><div class='kc-grid'>{''.join(cards)}</div>"


def handle_browse_search(
    search_text: str,
    category: str,
    condition: str,
    min_price: float | None,
    max_price: float | None,
    route_type: str,
    area: str,
    pincode: str,
    city: str,
    size_filter: str,
    verified_only: bool,
    sort_order: str,
) -> tuple[str, dict]:
    rows = db.search_listings(
        search_text=search_text,
        category=category,
        condition=condition,
        min_price=min_price,
        max_price=max_price,
        route_type=route_type,
        area=area,
        pincode=pincode,
        city=city,
        size_filter=size_filter,
        verified_only=verified_only,
        newest_first=(sort_order != "Oldest first"),
    )
    choices = _buy_item_choices(rows)
    return (
        _render_cards_html(rows, "No matching listings found. Try clearing one or two filters."),
        gr.update(choices=choices, value=choices[0] if choices else None),
    )


def handle_request_to_buy(user: dict[str, Any] | None, selected: str | None) -> tuple[str, str]:
    item_id = _extract_id(selected)
    if not item_id:
        return "<div class='kc-card kc-card-warn'>Select an item from the dropdown first.</div>", _format_bell_badge(user)
    try:
        if not user:
            raise PermissionError("Please log in with OTP in Tab 1 before requesting an item.")
        db.request_to_buy(item_id, int(user["id"]))
        gr.Info(f"Buy request sent to seller for {item_id}!")
        return f"<div class='kc-card'><b>Request sent!</b> Seller notified via Bell &amp; Demo SMS for <code>{item_id}</code>.</div>", _format_bell_badge(user)
    except Exception as exc:
        return f"<div class='kc-card kc-card-warn'>{html.escape(str(exc))}</div>", _format_bell_badge(user)


def handle_student_search(college: str, coat_size: str, washed_only: bool, search_text: str) -> tuple[str, dict]:
    rows = db.search_listings(
        search_text=search_text,
        student_corner_only=True,
        college_filter=college,
        coat_size_filter=coat_size,
    )
    if washed_only:
        rows = [r for r in rows if (r.get("student_meta") or {}).get("washed")]
    choices = _buy_item_choices(rows)
    return (
        _render_cards_html(rows, "No Student Corner items match those filters yet."),
        gr.update(choices=choices, value=choices[0] if choices else None),
    )


# ---------------------------------------------------------------------------
# Tab 5: Collector & Drop-off
# ---------------------------------------------------------------------------

def handle_collector_action(user: dict[str, Any] | None, selected: str | None, action: str) -> tuple[str, dict, str | None, str | None]:
    if not user:
        return "<div class='kc-card kc-card-warn'>Log in as a DEMO Kabadiwala or Recycler in Tab 1 first.</div>", gr.update(), None, None
    item_id = _extract_id(selected)
    if not item_id:
        return "<div class='kc-card kc-card-warn'>Select a collection job first.</div>", gr.update(), None, None
    try:
        if action == "accept":
            updated = db.accept_collector_job(item_id, int(user["id"]))
            gr.Info(f"Accepted job {item_id}!")
            return f"<div class='kc-card'><b>Job Accepted!</b> <code>{item_id}</code> is now <b>{updated['status']}</b>. Citizen notified!</div>", gr.update(choices=_collector_job_choices(user)), None, None
        updated, pdf_path = db.complete_listing(item_id, actor=f"user:{user['id']}")
        gr.Info(f"Completed {item_id}! Certificate ready.")
        return f"<div class='kc-card'><b>Handover Completed!</b> Certificate generated for <code>{item_id}</code>.</div>", gr.update(choices=_collector_job_choices(user)), updated.get("certificate_path"), pdf_path
    except Exception as exc:
        return f"<div class='kc-card kc-card-warn'>{html.escape(str(exc))}</div>", gr.update(), None, None


def handle_dropoff_proof(user: dict[str, Any] | None, selected: str | None, photo_path: str | None, manual_ok: bool) -> tuple[str, dict, str | None, str | None]:
    item_id = _extract_id(selected)
    if not item_id:
        return "<div class='kc-card kc-card-warn'>Select a small drop-off item first.</div>", gr.update(), None, None
    ok, msg, pdf_path = db.submit_dropoff_proof(
        item_id,
        photo_path,
        manual_confirm=manual_ok,
        actor=f"user:{user['id']}" if user else "citizen",
    )
    if not ok:
        return f"<div class='kc-card kc-card-warn'>{html.escape(msg)}</div>", gr.update(), None, None
    listing = db.get_listing(item_id)
    gr.Info(f"Drop-off verified for {item_id}!")
    return (
        f"<div class='kc-card'><b>{html.escape(msg)}</b></div>",
        gr.update(choices=_dropoff_choices(user)),
        listing.get("certificate_path") if listing else None,
        pdf_path,
    )


# ---------------------------------------------------------------------------
# Tab 6: Ask Buddy (AI Assistant)
# ---------------------------------------------------------------------------

def handle_buddy_chat(
    user_msg: str,
    history: list[dict[str, str]] | None,
    user: dict[str, Any] | None,
    lang: str,
) -> tuple[list[dict[str, str]], str, str, str]:
    hist = list(history or [])
    text = (user_msg or "").strip()
    if not text:
        return hist, "", "<span class='kc-badge'>Answered by: offline rules</span>", ""

    res = assistant.ask_buddy(
        text,
        role=user["role"] if user else "citizen",
        language=lang,
        current_tab="Ask Buddy",
        user_id=int(user["id"]) if user else None,
    )
    hist.append({"role": "user", "content": text})
    hist.append({"role": "assistant", "content": res.text})
    badge = f"<span class='kc-badge kc-badge-blue'>Answered by: {html.escape(res.provider)} ({html.escape(res.model)})</span>"
    if res.failover_note:
        badge += f" <span class='kc-meta'>{html.escape(res.failover_note)}</span>"
    return hist, "", badge, res.text


def handle_buddy_where_form(
    catalog_id: str | None,
    working_status: str,
    condition: str,
    age_years: float | None,
    city: str,
    area: str,
    pincode: str,
    wants_money_choice: str,
    history: list[dict[str, str]] | None,
) -> tuple[list[dict[str, str]], str, str]:
    route, answer, _ = assistant.suggest_where_to_go(
        catalog_id=catalog_id,
        working_status=working_status,
        condition=condition,
        age_years=age_years,
        city=city,
        area=area,
        pincode=pincode,
        wants_money=wants_money_choice.startswith("Yes"),
    )
    hist = list(history or [])
    hist.append({"role": "user", "content": f"Where should I sell/give: {catalog_id} ({working_status}, {condition}) in {area or city}?"})
    hist.append({"role": "assistant", "content": answer})
    badge = f"<span class='kc-badge'>Route by Python rules: {route}</span> <span class='kc-badge kc-badge-blue'>Answered by: offline rules</span>"
    return hist, badge, answer


def handle_create_ticket(
    user: dict[str, Any] | None,
    category: str,
    message: str,
) -> tuple[str, list[list[str]], list[list[str]]]:
    try:
        tkt = db.create_support_ticket(category, message, user_id=int(user["id"]) if user else None)
        gr.Info(f"Support ticket #{tkt['id']} created!")
        user_rows = _ticket_rows(user_id=int(user["id"]) if user else None)
        all_rows = _ticket_rows()
        return f"<div class='kc-card'>Created Support Ticket <b>#{tkt['id']}</b> (status: <b>{tkt['status']}</b>).</div>", user_rows, all_rows
    except Exception as exc:
        return f"<div class='kc-card kc-card-warn'>{html.escape(str(exc))}</div>", _ticket_rows(user_id=int(user["id"]) if user else None), _ticket_rows()


def _ticket_rows(user_id: int | None = None) -> list[list[str]]:
    rows = db.list_support_tickets(user_id=user_id)
    return [[str(r["id"]), str(r.get("user_id") or "Guest"), r["category"], r["message"], r["status"], r["created_at"]] for r in rows]


# ---------------------------------------------------------------------------
# Tab 7: Scan QR & Certificates
# ---------------------------------------------------------------------------

def handle_scan_lookup(image_path: str | None, manual_id: str) -> tuple[str, list[list[str]], str | None]:
    decoded = ""
    note = ""
    if image_path:
        val = qr.decode_qr_from_image(image_path)
        if val:
            decoded = val
            note = f"Decoded via OpenCV QR: {val}"
        elif (manual_id or "").strip():
            decoded = manual_id.strip()
            note = "Used manual Item ID fallback."
        else:
            return "<div class='kc-card kc-card-warn'>No QR code detected. Upload a clearer photo or type the Item ID below.</div>", [], None
    elif (manual_id or "").strip():
        decoded = manual_id.strip()
        note = "Looked up by Item ID."
    else:
        return "<div class='kc-card kc-card-warn'>Upload a QR photo or type an Item ID.</div>", [], None

    item = db.get_listing(decoded)
    if not item:
        return f"<div class='kc-card kc-card-warn'>No listing found with Item ID <code>{html.escape(decoded)}</code>.</div>", [], None

    logs = db.list_audit_log(entity_id=item["item_id"], limit=50)
    audit_rows = [[str(r["id"]), r["created_at"], r["action"], r.get("old_status") or "—", r.get("new_status") or "—", r["actor"], r["details"]] for r in logs]
    card = (
        f"<div class='kc-card'><span class='kc-badge'>{html.escape(item['status'])}</span>"
        f"<span class='kc-badge'>{html.escape(item.get('route') or 'DRAFT')}</span>"
        f"<h3 style='margin:6px 0;'>{html.escape(item['title'])}</h3>"
        f"<p><b>Item ID:</b> <code>{html.escape(item['item_id'])}</code> &nbsp;|&nbsp; "
        f"<b>Area:</b> {html.escape(db.format_blank(item.get('area')))}, {html.escape(item.get('city', 'Ahmedabad'))}</p>"
        f"<p class='kc-meta'>{html.escape(note)}</p></div>"
    )
    cert = item.get("certificate_path") or None
    return card, audit_rows, cert


# ---------------------------------------------------------------------------
# Tab 8: Recyclers Finder & Impact Dashboard
# ---------------------------------------------------------------------------

def handle_city_finder(city: str, area: str, pincode: str, route_fit: str) -> tuple[str, list[list[str]]]:
    clean_city = (city or "Ahmedabad").strip() or "Ahmedabad"
    if clean_city.lower() == "ahmedabad":
        centres = db.list_directory_centres(route_fit=route_fit, city="Ahmedabad")
        cards = []
        for c in centres:
            link = html.escape(c["maps_search_link"] or maps.maps_search_url(f"{c['name']} Ahmedabad"), quote=True)
            cards.append(
                f"<div class='kc-item-card'>"
                f"<b>{html.escape(c['name'])}</b><div class='kc-meta'>{html.escape(c['centre_id'])} • {html.escape(c['centre_type'])}</div>"
                f"<div>Area: {html.escape(c['area'])} ({html.escape(c['zone'])})</div>"
                f"<div>Address: {html.escape(c['full_address'])}</div>"
                f"<div>Phone: {html.escape(db.format_blank(c['phone']))} | Hours: {html.escape(db.format_blank(c['hours']))}</div>"
                f"<div>Status: {html.escape(c['verification_status'])}</div>"
                f"<div><a href='{link}' target='_blank' rel='noopener noreferrer'>Open Google Maps ↗</a></div>"
                f"</div>"
            )
        gap_url = html.escape(maps.maps_search_url("e-waste recycler in Vandemataram Tragad Jagatpur New Ranip Ahmedabad"), quote=True)
        html_out = (
            "<p><b>Ahmedabad Directory (reference only — NOT app accounts, NEVER marked Verified):</b></p>"
            f"<div class='kc-grid'>{''.join(cards)}</div>"
            f"<div class='kc-card kc-card-warn' style='margin-top:10px;'><b>Coverage gap (Vandemataram / Tragad / Jagatpur / New Ranip):</b> "
            f"No centre listed in this area yet. <a href='{gap_url}' target='_blank' rel='noopener noreferrer'>Search Google Maps ↗</a></div>"
        )
        amc = [[r["item"], r["type"], r["run_by"], r["coverage"], r["note"]] for r in db.list_amc_services()]
        return html_out, amc

    res = maps.find_recyclers_for_city(clean_city, area=area, pincode=pincode)
    cards = []
    for c in res.get("centres", []):
        s_link = html.escape(c["maps_search_link"], quote=True)
        d_link = html.escape(c.get("maps_directions_link") or c["maps_search_link"], quote=True)
        cards.append(
            f"<div class='kc-item-card'>"
            f"<span class='kc-badge kc-badge-amber'>{html.escape(c['verification_status'])}</span><br>"
            f"<b>{html.escape(c['name'])}</b><div class='kc-meta'>Area: {html.escape(c.get('area', clean_city))}</div>"
            f"<div>Address: {html.escape(c.get('full_address', 'Not available'))}</div>"
            f"<div>Phone: {html.escape(c.get('phone', 'Not available'))}</div>"
            f"<div><a href='{s_link}' target='_blank' rel='noopener noreferrer'>Search Maps ↗</a> | "
            f"<a href='{d_link}' target='_blank' rel='noopener noreferrer'>Directions ↗</a></div></div>"
        )
    tier3 = (
        f"<div class='kc-card'><b>{html.escape(res['tier'])}</b><p>{html.escape(res['note'])}</p>"
        f"<p><a href='{html.escape(res['maps_search'], quote=True)}' target='_blank' rel='noopener noreferrer'>Search Google Maps: e-waste recycler in {html.escape(clean_city)} ↗</a></p>"
        f"<p><a href='{html.escape(maps.maps_directions_url(f'e-waste collection centre, {clean_city}'), quote=True)}' target='_blank' rel='noopener noreferrer'>Google Maps Directions ↗</a></p>"
        f"</div>"
    )
    html_out = tier3 + (f"<div class='kc-grid'>{''.join(cards)}</div>" if cards else "")
    return html_out, []


def render_impact_and_leaderboard() -> tuple[str, list[list[Any]]]:
    stats = db.get_impact_dashboard()
    r = stats["by_route"]
    areas_str = ", ".join(f"{a} ({c})" for a, c in stats["top_areas"]) or "None yet"
    facts_li = "".join(
        f"<li>{html.escape(f['fact'])} — <a href='{html.escape(f['url'], quote=True)}' target='_blank' rel='noopener noreferrer'>{html.escape(f['source'])} ↗</a></li>"
        for f in db.VERIFIED_WHY_RECYCLE_FACTS
    )
    html_out = f"""
    <div class='kc-card'>
        <h3 style='margin:0 0 8px 0;'>Live Impact Dashboard</h3>
        <p><b>Total Active/Completed Items:</b> {stats['total_listings']} &nbsp;|&nbsp;
           <b>Completed Handovers:</b> {stats['completed_count']}</p>
        <p><b>By Route:</b> RESALE: <b>{r.get('RESALE', 0)}</b> | DONATE: <b>{r.get('DONATE', 0)}</b> |
           RECYCLE: <b>{r.get('RECYCLE', 0)}</b> | SCRAP: <b>{r.get('SCRAP', 0)}</b></p>
        <p><b>Approx. Materials Diverted:</b> ~<b>{stats['approx_total_kg']} kg</b> (approximate) &nbsp;|&nbsp;
           <b>Approx. CO2e Avoided:</b> ~<b>{stats['approx_total_co2e']} kg</b> (approximate)</p>
        <p><b>Top Areas:</b> {html.escape(areas_str)}</p>
        <hr style='margin:8px 0;'>
        <b>Verified Official Facts (Why Recycle):</b>
        <ul style='margin:4px 0 0 18px;'>{facts_li}</ul>
    </div>
    """
    return html_out, stats["leaderboard"]


# ---------------------------------------------------------------------------
# Tab 9: Admin Panel, Failover Crash Switch, Demo Seed/Reset
# ---------------------------------------------------------------------------

def _biz_rows() -> list[list[str]]:
    return [
        [
            str(b["id"]),
            b["business_name"],
            b["business_type"],
            b["city"],
            b["service_pincodes"],
            b["registration_no"],
            b["approval_status"],
            otp.mask_phone(b["phone"]),
        ]
        for b in db.list_business_profiles()
    ]


def handle_admin_unlock(pin: str) -> tuple[bool, str, list[list[str]], list[list[str]]]:
    if (pin or "").strip() == ADMIN_PIN:
        gr.Info("Admin unlocked!")
        return True, "<div class='kc-card'><b>Admin Unlocked.</b> You can approve businesses, resolve tickets, and toggle AI failover.</div>", _biz_rows(), _ticket_rows()
    return False, "<div class='kc-card kc-card-danger'>Incorrect Admin PIN. (Default in .env.example is 1234)</div>", [], []


def handle_admin_biz_decision(unlocked: bool, biz_id: int | None, decision: str) -> tuple[str, list[list[str]]]:
    if not unlocked:
        return "<div class='kc-card kc-card-warn'>Unlock Admin with PIN first.</div>", []
    if not biz_id:
        return "<div class='kc-card kc-card-warn'>Enter the Business ID # from the table.</div>", _biz_rows()
    try:
        updated = db.approve_business_profile(int(biz_id), decision=decision, actor="admin_pin")
        gr.Info(f"Business #{biz_id} -> {updated['approval_status']}")
        return f"<div class='kc-card'>Business <b>#{biz_id}</b> updated to <b>{updated['approval_status']}</b>.</div>", _biz_rows()
    except Exception as exc:
        return f"<div class='kc-card kc-card-warn'>{html.escape(str(exc))}</div>", _biz_rows()


def handle_admin_resolve_ticket(unlocked: bool, ticket_id: int | None) -> tuple[str, list[list[str]]]:
    if not unlocked:
        return "<div class='kc-card kc-card-warn'>Unlock Admin with PIN first.</div>", []
    if not ticket_id:
        return "<div class='kc-card kc-card-warn'>Enter Ticket ID # to resolve.</div>", _ticket_rows()
    try:
        tkt = db.resolve_support_ticket(int(ticket_id), actor="admin_pin")
        return f"<div class='kc-card'>Support Ticket <b>#{tkt['id']}</b> marked <b>resolved</b>.</div>", _ticket_rows()
    except Exception as exc:
        return f"<div class='kc-card kc-card-warn'>{html.escape(str(exc))}</div>", _ticket_rows()


def handle_crash_switch(enabled: bool) -> str:
    ai_router.set_simulate_primary_crash(enabled)
    if enabled:
        ai_router.reset_circuit_breakers()
        return "<div class='kc-card kc-card-warn'><b>Simulate Primary AI Crash: ON</b> — Gemini primary will fail immediately and route to Backup / Offline Rules!</div>"
    ai_router.reset_circuit_breakers()
    return "<div class='kc-card'><b>Simulate Primary AI Crash: OFF</b> — Normal Primary → Backup → Offline failover restored.</div>"


def handle_load_or_reset_demo(reset: bool) -> tuple[str, dict, str, list[list[Any]]]:
    info = db.reset_demo_data() if reset else db.seed_demo_data()
    impact_html, lb_rows = render_impact_and_leaderboard()
    gr.Info("Demo data ready!")
    return (
        f"<div class='kc-card'>Demo DB ready: <b>{info['users']}</b> accounts, <b>{info['listings']}</b> listings.</div>",
        gr.update(choices=_buy_item_choices(db.search_listings())),
        impact_html,
        lb_rows,
    )


# ---------------------------------------------------------------------------
# Language & Read-Aloud Handlers (Phase 7)
# ---------------------------------------------------------------------------

def handle_language_change(lang_code: str, user: dict[str, Any] | None) -> tuple[str, str, str, str]:
    if user:
        db.set_user_language(int(user["id"]), lang_code)
    hero = (
        f"<div class='kc-hero'>"
        f"<h1>{html.escape(i18n.t('app_title', lang_code))} "
        f"<span class='kc-badge'>{'DEMO Mode ON' if DEMO_MODE else 'Live Mode'}</span></h1>"
        f"<p>{html.escape(i18n.t('hero_subtitle', lang_code))}</p>"
        f"</div>"
    )
    banner = f"<div class='kc-greenest-banner'>♻️ {html.escape(i18n.t('greenest_banner', lang_code))}</div>"
    return hero, banner, i18n.t("buddy_intro", lang_code), f"<span class='kc-meta'>Language: {lang_code}</span>"


def handle_tts_fallback(clean_text: str, lang_code: str, browser_status: str) -> tuple[str | None, str]:
    if browser_status == "browser_ok":
        return None, f"Read aloud via browser SpeechSynthesis ({tts.LANG_BCP47.get(lang_code, 'en-IN')})."
    audio_path, note = tts.synthesize_gtts_fallback(clean_text, lang_code)
    return audio_path, note


# ---------------------------------------------------------------------------
# Build UI
# ---------------------------------------------------------------------------

def build_app() -> gr.Blocks:
    db.bootstrap_db()
    db.seed_demo_data()

    with gr.Blocks(title=PROJECT_NAME) as demo:
        user_state = gr.State(None)
        sell_draft_state = gr.State(None)
        admin_unlocked_state = gr.State(False)
        last_buddy_text = gr.State(i18n.t("buddy_intro", "en"))
        last_sell_speech = gr.State("")

        # Live polling timer (5s) for bell count & Demo SMS inbox
        notif_timer = gr.Timer(value=5.0, active=True)

        # Hidden buttons triggered by the fixed bottom-right floating navigation buttons
        fab_nav_sell = gr.Button("NavSell", elem_id="kc-hidden-nav-sell", elem_classes=["kc-hidden-nav"])
        fab_nav_buy = gr.Button("NavBuy", elem_id="kc-hidden-nav-buy", elem_classes=["kc-hidden-nav"])
        fab_nav_buddy = gr.Button("NavBuddy", elem_id="kc-hidden-nav-buddy", elem_classes=["kc-hidden-nav"])

        hero_html = gr.HTML(
            f"<div class='kc-hero'><h1>{PROJECT_NAME} <span class='kc-badge'>{'DEMO Mode ON' if DEMO_MODE else 'Live Mode'}</span></h1>"
            f"<p>{html.escape(i18n.t('hero_subtitle', 'en'))}</p></div>"
        )

        # Top Accessibility, Language, Bell & Read-Aloud Bar
        with gr.Row():
            lang_dd = gr.Dropdown(
                label="Language / भाषा / ભાષા",
                choices=i18n.LANGUAGES,
                value="en",
                scale=2,
                elem_id="kc-lang-select",
            )
            high_contrast_cb = gr.Checkbox(label="High Contrast", value=False, scale=1, elem_id="kc-hc-toggle")
            large_text_cb = gr.Checkbox(label="Large Text", value=False, scale=1, elem_id="kc-lt-toggle")
            bell_md = gr.Markdown(_format_bell_badge(None))
            screen_tts_btn = gr.Button("🔊 Read Aloud (Summary)", scale=1, elem_id="kc-screen-tts-btn")

        tts_status_md = gr.Markdown("")
        tts_audio = gr.Audio(label="Read-Aloud Fallback Audio (gTTS)", autoplay=True, visible=True, elem_id="kc-tts-audio")
        user_banner_html = gr.HTML(_user_status_banner(None))

        with gr.Tabs(elem_id="kc-main-tabs", selected="account") as main_tabs:
            # --- TAB 1: Account & Alerts ---
            with gr.Tab("1. Account & Alerts", id="account"):
                gr.Markdown("### Quick 1-Click DEMO Accounts (for 2-Device Live Demo)")
                with gr.Row():
                    demo_seller_btn = gr.Button("DEMO Seller (Aarav)", variant="primary")
                    demo_buyer_btn = gr.Button("DEMO Buyer (Diya)", variant="secondary")
                    demo_kabadi_btn = gr.Button("DEMO Kabadiwala (Ramesh)")
                    demo_recycler_btn = gr.Button("DEMO Recycler (GreenChain)")
                    demo_admin_btn = gr.Button("DEMO Admin")

                with gr.Row():
                    with gr.Column():
                        gr.Markdown("### Citizen / Business OTP Login (10-digit Indian Mobile — No Aadhaar)")
                        otp_phone = gr.Textbox(label="10-digit Mobile Number", placeholder="e.g. 9876543210", elem_id="otp-phone")
                        send_otp_btn = gr.Button("Send OTP (Demo)", variant="primary", elem_id="send-otp-btn")
                        otp_feedback_html = gr.HTML()
                        otp_code = gr.Textbox(label="6-digit OTP", placeholder="Check toast or Demo SMS inbox", elem_id="otp-code")
                        reg_name = gr.Textbox(label="Your Name", placeholder="e.g. Priya Mehta")
                        reg_role = gr.Radio(label="Account Role", choices=["citizen", "kabadiwala", "recycler"], value="citizen")
                        with gr.Row():
                            reg_city = gr.Textbox(label="City", value="Ahmedabad")
                            reg_area = gr.Textbox(label="Area", value="Navrangpura")
                            reg_pin = gr.Textbox(label="Pincode", value="380009")
                        reg_college = gr.Textbox(label="College / Hostel (optional, for Student Corner)", placeholder="e.g. LD College of Engineering")
                        verify_login_btn = gr.Button("Verify & Log In", variant="primary", elem_id="verify-login-btn")

                    with gr.Column():
                        gr.Markdown("### Business Verification (Kabadiwala / Recycler — Stays Pending until Admin Approves)")
                        biz_type = gr.Radio(label="Business Type", choices=["kabadiwala", "recycler"], value="recycler")
                        biz_name = gr.Textbox(label="Business Name", placeholder="e.g. DEMO Navrangpura Recyclers")
                        biz_city = gr.Textbox(label="Service City", value="Ahmedabad")
                        biz_pins = gr.Textbox(label="Service Pincodes (comma-separated)", value="380009,380015")
                        biz_reg_no = gr.Textbox(label="CPCB EPR registration number (Recyclers) / Local permit or ID optional (Kabadiwalas)")
                        biz_delivers_to = gr.Textbox(label="Delivers to (registered recycler — for Kabadiwalas)", placeholder="e.g. DEMO GreenChain Recyclers")
                        biz_doc = gr.File(label="Upload Permit / Registration Document (optional in DEMO)", type="filepath")
                        biz_submit_btn = gr.Button("Submit Business Profile (Pending Approval)")
                        biz_feedback_html = gr.HTML()

                gr.Markdown("### Live Notifications & Demo SMS Inbox (Auto-refreshes every 5s)")
                with gr.Row():
                    sms_filter_phone = gr.Textbox(label="Filter Demo SMS Inbox by phone (optional)", placeholder="Leave blank for logged-in user")
                    refresh_notif_btn = gr.Button("Refresh Alerts")
                    mark_read_btn = gr.Button("Mark All Read")
                notif_table = gr.Dataframe(
                    label="Bell & In-App Alerts",
                    headers=["ID", "Time", "Channel", "Title", "Message", "Item ID", "Read"],
                    interactive=False,
                    wrap=True,
                )
                sms_table = gr.Dataframe(
                    label="DEMO SMS Inbox",
                    headers=["ID", "Time", "Phone (Masked)", "Title", "Message"],
                    interactive=False,
                    wrap=True,
                )

            # --- TAB 2: Sell / Give E-Waste ---
            with gr.Tab("2. Sell / Give E-Waste", id="sell"):
                gr.Markdown("### Step 1: Describe Your Item (Catalog or Free Text)")
                with gr.Row():
                    sell_photo = gr.Image(label="Upload Item Photo", type="filepath", elem_id="sell-photo")
                    with gr.Column():
                        sell_catalog = gr.Dropdown(label="Product from Catalog (searchable)", choices=_catalog_choices(), value="FRG-001", filterable=True, elem_id="sell-catalog")
                        sell_free_text = gr.Textbox(label="Or Type Item Name (free text)", placeholder="Leave blank to use catalog item")
                        sell_brand = gr.Textbox(label="Brand (optional)", placeholder="e.g. LG, Dell, boAt")
                        sell_age = gr.Number(label="Approx. Age (years)", value=3)
                with gr.Row():
                    sell_working = gr.Radio(label="Working Status", choices=["working", "partly working", "dead", "unknown"], value="working")
                    sell_condition = gr.Radio(label="Condition", choices=["like-new", "good", "poor", "destroyed"], value="good")
                    sell_wants_money = gr.Radio(label="Do you want money for it?", choices=["Yes, I want money", "No, donate / recycle free"], value="Yes, I want money")
                with gr.Row():
                    sell_qty = gr.Number(label="Quantity", value=1)
                    sell_price = gr.Number(label="Asking Price Rs (optional, indicative)", value=3500)
                    sell_city = gr.Textbox(label="City", value="Ahmedabad")
                    sell_area = gr.Textbox(label="Area", value="Navrangpura")
                    sell_pin = gr.Textbox(label="Pincode", value="380009")

                with gr.Accordion("Student Corner Fields (only for lab coats & student gear)", open=False):
                    with gr.Row():
                        sc_branch = gr.Textbox(label="Branch", placeholder="e.g. Chemical / Mechanical / EC")
                        sc_size = gr.Dropdown(label="Size (for lab coats)", choices=["Free", "XS", "S", "M", "L", "XL"], value="M")
                        sc_college = gr.Textbox(label="College / Hostel", placeholder="e.g. LD College of Engineering")
                        sc_year = gr.Textbox(label="Year", placeholder="e.g. 1st Year")
                    with gr.Row():
                        sc_washed = gr.Checkbox(label="Washed or dry-cleaned", value=True)
                        sc_stained = gr.Checkbox(label="Has lab stains (adds hygiene notice)", value=False)

                indicative_note = gr.Markdown("")
                ai_check_btn = gr.Button("Run AI Check & Questions", variant="primary", elem_id="ai-check-btn")

                gr.Markdown("### Step 2: AI Inspection, Counter-Questions & Route Selection")
                ai_summary_html = gr.HTML()
                rec_route_tb = gr.Textbox(label="Python-Recommended Route", interactive=False)
                cq1 = gr.Radio(label="Question 1", visible=False)
                cq2 = gr.Radio(label="Question 2", visible=False)
                cq3 = gr.Radio(label="Question 3", visible=False)
                photo_confirm_cb = gr.Checkbox(label="I confirm my uploaded photo matches the declared item", visible=False, value=True)

                with gr.Row():
                    chosen_route_radio = gr.Radio(label="Final Route (Python rules recommend one; you may override)", choices=["RESALE", "DONATE", "RECYCLE", "SCRAP"], value="RESALE")
                    override_cb = gr.Checkbox(label="Confirm route override (if changed from recommendation)", value=False)

                final_checklist = gr.CheckboxGroup(
                    label="Step 3: Final Safety & Handover Checklist (Required)",
                    choices=["Data wiped", "Battery safe", "Photo clear", "Hand over only to verified collectors"],
                    value=["Data wiped", "Battery safe", "Photo clear", "Hand over only to verified collectors"],
                )
                with gr.Row():
                    register_btn = gr.Button("Confirm and Register Item", variant="primary", elem_id="confirm-register-btn")
                    sell_tts_btn = gr.Button("🔊 Read Result Aloud")
                register_html = gr.HTML()
                with gr.Row():
                    sell_qr_img = gr.Image(label="Generated QR PNG", type="filepath", interactive=False)
                    sell_label_img = gr.Image(label="Printable Label PNG", type="filepath", interactive=False)

                gr.Markdown("### My Listings & Handover Actions")
                with gr.Row():
                    my_listing_dd = gr.Dropdown(label="Select one of my listings", choices=[])
                    my_new_price = gr.Number(label="New lower price (Rs)", value=2500)
                with gr.Row():
                    accept_buyer_btn = gr.Button("Accept Buyer (Reveal Contacts)", variant="primary")
                    decline_buyer_btn = gr.Button("Decline Buyer")
                    lower_price_btn = gr.Button("Lower Price")
                    switch_recycle_btn = gr.Button("Switch to Recycle")
                    porter_btn = gr.Button("Book a Porter (DEMO Placeholder)")
                    mark_complete_btn = gr.Button("Mark Completed & Generate Certificate", variant="primary")
                my_action_html = gr.HTML()
                with gr.Row():
                    my_cert_img = gr.Image(label="Disposal Certificate (PNG)", type="filepath", interactive=False)
                    my_cert_pdf = gr.File(label="Disposal Certificate (PDF)")

            # --- TAB 3: Buy / Browse ---
            with gr.Tab("3. Buy / Browse", id="buy"):
                gr.Markdown("### Browse & Filter Available Electronics and Free Donations")
                with gr.Row():
                    b_search = gr.Textbox(label="Search keyword / ID / area", placeholder="e.g. fridge, laptop, Navrangpura")
                    b_cat = gr.Dropdown(label="Category", choices=_catalog_categories(), value="All")
                    b_cond = gr.Dropdown(label="Condition", choices=["All", "like-new", "good", "poor"], value="All")
                    b_route = gr.Dropdown(label="Route Type", choices=[("All", "All"), ("For Sale", "sale"), ("Free / Donate", "free")], value="All")
                with gr.Row():
                    b_min_p = gr.Number(label="Min Price (Rs)", value=0)
                    b_max_p = gr.Number(label="Max Price (Rs)", value=0)
                    b_area = gr.Textbox(label="Area")
                    b_pin = gr.Textbox(label="Pincode")
                    b_city = gr.Textbox(label="City", value="Ahmedabad")
                with gr.Row():
                    b_size = gr.Dropdown(label="Size / Handling", choices=["All", "pickup", "dropoff", "heavy", "medium", "small"], value="All")
                    b_verified = gr.Checkbox(label="Verified Sellers Only", value=False)
                    b_sort = gr.Dropdown(label="Sort", choices=["Newest first", "Oldest first"], value="Newest first")
                    b_search_btn = gr.Button("Apply Filters", variant="primary", elem_id="buy-search-btn")
                buy_results_html = gr.HTML()
                gr.Markdown("### Request to Buy / Claim Selected Item")
                with gr.Row():
                    buy_select_dd = gr.Dropdown(label="Select item to request", choices=[])
                    buy_req_btn = gr.Button("Request to Buy / Claim", variant="primary", elem_id="buy-request-btn")
                buy_req_html = gr.HTML()

            # --- TAB 4: Student Corner ---
            with gr.Tab("4. Student Corner", id="student"):
                gr.Markdown("### Student Corner (Not E-Waste: Lab Coats, Goggles, Drafters, Calculators)")
                with gr.Row():
                    st_search = gr.Textbox(label="Search item", placeholder="e.g. lab coat, drafter, calculator")
                    st_college = gr.Textbox(label="Filter by College / Hostel", placeholder="e.g. LD College, Nirma, CEPT")
                    st_size = gr.Dropdown(label="Coat Size", choices=["All", "XS", "S", "M", "L", "XL", "Free"], value="All")
                    st_washed = gr.Checkbox(label="Washed / Dry-cleaned only", value=False)
                    st_filter_btn = gr.Button("Search Student Corner", variant="primary")
                st_results_html = gr.HTML()
                with gr.Row():
                    st_select_dd = gr.Dropdown(label="Select student item", choices=[])
                    st_req_btn = gr.Button("Request Student Item", variant="primary")
                st_req_html = gr.HTML()

            # --- TAB 5: Collector & Drop-off ---
            with gr.Tab("5. Collector & Drop-off", id="jobs"):
                gr.Markdown("### Kabadiwala / Recycler Jobs & Small-Item Drop-Off Tag Proof")
                with gr.Row():
                    with gr.Column():
                        gr.Markdown("#### Approved Collector Queue (Scrap Broadcasts & Recycle Pickups)")
                        job_dd = gr.Dropdown(label="Available / Assigned Jobs", choices=[])
                        with gr.Row():
                            job_refresh_btn = gr.Button("Refresh Jobs")
                            job_accept_btn = gr.Button("Accept Job (First Wins)", variant="primary")
                            job_complete_btn = gr.Button("Complete Pickup & Issue Certificate")
                        job_html = gr.HTML()
                    with gr.Column():
                        gr.Markdown("#### Citizen Drop-Off Proof (Small Items in DROPOFF_PENDING)")
                        dropoff_dd = gr.Dropdown(label="My Pending Drop-off Item", choices=[])
                        dropoff_img = gr.Image(label="Upload Photo of Item + QR/Paper Tag", type="filepath")
                        dropoff_manual_cb = gr.Checkbox(label="Manual review fallback: handwritten Item ID tag is clearly visible", value=False)
                        dropoff_submit_btn = gr.Button("Submit Drop-off Proof & Get Certificate", variant="primary")
                        dropoff_html = gr.HTML()
                with gr.Row():
                    jobs_cert_img = gr.Image(label="Generated Disposal Certificate (PNG)", type="filepath", interactive=False)
                    jobs_cert_pdf = gr.File(label="Generated Disposal Certificate (PDF)")

            # --- TAB 6: Ask Buddy (AI) ---
            with gr.Tab("6. Ask Buddy (AI)", id="buddy"):
                gr.Markdown("### Kabadiwala Connect Buddy — App Help & Where-To-Go Advisor")
                buddy_badge_html = gr.HTML("<span class='kc-badge kc-badge-blue'>Answered by: offline rules</span>")
                buddy_chatbot = gr.Chatbot(
                    label="Chat with Buddy",
                    value=[{"role": "assistant", "content": i18n.t("buddy_intro", "en")}],
                    height=340,
                    elem_id="buddy-chatbot",
                )
                with gr.Row():
                    buddy_input = gr.Textbox(label="Ask Buddy a question", placeholder="e.g. I didn't get my OTP, or Where can I give my old fridge?", scale=4, elem_id="buddy-input")
                    buddy_send_btn = gr.Button("Send", variant="primary", scale=1, elem_id="buddy-send-btn")
                    buddy_tts_btn = gr.Button("🔊 Read Last Reply", scale=1, elem_id="buddy-tts-btn")

                gr.Markdown("**Quick Suggested Questions:**")
                with gr.Row():
                    chip_btns = [gr.Button(q, size="sm") for q in assistant.SUGGESTED_QUESTIONS]

                with gr.Row():
                    act_sell_btn = gr.Button("Start a listing for this →")
                    act_ngo_btn = gr.Button("Show NGOs / Directory →")
                    act_pickup_btn = gr.Button("Show pickup options →")

                with gr.Accordion("Quick 'Where To Go' Form (uses the same Python rules as Sell Flow)", open=False):
                    with gr.Row():
                        wf_cat = gr.Dropdown(label="Product", choices=_catalog_choices(), value="FRG-001", filterable=True)
                        wf_ws = gr.Radio(label="Working?", choices=["working", "partly working", "dead"], value="partly working")
                        wf_cond = gr.Radio(label="Condition", choices=["like-new", "good", "poor", "destroyed"], value="poor")
                    with gr.Row():
                        wf_age = gr.Number(label="Age (years)", value=8)
                        wf_city = gr.Textbox(label="City", value="Ahmedabad")
                        wf_area = gr.Textbox(label="Area", value="Vasna")
                        wf_pin = gr.Textbox(label="Pincode", value="380007")
                        wf_money = gr.Radio(label="Want money?", choices=["Yes, want money", "No, free / recycle"], value="No, free / recycle")
                    wf_btn = gr.Button("Get Grounded Where-To-Go Plan", variant="primary")

                with gr.Accordion("Create Support Ticket (appears in Admin Tab)", open=False):
                    with gr.Row():
                        tkt_cat = gr.Dropdown(label="Category", choices=["otp", "listing", "qr", "collector", "general"], value="general")
                        tkt_msg = gr.Textbox(label="Describe your issue", placeholder="Tell us what went wrong...", scale=3)
                        tkt_btn = gr.Button("Create Support Ticket", variant="primary")
                    tkt_feedback_html = gr.HTML()
                    user_tickets_table = gr.Dataframe(
                        label="My Support Tickets",
                        headers=["Ticket #", "User ID", "Category", "Message", "Status", "Created At"],
                        interactive=False,
                    )

            # --- TAB 7: Scan QR & Certificates ---
            with gr.Tab("7. Scan QR / Certs", id="scan"):
                gr.Markdown("### Scan QR Label Photo (OpenCV) or Enter Item ID")
                with gr.Row():
                    scan_img = gr.Image(label="Upload QR / label photo", type="filepath")
                    scan_manual = gr.Textbox(label="Fallback: Item ID", placeholder="e.g. EW-2612-AMD-FRG-0001")
                scan_btn = gr.Button("Decode QR / Find Item", variant="primary")
                scan_card_html = gr.HTML()
                with gr.Row():
                    scan_audit_df = gr.Dataframe(
                        label="Item Audit Log",
                        headers=["Log #", "Time", "Action", "From", "To", "Actor", "Details"],
                        interactive=False,
                    )
                    scan_cert_img = gr.Image(label="Disposal Certificate (if Completed)", type="filepath", interactive=False)

            # --- TAB 8: Recyclers Finder & Impact ---
            with gr.Tab("8. Recyclers & Impact", id="finder"):
                greenest_html = gr.HTML(f"<div class='kc-greenest-banner'>♻️ {html.escape(i18n.t('greenest_banner', 'en'))}</div>")
                gr.Markdown("### Recycler Finder (Ahmedabad CSV Directory + Any Other City via Maps/Cache)")
                with gr.Row():
                    f_city = gr.Textbox(label="City", value="Ahmedabad", elem_id="finder-city")
                    f_area = gr.Textbox(label="Area / Locality", placeholder="e.g. Vasna, Vandemataram")
                    f_pin = gr.Textbox(label="Pincode", placeholder="e.g. 380009")
                    f_fit = gr.Dropdown(label="Route Fit (Ahmedabad)", choices=["All", "recycle_pickup", "recycle_dropoff", "scrap", "donate_reuse", "info_only"], value="All")
                    f_btn = gr.Button("Find Recyclers", variant="primary", elem_id="finder-btn")
                finder_html = gr.HTML()
                amc_df = gr.Dataframe(label="AMC Services (Ahmedabad)", headers=["Item", "Type", "Run By", "Coverage", "Note"], interactive=False)

                gr.Markdown("### Live Impact Dashboard & College / Hostel Leaderboard")
                refresh_dash_btn = gr.Button("Refresh Dashboard")
                impact_html = gr.HTML()
                leaderboard_df = gr.Dataframe(
                    label="College / Hostel Green Points Leaderboard",
                    headers=["College / Hostel", "Total Green Points", "Active Members"],
                    interactive=False,
                )

            # --- TAB 9: Admin & How It Works ---
            with gr.Tab("9. Admin & How It Works", id="admin"):
                with gr.Row():
                    with gr.Column():
                        gr.Markdown("### Admin Console (PIN Protected — from `.env` `ADMIN_PIN`)")
                        with gr.Row():
                            admin_pin_tb = gr.Textbox(label="Admin PIN", type="password", placeholder="Default in .env.example: 1234", elem_id="admin-pin-input")
                            admin_unlock_btn = gr.Button("Unlock Admin", variant="primary", elem_id="admin-unlock-btn")
                        admin_status_html = gr.HTML()

                        gr.Markdown("#### Approve / Reject Pending Business Profiles")
                        with gr.Row():
                            biz_id_num = gr.Number(label="Business ID #", precision=0)
                            biz_approve_btn = gr.Button("Approve (Give Verified Badge)", variant="primary")
                            biz_reject_btn = gr.Button("Reject")
                        admin_biz_action_html = gr.HTML()
                        admin_biz_df = gr.Dataframe(
                            label="Business Profiles",
                            headers=["ID", "Name", "Type", "City", "Pincodes", "Reg / Permit", "Status", "Phone"],
                            interactive=False,
                        )

                        gr.Markdown("#### Support Tickets")
                        with gr.Row():
                            tkt_resolve_id = gr.Number(label="Ticket ID #", precision=0)
                            tkt_resolve_btn = gr.Button("Mark Ticket Resolved", variant="primary")
                        admin_tkt_action_html = gr.HTML()
                        admin_tickets_df = gr.Dataframe(
                            label="All Support Tickets",
                            headers=["Ticket #", "User ID", "Category", "Message", "Status", "Created At"],
                            interactive=False,
                        )

                    with gr.Column():
                        gr.Markdown("### Live AI Failover & Demo Dataset Controls")
                        crash_switch_cb = gr.Checkbox(label="Simulate primary AI crash (live failover demo)", value=False, elem_id="crash-switch")
                        crash_status_html = gr.HTML()
                        with gr.Row():
                            load_demo_btn = gr.Button("Load Demo Data")
                            reset_demo_btn = gr.Button("Reset Demo Data", variant="stop")
                        demo_ctrl_html = gr.HTML()

                        gr.Markdown(
                            "### How It Works\n"
                            "1. **Verify with OTP** (10-digit mobile, Demo SMS inbox — no Aadhaar).\n"
                            "2. **Upload & AI Check** (Primary Gemini → Backup → Offline rules) + up to 3 counter-questions.\n"
                            "3. **Python Rules Route** (`RESALE`, `DONATE`, `RECYCLE`, `SCRAP`) + QR Label (`EW-YYMM-CITY3-CAT3-SEQ4`).\n"
                            "4. **Handover & Certificate** — live Bell/SMS alerts, bulk area alerts, and PNG+PDF Responsible Disposal Certificate.\n\n"
                            "### Translations Requiring Native-Speaker Review\n"
                            + "\n".join(f"- {n}" for n in i18n.NATIVE_REVIEW_NOTES)
                        )

        # Fixed bottom-right floating quick-jump buttons (>=48px)
        gr.HTML(
            """
            <div class='kc-fab-wrap' aria-label='Quick navigation'>
                <button type='button' class='kc-fab-btn' onclick="document.getElementById('kc-hidden-nav-sell')?.click()">Sell / Give</button>
                <button type='button' class='kc-fab-btn' onclick="document.getElementById('kc-hidden-nav-buy')?.click()">Buy / Find</button>
                <button type='button' class='kc-fab-btn kc-fab-buddy' onclick="document.getElementById('kc-hidden-nav-buddy')?.click()">Ask Buddy</button>
            </div>
            """
        )

        # --- Event Wiring ---
        # Floating & Action Tab Switches
        fab_nav_sell.click(lambda: gr.Tabs(selected="sell"), outputs=[main_tabs])
        fab_nav_buy.click(lambda: gr.Tabs(selected="buy"), outputs=[main_tabs])
        fab_nav_buddy.click(lambda: gr.Tabs(selected="buddy"), outputs=[main_tabs])
        act_sell_btn.click(lambda: gr.Tabs(selected="sell"), outputs=[main_tabs])
        act_ngo_btn.click(lambda: gr.Tabs(selected="finder"), outputs=[main_tabs])
        act_pickup_btn.click(lambda: gr.Tabs(selected="finder"), outputs=[main_tabs])

        # Language & Accessibility
        lang_dd.change(handle_language_change, [lang_dd, user_state], [hero_html, greenest_html, last_buddy_text, tts_status_md])
        high_contrast_cb.change(
            None,
            [high_contrast_cb],
            None,
            js="(on) => { document.body.classList.toggle('kc-high-contrast', Boolean(on)); }",
        )
        large_text_cb.change(
            None,
            [large_text_cb],
            None,
            js="(on) => { document.body.classList.toggle('kc-large-text', Boolean(on)); }",
        )

        # Read-Aloud buttons (SpeechSynthesis via js= -> gTTS fallback via Python)
        screen_tts_btn.click(
            handle_tts_fallback,
            inputs=[last_buddy_text, lang_dd, tts_status_md],
            outputs=[tts_audio, tts_status_md],
            js=tts.speech_synthesis_js(),
        )
        buddy_tts_btn.click(
            handle_tts_fallback,
            inputs=[last_buddy_text, lang_dd, tts_status_md],
            outputs=[tts_audio, tts_status_md],
            js=tts.speech_synthesis_js(),
        )
        sell_tts_btn.click(
            handle_tts_fallback,
            inputs=[last_sell_speech, lang_dd, tts_status_md],
            outputs=[tts_audio, tts_status_md],
            js=tts.speech_synthesis_js(),
        )

        # Account & OTP
        send_otp_btn.click(handle_send_otp, [otp_phone, user_state], [otp_feedback_html, sms_table, last_sell_speech])
        verify_login_btn.click(
            handle_verify_login,
            [otp_phone, otp_code, reg_name, reg_role, reg_city, reg_area, reg_pin, reg_college, lang_dd],
            [user_state, otp_feedback_html, user_banner_html, bell_md, lang_dd, notif_table, sms_table, my_listing_dd, job_dd],
        )

        demo_outputs = [user_state, otp_feedback_html, user_banner_html, bell_md, lang_dd, notif_table, sms_table, my_listing_dd, job_dd, dropoff_dd]
        demo_seller_btn.click(lambda: quick_demo_login("9898011111"), outputs=demo_outputs)
        demo_buyer_btn.click(lambda: quick_demo_login("9898022222"), outputs=demo_outputs)
        demo_kabadi_btn.click(lambda: quick_demo_login("9898044444"), outputs=demo_outputs)
        demo_recycler_btn.click(lambda: quick_demo_login("9898055555"), outputs=demo_outputs)
        demo_admin_btn.click(lambda: quick_demo_login("9898099999"), outputs=demo_outputs)

        biz_submit_btn.click(
            handle_business_submit,
            [user_state, biz_type, biz_name, biz_city, biz_pins, biz_reg_no, biz_delivers_to, biz_doc],
            [user_state, biz_feedback_html, user_banner_html],
        )
        refresh_notif_btn.click(poll_notifications, [user_state, sms_filter_phone], [bell_md, user_banner_html, notif_table, sms_table])
        mark_read_btn.click(handle_mark_read, [user_state, sms_filter_phone], [bell_md, user_banner_html, notif_table, sms_table])
        notif_timer.tick(poll_notifications, [user_state, sms_filter_phone], [bell_md, user_banner_html, notif_table, sms_table])

        # Sell flow
        ai_check_btn.click(
            run_sell_ai_check,
            [user_state, sell_photo, sell_catalog, sell_free_text, sell_brand, sell_age, sell_working, sell_condition, sell_qty, sell_city, sell_area, sell_pin, sell_wants_money, sell_price],
            [sell_draft_state, ai_summary_html, rec_route_tb, cq1, cq2, cq3, chosen_route_radio, photo_confirm_cb, last_sell_speech, indicative_note],
        )
        register_btn.click(
            confirm_register_listing,
            [user_state, sell_draft_state, chosen_route_radio, override_cb, photo_confirm_cb, final_checklist, cq1, cq2, cq3, sc_branch, sc_size, sc_college, sc_year, sc_washed, sc_stained],
            [register_html, sell_qr_img, sell_label_img, my_listing_dd, dropoff_dd, bell_md, last_sell_speech],
        )
        accept_buyer_btn.click(lambda u, s: handle_my_listing_action(u, s, "accept_buyer", None), [user_state, my_listing_dd], [my_action_html, my_listing_dd, my_cert_img, my_cert_pdf])
        decline_buyer_btn.click(lambda u, s: handle_my_listing_action(u, s, "decline_buyer", None), [user_state, my_listing_dd], [my_action_html, my_listing_dd, my_cert_img, my_cert_pdf])
        lower_price_btn.click(lambda u, s, p: handle_my_listing_action(u, s, "lower_price", p), [user_state, my_listing_dd, my_new_price], [my_action_html, my_listing_dd, my_cert_img, my_cert_pdf])
        switch_recycle_btn.click(lambda u, s: handle_my_listing_action(u, s, "switch_recycle", None), [user_state, my_listing_dd], [my_action_html, my_listing_dd, my_cert_img, my_cert_pdf])
        porter_btn.click(lambda u, s: handle_my_listing_action(u, s, "porter", None), [user_state, my_listing_dd], [my_action_html, my_listing_dd, my_cert_img, my_cert_pdf])
        mark_complete_btn.click(lambda u, s: handle_my_listing_action(u, s, "complete", None), [user_state, my_listing_dd], [my_action_html, my_listing_dd, my_cert_img, my_cert_pdf])

        # Buy & Student Corner
        b_search_btn.click(
            handle_browse_search,
            [b_search, b_cat, b_cond, b_min_p, b_max_p, b_route, b_area, b_pin, b_city, b_size, b_verified, b_sort],
            [buy_results_html, buy_select_dd],
        )
        buy_req_btn.click(handle_request_to_buy, [user_state, buy_select_dd], [buy_req_html, bell_md])
        st_filter_btn.click(handle_student_search, [st_college, st_size, st_washed, st_search], [st_results_html, st_select_dd])
        st_req_btn.click(handle_request_to_buy, [user_state, st_select_dd], [st_req_html, bell_md])

        # Collector & Drop-off
        job_refresh_btn.click(lambda u: gr.update(choices=_collector_job_choices(u)), [user_state], [job_dd])
        job_accept_btn.click(lambda u, s: handle_collector_action(u, s, "accept"), [user_state, job_dd], [job_html, job_dd, jobs_cert_img, jobs_cert_pdf])
        job_complete_btn.click(lambda u, s: handle_collector_action(u, s, "complete"), [user_state, job_dd], [job_html, job_dd, jobs_cert_img, jobs_cert_pdf])
        dropoff_submit_btn.click(handle_dropoff_proof, [user_state, dropoff_dd, dropoff_img, dropoff_manual_cb], [dropoff_html, dropoff_dd, jobs_cert_img, jobs_cert_pdf])

        # Buddy AI
        buddy_send_btn.click(handle_buddy_chat, [buddy_input, buddy_chatbot, user_state, lang_dd], [buddy_chatbot, buddy_input, buddy_badge_html, last_buddy_text])
        buddy_input.submit(handle_buddy_chat, [buddy_input, buddy_chatbot, user_state, lang_dd], [buddy_chatbot, buddy_input, buddy_badge_html, last_buddy_text])
        for q_text, btn in zip(assistant.SUGGESTED_QUESTIONS, chip_btns):
            btn.click(
                lambda h, u, l, q=q_text: handle_buddy_chat(q, h, u, l),
                [buddy_chatbot, user_state, lang_dd],
                [buddy_chatbot, buddy_input, buddy_badge_html, last_buddy_text],
            )
        wf_btn.click(handle_buddy_where_form, [wf_cat, wf_ws, wf_cond, wf_age, wf_city, wf_area, wf_pin, wf_money, buddy_chatbot], [buddy_chatbot, buddy_badge_html, last_buddy_text])
        tkt_btn.click(handle_create_ticket, [user_state, tkt_cat, tkt_msg], [tkt_feedback_html, user_tickets_table, admin_tickets_df])

        # Scan
        scan_btn.click(handle_scan_lookup, [scan_img, scan_manual], [scan_card_html, scan_audit_df, scan_cert_img])

        # Finder & Impact
        f_btn.click(handle_city_finder, [f_city, f_area, f_pin, f_fit], [finder_html, amc_df])
        refresh_dash_btn.click(render_impact_and_leaderboard, outputs=[impact_html, leaderboard_df])

        # Admin
        admin_unlock_btn.click(handle_admin_unlock, [admin_pin_tb], [admin_unlocked_state, admin_status_html, admin_biz_df, admin_tickets_df])
        biz_approve_btn.click(lambda ok, bid: handle_admin_biz_decision(ok, bid, "Approved"), [admin_unlocked_state, biz_id_num], [admin_biz_action_html, admin_biz_df])
        biz_reject_btn.click(lambda ok, bid: handle_admin_biz_decision(ok, bid, "Rejected"), [admin_unlocked_state, biz_id_num], [admin_biz_action_html, admin_biz_df])
        tkt_resolve_btn.click(handle_admin_resolve_ticket, [admin_unlocked_state, tkt_resolve_id], [admin_tkt_action_html, admin_tickets_df])
        crash_switch_cb.change(handle_crash_switch, [crash_switch_cb], [crash_status_html])
        load_demo_btn.click(lambda: handle_load_or_reset_demo(False), outputs=[demo_ctrl_html, buy_select_dd, impact_html, leaderboard_df])
        reset_demo_btn.click(lambda: handle_load_or_reset_demo(True), outputs=[demo_ctrl_html, buy_select_dd, impact_html, leaderboard_df])

        # Initial load
        demo.load(
            lambda: handle_browse_search("", "All", "All", 0, 0, "All", "", "", "Ahmedabad", "All", False, "Newest first"),
            outputs=[buy_results_html, buy_select_dd],
        )
        demo.load(lambda: handle_student_search("", "All", False, ""), outputs=[st_results_html, st_select_dd])
        demo.load(lambda: handle_city_finder("Ahmedabad", "", "", "All"), outputs=[finder_html, amc_df])
        demo.load(render_impact_and_leaderboard, outputs=[impact_html, leaderboard_df])

    return demo


def _local_lan_ip() -> str:
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.connect(("8.8.8.8", 80))
        ip = sock.getsockname()[0]
        sock.close()
        return ip
    except Exception:
        return "127.0.0.1"


def main() -> None:
    server_name = os.getenv("GRADIO_SERVER_NAME", "0.0.0.0").strip() or "0.0.0.0"
    server_port = int(os.getenv("PORT") or os.getenv("GRADIO_SERVER_PORT") or "7860")
    share = os.getenv("GRADIO_SHARE", "false").strip().lower() in ("1", "true", "yes", "on")

    print("=" * 64)
    print(f"{PROJECT_NAME} — Demo Mode: {DEMO_MODE}")
    print(f"Local URL : http://127.0.0.1:{server_port}")
    if server_name == "0.0.0.0":
        print(f"LAN URL   : http://{_local_lan_ip()}:{server_port}")
    if share:
        print("Public    : Gradio share=True enabled (URL prints below)")
    print("=" * 64)

    demo = build_app()
    favicon = BASE_DIR / "assets" / "favicon.png"
    demo.launch(
        server_name=server_name,
        server_port=server_port,
        share=share,
        theme=gr.themes.Soft(primary_hue="green", secondary_hue="emerald"),
        css=CUSTOM_CSS,
        head=GOOGLE_FONTS_HEAD,
        favicon_path=str(favicon) if favicon.exists() else None,
        allowed_paths=[str(BASE_DIR / "generated")],
    )


if __name__ == "__main__":
    main()
