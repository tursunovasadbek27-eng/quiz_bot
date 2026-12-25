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
    PollAnswer,
)

BOT_TOKEN = os.getenv("BOT_TOKEN", "9200661769:AAEw9elPr7YI5yFr64BYFEhhUUbzvQbu-KY")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()


def load_tests(filename: str):
    with open(filename, "r", encoding="utf-8") as f:
        return json.load(f)


chat_data = {}
poll_info = {}  # poll_id -> {"chat_id": int, "correct_option_id": int}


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
            [InlineKeyboardButton(text="🏁 Natijani ko‘rish / Tugatish", callback_data="finish_quiz")],
            [InlineKeyboardButton(text="🔄 Fanni almashtirish", callback_data="change_subj")],
        ]
    )


def format_results(state: dict) -> str:
    scores = state.get("scores", {})
    names = state.get("names", {})
    total_answered = state.get("index", 0) + 1
    total_questions = len(state.get("tests", []))

    if not scores:
        return (
            f"🏁 <b>{state['name']}</b> bo‘yicha test yakunlandi.\n"
            f"Hali hech kim javob bermagan."
        )

    sorted_users = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    medals = ["🥇", "🥈", "🥉"]
    lines = [
        f"🏆 <b>{state['name']} — yakuniy natijalar!</b>",
        f"Berilgan savollar: {min(total_answered, total_questions)}/{total_questions}\n",
    ]
    for i, (user_id, score) in enumerate(sorted_users):
        medal = medals[i] if i < 3 else f"{i + 1}."
        name = names.get(user_id, "Foydalanuvchi")
        lines.append(f"{medal} <b>{name}</b> — {score} ta to‘g‘ri")

    return "\n".join(lines)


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
        "scores": {},  # user_id -> to'g'ri javoblar soni
        "names": {},   # user_id -> ism
    }

    await callback.answer()
    await callback.message.answer(
        f"✅ <b>{subj_name}</b> boshlandi! Jami {len(tests)} ta savol.\n"
        f"Test oxirida kim nechta to‘g‘ri topgani reytingda chiqadi.",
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
            format_results(state) + "\n\nYana boshlash uchun /test yozing.",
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

        poll_msg = await bot.send_poll(
            chat_id=chat_id,
            question=question_text[:300],
            options=[str(opt)[:100] for opt in options],
            type="quiz",
            correct_option_id=correct_option_id,
            is_anonymous=False,
            reply_markup=next_button(),
        )

        # Savolning to'g'ri javobini saqlab qo'yamiz
        poll_info[poll_msg.poll.id] = {
            "chat_id": chat_id,
            "correct_option_id": correct_option_id,
        }
    except Exception as e:
        await bot.send_message(chat_id, f"❌ Xatolik: {e}")


@dp.poll_answer()
async def handle_poll_answer(poll_answer: PollAnswer):
    info = poll_info.get(poll_answer.poll_id)
    if not info:
        return

    chat_id = info["chat_id"]
    state = chat_data.get(chat_id)
    if not state:
        return

    user = poll_answer.user
    user_id = user.id
    full_name = user.full_name or user.first_name or "Ishtirokchi"

    state["names"][user_id] = full_name
    if user_id not in state["scores"]:
        state["scores"][user_id] = 0

    if poll_answer.option_ids and poll_answer.option_ids[0] == info["correct_option_id"]:
        state["scores"][user_id] += 1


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


@dp.callback_query(F.data == "finish_quiz")
async def finish_quiz_callback(callback: CallbackQuery):
    chat_id = callback.message.chat.id
    state = chat_data.get(chat_id)
    if not state:
        await callback.answer("Faol test yo‘q.", show_alert=True)
        return

    await callback.answer()
    await bot.send_message(
        chat_id,
        format_results(state) + "\n\nYana boshlash uchun /test yozing.",
        parse_mode="HTML",
        reply_markup=subjects_menu(),
    )
    del chat_data[chat_id]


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
