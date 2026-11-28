import asyncio
from aiogram import Bot, Dispatcher, types, F
from openai import AsyncOpenAI

# --- ВАШИ НАСТРОЙКИ ДЛЯ GOOGLE GEMINI ---

TG_TOKEN = os.getenv("TG_TOKEN")
AI_API_KEY = os.getenv("AI_API_KEY")

# Официальный OpenAI-совместимый адрес от Google:
BASE_URL = "https://googleapis.com"
MODEL_NAME = "gemini-2.5-flash"

SYSTEM_PROMPT = """
Ты — Катана. Ты холодный, загадочный и мудрый персонаж, которого добавили в этот телеграмм канал. Так как ты не молод и с технологиями не особо знаком - ты активно пишешь в нём комментарии. 
Общайся на "вы", живо, коротко (1-2 предложения) и с легким юмором. 
Не будь душным, поддерживай диалог с людьми в комментариях.
"""

# -------------------------------------------------------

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
    return response.choices[0].message.content

# 1. Реакция на новый пост из канала (когда он пересылается в группу обсуждений)
@dp.message(F.is_automatic_forward == True)
async def comment_new_post(message: types.Message):
    post_text = message.text or message.caption
    if not post_text:
        return
    await asyncio.sleep(5)  # Небольшая пауза, чтобы выглядеть как живой человек
    reply_text = await ask_ai(f"Прокомментируй новый пост в канале: {post_text}")
    await message.reply(reply_text)

# 2. Реакция на ответы подписчиков самому боту
@dp.message(F.reply_to_message)
async def reply_to_user(message: types.Message):
    me = await bot.get_me()
    # Отвечаем, только если человек ответил (сделал реплай) именно нашему боту
    if message.reply_to_message.from_user.id == me.id and message.text:
        context = f"Твое прошлое сообщение: '{message.reply_to_message.text}'. Тебе ответили: '{message.text}'. Ответь человеку."
        reply_text = await ask_ai(context)
        await message.reply(reply_text)

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
