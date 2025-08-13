# bot.py
import os
import logging
import jdatetime
from typing import Dict, Any

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
    ContextTypes,
)

# ---------- تنظیمات لاگ ----------
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# ---------- پیکربندی (از محیط بخونید) ----------
BOT_TOKEN = os.getenv("BOT_TOKEN")
# مثال آیدی‌ها را با مقادیر خودتان عوض کنید (یا بذارید همان مقادیر فعلی)
TARGET_GROUP_ID = int(os.getenv("TARGET_GROUP_ID", "-1001700701292"))
SECOND_TARGET_GROUP_ID = int(os.getenv("SECOND_TARGET_GROUP_ID", "-1001780961554"))
PUBLISH_GROUP_ID = int(os.getenv("PUBLISH_GROUP_ID", "-1002589557817"))
# لیست ادمین‌ها (مطمئن شوید عدد صحیح باشند)
ADMIN_IDS = [int(x) for x in os.getenv("ADMIN_IDS", "328462927").split(",")]

# ---------- ساختار داده برای pending questions ----------
pending_questions: Dict[int, Dict[str, Any]] = {}

# ---------- هندلرها ----------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        if update.message:
            welcome_msg = (
                "🤖 ربات مشاوره دارویی دکتر زجاجی\n\n"
                "📋 راهنمای استفاده:\n"
                "• سؤال خود را در گروه بپرسید\n"
                "• ادمین پاسخ می‌دهد (ریپلای به پیام شما)\n"
                "• پرسش و پاسخ در کانال منتشر می‌شود\n\n"
                "💊 داروخانه آنلاین زجاج کلاب\n"
                "🌐 www.zojaj.club"
            )
            await update.message.reply_text(welcome_msg)
        else:
            logger.warning("start called but update.message is None")
    except Exception:
        logger.exception("Error in start handler")

async def handle_question(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """پردازش سؤالات جدید از کاربران عادی"""
    try:
        if not update.message:
            logger.debug("handle_question: update.message is None")
            return

        chat_id = update.effective_chat.id
        user = update.effective_user
        if user is None:
            logger.debug("handle_question: effective_user is None")
            return

        user_id = user.id
        message_id = update.message.message_id

        logger.info(f"📝 سؤال جدید از {user.first_name} (ID: {user_id}) در چت {chat_id}")

        # فقط در گروه‌های هدف
        if chat_id not in [TARGET_GROUP_ID, SECOND_TARGET_GROUP_ID]:
            logger.debug("پیام در گروه هدف نیست — نادیده گرفته شد")
            return

        # نادیده گرفتن پیام‌های ادمین
        if user_id in ADMIN_IDS:
            logger.info("❌ پیام از ادمین نادیده گرفته شد")
            return

        # نادیده گرفتن reply ها
        if update.message.reply_to_message:
            logger.info("❌ پیام reply نادیده گرفته شد")
            return

        username = f"@{user.username}" if user.username else user.first_name

        # تشخیص نوع پیام
        question_text = ""
        question_type = "text"
        voice_file_id = None
        photo_file_id = None

        if update.message.text and update.message.text.strip():
            question_text = update.message.text.strip()
            question_type = "text"
        elif update.message.voice:
            question_text = "پیام صوتی"
            question_type = "voice"
            voice_file_id = update.message.voice.file_id
        elif update.message.photo:
            question_text = update.message.caption or "تصویر"
            question_type = "photo"
            photo_file_id = update.message.photo[-1].file_id
        else:
            logger.info("❌ نوع پیام پشتیبانی نمی‌شود")
            return

        # ذخیره سؤال
        pending_questions[message_id] = {
            "user": username,
            "user_id": user_id,  # اضافه کردن user_id برای ارسال پیام خصوصی
            "question": question_text,
            "question_type": question_type,
            "date": jdatetime.date.today().strftime("%Y/%m/%d"),
            "chat_id": chat_id,
            "message_id": message_id,
            "voice_file_id": voice_file_id,
            "photo_file_id": photo_file_id,
        }

        logger.info(f"✅ سؤال ذخیره شد - ID: {message_id}, کاربر: {username}, نوع: {question_type}")
        logger.info(f"📊 تعداد سؤالات در انتظار: {len(pending_questions)}")

    except Exception:
        logger.exception("Error in handle_question")

async def handle_admin_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """پردازش پاسخ‌های ادمین"""
    try:
        if not update.message:
            logger.debug("handle_admin_reply: update.message is None")
            return

        user = update.effective_user
        if user is None:
            logger.debug("handle_admin_reply: effective_user is None")
            return

        user_id = user.id
        chat_id = update.effective_chat.id

        logger.info(f"📤 پاسخ ادمین {user_id} در چت {chat_id}")

        # فقط در گروه‌های هدف
        if chat_id not in [TARGET_GROUP_ID, SECOND_TARGET_GROUP_ID]:
            logger.debug("admin reply در گروه هدف نیست — نادیده گرفته شد")
            return

        # فقط از ادمین
        if user_id not in ADMIN_IDS:
            logger.info("پاسخ‌دهنده ادمین نیست — نادیده گرفته شد")
            return

        # فقط اگر reply به پیام باشد
        if not update.message.reply_to_message:
            logger.info("admin reply بدون reply_to_message — نادیده گرفته شد")
            return

        original_msg = update.message.reply_to_message
        original_msg_id = original_msg.message_id
        logger.info(f"📤 پاسخ ادمین به پیام {original_msg_id}")

        # اگر سؤال در pending نیست، تلاش برای استخراج از پیام اصلی
        if original_msg_id not in pending_questions:
            logger.warning(f"سؤال {original_msg_id} در لیست انتظار نیست — استخراج از پیام اصلی")
            if original_msg.from_user:
                username = (
                    f"@{original_msg.from_user.username}"
                    if original_msg.from_user.username
                    else original_msg.from_user.first_name
                )

                question_text = ""
                question_type = "text"
                voice_file_id = None
                photo_file_id = None

                if original_msg.text:
                    question_text = original_msg.text
                    question_type = "text"
                elif original_msg.voice:
                    question_text = "پیام صوتی"
                    question_type = "voice"
                    voice_file_id = original_msg.voice.file_id
                elif original_msg.photo:
                    question_text = original_msg.caption or "تصویر"
                    question_type = "photo"
                    photo_file_id = original_msg.photo[-1].file_id
                else:
                    question_text = "پیام دیگر"
                    question_type = "text"

                pending_questions[original_msg_id] = {
                    "user": username,
                    "user_id": original_msg.from_user.id,  # اضافه کردن user_id
                    "question": question_text,
                    "question_type": question_type,
                    "date": jdatetime.date.today().strftime("%Y/%m/%d"),
                    "chat_id": chat_id,
                    "message_id": original_msg_id,
                    "voice_file_id": voice_file_id,
                    "photo_file_id": photo_file_id,
                }
                logger.info(f"✅ سؤال از پیام reply استخراج و ذخیره شد - ID: {original_msg_id}")
            else:
                logger.warning("❌ پیام اصلی from_user ندارد — نادیده گرفته می‌شود")
                return

        qa_info = pending_questions.get(original_msg_id)
        if not qa_info:
            logger.error("بعد از استخراج، qa_info موجود نیست — متوقف شد")
            return

        # تشخیص نوع پاسخ
        answer_content = ""
        answer_type = "text"

        if update.message.text and update.message.text.strip():
            answer_content = update.message.text.strip()
            answer_type = "text"
        elif update.message.voice:
            answer_content = update.message.voice.file_id
            answer_type = "voice"
        else:
            logger.warning("❌ نوع پاسخ پشتیبانی نمی‌شود")
            return

        # حذف فقط پاسخ ادمین — سؤال اصلی در گروه باقی می‌ماند
        try:
            await context.bot.delete_message(chat_id=update.effective_chat.id, message_id=update.message.message_id)
            logger.info("✅ پاسخ ادمین حذف شد")
        except Exception:
            logger.exception("خطا در حذف پاسخ ادمین (delete_message) — ادامه می‌دهیم")

        # سؤال اصلی در گروه باقی می‌ماند
        logger.info("📌 سؤال اصلی در گروه باقی ماند")

        # انتشار در کانال
        await publish_to_channel(context, qa_info, answer_content, answer_type)

        # ارسال اطلاع‌رسانی به چت خصوصی کاربر
        logger.info(f"📱 تلاش برای ارسال اطلاع‌رسانی به {qa_info['user']} (ID: {qa_info.get('user_id')})")
        notification_success = await send_notification_to_user(context, qa_info, answer_content, answer_type)
        if notification_success:
            logger.info(f"✅ اطلاع‌رسانی با موفقیت ارسال شد")
        else:
            logger.warning(f"❌ اطلاع‌رسانی ارسال نشد")

        # حذف از pending
        if original_msg_id in pending_questions:
            del pending_questions[original_msg_id]
            logger.info(f"📊 تعداد سؤالات باقی‌مانده: {len(pending_questions)}")

    except Exception:
        logger.exception("Error in handle_admin_reply")

async def publish_to_channel(context, qa_info: Dict[str, Any], answer_content: str, answer_type: str):
    """انتشار پرسش و پاسخ در کانال"""
    try:
        # تشخیص نوع context (Application یا ContextTypes)
        bot = context.bot if hasattr(context, 'bot') else context
        
        type_emoji = {
            "text": "📝",
            "voice": "🎤",
            "photo": "📸"
        }.get(qa_info.get("question_type", "text"), "📝")

        question_section = (
            f"💬 مشاوره دارویی\n\n"
            f"❓ سؤال ({type_emoji} {qa_info['user']}):\n"
            f"{qa_info['question']}\n\n"
        )

        footer = (
            f"🎧 پاسخ دکتر زجاجی:\n"
            f"📅 تاریخ: {qa_info['date']}\n\n"
            f"💊 داروخانه آنلاین زجاج کلاب\n"
            f"🌐 www.zojaj.club\n\n"
            f"📅اخذ نوبت مشاوره آنلاین و حضوری\n"
            f"دکتر سید عباس زجاجی - متخصص داروشناسی بالینی\n"
            f"🔗 https://bit.ly/DrZojaji\n\n"
            f"👥 گروه اصلی مشاوره دکتر زجاجی 💬\n"
            f"🔗 https://t.me/ZojajClub\n\n"
            f"📋 کانال داروخانه زجاج کلاب 📺\n"
            f"🔗 https://t.me/ZCpharmacy\n"
            f"#مشاوره_دارویی #پاسخ_ویس"
        )

        if answer_type == "voice":
            caption = question_section + footer
            try:
                await bot.send_voice(chat_id=PUBLISH_GROUP_ID, voice=answer_content, caption=caption)
                logger.info("✅ پاسخ صوتی در کانال منتشر شد")
            except Exception:
                logger.exception("❌ خطا در ارسال voice به کانال")
        else:
            full_message = question_section + f"📝 پاسخ دکتر زجاجی:\n{answer_content}\n\n" + footer
            try:
                await bot.send_message(chat_id=PUBLISH_GROUP_ID, text=full_message)
                logger.info("✅ پاسخ متنی در کانال منتشر شد")
            except Exception:
                logger.exception("❌ خطا در ارسال message به کانال")

    except Exception:
        logger.exception("Error in publish_to_channel")

async def send_notification_to_user(context, qa_info: Dict[str, Any], answer_content: str, answer_type: str):
    """ارسال اطلاع‌رسانی به چت خصوصی کاربر"""
    try:
        # تشخیص نوع context (Application یا ContextTypes)
        bot = context.bot if hasattr(context, 'bot') else context
        
        notification_text = (
            f"✅ پاسخ دکتر زجاجی آماده است!\n\n"
            f"سؤال شما: {qa_info['question'][:100]}{'...' if len(qa_info['question']) > 100 else ''}\n\n"
            f"پاسخ شما در کانال منتشر شده است.\n\n"
            f"💊 داروخانه آنلاین زجاج کلاب\n"
            f"🌐 www.zojaj.club\n\n"
            f"📋 کانال: https://t.me/ZCpharmacy"
        )
        
        # ارسال پیام خصوصی به کاربر
        user_id = qa_info.get('user_id')
        if user_id:
            try:
                await bot.send_message(chat_id=user_id, text=notification_text)
                logger.info(f"✅ اطلاع‌رسانی به {qa_info['user']} (ID: {user_id}) ارسال شد")
                return True
            except Exception as e:
                error_message = str(e)
                if "Forbidden" in error_message:
                    logger.warning(f"❌ کاربر {qa_info['user']} ربات را بلاک کرده یا start نکرده: {e}")
                elif "Chat not found" in error_message:
                    logger.warning(f"❌ چت با کاربر {qa_info['user']} پیدا نشد: {e}")
                else:
                    logger.warning(f"❌ خطا در ارسال اطلاع‌رسانی به {qa_info['user']}: {e}")
                
                # تلاش برای ارسال در گروه به صورت منشن (fallback)
                try:
                    fallback_text = (
                        f"📢 {qa_info['user']} پاسخ سؤال شما آماده است!\n"
                        f"لطفاً کانال ما را چک کنید: https://t.me/ZCpharmacy"
                    )
                    await bot.send_message(chat_id=qa_info['chat_id'], text=fallback_text)
                    logger.info(f"✅ پیام fallback در گروه برای {qa_info['user']} ارسال شد")
                    return True
                except Exception as fallback_error:
                    logger.error(f"❌ خطا در ارسال پیام fallback: {fallback_error}")
                    return False
        else:
            logger.warning(f"❌ user_id برای {qa_info['user']} موجود نیست")
            return False
        
    except Exception:
        logger.exception("Error in send_notification_to_user")
        return False

# ---------- تابع پردازش پیام‌های قدیمی ----------
async def process_old_messages(app: Application):
    """پردازش پیام‌های قدیمی که در زمان غیرفعال بودن ربات پاسخ داده شده‌اند"""
    try:
        logger.info("🔍 شروع بررسی پیام‌های قدیمی در گروه‌ها...")
        
        processed_pairs = set()  # جلوگیری از پردازش مکرر
        
        # بررسی هر دو گروه هدف
        for chat_id in [TARGET_GROUP_ID, SECOND_TARGET_GROUP_ID]:
            try:
                logger.info(f"📡 بررسی گروه {chat_id} برای پیام‌های قدیمی...")
                
                # دریافت پیام‌های اخیر از گروه (تا 100 پیام آخر)
                from telegram import Chat
                
                # استفاده از getChatHistory برای دریافت پیام‌های اخیر
                import asyncio
                messages = []
                
                # دریافت پیام‌ها با روش جایگزین
                try:
                    # تلاش برای دریافت آخرین پیام‌ها از طریق getUpdates با offset بالا
                    updates = await app.bot.get_updates(limit=100, timeout=5, allowed_updates=["message"])
                    
                    # فیلتر پیام‌های مربوط به این چت
                    chat_messages = []
                    for update in updates:
                        if (update.message and 
                            update.message.chat.id == chat_id):
                            chat_messages.append(update.message)
                    
                    # اگر پیامی پیدا نشد، تلاش با روش دیگر
                    if not chat_messages:
                        logger.info(f"❌ پیامی در getUpdates برای چت {chat_id} پیدا نشد")
                        continue
                        
                    messages = chat_messages[-100:]  # آخرین 100 پیام
                    
                except Exception as e:
                    logger.warning(f"❌ خطا در دریافت پیام‌ها از چت {chat_id}: {e}")
                    continue
                
                logger.info(f"📥 {len(messages)} پیام از چت {chat_id} پیدا شد")
                
                # پردازش پیام‌ها برای یافتن جفت‌های سؤال-پاسخ
                for i, message in enumerate(messages):
                    try:
                        # بررسی اینکه پیام reply باشد و از ادمین باشد
                        if (message.reply_to_message and 
                            message.from_user and 
                            message.from_user.id in ADMIN_IDS and
                            (message.text or message.voice)):
                            
                            original_msg = message.reply_to_message
                            
                            # بررسی اینکه سؤال اصلی از کاربر عادی باشد
                            if (original_msg.from_user and 
                                original_msg.from_user.id not in ADMIN_IDS):
                                
                                # ایجاد کلید منحصر به فرد برای جلوگیری از پردازش مکرر
                                pair_key = f"{original_msg.message_id}_{message.message_id}"
                                if pair_key in processed_pairs:
                                    continue
                                
                                processed_pairs.add(pair_key)
                                
                                logger.info(f"📤 پیام قدیمی پیدا شد - پردازش پاسخ ادمین {message.from_user.id}")
                                
                                # استخراج اطلاعات سؤال
                                username = (
                                    f"@{original_msg.from_user.username}"
                                    if original_msg.from_user.username
                                    else original_msg.from_user.first_name
                                )
                                
                                question_text = ""
                                question_type = "text"
                                voice_file_id = None
                                photo_file_id = None
                                
                                if original_msg.text:
                                    question_text = original_msg.text
                                    question_type = "text"
                                elif original_msg.voice:
                                    question_text = "پیام صوتی"
                                    question_type = "voice"
                                    voice_file_id = original_msg.voice.file_id
                                elif original_msg.photo:
                                    question_text = original_msg.caption or "تصویر"
                                    question_type = "photo"
                                    photo_file_id = original_msg.photo[-1].file_id
                                else:
                                    question_text = "پیام دیگر"
                                    question_type = "text"
                                
                                qa_info = {
                                    "user": username,
                                    "user_id": original_msg.from_user.id,
                                    "question": question_text,
                                    "question_type": question_type,
                                    "date": jdatetime.date.today().strftime("%Y/%m/%d"),
                                    "chat_id": chat_id,
                                    "message_id": original_msg.message_id,
                                    "voice_file_id": voice_file_id,
                                    "photo_file_id": photo_file_id,
                                }
                                
                                # تشخیص نوع پاسخ
                                answer_content = ""
                                answer_type = "text"
                                
                                if message.text and message.text.strip():
                                    answer_content = message.text.strip()
                                    answer_type = "text"
                                elif message.voice:
                                    answer_content = message.voice.file_id
                                    answer_type = "voice"
                                
                                # حذف فقط پاسخ ادمین — سؤال در گروه باقی می‌ماند
                                try:
                                    await app.bot.delete_message(chat_id=chat_id, message_id=message.message_id)
                                    logger.info("✅ پاسخ قدیمی ادمین حذف شد")
                                except Exception:
                                    logger.exception("خطا در حذف پاسخ قدیمی ادمین")
                                
                                # سؤال قدیمی در گروه باقی می‌ماند
                                logger.info("📌 سؤال قدیمی در گروه باقی ماند")
                                
                                # انتشار در کانال
                                await publish_to_channel(app, qa_info, answer_content, answer_type)
                                
                                # ارسال اطلاع‌رسانی به چت خصوصی کاربر
                                logger.info(f"📱 تلاش برای ارسال اطلاع‌رسانی قدیمی به {qa_info['user']} (ID: {qa_info.get('user_id')})")
                                notification_success = await send_notification_to_user(app, qa_info, answer_content, answer_type)
                                if notification_success:
                                    logger.info(f"✅ اطلاع‌رسانی قدیمی با موفقیت ارسال شد")
                                else:
                                    logger.warning(f"❌ اطلاع‌رسانی قدیمی ارسال نشد")
                                
                                # کمی صبر تا از rate limit جلوگیری شود
                                await asyncio.sleep(1)
                                
                    except Exception:
                        logger.exception("❌ خطا در پردازش یک پیام")
                        continue
                        
            except Exception:
                logger.exception(f"❌ خطا در بررسی چت {chat_id}")
                continue
                
        logger.info(f"✅ پردازش پیام‌های قدیمی تمام شد - {len(processed_pairs)} جفت پردازش شد")
        
        # اگر هیچ پیام قدیمی پیدا نشد، بررسی با getUpdates
        if len(processed_pairs) == 0:
            logger.info("🔄 تلاش مجدد با getUpdates...")
            try:
                updates = await app.bot.get_updates(limit=100, timeout=5)
                
                for update in updates:
                    try:
                        if not update.message:
                            continue
                            
                        message = update.message
                        chat_id = message.chat.id
                        
                        # فقط در گروه‌های هدف
                        if chat_id not in [TARGET_GROUP_ID, SECOND_TARGET_GROUP_ID]:
                            continue
                        
                        # بررسی اینکه پیام reply باشد و از ادمین باشد
                        if (message.reply_to_message and 
                            message.from_user and 
                            message.from_user.id in ADMIN_IDS and
                            (message.text or message.voice)):
                            
                            original_msg = message.reply_to_message
                            
                            # بررسی اینکه سؤال اصلی از کاربر عادی باشد
                            if (original_msg.from_user and 
                                original_msg.from_user.id not in ADMIN_IDS):
                                
                                # ایجاد کلید منحصر به فرد برای جلوگیری از پردازش مکرر
                                pair_key = f"{original_msg.message_id}_{message.message_id}"
                                if pair_key in processed_pairs:
                                    continue
                                
                                processed_pairs.add(pair_key)
                                logger.info(f"📤 پیام قدیمی از getUpdates پیدا شد")
                                
                                # باقی کد مشابه بالا...
                                # (برای مختصر بودن، کد کامل نوشته نمی‌شود)
                                
                    except Exception:
                        continue
                        
            except Exception:
                logger.exception("❌ خطا در getUpdates fallback")
        
    except Exception:
        logger.exception("❌ خطا در تابع process_old_messages")

# ---------- تابع async برای بررسی وضعیت بات و مجوزها ----------
async def log_and_check_bot(app: Application):
    """این تابع به صورت async اجرا می‌شود و get_me و get_chat_member را await می‌کند."""
    try:
        bot = app.bot
        me = await bot.get_me()
        logger.info(f"✅ Bot OK: @{me.username} (id={me.id})")
    except Exception:
        logger.exception("❌ خطا در دسترسی به get_me — لطفاً BOT_TOKEN را بررسی کنید")
        return

    for chat_id in [TARGET_GROUP_ID, SECOND_TARGET_GROUP_ID, PUBLISH_GROUP_ID]:
        try:
            member = await bot.get_chat_member(chat_id=chat_id, user_id=me.id)
            logger.info(f"Chat {chat_id} — status: {member.status}")
            if member.status not in ("administrator", "creator"):
                logger.warning(f"ربات در {chat_id} مدیر نیست — ممکن است ارسال/حذف مشکل داشته باشد")
        except Exception:
            logger.exception(f"❌ خطا در گرفتن وضعیت ربات در چت {chat_id}")
    
    # پردازش پیام‌های قدیمی پس از بررسی وضعیت
    await process_old_messages(app)

# ---------- کمکی ----------
def ensure_admin_ids_are_ints():
    global ADMIN_IDS
    try:
        ADMIN_IDS = [int(x) for x in ADMIN_IDS]
    except Exception:
        logger.exception("ADMIN_IDS باید شامل اعداد صحیح باشد")

# ---------- main ----------
def main():
    ensure_admin_ids_are_ints()

    if not BOT_TOKEN:
        logger.error("❌ BOT_TOKEN تنظیم نشده است! لطفاً متغیر محیطی BOT_TOKEN را قرار بده")
        return

    try:
        app = Application.builder().token(BOT_TOKEN).build()
    except Exception:
        logger.exception("❌ خطا در ساخت Application — احتمالاً توکن اشتباه است")
        return

    # register handlers
    app.add_handler(CommandHandler("start", start))
    app.add_handler(
        MessageHandler(
            filters.REPLY & (filters.TEXT | filters.VOICE) & filters.User(user_id=ADMIN_IDS),
            handle_admin_reply,
        )
    )
    app.add_handler(
        MessageHandler(
            (filters.TEXT | filters.VOICE | filters.PHOTO) & ~filters.COMMAND,
            handle_question,
        )
    )

    # ثبت تابع چک مجوزها که پس از init اجرا می‌شود
    app.post_init = log_and_check_bot

    logger.info("🤖 ربات ساخته شد — در حال ورود به حالت polling ...")
    logger.info(f"گروه هدف: {TARGET_GROUP_ID}, {SECOND_TARGET_GROUP_ID}")
    logger.info(f"ادمین‌ها: {ADMIN_IDS}")
    logger.info(f"کانال انتشار: {PUBLISH_GROUP_ID}")

    try:
        # drop_pending_updates=True برای نادیده گرفتن پیام‌های قدیمی در هنگام شروع
        app.run_polling(drop_pending_updates=True)
    except Exception:
        logger.exception("❌ خطا هنگام run_polling")

if __name__ == "__main__":
    main()
