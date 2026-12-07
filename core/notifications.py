import requests
import logging
from typing import Optional

import config


logger = logging.getLogger("bh_v4.notifications")


class TelegramNotifier:
    def __init__(self):
        self.enabled = config.TELEGRAM_NOTIFICATIONS_ENABLED
        self.bot_token = config.TELEGRAM_BOT_TOKEN
        self.chat_id = config.TELEGRAM_CHAT_ID
        self.api_url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"

    def _is_configured(self) -> bool:
        return bool(self.enabled and self.bot_token and self.chat_id)

    def send_message(self, message: str, parse_mode: Optional[str] = None) -> bool:
        if not self._is_configured():
            logger.debug("Telegram notifications not configured or disabled")
            return False

        try:
            logger.info(f"Sending Telegram message: {message[:50]}...")
            payload = {
                "chat_id": self.chat_id,
                "text": message,
            }
            if parse_mode:
                payload["parse_mode"] = parse_mode

            response = requests.post(self.api_url, json=payload, timeout=10)
            response.raise_for_status()

            logger.info(f"Telegram message sent successfully")
            return True

        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to send Telegram message: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error sending Telegram message: {e}")
            return False

    def notify_start(self, mode: str) -> bool:
        message = f"🚀 Bit Heroes Automation Started\nMode: {mode}"
        return self.send_message(message, parse_mode=None)

    def notify_success(self, mode: str, details: Optional[str] = None) -> bool:
        message = f"✅ Bit Heroes Automation Completed\nMode: {mode}"
        if details:
            message += f"\n{details}"
        return self.send_message(message, parse_mode=None)

    def notify_failure(self, mode: str, error: Optional[str] = None) -> bool:
        message = f"❌ Bit Heroes Automation Failed\nMode: {mode}"
        if error:
            message += f"\nError: {error}"
        return self.send_message(message, parse_mode=None)

    def notify_stuck(self, mode: str, context: str) -> bool:
        message = f"⚠️ Bit Heroes Automation Stuck\nMode: {mode}\nContext: {context}"
        return self.send_message(message, parse_mode=None)

    def notify_cycle_progress(self, current_mode: str, completed_modes: list, total_modes: int) -> bool:
        message = f"🔄 Cycle Progress\nCompleted: {current_mode} ({len(completed_modes)}/{total_modes})"
        return self.send_message(message, parse_mode=None)


# Global notifier instance
_notifier: Optional[TelegramNotifier] = None


def get_notifier() -> TelegramNotifier:
    global _notifier
    if _notifier is None:
        _notifier = TelegramNotifier()
    return _notifier