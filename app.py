from __future__ import annotations

import base64
import io
import json
import os
import shutil
import uuid
import zipfile
from pathlib import Path
from typing import Any

import cv2
import httpx
import numpy as np
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from processor import (
    PageInspection,
    correct_page,
    images_to_pdf_bytes,
    inspect_page,
    load_pages_from_bytes,
    run_ocr,
)

BASE_DIR = Path(__file__).resolve().parent
TESSDATA_DIR = BASE_DIR / "tessdata"
LANGUAGES_FILE = BASE_DIR / "languages.json"
JOBS_DIR = BASE_DIR / "jobs"
STATIC_DIR = BASE_DIR / "static"

TESSDATA_DIR.mkdir(parents=True, exist_ok=True)
JOBS_DIR.mkdir(parents=True, exist_ok=True)
STATIC_DIR.mkdir(parents=True, exist_ok=True)

TESSDATA_FAST_BASE = "https://github.com/tesseract-ocr/tessdata_fast/raw/main"

app = FastAPI(title="DocScan Studio — Document Correction & Multi-Language OCR", version="1.0.0")


def _load_language_config() -> dict[str, Any]:
    if not LANGUAGES_FILE.exists():
        return {"languages": [], "available_catalog": []}
    return json.loads(LANGUAGES_FILE.read_text(encoding="utf-8"))


def _save_language_config(cfg: dict[str, Any]) -> None:
    LANGUAGES_FILE.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


def _is_lang_installed(code: str) -> bool:
    return (TESSDATA_DIR / f"{code}.traineddata").is_file()


def _bgr_to_data_url(image_bgr: np.ndarray, max_preview_width: int = 1200) -> str:
    h, w = image_bgr.shape[:2]
    preview = image_bgr
    if w > max_preview_width:
        scale = max_preview_width / w
        preview = cv2.resize(image_bgr, (max_preview_width, int(h * scale)), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".png", preview)
    if not ok:
        raise RuntimeError("Failed to encode preview image.")
    b64 = base64.b64encode(buf.tobytes()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def _process_job_pages(
    job_dir: Path,
    raw_pages: list[np.ndarray],
    inspections: list[PageInspection],
    auto_perspective: bool,
    auto_deskew: bool,
    manual_angle: float | None,
    enhance_mode: str,
    do_ocr: bool,
    languages: list[str],
) -> dict[str, Any]:
    corrected_pages: list[np.ndarray] = []
    pages_payload: list[dict[str, Any]] = []
    all_ocr_texts: list[str] = []

    valid_langs = [code for code in languages if _is_lang_installed(code)]
    if do_ocr and not valid_langs:
        raise HTTPException(
            status_code=400,
            detail="선택한 OCR 언어 데이터(.traineddata)가 설치되어 있지 않습니다. 언어 관리에서 설치해 주세요.",
        )

    for idx, (raw_bgr, insp) in enumerate(zip(raw_pages, inspections)):
        corrected_bgr, applied_angle = correct_page(
            raw_bgr,
            insp,
            auto_perspective=auto_perspective,
            auto_deskew=auto_deskew,
            manual_angle=manual_angle,
            enhance_mode=enhance_mode,
        )
        corrected_pages.append(corrected_bgr)
        cv2.imwrite(str(job_dir / f"corrected_{idx}.png"), corrected_bgr)

        ocr_res: dict[str, Any] | None = None
        if do_ocr:
            ocr_res = run_ocr(corrected_bgr, valid_langs, tessdata_dir=str(TESSDATA_DIR))
            all_ocr_texts.append(f"=== Page {idx + 1} ===\n{ocr_res['text']}".strip())

        pages_payload.append(
            {
                "page_index": idx,
                "inspection": insp.to_dict(),
                "applied_angle": applied_angle,
                "corrected_size": {"width": corrected_bgr.shape[1], "height": corrected_bgr.shape[0]},
                "before_preview": _bgr_to_data_url(raw_bgr),
                "after_preview": _bgr_to_data_url(corrected_bgr),
                "ocr": ocr_res,
            }
        )

    # Save assembled PDF & combined OCR text
    pdf_bytes = images_to_pdf_bytes(corrected_pages)
    (job_dir / "corrected.pdf").write_bytes(pdf_bytes)
    combined_text = "\n\n".join(all_ocr_texts)
    (job_dir / "ocr_result.txt").write_text(combined_text, encoding="utf-8")

    return {
        "page_count": len(pages_payload),
        "pages": pages_payload,
        "combined_text": combined_text,
    }


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/languages")
def get_languages() -> dict[str, Any]:
    cfg = _load_language_config()
    languages = []
    installed_codes = set()
    for item in cfg.get("languages", []):
        code = item["code"]
        installed = _is_lang_installed(code)
        installed_codes.add(code)
        languages.append({**item, "installed": installed})

    catalog = []
    for item in cfg.get("available_catalog", []):
        if item["code"] not in installed_codes:
            catalog.append({**item, "installed": _is_lang_installed(item["code"])})

    return {"languages": languages, "catalog": catalog}


@app.post("/api/languages/install")
async def install_language(
    code: str = Form(...),
    name: str = Form(""),
    native_name: str = Form(""),
) -> dict[str, Any]:
    clean_code = code.strip()
    if not clean_code or not all(c.isalnum() or c == "_" for c in clean_code):
        raise HTTPException(status_code=400, detail="유효하지 않은 언어 코드입니다.")

    target_path = TESSDATA_DIR / f"{clean_code}.traineddata"
    if not target_path.exists():
        url = f"{TESSDATA_FAST_BASE}/{clean_code}.traineddata"
        async with httpx.AsyncClient(follow_redirects=True, timeout=60.0) as client:
            resp = await client.get(url)
            if resp.status_code != 200 or len(resp.content) < 10_000:
                raise HTTPException(
                    status_code=404,
                    detail=f"'{clean_code}' 언어팩을 tessdata_fast에서 찾을 수 없습니다 (HTTP {resp.status_code}).",
                )
            target_path.write_bytes(resp.content)

    cfg = _load_language_config()
    existing_codes = {item["code"] for item in cfg.get("languages", [])}
    if clean_code not in existing_codes:
        # Check catalog for nice display names
        cat_match = next((c for c in cfg.get("available_catalog", []) if c["code"] == clean_code), None)
        display_name = name.strip() or (cat_match["name"] if cat_match else clean_code.upper())
        display_native = native_name.strip() or (cat_match["native_name"] if cat_match else display_name)
        cfg.setdefault("languages", []).append(
            {
                "code": clean_code,
                "name": display_name,
                "native_name": display_native,
                "enabled": True,
                "default_selected": False,
            }
        )
        _save_language_config(cfg)

    return {"status": "installed", "code": clean_code}


@app.post("/api/languages/upload")
async def upload_language(
    code: str = Form(...),
    name: str = Form(...),
    native_name: str = Form(""),
    file: UploadFile = File(...),
) -> dict[str, Any]:
    clean_code = code.strip()
    if not clean_code or not all(c.isalnum() or c == "_" for c in clean_code):
        raise HTTPException(status_code=400, detail="유효하지 않은 언어 코드입니다.")
    if not file.filename or not file.filename.lower().endswith(".traineddata"):
        raise HTTPException(status_code=400, detail=".traineddata 파일만 업로드할 수 있습니다.")

    content = await file.read()
    if len(content) < 10_000:
        raise HTTPException(status_code=400, detail="유효한 traineddata 파일이 아닙니다.")

    (TESSDATA_DIR / f"{clean_code}.traineddata").write_bytes(content)

    cfg = _load_language_config()
    existing_codes = {item["code"] for item in cfg.get("languages", [])}
    if clean_code not in existing_codes:
        cfg.setdefault("languages", []).append(
            {
                "code": clean_code,
                "name": name.strip() or clean_code.upper(),
                "native_name": native_name.strip() or name.strip() or clean_code.upper(),
                "enabled": True,
                "default_selected": False,
            }
        )
        _save_language_config(cfg)

    return {"status": "uploaded", "code": clean_code}


@app.post("/api/process")
async def process_document(
    file: UploadFile = File(...),
    auto_perspective: bool = Form(True),
    auto_deskew: bool = Form(True),
    manual_angle: str = Form(""),
    enhance_mode: str = Form("clean"),
    do_ocr: bool = Form(True),
    languages: str = Form("kor,eng"),
) -> dict[str, Any]:
    if not file.filename:
        raise HTTPException(status_code=400, detail="파일명이 없습니다.")

    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(status_code=400, detail="빈 파일입니다.")

    try:
        raw_pages = load_pages_from_bytes(file_bytes, file.filename)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"파일을 읽는 중 오류가 발생했습니다: {exc}") from exc

    if not raw_pages:
        raise HTTPException(status_code=400, detail="문서에서 페이지를 찾을 수 없습니다.")

    job_id = uuid.uuid4().hex[:12]
    job_dir = JOBS_DIR / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    # Save raw pages & inspections for fast reprocessing
    inspections: list[PageInspection] = []
    has_osd = _is_lang_installed("osd")
    for idx, bgr in enumerate(raw_pages):
        cv2.imwrite(str(job_dir / f"raw_{idx}.png"), bgr)
        insp = inspect_page(bgr, page_index=idx, tessdata_dir=str(TESSDATA_DIR), check_osd=has_osd)
        inspections.append(insp)

    meta = {
        "filename": file.filename,
        "page_count": len(raw_pages),
        "inspections": [i.to_dict() for i in inspections],
    }
    (job_dir / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    parsed_manual = float(manual_angle) if manual_angle.strip() else None
    lang_list = [l.strip() for l in languages.split(",") if l.strip()]

    result = _process_job_pages(
        job_dir=job_dir,
        raw_pages=raw_pages,
        inspections=inspections,
        auto_perspective=auto_perspective,
        auto_deskew=auto_deskew,
        manual_angle=parsed_manual,
        enhance_mode=enhance_mode,
        do_ocr=do_ocr,
        languages=lang_list,
    )

    return {
        "job_id": job_id,
        "filename": file.filename,
        **result,
    }


@app.post("/api/reprocess/{job_id}")
async def reprocess_document(
    job_id: str,
    auto_perspective: bool = Form(True),
    auto_deskew: bool = Form(True),
    manual_angle: str = Form(""),
    enhance_mode: str = Form("clean"),
    do_ocr: bool = Form(True),
    languages: str = Form("kor,eng"),
) -> dict[str, Any]:
    job_dir = JOBS_DIR / job_id
    meta_file = job_dir / "meta.json"
    if not meta_file.exists():
        raise HTTPException(status_code=404, detail="작업을 찾을 수 없습니다.")

    meta = json.loads(meta_file.read_text(encoding="utf-8"))
    raw_pages: list[np.ndarray] = []
    inspections: list[PageInspection] = []
    for idx, insp_dict in enumerate(meta["inspections"]):
        img = cv2.imread(str(job_dir / f"raw_{idx}.png"))
        if img is None:
            raise HTTPException(status_code=500, detail="원본 페이지 이미지를 불러올 수 없습니다.")
        raw_pages.append(img)
        inspections.append(PageInspection(**insp_dict))

    parsed_manual = float(manual_angle) if manual_angle.strip() else None
    lang_list = [l.strip() for l in languages.split(",") if l.strip()]

    result = _process_job_pages(
        job_dir=job_dir,
        raw_pages=raw_pages,
        inspections=inspections,
        auto_perspective=auto_perspective,
        auto_deskew=auto_deskew,
        manual_angle=parsed_manual,
        enhance_mode=enhance_mode,
        do_ocr=do_ocr,
        languages=lang_list,
    )

    return {
        "job_id": job_id,
        "filename": meta["filename"],
        **result,
    }


@app.get("/api/download/{job_id}/{fmt}")
def download_result(job_id: str, fmt: str, page: int = 0) -> Response:
    job_dir = JOBS_DIR / job_id
    if not job_dir.exists():
        raise HTTPException(status_code=404, detail="작업을 찾을 수 없습니다.")

    meta = json.loads((job_dir / "meta.json").read_text(encoding="utf-8"))
    stem = Path(meta["filename"]).stem

    if fmt == "pdf":
        pdf_path = job_dir / "corrected.pdf"
        if not pdf_path.exists():
            raise HTTPException(status_code=404, detail="PDF 파일이 없습니다.")
        return FileResponse(pdf_path, media_type="application/pdf", filename=f"{stem}_corrected.pdf")

    if fmt == "txt":
        txt_path = job_dir / "ocr_result.txt"
        if not txt_path.exists():
            raise HTTPException(status_code=404, detail="OCR 텍스트가 없습니다.")
        return FileResponse(txt_path, media_type="text/plain; charset=utf-8", filename=f"{stem}_ocr.txt")

    if fmt == "png":
        png_path = job_dir / f"corrected_{page}.png"
        if not png_path.exists():
            raise HTTPException(status_code=404, detail="해당 페이지 이미지가 없습니다.")
        return FileResponse(png_path, media_type="image/png", filename=f"{stem}_page{page + 1}_corrected.png")

    if fmt == "zip":
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            for idx in range(meta["page_count"]):
                p = job_dir / f"corrected_{idx}.png"
                if p.exists():
                    zf.write(p, arcname=f"{stem}_page{idx + 1}_corrected.png")
        return Response(
            content=buf.getvalue(),
            media_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="{stem}_corrected_pages.zip"'},
        )

    raise HTTPException(status_code=400, detail="지원하지 않는 다운로드 형식입니다.")


# Serve static web UI
app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")
