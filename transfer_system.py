import asyncio
import re
from telethon.tl.functions.channels import GetFullChannelRequest, InviteToChannelRequest
from telethon.tl.functions.messages import GetHistoryRequest
from telethon.tl.types import InputPeerChannel
from telethon import errors
import database

class SmartTransferSystem:
    def __init__(self, account_manager):
        self.account_manager = account_manager
        self.transfer_tasks = {}
        self.is_running = {}
        
    async def start_transfer(self, transfer_id, source_link, target_link, user_id):
        """بدء عملية نقل ذكية"""
        self.is_running[transfer_id] = True
        
        # تحديث حالة النقل
        session = database.SessionLocal()
        transfer = session.query(database.Transfer).filter_by(id=transfer_id).first()
        transfer.status = "scraping"
        session.commit()
        
        try:
            # سحب الأعضاء من المصدر
            members = await self.scrape_members(source_link, transfer_id)
            
            if not members:
                transfer.status = "failed"
                session.commit()
                return {"status": "error", "message": "لا يوجد أعضاء"}
            
            transfer.total_members = len(members)
            transfer.status = "transferring"
            session.commit()
            
            # توزيع الأعضاء على الحسابات المتاحة
            await self.distribute_transfer(transfer_id, target_link, members)
            
            transfer.status = "completed"
            transfer.completed_at = datetime.utcnow()
            session.commit()
            
            return {"status": "success", "transferred": transfer.transferred}
            
        except Exception as e:
            transfer.status = "failed"
            session.commit()
            return {"status": "error", "message": str(e)}
    
    async def scrape_members(self, group_link, transfer_id):
        """سحب الأعضاء من مجموعة"""
        session = database.SessionLocal()
        accounts = await self.account_manager.get_available_accounts(1)
        
        if not accounts:
            return []
        
        client = accounts[0]
        
        try:
            # الحصول على معلومات المجموعة
            entity = await client.get_entity(group_link)
            full_chat = await client(GetFullChannelRequest(entity))
            
            # سحب الأعضاء
            members = []
            offset = 0
            limit = 200
            
            while self.is_running.get(transfer_id, False):
                participants = await client.get_participants(entity, limit=limit, offset=offset)
                
                if not participants:
                    break
                
                for user in participants:
                    if user.username:
                        members.append(user.username)
                
                offset += len(participants)
                
                # تحديث عدد الأعضاء المسحوبين
                transfer = session.query(database.Transfer).filter_by(id=transfer_id).first()
                if transfer:
                    transfer.total_members = len(members)
                    session.commit()
                
                await asyncio.sleep(1)
            
            return list(set(members))  # إزالة التكرارات
            
        except Exception as e:
            print(f"Error scraping: {e}")
            return []
    
    async def distribute_transfer(self, transfer_id, target_link, members):
        """توزيع الأعضاء على عدة حسابات"""
        session = database.SessionLocal()
        
        # الحصول على الحسابات المتاحة
        accounts = await self.account_manager.get_available_accounts()
        
        if not accounts:
            return
        
        # تقسيم الأعضاء على الحسابات
        chunk_size = len(members) // len(accounts) + 1
        chunks = [members[i:i + chunk_size] for i in range(0, len(members), chunk_size)]
        
        # إنشاء مهام للنقل
        tasks = []
        for i, account_client in enumerate(accounts):
            if i < len(chunks):
                task = asyncio.create_task(
                    self.transfer_chunk(transfer_id, account_client, target_link, chunks[i])
                )
                tasks.append(task)
        
        # انتظار انتهاء جميع المهام
        await asyncio.gather(*tasks, return_exceptions=True)
    
    async def transfer_chunk(self, transfer_id, client, target_link, members):
        """نقل مجموعة من الأعضاء بواسطة حساب واحد"""
        session = database.SessionLocal()
        
        try:
            target_entity = await client.get_entity(target_link)
            
            transferred = 0
            for username in members:
                if not self.is_running.get(transfer_id, False):
                    break
                
                try:
                    user = await client.get_entity(username)
                    await client(InviteToChannelRequest(target_entity, [user]))
                    transferred += 1
                    
                    # تحديث العداد
                    transfer = session.query(database.Transfer).filter_by(id=transfer_id).first()
                    if transfer:
                        transfer.transferred += 1
                        session.commit()
                    
                    # تأخير بين كل إضافة
                    await asyncio.sleep(10)  # 10 ثواني بين كل إضافة
                    
                except errors.FloodWaitError as e:
                    await asyncio.sleep(e.seconds + 5)
                    continue
                    
                except errors.UserPrivacyRestrictedError:
                    continue
                    
                except Exception:
                    continue
            
            return transferred
            
        except Exception as e:
            print(f"Transfer error: {e}")
            return 0
    
    async def stop_transfer(self, transfer_id):
        """إيقاف عملية نقل"""
        self.is_running[transfer_id] = False
        return {"status": "stopped"}