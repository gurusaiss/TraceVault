from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.core.database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=_uuid)
    email = Column(String(255), unique=True, nullable=False, index=True)
    full_name = Column(String(255), nullable=False)
    password_hash = Column(String(512), nullable=False)
    role = Column(String(32), nullable=False, default="engineer")  # admin | engineer | viewer
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    documents = relationship("Document", back_populates="uploader")
    conversations = relationship("Conversation", back_populates="user")


class Document(Base):
    __tablename__ = "documents"

    id = Column(String(36), primary_key=True, default=_uuid)
    filename = Column(String(512), nullable=False, index=True)
    storage_key = Column(String(512), nullable=False, unique=True)
    file_ext = Column(String(32), nullable=False, index=True)
    mime_type = Column(String(128), nullable=False)
    file_size_bytes = Column(Integer, nullable=False, default=0)
    sha256_hash = Column(String(64), nullable=False, unique=True, index=True)

    document_type = Column(String(64), nullable=False, default="technical_report", index=True)
    project_code = Column(String(128), nullable=True, index=True)
    drawing_number = Column(String(128), nullable=True, index=True)
    revision = Column(String(64), nullable=True)

    page_count = Column(Integer, nullable=False, default=0)
    chunk_count = Column(Integer, nullable=False, default=0)
    table_count = Column(Integer, nullable=False, default=0)
    figure_count = Column(Integer, nullable=False, default=0)

    status = Column(String(32), nullable=False, default="queued", index=True)  # queued | processing | indexed | failed
    processing_version = Column(Integer, nullable=False, default=1)
    ocr_used = Column(Boolean, nullable=False, default=False)
    ocr_pages_count = Column(Integer, nullable=False, default=0)
    avg_ocr_confidence = Column(Float, nullable=True)
    error_message = Column(Text, nullable=True)

    metadata_json = Column(JSON, nullable=False, default=dict)
    detected_tags_json = Column(JSON, nullable=False, default=list)

    uploaded_by = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    uploader = relationship("User", back_populates="documents")
    pages = relationship("DocumentPage", back_populates="document", cascade="all, delete-orphan")
    chunks = relationship("DocumentChunk", back_populates="document", cascade="all, delete-orphan")
    tables = relationship("DocumentTable", back_populates="document", cascade="all, delete-orphan")
    figures = relationship("DocumentFigure", back_populates="document", cascade="all, delete-orphan")
    jobs = relationship("ProcessingJob", back_populates="document", cascade="all, delete-orphan")


class DocumentPage(Base):
    __tablename__ = "document_pages"

    id = Column(String(36), primary_key=True, default=_uuid)
    document_id = Column(String(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    page_number = Column(Integer, nullable=False, index=True)
    label = Column(String(128), nullable=False, default="")  # e.g. "Page 3", "Slide 2", "Sheet: Pump Calc"
    section_heading = Column(String(512), nullable=True)
    text_content = Column(Text, nullable=False, default="")
    extraction_method = Column(String(64), nullable=False, default="pymupdf")
    ocr_confidence = Column(Float, nullable=True)
    is_scanned = Column(Boolean, nullable=False, default=False)
    width = Column(Float, nullable=True)
    height = Column(Float, nullable=True)
    sheet_name = Column(String(256), nullable=True)
    slide_number = Column(Integer, nullable=True)

    document = relationship("Document", back_populates="pages")

    __table_args__ = (Index("ix_doc_page_unique", "document_id", "page_number"),)


class DocumentChunk(Base):
    __tablename__ = "document_chunks"

    id = Column(String(36), primary_key=True, default=_uuid)
    document_id = Column(String(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    page_id = Column(String(36), ForeignKey("document_pages.id", ondelete="CASCADE"), nullable=True)
    chunk_index = Column(Integer, nullable=False)
    content = Column(Text, nullable=False)
    content_type = Column(String(32), nullable=False, default="text")  # text | table | sheet | slide | drawing

    page_number = Column(Integer, nullable=False, index=True)
    section_heading = Column(String(512), nullable=True)
    subsection = Column(String(512), nullable=True)
    slide_number = Column(Integer, nullable=True)
    sheet_name = Column(String(256), nullable=True)
    cell_range = Column(String(128), nullable=True)
    table_id = Column(String(64), nullable=True)
    figure_id = Column(String(64), nullable=True)

    extraction_method = Column(String(64), nullable=False, default="pymupdf")
    processing_version = Column(Integer, nullable=False, default=1)
    ocr_confidence = Column(Float, nullable=True)
    engineering_tags_json = Column(JSON, nullable=False, default=list)
    token_estimate = Column(Integer, nullable=False, default=0)
    embedding_blob = Column(LargeBinary, nullable=True)
    embedding_model = Column(String(128), nullable=True)

    document = relationship("Document", back_populates="chunks")


class DocumentTable(Base):
    __tablename__ = "document_tables"

    id = Column(String(36), primary_key=True, default=_uuid)
    document_id = Column(String(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    page_number = Column(Integer, nullable=False, index=True)
    table_ref = Column(String(64), nullable=False)  # e.g. T-001
    title = Column(String(512), nullable=True)
    sheet_name = Column(String(256), nullable=True)
    cell_range = Column(String(128), nullable=True)
    headers_json = Column(JSON, nullable=False, default=list)
    rows_json = Column(JSON, nullable=False, default=list)
    formulas_json = Column(JSON, nullable=False, default=list)
    markdown = Column(Text, nullable=False, default="")

    document = relationship("Document", back_populates="tables")


class DocumentFigure(Base):
    __tablename__ = "document_figures"

    id = Column(String(36), primary_key=True, default=_uuid)
    document_id = Column(String(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    page_number = Column(Integer, nullable=False, index=True)
    figure_ref = Column(String(64), nullable=False)  # e.g. FIG-001
    storage_key = Column(String(512), nullable=False)
    mime_type = Column(String(64), nullable=False, default="image/png")
    width = Column(Integer, nullable=True)
    height = Column(Integer, nullable=True)
    caption = Column(String(512), nullable=True)
    ocr_text = Column(Text, nullable=True)
    detected_tags_json = Column(JSON, nullable=False, default=list)

    document = relationship("Document", back_populates="figures")


class ProcessingJob(Base):
    __tablename__ = "processing_jobs"

    id = Column(String(36), primary_key=True, default=_uuid)
    document_id = Column(String(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    status = Column(String(32), nullable=False, default="queued", index=True)  # queued | processing | completed | failed
    stage = Column(String(64), nullable=False, default="queued")
    progress_pct = Column(Integer, nullable=False, default=0)
    pages_processed = Column(Integer, nullable=False, default=0)
    total_pages = Column(Integer, nullable=False, default=0)
    ocr_pages = Column(Integer, nullable=False, default=0)
    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    finished_at = Column(DateTime(timezone=True), nullable=True)
    duration_ms = Column(Integer, nullable=True)
    log_json = Column(JSON, nullable=False, default=list)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    document = relationship("Document", back_populates="jobs")


class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(String(36), primary_key=True, default=_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(255), nullable=False, default="New Engineering Query")
    filter_json = Column(JSON, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    user = relationship("User", back_populates="conversations")
    messages = relationship("Message", back_populates="conversation", cascade="all, delete-orphan", order_by="Message.created_at")


class Message(Base):
    __tablename__ = "messages"

    id = Column(String(36), primary_key=True, default=_uuid)
    conversation_id = Column(String(36), ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, index=True)
    role = Column(String(16), nullable=False)  # user | assistant
    content = Column(Text, nullable=False)
    evidence_status = Column(String(64), nullable=True)
    answer_json = Column(JSON, nullable=True)
    citations_json = Column(JSON, nullable=True)
    retrieval_meta_json = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    conversation = relationship("Conversation", back_populates="messages")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(String(36), primary_key=True, default=_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    action = Column(String(128), nullable=False, index=True)
    resource_type = Column(String(64), nullable=False, default="")
    resource_id = Column(String(64), nullable=False, default="")
    detail_json = Column(JSON, nullable=False, default=dict)
    ip_address = Column(String(64), nullable=False, default="")
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False, index=True)
