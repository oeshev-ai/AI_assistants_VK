import shutil
from pathlib import Path

root = Path(__file__).resolve().parents[1]
shutil.rmtree(root / "app" / "max", ignore_errors=True)
(root / "app" / "bot" / "max_text.py").unlink(missing_ok=True)
repls = [
    ("from app.bot.max_text", "from app.bot.vk_text"),
    ("app.bot.max_text", "app.bot.vk_text"),
    ("app.max", "app.vk"),
    ("MaxClient", "VkClient"),
    ("MaxApiError", "VkError"),
    ("MaxBadRequest", "VkBadRequest"),
    ("MaxRetryAfter", "VkRetryAfter"),
    ("MaxNetworkError", "VkNetworkError"),
    ("MaxObject", "VkObject"),
    ("MAX_BOT_TOKEN", "VK_GROUP_TOKEN"),
    ("MAX_ALLOWED_USER_IDS", "VK_ALLOWED_USER_IDS"),
    ("MAX_UPDATE_MODE", "VK_UPDATE_MODE"),
    ("MAX_WEBHOOK_SECRET", "VK_CALLBACK_SECRET"),
    ("MAX_WEBHOOK_URL", "VK_CALLBACK_URL"),
    ("max_bot_token", "vk_group_token"),
    ("max_update_mode", "vk_update_mode"),
    ("max_webhook_secret", "vk_callback_secret"),
    ("max_webhook_url", "vk_callback_url"),
    ("max_allowed_user_ids", "vk_allowed_user_ids"),
    ('get_logger("MaxBot")', 'get_logger("VkBot")'),
]
exts = {".py", ".yml", ".yaml", ".md", ".example", ".conf", ".sh", ".in", ".txt"}
changed = []
for path in root.rglob("*"):
    if not path.is_file():
        continue
    rel = path.relative_to(root).as_posix()
    if (
        rel.startswith("app/vk/")
        or rel.startswith(".git")
        or rel in {".env", "prompt.md", "scripts/_rename_vk.py"}
    ):
        continue
    if path.suffix not in exts and path.name != ".env.example":
        continue
    text = path.read_text(encoding="utf-8")
    new = text
    for old, repl in repls:
        new = new.replace(old, repl)
    if new != text:
        path.write_text(new, encoding="utf-8", newline="\n")
        changed.append(rel)
print("files", len(changed))
for item in changed:
    print(item)
