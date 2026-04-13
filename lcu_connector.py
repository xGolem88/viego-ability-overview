import base64
import os
import requests
import urllib3
import json

# Disable warnings about self-signed certs since LCU uses HTTPS with a self-signed certificate
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


class LockfileNotGeneratedError(FileNotFoundError):
    """Raised when the League lockfile has not been generated yet."""

class LCUConnector:
    def __init__(self, lockfile_path):
        self.lockfile_path = lockfile_path
        self.refresh()  # read lockfile + build auth

    def read_lockfile(self):
        if not os.path.exists(self.lockfile_path):
            raise LockfileNotGeneratedError(
                f"Lockfile not found at '{self.lockfile_path}'. Start League of Legends and wait for the lockfile to be generated."
            )

        with open(self.lockfile_path, "r") as f:
            data = f.read().split(":")
            if len(data) < 4:
                raise ValueError(
                    f"Invalid lockfile format in '{self.lockfile_path}'."
                )
            return {
                "port": data[2],
                "password": data[3]
            }

    def build_auth(self, password):
        auth_str = f"riot:{password}"
        b64 = base64.b64encode(auth_str.encode()).decode()
        return {"Authorization": f"Basic {b64}"}
    
    def get_my_puuid(self):
        response = self.request("/lol-summoner/v1/current-summoner")
        response.raise_for_status()
        data = response.json()
        return data.get("puuid")

    def get_current_summoner_name(self):
        response = self.request("/lol-summoner/v1/current-summoner")
        response.raise_for_status()
        data = response.json()
        return data.get("displayName") or data.get("gameName")

    def refresh(self):
        lock = self.read_lockfile()
        self.port = lock["port"]
        self.headers = self.build_auth(lock["password"])

    def request(self, endpoint):
        url = f"https://127.0.0.1:{self.port}{endpoint}"
        return requests.get(url, headers=self.headers, verify=False)

    def post(self, endpoint, payload=None):
        url = f"https://127.0.0.1:{self.port}{endpoint}"
        return requests.post(url, headers=self.headers, json=payload or {}, verify=False)

    def live_client_request(self, endpoint):
        # Live Client Data API is always served on 2999, not the LCU lockfile port.
        url = f"https://127.0.0.1:2999{endpoint}"
        return requests.get(url, verify=False)

    def replay_api_get(self, endpoint):
        url = f"https://127.0.0.1:2999{endpoint}"
        return requests.get(url, verify=False)

    def replay_api_post(self, endpoint, payload=None):
        url = f"https://127.0.0.1:2999{endpoint}"
        return requests.post(url, json=payload or {}, verify=False)
    
    def get_phase(self):
        return self.request("/lol-gameflow/v1/gameflow-phase").json()
    
    def get_session_data(self):
        return self.request("/lol-gameflow/v1/session").json()

    def get_live_events(self):
        response = self.live_client_request("/liveclientdata/eventdata")
        response.raise_for_status()
        return response.json()

    def download_replay(self, game_id):
        response = self.post(f"/lol-replays/v1/rofls/{game_id}/download")
        # Different client versions can respond with 200/201/204 for accepted requests.
        return response.status_code in (200, 201, 204), response.status_code, response.text

    def open_replay(self, game_id):
        response = self.post(f"/lol-replays/v1/rofls/{game_id}/watch")
        return response.status_code in (200, 201, 204), response.status_code, response.text
    
    def get_latest_champion_data(self, ddragon_version="16.7.1"):
        # Get latest champion list from DDragon
        ddragon_url = f"https://ddragon.leagueoflegends.com/cdn/{ddragon_version}/data/en_US/championFull.json"
        return requests.get(ddragon_url).json()
        
class TestLCUConnector:
    def get_phase(self):
        return "InProgress"
    
    def get_session_data(self):
        with open('last_match_cache/session_data.json', 'r') as f:
            return json.load(f)
        
    def get_my_puuid(self):
        my_puuid = "c6a214f6-96e6-5f77-a4e5-67a6c36a999d"
        return my_puuid
    
    def get_latest_champion_data(self):
        with open('last_match_cache/championFull.json', 'r', encoding="utf-8") as f:
            champion_data = json.load(f)
        return champion_data

    def get_current_summoner_name(self):
        # Fallback value for tests when no local live-client endpoint exists.
        return "TestPlayer"

    def get_live_events(self):
        return {"Events": []}

    def download_replay(self, game_id):
        # In test mode, report success without making external calls.
        return True, 200, f"Test mode replay download simulated for game {game_id}"

    def open_replay(self, game_id):
        return True, 200, f"Test mode replay open simulated for game {game_id}"

    def replay_api_get(self, endpoint):
        class _MockResponse:
            status_code = 200

            @staticmethod
            def json():
                if endpoint == "/replay/recording":
                    return {"recording": False}
                return {"processID": 1}

        return _MockResponse()

    def replay_api_post(self, endpoint, payload=None):
        class _MockResponse:
            status_code = 200
            text = "ok"

        return _MockResponse()
