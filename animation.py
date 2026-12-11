import json
import logging
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent
IDLE_ACTION = "pose_neutral"
POSE_WIDTH = 288
POSE_HEIGHT = 320
POSE_CENTER_X = 144
POSE_FOOT_Y = 259
POSE_HAND_Y = 98
SPRITE_SCALE = 1.02
CACHE_BYTES = 48 * 1024 * 1024  # holds ~9 cropped clips
PINNED = {IDLE_ACTION, "land_short", "trans_land_stand"}
FOOT_ALPHA = [0] * 100 + [255] * 156
GROUND_LOCK = {"pose_neutral", "idle_original", "idle_hd", "land", "profile_start", "profile_walk_stop", "trans_stand_to_step", "trans_walk_turn", "clean_glass"}


class FrameStrip:
    """The frames of one clip, kept cropped to their visible pixels.

    Indexing returns the full pose canvas, identical to the uncropped frame, so
    callers never see the difference. Memory use drops about fourfold.
    """
    KEEP = 1  # expanding takes ~0.02 ms; keep only the last one

    def __init__(self, frames):
        self.parts = []
        self.order = []
        self.bytes = 0
        seen = {}
        for frame in frames:
            index = seen.get(id(frame))
            if index is None:
                # Crop on every band: transparent pixels can still carry colour
                # that resampling picks up at the edges.
                box = frame.getbbox(alpha_only=False)
                part = (frame.crop(box), box[:2]) if box else (None, (0, 0))
                if part[0] is not None:
                    self.bytes += part[0].width * part[0].height * 4
                index = seen[id(frame)] = len(self.parts)
                self.parts.append(part)
            self.order.append(index)
        self.expanded = OrderedDict()

    def __len__(self):
        return len(self.order)

    def __getitem__(self, position):
        index = self.order[position]
        canvas = self.expanded.get(index)
        if canvas is not None:
            self.expanded.move_to_end(index)
            return canvas
        image, offset = self.parts[index]
        canvas = Image.new("RGBA", (POSE_WIDTH, POSE_HEIGHT))
        if image is not None:
            canvas.paste(image, offset)
        self.expanded[index] = canvas
        if len(self.expanded) > self.KEEP:
            self.expanded.popitem(last=False)
        return canvas


class AssetLibrary:
    def __init__(self, background=False):
        entries = json.loads((ROOT / "animations.json").read_text(encoding="utf-8"))
        self.catalog = {entry["id"]: entry for entry in entries}
        self.categories = tuple(dict.fromkeys(entry["category"] for entry in entries))
        self.paths = {name: ROOT / "assets" / f"{name}.webp" for name in self.catalog}
        self.cache = OrderedDict()
        self.costs = {}
        self.cache_bytes = 0
        self.failed = set()
        self.loading = {}
        self.worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="Wuzzy sprites") if background else None

    def decode(self, name):
        entry = self.catalog[name]
        frame_ms = entry["frame_ms"]
        frames = []
        with Image.open(self.paths[name]) as sprite:
            skip = set(entry.get("skip_frames", ()))  # smeared in-between frames in the source video
            for index in range(sprite.n_frames):
                if index in skip:
                    continue
                sprite.seek(index)
                sprite.load()
                scales = entry.get("frame_scales")
                frame_scale = scales[min(index, len(scales)-1)] if scales else 1.0
                footline = entry.get("footline")
                frame_foot = footline[min(index, len(footline)-1)] if footline else entry.get("baseline_y")
                frame = sprite.convert("RGBA")
                if not entry.get("prepared"):
                    frame = self.place(frame, entry, frame_scale, frame_foot)
                duplicates = round(sprite.info.get("duration", frame_ms) / frame_ms)
                frames.extend([frame] * max(1, duplicates))
        if not frames:
            raise ValueError(f"De animatie {name} heeft geen frames.")
        if entry.get("ping_pong") and len(frames) > 2:
            frames.extend(frames[-2:0:-1])
        return FrameStrip(frames), entry.get("hold_ms", entry.get("play_ms", frame_ms)) / 1000

    def remember(self, name, animation):
        frames, _ = animation
        cost = frames.bytes + POSE_WIDTH * POSE_HEIGHT * 4 * FrameStrip.KEEP
        self.cache_bytes += cost - self.costs.get(name, 0)
        self.costs[name] = cost
        self.cache[name] = animation
        self.cache.move_to_end(name)
        while self.cache_bytes > CACHE_BYTES and len(self.cache) > 1:
            oldest = next((key for key in self.cache if key not in PINNED), None)
            if oldest is None:
                break
            del self.cache[oldest]
            self.cache_bytes -= self.costs.pop(oldest)
        return animation

    def get(self, name):
        if name in self.cache:
            self.cache.move_to_end(name)
            return self.cache[name]
        future = self.loading.pop(name, None)
        return self.remember(name, future.result() if future else self.decode(name))

    def prefetch(self, name):
        if self.worker and name in self.paths and name not in self.cache and name not in self.loading and name not in self.failed:
            self.loading[name] = self.worker.submit(self.decode, name)

    def request(self, name):
        if name not in self.paths or name in self.failed:
            name = IDLE_ACTION
        if not self.worker:
            return self.get(name)
        for key, future in tuple(self.loading.items()):
            if future.done():
                del self.loading[key]
                try:
                    self.remember(key, future.result())
                except (OSError, ValueError) as error:
                    self.failed.add(key)
                    logging.getLogger("wuzzy").warning("Animatie %s overgeslagen: %s", key, error)
        if name in self.failed:
            name = IDLE_ACTION
        if name in self.cache:
            self.cache.move_to_end(name)
            return self.cache[name]
        self.prefetch(name)
        return None

    def close(self):
        if self.worker:
            self.worker.shutdown(wait=False, cancel_futures=True)

    @staticmethod
    def place(frame, entry, frame_scale=1.0, frame_foot=None):
        source_x, source_y = entry.get("anchor", (130, 205))
        target_y = POSE_HAND_Y if entry["support"] == "hands" else POSE_FOOT_Y
        if frame_foot is not None:
            source_y = frame_foot
        elif entry["id"] in GROUND_LOCK or entry.get("stride"):
            sole = frame.getchannel("A").crop((85, 197, 176, 217)).point(FOOT_ALPHA).tobytes()
            width = 91
            for y in range(19, -1, -1):
                if sole.count(b"\xff", y * width, (y + 1) * width) >= 3:
                    source_y = 197 + y
                    break
        scale = SPRITE_SCALE * entry.get("size_scale", 1.0) * frame_scale
        size = tuple(round(length * scale) for length in frame.size)
        frame = frame.resize(size, Image.Resampling.LANCZOS)
        canvas = Image.new("RGBA", (POSE_WIDTH, POSE_HEIGHT))
        canvas.paste(frame, (POSE_CENTER_X - round(source_x * scale), target_y - round(source_y * scale)))
        return canvas


def contact_index(entry, count):
    return min(count - 1, max(1, round(entry["contact_fraction"] * count)))
