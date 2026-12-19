"""Invoice extraction service: upload a scan, get structured fields back."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse

from ocr import OcrUnavailable, bytes_to_text
from parse import parse_invoice

STATIC_DIR = Path(__file__).resolve().parent


def create_app() -> FastAPI:
    app = FastAPI(title="Invoice extractor", version="1.0.0")

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/health")
    def health() -> dict:
        try:
            import pytesseract  # noqa: F401

            ocr_ready = True
        except ImportError:
            ocr_ready = False
        return {"status": "ok", "ocr_ready": ocr_ready}

    @app.post("/extract")
    async def extract(
        file: UploadFile | None = File(default=None),
        text: str | None = Form(default=None),
        include_text: bool = Form(default=False),
    ) -> JSONResponse:
        raw_text = (text or "").strip()
        if file is not None and file.filename:
            try:
                raw_text = bytes_to_text(await file.read())
            except OcrUnavailable as exc:
                raise HTTPException(status_code=503, detail=str(exc)) from exc
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
        if not raw_text:
            raise HTTPException(status_code=400, detail="send an image file or some text")

        invoice = parse_invoice(raw_text)
        payload = {"invoice": invoice.to_dict()}
        if include_text:
            payload["raw_text"] = raw_text
        return JSONResponse(payload)

    return app


app = create_app()
