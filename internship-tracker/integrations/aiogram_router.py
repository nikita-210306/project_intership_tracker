"""Optional aiogram 3.x adapter, install aiogram separately in EXISTING bot.
Do not start another Dispatcher / polling process for the same bot token.
"""
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo
from integrations.telegram_button import webapp_url

router = Router(name='internship_tracker')

@router.message(Command('tracker'))
async def tracker(message: Message):
    if message.chat.type != 'private':
        await message.answer('Откройте личный чат с ботом и отправьте /tracker.')
        return
    await message.answer('Открой свой трекер стажировок:', reply_markup=InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text='Мои отклики ↗', web_app=WebAppInfo(url=webapp_url()))]]))

# In the existing bot, before its current polling/webhook startup:
# from integrations.aiogram_router import router
# dp.include_router(router)
