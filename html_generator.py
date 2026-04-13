import webbrowser
import os

def generate_html_report(
    abilities_info,
    self_champion_name=None,
    skin_id=0,
    ability_tags=None,
    match_type=None,
    ddragon_version="16.7.1",
):
    """Generate an HTML report with champion abilities and open in browser"""

    # Determine which champion icon to show in header
    header_champion = self_champion_name if self_champion_name else "Viego"
    show_not_ruined_king_notice = header_champion.lower() != "viego"

    splash_url = f"https://ddragon.leagueoflegends.com/cdn/img/champion/splash/{header_champion}_{skin_id}.jpg"    
    # splash_url = f"https://ddragon.leagueoflegends.com/cdn/img/champion/splash/Viego_43.jpg"

    notice_html = ""
    if show_not_ruined_king_notice:
        notice_html = """
        <div class=\"not-ruined-king-notice\">Unfortunately, you are not the Ruined King today.<br>Anyway, here some info on your enemies...</div>
        """

    match_type_text = match_type if match_type else "Unknown"
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Ruined King's Possession Protocol</title>
        <style>
            body {{
                font-family: Arial, sans-serif;
                margin: 0;
                padding: 0;
                height: 100vh;
                width: 100vw;
                background: url('{splash_url}') no-repeat center center fixed;
                background-size: cover;
                display: grid;
                grid-template-rows: auto 1fr;
                grid-template-areas:
                    "header"
                    "content";
                overflow: hidden;
                position: relative;
            }}
            body::before {{
                content: '';
                position: absolute;
                top: 0;
                left: 0;
                right: 0;
                bottom: 0;
                background: rgba(0, 0, 0, 0.7);
                z-index: -1;
            }}
            h1 {{
                grid-area: header;
                text-align: center;
                margin: 20px 0;
                color: white;
                font-size: 28px;
                display: flex;
                align-items: center;
                justify-content: center;
                gap: 15px;
            }}
            .viego-icon {{
                width: 48px;
                height: 48px;
                border-radius: 50%;
                border: 3px solid #2c3e50;
                box-shadow: 0 2px 8px rgba(0,0,0,0.2);
            }}
            .not-ruined-king-notice {{
                position: fixed;
                top: 22px;
                left: 50%;
                transform: translateX(calc(-100% - 290px));
                max-width: 360px;
                padding: 10px 14px;
                background: rgba(0, 0, 0, 0.6);
                color: #ffffff;
                border: 1px solid rgba(255, 255, 255, 0.35);
                border-radius: 8px;
                font-size: 13px;
                text-align: center;
                z-index: 10;
                backdrop-filter: blur(4px);
            }}
            .match-type-badge {{
                position: fixed;
                top: 30px;
                left: 50%;
                transform: translateX(290px);
                padding: 8px 14px;
                background: rgba(0, 0, 0, 0.6);
                color: #ffffff;
                border: 1px solid rgba(255, 255, 255, 0.35);
                border-radius: 8px;
                font-size: 13px;
                z-index: 10;
                backdrop-filter: blur(4px);
                white-space: nowrap;
            }}
            .content {{
                grid-area: content;
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(350px, 1fr));
                gap: 20px;
                padding: 20px;
                overflow-y: auto;
                align-content: start;
            }}
            .champion {{
                background: rgba(255, 255, 255, 0.25);
                border-radius: 10px;
                padding: 20px;
                margin: 20px 0;
                box-shadow: 0 2px 10px rgba(0,0,0,0.1);
                backdrop-filter: blur(10px);
            }}
            .ability {{
                display: flex;
                align-items: flex-start;
                margin: 15px 0;
                padding: 10px;
                background: transparent;
                border: 1px solid rgba(255, 255, 255, 0.55);
                border-radius: 5px;
            }}
            .ability-icon-container {{
                display: flex;
                flex-direction: column;
                align-items: center;
                margin-right: 15px;
            }}
            .ability img {{
                width: 64px;
                height: 64px;
                border-radius: 5px;
            }}
            .ability-info {{
                flex: 1;
            }}
            .ability-name {{
                font-size: 18px;
                color: #ffffff;
            }}
            .ability-key {{
                font-size: 20px;
                font-weight: bold;
                color: #ffffff;
                margin-top: 5px;
                text-align: center;
            }}
            .tags {{
                margin-top: 5px;
            }}
            .tag {{
                display: inline-block;
                color: white;
                padding: 2px 8px;
                border-radius: 3px;
                font-size: 12px;
                margin: 2px 2px 0 0;
            }}
            .tag.blue {{
                background: #3498db;
            }}
            .tag.red {{
                background: #e74c3c;
            }}
            .tag.green {{
                background: #27ae60;
            }}
            .tag.gray {{
                background: #95a5a6;
            }}
            .tag.purple {{
                background: #9b59b6;
            }}
            .tag.yellow {{
                background: #f39c12;
            }}
            .description {{
                margin-top: 10px;
                font-size: 14px;
                color: #ffffff;
            }}
            .champion-icon-container {{
                display: flex;
                flex-direction: column;
                align-items: center;
                gap: 5px;
                margin-bottom: 15px;
            }}
            .champion-icon {{
                width: 48px;
                height: 48px;
                border-radius: 50%;
                border: 2px solid #3498db;
                box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            }}
            .champion-name-text {{
                font-size: 12px;
                font-weight: bold;
                color: white;
                text-align: center;
                max-width: 60px;
            }}
        </style>
    </head>
    <body>
        {notice_html}
        <div class="match-type-badge">{match_type_text}</div>
        <h1><img src="https://ddragon.leagueoflegends.com/cdn/{ddragon_version}/img/champion/{header_champion}.png" alt="{header_champion}" class="viego-icon" onerror="this.style.display='none';">Ruined King's Possession Protocol</h1>
        <div class="content">
    """

    for champ_name, abilities in abilities_info.items():
        html_content += f"""
        <div class="champion">
            <div class="champion-icon-container">
                <img src="https://ddragon.leagueoflegends.com/cdn/{ddragon_version}/img/champion/{champ_name}.png" alt="{champ_name}" class="champion-icon" onerror="this.style.display='none';">
                <div class="champion-name-text">{champ_name}</div>
            </div>
        """

        for ability in abilities:
            image_url = f"https://ddragon.leagueoflegends.com/cdn/{ddragon_version}/img/spell/{ability['image']}"
            # Generate tags with color classes from ability_tags
            tags_html = ''
            if ability_tags:
                for tag in ability.get('tags', []):
                    tag_data = ability_tags.get(tag, {})
                    color = tag_data.get('color', 'gray') if isinstance(tag_data, dict) else 'gray'
                    tags_html += f'<span class="tag {color}">{tag.replace("_", " ")}</span>'
            else:
                tags_html = ''.join([f'<span class="tag gray">{tag.replace("_", " ")}</span>' for tag in ability.get('tags', [])])
            
            description = ability.get('description', 'N/A').replace('\n', '<br>').replace('<br /><br />', '<br>')

            html_content += f"""
            <div class="ability">
                <div class="ability-icon-container">
                    <img src="{image_url}" alt="{ability['name']}" onerror="this.src='data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iNjQiIGhlaWdodD0iNjQiIHZpZXdCb3g9IjAgMCA2NCA2NCIgZmlsbD0ibm9uZSIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj4KPHJlY3Qgd2lkdGg9IjY0IiBoZWlnaHQ9IjY0IiBmaWxsPSIjZGRkIi8+Cjx0ZXh0IHg9IjMyIiB5PSIzMiIgdGV4dC1hbmNob3I9Im1pZGRsZSIgZHk9Ii4zNWVtIiBmaWxsPSIjOTk5IiBmb250LXNpemU9IjEwIj5ObyBJbWFnZTwvdGV4dD4KPHN2Zz4=';">
                    <div class="ability-key">{ability['key']}</div>
                </div>
                <div class="ability-info">
                    <div class="ability-name">{ability['name']}</div>
                    <div class="tags">{tags_html}</div>
                    <div class="description">{description}</div>
                </div>
            </div>
            """

        html_content += "</div>"

    html_content += """
        </div>
    </body>
    </html>
    """

    # Save and open the report in the project root (parent of last_match_cache)
    report_path = os.path.join("enemy_abilities_report.html")
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write(html_content)

    # Open in default browser
    webbrowser.open(f'file://{os.path.abspath(report_path)}')