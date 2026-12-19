import asyncio
import logging
import os
import sqlite3
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import Message

logging.basicConfig(level=logging.INFO)

BOT_TOKEN = os.getenv("BOT_TOKEN", "9215051614:AAH92jdPhzbvqYIZK2KEbJC1iENN_HCZFYE")
ADMIN_ID = int(os.getenv("ADMIN_ID", "812148481"))
CHANNEL_USERNAME = os.getenv("CHANNEL_USERNAME", "@Rivojlanish_maktabi1")
REFERRAL_TARGET = 10
DB_PATH = "referal_bot.db"

conn = sqlite3.connect(DB_PATH, check_same_thread=False)
cursor = conn.cursor()
cursor.execute(
    """
    CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        referred_by INTEGER,
        referrals_count INTEGER DEFAULT 0,
        reward_granted INTEGER DEFAULT 0
    )
    """
)
conn.commit()


def get_or_create_user(user_id: int, referrer_id: int | None = None):
    cursor.execute("SELECT user_id, referred_by, referrals_count, reward_granted FROM users WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    if row is None:
        valid_referrer = referrer_id if (referrer_id and referrer_id != user_id) else None
        cursor.execute(
            "INSERT INTO users (user_id, referred_by, referrals_count, reward_granted) VALUES (?, ?, 0, 0)",
            (user_id, valid_referrer),
        )
        conn.commit()
        if valid_referrer is not None:
            cursor.execute("SELECT user_id FROM users WHERE user_id = ?", (valid_referrer,))
            if cursor.fetchone() is not None:
                cursor.execute(
                    "UPDATE users SET referrals_count = referrals_count + 1 WHERE user_id = ?",
                    (valid_referrer,),
                )
                conn.commit()
        cursor.execute("SELECT user_id, referred_by, referrals_count, reward_granted FROM users WHERE user_id = ?", (user_id,))
        row = cursor.fetchone()
    return row


async def is_subscribed(bot: Bot, user_id: int) -> bool:
    try:
        member = await bot.get_chat_member(chat_id=CHANNEL_USERNAME, user_id=user_id)
        return member.status in {"member", "administrator", "creator"}
    except Exception as exc:
        logging.warning("Subscription check failed: %s", exc)
        return False


dp = Dispatcher()


@dp.message(CommandStart())
async def cmd_start(message: Message, bot: Bot):
    user_id = message.from_user.id
    parts = (message.text or "").split(maxsplit=1)
    referrer_id = None
    if len(parts) > 1 and parts[1].isdigit():
        referrer_id = int(parts[1])

    _, _, refs, reward_granted = get_or_create_user(user_id, referrer_id)
    subscribed = await is_subscribed(bot, user_id)
    me = await bot.get_me()
    ref_link = f"https://t.me/{me.username}?start={user_id}"

    if referrer_id and referrer_id != user_id:
        cursor.execute("SELECT referrals_count, reward_granted FROM users WHERE user_id = ?", (referrer_id,))
        ref_row = cursor.fetchone()
        if ref_row:
            ref_count, ref_reward = ref_row
            if ref_count >= REFERRAL_TARGET and ref_reward == 0:
                cursor.execute("UPDATE users SET reward_granted = 1 WHERE user_id = ?", (referrer_id,))
                conn.commit()
                try:
                    await bot.send_message(
                        referrer_id,
                        "Tabriklaymiz! Siz 10 ta referal yig‘dingiz. Bepul 1 oylik kurs va yopiq guruh uchun admin bilan bog‘laning.",
                    )
                    await bot.send_message(
                        ADMIN_ID,
                        f"Yangi referal maqsadi bajarildi: foydalanuvchi ID {referrer_id} ({ref_count} ta referal).",
                    )
                except Exception as exc:
                    logging.warning("Failed to notify referrer/admin: %s", exc)

    status_text = "Obuna tasdiqlandi." if subscribed else f"Avval {CHANNEL_USERNAME} kanaliga obuna bo‘ling."
    reward_text = "Bepul kurs sharti bajarilgan." if reward_granted else f"Maqsad: {refs}/{REFERRAL_TARGET} ta referal."

    await message.answer(
        f"Rivojlanish maktabi botiga xush kelibsiz!\n\n"
        f"{status_text}\n"
        f"{reward_text}\n\n"
        f"Sizning shaxsiy taklif havolangiz:\n{ref_link}"
    )


@dp.message(F.text == "/stats")
async def cmd_stats(message: Message):
    user_id = message.from_user.id
    cursor.execute("SELECT referrals_count, reward_granted FROM users WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    if not row:
        await message.answer("Avval /start bosing.")
        return
    refs, reward_granted = row
    await message.answer(
        f"Referallaringiz soni: {refs}/{REFERRAL_TARGET}\n"
        f"Mukofot holati: {'Berilgan / tasdiqlangan' if reward_granted else 'Hali yetarli emas'}"
    )


async def main():
    bot = Bot(token=BOT_TOKEN)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
