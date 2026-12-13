from datetime import datetime, timezone

from fastapi import APIRouter

from app.api.routes.requests import submit_workflow_request
from app.api.schemas.chat import ChatMessageRequest, ChatMessageResponse


router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.post("/messages", response_model=ChatMessageResponse)
async def send_chat_message(payload: ChatMessageRequest) -> ChatMessageResponse:
    workflow = await submit_workflow_request(payload)
    citations = [
        citation
        for task in workflow.tasks if task.kind == "policy_search"
        for citation in task.result.get("citations", [])
    ]
    return ChatMessageResponse(
        **workflow.model_dump(),
        content=workflow.summary,
        created_at=datetime.now(timezone.utc),
        citations=citations,
    )
