import logging
import os
from datetime import datetime
from pathlib import Path

from max_messenger import MaxMessengerChecker
from utils import (
    load_results,
    normalize_phone,
    save_avatar,
    save_results,
    update_result,
)
from whatsapp import WhatsAppChecker

logging.basicConfig(
    level=logging.DEBUG,  # Временно для отладки путей
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("logs/app.log", encoding="utf-8"),
        logging.StreamHandler(),
    ],
)

logger = logging.getLogger(__name__)

# Определяем корень проекта (работает и локально, и в Docker)
# Проверяем, запущены ли мы в Docker (путь /app существует и это не Windows путь)
import platform
is_docker = platform.system() != "Windows" and Path("/app").exists() and Path("/app/data").exists()

if is_docker:
    PROJECT_ROOT = Path("/app")  # Docker
else:
    # Локально - используем путь относительно файла
    PROJECT_ROOT = Path(__file__).parent.parent.resolve()

DATA_DIR = PROJECT_ROOT / "data"
NUMBERS_FILE = DATA_DIR / "numbers.txt"
RESULTS_FILE = DATA_DIR / "results" / "results.json"
AVATARS_DIR = DATA_DIR / "results" / "avatars"
STORAGE_DIR = PROJECT_ROOT / "storage"
LOGS_DIR = PROJECT_ROOT / "logs"

# Отладочный вывод (можно убрать после проверки)
logger.debug(f"PROJECT_ROOT: {PROJECT_ROOT}")
logger.debug(f"NUMBERS_FILE: {NUMBERS_FILE}")
logger.debug(f"NUMBERS_FILE exists: {NUMBERS_FILE.exists()}")



def read_numbers(file_path: Path) -> list[str]:
    """Читает номера из файла."""
    logger.info(f"Поиск файла с номерами: {file_path}")
    logger.info(f"Абсолютный путь: {file_path.resolve()}")
    if not file_path.exists():
        logger.error(f"Файл с номерами не найден: {file_path}")
        logger.error(f"Абсолютный путь: {file_path.resolve()}")
        logger.error(f"Текущая рабочая директория: {Path.cwd()}")
        return []

    numbers = []
    with open(file_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#"):
                normalized = normalize_phone(line)
                if normalized:
                    numbers.append(normalized)

    logger.info(f"Загружено {len(numbers)} номеров")
    return numbers


def main():
    """Главная функция."""
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    AVATARS_DIR.mkdir(parents=True, exist_ok=True)

    numbers = read_numbers(NUMBERS_FILE)
    if not numbers:
        logger.error("Номера не найдены")
        return

    results = load_results(RESULTS_FILE)

    whatsapp = None
    max_messenger = None
    
    try:
        # Инициализация WhatsApp
        logger.info("Инициализация WhatsApp...")
        whatsapp = WhatsAppChecker(STORAGE_DIR)
        whatsapp.__enter__()
        
        if not whatsapp.ensure_authenticated():
            logger.error("Не удалось авторизоваться в WhatsApp")
            whatsapp.__exit__(None, None, None)
            return

        # Инициализация Max (используем тот же playwright instance)
        logger.info("Инициализация Max...")
        try:
            max_messenger = MaxMessengerChecker(STORAGE_DIR, playwright_instance=whatsapp.playwright)
            max_messenger.__enter__()
            if not max_messenger.ensure_authenticated():
                logger.warning("Не удалось авторизоваться в Max, продолжаю только с WhatsApp")
                max_messenger.__exit__(None, None, None)
                max_messenger = None
        except Exception as e:
            logger.warning(f"Ошибка при инициализации Max: {e}, продолжаю только с WhatsApp")
            if max_messenger:
                try:
                    max_messenger.__exit__(None, None, None)
                except:
                    pass
            max_messenger = None

        # Опция для принудительной повторной проверки
        FORCE_RECHECK = os.getenv("FORCE_RECHECK", "false").lower() == "true"
        
        for i, phone in enumerate(numbers, 1):
            logger.info(f"[{i}/{len(numbers)}] Проверка номера: {phone}")

            if not FORCE_RECHECK and phone in results and results[phone].get("checked_at"):
                logger.info(f"Номер {phone} уже проверен, пропускаю (используйте FORCE_RECHECK=true для повторной проверки)")
                continue

            # Проверка в WhatsApp
            whatsapp_result = whatsapp.check_number(phone)
            if whatsapp_result and whatsapp_result.get("found"):
                logger.info(f"Найден в WhatsApp: {phone}")
                avatar_path = None
                if whatsapp_result.get("avatar_data"):
                    try:
                        avatar_path = save_avatar(
                            whatsapp_result["avatar_data"], phone, AVATARS_DIR
                        )
                    except Exception as e:
                        logger.warning(f"Ошибка при сохранении аватарки WhatsApp: {e}")
                
                update_result(
                    results,
                    phone,
                    whatsapp_result.get("name"),
                    avatar_path,
                    "whatsapp",
                )

            # Проверка в Max
            max_result = None
            if max_messenger and max_messenger.page:
                try:
                    max_result = max_messenger.check_number(phone)
                except Exception as e:
                    logger.warning(f"Ошибка при проверке в Max: {e}")
            
            if max_result:
                if max_result.get("found"):
                    logger.info(f"Найден в Max: {phone}")
                    avatar_path = None
                    if max_result.get("avatar_data"):
                        try:
                            avatar_path = save_avatar(
                                max_result["avatar_data"], phone, AVATARS_DIR
                            )
                        except Exception as e:
                            logger.warning(f"Ошибка при сохранении аватарки Max: {e}")
                    
                    update_result(
                        results,
                        phone,
                        max_result.get("name"),
                        avatar_path,
                        "max",
                        max_result.get("user_id"),
                    )
                elif max_result.get("user_id"):
                    # Сохраняем ID даже если контакт не найден, но ID извлечен
                    logger.info(f"Max: ID найден для {phone}, но контакт не найден: {max_result.get('user_id')}")
                    update_result(
                        results,
                        phone,
                        None,
                        None,
                        "max",
                        max_result.get("user_id"),
                    )

            if phone not in results:
                results[phone] = {
                    "name": None,
                    "avatar_path": None,
                    "found_in": [],
                    "checked_at": None,
                }

            results[phone]["checked_at"] = datetime.now().isoformat()
            save_results(results, RESULTS_FILE)

            logger.info(f"Прогресс сохранен для {phone}")

    except KeyboardInterrupt:
        logger.info("Прервано пользователем")
    except Exception as e:
        logger.error(f"Критическая ошибка: {e}", exc_info=True)
    finally:
        # Закрываем мессенджеры
        if max_messenger:
            try:
                max_messenger.__exit__(None, None, None)
            except:
                pass
        if whatsapp:
            try:
                whatsapp.__exit__(None, None, None)
            except:
                pass
        logger.info("Проверка завершена")


if __name__ == "__main__":
    main()

