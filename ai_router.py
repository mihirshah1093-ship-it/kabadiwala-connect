"""Central AI router: Gemini primary -> OpenAI-compatible backup -> Offline rules.

All AI calls (listing check, counter-questions, Buddy assistant, Tier-2 city research)
go through this module. Never crashes on stage: 8s timeout, 1 retry, 60s cooldown
circuit breaker, live 'Simulate primary AI crash' switch, and Pydantic validation.
"""

from __future__ import annotations

import base64
import concurrent.futures
import json
import logging
import mimetypes
import os
import re
import time
from pathlib import Path
from typing import Any, Literal

from dotenv import load_dotenv
from pydantic import BaseModel, Field

load_dotenv()

logger = logging.getLogger("kabadiwala_connect.ai_router")

TIMEOUT_SECONDS = 8.0
MAX_RETRIES = 1
SKIP_COOLDOWN_SECONDS = 60.0

_PROVIDER_SKIP_UNTIL: dict[str, float] = {}
_SIMULATE_PRIMARY_CRASH: bool = False

NON_EWASTE_KEYWORDS = {
    "banana", "apple", "sandwich", "pizza", "burger", "food", "vegetable",
    "shirt", "jeans", "shoe", "shoes", "sofa", "chair", "table", "bed",
    "dog", "cat", "plant", "flower", "brick", "cement", "garbage", "trash",
    "plastic bottle", "paper", "cardboard", "book", "notebook", "toy car (wooden)",
}

UNSAFE_LISTING_KEYWORDS = {
    "explosive", "firecracker", "gun", "weapon", "acid", "radioactive",
    "medical needle", "syringe", "biohazard", "leaking acid", "gas cylinder",
    "burning battery", "chemical",
}


class AssistantReplySchema(BaseModel):
    """Structured JSON response expected from LLM providers for Buddy."""

    reply: str = Field(..., description="Helpful, grounded reply in the requested language.")
    confidence: Literal["high", "medium", "low"] = "medium"
    suggest_ticket: bool = False
    actions: list[str] = Field(default_factory=list)


class RouterResult(BaseModel):
    """Normalized return value from ai_router containing which provider answered."""

    text: str
    provider: Literal["primary", "backup", "offline rules"]
    model: str
    suggest_ticket: bool = False
    actions: list[str] = Field(default_factory=list)
    failover_note: str = ""


class ListingCheckSchema(BaseModel):
    """Validated JSON schema from AI listing inspection (low temperature)."""

    is_ewaste: bool = True
    is_safe: bool = True
    rejection_reason: str = ""
    photo_matches_declared: bool = True
    photo_mismatch_note: str = ""
    two_sentence_explanation: str = ""


class ListingCheckResult(BaseModel):
    """Combined result from Phase 3 Check 1, Check 2, counter-questions & Python route."""

    is_ewaste: bool
    is_safe: bool
    rejection_reason: str = ""
    photo_matches_declared: bool = True
    photo_mismatch_note: str = ""
    counter_questions: list[dict[str, Any]] = Field(default_factory=list)
    recommended_route: Literal["RESALE", "DONATE", "RECYCLE", "SCRAP"]
    route_reason: str
    two_sentence_explanation: str
    provider: Literal["primary", "backup", "offline rules"]
    model: str
    failover_note: str = ""


def set_simulate_primary_crash(enabled: bool) -> None:
    """Admin/demo switch to simulate primary Gemini failure live."""
    global _SIMULATE_PRIMARY_CRASH
    _SIMULATE_PRIMARY_CRASH = bool(enabled)


def get_simulate_primary_crash() -> bool:
    return _SIMULATE_PRIMARY_CRASH


def reset_circuit_breakers() -> None:
    """Clear provider cooldowns (helpful for tests or after fixing keys)."""
    _PROVIDER_SKIP_UNTIL.clear()


def _is_demo_mode() -> bool:
    return os.getenv("DEMO_MODE", "true").strip().lower() in ("1", "true", "yes", "on")


def recommend_route(
    working_status: str,
    condition: str,
    wants_money: bool,
) -> tuple[Literal["RESALE", "DONATE", "RECYCLE", "SCRAP"], str]:
    """Single source of truth for routing (shared by Phase 3 Sell Flow and Buddy).

    Rules:
    - RESALE  = working, good or like-new, owner wants money
    - DONATE  = working and good/like-new, owner wants no money
    - RECYCLE = partly working or poor, parts still recoverable
    - SCRAP   = dead or destroyed, only metal or parts left
    """
    ws = (working_status or "").strip().lower()
    cond = (condition or "").strip().lower()

    if ws in ("dead", "not working", "broken", "destroyed", "does not turn on") or cond in ("destroyed", "broken"):
        return "SCRAP", "This item is dead or destroyed, so only scrap metal and parts remain."
    if ws in ("partly working", "partial", "sometimes") or cond in ("poor", "fair", "damaged"):
        return "RECYCLE", "This item is partly working or in poor condition, so parts can be safely recovered by recycling."
    if ws in ("working", "yes", "fully working") and cond in ("like-new", "like new", "good", "excellent"):
        if wants_money:
            return "RESALE", "This item works well and is in good condition, and you want money for it — resale fits best."
        return "DONATE", "This item works well and is in good condition, and you want no money — donating to an NGO gives it a second life."
    return "RECYCLE", "Based on the details shared, safe recycling is the greenest recommended route."


def build_counter_questions(
    *,
    working_status: str,
    condition: str,
    hazard_flags: str,
    wipe_data_needed: str,
    wants_money: bool | None,
    has_box_or_bill: str = "",
    battery_status: str = "",
    damage_status: str = "",
    data_wiped_status: str = "",
) -> list[dict[str, Any]]:
    """Ask up to 3 radio-button counter-questions ONLY where info is missing."""
    questions: list[dict[str, Any]] = []

    if (working_status or "").strip().lower() in ("", "unknown", "not sure"):
        questions.append(
            {
                "key": "powers_on",
                "label": "1. Does the item power on?",
                "options": ["Yes, powers on fully", "Partly / flickers", "No, completely dead"],
                "default": "Partly / flickers",
            }
        )
    if not (damage_status or "").strip() and (condition or "").strip().lower() not in ("like-new", "destroyed"):
        questions.append(
            {
                "key": "damage",
                "label": "Physical or water damage?",
                "options": ["No visible damage", "Minor scratches / dent", "Cracked / water-damaged"],
                "default": "No visible damage",
            }
        )
    if "battery" in (hazard_flags or "").lower() and not (battery_status or "").strip():
        questions.append(
            {
                "key": "battery_safe",
                "label": "Is the battery swollen, hot, or leaking?",
                "options": ["No, battery looks normal", "Not sure", "Yes, swollen or leaking (handle carefully!)"],
                "default": "No, battery looks normal",
            }
        )
    if wants_money is None:
        questions.append(
            {
                "key": "wants_money",
                "label": "Do you want money for this item?",
                "options": ["Yes, I want money", "No, happy to donate / recycle free"],
                "default": "No, happy to donate / recycle free",
            }
        )
    if (wipe_data_needed or "").strip().lower() == "yes" and not (data_wiped_status or "").strip():
        questions.append(
            {
                "key": "data_wiped",
                "label": "Have you wiped personal data / factory reset?",
                "options": ["Yes, already wiped", "Will wipe before handover"],
                "default": "Will wipe before handover",
            }
        )
    if not (has_box_or_bill or "").strip():
        questions.append(
            {
                "key": "box_or_bill",
                "label": "Do you have the original box or bill?",
                "options": ["Yes, have box/bill", "No"],
                "default": "No",
            }
        )

    return questions[:3]


def _run_with_timeout(fn: Any, timeout: float = TIMEOUT_SECONDS) -> Any:
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(fn)
        return future.result(timeout=timeout)


def _extract_json(raw_text: str) -> dict[str, Any]:
    text = (raw_text or "").strip()
    if text.startswith("```"):
        lines = [ln for ln in text.splitlines() if not ln.strip().startswith("```")]
        text = "\n".join(lines).strip()
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else {"reply": str(parsed)}
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end > start:
            parsed = json.loads(text[start : end + 1])
            if isinstance(parsed, dict):
                return parsed
        return {"reply": text}


def _gemini_api_key() -> str:
    return (os.getenv("GEMINI_API_KEY", "").strip() or os.getenv("GOOGLE_API_KEY", "").strip())


def _gemini_model_name() -> str:
    return (
        os.getenv("GEMINI_MODEL", "").strip()
        or os.getenv("GEMINI_MODEL_NAME", "").strip()
        or "gemini-3.8-flash"
    )


def _call_gemini(
    system_prompt: str,
    user_prompt: str,
    image_path: str | None = None,
) -> tuple[dict[str, Any], str]:
    api_key = _gemini_api_key()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY / GOOGLE_API_KEY is not set in .env")
    if _SIMULATE_PRIMARY_CRASH:
        raise RuntimeError("Simulated primary AI crash switch is ON")

    model_name = _gemini_model_name()

    def _invoke() -> str:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        contents: list[Any] = [user_prompt]
        if image_path and Path(image_path).exists():
            mime, _ = mimetypes.guess_type(image_path)
            raw_bytes = Path(image_path).read_bytes()
            contents.append(types.Part.from_bytes(data=raw_bytes, mime_type=mime or "image/jpeg"))

        response = client.models.generate_content(
            model=model_name,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=0.2,
                response_mime_type="application/json",
            ),
        )
        return (response.text or "").strip()

    raw = _run_with_timeout(_invoke, TIMEOUT_SECONDS)
    return _extract_json(raw), model_name


def _call_openai_compat(
    system_prompt: str,
    user_prompt: str,
    image_path: str | None = None,
) -> tuple[dict[str, Any], str]:
    api_key = os.getenv("BACKUP_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("BACKUP_API_KEY is not set in .env")

    base_url = os.getenv("BACKUP_BASE_URL", "").strip() or None
    model_name = os.getenv("BACKUP_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini"

    def _invoke() -> str:
        from openai import OpenAI

        client = OpenAI(api_key=api_key, base_url=base_url, timeout=TIMEOUT_SECONDS)
        user_content: Any = user_prompt
        if image_path and Path(image_path).exists():
            mime, _ = mimetypes.guess_type(image_path)
            b64 = base64.b64encode(Path(image_path).read_bytes()).decode("ascii")
            user_content = [
                {"type": "text", "text": user_prompt},
                {"type": "image_url", "image_url": {"url": f"data:{mime or 'image/jpeg'};base64,{b64}"}},
            ]

        completion = client.chat.completions.create(
            model=model_name,
            temperature=0.2,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
        )
        return (completion.choices[0].message.content or "").strip()

    raw = _run_with_timeout(_invoke, TIMEOUT_SECONDS)
    return _extract_json(raw), model_name


def _call_with_failover(
    *,
    system_prompt: str,
    user_prompt: str,
    image_path: str | None = None,
    force_live_if_key: bool = True,
) -> tuple[dict[str, Any] | None, Literal["primary", "backup", "offline rules"], str, str]:
    """Shared primary -> backup -> offline failover engine (timeout 8s, 1 retry, 60s skip)."""
    notes: list[str] = []
    now = time.monotonic()
    gemini_key = _gemini_api_key()
    backup_key = os.getenv("BACKUP_API_KEY", "").strip()
    demo_mode = _is_demo_mode()

    if demo_mode and not (force_live_if_key and (gemini_key or backup_key)) and not _SIMULATE_PRIMARY_CRASH:
        return None, "offline rules", "local-rules", "Demo Mode active (no API key configured)."

    if gemini_key or _SIMULATE_PRIMARY_CRASH:
        if now < _PROVIDER_SKIP_UNTIL.get("primary", 0.0) and not _SIMULATE_PRIMARY_CRASH:
            notes.append("primary skipped (60s cooldown)")
        else:
            last_err = ""
            attempts = 1 if _SIMULATE_PRIMARY_CRASH else (1 + MAX_RETRIES)
            for attempt in range(attempts):
                try:
                    data, model_name = _call_gemini(system_prompt, user_prompt, image_path=image_path)
                    logger.info("AI answered by primary (%s)", model_name)
                    return data, "primary", model_name, " | ".join(notes)
                except Exception as exc:
                    last_err = str(exc)
                    logger.warning("Primary AI attempt %d failed: %s", attempt + 1, last_err)
            _PROVIDER_SKIP_UNTIL["primary"] = time.monotonic() + SKIP_COOLDOWN_SECONDS
            notes.append(f"primary failed ({last_err[:80]})")

    if backup_key:
        if time.monotonic() < _PROVIDER_SKIP_UNTIL.get("backup", 0.0):
            notes.append("backup skipped (60s cooldown)")
        else:
            last_err = ""
            for attempt in range(1 + MAX_RETRIES):
                try:
                    data, model_name = _call_openai_compat(system_prompt, user_prompt, image_path=image_path)
                    logger.info("AI answered by backup (%s)", model_name)
                    return data, "backup", model_name, " | ".join(notes)
                except Exception as exc:
                    last_err = str(exc)
                    logger.warning("Backup AI attempt %d failed: %s", attempt + 1, last_err)
            _PROVIDER_SKIP_UNTIL["backup"] = time.monotonic() + SKIP_COOLDOWN_SECONDS
            notes.append(f"backup failed ({last_err[:80]})")

    note = " | ".join(notes) if notes else "No live API key configured; used offline rules."
    logger.info("AI answered by offline rules (%s)", note)
    return None, "offline rules", "local-rules", note


def route_assistant_query(
    *,
    system_prompt: str,
    user_prompt: str,
    offline_fallback_text: str,
    offline_suggest_ticket: bool = False,
    offline_actions: list[str] | None = None,
    force_live_if_key: bool = True,
) -> RouterResult:
    """Route Buddy assistant calls through primary -> backup -> offline rules."""
    data, provider, model_name, note = _call_with_failover(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        force_live_if_key=force_live_if_key,
    )
    if data is not None:
        try:
            parsed = AssistantReplySchema.model_validate(data)
            if parsed.reply.strip():
                return RouterResult(
                    text=parsed.reply.strip(),
                    provider=provider,
                    model=model_name,
                    suggest_ticket=parsed.suggest_ticket,
                    actions=parsed.actions,
                    failover_note=note,
                )
        except Exception as exc:
            note = f"{note} | invalid JSON schema ({exc})".strip(" |")
            provider = "offline rules"
            model_name = "local-rules"

    return RouterResult(
        text=offline_fallback_text,
        provider=provider,
        model=model_name,
        suggest_ticket=offline_suggest_ticket,
        actions=list(offline_actions or []),
        failover_note=note,
    )


def _offline_listing_check(
    *,
    declared_title: str,
    is_student_corner: bool,
    working_status: str,
    condition: str,
    wants_money: bool,
    catalog_matched: bool,
    photo_path: str | None,
) -> ListingCheckSchema:
    """Deterministic keyword + catalog offline rules check (Last Resort)."""
    low = (declared_title or "").strip().lower()

    if any(re.search(rf"\b{re.escape(kw)}\b", low) for kw in UNSAFE_LISTING_KEYWORDS):
        return ListingCheckSchema(
            is_ewaste=False,
            is_safe=False,
            rejection_reason=(
                "This item looks hazardous or unsafe for citizen listing (e.g., leaking acid, "
                "explosives, or biohazard). Please contact local municipal safety services."
            ),
            photo_matches_declared=True,
            two_sentence_explanation="Safety check flagged hazardous material. This item cannot be listed on the marketplace.",
        )

    if not is_student_corner:
        is_non_ewaste = any(re.search(rf"\b{re.escape(kw)}\b", low) for kw in NON_EWASTE_KEYWORDS)
        if is_non_ewaste or (not catalog_matched and len(low) < 3):
            return ListingCheckSchema(
                is_ewaste=False,
                is_safe=True,
                rejection_reason=(
                    f"'{declared_title}' does not appear to be an electronic item or Student Corner item. "
                    "Only electronics/e-waste (or Student Corner lab items) can be listed here."
                ),
                photo_matches_declared=True,
                two_sentence_explanation=(
                    "This listing does not match our e-waste or Student Corner categories. "
                    "Please pick an electronic item from the catalog or use Student Corner for lab gear."
                ),
            )

    # Check 2 offline heuristic: if filename strongly names another product, warn to confirm
    photo_matches = True
    mismatch_note = ""
    if photo_path:
        fname = Path(photo_path).stem.lower()
        for other in ("laptop", "fridge", "phone", "earbud", "tv", "printer"):
            if other in fname and other not in low and not any(w in low for w in ("refrigerator",) if other == "fridge"):
                photo_matches = False
                mismatch_note = (
                    f"Uploaded photo filename suggests '{other}' while declared item is '{declared_title}'. "
                    "Please confirm the photo matches your item."
                )
                break

    route, reason = recommend_route(working_status, condition, wants_money)
    expl = f"Checked '{declared_title}' offline against catalog rules. {reason}"
    return ListingCheckSchema(
        is_ewaste=True,
        is_safe=True,
        photo_matches_declared=photo_matches,
        photo_mismatch_note=mismatch_note,
        two_sentence_explanation=expl,
    )


def analyze_listing_with_ai(
    *,
    declared_title: str,
    catalog_id: str | None,
    category: str,
    is_student_corner: bool,
    hazard_flags: str,
    wipe_data_needed: str,
    brand: str,
    age_years: float | None,
    working_status: str,
    condition: str,
    wants_money: bool,
    photo_path: str | None = None,
) -> ListingCheckResult:
    """Phase 3 listing check (Check 1 e-waste/safety, Check 2 photo match, counter-questions, Python route)."""
    route, reason = recommend_route(working_status, condition, wants_money)
    counter_qs = build_counter_questions(
        working_status=working_status,
        condition=condition,
        hazard_flags=hazard_flags,
        wipe_data_needed=wipe_data_needed,
        wants_money=wants_money,
    )

    offline_schema = _offline_listing_check(
        declared_title=declared_title,
        is_student_corner=is_student_corner,
        working_status=working_status,
        condition=condition,
        wants_money=wants_money,
        catalog_matched=bool(catalog_id),
        photo_path=photo_path,
    )

    system_prompt = (
        "You inspect an Indian e-waste / Student Corner listing. "
        "Do NOT decide the disposal route (Python decides that). "
        "Check 1: If is_student_corner is true, skip the e-waste check and ONLY verify is_safe (no dangerous/chemical/prohibited items). "
        "If is_student_corner is false, verify is_ewaste (electronics/appliances/cables/batteries) AND is_safe. "
        "Check 2: If an image is attached, verify photo_matches_declared. "
        "Write two_sentence_explanation in 2 simple sentences. "
        "Return strict JSON matching: "
        '{"is_ewaste": true, "is_safe": true, "rejection_reason": "", "photo_matches_declared": true, '
        '"photo_mismatch_note": "", "two_sentence_explanation": "..."}.'
    )
    user_prompt = (
        f"Declared item: {declared_title} | Category: {category} | Student Corner: {is_student_corner}\n"
        f"Brand: {brand or 'Unknown'} | Age (years): {age_years if age_years is not None else 'Unknown'}\n"
        f"Working status: {working_status} | Condition: {condition} | Wants money: {wants_money}\n"
        f"Python-chosen route (explain briefly, do not change): {route} — {reason}"
    )

    data, provider, model_name, note = _call_with_failover(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        image_path=photo_path,
    )
    chosen = offline_schema
    if data is not None:
        try:
            chosen = ListingCheckSchema.model_validate(data)
            if is_student_corner:
                chosen.is_ewaste = True  # Student Corner items always skip e-waste check
        except Exception as exc:
            note = f"{note} | invalid JSON ({exc})".strip(" |")
            provider = "offline rules"
            model_name = "local-rules"

    return ListingCheckResult(
        is_ewaste=chosen.is_ewaste,
        is_safe=chosen.is_safe,
        rejection_reason=chosen.rejection_reason,
        photo_matches_declared=chosen.photo_matches_declared,
        photo_mismatch_note=chosen.photo_mismatch_note,
        counter_questions=counter_qs,
        recommended_route=route,
        route_reason=reason,
        two_sentence_explanation=chosen.two_sentence_explanation or offline_schema.two_sentence_explanation,
        provider=provider,
        model=model_name,
        failover_note=note,
    )


def research_city_recyclers(city: str) -> list[dict[str, str]]:
    """Tier 2 optional AI research for non-Ahmedabad cities (strictly labelled unverified).

    Never invents phones/addresses; returns [] safely in Demo Mode or if offline.
    """
    gemini_key = _gemini_api_key()
    if _is_demo_mode() and not gemini_key:
        return []
    if not gemini_key and not os.getenv("BACKUP_API_KEY", "").strip():
        return []

    system_prompt = (
        "List up to 4 publicly known CPCB / State Pollution Control Board registered e-waste recyclers "
        "or collection centres for the requested Indian city. "
        "CRITICAL: NEVER invent phone numbers, street addresses, or registration numbers. "
        "If unknown, leave phone, address, and hours as empty strings ''. "
        'Return strict JSON: {"centres": [{"name": "...", "area": "...", "address": "", "phone": "", "hours": "", "source": "CPCB / SPCB list"}]}.'
    )
    user_prompt = f"City: {city}, India"
    data, _, _, _ = _call_with_failover(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        force_live_if_key=True,
    )
    if not data or not isinstance(data.get("centres"), list):
        return []
    cleaned: list[dict[str, str]] = []
    for c in data["centres"][:4]:
        if isinstance(c, dict) and (c.get("name") or "").strip():
            cleaned.append(
                {
                    "name": str(c.get("name", "")).strip(),
                    "area": str(c.get("area", "")).strip(),
                    "address": str(c.get("address", "")).strip(),
                    "phone": str(c.get("phone", "")).strip(),
                    "hours": str(c.get("hours", "")).strip(),
                    "source": str(c.get("source", "CPCB / SPCB reference")).strip(),
                }
            )
    return cleaned
