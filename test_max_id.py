#!/usr/bin/env python3
"""Тестовый скрипт для проверки извлечения ID пользователя из Max Messenger."""

import argparse
import logging
import sys
from pathlib import Path

# Добавляем путь к src
sys.path.insert(0, str(Path(__file__).parent / "src"))

from max_messenger import MaxMessengerChecker

STORAGE_DIR = Path(__file__).parent / "storage"
STORAGE_DIR.mkdir(parents=True, exist_ok=True)

LOGS_DIR = Path(__file__).parent / "logs"
LOGS_DIR.mkdir(parents=True, exist_ok=True)

# Настройка логирования
log_file = LOGS_DIR / "test_max_id.log"
file_handler = logging.FileHandler(log_file, encoding='utf-8')
file_handler.setLevel(logging.DEBUG)

console_handler = logging.StreamHandler()
console_handler.setLevel(logging.DEBUG)

formatter = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
file_handler.setFormatter(formatter)
console_handler.setFormatter(formatter)

logging.basicConfig(
    level=logging.DEBUG,
    handlers=[file_handler, console_handler],
)

logger = logging.getLogger(__name__)


def test_user_id_extraction(phone: str):
    """Тестирует извлечение ID пользователя."""
    
    if not phone:
        logger.error("Номер не указан")
        return
    
    logger.info(f"Тестирование извлечения ID для номера: {phone}")
    
    with MaxMessengerChecker(STORAGE_DIR) as max_checker:
        # Авторизация
        if not max_checker.ensure_authenticated():
            logger.error("Не удалось авторизоваться в Max")
            return
        
        logger.info("Авторизация успешна, начинаем проверку...")
        
        # Проверка номера
        result = max_checker.check_number(phone)
        
        if result:
            logger.info("=" * 50)
            logger.info("РЕЗУЛЬТАТЫ ПРОВЕРКИ:")
            logger.info("=" * 50)
            logger.info(f"Найден: {result.get('found', False)}")
            logger.info(f"Имя: {result.get('name', 'Не найдено')}")
            logger.info(f"ID пользователя: {result.get('user_id', 'Не найден')}")
            logger.info(f"Аватар: {'Есть' if result.get('avatar_data') else 'Нет'}")
            logger.info("=" * 50)
            
            # Показываем статистику WebSocket сообщений
            if hasattr(max_checker, 'ws_messages'):
                logger.info(f"WebSocket сообщений перехвачено: {len(max_checker.ws_messages)}")
                if max_checker.ws_messages:
                    logger.info("Последние 3 WebSocket сообщения:")
                    for msg in max_checker.ws_messages[-3:]:
                        payload = msg.get('payload', '')
                        # Показываем полное сообщение или первые 500 символов для больших
                    payload_str = payload if len(payload) <= 500 else payload[:500] + "... (обрезано)"
                    logger.info(f"  [{msg.get('type', 'unknown')}] {payload_str}")
        else:
            logger.error("Результат проверки не получен")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Тест извлечения ID пользователя из Max Messenger")
    parser.add_argument("phone", nargs="?", help="Номер телефона для теста (например, +79991234567)")
    parser.add_argument("--phone", dest="phone_arg", help="Номер телефона (альтернативный способ)")
    
    args = parser.parse_args()
    test_phone = args.phone or args.phone_arg
    
    if not test_phone:
        logger.error("Укажите номер телефона: python test_max_id.py +79991234567")
        sys.exit(1)
    
    try:
        test_user_id_extraction(test_phone)
    except KeyboardInterrupt:
        logger.info("Прервано пользователем")
    except Exception as e:
        logger.error(f"Ошибка: {e}", exc_info=True)

