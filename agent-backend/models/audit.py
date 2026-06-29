from sqlalchemy import Column, String, JSON, DateTime, text, TIMESTAMP
from db.database import Base

class AuditEntryDB(Base):
    __tablename__ = "audit_entries"

    id = Column(String, primary_key=True, index=True)
    decision = Column(JSON, nullable=False)
    previous_hash = Column(String, nullable=False)
    entry_hash = Column(String, nullable=False, unique=True)
    created_at = Column(TIMESTAMP(timezone=True), nullable=False, server_default=text("now()"))
