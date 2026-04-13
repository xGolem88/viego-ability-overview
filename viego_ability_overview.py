import time
import os
import re
import json
import argparse
import sys
from functools import partial
from lcu_connector import LCUConnector, TestLCUConnector
from control_gui import ControlGUI
from html_generator import generate_html_report

# --- CONFIG ---
LOCKFILE_PATH = r"C:\Riot Games\League of Legends\lockfile"
DDRAGON_VERSION = "16.7.1"
TAG_DISPLAY_ORDER = [
    "Mobility",
    "Defensive",
    "Hard CC",
    "Soft CC",
    "AA Amp",
]
TAG_ORDER_INDEX = {tag: i for i, tag in enumerate(TAG_DISPLAY_ORDER)}


def get_base_path():
    """Get base path for data files. Handles PyInstaller bundled exe."""
    if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
        # Running as PyInstaller exe
        return sys._MEIPASS
    # Running as normal Python script
    return os.path.dirname(os.path.abspath(__file__))

def save_last_match_cache(filename, payload, log=print):
    os.makedirs("last_match_cache", exist_ok=True)
    target_path = os.path.join("last_match_cache", filename)
    with open(target_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    log(f"Recorded cache: {target_path}")


def load_match_details(lcu, log=print, record=False):
    enemies = []
    session = lcu.get_session_data()
    if record:
        save_last_match_cache("session_data.json", session, log=log)
    mypuuid = lcu.get_my_puuid()
    game_data = session["gameData"]
    team_one = game_data["teamOne"]
    team_two = game_data["teamTwo"]

    # Find my team and enemy team
    if any(player["puuid"] == mypuuid for player in team_one):
        enemy_team = team_two
    elif any(p["puuid"] == mypuuid for p in team_two):
        enemy_team = team_one
    else:
        log("Error: Could not find my puuid in either team!")
        return None, None

    # Extract enemy champion IDs
    for champ in enemy_team:
        champ_id = champ["championId"]
        enemies.append(champ_id)

    # Extract self info from playerChampionSelections
    player_selections = game_data.get("playerChampionSelections", [])
    my_selection = next((selection for selection in player_selections if selection.get("puuid") == mypuuid), None)
    if my_selection:
        self_info = {
            "champion_id": my_selection.get("championId"),
            "skin_id": my_selection.get("selectedSkinIndex", 0)
        }
    else:
        self_info = {"champion_id": None, "skin_id": 0}

    return enemies, self_info

def get_enemy_abilities(enemy_names, champion_data, include_ultimates=False):
    """
    Extract Q, W, E (and optionally R) ability info for each enemy champion.
    Returns a dict with champion name as key and abilities list as value.
    """
    abilities_info = {}
    
    for champ_name in enemy_names:
        if champ_name not in champion_data['data']:
            print(f"Warning: Champion {champ_name} not found in champion data.")
            continue
        
        champ_data = champion_data['data'][champ_name]
        spells = champ_data.get('spells', [])
        
        # Extract Q, W, E and optionally R
        abilities = []
        ability_keys = ['Q', 'W', 'E', 'R'] if include_ultimates else ['Q', 'W', 'E']
        
        for i, key in enumerate(ability_keys):
            if i < len(spells):
                spell = spells[i]
                ability_info = {
                    'key': key,
                    'id': spell.get('id', 'N/A'),
                    'name': spell.get('name', 'N/A'),
                    'description': spell.get('description', 'N/A'),
                    'tooltip': spell.get('tooltip', 'N/A'),
                    'image': spell.get('image', {}).get('full', 'N/A')
                }
                abilities.append(ability_info)
        
        abilities_info[champ_name] = abilities
    
    return abilities_info

def load_ability_tags(path='data/ability_tags.json', log=print):
    try:
        # If path is relative, resolve it from base path
        if not os.path.isabs(path):
            base = get_base_path()
            path = os.path.join(base, path)
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        log(f"Warning: ability tags file not found at '{path}'. No ability tags will be applied.")
        return {}
    except json.JSONDecodeError as e:
        log(f"Warning: invalid ability tags JSON: {e}. No ability tags will be applied.")
        return {}


def infer_ability_tags(text, ability_tags):
    if not text or not ability_tags:
        return []

    text = text.lower()
    found_tags = set()

    for tag, tag_data in ability_tags.items():
        # Handle both old format (list) and new format (dict with keywords)
        keywords = tag_data.get("keywords", []) if isinstance(tag_data, dict) else tag_data
        
        for keyword in keywords:
            kw = keyword.strip().lower()
            if not kw:
                continue

            # Word-boundary matching to avoid partial matches like 'health' => 'heal'
            # For multi-word keywords, also match exact phrase boundaries.
            pattern = r"\b" + re.escape(kw) + r"\b"
            if re.search(pattern, text):
                found_tags.add(tag)
                break

    # Stable output order for HTML display
    return sorted(found_tags, key=lambda tag: (TAG_ORDER_INDEX.get(tag, 999), tag))

def wait_for_client(stop_event=None, log=print, lockfile_path=LOCKFILE_PATH):
    while not os.path.exists(lockfile_path):
        if stop_event and stop_event.is_set():
            return
        try:
            time.sleep(2)
        except KeyboardInterrupt:
            log("Interrupted while waiting for client.")
            raise

def watch_game(lcu, stop_event=None, log=print, record=False, lockfile_path=LOCKFILE_PATH, on_game_found=None):
    last_phase = None
    game_in_progress = False

    try:
        while not (stop_event and stop_event.is_set()):
            try:
                phase = lcu.get_phase()

                if phase != last_phase:
                    if phase == "None":
                        log("Waiting for a game to start...")
                    else:
                        log(f"Current phase: {phase}...")
                    last_phase = phase

                if not game_in_progress and phase in ("LoadingScreen", "InProgress"):
                    log("Game loading! Fetching enemy champs...")
                    enemies, self_info = load_match_details(lcu, log=log, record=record)
                    game_in_progress = True
                    if on_game_found:
                        on_game_found((enemies, self_info))
                    else:
                        return enemies, self_info

                if game_in_progress and phase not in ("LoadingScreen", "InProgress"):
                    game_in_progress = False
                    log("Game ended. Watching for next game...")

            except ConnectionError:
                log("Connection lost. Waiting for League client to reopen...")
                wait_for_client(stop_event=stop_event, log=log, lockfile_path=lockfile_path)
                if stop_event and stop_event.is_set():
                    break
                lcu.refresh()
                log("Reconnected.")

            time.sleep(2)

    except KeyboardInterrupt:
        log("\nShutting down gracefully...")

    log("LCU watcher stopped.")
    return None


def initialize_lcu_and_data(
    test_mode=False,
    log=print,
    record=False,
    lockfile_path=LOCKFILE_PATH,
    ddragon_version=DDRAGON_VERSION,
):
    if test_mode:
        log("Running in test mode...")
        lcu = TestLCUConnector()
        champion_data = lcu.get_latest_champion_data()
        log("Using local data. Starting test...")
        return lcu, champion_data

    log("Connecting to League client...")
    lcu = LCUConnector(lockfile_path)
    log("Successfully connected to LCU. Fetching latest champion data...")
    champion_data = lcu.get_latest_champion_data(ddragon_version)
    if record:
        save_last_match_cache("championFull.json", champion_data, log=log)
    log("Latest champion data fetched from DDragon.")
    return lcu, champion_data


def build_and_open_report(champion_data, result, log=print, ddragon_version=DDRAGON_VERSION, include_ultimates=False):
    if result is None:
        log("No match details fetched. Exiting.")
        return

    enemies, self_info = result

    if not enemies:
        log("No enemy champions fetched. Exiting.")
        return

    # Match champion IDs to names using champion data
    champion_names = {int(champ['key']): name for name, champ in champion_data['data'].items()}
    enemy_names = [champion_names.get(champ_id, f"Unknown({champ_id})") for champ_id in enemies]
    self_champion_name = champion_names.get(self_info["champion_id"], f"Unknown({self_info['champion_id']})")

    # If selected skin has a parentSkin, use the parent skin number
    self_champion_data = champion_data.get('data', {}).get(self_champion_name, {})
    champion_skins = self_champion_data.get('skins', [])
    selected_skin = next(
        (skin for skin in champion_skins if int(skin.get('num', -1)) == int(self_info.get('skin_id', -1))),
        None
    )
    if selected_skin and selected_skin.get('parentSkin') not in (None, "", 0):
        self_info["skin_id"] = int(selected_skin.get('parentSkin'))

    log(f"Enemy champions: {enemy_names}")
    log(f"You are playing: {self_champion_name} (Skin ID: {self_info['skin_id']})")

    abilities_info = get_enemy_abilities(enemy_names, champion_data, include_ultimates=include_ultimates)
    ability_tags = load_ability_tags('data/ability_tags.json', log=log)

    for _, abilities in abilities_info.items():
        for ability in abilities:
            ability_text = f"{ability.get('description', '')}\n{ability.get('tooltip', '')}".strip()
            ability['tags'] = infer_ability_tags(ability_text, ability_tags)

    generate_html_report(
        abilities_info,
        self_champion_name,
        self_info["skin_id"],
        ability_tags,
        ddragon_version=ddragon_version,
    )
    log("HTML report generated and opened in your default browser.")


# --- MAIN LOOP ---
def main():
    parser = argparse.ArgumentParser(description='Viego Ability Overview')
    parser.add_argument('--test', action='store_true', help='Run in test mode using cached JSON data')
    parser.add_argument('--no-gui', action='store_true', help='Run in terminal-only mode without control window')
    parser.add_argument('--record', action='store_true', help='Record session/champion cache JSON files into last_match_cache')
    parser.add_argument('--lockfile-path', default=LOCKFILE_PATH, help='Path to League lockfile (default: C:\\Riot Games\\League of Legends\\lockfile)')
    parser.add_argument('--include-ultimates', action='store_true', help='Include R (ultimate) ability in the report')
    args = parser.parse_args()

    initialize = partial(
        initialize_lcu_and_data,
        record=args.record,
        ddragon_version=DDRAGON_VERSION,
    )
    watch = partial(watch_game, record=args.record)
    report = partial(build_and_open_report, ddragon_version=DDRAGON_VERSION)

    if args.no_gui:
        lcu, champion_data = initialize(test_mode=args.test, log=print, lockfile_path=args.lockfile_path)
        print("Starting to watch the client for game phases...")

        def on_game_found(result):
            report(champion_data, result, log=print, include_ultimates=args.include_ultimates)

        watch(lcu, log=print, lockfile_path=args.lockfile_path, on_game_found=on_game_found)
        return

    app = ControlGUI(
        test_mode=args.test,
        initialize_fn=initialize,
        watch_fn=watch,
        report_fn=report,
        lockfile_path=args.lockfile_path,
    )
    app.run()


if __name__ == "__main__":
    main()