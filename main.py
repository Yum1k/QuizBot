# main.py
import asyncio
import logging
from aiogram import Bot, Dispatcher
from config import API_TOKEN
from db.database import create_table
from bot.handlers import router

logging.basicConfig(level=logging.INFO)

bot = Bot(token=API_TOKEN)
dp = Dispatcher()
dp.include_router(router)


async def main():
    await create_table()
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())