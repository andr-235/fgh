import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


def normalize_phone(phone: str) -> str:
    """Нормализует номер телефона к формату +79991234567."""
    phone = phone.strip().replace(" ", "").replace("-", "").replace("(", "").replace(")", "")
    
    if phone.startswith("8"):
        phone = "+7" + phone[1:]
    elif not phone.startswith("+"):
        phone = "+" + phone
    
    return phone


def save_avatar(image_data: bytes, phone: str, avatars_dir: Path) -> Path:
    """Сохраняет аватарку в файл."""
    if not image_data:
        raise ValueError("image_data не может быть пустым")
    
    avatars_dir.mkdir(parents=True, exist_ok=True)
    avatar_path = avatars_dir / f"{phone}.jpg"
    
    with open(avatar_path, "wb") as f:
        f.write(image_data)
    
    logger.info(f"Аватарка сохранена: {avatar_path}")
    return avatar_path


def load_results(results_file: Path) -> dict[str, Any]:
    """Загружает результаты из JSON файла."""
    if not results_file.exists():
        return {}
    
    try:
        with open(results_file, "r", encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        logger.error(f"Ошибка при чтении результатов: {e}")
        return {}


def save_results(results: dict[str, Any], results_file: Path) -> None:
    """Сохраняет результаты в JSON файл."""
    results_file.parent.mkdir(parents=True, exist_ok=True)
    
    with open(results_file, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    
    logger.info(f"Результаты сохранены: {results_file}")


def update_result(
    results: dict[str, Any],
    phone: str,
    name: str | None,
    avatar_path: Path | None,
    messenger: str,
    user_id: str | None = None,
) -> None:
    """Обновляет результат для номера."""
    if phone not in results:
        results[phone] = {
            "name": None,
            "avatar_path": None,
            "found_in": [],
            "checked_at": None,
        }
    
    if name:
        results[phone]["name"] = name
    
    if avatar_path:
        results[phone]["avatar_path"] = str(avatar_path)
    
    if messenger not in results[phone]["found_in"]:
        results[phone]["found_in"].append(messenger)
    
    if user_id:
        # Сохраняем user_id с префиксом мессенджера для различения
        key = f"{messenger}_user_id"
        results[phone][key] = user_id

