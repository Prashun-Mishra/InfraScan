from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.rag_agent import answer_rag_query

router = APIRouter()


class ChatHistoryItem(BaseModel):
    role: str
    content: str


class ChatQueryRequest(BaseModel):
    query: str
    history: Optional[List[ChatHistoryItem]] = None


@router.post("")
def chat_with_infrascan(payload: ChatQueryRequest, db: Session = Depends(get_db)):
    """
    RAG + Live Database Agent endpoint.
    Retrieves relevant InfraScan documentation and live database records to answer user queries.
    """
    q = (payload.query or "").strip()
    if not q:
        raise HTTPException(status_code=400, detail="Query cannot be empty")
    hist = [{"role": h.role, "content": h.content} for h in (payload.history or [])]
    return answer_rag_query(db=db, query=q, history=hist)
