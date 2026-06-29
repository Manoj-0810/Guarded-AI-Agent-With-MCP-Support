import json
import logging
from uuid import uuid4
from typing import Dict, Any, List
from fastapi import APIRouter, Depends, HTTPException, Body, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from db.database import get_db
from models.agent import ConversationDB, MessageDB
from agent.core import AgentLoop
from api.ws import manager

logger = logging.getLogger(__name__)

from api.limiter import limiter

router = APIRouter(prefix="/api/chat", tags=["chat"])

@router.post("", response_model=Dict[str, Any])
@limiter.limit("10/minute")
async def create_chat_message(
    request: Request,
    conversation_id: str = Body(None),
    message: str = Body(...),
    agent_id: str = Body(None),
    db: AsyncSession = Depends(get_db)
):
    """
    Stores user message and returns the conversation ID.
    If conversation_id is None, a new conversation is initialized.
    """
    # 1. Initialize conversation if needed
    if not conversation_id or conversation_id.strip() in ("", "null", "undefined", "string"):
        conversation_id = str(uuid4())
        conv = ConversationDB(id=conversation_id, agent_id=agent_id)
        db.add(conv)
        await db.commit()

    # Verify conversation exists
    result = await db.execute(select(ConversationDB).where(ConversationDB.id == conversation_id))
    conv = result.scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # 2. Append User Message
    msg_id = str(uuid4())
    db_msg = MessageDB(
        id=msg_id,
        conversation_id=conversation_id,
        role="user",
        content=message,
        token_count=len(message) // 4
    )
    db.add(db_msg)
    await db.commit()

    return {"conversation_id": conversation_id, "message_id": msg_id}

@router.get("/{conversation_id}/stream")
@limiter.limit("10/minute")
async def chat_stream(conversation_id: str, request: Request, db: AsyncSession = Depends(get_db)):
    """
    Triggers the Agent state machine loop and streams progress events using SSE.
    """
    # Verify conversation
    result = await db.execute(select(ConversationDB).where(ConversationDB.id == conversation_id))
    conv = result.scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    agent_id = conv.agent_id

    # Fetch message history
    res = await db.execute(
        select(MessageDB)
        .where(MessageDB.conversation_id == conversation_id)
        .order_by(MessageDB.created_at.asc())
    )
    db_messages = res.scalars().all()
    
    # Format messages list for agent loop
    messages_list = []
    for m in db_messages:
        messages_list.append({
            "role": m.role,
            "content": m.content
        })

    # Retrieve app-state singletons
    policy_engine = request.app.state.policy_engine
    mcp_manager = request.app.state.mcp_manager
    tool_registry = request.app.state.tool_registry
    approval_service = request.app.state.approval_service
    budget_service = request.app.state.budget_service
    api_key = request.app.state.api_key

    # Construct AgentLoop
    agent = AgentLoop(
        api_key=api_key,
        policy_engine=policy_engine,
        mcp_manager=mcp_manager,
        tool_registry=tool_registry,
        session_factory=request.app.state.SessionLocal,
        approval_service=approval_service,
        budget_service=budget_service
    )

    async def event_generator():
        # Keep track of assistant message index to write back to database
        initial_msg_count = len(messages_list)
        
        async for event in agent.run(conversation_id, messages_list, manager.broadcast, disconnect_check=request.is_disconnected, agent_id=agent_id):
            # Stream event to client
            yield f"data: {json.dumps(event.to_dict())}\n\n"
            
            # If request is disconnected, break execution loop
            if await request.is_disconnected():
                logger.info(f"SSE client disconnected for {conversation_id}")
                break

        # Save any new assistant / tool messages back to the DB
        try:
            # Re-acquire DB session because generator is long-running and session might be closed/stale
            async with request.app.state.SessionLocal() as generator_db:
                for idx in range(initial_msg_count, len(messages_list)):
                    item = messages_list[idx]
                    db_msg = MessageDB(
                        id=str(uuid4()),
                        conversation_id=conversation_id,
                        role=item["role"],
                        content=item["content"],
                        token_count=len(item["content"]) // 4,
                        name=item.get("name"),
                        function_calls=item.get("function_calls"),
                        is_error=item.get("is_error", False)
                    )
                    generator_db.add(db_msg)
                await generator_db.commit()
                logger.info("Saved generated messages to PG database.")
        except Exception as e:
            logger.error(f"Error saving generator output to database: {e}")

    return StreamingResponse(event_generator(), media_type="text/event-stream")

@router.get("/{conversation_id}/messages", response_model=List[Dict[str, Any]])
@limiter.limit("100/minute")
async def get_conversation_messages(
    conversation_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    """
    Fetches all messages stored for a given conversation.
    """
    result = await db.execute(select(ConversationDB).where(ConversationDB.id == conversation_id))
    conv = result.scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    res = await db.execute(
        select(MessageDB)
        .where(MessageDB.conversation_id == conversation_id)
        .order_by(MessageDB.created_at.asc())
    )
    db_messages = res.scalars().all()

    return [
        {
            "role": m.role,
            "content": m.content,
            "name": m.name,
            "function_calls": m.function_calls,
            "is_error": m.is_error,
            "token_count": m.token_count,
            "created_at": m.created_at.isoformat() if m.created_at else None
        }
        for m in db_messages
    ]

