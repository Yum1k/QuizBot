# bot/handlers.py
from aiogram import types, F, Router
from aiogram.filters import Command
from aiogram.utils.keyboard import ReplyKeyboardBuilder, InlineKeyboardBuilder
from data.quiz_data import quiz_data
from db.database import (
    get_quiz_index,
    update_quiz_index,
    get_selected_theme,
    update_selected_theme,
    get_correct_count,
    update_correct_count,
    update_user_result,
    get_top_players,
    get_question,
    update_question_order
)
from bot.keyboards import (
    generate_options_keyboard,
    get_theme_keyboard,
    get_restart_keyboard
)

router = Router()



@router.message(Command("start"))
async def cmd_start(message: types.Message):
    builder = ReplyKeyboardBuilder()
    builder.add(
        types.KeyboardButton(text="Начать игру"),
        types.KeyboardButton(text="📊 Статистика")
    )
    builder.adjust(2)  # 2 кнопки в ряд
    await message.answer(
        "👋 Добро пожаловать в квиз!\nВыбери действие:",
        reply_markup=builder.as_markup(resize_keyboard=True)
    )


@router.message(F.text == "Начать игру")
@router.message(Command("quiz"))
async def cmd_quiz(message: types.Message):
    await message.answer("📚 Выбери тему квиза:", reply_markup=get_theme_keyboard())


@router.callback_query(F.data.startswith("theme_"))
async def select_theme(callback: types.CallbackQuery):
    theme = callback.data.split("_")[1]  # "theme_python" → "python"
    user_id = callback.from_user.id
    
    # Сбрасываем всё состояние
    await update_selected_theme(user_id, theme)
    await update_quiz_index(user_id, 0)
    await update_correct_count(user_id, 0)
    
    await update_question_order(user_id, None)  # ← Сбрасываем порядок, чтобы создать новый

    await callback.bot.edit_message_reply_markup(
        chat_id=callback.from_user.id,
        message_id=callback.message.message_id,
        reply_markup=None
    )

    await callback.message.answer(f"✅ Тема выбрана: {theme.capitalize()}. Начинаем квиз!")
    await get_question(callback.message, callback.from_user.id)


@router.callback_query(F.data.startswith("right_answer_"))
async def right_answer(callback: types.CallbackQuery):
    # Извлекаем текст ответа
    selected_option = callback.data.split("right_answer_", 1)[1]

    # Удаляем клавиатуру
    await callback.bot.edit_message_reply_markup(
        chat_id=callback.from_user.id,
        message_id=callback.message.message_id,
        reply_markup=None
    )

    # Показываем что выбрал пользователь
    await callback.message.answer(f"🧑‍💻 Вы ответили: **{selected_option}**", parse_mode="Markdown")

    # Подтверждаем, что ответ верный
    await callback.message.answer("✅ Верно!")

    # Увеличиваем счётчик правильных ответов
    current_correct = await get_correct_count(callback.from_user.id)
    await update_correct_count(callback.from_user.id, current_correct + 1)

    # Обновляем индекс вопроса
    current_question_index = await get_quiz_index(callback.from_user.id)
    current_question_index += 1
    await update_quiz_index(callback.from_user.id, current_question_index)

    # Следующий вопрос или конец
    selected_theme = await get_selected_theme(callback.from_user.id)
    questions = quiz_data.get(selected_theme, [])
    if current_question_index < len(questions):
        await get_question(callback.message, callback.from_user.id)
    else:
        final_score = await get_correct_count(callback.from_user.id)
        username = callback.from_user.username or callback.from_user.first_name
        await update_user_result(callback.from_user.id, username, final_score)

        print(f"[DEBUG] Saving result: user={username}, score={final_score}")

        await callback.message.answer("🎉 Это был последний вопрос. Квиз завершен!")
        builder = InlineKeyboardBuilder()
        builder.add(types.InlineKeyboardButton(text="🔁 Сыграть снова", callback_data="restart_quiz"))
        builder.add(types.InlineKeyboardButton(text="📊 Статистика", callback_data="show_stats"))
        await callback.message.answer("Выбери действие:", reply_markup=builder.as_markup())


@router.callback_query(F.data.startswith("wrong_answer_"))
async def wrong_answer(callback: types.CallbackQuery):
    # Извлекаем текст ответа
    selected_option = callback.data.split("wrong_answer_", 1)[1]

    # Удаляем клавиатуру
    await callback.bot.edit_message_reply_markup(
        chat_id=callback.from_user.id,
        message_id=callback.message.message_id,
        reply_markup=None
    )

    # Показываем, что выбрал пользователь
    await callback.message.answer(f"🧑‍💻 Вы ответили: **{selected_option}**", parse_mode="Markdown")

    # Получаем правильный ответ
    current_question_index = await get_quiz_index(callback.from_user.id)
    selected_theme = await get_selected_theme(callback.from_user.id)
    questions = quiz_data.get(selected_theme, [])
    correct_option = questions[current_question_index]['correct_option']
    correct_answer = questions[current_question_index]['options'][correct_option]

    # Говорим, что ответ неверный + показываем правильный
    await callback.message.answer(f"❌ Неправильно. Правильный ответ: **{correct_answer}**", parse_mode="Markdown")

    # Обновляем индекс вопроса
    current_question_index += 1
    await update_quiz_index(callback.from_user.id, current_question_index)

    # Слудующий вопрос или конец
    if current_question_index < len(questions):
        await get_question(callback.message, callback.from_user.id)
    else:
        final_score = await get_correct_count(callback.from_user.id)
        username = callback.from_user.username or callback.from_user.first_name
        await update_user_result(callback.from_user.id, username, final_score)

        print(f"[DEBUG] Saving result: user={username}, score={final_score}")

        await callback.message.answer("🎉 Это был последний вопрос. Квиз завершен!")
        builder = InlineKeyboardBuilder()
        builder.add(types.InlineKeyboardButton(text="🔁 Сыграть снова", callback_data="restart_quiz"))
        builder.add(types.InlineKeyboardButton(text="📊 Статистика", callback_data="show_stats"))
        await callback.message.answer("Выбери действие:", reply_markup=builder.as_markup())


@router.callback_query(F.data == "restart_quiz")
async def restart_quiz(callback: types.CallbackQuery):
    await callback.bot.edit_message_reply_markup(
        chat_id=callback.from_user.id,
        message_id=callback.message.message_id,
        reply_markup=None
    )
    await callback.message.answer("📚 Выбери тему для нового квиза:", reply_markup=get_theme_keyboard())


@router.message(Command("stats"))
async def cmd_stats(message: types.Message):
    top_players = await get_top_players(10)
    if not top_players:
        await message.answer("Пока никто не прошёл квиз 😢")
        return
    
    text = "🏆 <b>Топ игроков</b> 🏆\n\n"
    for i, (username, score, last_played) in enumerate(top_players, 1):
        text += f"{i}. {username} -- {score} ✅ (последняя игра: {last_played})\n"

    await message.answer(text, parse_mode="HTML")


@router.message(F.text == "📊 Статистика")
async def show_stats_button(message: types.Message):
    await cmd_stats(message)  # вызываем существующую функцию статистики

@router.callback_query(F.data == "show_stats")
async def show_stats_callback(callback: types.CallbackQuery):
    await callback.bot.edit_message_reply_markup(
        chat_id=callback.from_user.id,
        message_id=callback.message.message_id,
        reply_markup=None
    )
    await cmd_stats(callback.message)  # показываем статистику