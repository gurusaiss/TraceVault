from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


# ---------- Auth ----------
class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=4, max_length=255)
    full_name: str = Field(..., min_length=2, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)
    role: str = Field(default="engineer")


class LoginRequest(BaseModel):
    email: str
    password: str


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


# ---------- Documents ----------
class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    filename: str
    file_ext: str
    mime_type: str
    file_size_bytes: int
    sha256_hash: str
    document_type: str
    project_code: Optional[str] = None
    drawing_number: Optional[str] = None
    revision: Optional[str] = None
    page_count: int
    chunk_count: int
    table_count: int
    figure_count: int
    status: str
    processing_version: int
    ocr_used: bool
    ocr_pages_count: int
    avg_ocr_confidence: Optional[float] = None
    error_message: Optional[str] = None
    metadata_json: dict[str, Any] = Field(default_factory=dict)
    detected_tags_json: list[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class UploadItemResult(BaseModel):
    filename: str
    status: str  # queued | duplicate | rejected | error
    document_id: Optional[str] = None
    job_id: Optional[str] = None
    message: str


class BatchUploadResponse(BaseModel):
    accepted: int
    duplicates: int
    rejected: int
    results: list[UploadItemResult]


# ---------- Jobs ----------
class JobResponse(BaseModel):
    id: str
    document_id: str
    filename: Optional[str] = None
    status: str
    stage: str
    progress_pct: int
    pages_processed: int
    total_pages: int
    ocr_pages: int
    error_message: Optional[str] = None
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    duration_ms: Optional[int] = None
    log_json: list[dict[str, Any]] = Field(default_factory=list)
    created_at: datetime


# ---------- Search & RAG ----------
class SearchFilters(BaseModel):
    document_ids: Optional[list[str]] = None
    document_type: Optional[str] = None
    project_code: Optional[str] = None
    drawing_number: Optional[str] = None
    section: Optional[str] = None
    page_number: Optional[int] = None


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)
    top_k: int = Field(default=8, ge=1, le=30)
    mode: str = Field(default="hybrid")  # hybrid | keyword | semantic
    filters: Optional[SearchFilters] = None


class Citation(BaseModel):
    citation_id: int
    chunk_id: str
    document_id: str
    filename: str
    document_type: str
    page_number: int
    section_heading: Optional[str] = None
    subsection: Optional[str] = None
    slide_number: Optional[int] = None
    sheet_name: Optional[str] = None
    cell_range: Optional[str] = None
    table_id: Optional[str] = None
    figure_id: Optional[str] = None
    extraction_method: str
    ocr_confidence: Optional[float] = None
    snippet: str
    relevance_score: float
    retrieval_channels: list[str] = Field(default_factory=list)
    verified: bool = True


class StructuredAnswer(BaseModel):
    answer: str
    supporting_evidence: list[dict[str, Any]]
    citations: list[Citation]
    evidence_status: str
    limitations: list[str]
    conflicts_detected: list[str] = Field(default_factory=list)
    provider_mode: str
    retrieval_mode: str
    latency_ms: int
    query_tags_detected: list[str] = Field(default_factory=list)


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=4000)
    conversation_id: Optional[str] = None
    top_k: int = Field(default=8, ge=1, le=20)
    filters: Optional[SearchFilters] = None


class AskResponse(BaseModel):
    conversation_id: str
    message_id: str
    structured: StructuredAnswer


class ConversationResponse(BaseModel):
    id: str
    title: str
    filter_json: dict[str, Any]
    created_at: datetime
    updated_at: datetime
    message_count: int = 0
