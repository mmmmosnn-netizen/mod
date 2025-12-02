import asyncio
import os
from telethon import TelegramClient
from telethon.errors import SessionPasswordNeededError, PhoneCodeInvalidError
from telethon.sessions import StringSession
from datetime import datetime
import database

class AccountManager:
    def __init__(self):
        self.active_accounts = {}
        self.clients = {}
        
    async def create_session(self, user_id, phone, api_id, api_hash, code=None, password=None):
        """إنشاء جلسة جديدة لحساب"""
        session_name = f"sessions/{user_id}_{phone}"
        client = TelegramClient(session_name, api_id, api_hash)
        
        try:
            await client.connect()
            
            if not await client.is_user_authorized():
                # إرسال كود التحقق
                await client.send_code_request(phone)
                
                if code:
                    await client.sign_in(phone, code)
                elif password:
                    await client.sign_in(password=password)
                else:
                    return {"status": "code_required", "phone": phone}
            
            # حفظ الحساب في قاعدة البيانات
            session = database.SessionLocal()
            user = session.query(database.User).filter_by(telegram_id=user_id).first()
            
            account = database.Account(
                phone=phone,
                session_name=session_name,
                api_id=api_id,
                api_hash=api_hash,
                user_id=user.id,
                status="online",
                last_used=datetime.utcnow()
            )
            
            session.add(account)
            session.commit()
            
            # تخزين العميل في الذاكرة
            self.clients[phone] = client
            self.active_accounts[phone] = {
                "client": client,
                "busy": False,
                "transferred": 0
            }
            
            return {"status": "success", "account": account}
            
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    async def get_available_accounts(self, count=1):
        """جلب حسابات متاحة للنقل"""
        session = database.SessionLocal()
        accounts = session.query(database.Account).filter_by(
            is_active=True,
            is_busy=False,
            status="online"
        ).limit(count).all()
        
        available = []
        for acc in accounts:
            if acc.phone in self.clients:
                available.append(self.clients[acc.phone])
            else:
                # إعادة الاتصال بالحساب
                client = await self.reconnect_account(acc)
                if client:
                    available.append(client)
        
        return available
    
    async def reconnect_account(self, account):
        """إعادة الاتصال بحساب"""
        try:
            client = TelegramClient(account.session_name, account.api_id, account.api_hash)
            await client.connect()
            self.clients[account.phone] = client
            return client
        except:
            return None
    
    async def disconnect_all(self):
        """قطع جميع الاتصالات"""
        for phone, client in self.clients.items():
            await client.disconnect()
        self.clients.clear()
        self.active_accounts.clear()