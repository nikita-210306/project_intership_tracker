"""No bot polling. Called manually once to configure the existing bot menu.
Run from project root: python -m integrations.telegram_button
Optional: python -m integrations.telegram_button --chat-id 12345
"""
import argparse
import os
from pathlib import Path
from urllib.parse import urlsplit
import httpx
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / '.env')

def webapp_url():
    url = os.getenv('WEBAPP_URL', '')
    parts = urlsplit(url)
    if parts.scheme != 'https' or not parts.hostname or parts.hostname.endswith('.example'):
        raise ValueError('Укажите настоящий публичный HTTPS адрес в WEBAPP_URL')
    return url

def button_markup(url):
    """Framework-independent reply_markup for sendMessage in a private chat."""
    return {'inline_keyboard': [[{'text':'Мои отклики ↗','web_app':{'url':url}}]]}

def call_bot(method, payload):
    token = os.getenv('BOT_TOKEN')
    if not token:
        raise ValueError('Заполните BOT_TOKEN в .env')
    try:
        response = httpx.post(f'https://api.telegram.org/bot{token}/{method}', json=payload, timeout=20)
        result = response.json()
    except (httpx.HTTPError, ValueError):
        # Avoid printing a URL containing the bot token.
        raise RuntimeError('Нет ответа Telegram. Проверьте соединение.') from None
    if not result.get('ok'):
        raise RuntimeError(f"Telegram отклонил запрос: код {result.get('error_code')}")
    return result['result']

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--chat-id', type=int, help='Private chat which has already started the bot')
    args=parser.parse_args()
    url=webapp_url()
    if args.chat_id is not None:
        call_bot('sendMessage', {'chat_id':args.chat_id,'text':'Твои стажировки — в одном месте.','reply_markup':button_markup(url)})
    else:
        call_bot('setChatMenuButton', {'menu_button':{'type':'web_app','text':'Мои отклики','web_app':{'url':url}}})
    print('Готово: кнопка настроена.')

if __name__ == '__main__':
    main()
