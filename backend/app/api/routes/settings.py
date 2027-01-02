from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.config import get_settings
from app.core.security import get_current_user
from app.models.models import User
from app.services.rag.embeddings import active_embedding_info
from app.services.rag.generator import active_llm_info, test_llm_connection

router = APIRouter(prefix="/settings", tags=["Settings & Health"])


@router.get("/info")
def get_system_info(current_user: User = Depends(get_current_user)):
    settings = get_settings()
    emb_provider, emb_model = active_embedding_info()
    llm_provider, llm_model = active_llm_info()

    return {
        "app_name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.APP_ENV,
        "database_backend": "sqlite+fts5" if settings.is_sqlite else "postgresql",
        "ocr": {
            "enabled": settings.OCR_ENABLED,
            "tesseract_available": settings.tesseract_available,
            "dpi": settings.OCR_DPI,
            "scanned_page_char_threshold": settings.SCANNED_PAGE_CHAR_THRESHOLD,
        },
        "ai_providers": {
            "llm_provider": llm_provider,
            "llm_model": llm_model,
            "groq_keys_count": len(settings.groq_api_keys),
            "gemini_key_configured": bool(settings.GEMINI_API_KEY),
            "openai_key_configured": bool(settings.OPENAI_API_KEY),
            "ollama_base_url": settings.OLLAMA_BASE_URL,
            "embedding_provider": emb_provider,
            "embedding_model": emb_model,
        },
        "retrieval": {
            "top_k": settings.RETRIEVAL_TOP_K,
            "rrf_k": settings.RRF_K,
            "min_evidence_score": settings.MIN_EVIDENCE_SCORE,
            "chunk_size_chars": settings.CHUNK_SIZE_CHARS,
            "chunk_overlap_chars": settings.CHUNK_OVERLAP_CHARS,
        },
        "security": {
            "auth_mode": "JWT (HS256) + PBKDF2-HMAC-SHA256",
            "rbac_roles": ["admin", "engineer", "viewer"],
            "private_vault_storage": True,
            "public_document_urls": False,
            "max_upload_size_mb": settings.MAX_UPLOAD_SIZE_MB,
            "audit_logging": True,
            "privacy_notice": (
                "Local mode processes all documents 100% offline. "
                "Do not enable Gemini Free Tier for confidential customer documents because free-tier inputs may be used to improve provider models."
            ),
        },
    }


@router.post("/test-llm")
def test_llm(current_user: User = Depends(get_current_user)):
    """Ping the active LLM provider (and each Groq key individually) to diagnose connection/quota/model issues."""
    return test_llm_connection()
