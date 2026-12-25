import asyncio
import json
import os
import random
from aiohttp import web
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    CallbackQuery,
)

BOT_TOKEN = os.getenv("BOT_TOKEN", "9200661769:AAEw9elPr7YI5yFr64BYFEhhUUbzvQbu-KY")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()


def load_tests(filename: str):
    with open(filename, "r", encoding="utf-8") as f:
        return json.load(f)


chat_data = {}


def subjects_menu():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📚 1-fan (tests.json)", callback_data="subj_tests")],
            [InlineKeyboardButton(text="🏛 O‘zbekiston tarixi", callback_data="subj_tarix")],
        ]
    )


def next_button():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="➡️ Keyingi savol", callback_data="next_q")],
            [InlineKeyboardButton(text="🔄 Fanni almashtirish", callback_data="change_subj")],
        ]
    )


@dp.message(CommandStart())
@dp.message(Command("test"))
async def cmd_start(message: types.Message):
    await message.answer(
        "Qaysi fandan test ishlamoqchisiz? Tanlang:",
        reply_markup=subjects_menu(),
    )


@dp.callback_query(F.data == "change_subj")
async def change_subject_callback(callback: CallbackQuery):
    await callback.answer()
    await callback.message.answer(
        "Qaysi fandan test ishlamoqchisiz? Tanlang:",
        reply_markup=subjects_menu(),
    )


@dp.callback_query(F.data.in_(["subj_tests", "subj_tarix"]))
async def start_subject_quiz(callback: CallbackQuery):
    chat_id = callback.message.chat.id
    if callback.data == "subj_tarix":
        filename = "tarix.json"
        subj_name = "O‘zbekistonning eng yangi tarixi"
    else:
        filename = "tests.json"
        subj_name = "1-fan"

    try:
        tests = load_tests(filename)
    except FileNotFoundError:
        await callback.answer(f"❌ {filename} fayli topilmadi!", show_alert=True)
        return
    except Exception as e:
        await callback.message.answer(f"❌ {filename} faylini o‘qishda xatolik: {e}")
        await callback.answer()
        return

    random.shuffle(tests)
    chat_data[chat_id] = {
        "tests": tests,
        "index": 0,
        "name": subj_name,
    }

    await callback.answer()
    await callback.message.answer(
        f"✅ <b>{subj_name}</b> boshlandi! Jami {len(tests)} ta savol.\n"
        f"Keyingi savolga o‘tish uchun pastdagi tugmani bosing.",
        parse_mode="HTML",
    )
    await send_next_question(chat_id)


async def send_next_question(chat_id: int):
    state = chat_data.get(chat_id)
    if not state:
        return

    idx = state["index"]
    tests = state["tests"]

    if idx >= len(tests):
        await bot.send_message(
            chat_id,
            f"✅ <b>{state['name']}</b> bo‘yicha barcha test savollari yakunlandi!\n"
            f"Yana boshlash uchun /test yozing.",
            parse_mode="HTML",
            reply_markup=subjects_menu(),
        )
        del chat_data[chat_id]
        return

    try:
        q = tests[idx]
        question_text = f"{idx + 1}/{len(tests)}. {q['question']}"
        options = q["options"][:]

        if "correct" in q:
            correct_val = q["correct"]
        elif "correct_option_id" in q:
            correct_val = q["correct_option_id"]
        elif "answer" in q:
            correct_val = q["answer"]
        else:
            await bot.send_message(
                chat_id,
                f"❌ JSON formati noma'lum. Kalitlar: {list(q.keys())}",
            )
            return

        correct_text = options[correct_val] if isinstance(correct_val, int) else correct_val
        random.shuffle(options)
        correct_option_id = options.index(correct_text)

        await bot.send_poll(
            chat_id=chat_id,
            question=question_text[:300],
            options=[str(opt)[:100] for opt in options],
            type="quiz",
            correct_option_id=correct_option_id,
            is_anonymous=False,
            reply_markup=next_button(),
        )
    except Exception as e:
        await bot.send_message(chat_id, f"❌ Xatolik: {e}")


@dp.callback_query(F.data == "next_q")
async def next_question_callback(callback: CallbackQuery):
    chat_id = callback.message.chat.id
    state = chat_data.get(chat_id)
    if not state:
        await callback.answer("Faol test yo‘q. /test yozib boshlang!", show_alert=True)
        return

    state["index"] += 1
    await callback.answer()
    await send_next_question(chat_id)


async def handle_ping(request):
    return web.Response(text="Bot ishlayapti!")


async def start_web_server():
    app = web.Application()
    app.router.add_get("/", handle_ping)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.environ.get("PORT", 10000))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()


async def main():
    print("Web server va Quiz bot ishga tushmoqda...")
    await start_web_server()
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
