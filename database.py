from sqlalchemy import create_engine, Column, Integer, String, Boolean, DateTime, Text, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from datetime import datetime
import config

Base = declarative_base()
engine = create_engine(config.DATABASE_URL)
SessionLocal = sessionmaker(bind=engine)

class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True)
    telegram_id = Column(Integer, unique=True, nullable=False)
    username = Column(String(100))
    first_name = Column(String(100))
    is_admin = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    accounts = relationship("Account", back_populates="owner")
    transfers = relationship("Transfer", back_populates="user")

class Account(Base):
    __tablename__ = "accounts"
    
    id = Column(Integer, primary_key=True)
    phone = Column(String(20), nullable=False)
    session_name = Column(String(100), nullable=False)
    api_id = Column(Integer, nullable=False)
    api_hash = Column(String(100), nullable=False)
    is_active = Column(Boolean, default=True)
    is_busy = Column(Boolean, default=False)
    status = Column(String(50), default="offline")  # online, offline, banned
    last_used = Column(DateTime)
    user_id = Column(Integer, ForeignKey("users.id"))
    
    owner = relationship("User", back_populates="accounts")
    transfers = relationship("TransferAccount", back_populates="account")

class Transfer(Base):
    __tablename__ = "transfers"
    
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    source_link = Column(String(500))
    target_link = Column(String(500))
    status = Column(String(50), default="pending")  # pending, scraping, transferring, completed, failed
    total_members = Column(Integer, default=0)
    transferred = Column(Integer, default=0)
    success_rate = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime)
    
    user = relationship("User", back_populates="transfers")
    accounts = relationship("TransferAccount", back_populates="transfer")

class TransferAccount(Base):
    __tablename__ = "transfer_accounts"
    
    id = Column(Integer, primary_key=True)
    transfer_id = Column(Integer, ForeignKey("transfers.id"))
    account_id = Column(Integer, ForeignKey("accounts.id"))
    transferred = Column(Integer, default=0)
    status = Column(String(50), default="idle")  # idle, working, waiting, banned
    
    transfer = relationship("Transfer", back_populates="accounts")
    account = relationship("Account", back_populates="transfers")

# إنشاء الجداول
Base.metadata.create_all(bind=engine)