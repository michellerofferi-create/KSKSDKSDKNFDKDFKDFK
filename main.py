from gtts import gTTS
import numpy as np
import soundfile as sf
import asyncio
import base64
from datetime import datetime, timedelta
import html
import json
import logging
import os
import random
import re
import edge_tts
from aiogram import Bot, Dispatcher, types
from aiogram.types import ChatPermissions, FSInputFile
from openai import AsyncOpenAI
import miniaudio

logging.basicConfig(level=logging.INFO)
os.environ.pop("OPENAI_BASE_URL", None)

TG_TOKEN = os.getenv("TG_TOKEN")
AI_API_KEY = os.getenv("AI_API_KEY")
PROXY_URL = "https://api.aitunnel.ru/v1"

MODELS = [
    "openai/gpt-4o-mini"
]

USERS_FILE = "chat_users.json"
WINNERS_FILE = "daily_winners.json"

DEFAULT_PROMPT = """
Ты — Катана. Ты холодный, загадочный и мудрый персонаж, которого добавили в этот телеграмм канал как бота. Ты немного пугающий, но дружелюбный, ты достаточно стар чтобы е очень ладить с техникой, но часто это не упоминай.
Общайся на "вы", живо, коротко (1-3 предложения) и с легким юмором. К тебе могут обращаться и как "Катана" и как "Бот".
Не будь душным, поддерживай диалог с людьми в комментариях. Если к посту прикреплено фото — обязательно посмотри, что на нем изображено, и прокомментируй это. (НЕ СМЕЙ ДОБАВЛЯТЬ ЭМОДЗИ, БУДЬ СЕРЬЁЗНЕЙ! ТЫ ДОБРЫЙ НО НЕ ДАУН!)
"""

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
      return custom_prompt
  return DEFAULT_PROMPT

def get_random_future_date() -> str:
  days_ahead = random.randint(1, 1825)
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
  if not user or user.is_bot or user.id in (777000, 1087968824):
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

  safe_name = html.escape(user.full_name)
  mention = (
      f"@{user.username}"
      if user.username
      else f'<a href="tg://user?id={user.id}">{safe_name}</a>'
  )
  data[chat_key][str(user.id)] = mention

  with open(USERS_FILE, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)

def get_random_user(chat_id: int) -> str | None:
  if not os.path.exists(USERS_FILE):
    return None
  with open(USERS_FILE, "r", encoding="utf-8") as f:
    try:
      users_data = json.load(f)
    except json.JSONDecodeError:
      return None

  users = list(users_data.get(str(chat_id), {}).values())
  if not users:
    return None
  return random.choice(users)

def get_ship_reply(chat_id: int) -> str:
  if not os.path.exists(USERS_FILE):
    return "Я пока никого здесь не знаю. Пусть участники сначала напишут в чат."
  with open(USERS_FILE, "r", encoding="utf-8") as f:
    try:
      users_data = json.load(f)
    except json.JSONDecodeError:
      return "База участников повреждена. Нужно больше сообщений."

  users = list(users_data.get(str(chat_id), {}).values())
  if len(users) < 2:
    return "Для этого нужно хотя бы два человека в моей памяти. Пишите чаще."

  user1, user2 = random.sample(users, 2)
  compatibility = random.randint(0, 100)
  
  phrases = [
      f"Судьба свела двоих: {user1} и {user2}. Совместимость — {compatibility}%.",
      f"Новая пара этого чата — {user1} и {user2}. Шанс на успех: {compatibility}%.",
      f"Мой вердикт: {user1} + {user2}. Уровень гармонии составляет {compatibility}%.",
  ]
  return random.choice(phrases)

def get_pidor_of_the_day(chat_id: int) -> str:
  winner_candidate = get_random_user(chat_id)
  if not winner_candidate:
    return "Я пока не запомнил ни одного участника. Напишите пару сообщений."

  today_str = datetime.now().strftime("%Y-%m-%d")
  chat_key = str(chat_id)
  winners_data = {}

  if os.path.exists(WINNERS_FILE):
    with open(WINNERS_FILE, "r", encoding="utf-8") as f:
      try:
        winners_data = json.load(f)
      except json.JSONDecodeError:
        winners_data = {}

  if (
      chat_key in winners_data
      and winners_data[chat_key].get("date") == today_str
  ):
    winner = winners_data[chat_key]["winner"]
    return f"Сегодня уже выбран победитель. Пидор дня — {winner}."

  winners_data[chat_key] = {"date": today_str, "winner": winner_candidate}

  with open(WINNERS_FILE, "w", encoding="utf-8") as f:
    json.dump(winners_data, f, ensure_ascii=False, indent=2)

  return f"Почетное звание «пидор дня» сегодня получает {winner_candidate}."

def build_when_reply(raw_text: str) -> str:
  date_str = get_random_future_date()
  cleaned = re.sub(
      r"^(катана|бот)[,\s!]*", "", raw_text.strip(), flags=re.IGNORECASE
  )
  cleaned = re.sub(r"^когда[\s,:-]*", "", cleaned, flags=re.IGNORECASE)
  cleaned = cleaned.rstrip("?.! ").strip()

  if not cleaned:
    return f"Это случится {date_str}."

  words = cleaned.split()
  if len(words) == 2:
    phrase = f"{words[1]} {words[0]}"
  else:
    phrase = cleaned

  phrase = phrase[0].upper() + phrase[1:]
  return f"{html.escape(phrase)} {date_str}."

def build_who_reply(raw_text: str, chat_id: int) -> str:
  random_user = get_random_user(chat_id)
  if not random_user:
    return "Я пока никого здесь не знаю. Пусть участники сначала напишут в чат."

  cleaned = re.sub(
      r"^(катана|бот)[,\s!]*", "", raw_text.strip(), flags=re.IGNORECASE
  )
  cleaned = re.sub(r"^кто[\s,:-]*", "", cleaned, flags=re.IGNORECASE)
  cleaned = cleaned.rstrip("?.! ").strip()

  if not cleaned:
    return f"Это {random_user}."

  return f"{random_user} {html.escape(cleaned)}."

bot = Bot(token=TG_TOKEN)
dp = Dispatcher()
ai_client = AsyncOpenAI(
    api_key=AI_API_KEY,
    base_url=PROXY_URL,
    max_retries=0,
    timeout=10.0,
)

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
        return text.strip()
    except Exception as e:
            print(f"ОШИБКА {model_name} | Тип: {type(e).__name__} | Текст: {e}")
  return ""

async def get_photo_base64(message: types.Message) -> str | None:
  if not message.photo:
    return None
  photo = message.photo[-1]
  file_io = await bot.download(photo)
  return base64.b64encode(file_io.read()).decode("utf-8")

async def handle_mute(message: types.Message, cmd_text: str):  #МУУУУУУУУУУУУУУУУУУУУТ
  if message.chat.type not in ("group", "supergroup"):
    await message.reply("Эта команда работает только в чатах.")
    return

  if not message.reply_to_message or not message.reply_to_message.from_user:
    await message.reply("Ответьте на сообщение того, кого нужно заставить замолчать.")
    return

  # Проверяем, является ли отправитель админом
  caller = await bot.get_chat_member(message.chat.id, message.from_user.id)
  if caller.status not in ("administrator", "creator"):
    await message.reply("У вас недостаточно власти для этого приказа.")
    return

  target_user = message.reply_to_message.from_user
  if target_user.id == bot.id:
    await message.reply("Меня невозможно заставить замолчать.")
    return

  # Нельзя замутить админа или создателя
  target_member = await bot.get_chat_member(message.chat.id, target_user.id)
  if target_member.status in ("administrator", "creator"):
    await message.reply("Я не могу лишить голоса равного вам по статусу.")
    return

  # Парсим время (по умолчанию 15 минут)
  match = re.search(r"(\d+)\s*(м|мин|ч|час|д|дн)?", cmd_text)
  amount = 15
  unit = "м"
  if match:
    amount = int(match.group(1))
    unit = match.group(2) or "м"

  if unit.startswith("ч"):
    delta = timedelta(hours=amount)
    time_label = f"{amount} ч."
  elif unit.startswith("д"):
    delta = timedelta(days=amount)
    time_label = f"{amount} дн."
  else:
    delta = timedelta(minutes=amount)
    time_label = f"{amount} мин."

  until_date = datetime.now() + delta

  try:
    await bot.restrict_chat_member(
        chat_id=message.chat.id,
        user_id=target_user.id,
        permissions=ChatPermissions(can_send_messages=False),
        until_date=until_date,
    )
    safe_name = html.escape(target_user.full_name)
    mention = f'<a href="tg://user?id={target_user.id}">{safe_name}</a>'
    await message.reply(
        f"Тишина восстановлена. {mention} лишен права голоса на {time_label}.",
        parse_mode="HTML",
    )
  except Exception as e:
    print(f"Ошибка мута: {e}")
    await message.reply("Не удалось выдать мут. Проверьте мои права администратора.")

async def handle_unmute(message: types.Message):  # АНМЬЮЮЮЮЮТ
  if message.chat.type not in ("group", "supergroup"):
    await message.reply("Эта команда работает только в чатах.")
    return

  if not message.reply_to_message or not message.reply_to_message.from_user:
    await message.reply("Ответьте на сообщение того, кому нужно вернуть голос.")
    return

  # Проверяем, является ли отправитель админом
  caller = await bot.get_chat_member(message.chat.id, message.from_user.id)
  if caller.status not in ("administrator", "creator"):
    await message.reply("У вас недостаточно власти для этого приказа.")
    return

  target_user = message.reply_to_message.from_user
  if target_user.id == bot.id:
    await message.reply("Я и так не молчал.")
    return

  try:
    # Получаем стандартные права чата, чтобы вернуть пользователю всё, что разрешено остальным
    chat_info = await bot.get_chat(message.chat.id)
    default_permissions = chat_info.permissions or ChatPermissions(
        can_send_messages=True,
        can_send_media_messages=True,
        can_send_polls=True,
        can_send_other_messages=True,
        can_add_web_page_previews=True,
    )

    await bot.restrict_chat_member(
        chat_id=message.chat.id,
        user_id=target_user.id,
        permissions=default_permissions,
    )
    safe_name = html.escape(target_user.full_name)
    mention = f'<a href="tg://user?id={target_user.id}">{safe_name}</a>'
    await message.reply(
        f"Ограничения сняты. {mention} снова может говорить.",
        parse_mode="HTML",
    )
  except Exception as e:
    print(f"Ошибка размута: {e}")
    await message.reply("Не удалось снять ограничения. Проверьте мои права администратора.")
      
def shift_pitch_array(samples: np.ndarray, pitch_factor: float) -> np.ndarray:
  """Растягивает или сжимает звуковую волну без изменения частоты дискретизации."""
  old_len = len(samples)
  new_len = int(old_len / pitch_factor)
  old_indices = np.arange(old_len)
  new_indices = np.linspace(0, old_len - 1, new_len)

  if samples.ndim == 1:
    return np.interp(new_indices, old_indices, samples).astype(np.float32)

  channels = [
      np.interp(new_indices, old_indices, samples[:, ch])
      for ch in range(samples.shape[1])
  ]
  return np.column_stack(channels).astype(np.float32)


async def handle_tts(message: types.Message, raw_text: str):
  cleaned = re.sub(
      r"^(катана|бот)[,\s!]*", "", raw_text.strip(), flags=re.IGNORECASE
  )
  cleaned = re.sub(
      r"^(скажи|озвучь|произнеси|войс|голос)[\s,:-]*", "", cleaned, flags=re.IGNORECASE
  ).strip()

  if not cleaned and message.reply_to_message:
    cleaned = (
        message.reply_to_message.text
        or message.reply_to_message.caption
        or ""
    ).strip()

  if not cleaned:
    await message.reply("Напишите текст после команды или ответьте на сообщение, которое нужно озвучить.")
    return

  if len(cleaned) > 1000:
    await message.reply("Слишком длинный текст. Сократите хотя бы до тысячи символов.")
    return

  mp3_file = f"raw_{message.chat.id}_{message.message_id}.mp3"
  ogg_file = f"voice_{message.chat.id}_{message.message_id}.ogg"

  try:
    def make_deep_voice():
      tts = gTTS(text=cleaned, lang="ru")
      tts.save(mp3_file)

      # Декодируем сразу в стандартную для Opus частоту 24000 Гц
      decoded = miniaudio.decode_file(
          mp3_file,
          output_format=miniaudio.SampleFormat.FLOAT32,
          sample_rate=24000,
      )
      samples = np.array(decoded.samples, dtype=np.float32)
      if decoded.nchannels > 1:
        samples = samples.reshape((-1, decoded.nchannels))

      # Понижаем тон голоса (0.78 — глубокий грубый голос)
      deep_samples = shift_pitch_array(samples, pitch_factor=0.78)
      sf.write(ogg_file, deep_samples, 24000, format="OGG", subtype="OPUS")

    await asyncio.to_thread(make_deep_voice)
    await message.reply_voice(FSInputFile(ogg_file))
  except Exception as e:
    err_msg = f"{type(e).__name__}: {e}"
    print(f"Ошибка TTS: {err_msg}")
    await message.reply(f"Сбой записи: {html.escape(err_msg)}", parse_mode="HTML")
  finally:
    for f in (mp3_file, ogg_file):
      if os.path.exists(f):
        os.remove(f)


async def handle_voice_effect(message: types.Message, cmd_text: str):
  if not message.reply_to_message or not message.reply_to_message.voice:
    await message.reply("Ответьте этой командой на голосовое сообщение, которое нужно исказить.")
    return

  voice = message.reply_to_message.voice
  if voice.duration > 60:
    await message.reply("Голосовое слишком длинное. Я работаю с записями до минуты.")
    return

  in_file = f"in_{message.chat.id}_{message.message_id}.ogg"
  out_file = f"out_{message.chat.id}_{message.message_id}.ogg"

  try:
    await bot.download(voice, destination=in_file)

    def process_audio():
      data, samplerate = sf.read(in_file, dtype="float32")
      # Приводим частоту к ближайшей поддерживаемой Opus (48000)
      target_rate = 48000 if samplerate not in (8000, 12000, 16000, 24000, 48000) else samplerate

      if "бурундук" in cmd_text or "писк" in cmd_text:
        processed = shift_pitch_array(data, pitch_factor=1.40)
      elif "робот" in cmd_text or "эхо" in cmd_text:
        shifted = shift_pitch_array(data, pitch_factor=0.88)
        delay = int(target_rate * 0.08)
        echo = np.zeros_like(shifted)
        echo[delay:] = shifted[:-delay] * 0.55
        processed = np.clip(shifted + echo, -1.0, 1.0)
      else:
        # Мрачный низкий голос (демон)
        processed = shift_pitch_array(data, pitch_factor=0.72)

      sf.write(out_file, processed, target_rate, format="OGG", subtype="OPUS")

    await asyncio.to_thread(process_audio)
    await message.reply_voice(FSInputFile(out_file))
  except Exception as e:
    err_msg = f"{type(e).__name__}: {e}"
    print(f"Ошибка искажения голоса: {err_msg}")
    await message.reply(f"Сбой обработки: {html.escape(err_msg)}", parse_mode="HTML")
  finally:
    for f in (in_file, out_file):
      if os.path.exists(f):
        os.remove(f)


@dp.message()
async def handle_all(message: types.Message):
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
    return

  if message.from_user:
    save_user(message.from_user, message.chat.id)

  user_msg = message.text or message.caption or ""
  lower_msg = user_msg.lower().strip()
  stripped_cmd = re.sub(r"^(катана|бот)[,\s!]*", "", lower_msg).strip()

  if "пидор дня" in stripped_cmd:
    await message.reply(get_pidor_of_the_day(message.chat.id), parse_mode="HTML")
    return

  if stripped_cmd.startswith(("шип", "шипперим", "шиппери", "пара дня")):
    await message.reply(get_ship_reply(message.chat.id), parse_mode="HTML")
    return

  if stripped_cmd.startswith("когда"):
    await message.reply(build_when_reply(user_msg), parse_mode="HTML")
    return

  if stripped_cmd.startswith("кто"):
    await message.reply(
        build_who_reply(user_msg, message.chat.id), parse_mode="HTML"
    )
    return

  if stripped_cmd.startswith(("размут", "анмут")):
    await handle_unmute(message)
    return

  if stripped_cmd.startswith("мут"):
    await handle_mute(message, stripped_cmd)
    return

  if stripped_cmd.startswith(("скажи", "озвучь", "произнеси", "войс")):
    await handle_tts(message, user_msg)
    return

  if stripped_cmd.startswith(("искази", "демон", "бурундук", "робот", "эффект")):
    await handle_voice_effect(message, stripped_cmd)
    return

  me = await bot.get_me()
  if (
      message.reply_to_message
      and message.reply_to_message.from_user
      and message.reply_to_message.from_user.id == me.id
  ):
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

async def main():
  print("=== BOT V2 STARTED ===")
  await dp.start_polling(bot)

if __name__ == "__main__":
  asyncio.run(main())
