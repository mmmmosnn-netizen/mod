from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler, 
    CallbackQueryHandler, ContextTypes, filters
)
import asyncio
import config
from account_manager import AccountManager
from transfer_system import SmartTransferSystem
import database

class TelegramTransferBot:
    def __init__(self):
        self.account_manager = AccountManager()
        self.transfer_system = SmartTransferSystem(self.account_manager)
        self.user_states = {}
        
    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """بدء البوت"""
        user = update.effective_user
        user_id = user.id
        
        # تسجيل المستخدم في قاعدة البيانات
        session = database.SessionLocal()
        db_user = session.query(database.User).filter_by(telegram_id=user_id).first()
        
        if not db_user:
            db_user = database.User(
                telegram_id=user_id,
                username=user.username,
                first_name=user.first_name
            )
            session.add(db_user)
            session.commit()
        
        # إنشاء لوحة التحكم
        keyboard = [
            [InlineKeyboardButton("📱 إضافة حساب", callback_data="add_account")],
            [InlineKeyboardButton("👥 حساباتي", callback_data="my_accounts")],
            [InlineKeyboardButton("🔄 نقل أعضاء", callback_data="transfer_members")],
            [InlineKeyboardButton("📊 إحصائيات", callback_data="stats")],
            [InlineKeyboardButton("⚙️ الإعدادات", callback_data="settings")]
        ]
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            f"مرحباً {user.first_name}! 👋\n"
            "بوت النقل الذكي متعدد الحسابات\n"
            "اختر من القائمة:",
            reply_markup=reply_markup
        )
    
    async def handle_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """معالجة الأزرار"""
        query = update.callback_query
        await query.answer()
        
        user_id = query.from_user.id
        
        if query.data == "add_account":
            await self.add_account_step1(query)
            
        elif query.data == "my_accounts":
            await self.show_accounts(query)
            
        elif query.data == "transfer_members":
            await self.transfer_menu(query)
            
        elif query.data == "stats":
            await self.show_stats(query)
            
        elif query.data.startswith("start_transfer"):
            await self.start_transfer_process(query)
            
        elif query.data == "stop_transfer":
            await self.stop_transfer_process(query)
    
    async def add_account_step1(self, query):
        """الخطوة الأولى لإضافة حساب"""
        await query.edit_message_text(
            "📱 **إضافة حساب جديد**\n\n"
            "أرسل رقم هاتفك الدولي:\n"
            "مثال: +201234567890"
        )
        self.user_states[query.from_user.id] = "waiting_phone"
    
    async def handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """معالجة الرسائل النصية"""
        user_id = update.effective_user.id
        text = update.message.text
        
        if user_id in self.user_states:
            state = self.user_states[user_id]
            
            if state == "waiting_phone":
                await self.process_phone(update, text)
                
            elif state == "waiting_code":
                await self.process_code(update, text)
                
            elif state == "waiting_source":
                await self.process_source(update, text)
                
            elif state == "waiting_target":
                await self.process_target(update, text)
    
    async def process_phone(self, update, phone):
        """معالجة رقم الهاتف"""
        user_id = update.effective_user.id
        
        # التحقق من صحة الرقم
        if not phone.startswith("+"):
            await update.message.reply_text("❌ الرقم يجب أن يبدأ بعلامة +")
            return
        
        # إرسال طلب التحقق
        result = await self.account_manager.create_session(
            user_id=user_id,
            phone=phone,
            api_id=config.API_ID,
            api_hash=config.API_HASH
        )
        
        if result["status"] == "code_required":
            await update.message.reply_text(
                "✅ تم إرسال كود التحقق\n"
                "أرسل الكود الذي وصلك:"
            )
            self.user_states[user_id] = "waiting_code"
            context.user_data["phone"] = phone
            
        else:
            await update.message.reply_text(f"❌ خطأ: {result.get('message', 'خطأ غير معروف')}")
            del self.user_states[user_id]
    
    async def process_code(self, update, code):
        """معالجة كود التحقق"""
        user_id = update.effective_user.id
        phone = context.user_data.get("phone")
        
        result = await self.account_manager.create_session(
            user_id=user_id,
            phone=phone,
            api_id=config.API_ID,
            api_hash=config.API_HASH,
            code=code
        )
        
        if result["status"] == "success":
            await update.message.reply_text(
                "✅ **تمت إضافة الحساب بنجاح!**\n"
                f"الحساب: {phone}\n"
                "الآن يمكنك استخدامه في عمليات النقل."
            )
            
            # إرسال إشعار للإدارة
            await self.notify_admins(
                f"🆕 حساب جديد\n"
                f"المستخدم: @{update.effective_user.username}\n"
                f"الحساب: {phone}"
            )
            
        else:
            await update.message.reply_text(f"❌ فشل التسجيل: {result.get('message')}")
        
        del self.user_states[user_id]
        del context.user_data["phone"]
    
    async def transfer_menu(self, query):
        """قائمة النقل"""
        keyboard = [
            [InlineKeyboardButton("🔄 نقل مباشر", callback_data="direct_transfer")],
            [InlineKeyboardButton("⚡ نقل سريع", callback_data="fast_transfer")],
            [InlineKeyboardButton("🛡️ نقل آمن", callback_data="safe_transfer")],
            [InlineKeyboardButton("↩️ رجوع", callback_data="main_menu")]
        ]
        
        await query.edit_message_text(
            "**🔄 نظام النقل الذكي**\n\n"
            "اختر نوع النقل:\n\n"
            "🔄 **مباشر**: نقل مباشر بين المجموعات\n"
            "⚡ **سريع**: استخدام جميع الحسابات\n"
            "🛡️ **آمن**: إضافة بطيئة لتجنب الحظر",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
    
    async def start_transfer_process(self, query):
        """بدء عملية النقل"""
        await query.edit_message_text(
            "**أرسل رابط المجموعة المصدر:**\n"
            "(يجب أن يكون البوت موجوداً فيها)"
        )
        self.user_states[query.from_user.id] = "waiting_source"
    
    async def process_source(self, update, source_link):
        """معالجة رابط المصدر"""
        self.user_states[update.effective_user.id] = "waiting_target"
        context.user_data["source_link"] = source_link
        
        await update.message.reply_text(
            "**أرسل رابط المجموعة الهدف:**\n"
            "(يجب أن يكون البوت مشرفاً فيها)"
        )
    
    async def process_target(self, update, target_link):
        """معالجة رابط الهدف"""
        user_id = update.effective_user.id
        source_link = context.user_data["source_link"]
        
        # إنشاء سجل النقل
        session = database.SessionLocal()
        user = session.query(database.User).filter_by(telegram_id=user_id).first()
        
        transfer = database.Transfer(
            user_id=user.id,
            source_link=source_link,
            target_link=target_link
        )
        session.add(transfer)
        session.commit()
        
        del self.user_states[user_id]
        del context.user_data["source_link"]
        
        # بدء النقل
        await update.message.reply_text(
            "🚀 **بدأت عملية النقل!**\n"
            "جاري سحب الأعضاء من المصدر..."
        )
        
        # تشغيل النقل في الخلفية
        asyncio.create_task(
            self.run_transfer(transfer.id, source_link, target_link, user_id, update)
        )
    
    async def run_transfer(self, transfer_id, source, target, user_id, update):
        """تشغيل عملية النقل"""
        result = await self.transfer_system.start_transfer(
            transfer_id, source, target, user_id
        )
        
        if result["status"] == "success":
            await update.message.reply_text(
                f"✅ **تمت العملية بنجاح!**\n"
                f"تم نقل: {result['transferred']} عضو\n"
                f"معدل النجاح: {(result['transferred']/result.get('total', 100))*100:.1f}%"
            )
        else:
            await update.message.reply_text(
                f"❌ **فشلت العملية**\n"
                f"السبب: {result.get('message')}"
            )
    
    async def show_accounts(self, query):
        """عرض الحسابات"""
        session = database.SessionLocal()
        user = session.query(database.User).filter_by(telegram_id=query.from_user.id).first()
        
        accounts = session.query(database.Account).filter_by(user_id=user.id).all()
        
        if not accounts:
            await query.edit_message_text("📭 لا توجد حسابات مضافة")
            return
        
        text = "**📱 حساباتك:**\n\n"
        for acc in accounts:
            status_icon = "🟢" if acc.status == "online" else "🔴" if acc.status == "offline" else "🟡"
            text += f"{status_icon} **{acc.phone}**\n"
            text += f"الحالة: {acc.status} | النقل: {acc.transferred}\n\n"
        
        keyboard = [
            [InlineKeyboardButton("🔄 تحديث", callback_data="my_accounts")],
            [InlineKeyboardButton("➕ إضافة حساب", callback_data="add_account")],
            [InlineKeyboardButton("↩️ رجوع", callback_data="main_menu")]
        ]
        
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))
    
    async def show_stats(self, query):
        """عرض الإحصائيات"""
        session = database.SessionLocal()
        user = session.query(database.User).filter_by(telegram_id=query.from_user.id).first()
        
        # إحصائيات المستخدم
        accounts_count = session.query(database.Account).filter_by(user_id=user.id).count()
        transfers = session.query(database.Transfer).filter_by(user_id=user.id).all()
        
        total_transferred = sum(t.transferred for t in transfers)
        completed_transfers = sum(1 for t in transfers if t.status == "completed")
        
        text = f"""
📊 **إحصائياتك:**

👤 **معلوماتك:**
- الاسم: {user.first_name}
- المعرف: @{user.username}

📱 **الحسابات:**
- عدد الحسابات: {accounts_count}
- الحسابات النشطة: {session.query(database.Account).filter_by(user_id=user.id, status="online").count()}

🔄 **عمليات النقل:**
- الإجمالي: {len(transfers)}
- المكتملة: {completed_transfers}
- الأعضاء المنقولون: {total_transferred}

⚡ **الأداء:**
- معدل النجاح: {(completed_transfers/len(transfers)*100 if transfers else 0):.1f}%
        """
        
        keyboard = [
            [InlineKeyboardButton("🔄 تحديث", callback_data="stats")],
            [InlineKeyboardButton("↩️ رجوع", callback_data="main_menu")]
        ]
        
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))
    
    async def notify_admins(self, message):
        """إرسال إشعار للإدارة"""
        for admin_id in config.ADMIN_IDS:
            try:
                await context.bot.send_message(admin_id, message)
            except:
                pass

def main():
    """الدالة الرئيسية لتشغيل البوت"""
    bot = TelegramTransferBot()
    
    # إنشاء تطبيق البوت
    application = Application.builder().token(config.BOT_TOKEN).build()
    
    # إضافة handlers
    application.add_handler(CommandHandler("start", bot.start))
    application.add_handler(CommandHandler("add", bot.add_account_step1))
    application.add_handler(CommandHandler("transfer", bot.start_transfer_process))
    application.add_handler(CommandHandler("accounts", bot.show_accounts))
    application.add_handler(CommandHandler("stats", bot.show_stats))
    application.add_handler(CommandHandler("stop", bot.stop_transfer_process))
    
    application.add_handler(CallbackQueryHandler(bot.handle_callback))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, bot.handle_message))
    
    # تشغيل البوت
    print("🤖 البوت يعمل...")
    application.run_polling()

if __name__ == "__main__":
    main()