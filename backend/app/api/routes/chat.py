from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, log_audit
from app.models.models import Conversation, Message, User
from app.schemas.schemas import AskRequest, AskResponse, ConversationResponse
from app.services.rag.engine import answer_question

router = APIRouter(prefix="/chat", tags=["AI Assistant"])


@router.post("/ask", response_model=AskResponse)
def ask(
    payload: AskRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = None
    if payload.conversation_id:
        conv = (
            db.query(Conversation)
            .filter(Conversation.id == payload.conversation_id, Conversation.user_id == current_user.id)
            .first()
        )
        if not conv:
            raise HTTPException(status_code=404, detail="Conversation not found.")
    else:
        title = payload.question.strip()[:80]
        conv = Conversation(
            user_id=current_user.id,
            title=title or "Engineering Query",
            filter_json=payload.filters.model_dump(exclude_none=True) if payload.filters else {},
        )
        db.add(conv)
        db.flush()

    user_msg = Message(
        conversation_id=conv.id,
        role="user",
        content=payload.question.strip(),
    )
    db.add(user_msg)
    db.flush()

    prior = (
        db.query(Message)
        .filter(Message.conversation_id == conv.id, Message.id != user_msg.id)
        .order_by(Message.created_at.desc())
        .limit(6)
        .all()
    )
    history = [{"role": m.role, "content": m.content} for m in reversed(prior)]

    structured = answer_question(
        db=db,
        question=payload.question.strip(),
        top_k=payload.top_k,
        filters=payload.filters,
        history=history,
    )

    assistant_msg = Message(
        conversation_id=conv.id,
        role="assistant",
        content=structured.answer,
        evidence_status=structured.evidence_status,
        answer_json=structured.model_dump(),
        citations_json=[c.model_dump() for c in structured.citations],
        retrieval_meta_json={
            "provider_mode": structured.provider_mode,
            "retrieval_mode": structured.retrieval_mode,
            "latency_ms": structured.latency_ms,
            "query_tags_detected": structured.query_tags_detected,
        },
    )
    db.add(assistant_msg)
    conv.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(assistant_msg)

    log_audit(
        db,
        current_user.id,
        "chat.ask",
        "conversation",
        conv.id,
        {"evidence_status": structured.evidence_status, "citations": len(structured.citations), "latency_ms": structured.latency_ms},
        request.client.host if request.client else "",
    )

    return AskResponse(
        conversation_id=conv.id,
        message_id=assistant_msg.id,
        structured=structured,
    )


@router.get("/conversations", response_model=list[ConversationResponse])
def list_conversations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    convs = (
        db.query(Conversation)
        .filter(Conversation.user_id == current_user.id)
        .order_by(Conversation.updated_at.desc())
        .all()
    )
    return [
        ConversationResponse(
            id=c.id,
            title=c.title,
            filter_json=c.filter_json or {},
            created_at=c.created_at,
            updated_at=c.updated_at,
            message_count=len(c.messages),
        )
        for c in convs
    ]


@router.get("/conversations/{conversation_id}/messages")
def get_conversation_messages(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id, Conversation.user_id == current_user.id)
        .first()
    )
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return {
        "conversation": {
            "id": conv.id,
            "title": conv.title,
            "filter_json": conv.filter_json or {},
        },
        "messages": [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "evidence_status": m.evidence_status,
                "structured": m.answer_json,
                "citations": m.citations_json or [],
                "retrieval_meta": m.retrieval_meta_json or {},
                "created_at": m.created_at.isoformat(),
            }
            for m in conv.messages
        ],
    }


@router.delete("/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id, Conversation.user_id == current_user.id)
        .first()
    )
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    db.delete(conv)
    db.commit()
    return {"deleted": True, "conversation_id": conversation_id}
