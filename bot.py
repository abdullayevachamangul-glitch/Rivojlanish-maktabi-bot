import asyncio
import json
import os
from pathlib import Path

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

BOT_TOKEN = os.getenv("BOT_TOKEN", "9215051614:AAH92jdPhzbvqYIZK2KEbJC1iENN_HCZFYE")
ADMIN_ID = int(os.getenv("ADMIN_ID", "812148481"))
CHANNEL_USERNAME = os.getenv("CHANNEL_USERNAME", "@Rivojlanish_maktabi1")
CHANNEL_URL = "https://t.me/Rivojlanish_maktabi1"
REF_TARGET = 10

DATA_FILE = Path("referrals_data.json")


def load_data() -> dict:
    if not DATA_FILE.exists():
        return {"users": {}}
    try:
        with DATA_FILE.open("r", encoding="utf-8") as f:
            data = json.load(f)
            if "users" not in data:
                data["users"] = {}
            return data
    except Exception:
        return {"users": {}}


def save_data(data: dict) -> None:
    with DATA_FILE.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def get_user(data: dict, user_id: int) -> dict:
    key = str(user_id)
    if key not in data["users"]:
        data["users"][key] = {
            "referrals": 0,
            "referred_by": None,
            "pending_referrer": None,
            "counted": False,
            "admin_notified": False,
        }
    return data["users"][key]


def join_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📢 Kanalga a’zo bo‘lish", url=CHANNEL_URL)],
            [InlineKeyboardButton(text="✅ A’zo bo‘ldim (Tekshirish)", callback_data="check_sub")],
        ]
    )


def welcome_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🔗 Taklif havolasini olish", callback_data="get_my_link")],
            [InlineKeyboardButton(text="📢 Kanalga o‘tish", url=CHANNEL_URL)],
        ]
    )


async def is_subscribed(bot: Bot, user_id: int) -> bool:
    try:
        member = await bot.get_chat_member(chat_id=CHANNEL_USERNAME, user_id=user_id)
        return member.status in ("member", "administrator", "creator")
    except Exception:
        return False


def format_user_label(user) -> str:
    if getattr(user, "username", None):
        return f"@{user.username}"
    full_name = getattr(user, "full_name", None)
    if full_name:
        return full_name
    return f"ID {user.id}"


async def finalize_subscription_and_referral(bot: Bot, user, target_message: Message) -> None:
    data = load_data()
    user_rec = get_user(data, user.id)

    pending_ref = user_rec.get("pending_referrer")
    already_counted = user_rec.get("counted", False)

    if (
        not already_counted
        and pending_ref is not None
        and int(pending_ref) != int(user.id)
    ):
        ref_id = int(pending_ref)
        ref_rec = get_user(data, ref_id)
        ref_rec["referrals"] = int(ref_rec.get("referrals", 0)) + 1
        user_rec["referred_by"] = ref_id
        user_rec["counted"] = True
        user_rec["pending_referrer"] = None

        if ref_rec["referrals"] >= REF_TARGET and not ref_rec.get("admin_notified", False):
            ref_rec["admin_notified"] = True
            user_label = format_user_label(user)
            # Agar taklif qiluvchining labeli bazada bo'lsa, uni ham ko'rsatish mumkin
            ref_label = ref_rec.get("label") or f"ID {ref_id}"
            try:
                await bot.send_message(
                    chat_id=ADMIN_ID,
                    text=(
                        "🎉 <b>Tabriklaymiz, yangi marraga yetildi!</b>\n\n"
                        f"👤 Foydalanuvchi: <b>{ref_label}</b>\n"
                        f"👥 Takliflar soni: <b>{ref_rec['referrals']} / {REF_TARGET} ta</b> ✅\n"
                        f"🆕 Oxirgi qo‘shilgan: <b>{user_label}</b>\n"
                        "📩 Siz guruh havolasini yuborishingiz mumkin!"
                    ),
                    parse_mode="HTML",
                )
            except Exception:
                pass

    user_rec["label"] = format_user_label(user)
    save_data(data)

    await target_message.answer(
        "🎉 <b>Tabriklaymiz, kanalga xush kelibsiz!</b>\n\n"
        "✅ Obuna tasdiqlandi.\n"
        f"📊 Sizning takliflaringiz: <b>{user_rec['referrals']} / {REF_TARGET} ta</b>\n\n"
        "Endi quyidagi tugma orqali o‘z shaxsiy taklif havolangizni oling:",
        reply_markup=welcome_keyboard(),
        parse_mode="HTML",
    )


async def main() -> None:
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()

    @dp.message(CommandStart())
    async def cmd_start(message: Message) -> None:
        user = message.from_user
        data = load_data()
        user_rec = get_user(data, user.id)
        user_rec["label"] = format_user_label(user)

        # /start <referrer_id> argumentini olish
        args = ""
        if message.text:
            parts = message.text.split(maxsplit=1)
            if len(parts) == 2:
                args = parts[1].strip()

        if args.isdigit() and not user_rec.get("counted", False):
            ref_id = int(args)
            if ref_id != user.id and user_rec.get("referred_by") is None:
                user_rec["pending_referrer"] = ref_id

        save_data(data)

        if not await is_subscribed(bot, user.id):
            await message.answer(
                "👋 <b>Rivojlanish maktabi botiga xush kelibsiz!</b>\n\n"
                "📢 Davom etish uchun avval <b>Rivojlanish maktabi</b> kanaliga a’zo bo‘ling, "
                "keyin <b>«A’zo bo‘ldim (Tekshirish)»</b> tugmasini bosing.",
                reply_markup=join_keyboard(),
                parse_mode="HTML",
            )
            return

        await finalize_subscription_and_referral(bot, user, message)

    @dp.callback_query(F.data == "check_sub")
    async def cb_check_sub(callback: CallbackQuery) -> None:
        user = callback.from_user
        if not await is_subscribed(bot, user.id):
            await callback.answer(
                "❌ Hali kanalga a’zo bo‘lmagansiz. Avval kanalga kiring!",
                show_alert=True,
            )
            return

        await callback.answer("✅ Obuna tasdiqlandi!")
        await finalize_subscription_and_referral(bot, user, callback.message)

    @dp.callback_query(F.data == "get_my_link")
    async def cb_get_my_link(callback: CallbackQuery) -> None:
        bot_info = await bot.get_me()
        link = f"https://t.me/{bot_info.username}?start={callback.from_user.id}"
        data = load_data()
        user_rec = get_user(data, callback.from_user.id)
        count = int(user_rec.get("referrals", 0))

        await callback.message.answer(
            "🔗 <b>Sizning shaxsiy taklif havolangiz:</b>\n"
            f"{link}\n\n"
            f"📊 Hozirgi natija: <b>{count} / {REF_TARGET} ta</b>",
            parse_mode="HTML",
        )
        await callback.answer()

    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
