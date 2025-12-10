from sqlalchemy import Column, String, JSON
from Database.postgres_db import Base
from sqlalchemy.dialects.postgresql import JSONB
 
class Configuration(Base):
    __tablename__ = "configurations"
    id = Column(String, primary_key=True, index=True)   
    config_data = Column(JSON, nullable=False, default=dict)  
 
class Document(Base):
    __tablename__ = "documents"
    id = Column(String, primary_key=True, index=True)   
    data = Column(JSON, nullable=False, default=dict) 