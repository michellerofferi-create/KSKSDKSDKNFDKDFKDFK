import asyncio
import base64
from datetime import datetime, timedelta
import html
import json
import logging
import os
import random
import re
from aiogram import Bot, Dispatcher, types
from openai import AsyncOpenAI

USERS_FILE = "chat_users.json"
WINNERS_FILE = "daily_winners.json"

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

        if reply_text:
          await message.reply(reply_text)
          print("Комментарий отправлен!")
        return

    # 2. Ответ (реплай) подписчика боту
    me = await bot.get_me()

    # Сохраняем участника в базу
    if message.from_user:
      save_user(message.from_user, message.chat.id)

    user_msg = message.text or message.caption or ""
    lower_msg = user_msg.lower().strip()
    stripped_cmd = re.sub(r"^(катана|бот)[,\s!]*", "", lower_msg).strip()

    # Команды бота БЕЗ ИИ
    if "пидор дня" in stripped_cmd:
      result_text = get_pidor_of_the_day(message.chat.id)
      await message.reply(result_text, parse_mode="HTML")
      return

    if stripped_cmd.startswith("когда"):
      result_text = build_when_reply(user_msg)
      await message.reply(result_text, parse_mode="HTML")
      return

    if stripped_cmd.startswith("кто"):
      result_text = build_who_reply(user_msg, message.chat.id)
      await message.reply(result_text, parse_mode="HTML")
      return
