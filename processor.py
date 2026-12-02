from __future__ import annotations

import io
import math
import os
import shutil
import sys
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any

import cv2
import fitz  # PyMuPDF
import numpy as np
import pytesseract
from PIL import Image, ImageOps


def _configure_tesseract_binary() -> None:
    """Find the Tesseract executable even when it is not on PATH.

    Windows installers (UB Mannheim) put it in Program Files without always
    updating PATH, and macOS apps launched outside a login shell may miss the
    Homebrew bin directory. TESSERACT_CMD overrides everything.
    """
    override = os.environ.get("TESSERACT_CMD")
    if override:
        pytesseract.pytesseract.tesseract_cmd = override
        return
    if shutil.which("tesseract"):
        return
    if sys.platform.startswith("win"):
        candidates = [
            Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Tesseract-OCR" / "tesseract.exe",
            Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Tesseract-OCR" / "tesseract.exe",
            Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Tesseract-OCR" / "tesseract.exe",
        ]
    else:
        candidates = [Path("/opt/homebrew/bin/tesseract"), Path("/usr/local/bin/tesseract"), Path("/usr/bin/tesseract")]
    for candidate in candidates:
        if candidate.is_file():
            pytesseract.pytesseract.tesseract_cmd = str(candidate)
            return


_configure_tesseract_binary()


def _tessdata_config(config: str, tessdata_dir: str | None) -> str:
    """Point Tesseract at our bundled language data.

    On Windows, pytesseract splits the config string non-POSIX style, so a
    quoted --tessdata-dir breaks on paths with spaces; use TESSDATA_PREFIX there.
    """
    if not tessdata_dir or not os.path.isdir(tessdata_dir):
        return config
    if sys.platform.startswith("win"):
        os.environ["TESSDATA_PREFIX"] = tessdata_dir
        return config
    return config + f' --tessdata-dir "{tessdata_dir}"'


SUPPORTED_IMAGE_EXTS = {".jpg", ".jpeg", ".png"}
SUPPORTED_PDF_EXTS = {".pdf"}


@dataclass
class PageInspection:
    page_index: int
    width: int
    height: int
    skew_angle: float
    perspective_detected: bool
    perspective_corners: list[list[float]] | None
    orientation_angle: int
    brightness: float
    sharpness: float
    issues: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def load_pages_from_bytes(file_bytes: bytes, filename: str, pdf_dpi: int = 220) -> list[np.ndarray]:
    """Load PDF, JPEG, JPG, or PNG bytes into a list of BGR numpy arrays."""
    ext = Path(filename).suffix.lower()
    if ext in SUPPORTED_IMAGE_EXTS:
        pil_img = Image.open(io.BytesIO(file_bytes))
        pil_img = ImageOps.exif_transpose(pil_img)
        if pil_img.mode in ("RGBA", "LA") or (pil_img.mode == "P" and "transparency" in pil_img.info):
            bg = Image.new("RGB", pil_img.size, (255, 255, 255))
            rgba = pil_img.convert("RGBA")
            bg.paste(rgba, mask=rgba.split()[3])
            pil_img = bg
        else:
            pil_img = pil_img.convert("RGB")
        rgb = np.array(pil_img)
        return [cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)]

    if ext in SUPPORTED_PDF_EXTS:
        doc = fitz.open(stream=file_bytes, filetype="pdf")
        pages: list[np.ndarray] = []
        zoom = pdf_dpi / 72.0
        matrix = fitz.Matrix(zoom, zoom)
        for page in doc:
            pix = page.get_pixmap(matrix=matrix, alpha=False)
            img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
            if pix.n == 3:
                bgr = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
            elif pix.n == 1:
                bgr = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
            else:
                bgr = cv2.cvtColor(img[:, :, :3], cv2.COLOR_RGB2BGR)
            pages.append(bgr)
        doc.close()
        return pages

    raise ValueError(f"Unsupported file type: {ext}. Allowed: PDF, JPG, JPEG, PNG.")


def _order_points(pts: np.ndarray) -> np.ndarray:
    """Order 4 points as top-left, top-right, bottom-right, bottom-left."""
    rect = np.zeros((4, 2), dtype="float32")
    s = pts.sum(axis=1)
    rect[0] = pts[np.argmin(s)]
    rect[2] = pts[np.argmax(s)]
    diff = np.diff(pts, axis=1)
    rect[1] = pts[np.argmin(diff)]
    rect[3] = pts[np.argmax(diff)]
    return rect


def detect_document_quad(image_bgr: np.ndarray) -> np.ndarray | None:
    """Detect a 4-corner document boundary if perspective distortion is present."""
    h, w = image_bgr.shape[:2]
    target_h = 600.0
    scale = target_h / h if h > target_h else 1.0
    small = cv2.resize(image_bgr, (int(w * scale), int(h * scale)))

    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)

    # Morphological close to suppress text inside document and emphasize outer page border
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (9, 9))
    closed = cv2.morphologyEx(blurred, cv2.MORPH_CLOSE, kernel)

    edges = cv2.Canny(closed, 40, 140)
    edges = cv2.dilate(edges, np.ones((3, 3), np.uint8), iterations=1)

    contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None

    img_area = small.shape[0] * small.shape[1]
    contours = sorted(contours, key=cv2.contourArea, reverse=True)[:5]

    for cnt in contours:
        area = cv2.contourArea(cnt)
        if area < img_area * 0.20 or area > img_area * 0.98:
            continue
        peri = cv2.arcLength(cnt, True)
        approx = cv2.approxPolyDP(cnt, 0.02 * peri, True)
        if len(approx) == 4 and cv2.isContourConvex(approx):
            pts = approx.reshape(4, 2).astype("float32") / scale
            ordered = _order_points(pts)
            # Check if it's already nearly axis-aligned full frame; only flag perspective if tilted/trapezoidal
            tl, tr, br, bl = ordered
            top_w = np.linalg.norm(tr - tl)
            bot_w = np.linalg.norm(br - bl)
            left_h = np.linalg.norm(bl - tl)
            right_h = np.linalg.norm(br - tr)
            if min(top_w, bot_w) < w * 0.25 or min(left_h, right_h) < h * 0.25:
                continue
            width_diff = abs(top_w - bot_w) / max(top_w, bot_w)
            height_diff = abs(left_h - right_h) / max(left_h, right_h)
            inset_ratio = 1.0 - (area / img_area)
            if width_diff > 0.03 or height_diff > 0.03 or inset_ratio > 0.08:
                return ordered
    return None


def _projection_skew_score(binary_inv: np.ndarray, angle: float) -> float:
    h, w = binary_inv.shape
    center = (w / 2.0, h / 2.0)
    mat = cv2.getRotationMatrix2D(center, angle, 1.0)
    rotated = cv2.warpAffine(
        binary_inv, mat, (w, h), flags=cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT, borderValue=0
    )
    hist = np.sum(rotated, axis=1, dtype=np.float64)
    return float(np.sum((hist[1:] - hist[:-1]) ** 2))


def detect_skew_angle(image_bgr: np.ndarray) -> float:
    """Detect horizontal skew angle in degrees (-20 to +20). Positive means counter-clockwise tilt."""
    h, w = image_bgr.shape[:2]
    max_dim = 900
    scale = max_dim / max(h, w) if max(h, w) > max_dim else 1.0
    small = cv2.resize(image_bgr, (int(w * scale), int(h * scale)))

    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    # Use adaptive threshold so uneven lighting doesn't break skew detection
    binary_inv = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 25, 15
    )

    # Coarse search -15 to +15 step 1.0
    best_angle = 0.0
    best_score = -1.0
    for angle in np.arange(-15.0, 15.5, 1.0):
        score = _projection_skew_score(binary_inv, float(angle))
        if score > best_score:
            best_score = score
            best_angle = float(angle)

    # Fine search around best_angle +/- 1.2 step 0.2
    for angle in np.arange(best_angle - 1.2, best_angle + 1.25, 0.2):
        score = _projection_skew_score(binary_inv, float(angle))
        if score > best_score:
            best_score = score
            best_angle = float(angle)

    # Very fine search +/- 0.3 step 0.05
    for angle in np.arange(best_angle - 0.3, best_angle + 0.31, 0.05):
        score = _projection_skew_score(binary_inv, float(angle))
        if score > best_score:
            best_score = score
            best_angle = float(angle)

    return round(float(best_angle), 2)


def detect_orientation(image_bgr: np.ndarray, tessdata_dir: str | None = None) -> int:
    """Detect 0/90/180/270 orientation via Tesseract OSD if available."""
    try:
        config = _tessdata_config("--psm 0", tessdata_dir)
        rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
        osd = pytesseract.image_to_osd(rgb, config=config, output_type=pytesseract.Output.DICT)
        rotate = int(osd.get("rotate", 0))
        if rotate in (90, 180, 270):
            return rotate
    except Exception:
        pass
    return 0


def inspect_page(
    image_bgr: np.ndarray, page_index: int = 0, tessdata_dir: str | None = None, check_osd: bool = False
) -> PageInspection:
    """Inspect a document page for skew, perspective distortion, orientation, and image quality."""
    h, w = image_bgr.shape[:2]
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    brightness = round(float(np.mean(gray)), 1)
    sharpness = round(float(cv2.Laplacian(gray, cv2.CV_64F).var()), 1)

    orientation_angle = detect_orientation(image_bgr, tessdata_dir) if check_osd else 0
    quad = detect_document_quad(image_bgr)
    perspective_detected = quad is not None
    corners = quad.tolist() if quad is not None else None

    # Measure skew on perspective-warped preview if quad detected, else on original
    skew_target = apply_perspective_transform(image_bgr, quad) if quad is not None else image_bgr
    skew_angle = detect_skew_angle(skew_target)

    issues: list[str] = []
    if orientation_angle != 0:
        issues.append(f"페이지 방향 회전 감지 ({orientation_angle}°)")
    if perspective_detected:
        issues.append("사다리꼴/원근 왜곡 감지됨")
    if abs(skew_angle) >= 0.4:
        issues.append(f"수평 기울기 감지 ({skew_angle:+.2f}°)")
    if brightness < 110:
        issues.append("어두운 배경/조명 부족 감지")
    if sharpness < 60:
        issues.append("흐림(저선명도) 감지")
    if not issues:
        issues.append("양호 (큰 왜곡 없음)")

    return PageInspection(
        page_index=page_index,
        width=w,
        height=h,
        skew_angle=skew_angle,
        perspective_detected=perspective_detected,
        perspective_corners=corners,
        orientation_angle=orientation_angle,
        brightness=brightness,
        sharpness=sharpness,
        issues=issues,
    )


def apply_perspective_transform(image_bgr: np.ndarray, corners: np.ndarray) -> np.ndarray:
    """Warp a 4-point quadrilateral to a flat rectangle."""
    rect = _order_points(np.array(corners, dtype="float32"))
    tl, tr, br, bl = rect

    width_a = np.linalg.norm(br - bl)
    width_b = np.linalg.norm(tr - tl)
    max_w = max(int(round(width_a)), int(round(width_b)))

    height_a = np.linalg.norm(tr - br)
    height_b = np.linalg.norm(tl - bl)
    max_h = max(int(round(height_a)), int(round(height_b)))

    if max_w < 50 or max_h < 50:
        return image_bgr

    dst = np.array(
        [[0, 0], [max_w - 1, 0], [max_w - 1, max_h - 1], [0, max_h - 1]],
        dtype="float32",
    )
    mat = cv2.getPerspectiveTransform(rect, dst)
    return cv2.warpPerspective(image_bgr, mat, (max_w, max_h), flags=cv2.INTER_CUBIC)


def rotate_image_bound(image_bgr: np.ndarray, angle_deg: float) -> np.ndarray:
    """Rotate image by angle_deg (positive = counter-clockwise in OpenCV getRotationMatrix2D) with clean border."""
    if abs(angle_deg) < 0.05:
        return image_bgr

    h, w = image_bgr.shape[:2]
    cx, cy = w / 2.0, h / 2.0
    mat = cv2.getRotationMatrix2D((cx, cy), angle_deg, 1.0)
    cos = abs(mat[0, 0])
    sin = abs(mat[0, 1])

    new_w = int(math.ceil((h * sin) + (w * cos)))
    new_h = int(math.ceil((h * cos) + (w * sin)))

    mat[0, 2] += (new_w / 2.0) - cx
    mat[1, 2] += (new_h / 2.0) - cy

    # Estimate border color from image edges (median of border pixels) to avoid black triangles
    top = image_bgr[0, :, :]
    bottom = image_bgr[-1, :, :]
    left = image_bgr[:, 0, :]
    right = image_bgr[:, -1, :]
    border_pixels = np.vstack([top, bottom, left, right])
    bg_color = tuple(int(v) for v in np.median(border_pixels, axis=0))

    return cv2.warpAffine(
        image_bgr,
        mat,
        (new_w, new_h),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=bg_color,
    )


def enhance_document(image_bgr: np.ndarray, mode: str = "clean") -> np.ndarray:
    """Apply document readability enhancement."""
    if mode == "none":
        return image_bgr

    if mode == "grayscale":
        gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        enhanced = clahe.apply(gray)
        return cv2.cvtColor(enhanced, cv2.COLOR_GRAY2BGR)

    if mode == "bw":
        gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
        blur = cv2.GaussianBlur(gray, (3, 3), 0)
        bw = cv2.adaptiveThreshold(
            blur, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 25, 11
        )
        return cv2.cvtColor(bw, cv2.COLOR_GRAY2BGR)

    # Default "clean": shadow normalization + gentle contrast & sharpening in LAB space
    lab = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2LAB)
    l_chan, a_chan, b_chan = cv2.split(lab)

    # Estimate background illumination using morphological closing on L channel
    bg = cv2.dilate(l_chan, np.ones((15, 15), np.uint8))
    bg = cv2.medianBlur(bg, 21)
    # Normalize L channel against uneven lighting while preserving white paper
    norm_l = np.clip((l_chan.astype(np.float32) / np.maximum(bg.astype(np.float32), 1.0)) * 255.0, 0, 255).astype(
        np.uint8
    )

    clahe = cv2.createCLAHE(clipLimit=1.8, tileGridSize=(8, 8))
    norm_l = clahe.apply(norm_l)
    merged = cv2.merge([norm_l, a_chan, b_chan])
    result = cv2.cvtColor(merged, cv2.COLOR_LAB2BGR)

    # Subtle unsharp mask for crisp text
    gaussian = cv2.GaussianBlur(result, (0, 0), 1.2)
    sharpened = cv2.addWeighted(result, 1.25, gaussian, -0.25, 0)
    return sharpened


def correct_page(
    image_bgr: np.ndarray,
    inspection: PageInspection,
    auto_perspective: bool = True,
    auto_deskew: bool = True,
    manual_angle: float | None = None,
    enhance_mode: str = "clean",
) -> tuple[np.ndarray, float]:
    """Apply orientation, perspective, deskew, and enhancement corrections. Returns (corrected_bgr, applied_angle)."""
    out = image_bgr.copy()

    # 1. Orientation (90/180/270)
    if inspection.orientation_angle == 90:
        out = cv2.rotate(out, cv2.ROTATE_90_CLOCKWISE)
    elif inspection.orientation_angle == 180:
        out = cv2.rotate(out, cv2.ROTATE_180)
    elif inspection.orientation_angle == 270:
        out = cv2.rotate(out, cv2.ROTATE_90_COUNTERCLOCKWISE)

    # 2. Perspective correction
    if auto_perspective and inspection.perspective_detected and inspection.perspective_corners:
        out = apply_perspective_transform(out, np.array(inspection.perspective_corners, dtype="float32"))

    # 3. Deskew
    applied_angle = 0.0
    if manual_angle is not None and abs(manual_angle) >= 0.05:
        applied_angle = float(manual_angle)
    elif auto_deskew and abs(inspection.skew_angle) >= 0.3:
        applied_angle = float(inspection.skew_angle)

    if abs(applied_angle) >= 0.05:
        out = rotate_image_bound(out, applied_angle)

    # 4. Enhancement
    out = enhance_document(out, mode=enhance_mode)
    return out, round(applied_angle, 2)


def run_ocr(
    image_bgr: np.ndarray,
    languages: list[str],
    tessdata_dir: str | None = None,
) -> dict[str, Any]:
    """Run Tesseract OCR on a corrected image and return text + confidence stats."""
    if not languages:
        languages = ["eng"]
    lang_str = "+".join(languages)

    config = _tessdata_config("--oem 3 --psm 3", tessdata_dir)

    rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
    text = pytesseract.image_to_string(rgb, lang=lang_str, config=config).strip()

    data = pytesseract.image_to_data(rgb, lang=lang_str, config=config, output_type=pytesseract.Output.DICT)
    confs = [int(c) for c, t in zip(data.get("conf", []), data.get("text", [])) if str(c).lstrip("-").isdigit() and int(c) >= 0 and t.strip()]
    avg_conf = round(sum(confs) / len(confs), 1) if confs else 0.0

    return {
        "text": text,
        "confidence": avg_conf,
        "word_count": len(confs),
        "languages_used": languages,
    }


def images_to_pdf_bytes(images_bgr: list[np.ndarray]) -> bytes:
    """Assemble corrected BGR images into a multi-page PDF."""
    doc = fitz.open()
    for bgr in images_bgr:
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        pil_img = Image.fromarray(rgb)
        buf = io.BytesIO()
        pil_img.save(buf, format="PNG")
        img_bytes = buf.getvalue()

        h, w = bgr.shape[:2]
        page = doc.new_page(width=w, height=h)
        page.insert_image(fitz.Rect(0, 0, w, h), stream=img_bytes)

    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes
