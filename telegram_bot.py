#!/usr/bin/env python3
"""
Telegram Bot for Bit Heroes Automation
Receives commands via Telegram and triggers automation modes
"""

import os
import subprocess
import sys
import threading
from typing import Optional

# Add project root to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dotenv import load_dotenv
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

import config

# Load environment variables
load_dotenv()

# Global state to prevent concurrent runs
_automation_running = False
_automation_mode: Optional[str] = None
_automation_thread: Optional[threading.Thread] = None


def is_authorized(user_id: int) -> bool:
    """Check if the user is authorized to control the bot"""
    authorized_id = int(config.TELEGRAM_CHAT_ID) if config.TELEGRAM_CHAT_ID else None
    return authorized_id is not None and user_id == authorized_id


def is_automation_running() -> bool:
    """Check if automation is currently running"""
    global _automation_running
    return _automation_running


def set_automation_status(running: bool, mode: Optional[str] = None):
    """Set automation status"""
    global _automation_running, _automation_mode
    _automation_running = running
    _automation_mode = mode


def run_automation_script(mode: str) -> bool:
    """Execute the automation script for the given mode"""
    script_dir = os.path.dirname(os.path.abspath(__file__))
    run_script = os.path.join(script_dir, "run.sh")

    try:
        set_automation_status(True, mode)
        result = subprocess.run(
            [run_script, mode],
            cwd=script_dir,
            capture_output=True,
            text=True,
            timeout=3600  # 1 hour timeout
        )
        success = result.returncode == 0
        return success
    except subprocess.TimeoutExpired:
        return False
    except Exception as e:
        print(f"Error running automation: {e}")
        return False
    finally:
        set_automation_status(False, None)


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /start command"""
    if not is_authorized(update.effective_user.id):
        await update.message.reply_text("⛔ You are not authorized to use this bot.")
        return

    help_text = """
🤖 Bit Heroes Automation Bot

Available commands:
/start_pvp - Start PVP automation
/start_quest - Start Quest automation
/start_gvg - Start GVG automation
/start_gauntlet - Start Gauntlet automation
/start_invasion - Start Invasion automation
/start_trials - Start Trials automation
/start_world_boss - Start World Boss automation
/start_raid - Start Raid automation
/start_quest_raid - Start Quest+Raid automation
/start_expedition - Start Expedition automation
/start_cycle - Start Weekly Cycle automation
/start_full_cycle - Start Full Hero Cycle automation
/start_hero_switch - Start Hero Switch automation
/start_hero_switch_cycle - Start Hero Switch Cycle automation
/start_loading_test - Start Loading Test

/status - Check automation status
/stop - Stop current automation (if running)
/help - Show this help message
"""
    await update.message.reply_text(help_text)


async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /status command"""
    if not is_authorized(update.effective_user.id):
        await update.message.reply_text("⛔ You are not authorized to use this bot.")
        return

    if is_automation_running():
        mode = _automation_mode or "unknown"
        await update.message.reply_text(f"🔄 Automation is currently running\nMode: {mode}")
    else:
        await update.message.reply_text("✅ No automation is currently running")


async def stop_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /stop command"""
    if not is_authorized(update.effective_user.id):
        await update.message.reply_text("⛔ You are not authorized to use this bot.")
        return

    if is_automation_running():
        await update.message.reply_text("⚠️ Stop requested. Note: This will only prevent new runs, current automation will complete naturally.")
        set_automation_status(False, None)
    else:
        await update.message.reply_text("❌ No automation is currently running")


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /help command"""
    await start_command(update, context)


async def run_mode_command(mode: str, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Generic handler for all mode commands"""
    if not is_authorized(update.effective_user.id):
        await update.message.reply_text("⛔ You are not authorized to use this bot.")
        return

    if is_automation_running():
        current_mode = _automation_mode or "unknown"
        await update.message.reply_text(f"⚠️ Automation is already running: {current_mode}\nUse /status to check or wait for completion.")
        return

    await update.message.reply_text(f"🚀 Starting {mode} automation...")

    # Run automation in a separate thread to not block the bot
    def run_in_thread():
        try:
            success = run_automation_script(mode)
            # Note: We can't send Telegram messages from this thread directly
            # The main notification system will handle success/failure notifications
        except Exception as e:
            print(f"Error in automation thread: {e}")

    thread = threading.Thread(target=run_in_thread, daemon=True)
    thread.start()


# Command handlers for each mode
async def start_pvp(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await run_mode_command("pvp", update, context)


async def start_quest(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await run_mode_command("quest", update, context)


async def start_gvg(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await run_mode_command("gvg", update, context)


async def start_gauntlet(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await run_mode_command("gauntlet", update, context)


async def start_invasion(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await run_mode_command("invasion", update, context)


async def start_trials(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await run_mode_command("trials", update, context)


async def start_world_boss(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await run_mode_command("world_boss", update, context)


async def start_raid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await run_mode_command("raid", update, context)


async def start_quest_raid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await run_mode_command("quest_raid", update, context)


async def start_expedition(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await run_mode_command("expedition", update, context)


async def start_cycle(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await run_mode_command("cycle", update, context)


async def start_full_cycle(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await run_mode_command("full_cycle", update, context)


async def start_hero_switch(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await run_mode_command("hero_switch", update, context)


async def start_hero_switch_cycle(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await run_mode_command("hero_switch_cycle", update, context)


async def start_loading_test(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await run_mode_command("loading_test", update, context)


def main() -> None:
    """Start the Telegram bot"""
    if not config.TELEGRAM_BOT_TOKEN:
        print("❌ TELEGRAM_BOT_TOKEN not set in environment variables")
        return

    if not config.TELEGRAM_CHAT_ID:
        print("❌ TELEGRAM_CHAT_ID not set in environment variables")
        return

    print("🤖 Starting Bit Heroes Automation Bot...")

    # Create the Application
    application = Application.builder().token(config.TELEGRAM_BOT_TOKEN).build()

    # Register command handlers
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("status", status_command))
    application.add_handler(CommandHandler("stop", stop_command))

    # Mode-specific commands
    application.add_handler(CommandHandler("start_pvp", start_pvp))
    application.add_handler(CommandHandler("start_quest", start_quest))
    application.add_handler(CommandHandler("start_gvg", start_gvg))
    application.add_handler(CommandHandler("start_gauntlet", start_gauntlet))
    application.add_handler(CommandHandler("start_invasion", start_invasion))
    application.add_handler(CommandHandler("start_trials", start_trials))
    application.add_handler(CommandHandler("start_world_boss", start_world_boss))
    application.add_handler(CommandHandler("start_raid", start_raid))
    application.add_handler(CommandHandler("start_quest_raid", start_quest_raid))
    application.add_handler(CommandHandler("start_expedition", start_expedition))
    application.add_handler(CommandHandler("start_cycle", start_cycle))
    application.add_handler(CommandHandler("start_full_cycle", start_full_cycle))
    application.add_handler(CommandHandler("start_hero_switch", start_hero_switch))
    application.add_handler(CommandHandler("start_hero_switch_cycle", start_hero_switch_cycle))
    application.add_handler(CommandHandler("start_loading_test", start_loading_test))

    # Start the bot
    print("✅ Bot is running. Send /start to your bot to see available commands.")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()