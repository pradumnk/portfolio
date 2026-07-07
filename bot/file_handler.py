"""Handle file uploads — detect type, save, trigger refresh (Feature D v3)."""
import logging
from datetime import date

from bot.config import load_bot_config
from bot.file_detector import (
    detect_file_type, detect_from_caption, FileType,
    SAVE_PATHS, generate_filename,
)
from bot.handlers import _authorized, refresh_handler

logger = logging.getLogger(__name__)
_config = load_bot_config()

_MENU_TYPES = [
    FileType.KITE_TRADEBOOK, FileType.RSU, FileType.ESPP,
    FileType.EPF, FileType.NPS, FileType.BENCHMARK,
    FileType.PPF, FileType.FD, FileType.BOND,
]

# Track pending file decisions: chat_id -> file_path
_pending_files = {}


async def file_handler(update, context):
    if not _authorized(update):
        return
    document = update.message.document
    if not document:
        return

    # Download to temp location
    file = await context.bot.get_file(document.file_id)
    temp_path = _config["data_dir"] / "tmp" / document.file_name
    temp_path.parent.mkdir(parents=True, exist_ok=True)
    await file.download_to_drive(str(temp_path))

    # Try caption override first
    caption = (update.message.caption or "").strip()
    file_type = detect_from_caption(caption) if caption else None

    # Auto-detect
    if file_type is None:
        file_type = detect_file_type(str(temp_path))

    if file_type is None:
        # Ambiguous — show numbered menu
        _pending_files[update.effective_chat.id] = str(temp_path)
        menu = "Couldn't auto-detect file type. What is this?\n\n"
        for i, ft in enumerate(_MENU_TYPES, 1):
            menu += f"{i}. {ft.value}\n"
        await update.message.reply_text(menu)
        return

    await _save_and_refresh(update, context, str(temp_path), file_type, document.file_name)


async def menu_reply_handler(update, context):
    """Handle numbered reply to file type menu."""
    if not _authorized(update):
        return
    chat_id = update.effective_chat.id
    if chat_id not in _pending_files:
        return
    try:
        choice = int(update.message.text.strip())
        if 1 <= choice <= len(_MENU_TYPES):
            file_type = _MENU_TYPES[choice - 1]
            temp_path = _pending_files.pop(chat_id)
            await _save_and_refresh(update, context, temp_path, file_type, "uploaded_file")
        else:
            await update.message.reply_text(f"Invalid choice. Enter 1-{len(_MENU_TYPES)}.")
    except ValueError:
        pass  # Not a number, ignore


async def _save_and_refresh(update, context, temp_path, file_type, original_name):
    subdir = SAVE_PATHS[file_type]
    save_name = generate_filename(file_type, original_name)
    save_path = _config["raw_dir"] / subdir / save_name
    save_path.parent.mkdir(parents=True, exist_ok=True)

    import shutil
    shutil.move(temp_path, str(save_path))

    await update.message.reply_text(
        f"Saved as {file_type.value} → {subdir}/{save_name}\nRunning refresh..."
    )
    await refresh_handler(update, context)
