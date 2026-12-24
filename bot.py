import asyncio
import json
import os
import random
from aiohttp import web
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.types import PollAnswer

# Render Environment dan oladi (yoki qo'shtirnoq ichiga o'zing qo'yishing mumkin)
BOT_TOKEN = os.getenv("BOT_TOKEN", "9200661769:AAFNknSESytD0By6SwvPd-axOKKg6xYREIY")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# tests.json faylini o'qish
with open("tests.json", "r", encoding="utf-8") as f:
    TESTS = json.load(f)

user_state = {}


async def send_question(user_id: int):
    state = user_state.get(user_id)
    if not state:
        return

    index = state["index"]
    if index >= len(state["questions"]):
        score = state["score"]
        total = len(state["questions"])
        await bot.send_message(
            user_id,
            f"🏁 Test yakunlandi!\n\n"
            f"✅ To‘g‘ri javoblar: {score} / {total}"
        )
        del user_state[user_id]
        return

    q = state["questions"][index]

    # Variantlarni har safar tasodifiy aralashtirish
    correct_text = q["options"][q["correct_option_id"]]
    shuffled_options = q["options"].copy()
    random.shuffle(shuffled_options)
    new_correct_id = shuffled_options.index(correct_text)

    state["current_correct_id"] = new_correct_id

    msg = await bot.send_poll(
        chat_id=user_id,
        question=f"{index + 1}/{len(state['questions'])}. {q['question']}"[:300],
        options=[opt[:100] for opt in shuffled_options],
        type="quiz",
        correct_option_id=new_correct_id,
        is_anonymous=False,
    )
    state["last_poll_id"] = msg.poll.id


@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    user_id = message.from_user.id

    questions_copy = TESTS.copy()
    random.shuffle(questions_copy)

    user_state[user_id] = {
        "questions": questions_copy,
        "index": 0,
        "score": 0,
        "last_poll_id": None,
        "current_correct_id": None,
    }
    await message.answer("Salom! Quiz test boshlanmoqda. Omad!")
    await send_question(user_id)


@dp.poll_answer()
async def handle_poll_answer(poll_answer: PollAnswer):
    user_id = poll_answer.user.id
    state = user_state.get(user_id)

    if not state or poll_answer.poll_id != state["last_poll_id"]:
        return

    chosen_option = poll_answer.option_ids[0] if poll_answer.option_ids else None

    if chosen_option == state["current_correct_id"]:
        state["score"] += 1

    state["index"] += 1
    await send_question(user_id)


# Render uxlab qolmasligi uchun kichik web-server (ping)
async def handle_ping(request):
    return web.Response(text="Bot ishlayapti!")


async def start_web_server():
    app = web.Application()
    app.router.add_get("/", handle_ping)
    app.router.add_head("/", handle_ping)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.environ.get("PORT", 8080))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()


async def main():
    print("Web server va Quiz bot ishga tushmoqda...")
    await start_web_server()
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
