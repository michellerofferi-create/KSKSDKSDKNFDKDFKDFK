import os
import asyncio
import logging
from aiogram import Bot, Dispatcher, types, F
from google import genai
from google.genai import types as genai_types

logging.basicConfig(level=logging.INFO)

TG_TOKEN = os.getenv("TG_TOKEN")
AI_API_KEY = os.getenv("AI_API_KEY")

SYSTEM_PROMPT = """
Ты — постоянный подписчик и веселый комментатор этого Telegram-канала. 
Общайся на "ты", живо, коротко (1-2 предложения) и с легким юмором. 
Не будь душным, поддерживай диалог с людьми в комментариях.
"""

bot = Bot(token=TG_TOKEN)
dp = Dispatcher()
ai_client = genai.Client(vertexai=True, api_key=AI_API_KEY)

async def ask_ai(user_text: str) -> str:
    # Запускаем запрос к Gemini в отдельном потоке, чтобы не тормозить бота
    response = await asyncio.to_thread(
        ai_client.models.generate_content,
        model="gemini-2.5-flash",
        contents=user_text,
        config=genai_types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            max_output_tokens=150,
        )
    )
    return response.text

@dp.message(F.is_automatic_forward == True)
async def comment_new_post(message: types.Message):
    post_text = message.text or message.caption
    print(f"Вижу новый пост! Текст: {post_text}")
    if not post_text:
        return
    await asyncio.sleep(3)
    reply_text = await ask_ai(f"Прокомментируй новый пост в канале: {post_text}")
    await message.reply(reply_text)
    print("Комментарий успешно отправлен!")

@dp.message(F.reply_to_message)
async def reply_to_user(message: types.Message):
    me = await bot.get_me()
    if message.reply_to_message.from_user.id == me.id and message.text:
        print(f"Мне ответили: {message.text}")
        context = f"Твое прошлое сообщение: '{message.reply_to_message.text}'. Тебе ответили: '{message.text}'. Ответь человеку."
        reply_text = await ask_ai(context)
        await message.reply(reply_text)

async def main():
    print("Бот успешно запущен и слушает чат!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
