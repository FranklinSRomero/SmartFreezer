import httpx

from app.core.config import get_settings


class TelegramFileClient:
    def __init__(self) -> None:
        self.settings = get_settings()

    async def download_file(self, file_id: str) -> tuple[bytes, str | None]:
        if not self.settings.telegram_bot_token:
            return b"", None

        base_url = f"https://api.telegram.org/bot{self.settings.telegram_bot_token}"
        async with httpx.AsyncClient(timeout=30) as client:
            meta_response = await client.get(f"{base_url}/getFile", params={"file_id": file_id})
            meta_response.raise_for_status()
            file_path = meta_response.json()["result"]["file_path"]
            download_url = (
                f"https://api.telegram.org/file/bot{self.settings.telegram_bot_token}/{file_path}"
            )
            file_response = await client.get(download_url)
            file_response.raise_for_status()
            return file_response.content, file_path
