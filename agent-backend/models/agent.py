from sqlalchemy import Column, String, ForeignKey, text, Integer, TIMESTAMP, JSON, Boolean
from db.database import Base

class ConversationDB(Base):
    __tablename__ = "conversations"

    id = Column(String, primary_key=True, index=True)
    agent_id = Column(String, nullable=True, index=True)
    created_at = Column(TIMESTAMP(timezone=True), nullable=False, server_default=text("now()"))

class MessageDB(Base):
    __tablename__ = "messages"

    id = Column(String, primary_key=True, index=True)
    conversation_id = Column(String, ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False)
    role = Column(String, nullable=False)
    content = Column(String, nullable=False)
    token_count = Column(Integer, nullable=False, default=0)
    name = Column(String, nullable=True)
    function_calls = Column(JSON, nullable=True)
    is_error = Column(Boolean, nullable=True, default=False)
    created_at = Column(TIMESTAMP(timezone=True), nullable=False, server_default=text("now()"))

