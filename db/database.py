# db/database.py
import random
import aiosqlite
from datetime import datetime
from config import DB_NAME
from data.quiz_data import quiz_data
import json
from bot.keyboards import (
    generate_options_keyboard,
    get_theme_keyboard,
    get_restart_keyboard
)


async def create_table():
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute('''
            CREATE TABLE IF NOT EXISTS quiz_state (
                user_id INTEGER PRIMARY KEY,
                question_index INTEGER,
                selected_theme TEXT,
                correct_count INTEGER DEFAULT 0,
                question_order TEXT
            )
        ''')
        await db.execute('''
            CREATE TABLE IF NOT EXISTS quiz_results (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                correct_answers INTEGER DEFAULT 0,
                last_played TEXT
            )
        ''')
        await db.commit()


# async def get_question(message, user_id):
#     current_question_index = await get_quiz_index(user_id)
#     selected_theme = await get_selected_theme(user_id)

#     if not selected_theme:
#         await message.answer("Ошибка: тема не выбрана. Начните заново командой /quiz")
#         return

#     questions = quiz_data.get(selected_theme, [])
#     if current_question_index >= len(questions):
#         await message.answer("🎉 Квиз завершён!")
#         await message.answer("Хочешь сыграть еще?", reply_markup=get_restart_keyboard())
#         return

#     question = questions[current_question_index]
#     correct_index = question['correct_option']
#     opts = question['options']
#     kb = generate_options_keyboard(opts, opts[correct_index])
#     await message.answer(question['question'], reply_markup=kb)

async def get_question(message, user_id):
    current_question_index = await get_quiz_index(user_id)
    selected_theme = await get_selected_theme(user_id)

    if not selected_theme:
        await message.answer("Ошибка: тема не выбрана. Начните заново командой /quiz")
        return

    questions = quiz_data.get(selected_theme, [])

    # Получаем порядок вопросов
    question_order = await get_question_order(user_id)
    print(f"[DEBUG] 🔄 Текущий question_order: {question_order}")

    # Если порядок не задан — создаём случайный
    if question_order is None:
        original_order = list(range(len(questions)))
        question_order = original_order.copy()

        random.shuffle(question_order)
        await update_question_order(user_id, question_order)
        print(f"[DEBUG] 🎲 Создан случайный порядок: {question_order}")

        print(f"[DEBUG] 🎯 Исходный порядок: {original_order}")
        print(f"[DEBUG] 🎲 Перемешанный порядок: {question_order}")
    else:
        print(f"[DEBUG] 🔄 Используем существующий порядок: {question_order}")

    # Проверка завершения
    if current_question_index >= len(questions):
        await message.answer("🎉 Квиз завершён!")
        await message.answer("Хочешь сыграть еще?", reply_markup=get_restart_keyboard())
        return

    # Получаем индекс реального вопроса по порядку
    actual_question_index = question_order[current_question_index]
    question = questions[actual_question_index]

    correct_index = question['correct_option']
    opts = question['options']
    kb = generate_options_keyboard(opts, opts[correct_index])
    await message.answer(f"Вопрос {current_question_index + 1}/{len(questions)}\n\n{question['question']}", reply_markup=kb)

async def get_quiz_index(user_id):
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute('SELECT question_index FROM quiz_state WHERE user_id = ?', (user_id,)) as cursor:
            result = await cursor.fetchone()
            return result[0] if result is not None else 0


async def update_quiz_index(user_id, index):
    async with aiosqlite.connect(DB_NAME) as db:
        # Получаем текущие значения
        async with db.execute('''
            SELECT selected_theme, correct_count, question_order FROM quiz_state WHERE user_id = ?
        ''', (user_id,)) as cursor:
            
            row = await cursor.fetchone()
            current_theme = row[0] if row else None
            current_correct_count = row[1] if row else 0
            current_question_order = row[2] if row else None

        # Обновляем запись, сохраняя ВСЕ столбцы
        await db.execute('''
            INSERT OR REPLACE INTO quiz_state 
            (user_id, question_index, selected_theme, correct_count, question_order)
            VALUES (?, ?, ?, ?, ?)
        ''', (user_id, index, current_theme, current_correct_count, current_question_order))

        await db.commit()
        print(f"[DEBUG] ✅ update_quiz_index: user_id={user_id}, index={index}, correct_count={current_correct_count}")


async def get_selected_theme(user_id):
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute('SELECT selected_theme FROM quiz_state WHERE user_id = ?', (user_id,)) as cursor:
            result = await cursor.fetchone()
            return result[0] if result and result[0] else None


async def update_selected_theme(user_id, theme):
    async with aiosqlite.connect(DB_NAME) as db:
        # Сохраняем все текущие значения, включая question_order
        await db.execute('''
            INSERT OR REPLACE INTO quiz_state 
            (user_id, question_index, selected_theme, correct_count, question_order)
            VALUES (?, 
                   COALESCE((SELECT question_index FROM quiz_state WHERE user_id = ?), 0),
                   ?, 
                   COALESCE((SELECT correct_count FROM quiz_state WHERE user_id = ?), 0),
                   (SELECT question_order FROM quiz_state WHERE user_id = ?)
            )
        ''', (user_id, user_id, theme, user_id, user_id))
        await db.commit()


async def update_user_result(user_id, username, correct_answers):
    """Сохраняет или обновляет результат пользователя"""
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute('''
            INSERT OR REPLACE INTO quiz_results 
            (user_id, username, correct_answers, last_played)
            VALUES (?, ?, ?, ?)
        ''', (
            user_id,
            username or "Аноним",
            correct_answers,
            datetime.now().strftime("%d-%m-%Y %H:%M:%S")
        ))

        await db.commit()


async def get_top_players(limit=10):
    """Возвращает топ игроков по количеству правильных ответов (последний результат)"""
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute('''
        SELECT username, correct_answers, last_played
        FROM quiz_results
        ORDER BY correct_answers DESC
        LIMIT ?
        ''', (limit, )) as cursor:
            return await cursor.fetchall()
        

async def get_correct_count(user_id):
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute('SELECT correct_count FROM quiz_state WHERE user_id = ?', (user_id, )) as cursor:
            result = await cursor.fetchone()

            print(f"[DEBUG] get_correct_count for {user_id}: {result[0] if result else 'None'}")

            return result[0] if result else 0
        
        
async def update_correct_count(user_id, count):
    async with aiosqlite.connect(DB_NAME) as db:
        # Получаем текущие значения
        async with db.execute('''
            SELECT question_index, selected_theme, question_order FROM quiz_state WHERE user_id = ?
        ''', (user_id,)) as cursor:
            row = await cursor.fetchone()
            current_index = row[0] if row else 0
            current_theme = row[1] if row else None
            current_question_order = row[2] if row else None

        # Обновляем запись, сохраняя ВСЕ столбцы
        await db.execute('''
            INSERT OR REPLACE INTO quiz_state (user_id, question_index, selected_theme, correct_count, question_order)
            VALUES (?, ?, ?, ?, ?)
        ''', (user_id, current_index, current_theme, count, current_question_order))

        await db.commit()
        print(f"[DEBUG] ✅ update_correct_count: user_id={user_id}, count={count}")


async def get_question_order(user_id):
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute('SELECT question_order FROM quiz_state WHERE user_id = ?', (user_id, )) as cursor:
            result = await cursor.fetchone()
            if result and result[0]:
                return json.loads(result[0])
            else:
                return None
            

async def update_question_order(user_id, order_list):
    order_json = json.dumps(order_list)
    print(f"[DEBUG] 💾 Сохраняем question_order: {order_json} для user_id={user_id}")
    async with aiosqlite.connect(DB_NAME) as db:
        # Получаем текущие значения
        async with db.execute('''
            SELECT question_index, selected_theme, correct_count FROM quiz_state WHERE user_id = ?
            ''', (user_id, )) as cursor:
            row = await cursor.fetchone()
            current_index = row[0] if row else 0
            current_theme = row[1] if row else None
            current_correct_count = row[2] if row else 0

        await db.execute('''
            INSERT OR REPLACE INTO quiz_state (user_id, question_index, selected_theme, correct_count, question_order)
            VALUES (?, ?, ?, ?, ?)
            ''', (user_id, current_index, current_theme, current_correct_count, order_json))
        
        await db.commit()

