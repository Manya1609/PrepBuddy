import base64
import io
import logging

from fastapi import APIRouter, Depends, UploadFile, File, Form, status, BackgroundTasks, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.session import get_db
from app.models.user import User
from app.models.document import Document
from app.core.security import get_current_user
from app.services import rag

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/documents", tags=["documents"])

_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tiff"}


def _extract_text(file_bytes: bytes, filename: str) -> str:
    """
    Extract plain text from uploaded file bytes.
    Supports: .pdf, .txt, and common image formats (via LLM vision OCR).
    """
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

    if ext == ".pdf":
        try:
            from pypdf import PdfReader  # noqa: PLC0415
            reader = PdfReader(io.BytesIO(file_bytes))
            pages = [page.extract_text() or "" for page in reader.pages]
            return "\n\n".join(pages)
        except Exception as exc:
            logger.warning("PDF text extraction failed for '%s': %s", filename, exc)
            return ""

    if ext in _IMAGE_EXTS:
        return _ocr_image(file_bytes, ext)

    # Default: plain text
    return file_bytes.decode("utf-8", errors="ignore")


def _ocr_image(file_bytes: bytes, ext: str) -> str:
    """
    Use GPT-4.1 vision (via APIM) to extract all text and content from an image.
    Falls back to empty string on failure.
    """
    try:
        import httpx  # noqa: PLC0415
        from app.core.config import get_settings  # noqa: PLC0415

        settings = get_settings()
        mime = {
            ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
            ".png": "image/png", ".webp": "image/webp",
            ".gif": "image/gif", ".bmp": "image/bmp", ".tiff": "image/tiff",
        }.get(ext, "image/png")

        b64 = base64.b64encode(file_bytes).decode()

        payload = {
            "model": "gpt-4.1",
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": (
                                "Extract ALL text visible in this image exactly as it appears. "
                                "Also describe any diagrams, charts, or visual elements that contain information. "
                                "Return only the extracted content — no commentary."
                            ),
                        },
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:{mime};base64,{b64}"},
                        },
                    ],
                }
            ],
            "max_tokens": 2048,
        }

        resp = httpx.post(
            f"{settings.APIM_BASE_URL}/openai/deployments/gpt-4.1/chat/completions?api-version=2024-12-01-preview",
            json=payload,
            headers={
                "Ocp-Apim-Subscription-Key": settings.APIM_SUBSCRIPTION_KEY,
                "Content-Type": "application/json",
            },
            timeout=60.0,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]

    except Exception as exc:
        logger.warning("Image OCR failed: %s", exc)
        return ""


def _run_ingest(doc_id: str, user_id: str, doc_type: str, filename: str, raw_text: str):
    """Blocking ingest — runs in a background thread via BackgroundTasks."""
    try:
        n = rag.ingest_document(
            doc_id=doc_id,
            user_id=user_id,
            doc_type=doc_type,
            filename=filename,
            raw_text=raw_text,
        )
        logger.info("Background ingest complete: doc_id=%s chunks=%d", doc_id, n)
    except Exception:
        logger.exception("Background ingest failed for doc_id=%s", doc_id)


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_document(
    background_tasks: BackgroundTasks,
    doc_type: str = Form(...),           # resume / jd / notes / feedback
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    file_bytes = await file.read()
    raw_text = _extract_text(file_bytes, file.filename or "")

    doc = Document(
        user_id=current_user.id,
        doc_type=doc_type,
        filename=file.filename,
        raw_text=raw_text,
    )
    db.add(doc)
    await db.commit()
    await db.refresh(doc)

    # Kick off chunking + embedding in the background so the HTTP response
    # returns immediately.  The ingest runs in a thread pool worker.
    background_tasks.add_task(
        _run_ingest,
        doc_id=str(doc.id),
        user_id=str(current_user.id),
        doc_type=doc_type,
        filename=file.filename,
        raw_text=raw_text,
    )

    return {"id": doc.id, "filename": doc.filename, "doc_type": doc.doc_type}


@router.get("")
async def get_documents(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Document.id, Document.filename, Document.doc_type, Document.created_at)
        .where(Document.user_id == current_user.id)
        .order_by(Document.created_at.desc())
    )
    rows = result.all()
    return [
        {"id": r.id, "filename": r.filename, "doc_type": r.doc_type, "created_at": r.created_at}
        for r in rows
    ]


@router.delete("/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    doc_id: int,   # Document.id is an autoincrement integer
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete document from Postgres and remove its vectors from Qdrant."""
    result = await db.execute(
        select(Document).where(
            Document.id == doc_id,
            Document.user_id == current_user.id,
        )
    )
    doc = result.scalar_one_or_none()
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found")

    rag.delete_document(str(doc_id))
    await db.delete(doc)
    await db.commit()
