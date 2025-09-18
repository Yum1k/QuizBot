# bot/keyboards.py
from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder
from aiogram import types


def generate_options_keyboard(answer_options, right_answer):
    builder = InlineKeyboardBuilder()
    for option in answer_options:
        prefix = "right_answer" if option == right_answer else "wrong_answer"
        callback_data = f"{prefix}_{option}"
        builder.add(types.InlineKeyboardButton(
            text=option,
            callback_data=callback_data
        ))
    builder.adjust(1)
    return builder.as_markup()


def get_theme_keyboard():
    builder = InlineKeyboardBuilder()
    builder.add(
        types.InlineKeyboardButton(text="🐍 Python", callback_data="theme_python"),
        types.InlineKeyboardButton(text="🟨 JavaScript", callback_data="theme_javascript")
    )
    builder.adjust(2)
    return builder.as_markup()


def get_restart_keyboard():
    builder = InlineKeyboardBuilder()
    builder.add(types.InlineKeyboardButton(text="🔁 Сыграть снова", callback_data="restart_quiz"))
    return builder.as_markup()