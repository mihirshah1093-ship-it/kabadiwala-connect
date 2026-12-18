"""QR code PNG, printable label generation, and OpenCV QR decoding helpers."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import qrcode
from PIL import Image, ImageDraw, ImageFont

PROJECT_ROOT = Path(__file__).resolve().parent.parent
GENERATED_DIR = PROJECT_ROOT / "generated"


def _load_font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    """Load a readable TrueType font with a safe fallback on Windows/Linux."""
    candidates = (
        ["arialbd.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf"]
        if bold
        else ["arial.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf"]
    )
    for name in candidates:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def generate_qr_png(item_id: str, output_dir: Path | str = GENERATED_DIR / "qr") -> Path:
    """Generate a high-contrast QR code PNG encoding the Item ID."""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    safe_name = "".join(ch for ch in item_id if ch.isalnum() or ch in "-_")
    out_path = out_dir / f"{safe_name}_qr.png"

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=4,
    )
    qr.add_data(item_id.strip())
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
    img.save(out_path, format="PNG")
    return out_path


def generate_printable_label(
    item_id: str,
    item_name: str,
    *,
    category: str = "",
    size_class: str = "",
    city: str = "Ahmedabad",
    is_student_corner: bool = False,
    output_dir: Path | str = GENERATED_DIR / "labels",
) -> Path:
    """Create a crisp printable label PNG containing Item ID, name, and QR code."""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    safe_name = "".join(ch for ch in item_id if ch.isalnum() or ch in "-_")
    out_path = out_dir / f"{safe_name}_label.png"

    width, height = 760, 400
    canvas = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(canvas)

    # Outer border + header strip
    brand_green = (22, 101, 52)
    light_green = (240, 253, 244)
    draw.rectangle([(4, 4), (width - 5, height - 5)], outline=brand_green, width=4)
    draw.rectangle([(8, 8), (width - 9, 68)], fill=brand_green)

    header_font = _load_font(26, bold=True)
    title_font = _load_font(28, bold=True)
    id_font = _load_font(26, bold=True)
    body_font = _load_font(19, bold=False)
    small_font = _load_font(16, bold=False)

    tag_text = "KABADIWALA CONNECT  •  STUDENT CORNER" if is_student_corner else "KABADIWALA CONNECT  •  E-WASTE TAG"
    draw.text((26, 22), tag_text, fill="white", font=header_font)

    # QR code on the left
    qr_path = generate_qr_png(item_id, output_dir=out_dir.parent / "qr")
    qr_img = Image.open(qr_path).convert("RGB").resize((260, 260), Image.Resampling.NEAREST)
    canvas.paste(qr_img, (28, 96))

    # Item details on the right
    x_text = 320
    draw.rectangle([(x_text - 12, 98), (width - 28, 152)], fill=light_green, outline=brand_green, width=2)
    draw.text((x_text, 110), item_id, fill=brand_green, font=id_font)

    display_name = item_name.strip()
    if len(display_name) > 28:
        line1, line2 = display_name[:28].rstrip(), display_name[28:56].strip()
        draw.text((x_text, 174), line1, fill="#111827", font=title_font)
        draw.text((x_text, 208), line2, fill="#111827", font=title_font)
        meta_y = 256
    else:
        draw.text((x_text, 182), display_name, fill="#111827", font=title_font)
        meta_y = 232

    if category:
        draw.text((x_text, meta_y), f"Category: {category}", fill="#374151", font=body_font)
        meta_y += 30
    handling = "Not e-waste (reuse)" if is_student_corner else (
        "Pickup" if size_class.lower() in ("heavy", "medium") else "Drop-off"
    )
    draw.text((x_text, meta_y), f"City: {city}  |  Handling: {handling}", fill="#374151", font=body_font)

    draw.text(
        (x_text, height - 54),
        "DEMO label • Tape securely before handover",
        fill="#6B7280",
        font=small_font,
    )

    canvas.save(out_path, format="PNG")
    return out_path


def decode_qr_from_image(image_path: str | Path) -> str | None:
    """Decode a QR code from an image path using OpenCV (with contrast/resize retries)."""
    path = Path(image_path)
    if not path.exists():
        return None

    try:
        # Read bytes via numpy so Windows Unicode file paths always work.
        raw = np.fromfile(str(path), dtype=np.uint8)
        img = cv2.imdecode(raw, cv2.IMREAD_COLOR)
    except Exception:
        return None

    if img is None or img.size == 0:
        return None

    detector = cv2.QRCodeDetector()
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # Try original color, grayscale, adaptive threshold, and scaled-up image.
    attempts = [img, gray]
    try:
        _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        attempts.append(thresh)
    except Exception:
        pass
    h, w = gray.shape[:2]
    if max(h, w) < 1200:
        attempts.append(cv2.resize(gray, None, fx=2.0, fy=2.0, interpolation=cv2.INTER_CUBIC))

    for frame in attempts:
        try:
            decoded, _, _ = detector.detectAndDecode(frame)
            if decoded and decoded.strip():
                return decoded.strip()
        except Exception:
            continue
    return None
