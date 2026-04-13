import argparse
import json
import os
import shlex
import shutil
import subprocess
import time
from pathlib import Path

from lcu_connector import LCUConnector, LockfileNotGeneratedError


class PostprocessError(RuntimeError):
    pass


def wait_replay_api_ready(lcu, timeout_seconds=180):
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        try:
            response = lcu.replay_api_get("/replay/game")
            if response.status_code == 200:
                return
        except Exception:
            pass
        time.sleep(1.0)
    raise PostprocessError(
        "Replay API did not become ready. Ensure replay is open and EnableReplayApi=1 in game.cfg."
    )


def seek_and_pause(lcu, time_seconds):
    payload = {
        "paused": True,
        "time": float(time_seconds),
        "speed": 1.0,
    }
    response = lcu.replay_api_post("/replay/playback", payload)
    if response.status_code >= 300:
        raise PostprocessError(f"Failed to seek replay: HTTP {response.status_code} {response.text}")


def start_recording(lcu, output_dir, start_time, end_time, codec="webm", fps=60, lossless=False):
    payload = {
        "recording": True,
        "path": output_dir,
        "codec": codec,
        "startTime": float(start_time),
        "endTime": float(end_time),
        "framesPerSecond": int(fps),
        "enforceFrameRate": True,
        "replaySpeed": 1,
        "lossless": bool(lossless),
    }
    response = lcu.replay_api_post("/replay/recording", payload)
    if response.status_code >= 300:
        raise PostprocessError(f"Failed to start recording: HTTP {response.status_code} {response.text}")


def wait_recording_done(lcu, timeout_seconds):
    deadline = time.time() + timeout_seconds
    saw_recording = False

    while time.time() < deadline:
        response = lcu.replay_api_get("/replay/recording")
        if response.status_code >= 300:
            raise PostprocessError(f"Failed to query recording status: HTTP {response.status_code} {response.text}")

        status = response.json()
        is_recording = bool(status.get("recording", False))
        if is_recording:
            saw_recording = True
        if saw_recording and not is_recording:
            return status
        time.sleep(0.5)

    raise PostprocessError("Timed out while waiting for replay recording to finish.")


def run_command(cmd, description):
    print(f"[postprocess] {description}")
    print(f"[postprocess] $ {' '.join(shlex.quote(part) for part in cmd)}")
    subprocess.run(cmd, check=True)


def ensure_ffmpeg_available():
    if shutil.which("ffmpeg") is None:
        raise PostprocessError(
            "ffmpeg is not installed or not in PATH. Install ffmpeg first to build highlight videos."
        )


def load_kd_events(kd_json_path):
    with open(kd_json_path, "r", encoding="utf-8") as f:
        payload = json.load(f)

    match_id = payload.get("match_id")
    kill_times = payload.get("kill_times", [])
    death_times = payload.get("death_times", [])

    if not isinstance(kill_times, list) or not isinstance(death_times, list):
        raise PostprocessError("K/D JSON is invalid. 'kill_times' and 'death_times' must be lists.")

    events = []
    for ts in kill_times:
        events.append((float(ts), "kill"))
    for ts in death_times:
        events.append((float(ts), "death"))

    events.sort(key=lambda item: item[0])
    return match_id, events


def list_media_files(path, recursive=True):
    allowed_ext = {".webm", ".mp4", ".mkv", ".avi", ".mov"}
    base_path = Path(path)
    if not base_path.exists():
        return set()
    iterator = base_path.rglob("*") if recursive else base_path.iterdir()
    return {f.resolve() for f in iterator if f.is_file() and f.suffix.lower() in allowed_ext}


def wait_for_new_recorded_file(search_dirs, before_files_map, status_path=None, timeout_seconds=45):
    if status_path:
        status_candidate = Path(status_path)
        if status_candidate.exists() and status_candidate.is_file():
            return str(status_candidate.resolve())

    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        for search_dir in search_dirs:
            now_files = list_media_files(search_dir)
            before_files = before_files_map.get(search_dir, set())
            new_files = sorted(now_files - before_files, key=lambda p: p.stat().st_mtime)
            if new_files:
                return str(new_files[-1].resolve())
        time.sleep(0.5)
    return None


def record_clips_from_replay(lcu, events, clips_dir, pre_seconds, post_seconds, fps, codec, lossless):
    if not events:
        raise PostprocessError("No kill/death events found in K/D JSON.")

    os.makedirs(clips_dir, exist_ok=True)
    clip_paths = []
    default_recordings_dir = Path(os.path.expanduser("~")) / "Documents" / "LeagueDirector" / "recordings"
    search_dirs = [Path(clips_dir)]
    if default_recordings_dir not in search_dirs:
        search_dirs.append(default_recordings_dir)

    for idx, (event_time, event_type) in enumerate(events, start=1):
        start_time = max(0.0, event_time - pre_seconds)
        end_time = start_time + pre_seconds + post_seconds

        print(f"[postprocess] Recording clip {idx}/{len(events)} for {event_type} at {event_time:.2f}s")
        seek_and_pause(lcu, start_time)
        time.sleep(0.3)

        before_files_map = {search_dir: list_media_files(search_dir) for search_dir in search_dirs}
        start_recording(
            lcu=lcu,
            output_dir=clips_dir,
            start_time=start_time,
            end_time=end_time,
            codec=codec,
            fps=fps,
            lossless=lossless,
        )

        timeout_seconds = max(30, int((end_time - start_time) * 2.5))
        status = wait_recording_done(lcu, timeout_seconds=timeout_seconds)
        status_path = status.get("path") if isinstance(status, dict) else None

        if status_path:
            status_path_obj = Path(status_path)
            if status_path_obj.is_dir() and status_path_obj not in search_dirs:
                search_dirs.append(status_path_obj)

        print(
            f"[postprocess] Recording status: path={status_path!r}, "
            f"start={status.get('startTime') if isinstance(status, dict) else 'n/a'}, "
            f"end={status.get('endTime') if isinstance(status, dict) else 'n/a'}"
        )

        recorded_file = wait_for_new_recorded_file(
            search_dirs=search_dirs,
            before_files_map=before_files_map,
            status_path=status_path,
        )
        if not recorded_file:
            searched_dirs_text = ", ".join(str(path) for path in search_dirs)
            raise PostprocessError(
                "Recording completed but no new clip file was detected. "
                f"Checked these directories: {searched_dirs_text}. "
                "Check Replay API recording output path and permissions."
            )

        ext = Path(recorded_file).suffix.lower() or f".{codec}"
        target_name = f"clip_{idx:03d}_{event_type}_{event_time:.2f}s{ext}".replace(":", "_")
        target_path = Path(clips_dir) / target_name

        if Path(recorded_file).resolve() != target_path.resolve():
            if target_path.exists():
                target_path.unlink()
            os.replace(recorded_file, target_path)

        clip_paths.append(str(target_path))

    return clip_paths


def concatenate_clips(clip_paths, output_video):
    if not clip_paths:
        raise PostprocessError("No clips were recorded. Cannot build highlights video.")

    ensure_ffmpeg_available()

    tmp_dir_path = Path(output_video).parent / ".tmp_highlights_concat"
    os.makedirs(tmp_dir_path, exist_ok=True)

    concat_list_path = tmp_dir_path / "concat.txt"
    with open(concat_list_path, "w", encoding="utf-8") as f:
        for clip_path in clip_paths:
            f.write(f"file '{Path(clip_path).as_posix()}'\n")

    cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(concat_list_path),
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "23",
        "-c:a",
        "aac",
        "-movflags",
        "+faststart",
        output_video,
    ]
    run_command(cmd, "Concatenate highlight clips")


def build_default_output_path(kd_json_path, match_id):
    kd_path = Path(kd_json_path)
    base_name = f"match_highlights_{match_id if match_id is not None else 'unknown'}.mp4"
    return str(kd_path.parent / base_name)


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Open a League replay via client APIs, record kill/death clips from K/D JSON, "
            "and merge them into one highlights video."
        )
    )
    parser.add_argument("--kd-json", required=True, help="Path to kd_events_<match_id>.json")
    parser.add_argument("--match-id", type=int, help="Override match id from JSON")
    parser.add_argument(
        "--lockfile-path",
        default=r"C:\Riot Games\League of Legends\lockfile",
        help="Path to League lockfile",
    )
    parser.add_argument("--clips-dir", help="Directory for intermediate recorded clips")
    parser.add_argument("--output-video", help="Output highlight video path")
    parser.add_argument("--pre-seconds", type=float, default=8.0, help="Seconds before each event")
    parser.add_argument("--post-seconds", type=float, default=7.0, help="Seconds after each event")
    parser.add_argument("--fps", type=int, default=60, help="Replay recording frame rate")
    parser.add_argument("--codec", default="webm", choices=["webm", "png"], help="Replay recording codec")
    parser.add_argument("--lossless", action="store_true", help="Enable lossless replay recording")
    parser.add_argument(
        "--skip-open-replay",
        action="store_true",
        help="Do not call /watch endpoint (use if replay is already open)",
    )
    parser.add_argument(
        "--try-download-if-missing",
        action="store_true",
        help="Trigger replay download when open fails with 404",
    )

    args = parser.parse_args()

    try:
        match_id, events = load_kd_events(args.kd_json)
        match_id = args.match_id if args.match_id is not None else match_id
        if match_id is None:
            raise PostprocessError("No match id available. Provide --match-id or include it in the K/D JSON.")

        output_video = args.output_video or build_default_output_path(args.kd_json, match_id)
        clips_dir = args.clips_dir or str(Path(output_video).parent / f"match_{match_id}_clips")

        output_parent = Path(output_video).parent
        output_parent.mkdir(parents=True, exist_ok=True)
        os.makedirs(clips_dir, exist_ok=True)

        print(f"[postprocess] Loaded {len(events)} events from {args.kd_json}")
        print(f"[postprocess] Match ID: {match_id}")
        print(f"[postprocess] Clips dir: {clips_dir}")
        print(f"[postprocess] Output video: {output_video}")

        try:
            lcu = LCUConnector(args.lockfile_path)
        except (LockfileNotGeneratedError, ValueError) as e:
            raise PostprocessError(str(e))

        if not args.skip_open_replay:
            ok, status, text = lcu.open_replay(match_id)
            if not ok:
                if status == 404 and args.try_download_if_missing:
                    print("[postprocess] Replay not ready yet. Triggering download and retrying...")
                    dl_ok, dl_status, _ = lcu.download_replay(match_id)
                    if not dl_ok:
                        raise PostprocessError(f"Replay download trigger failed: HTTP {dl_status}")
                    time.sleep(5)
                    ok, status, text = lcu.open_replay(match_id)

                if not ok:
                    raise PostprocessError(f"Failed to open replay: HTTP {status} {text}")

        wait_replay_api_ready(lcu)

        clip_paths = record_clips_from_replay(
            lcu=lcu,
            events=events,
            clips_dir=clips_dir,
            pre_seconds=args.pre_seconds,
            post_seconds=args.post_seconds,
            fps=args.fps,
            codec=args.codec,
            lossless=args.lossless,
        )

        concatenate_clips(clip_paths, output_video)

        print("[postprocess] Done.")
    except (PostprocessError, subprocess.CalledProcessError, ValueError) as e:
        print(f"[postprocess] Error: {e}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
