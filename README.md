# BH Automation v4

A Python-based screen automation tool for **Bit Heroes** that uses computer vision to detect in-game UI elements and automate gameplay loops.

## How It Works

The tool captures the game window via `mss`, detects UI elements using OpenCV template matching (grayscale), and simulates mouse clicks with `pyautogui`. Each game mode is defined by a set of captured template images and their search regions (ROIs). The automation runs a state machine that detects screens, clicks buttons, and recovers from stuck states automatically.

## Architecture

- **`core/`** — Shared engine
  - `context.py` — Loads game zone geometry and element definitions from `data/`
  - `frame_grabber.py` — Screenshots the configured game zone
  - `matcher.py` — OpenCV template matching with ROI-based search
  - `mouse_controller.py` — Simulated mouse clicks with jitter and anti-detection delays
  - `lobby.py` — Detects when the game is back at the main lobby
  - `unstuck.py` — Recovery logic when the bot gets stuck or encounters unexpected screens
  - `template_store.py` — Caches loaded template images
  - `logging.py` — File and console logging

- **`automation/`** — Per-mode automation scripts
  - `pvp.py`, `quest.py`, `gvg.py`, `gauntlet.py`, `trials.py`, `world_boss.py`, `raid.py`, `invasion.py`, `expedition.py` — Individual game mode bots
  - `quest_raid.py` — Combined quest + raid runner
  - `cycle.py` — Runs multiple weekly modes in sequence (`cycle`) or across all heroes (`full_cycle`)
  - `hero_switch.py` — Switches between heroes (character slots)
  - `loading_test.py` — Stress-test for loading screen detection

- **`tools/`** — Setup utilities
  - `setup_game_zone.py` — Calibrate the screen region where the game runs
  - `capture_element.py` — Capture new UI element templates and define their search ROIs

- **`data/`** — Templates (`*.png`) and element definitions (`elements.json`), organized by category

## Setup

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure Game Zone

Run the setup wizard and follow the prompts to define the screen region where the game is visible:

```bash
python3 main.py setup-game-zone
```

### 3. Capture UI Elements

Templates must be captured before a mode can run. For example, to capture PVP elements:

```bash
python3 main.py capture-element pvp fight
python3 main.py capture-element pvp play
```

Repeat for every mode you want to automate. Elements are stored under `data/<category>/`.

## Usage

### Telegram Bot Control (New!)

You can now control the automation via Telegram bot commands:

1. **Start the bot:**
   ```bash
   source .venv/bin/activate
   python telegram_bot.py
   ```

2. **Available commands (send to your Telegram bot):**
   - `/start_pvp` - Start PVP automation
   - `/start_quest` - Start Quest automation
   - `/start_gvg` - Start GVG automation
   - `/start_gauntlet` - Start Gauntlet automation
   - `/start_invasion` - Start Invasion automation
   - `/start_trials` - Start Trials automation
   - `/start_world_boss` - Start World Boss automation
   - `/start_raid` - Start Raid automation
   - `/start_quest_raid` - Start Quest+Raid automation
   - `/start_expedition` - Start Expedition automation
   - `/start_cycle` - Start Weekly Cycle automation
   - `/start_full_cycle` - Start Full Hero Cycle automation
   - `/start_hero_switch` - Start Hero Switch automation
   - `/start_hero_switch_cycle` - Start Hero Switch Cycle automation
   - `/start_loading_test` - Start Loading Test
   - `/status` - Check if automation is running
   - `/stop` - Stop current automation
   - `/help` - Show all available commands

3. **Features:**
   - 🚀 Start any automation mode remotely via Telegram
   - 🔒 Security: Only your authorized chat ID can control the bot
   - 🔄 Status tracking: Prevents concurrent automation runs
   - 📱 Notifications: You'll still receive success/failure notifications
   - ⚡ Background execution: Bot continues running while automation executes

### Run a Single Mode

```bash
./run.sh pvp
./run.sh quest
./run.sh gvg
./run.sh gauntlet
./run.sh invasion
./run.sh trials
./run.sh world_boss
./run.sh raid
./run.sh expedition
./run.sh quest_raid
./run.sh hero_switch
./run.sh loading_test
```

Or directly via Python:

```bash
python3 main.py run pvp
python3 main.py run quest
python3 main.py run gvg
python3 main.py run gauntlet
python3 main.py run invasion
python3 main.py run trials
python3 main.py run world_boss
python3 main.py run raid
python3 main.py run expedition
python3 main.py run quest_raid
python3 main.py run hero_switch
python3 main.py run loading_test
```

### Run Multiple Modes (Cycle)

Runs all weekly modes configured in `config.WEEKLY_LOBBY_ICONS` in sequence:

```bash
./run.sh cycle
# or
python3 main.py run cycle
```

### Run Full Hero Cycle

Runs the weekly mode cycle for each hero in order, switching heroes between cycles:

```bash
./run.sh full_cycle
# or
python3 main.py run full_cycle
```

## Configuration

Key tunables are in `config.py`:

- `DEFAULT_THRESHOLD` — Template matching confidence threshold (default `0.90`)
- `WEEKLY_LOBBY_ICONS` — Which modes the cycle runs through
- `HERO_SWITCH_ORDER` — Hero rotation order for `full_cycle`
- `BATTLE_DOWNTIME_SECONDS` — Delay between battles
- Various hero-switch and anti-detection timing parameters

## Available Commands

| Command | Description |
|---------|-------------|
| `python3 main.py setup-game-zone` | Define the screen region for the game |
| `python3 main.py capture-element <category> <name>` | Capture a new UI template |
| `python3 main.py run <mode>` | Run an automation mode |
| `./run.sh <mode>` | Convenience wrapper for running modes |

## Requirements

- Python 3.10+
- The game visible on screen in a fixed position (no window movement while running)
- See `requirements.txt` for Python packages

## Logs

Logs are written to `logs/` and the console. Set `LOG_LEVEL` in `config.py` to control verbosity.
