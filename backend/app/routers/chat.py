from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.chat import ChatMessageCreate, ChatMessageResponse, ChatReply
from app.services import chat_service

router = APIRouter(prefix="/chat", tags=["chat"])


@router.get("/history", response_model=list[ChatMessageResponse])
def get_history(limit: int = 20, db: Session = Depends(get_db)):
    msgs = chat_service.get_history(db, limit=limit)
    return [ChatMessageResponse.model_validate(m) for m in msgs]


@router.post("/message", response_model=ChatReply)
def send_message(body: ChatMessageCreate, db: Session = Depends(get_db)):
    if not body.content.strip():
        raise HTTPException(status_code=422, detail="Message content cannot be empty")
    # Get the user message that was just persisted (it's the last one before the reply)
    from app.models.chat import ChatMessage
    assistant_reply = chat_service.send_message(db, body.content.strip())
    user_msg = (
        db.query(ChatMessage)
        .filter(ChatMessage.role == "user")
        .order_by(ChatMessage.created_at.desc())
        .offset(1)
        .first()
    ) or (
        db.query(ChatMessage)
        .filter(ChatMessage.role == "user")
        .order_by(ChatMessage.created_at.desc())
        .first()
    )
    return ChatReply(
        user_message=ChatMessageResponse.model_validate(user_msg),
        assistant_reply=ChatMessageResponse.model_validate(assistant_reply),
    )


@router.delete("/clear", response_model=dict)
def clear_history(db: Session = Depends(get_db)):
    count = chat_service.clear_history(db)
    return {"cleared": count}
