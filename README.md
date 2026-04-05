![Viego 43](docs/img/Viego_43.jpg)

# Viego Ability Overview

Viego Ability Overview is a small desktop tool for League of Legends that watches the current match, detects the enemy team, and generates an HTML overview of the enemy champions' Q, W, and E abilities.

The generated report is meant to give a fast, practical summary while you are loading into a game. It also adds automatic tags such as `Mobility`, `Defensive`, `Hard CC`, `Soft CC`, and `AA Amp` based on ability text. These should highlight your priorities when using your opponents abilities in a hectic fight.

## What It Does

- Connects to the local League Client through the LCU lockfile
- Detects enemy champions from the current match
- Pulls champion spell data from Riot's Data Dragon
- Generates a browser-based HTML report
- Applies automatic ability tags to help scan abilities more quickly
- Includes a simple desktop GUI for starting, stopping, and managing the League path

## Standalone EXE

If you are not interested in the code, you can simply use the standalone `.exe`.

You do not need Python installed for that version. No extra project files are required for normal use.

Typical usage:

1. Start the League client.
2. Launch `ViegoAbilityOverview.exe`.
3. Set the League installation path if needed.
4. Click `Start Watch`.
5. When a game is detected, the tool generates and opens the HTML report in your browser.

## Running From Source

### Requirements

- Python 3
- A local League of Legends installation
- Access to the League Client lockfile

### Install

```bash
pip install -r requirements.txt
```

### Run With GUI

```bash
python viego_ability_overview.py
```

### Run Without GUI

```bash
python viego_ability_overview.py --no-gui
```

### Test Mode

```bash
python viego_ability_overview.py --test
```

## Project Structure

- `viego_ability_overview.py`: main entry point and workflow orchestration
- `control_gui.py`: Tkinter control window
- `lcu_connector.py`: League Client and Data Dragon integration
- `html_generator.py`: HTML report creation
- `data/ability_tags.json`: keyword-based tagging rules

## Output

The generated report is written to:

- `enemy_abilities_report.html`

## Screenshot

![Viego Ability Overview output](docs/img/outcome-screenshot.png)

## Current State

This is the very first public version.

The automatic labeling system is already useful, but it is not perfect yet. Some abilities still receive false labels or are missing labels. The keyword list is actively being refined and will be updated soon.

## Roadmap

Planned next additions:

- Language toggle
- Toggle between standard ability descriptions and reduced text
- A reduced-text mode that highlights what an ability does in a very short and precise way

## Notes

- The tool depends on the League Client being available locally.
- If the League path is not detected correctly, set it manually in the GUI.
- The tagging system is rule-based right now, so wording differences in Riot's spell text can still cause edge cases.

## License

This project is licensed under the MIT License. See the LICENSE file for details.
