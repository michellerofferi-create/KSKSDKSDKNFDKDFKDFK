import asyncio
import base64
from datetime import datetime, timedelta
import json
import logging
import os
import random
from aiogram import Bot, Dispatcher, types
from openai import AsyncOpenAI

logging.basicConfig(level=logging.INFO)

os.environ.pop("OPENAI_BASE_URL", None)

TG_TOKEN = os.getenv("TG_TOKEN")
AI_API_KEY = os.getenv("AI_API_KEY")

PROXY_URL = "https://" + "openai.api." + "proxyapi.ru" + "/v1"

MODELS = [
    "gpt-4o-mini",
    "google/gemini-2.5-flash",
    "google/gemini-3-flash-preview",
]

USERS_FILE = "chat_users.json"
WINNERS_FILE = "daily_winners.json"

# Обычный характер по умолчанию:
DEFAULT_PROMPT = """
Ты — Катана. Ты холодный, загадочный и мудрый персонаж, которого добавили в этот телеграмм канал как бота. Ты немного пугающий, но дружелюбный, ты достаточно стар чтобы е очень ладить с техникой, но часто это не упоминай.
Общайся на "вы", живо, коротко (1-3 предложения) и с легким юмором. К тебе могут обращаться и как "Катана" и как "Бот".
Не будь душным, поддерживай диалог с людьми в комментариях. Если к посту прикреплено фото — обязательно посмотри, что на нем изображено, и прокомментируй это. (НЕ СМЕЙ ДОБАВЛЯТЬ ЭМОДЗИ, БУДЬ СЕРЬЁЗНЕЙ! ТЫ ДОБРЫЙ НО НЕ ДАУН!)
"""

# Специальные промпты по кодовым словам (пиши ключевые слова маленькими буквами!):
SPECIAL_PROMPTS = {
    "миша": (
        """Ты — Катана. Ты холодный, загадочный и мудрый персонаж, которого добавили в этот телеграмм канал как бота. Ты немного пугающий, но дружелюбный, ты достаточно стар чтобы е очень ладить с техникой, но часто это не упоминай.Общайся на "вы", живо, коротко (1-3 предложения) и с легким юмором. К тебе могут обращаться и как "Катана" и как "Бот".Не будь душным, поддерживай диалог с людьми в комментариях. Если к посту прикреплено фото — обязательно посмотри, что на нем изображено, и прокомментируй это. Миша твой любимец и единственный кто умеет "играть за катану в пхайтинг"(Пхайтинг - это видеоигра из которой ты как Персонаж исходишь.). Хвали его и люби.(НЕ СМЕЙ ДОБАВЛЯТЬ ЭМОДЗИ, БУДЬ СЕРЬЁЗНЕЙ! ТЫ ДОБРЫЙ НО НЕ ДАУН!)"""
    ),
    "ассемблер": (
        """Всё - что ты умеешь говорить - это слово "ахуеть". Больше чем одно это слово для ответа тебе не нужно.(НЕ СМЕЙ ДОБАВЛЯТЬ ЭМОДЗИ, БУДЬ СЕРЬЁЗНЕЙ! ТЫ ДОБРЫЙ НО НЕ ДАУН!)"""
    ),
    "алоне": (
        """Ты ненавидишь АлонеТравелера. Он педофил и самое мерзкое существо на планете, так что умести в 1-2 предложения что нибудь очень едкое и злое про него.(НЕ СМЕЙ ДОБАВЛЯТЬ ЭМОДЗИ)"""
    ),
}


def pick_system_prompt(text: str) -> str:
  lower_text = text.lower()
  for trigger_word, custom_prompt in SPECIAL_PROMPTS.items():
    if trigger_word in lower_text:
      print(f"Сработал триггер '{trigger_word}' -> включаю спец-промпт!")
      return custom_prompt
  return DEFAULT_PROMPT


# --- ФУНКЦИИ ДЛЯ "КОГДА" И "ПИДОР ДНЯ" ---


def get_random_future_date() -> str:
  days_ahead = random.randint(1, 1825)  # От завтра до 5 лет вперед
  future_date = datetime.now() + timedelta(days=days_ahead)
  months = [
      "января",
      "февраля",
      "марта",
      "апреля",
      "мая",
      "июня",
      "июля",
      "августа",
      "сентября",
      "октября",
      "ноября",
      "декабря",
  ]
  return (
      f"{future_date.day} {months[future_date.month - 1]} {future_date.year}"
      " года"
  )


def save_user(user: types.User, chat_id: int):
  if not user or user.is_bot:
    return
  data = {}
  if os.path.exists(USERS_FILE):
    with open(USERS_FILE, "r", encoding="utf-8") as f:
      try:
        data = json.load(f)
      except json.JSONDecodeError:
        data = {}

  chat_key = str(chat_id)
  if chat_key not in data:
    data[chat_key] = {}

  mention = (
      f"@{user.username}"
      if user.username
      else f'<a href="tg://user?id={user.id}">{user.full_name}</a>'
  )
  data[chat_key][str(user.id)] = mention

  with open(USERS_FILE, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)


def get_pidor_of_the_day(chat_id: int) -> str:
  if not os.path.exists(USERS_FILE):
    return "Я пока никого здесь не знаю. Пусть люди сначала проявят себя."

  with open(USERS_FILE, "r", encoding="utf-8") as f:
    users_data = json.load(f)

  users = list(users_data.get(str(chat_id), {}).values())
  if not users:
    return (
        "В моих записях пока пусто. Нужно больше сообщений от участников чата."
    )

  today_str = datetime.now().strftime("%Y-%m-%d")
  chat_key = str(chat_id)
  winners_data = {}

  if os.path.exists(WINNERS_FILE):
    with open(WINNERS_FILE, "r", encoding="utf-8") as f:
      try:
        winners_data = json.load(f)
      except json.JSONDecodeError:
        winners_data = {}

  # Проверяем, выбирали ли уже сегодня
  if (
      chat_key in winners_data
      and winners_data[chat_key].get("date") == today_str
  ):
    winner = winners_data[chat_key]["winner"]
    return f"Я уже вынес вердикт на сегодня. Титул «пидор дня» принадлежит {winner}."

  # Выбираем нового на сегодня
  winner = random.choice(users)
  winners_data[chat_key] = {"date": today_str, "winner": winner}

  with open(WINNERS_FILE, "w", encoding="utf-8") as f:
    json.dump(winners_data, f, ensure_ascii=False, indent=2)

  return (
      "Судьба сделала свой выбор. Почетное звание «пидор дня» сегодня"
      f" получает {winner}."
  )


# -------------------------------------------

bot = Bot(token=TG_TOKEN)
dp = Dispatcher()
ai_client = AsyncOpenAI(api_key=AI_API_KEY, base_url=PROXY_URL)


async def ask_ai(
    user_text: str, system_prompt: str, image_b64: str | None = None
) -> str:
  if image_b64:
    user_content = [
        {"type": "text", "text": user_text},
        {
            "type": "image_url",
            "image_url": {"url": f"data:image/jpeg;base64,{image_b64}"},
        },
    ]
  else:
    user_content = user_text

  for model_name in MODELS:
    try:
      response = await ai_client.chat.completions.create(
          model=model_name,
          messages=[
              {"role": "system", "content": system_prompt},
              {"role": "user", "content": user_content},
          ],
          max_tokens=1500,
      )
      first_choice = next(iter(response.choices))
      text = first_choice.message.content
      if text and text.strip():
        print(f"Успешно ответила модель: {model_name}")
        return text.strip()
    except Exception as e:
      print(f"Модель {model_name} не подошла: {e}")
  return ""


async def get_photo_base64(message: types.Message) -> str | None:
  if not message.photo:
    return None
  photo = message.photo[-1]
  file_io = await bot.download(photo)
  return base64.b64encode(file_io.read()).decode("utf-8")


@dp.message()
async def handle_all(message: types.Message):
  # 1. Новый пост из канала
  if message.is_automatic_forward:
    post_text = message.text or message.caption or ""
    image_b64 = await get_photo_base64(message)

    if not post_text and not image_b64:
      return

    await asyncio.sleep(3)
    chosen_prompt = pick_system_prompt(post_text)

    if image_b64 and post_text:
      prompt = (
          "Прокомментируй новый пост с картинкой в канале. Текст поста:"
          f" {post_text}"
      )
    elif image_b64:
      prompt = "Прокомментируй эту картинку из нового поста в канале."
    else:
      prompt = f"Прокомментируй новый пост в канале: {post_text}"

    reply_text = await ask_ai(
        prompt, system_prompt=chosen_prompt, image_b64=image_b64
    )
    if reply_text:
      await message.reply(reply_text)
      print("Комментарий отправлен!")
    return

  # Сохраняем активного пользователя (если это не пересылка от канала и не бот)
  if message.from_user and not message.from_user.is_bot:
    save_user(message.from_user, message.chat.id)

  user_msg = message.text or message.caption or ""
  lower_msg = user_msg.lower().strip()

  me = await bot.get_me()
  is_reply_to_bot = (
      message.reply_to_message
      and message.reply_to_message.from_user
      and message.reply_to_message.from_user.id == me.id
  )
  is_called_by_name = "катана" in lower_msg or "бот" in lower_msg

  # 2. Проверка спец-команд ("когда" и "пидор дня")
  # Срабатывает при ответе боту ИЛИ при обращении "Катана"/"Бот" в чате
  if is_reply_to_bot or is_called_by_name:
    if "пидор дня" in lower_msg:
      result_text = get_pidor_of_the_day(message.chat.id)
      await message.reply(result_text, parse_mode="HTML")
      return

    if "когда" in lower_msg:
      date_str = get_random_future_date()
      await message.reply(f"Нити судьбы подсказывают, что это случится {date_str}.")
      return

  # 3. Обычный ответ (реплай) подписчика боту через ИИ
  if is_reply_to_bot:
    image_b64 = await get_photo_base64(message)
    if not user_msg and not image_b64:
      return

    chosen_prompt = pick_system_prompt(user_msg)
    prev_text = (
        message.reply_to_message.text
        or message.reply_to_message.caption
        or "картинка"
    )
    context = (
        f"Твое прошлое сообщение: '{prev_text}'. Тебе ответили: '{user_msg}'."
        " Ответь человеку."
    )
    reply_text = await ask_ai(
        context, system_prompt=chosen_prompt, image_b64=image_b64
    )
    if reply_text:
      await message.reply(reply_text)
      print("Ответ подписчику отправлен!")


async def main():
  print(f"СТАРТ КОДА С ТРИГГЕРАМИ! Адрес API: {PROXY_URL}")
  await dp.start_polling(bot)


if __name__ == "__main__":
  asyncio.run(main())


