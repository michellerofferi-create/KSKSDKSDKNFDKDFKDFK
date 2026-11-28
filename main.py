import os
import asyncio
import logging
from aiogram import Bot, Dispatcher, types
from openai import AsyncOpenAI

logging.basicConfig(level=logging.INFO)

TG_TOKEN = os.getenv("TG_TOKEN")
AI_API_KEY = os.getenv("AI_API_KEY")

# Настройки для OpenRouter (если у тебя другой сайт с ключом sk-..., напиши его название)
BASE_URL = "https://openrouter.ai"
MODEL_NAME = "google/gemini-2.5-flash"

SYSTEM_PROMPT = """
Ты — постоянный подписчик и веселый комментатор этого Telegram-канала. 
Общайся на "ты", живо, коротко (1-2 предложения) и с легким юмором. 
Не будь душным, поддерживай диалог с людьми в комментариях.
"""

bot = Bot(token=TG_TOKEN)
dp = Dispatcher()
ai_client = AsyncOpenAI(api_key=AI_API_KEY, base_url=BASE_URL)

async def ask_ai(user_text: str) -> str:
    response = await ai_client.chat.completions.create(
        model=MODEL_NAME,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_text}
        ],
        max_tokens=150
    )
    return response.choices.message.content

@dp.message()
async def handle_all(message: types.Message):
    # 1. Новый пост из канала в группе обсуждений
    if message.is_automatic_forward:
        post_text = message.text or message.caption
        if not post_text:
            return
        await asyncio.sleep(3)
        reply_text = await ask_ai(f"Прокомментируй новый пост в канале: {post_text}")
        await message.reply(reply_text)
        print("Комментарий отправлен!")
        return

    # 2. Ответ (реплай) подписчика боту
    me = await bot.get_me()
    if message.reply_to_message and message.reply_to_message.from_user.id == me.id and message.text:
        context = f"Твое прошлое сообщение: '{message.reply_to_message.text}'. Тебе ответили: '{message.text}'. Ответь человеку."
        reply_text = await ask_ai(context)
        await message.reply(reply_text)
        print("Ответ подписчику отправлен!")

async def main():
    print("Бот успешно запущен и слушает чат!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
