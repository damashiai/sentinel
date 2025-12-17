from sqlalchemy import Column, Integer, String, Text, JSON
from database import Base

class ModerationTask(Base):
    __tablename__ = "moderation_tasks"

    id = Column(Integer, primary_key=True, index=True)
    text_content = Column(Text, nullable=False)
    status = Column(String(50), default="PENDING")  # PENDING, COMPLETED, FAILED
    
    # We store the Gemini result as a JSON object
    ai_response = Column(JSON, nullable=True)