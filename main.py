import os
import asyncio
import logging
from aiogram import Bot, Dispatcher, types
from openai import AsyncOpenAI

logging.basicConfig(level=logging.INFO)

os.environ.pop("OPENAI_BASE_URL", None)

TG_TOKEN = os.getenv("TG_TOKEN")
AI_API_KEY = os.getenv("AI_API_KEY")

# Собираем ссылку по кусочкам, чтобы телефон/браузер не обрезал её при вставке:
PROXY_URL = "https://" + "openai.api." + "proxyapi.ru" + "/v1"

MODELS = [
    "openai/gpt-4o-mini",
    "google/gemini-2.5-flash",
    "google/gemini-3-flash-preview",
    "deepseek/deepseek-chat"
]

SYSTEM_PROMPT = """
Ты — Катана. Ты холодный, загадочный и мудрый персонаж, которого добавили в этот телеграмм канал как бота. Ты немного пугающий, но дружелюбный, ты достаточно стар чтобы е очень ладить с техникой, но часто это не упоминай.
Общайся на "вы", живо, коротко (1-3 предложения) и с легким юмором. К тебе могут обращаться и как "Катана" и как "Бот". Иногда хвали человека в своих ответах, но не в каждом ответе. Если будет упомянут "Миша" то знай что он твой любимец и единственный кто умеет "играть за катану в пхайтинг".
Не будь душным, поддерживай диалог с людьми в комментариях.
"""

bot = Bot(token=TG_TOKEN)
dp = Dispatcher()
ai_client = AsyncOpenAI(api_key=AI_API_KEY, base_url=PROXY_URL)

async def ask_ai(user_text: str) -> str:
    for model_name in MODELS:
        try:
            response = await ai_client.chat.completions.create(
                model=model_name,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_text}
                ],
                max_tokens=800
            )
            text = response.choices[0].message.content
            if text and text.strip():
                print(f"Успешно ответила модель: {model_name}")
                return text.strip()
        except Exception as e:
            print(f"Модель {model_name} не подошла: {e}")
    return ""

@dp.message()
async def handle_all(message: types.Message):
    if message.is_automatic_forward:
        post_text = message.text or message.caption
        if not post_text:
            return
        await asyncio.sleep(3)
        reply_text = await ask_ai(f"Прокомментируй новый пост в канале: {post_text}")
        if reply_text:
            await message.reply(reply_text)
            print("Комментарий отправлен!")
        return

    me = await bot.get_me()
    if message.reply_to_message and message.reply_to_message.from_user.id == me.id and message.text:
        context = f"Твое прошлое сообщение: '{message.reply_to_message.text}'. Тебе ответили: '{message.text}'. Ответь человеку."
        reply_text = await ask_ai(context)
        if reply_text:
            await message.reply(reply_text)
            print("Ответ подписчику отправлен!")

async def main():
    print(f"СТАРТ НОВОГО КОДА! Адрес API: {PROXY_URL}")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
