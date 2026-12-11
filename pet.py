from collections import OrderedDict, deque
from pathlib import Path
import math
import random
import time

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps, ImageStat

from animation import AssetLibrary, IDLE_ACTION, POSE_CENTER_X, POSE_FOOT_Y, POSE_HAND_Y, contact_index
from choices import ActionChoices
from pose_transition import PoseTransition
import windows as win
from world import WORLD_MODES, WorldActions

ROOT = Path(__file__).resolve().parent
SCALE = 192 / 136

def px(value):
    return round(value*SCALE)

WIDTH, HEIGHT = px(260), px(238)
ANCHOR_X, ANCHOR_Y = px(130), px(202)
SPRITE_X, SPRITE_Y = ANCHOR_X - POSE_CENTER_X, ANCHOR_Y - POSE_FOOT_Y
HANG_DROP = px(112)
GESTURES = ("tap_glass","wave","impatient","plead","flag","alarm_clock","drum")
BASE_MOTION_RATE = 1.08
WALK_SPEED = 106
START_TIME = .65
STOP_TIME = .65
PHASE_MATCH_ACTIONS = (IDLE_ACTION, "idle_hd", "idle_original", "bored", "sleep", "music")
LEDGE_MODES = ("ascend", "approach", "reach", "hang")
MOTION_MODES = ("step", "roam", "turn", "return", "drag", "fall", "stomp",
                "grab_pending", "desk_intro", "desk_outro", "land", "doze", "waking",
                "listening", *LEDGE_MODES, *WORLD_MODES)
AWAY_MODES = ("vanish", "away", "appear")
PORTALS = ("rits", "poort", "poef", "water", "teleport", "glitch")
WAIT_FOR_ANIMATION_MODES = (
    "step", "turn", "preview", "listening", "desk_intro", "desk_outro",
    "doze", "waking", "vanish", "appear", *WORLD_MODES,
)
SOURCE_TIMED_MODES = ("desk_intro", "desk_outro")
CONTINUOUS_JOINS = {("trans_desk_sit", "desk_work")}
SLEEP_MODES = ("doze","asleep","waking")
UNINTERRUPTIBLE = ("grab_pending", "drag", "fall", "land", *LEDGE_MODES, *AWAY_MODES)
BEHAVIOR_PACES = {"Rustig":80,"Standaard":55,"Actief":35}
IDLE_SEQUENCE = (
    ("idle", 11),
    ("idle-gesture", 5),
    ("idle", 11),
    ("idle-hobby", 7),
    ("idle", 10),
    ("idle-gesture", 5),
    ("idle", 11),
)
GRAVITY = 1040
SPRITE_CACHE = 160  # finished sprites, ~60 KB each (~9 MB)
SUBSTEPS = 2        # blended in-betweens per source frame

def clamp(value,lo,hi):
    return min(max(value,lo),hi)

def pose_thumb(sprite,mirrored=False):
    preview=sprite.resize((30,30),Image.Resampling.BOX)
    if mirrored:
        preview=ImageOps.mirror(preview)
    output=Image.new("RGB",preview.size)
    output.paste(preview,(0,0),preview)
    return output

def pose_gap(previous, next_pose):
    return sum(ImageStat.Stat(ImageChops.difference(previous, next_pose)).mean) / 3


def blend_pose(first, second, progress):
    return Image.blend(first.convert("RGBa"), second.convert("RGBa"), progress).convert("RGBA")


def scale_pose(sprite, scale, anchor_y):
    """Scale around the feet (or hands). Only the figure itself is resampled:
    eight times cheaper than transforming the whole canvas, and smoother."""
    if scale == 1.0:
        return sprite
    box = sprite.getbbox()
    if not box:
        return sprite
    inverse, cx = 1 / scale, POSE_CENTER_X
    x0 = int((box[0]-cx)*scale+cx) - 1
    y0 = int((box[1]-anchor_y)*scale+anchor_y) - 1
    x1 = int((box[2]-cx)*scale+cx) + 2
    y1 = int((box[3]-anchor_y)*scale+anchor_y) + 2
    source = (x0*inverse + cx*(1-inverse), y0*inverse + anchor_y*(1-inverse),
              x1*inverse + cx*(1-inverse), y1*inverse + anchor_y*(1-inverse))
    part = sprite.convert("RGBa").resize((x1-x0, y1-y0), Image.Resampling.BICUBIC, box=source)
    scaled = Image.new("RGBA", sprite.size)
    scaled.paste(part.convert("RGBA"), (x0, y0))
    return scaled

def day_period(hour):
    if 8<=hour<10:
        return "Ochtend"
    if 10<=hour<17:
        return "Werkblok"
    if hour>=21.5 or hour<6:
        return "Avond"
    return "Vrije tijd"

def application_context(executable,title):
    name = executable.casefold()
    name_and_title = name+" "+title.casefold()
    if any(n in name_and_title for n in ("spotify","youtube music","tidal","foobar2000","apple music")):
        return "Muziek"
    if any(n in name_and_title for n in ("youtube","netflix","twitch","vlc","media player")):
        return "Video"
    if any(n in name_and_title for n in (".pdf","calibre","kindle")):
        return "Lezen"
    if name in ("code.exe","code - insiders.exe","devenv.exe","pycharm64.exe","idea64.exe"):
        return "Programmeren"
    if name in ("winword.exe","notepad.exe","notepad++.exe","excel.exe","powerpnt.exe","outlook.exe"):
        return "Document"
    if name=="explorer.exe":
        return "Verkenner"
    return "Venster" if title else ""

class Pet:
    def __init__(self, desktop=True):
        self.library = AssetLibrary(background=desktop)
        self.choices = ActionChoices(self.library.catalog)
        self.display_scale = 1.0
        self.motion_rate = BASE_MOTION_RATE
        for action in (IDLE_ACTION, "land_short", "trans_land_stand"):
            self.library.get(action)
        for action in ("walk", "walk_profile", "idle_original", "idle_hd"):
            self.library.prefetch(action)
        self.shadow_overlay = win.Overlay(px(112),px(32)) if desktop else None
        self.overlay = win.Overlay(WIDTH,HEIGHT,self.grab,self.drop) if desktop else None
        self.shadow_key = self.shadow_origin = None
        self.area = win.work_area()
        self.x = self.area.right - min(295, max(120, self.area.width // 3))
        self.y = self.area.bottom
        self.mode = "idle"
        self.action = IDLE_ACTION
        self.direction = 1
        self.started = self.last = time.monotonic()
        self.duration = 0
        self.next_window = self.started
        self.next_walk = self.started + 60
        self.next_idle = self.started+55
        self.screen_reaction = None
        self.passive_screen = None
        self.long_after = 90
        self.long_seconds = 15
        self.idle_context = "Recent actief"
        self.last_input_check = 0.0
        self.inactive_for = 0.0
        self.afk_notice_sent = False
        self.period = "Vrije tijd"
        self.walk_speed = 0.0
        self.walk_distance = 0.0
        self.target = self.box = self.close_target = None
        self.previous_corner = None
        self.motion = deque()
        self.vx = self.vy = 0.0
        self.message = ""
        self.shaken_off = False
        self.released_by_mouse = False
        self.auto = True
        self.visible = True
        self.pixels_key = None
        self.font = self.load_font(px(14))
        self.sign_font = self.load_font(px(10))
        self.last_origin = None
        self.title = ""
        self.application = ""
        self.window_context = ""
        self.next_title_read = 0.0
        self.pace = "Standaard"
        self.media_kind = self.media_track = ""
        self.media_energy = self.media_pulse = 0.0
        self.media_next = self.started
        self.media_index = 0
        self.away_kind = PORTALS[0]
        self.sign_title = "Herinnering"
        self.away_for = self.away_until = 0.0
        # "Op bezoek": he is mostly away and drops by every visit_every
        # minutes for visit_length minutes. "Altijd": he stays on screen.
        self.presence = "Altijd"
        self.visit_every, self.visit_length = 20, 5
        self.visit_ends = self.started + self.visit_length*60
        self.last_scene = self.started
        self.drag_point = None
        self.sprite_now = None          # the shown pose: an image, or a recipe to rebuild it
        self.sprite_planted = False
        self.sprite_cache = OrderedDict()  # finished, cropped sprites; idle loops repeat a lot
        self.transition_source = None
        self.transition_planted = False
        self.transition = None
        self.visual_delay = 0.0
        self.phase_offset = 0
        self.sample_pair = None
        self.sample_can_blend = False
        self.pending_preview = None
        self.perch_action = None
        self.on_feeling = None  # callback(event, now) for the inner life
        self.planner = None     # his own plans (plans.Planner); None: the old dice
        self.focus_window = None  # a window he chose himself, instead of the foreground one
        self.nap_until = 0.0
        self.platforms = []
        self.platform = None
        self.support_motion = deque()
        self.next_support = 0.0
        self.stomp_after = False
        self.scan_after = 0.0
        self.climb_to_perch = False
        self.greet_before = 0.0
        self.animation_waiting = False
        self.desk_followup = None
        self.world = WorldActions(self,px,self.u)
        self.idle_queue = deque()
        self.start_idle_sequence(self.started)

    def u(self, value):
        """A body-related distance in sprite units, following the size setting."""
        return px(value) * self.display_scale

    def body(self, pixels):
        """A body-related distance in screen pixels at 100%, following the size setting."""
        return pixels * self.display_scale

    @staticmethod
    def load_font(size):
        try:
            return ImageFont.truetype("segoeui.ttf",size)
        except OSError:
            return ImageFont.load_default()

    def enter(self, mode, now, action=None, duration=0, message=""):
        previous = self.mode
        if previous in WORLD_MODES and mode not in WORLD_MODES:
            self.world.cancel()
        if mode == "idle" and previous != "idle":
            self.next_idle = now + BEHAVIOR_PACES[self.pace]
            action = action or (self.choices.choose("idle", avoid=self.action) if self.auto else IDLE_ACTION)
            self.start_idle_sequence(now)
        action = action or (self.action if mode == "idle" else mode)
        self.visual_delay = 0.0
        self.transition_source = None
        self.transition = None
        if action != self.action:
            if (self.action, action) not in CONTINUOUS_JOINS and previous != "rest":
                self.transition_source = self.current_pose()
                self.transition_planted = self.sprite_planted
            self.phase_offset = 0
        self.mode, self.started = mode, now
        self.action = action
        self.duration = duration
        self.message = message
        self.pixels_key = None
        available = action in self.library.paths
        animation = self.library.request(action) if available else None
        self.animation_waiting = available and animation is None
        if animation is not None:
            self.use_clip_timing(animation)
        if self.library.catalog.get(self.action, {}).get("stride"):
            self.walk_distance = 0.0

    def start_idle_sequence(self, now):
        self.idle_queue.clear()
        previous = self.action
        for group, duration in IDLE_SEQUENCE[1:]:
            action = self.choices.choose(group, avoid=previous)
            self.idle_queue.append((action, duration))
            previous = action
        self.idle_until = now + IDLE_SEQUENCE[0][1]
        self.library.prefetch(self.idle_queue[0][0])

    def advance_idle_sequence(self, now):
        if not self.idle_queue:
            self.enter("idle", now, self.choices.choose("idle", avoid=self.action))
            self.start_idle_sequence(now)
            return
        action, duration = self.idle_queue[0]
        if self.library.request(action) is None:
            return
        self.idle_queue.popleft()
        self.enter("idle", now, action)
        self.idle_until = now + duration
        if self.idle_queue:
            self.library.prefetch(self.idle_queue[0][0])

    def set_auto(self, enabled, now):
        if self.auto == enabled:
            return
        self.auto = enabled
        if self.mode == "idle":
            self.next_idle = now + BEHAVIOR_PACES[self.pace]
            if enabled:
                self.start_idle_sequence(now)
            elif self.action != IDLE_ACTION:
                self.enter("idle", now, IDLE_ACTION)

    def use_clip_timing(self, animation):
        frames, step = animation
        length = len(frames)*step
        if self.mode in ("step", "turn"):
            self.duration = max(self.duration, length / self.motion_rate)
        elif self.mode in SOURCE_TIMED_MODES:
            self.duration = length / self.motion_rate
        elif self.mode=="preview" and self.action=="desk_work":
            length /= self.motion_rate
            self.duration = max(1,math.ceil((self.duration or length)/length))*length

    def set_motion_rate(self, rate):
        if rate != self.motion_rate and self.mode in ("idle", "listening", "drag"):
            now = time.monotonic()
            self.started = now - (now-self.started) * self.motion_rate / rate
        self.motion_rate = rate

    def roam(self, now=None, action=None):
        now = time.monotonic() if now is None else now
        # Moving sideways reads right only in profile; the front-facing walks
        # stay available as animations to play in place.
        action = action or "walk_profile"
        if self.mode in SLEEP_MODES:
            self.preview(action,now=now)
            return
        if self.mode in UNINTERRUPTIBLE:
            self.pending_preview = (action,None,"")
            return
        if self.platform:
            _,box = self.platform
            left,right = box.left+self.u(40),box.right-self.u(40)
            self.x = clamp(self.x,left,right)
            self.direction = -1 if self.x>box.center[0] else 1
            self.walk_goal = clamp(self.x+self.direction*px(170),left,right)
        else:
            self.x = clamp(self.x,self.area.left+self.u(36),self.area.right-self.u(36))
            self.y = self.area.bottom
            direction = self.direction
            step = self.area.width * random.uniform(.28, .53)
            goal = self.x+direction*step
            direction_edge = self.area.right if direction>0 else self.area.left
            crossing = next((area for area in win.display_areas()
                             if area!=self.area and abs(area.bottom-self.area.bottom)<=3
                             and abs((area.left if direction>0 else area.right)-direction_edge)<=6),None)
            if crossing:
                left,right = min(crossing.left,self.area.left),max(crossing.right,self.area.right)
            else:
                left,right = self.area.left,self.area.right
            if not left+self.u(36)<=goal<=right-self.u(36):
                goal = self.x-direction*step
            self.walk_goal = clamp(goal,left+self.u(36),right-self.u(36))
        if abs(self.walk_goal-self.x)<px(14):
            return
        self.direction = 1 if self.walk_goal>self.x else -1
        self.next_walk = now + random.uniform(65, 110)
        self.walk_action = action
        self.step_origin = self.x
        duration = START_TIME / self.motion_rate
        self.step_distance = min(WALK_SPEED * self.motion_rate * duration / 2, abs(self.walk_goal-self.x)*.42)
        first_step = "profile_start" if action == "walk_profile" else "trans_stand_to_step"
        self.enter("step", now, first_step, duration)
        self.library.prefetch(action)
        self.library.prefetch("profile_walk_stop")

    def walk_to(self, goal, now=None):
        """Walk to x=goal on whatever he stands on. False when he is already there."""
        now = time.monotonic() if now is None else now
        if self.mode in UNINTERRUPTIBLE or self.mode in SLEEP_MODES:
            return False
        if self.platform:
            _,box = self.platform
            left,right = box.left+self.u(40),box.right-self.u(40)
        else:
            self.y = self.area.bottom
            left,right = self.area.left+self.u(36),self.area.right-self.u(36)
        self.x = clamp(self.x,left,right)
        self.walk_goal = clamp(goal,left,right)
        if abs(self.walk_goal-self.x)<px(14):
            return False
        self.direction = 1 if self.walk_goal>self.x else -1
        self.walk_action = "walk_profile"
        self.step_origin = self.x
        duration = START_TIME / self.motion_rate
        self.step_distance = min(WALK_SPEED * self.motion_rate * duration / 2, abs(self.walk_goal-self.x)*.42)
        self.enter("step", now, "profile_start", duration)
        self.library.prefetch("walk_profile")
        self.library.prefetch("profile_walk_stop")
        return True

    def nap(self, now, seconds):
        """Sleep on purpose: he does not wake up from the user's typing."""
        if self.mode in UNINTERRUPTIBLE or self.mode in SLEEP_MODES:
            return False
        self.nap_until = now+seconds
        self.enter("doze", now, "trans_doze_sleep", 3.2)
        return True

    def climb_window(self, h, now=None, action=None):
        """Fly up onto the top edge of window h."""
        now = time.monotonic() if now is None else now
        if self.mode in UNINTERRUPTIBLE or not win.valid(h):
            return False
        self.focus_window = h
        if not self.start_scene(perch=True, action=action, now=now, quiet=True):
            self.focus_window = None
            return False
        return True

    def jump_down(self, now=None):
        """Hop off the window he stands on."""
        now = time.monotonic() if now is None else now
        if not self.platform or self.mode in UNINTERRUPTIBLE:
            return False
        _,box = self.platform
        self.direction = -1 if self.x<box.center[0] else 1
        self.fall(now, self.direction*120, clip="fall_glide")
        return True

    def walk_towards(self, goal, dt, max_speed):
        remaining = goal-self.x
        if abs(remaining) < 1:
            self.x = goal
            return True
        acceleration = 370 * self.motion_rate
        target_speed = min(max_speed * self.motion_rate, math.sqrt(2*acceleration*abs(remaining)))
        self.walk_speed += clamp(target_speed-self.walk_speed, -acceleration*dt, acceleration*dt)
        distance = min(abs(remaining), self.walk_speed*dt)
        self.direction = 1 if remaining>0 else -1
        self.x += self.direction*distance
        self.walk_distance += distance
        return False

    def react_to_screen(self, action, now, *, manual=False, patience=25):
        if not manual:
            self.screen_reaction = None if action in (None,"idle") else (action,now+patience)
            return False
        if self.mode != "idle" or action in (None,"idle"):
            return False
        self.preview(action,None if self.library.catalog.get(action, {}).get("stride") else 3,now=now)
        return True

    def observe_passive_screen(self, kind, now, lifespan=32):
        if kind:
            self.passive_screen = (self.target,kind,now+lifespan)

    def observe_media(self,kind,track,energy,pulse,now):
        if kind=="Muziek" and self.media_kind!="Muziek":
            self.media_next = min(self.media_next,now+1)
        self.media_kind,self.media_track = kind,track
        self.media_energy,self.media_pulse = energy,pulse

    def screen_engagement(self,now):
        if self.media_kind in ("Muziek","Video"):
            return "Muziek" if self.media_kind=="Muziek" else "Meekijken"
        if self.passive_screen:
            target,kind,expires = self.passive_screen
            if target==self.target and now<expires and (kind!="Lezen" or self.inactive_for<480):
                return kind
        if self.window_context=="Video" and self.inactive_for<150:
            return "Meekijken"
        if self.window_context=="Lezen" and self.inactive_for<480:
            return "Lezen"
        return None

    def wake_up(self,now):
        self.enter("waking",now,"trans_wake_stand",2.5)

    def resume_idle(self,now):
        self.enter("idle",now)
        if self.pending_preview:
            action,duration,message = self.pending_preview
            self.pending_preview = None
            self.preview(action,duration,message,now=now)
        elif self.auto and now<self.greet_before:
            self.greet_before = 0
            self.preview("interact_eureka",2.4,now=now)

    def preview(self, action, duration=None, message="", *, now=None):
        now = time.monotonic() if now is None else now
        entry = self.library.catalog.get(action)
        if entry is None:
            action = "pose_surprised" if action == "curious" else IDLE_ACTION
        elif entry.get("cropped"):
            action = {
                "desk_shocked": "pose_surprised", "desk_angry": "pose_angry",
                "desk_bored": "pose_bored", "desk_celebrate": "pose_cheer",
            }.get(action, IDLE_ACTION)
        if self.mode in SLEEP_MODES:
            self.pending_preview = (action,duration,message)
            if self.mode!="waking":
                self.wake_up(now)
            return
        if action.startswith("portal_"):
            self.leave(now, action.split("_")[1], seconds=3)
            return
        if self.mode in UNINTERRUPTIBLE:
            self.pending_preview = (action,duration,message)
            if self.mode == "away":
                self.away_until = 0.0
            return
        if self.library.catalog[action].get("stride") and duration is None:
            self.roam(now,action)
            return
        if self.platform is None:
            self.x = clamp(self.x,self.area.left+self.body(75),self.area.right-self.body(75))
            self.y = self.area.bottom
        if action=="desk_work" and self.action!="desk_work":
            self.desk_followup = action,duration,message
            self.enter("desk_intro",now,"trans_desk_sit")
            return
        self.enter("preview",now,action,duration,message)

    def leave(self, now=None, kind=None, seconds=None):
        """Disappear through a portal, stay away a while, then come back elsewhere."""
        now = time.monotonic() if now is None else now
        if self.mode in UNINTERRUPTIBLE or self.mode in SLEEP_MODES:
            return False
        self.away_kind = kind if kind in PORTALS else random.choice(PORTALS)
        self.away_for = random.uniform(90, 300) if seconds is None else seconds
        if self.platform is None:
            self.x = clamp(self.x,self.area.left+self.body(75),self.area.right-self.body(75))
            self.y = self.area.bottom
        self.enter("vanish", now, f"portal_{self.away_kind}_out")
        self.duration = None
        return True

    def come_back(self):
        if self.mode == "away":
            self.away_until = 0.0

    def set_presence(self, presence, every, length, now=None):
        now = time.monotonic() if now is None else now
        changed = presence != self.presence
        self.presence, self.visit_every, self.visit_length = presence, every, length
        if presence == "Altijd":
            self.come_back()
        elif changed:
            self.visit_ends = now + length*60
        elif self.mode == "away":
            self.away_until = min(self.away_until, now + every*60)

    def attention(self, message, title="Herinnering", seconds=12):
        """Hold up a sign. Calls him back first if he is away."""
        self.sign_title = title
        self.preview("sign_still",seconds,message)

    def start_scene(self, *, perch=False, action=None, now=None, quiet=False):
        now = time.monotonic() if now is None else now
        if self.mode in UNINTERRUPTIBLE:
            return False
        self.refresh_window(now, refresh_close=True)
        if self.box is None or self.close_target is None:
            if not quiet:
                self.preview("scared",3,"Open een venster, dan klimt hij erop.")
            return False
        # Only the climb onto the window's top edge is used; the old
        # close-button hang looked wrong and is no longer started.
        self.climb_to_perch = True
        self.perch_action = action
        self.platform = None
        self.last_scene = now
        self.area = win.work_area(self.box.center)
        self.launch_x,self.launch_y = self.x,self.y
        distance = math.hypot(self.x-self.box.left-73,self.y-self.box.top)
        self.ascend_duration = clamp(distance/740,.45,2.8)
        self.direction = 1
        self.enter("ascend",now,"propeller")
        return True

    def refresh_window(self, now, refresh_close=False):
        h = self.focus_window
        if h and not (win.valid(h) and win.visibility(h) and not win.iconic(h)):
            h = self.focus_window = None
        if not h:
            h = win.target_window(self.target)
        if h != self.target:
            self.target, self.close_target = h, None
            self.previous_corner = None
            self.motion.clear()
            self.application = win.window_application(h) if h else ""
            self.next_title_read = 0.0
        if now>=self.next_title_read:
            self.title = win.window_title(h) if h else ""
            self.window_context = application_context(self.application,self.title)
            self.next_title_read = now+1.2
        old_box = self.box
        self.box = win.window_rect(h) if h else None
        if self.box is None:
            self.close_target = None
            self.previous_corner = None
            return
        if self.close_target is None or refresh_close or (old_box and abs(self.box.width-old_box.width)>5):
            x,y,exact = win.close_position(h,self.box)
            self.close_target = (x-self.box.left,y-self.box.top,exact)
        if self.mode in LEDGE_MODES:
            self.area = win.work_area(self.box.center)
        current = (self.box.left,self.box.top)
        if self.previous_corner is not None:
            dx = current[0]-self.previous_corner[0]
            dy = current[1]-self.previous_corner[1]
            if abs(dx)>=3 or abs(dy)>=3:
                self.motion.append((now,dx,dy))
        self.previous_corner = current
        while self.motion and now-self.motion[0][0] > .72:
            self.motion.popleft()

    def shaken(self, sensitivity=1, motion=None):
        motion = self.motion if motion is None else motion
        horizontal = [dx for _,dx,_ in motion if abs(dx)>=5]
        vertical = [dy for _,_,dy in motion if abs(dy)>=5]
        for moves in (horizontal,vertical):
            if sum(abs(d) for d in moves) >= 55*sensitivity:
                if any(a*b < 0 for a,b in zip(moves,moves[1:])):
                    return True
        return False

    def target_point(self):
        return self.box.left+self.close_target[0],self.box.top+self.close_target[1]

    def landing_platform(self,x,old_y,new_y):
        hits = []
        covered = []
        for handle,rect in self.platforms:
            margin = min(self.u(30),rect.width//4)
            if (rect.left+margin<=x<=rect.right-margin
                    and old_y<=rect.top<=new_y
                    and self.area.top+px(90)<=rect.top<self.area.bottom
                    and not any(a<=rect.top<b for a,b in covered)):
                hits.append((handle,rect))
            if rect.left<=x<=rect.right:
                covered.append((rect.top,rect.bottom))
        return min(hits,key=lambda item:item[1].top,default=None)

    def update_support(self,now):
        if self.platform is None:
            return
        handle,previous = self.platform
        current = win.window_rect(handle) if win.visibility(handle) and not win.iconic(handle) else None
        if current is None:
            self.platforms = [(other,box) for other,box in self.platforms if other!=handle]
            self.fall(now,0)
            if self.on_feeling:
                self.on_feeling("grond_weg", now)
            return
        delta = current.left-previous.left
        if abs(delta)>=3 or abs(current.top-previous.top)>=3:
            self.support_motion.append((now,delta,current.top-previous.top))
        while self.support_motion and now-self.support_motion[0][0] > .72:
            self.support_motion.popleft()
        if self.mode not in UNINTERRUPTIBLE and self.shaken(.8, self.support_motion):
            # Shaken off his window: he tumbles down the way it last moved.
            push = sum(dx for _,dx,_ in list(self.support_motion)[-3:])
            self.support_motion.clear()
            self.platform = None
            self.fall(now, clamp(push*9, -285, 285), shaken=True)
            return
        candidate_x = self.x + delta
        area = win.work_area((round(candidate_x), current.top))
        if (not current.left + self.u(18) <= candidate_x <= current.right - self.u(18)
                or not area.left <= candidate_x < area.right
                or not area.top + px(70) <= current.top < area.bottom):
            self.fall(now,0)
            return
        self.area = area
        self.x = candidate_x
        if self.mode == "roam":
            self.walk_goal += delta
        elif self.mode == "step":
            self.step_origin += delta
            self.walk_goal += delta
        elif self.mode == "turn":
            self.stop_origin += delta
            self.stop_goal += delta
        self.platform = (handle,current)
        self.y = current.top

    def fall(self,now,direction=None,*,shaken=False,by_mouse=False,clip=None):
        dx = self.motion[-1][1] if self.motion else 0
        self.vx = clamp(direction * .63 if by_mouse and direction is not None else
                        direction if direction is not None else dx * 11, -285, 285)
        self.vy = 30
        self.released_by_mouse = by_mouse
        self.shaken_off = shaken
        support = self.landing_platform(self.x,self.y,self.area.bottom)
        floor = support[1].top if support else self.area.bottom
        span = max(0,floor-self.y)
        self.fall_contact_time = max(.03,(math.sqrt(self.vy**2+2*GRAVITY*span)-self.vy)/GRAVITY-.02)
        self.platform = None
        self.support_motion.clear()
        self.focus_window = None
        if clip and clip in self.library.catalog and span > px(35):
            pass  # he chose to jump down
        elif span <= px(35):
            clip = "land_short"
        else:
            group = "fall-close" if span <= px(105) else "fall"
            clip = self.choices.choose(group, avoid=self.action) or "trans_land_stand"
        self.library.get(clip)
        self.enter("fall", now, clip)

    def grab(self):
        if not self.visible or self.mode in ("grab_pending","drag","rest"):
            return
        x,y = win.mouse_position()
        self.drag_point = (x,y)
        self.drag_offset = (self.x-x,self.y-y)
        self.drag_speed = 0.0
        self.drag_motion = 0.0
        self.drag_origin = (x,y)
        self.grabbed_platform = self.platform
        self.drag_time = time.monotonic()
        self.drag_started = self.drag_time
        self.before_grab = self.mode,self.action,self.started,self.duration,self.message
        self.mode = "grab_pending"

    def begin_drag(self,now):
        self.platform = None
        self.world.cancel()
        self.enter("drag", now, "idle")
        self.move_with_mouse(now)

    def move_with_mouse(self,now):
        x,y = win.mouse_position()
        previous_x,previous_y = self.drag_point
        if (x,y) != self.drag_point:
            elapsed = max(.01,now-self.drag_time)
            self.drag_speed = clamp((x-previous_x)/elapsed,-650,650)
            self.drag_motion = math.hypot(x-previous_x,y-previous_y)/elapsed
            self.drag_time = now
            self.drag_point = (x,y)
        self.area = win.work_area((x,y))
        self.x = x+self.drag_offset[0]
        self.y = y+self.drag_offset[1]

    def pick_drag_pose(self,now):
        if now-self.drag_started<.65 or now-self.started<.75:
            return
        if now-self.drag_time>.65:
            action = "idle"
        elif self.drag_motion>930:
            action = "surprised_jump"
        elif self.drag_speed<-165:
            action = "look_around"
        elif self.drag_motion>220:
            action = "look_around"
        else:
            action = "idle"
        if action!=self.action:
            self.enter("drag",now,action)

    def drop(self):
        if self.mode not in ("grab_pending","drag"):
            return
        now = time.monotonic()
        if self.mode=="grab_pending":
            mode,action,started,duration,message = self.before_grab
            held_for = now-self.drag_started
            self.drag_point = None
            self.mode,self.action,self.started,self.duration,self.message=mode,action,started+held_for,duration,message
            self.pixels_key = None
            if mode == "idle":
                self.idle_until += held_for
            if mode == "idle" and self.pending_preview:
                self.resume_idle(now)
                return
            if held_for < .55 and mode not in (*LEDGE_MODES, *WORLD_MODES, "fall", "land"):
                action = self.choices.choose("click", avoid=self.action)
                self.preview(action, 1.8, now=now)
            return
        self.move_with_mouse(now)
        speed = self.drag_speed if now-self.drag_time < .12 else 0
        self.drag_point = None
        self.x = clamp(self.x,self.area.left+self.u(40),self.area.right-self.u(40))
        self.fall(now,speed,by_mouse=True)

    def choose_spontaneous(self, now):
        engagement = self.screen_engagement(now) if self.inactive_for >= 20 else None
        cue, self.screen_reaction = self.screen_reaction, None
        if engagement:
            action = {"Lezen": "interact_books_wave", "Muziek": "music"}.get(engagement)
            if action is None:
                action = self.choices.choose("idle", avoid=self.action)
            self.preview(action, self.long_seconds, now=now)
            return
        if self.inactive_for >= 300:
            if self.afk_notice_sent:
                self.enter("doze", now, "trans_doze_sleep", 3.2)
            else:
                self.afk_notice_sent = True
                self.preview(self.choices.choose("attention"), 3, now=now)
            return
        if now >= self.next_walk and self.inactive_for < self.long_after and not self.platform:
            self.roam(now)
            return
        if self.world.start_cleanup(now=now, due=True):
            return
        if self.inactive_for >= self.long_after:
            if self.world.auto_window and now >= self.world.next_window_act and random.random() < .20:
                if self.world.start_window(pull=random.choice((True, False)), now=now):
                    return
            if self.presence == "Altijd" and random.random() < .15 and self.leave(now, seconds=random.uniform(120, 480)):
                return
            group = "evening" if self.period == "Avond" else "rest"
            self.preview(self.choices.choose(group, avoid=self.action), self.long_seconds, now=now)
            return
        if cue and now <= cue[1]:
            action = cue[0]
            self.preview(action, None if self.library.catalog.get(action, {}).get("stride") else 3, now=now)
            return
        context_action = {"Programmeren": "desk_work", "Document": "read",
                          "Verkenner": "interact_magnify"}.get(self.window_context)
        if context_action and random.random() < .27:
            self.preview(context_action, 4, now=now)
            return
        if (self.period == "Werkblok" and self.box and self.box.top >= self.area.top + px(110)
                and random.random() < .18):
            action = self.choices.choose("desk", avoid=self.action)
            if self.platform and self.platform[0] == self.target:
                self.preview(action, 6, now=now)
            else:
                self.start_scene(perch=True, action=action, now=now)
            return
        if (self.presence == "Altijd" and random.random() < (.07 if self.pace == "Actief" else .04)
                and self.leave(now, seconds=random.uniform(45, 150))):
            return
        quiet = {"Ochtend": "morning", "Avond": "evening"}.get(self.period, "quiet")
        groups = [quiet, "walk"]
        if self.pace != "Rustig" and not self.platform and self.period != "Avond":
            groups.append("play")
        group = random.choices(groups, weights=[5, 2, 3 if self.pace == "Actief" else 1][:len(groups)])[0]
        if group == "walk":
            self.roam(now)
        else:
            self.preview(self.choices.choose(group, avoid=self.action), now=now)

    def tick(self,now=None):
        now = time.monotonic() if now is None else now
        dt = clamp(now-self.last,0,.10)
        self.last = now
        if self.animation_waiting or (self.mode in ("preview", "vanish", "appear") and self.duration is None):
            animation = self.library.request(self.action)
            if animation is not None:
                self.use_clip_timing(animation)
                if self.animation_waiting and self.mode in WAIT_FOR_ANIMATION_MODES:
                    self.started = now
                if self.mode in ("preview", "vanish", "appear") and self.duration is None:
                    frames,step=animation
                    self.duration = len(frames) * step / self.motion_rate
                self.animation_waiting = False
        # A cold load must not use up the opening of a scripted clip. Physics
        # states such as falling and swinging keep their own wall-clock timing.
        waiting = self.animation_waiting and self.mode in WAIT_FOR_ANIMATION_MODES
        age = 0 if waiting else now-self.started
        if now>=self.last_input_check:
            old_inactive = self.inactive_for
            self.inactive_for = win.idle_seconds()
            clock = time.localtime()
            self.period = day_period(clock.tm_hour+clock.tm_min/60)
            if self.inactive_for<20:
                self.afk_notice_sent = False
            if old_inactive>=self.long_after and self.inactive_for<1.6:
                self.greet_before = now+6
            self.last_input_check = now+.45
        if now>=self.scan_after:
            self.platforms = win.window_platforms()
            self.scan_after = now+.65
        if now>=self.next_window:
            previous = self.target
            self.refresh_window(now)
            self.next_window = now+.020 if self.mode in LEDGE_MODES else now+.40
            if (self.target != previous or self.box is None) and self.mode in LEDGE_MODES:
                self.fall(now)
                age = 0
        if self.platform and now>=self.next_support:
            # Fast enough to feel a window being shaken under him.
            self.next_support = now+.05
            self.update_support(now)
        mode = self.mode
        if (mode == "idle" and self.presence == "Op bezoek" and self.visible and now >= self.visit_ends
                and self.leave(now, seconds=self.visit_every*60)):
            return
        if mode == "idle":
            engagement = self.screen_engagement(now) if self.inactive_for>=20 else None
            self.idle_context = engagement or ("Afwezig" if self.inactive_for>=self.long_after else "Recent actief")
            if now<self.greet_before and self.auto and self.visible:
                self.greet_before = 0
                self.preview("interact_eureka",2.4,now=now)
            elif (self.auto and self.visible and self.media_kind=="Muziek"
                    and self.media_energy>.012 and now>=self.media_next):
                self.media_index += 1
                energetic = self.media_energy>.075 and self.pace!="Rustig" and self.media_index%2==0
                self.media_next = now+BEHAVIOR_PACES[self.pace]+7
                self.enter("listening", now, self.choices.choose("dance" if energetic else "listen"), 7)
            elif (self.auto and self.visible and self.planner is not None and self.planner.enabled
                    and self.planner.drive(now)):
                pass  # his own plan took over
            elif self.auto and self.visible and now >= self.idle_until:
                # The default pace lets a complete one-minute idle sequence
                # finish. Active mode can still make a larger move earlier.
                planning = self.planner is not None and self.planner.enabled
                if not planning and now >= self.next_idle and (self.pace == "Actief" or not self.idle_queue):
                    self.next_idle = now + BEHAVIOR_PACES[self.pace]
                    self.choose_spontaneous(now)
                if self.mode == "idle":
                    self.advance_idle_sequence(now)
        elif mode=="listening" and (age>=self.duration or (age>1.3 and self.media_kind!="Muziek")):
            self.resume_idle(now)
        elif mode in WORLD_MODES:
            self.world.step(now,age)
        elif mode == "step":
            progress = clamp(age / self.duration, 0, 1)
            self.x = self.step_origin + self.direction * self.step_distance * progress**2
            if progress >= 1:
                self.walk_speed = 2 * self.step_distance / self.duration
                self.enter("roam", now, self.walk_action)
        elif mode in ("roam", "return"):
            remaining = abs(self.walk_goal - self.x)
            duration = STOP_TIME / self.motion_rate
            braking_distance = max(4, self.walk_speed * duration / 2)
            if mode == "roam" and remaining <= braking_distance:
                self.stop_origin = self.x
                self.stop_goal = self.walk_goal
                self.reverse_after_turn = not self.platform and min(
                    self.walk_goal-self.area.left, self.area.right-self.walk_goal) <= self.u(54)
                stopping = "profile_walk_stop" if self.walk_action == "walk_profile" else "trans_stand_to_step"
                self.enter("turn", now, stopping, duration)
            elif self.walk_towards(self.walk_goal, dt, WALK_SPEED):
                self.resume_idle(now)
            if self.platform is None and not self.area.left <= self.x < self.area.right:
                self.area = win.work_area((round(self.x), self.area.bottom-10))
        elif mode == "turn":
            progress = clamp(age / self.duration, 0, 1)
            self.x = self.stop_origin + (self.stop_goal-self.stop_origin) * (1-(1-progress)**2)
            if progress >= 1:
                if self.reverse_after_turn:
                    self.direction *= -1
                self.resume_idle(now)
        elif mode in ("doze","asleep"):
            self.idle_context = "Slaapt" if mode=="asleep" else "Dommelt in"
            napping = now<self.nap_until
            if self.nap_until and not napping:
                self.nap_until = 0.0
                self.wake_up(now)
            elif not napping and (self.inactive_for<1.6 or self.screen_engagement(now)):
                if mode=="doze" and age<1.15:
                    self.resume_idle(now)
                else:
                    self.wake_up(now)
            elif mode=="doze" and age>=self.duration:
                self.enter("asleep",now,"sleep")
        elif mode == "waking" and age>=self.duration:
            self.resume_idle(now)
        elif mode == "grab_pending":
            if not win.left_button_down() or not self.visible:
                self.drop()
            elif math.dist(win.mouse_position(),self.drag_origin)>=px(5):
                self.begin_drag(now)
        elif mode == "drag":
            if win.left_button_down() and self.visible:
                self.move_with_mouse(now)
                self.pick_drag_pose(now)
            else:
                self.drop()
        elif mode == "preview":
            if self.action=="desk_work" and not self.animation_waiting:
                self.library.request("trans_desk_stand")
            if self.duration is not None and not self.animation_waiting and age>=self.duration:
                if self.stomp_after:
                    self.stomp_after = False
                    self.direction = 1 if self.x>self.area.center[0] else -1
                    self.walk_goal = self.area.right+self.u(75) if self.direction == 1 else self.area.left-self.u(75)
                    self.enter("stomp",now,"walk_angry")
                elif self.action=="desk_work":
                    self.enter("desk_outro",now,"trans_desk_stand")
                else:
                    self.enter("idle",now)
        elif mode=="desk_intro" and not self.animation_waiting:
            action,duration,message = self.desk_followup
            self.library.request(action)
            if age>=self.duration:
                self.desk_followup = None
                self.enter("preview",now,action,duration,message)
        elif mode=="desk_outro" and not self.animation_waiting and age>=self.duration:
            self.resume_idle(now)
        elif mode=="vanish" and self.duration is not None and not self.animation_waiting and age>=self.duration:
            self.enter("away", now, self.action)
            self.away_until = now + (1 if self.pending_preview else self.away_for)
        elif mode=="away" and (now>=self.away_until or now<self.greet_before):
            # Come back somewhere else on the desktop, facing into the screen.
            self.platform = None
            self.area = win.work_area()
            margin = self.body(110)
            self.x = random.uniform(self.area.left+margin, max(self.area.left+margin, self.area.right-margin))
            self.y = self.area.bottom
            self.direction = 1 if self.x < self.area.center[0] else -1
            self.enter("appear", now, f"portal_{self.away_kind}_in")
            self.duration = None
        elif mode=="appear" and self.duration is not None and not self.animation_waiting and age>=self.duration:
            self.visit_ends = now + self.visit_length*60
            self.resume_idle(now)
        elif mode in LEDGE_MODES and self.box is not None:
            tx,ty = self.target_point()
            if mode == "ascend":
                t = clamp(age/self.ascend_duration,0,1)
                ease = t*t*(3-2*t)
                edge_x = clamp(self.box.left+px(55),self.area.left+self.body(55),self.area.right-self.body(55))
                edge_y = max(self.area.top+14,self.box.top)
                self.x = self.launch_x+(edge_x-self.launch_x)*ease
                self.y = self.launch_y+(edge_y-self.launch_y)*ease-22*math.sin(math.pi*t)
                if t>=1:
                    if self.climb_to_perch:
                        self.platform = (self.target,self.box)
                        self.focus_window = None
                        self.enter("idle",now)
                        if self.pending_preview:
                            action,duration,message = self.pending_preview
                            self.pending_preview = None
                            self.preview(action,duration,message,now=now)
                        elif self.perch_action:
                            self.preview(self.perch_action,6,now=now)
                        self.perch_action=None
                    else:
                        self.enter("approach",now,"walk")
            elif mode == "approach":
                if self.walk_towards(tx-44,dt,px(142)):
                    self.enter("reach",now,"jump")
                self.y = max(self.area.top+14,self.box.top)
            elif mode == "reach":
                progress = clamp(age/.72,0,1)
                self.x = tx-44+44*progress
                floor = max(self.area.top+14,self.box.top)
                drop = clamp((progress-.32)/.68,0,1)
                ease = drop*drop*(3-2*drop)
                self.y = floor + (ty+HANG_DROP-floor)*ease - 22*math.sin(math.pi*progress)
                if progress>=1:
                    self.motion.clear()
                    self.enter("hang",now)
            elif mode == "hang":
                self.x,self.y = tx,ty+HANG_DROP
                shaken = self.shaken()
                if shaken or age>9:
                    self.fall(now,None if shaken else -115,shaken=shaken)
        elif mode == "fall":
            old_y = self.y
            self.x = clamp(self.x + self.vx * dt, self.area.left + self.body(52), self.area.right - self.body(52))
            self.vx *= math.exp(-2.8 * dt)
            self.y += self.vy * dt + .5 * GRAVITY * dt**2
            self.vy += GRAVITY * dt
            self.platform = self.landing_platform(self.x,old_y,self.y)
            if self.platform or self.y>=self.area.bottom:
                self.y=self.platform[1].top if self.platform else self.area.bottom
                clip = self.action
                animation = self.library.request(clip)
                if animation is not None:
                    frames, step = animation
                    self.land_frames = len(frames)
                    self.land_start_frame = contact_index(self.library.catalog[clip], self.land_frames)
                    duration = (self.land_frames - self.land_start_frame) * step
                else:
                    clip = "land"
                    duration = .65
                self.enter("land",now,clip,duration)
        elif mode == "land" and age>=self.duration and self.landing_finished():
            if self.pending_preview:
                action,duration,message = self.pending_preview
                self.pending_preview = None
                self.preview(action,duration,message,now=now)
            elif self.released_by_mouse or not self.shaken_off:
                self.greet_before = 0
                self.enter("idle", now, IDLE_ACTION)
            else:
                # First the feeling, then he stomps off in a huff.
                self.shaken_off = False
                self.stomp_after = self.platform is None  # on a lower window he just sulks
                if self.on_feeling:
                    self.on_feeling("geschud", now)
                self.enter("preview", now, random.choice(("strong_anger","angry","frown")), 2.4)
        elif mode == "stomp":
            if self.walk_towards(self.walk_goal,dt,px(174)):
                self.enter("rest",now)
        elif mode == "rest" and (age>3):
            from_right = self.x>=self.area.center[0]
            self.x = self.area.right+self.u(75) if from_right else self.area.left-self.u(75)
            self.walk_goal = self.area.right-self.body(110) if from_right else self.area.left+self.body(110)
            self.y = self.area.bottom
            self.direction = -1 if from_right else 1
            self.enter("return",now,"walk_profile")
        self.world.react(now)
        if self.planner is not None:
            self.planner.watch(now)
        self.render(now)

    def render(self, now):
        if not self.overlay:
            return
        if not self.visible or self.mode in ("rest", "away"):
            self.overlay.hide()
            self.hide_shadow()
            self.pixels_key = None
            return
        action = self.action
        if self.mode in AWAY_MODES:
            self.hide_shadow()
        else:
            self.draw_shadow()
        if self.mode=="grab_pending":
            return
        if self.animation_waiting and self.mode in WAIT_FOR_ANIMATION_MODES:
            return
        animation = self.library.request(action)
        if animation is None:
            origin = (round(self.x-ANCHOR_X),round(self.y-ANCHOR_Y))
            if self.last_origin is not None and origin!=self.last_origin:
                self.overlay.draw(*origin)
                self.last_origin = origin
            return
        frames,step = animation
        age = max(0,now-self.started)
        entry = self.library.catalog[action]
        mirrored = (self.direction == -1) != (action == "trans_wake_stand")
        if self.transition_source is not None and self.transition is None:
            self.prepare_transition(frames, entry, step, age, now, mirrored)
        visual_age = max(0, age - self.visual_delay)
        position = self.frame_index(action, entry, visual_age, step, len(frames))
        index = int(position)
        fraction = min(SUBSTEPS-1, round((position - index) * SUBSTEPS))
        index = (index + self.phase_offset) % len(frames)
        following = (index + 1) % len(frames)
        if following == 0 and (entry["once"] or self.mode == "idle" and self.action not in self.choices.groups["idle"]):
            fraction = 0
        if following == index:
            fraction = 0
        origin_x,origin_y = self.x-ANCHOR_X,self.y-ANCHOR_Y
        bounce = min(5,round(self.media_pulse*14)) if self.mode=="listening" else 0
        phase = None
        if self.transition is not None:
            phase = clamp(round((now-self.transition_at) / self.transition_duration * 20), 0, 20)
            if phase == 20:
                self.transition_source = None
                self.transition = None
        key = (action, index, self.direction, self.mode, self.message, phase, bounce,
               fraction, self.display_scale)
        if key != self.pixels_key:
            anchor_y = POSE_HAND_Y if entry["support"] == "hands" else POSE_FOOT_Y
            recipe = (action, index, following, fraction, mirrored, bounce)
            if self.transition is not None:
                mix = phase / 20
                sprite = self.transition.frame(mix * mix * (3 - 2*mix))
                self.sprite_now = sprite
                finished = self.finish_sprite(sprite, anchor_y)
            else:
                self.sprite_now = recipe
                cache_key = (*recipe, self.display_scale, anchor_y)
                finished = self.sprite_cache.get(cache_key)
                if finished is None:
                    sprite = self.build_pose(frames, *recipe[1:])
                    finished = self.sprite_cache[cache_key] = self.finish_sprite(sprite, anchor_y)
                    while len(self.sprite_cache) > SPRITE_CACHE:
                        self.sprite_cache.popitem(last=False)
                else:
                    self.sprite_cache.move_to_end(cache_key)
            self.sprite_planted = self.is_planted(entry)
            crop, bounds, alpha = finished
            if bounds:
                x0,y0,x1,y1 = bounds
                self.overlay.client_box = (SPRITE_X+x0,SPRITE_Y+y0,SPRITE_X+x1,SPRITE_Y+y1)
                self.overlay.hit_alpha = alpha
                self.overlay.hit_origin = SPRITE_X+x0, SPRITE_Y+y0
            if self.message:
                canvas = Image.new("RGBA",(WIDTH,HEIGHT))
                if bounds:
                    canvas.alpha_composite(crop,(SPRITE_X+bounds[0],SPRITE_Y+bounds[1]))
                self.draw_message(ImageDraw.Draw(canvas),self.message,sign=action=="sign_still")
                canvas = canvas.convert("RGBa")
            else:
                # Only the figure is converted; the rest of the window stays empty.
                canvas = Image.new("RGBa",(WIDTH,HEIGHT))
                if bounds:
                    canvas.paste(crop.convert("RGBa"),(SPRITE_X+bounds[0],SPRITE_Y+bounds[1]))
            self.overlay.draw(origin_x,origin_y,canvas.tobytes("raw","BGRa"))
            if self.pixels_key is None:
                self.overlay.reveal()
            self.pixels_key = key
        elif self.last_origin != (round(origin_x),round(origin_y)):
            self.overlay.draw(origin_x,origin_y)
        self.last_origin = (round(origin_x),round(origin_y))

    def build_pose(self, frames, index, following, fraction, mirrored, bounce):
        """The pose for one frame: blended towards the next, mirrored, bounced."""
        sprite = frames[index]
        if fraction:
            pair = self.action, index, following
            if pair != self.sample_pair:
                self.sample_pair = pair
                self.sample_can_blend = pose_gap(pose_thumb(sprite), pose_thumb(frames[following])) < 6
            if self.sample_can_blend:
                sprite = blend_pose(sprite, frames[following], fraction / SUBSTEPS)
        if mirrored:
            sprite = ImageOps.mirror(sprite)
        if bounce:
            scale = 1+.007*bounce
            foot = POSE_FOOT_Y
            sprite = sprite.transform(sprite.size,Image.Transform.AFFINE,
                                      (1,0,0,0,scale,foot*(1-scale)),Image.Resampling.BICUBIC)
        return sprite

    def finish_sprite(self, sprite, anchor_y):
        """Scale and crop a pose: (crop, bounds, alpha crop)."""
        sprite = scale_pose(sprite, self.display_scale, anchor_y)
        bounds = sprite.getbbox()
        if not bounds:
            return None, None, None
        crop = sprite.crop(bounds)
        return crop, bounds, crop.getchannel("A")

    def current_pose(self):
        """The unscaled pose now on screen, rebuilt from its recipe if needed."""
        pose = self.sprite_now
        if pose is None or isinstance(pose, Image.Image):
            return pose
        action, index, following, fraction, mirrored, bounce = pose
        animation = self.library.cache.get(action)
        if animation is None or index >= len(animation[0]):
            return None
        return self.build_pose(animation[0], index, following % len(animation[0]), fraction, mirrored, bounce)

    def frame_index(self, action, entry, age, step, count):
        if self.mode in ("roam", "return", "approach", "stomp"):
            stride = entry.get("stride", 88) * self.display_scale
            return self.walk_distance * count / stride % count
        if self.mode == "window_act":
            return min(age / self.duration, 1) * (count - 1)
        if entry.get("contact_fraction") is not None:
            contact = contact_index(entry, count)
            if self.mode == "fall":
                progress = age / self.fall_contact_time
                return min(progress * contact, contact - 1)
            if self.mode == "land":
                return min(self.land_start_frame + age / step, count - 1)
        if self.mode == "land":
            return min(age / self.duration * count, count - 1)
        idle_activity = self.mode == "idle" and any(
            group in ("idle-gesture", "idle-hobby") for group in entry.get("groups", ())
        )
        if entry["once"] or idle_activity:
            if self.mode == "turn" and action == "trans_stand_to_step":
                return max(0, (1 - age / self.duration) * (count - 1))
            if self.mode in ("step", "turn", "doze", "waking", *SOURCE_TIMED_MODES):
                return min(age / self.duration * count, count - 1)
            return min(age * self.motion_rate / step, count - 1)
        return age * self.motion_rate / step % count

    def shown_frame(self,mode,action):
        key = self.pixels_key
        return key[1] if key and key[0]==action and key[3]==mode else -1

    def landing_finished(self):
        if "contact_fraction" not in self.library.catalog[self.action] or not self.overlay or not self.visible:
            return True
        animation = self.library.request(self.action)
        return animation is None or self.shown_frame("land", self.action) == len(animation[0]) - 1

    def prepare_transition(self, frames, entry, step, age, now, mirrored):
        count = len(frames)
        def indexed(elapsed):
            return int(self.frame_index(self.action, entry, elapsed, step, count))

        source = pose_thumb(self.transition_source)
        can_hold = self.mode in ("idle", "preview", "asleep", "listening")
        position = indexed(0 if can_hold else age)
        can_match = (self.action in PHASE_MATCH_ACTIONS or entry.get("stride")
                     or self.mode == "idle" and "idle" in entry.get("groups", ()))
        preview_loop = self.mode == "preview" and not entry["once"] and "click" in entry.get("groups", ())
        if (can_match or preview_loop) and count > 2:
            limit = min(count, max(3, count // 3)) if preview_loop else count
            samples = set(range(0, limit, max(1, limit // 15))) | {position}
            nearest = min(samples, key=lambda i: pose_gap(source, pose_thumb(frames[i], mirrored)))
            self.phase_offset = (nearest - position) % count
        index = (position + self.phase_offset) % count
        gap = pose_gap(source, pose_thumb(frames[index], mirrored))
        duration = clamp(.15 + gap * .010, .16, .30) if can_hold else .135
        if can_hold:
            # The tween arrives at the exact first displayed pose. Don't let
            # the incoming clip advance behind it and jump at the hand-off.
            self.visual_delay = age + duration
            if self.mode == "preview" and self.duration is not None:
                self.duration += duration
        elif self.mode == "fall":
            duration = max(.035, min(.12, self.fall_contact_time - age))
        if not can_hold:
            if self.mode in ("roam", "return", "approach", "stomp"):
                stride = entry.get("stride", 88) * self.display_scale
                advance = self.walk_speed * duration * count / stride
                index = int(position + advance + self.phase_offset) % count
            else:
                index = (indexed(age + duration) + self.phase_offset) % count
        target = ImageOps.mirror(frames[index]) if mirrored else frames[index]
        ground = POSE_FOOT_Y if self.transition_planted and self.is_planted(entry) else None
        self.transition = PoseTransition(self.transition_source, target, ground=ground)
        self.transition_at = now
        self.transition_duration = duration

    def is_planted(self, entry):
        return bool(entry.get("footline")) and self.mode in (
            "idle", "preview", "step", "roam", "turn", "return", "approach", "listening",
        )

    def hide_shadow(self):
        if self.shadow_overlay and self.shadow_key is not None:
            self.shadow_overlay.hide()
            self.shadow_key = self.shadow_origin = None

    def draw_shadow(self):
        if self.platform:
            floor = self.platform[1].top
        elif self.mode=="approach":
            floor = self.y
        else:
            beneath = self.landing_platform(self.x,self.y,self.area.bottom)
            floor = beneath[1].top if beneath else self.area.bottom
        gap = max(0,floor-self.y)
        if gap>=px(185):
            self.hide_shadow()
            return
        airborne_pose = self.library.catalog[self.action]["support"]=="air"
        if airborne_pose and self.mode=="preview":
            gap = max(gap,px(25))
        step = min(9,round(gap/px(185)*9))
        w,h = self.shadow_overlay.size.cx,self.shadow_overlay.size.cy
        origin = (round(self.x-w/2),round(floor-h/2+px(2)))
        key = (step, self.display_scale)
        if key!=self.shadow_key:
            alpha = Image.new("L",(w,h),0)
            rw = round(self.u(41-step*3))
            rh = round(self.u(5.2-step*.28))
            ImageDraw.Draw(alpha).ellipse((w//2-rw,h//2-rh,w//2+rw,h//2+rh),
                                          fill=max(5,94-step*9))
            alpha = alpha.filter(ImageFilter.GaussianBlur(self.u(2+step*.25)))
            image = Image.new("RGBA",(w,h),(8,12,17,0))
            image.putalpha(alpha)
            self.shadow_overlay.draw(*origin,image.convert("RGBa").tobytes("raw","BGRa"))
            if self.shadow_key is None:
                self.shadow_overlay.reveal()
                self.shadow_overlay.below(self.overlay)
            self.shadow_key = key
        elif origin!=self.shadow_origin:
            self.shadow_overlay.draw(*origin)
        self.shadow_origin = origin

    def draw_message(self,draw,message,sign=False):
        words = message.split()
        if sign:
            board_x, original_top = self.library.catalog["sign_still"]["board_center"]
            board_top = ANCHOR_Y + round((original_top - ANCHOR_Y) * self.display_scale)
            width = 76 * self.display_scale
            board_lines, pending = [], ""
            for word in words:
                candidate = (pending+" "+word).strip()
                if pending and draw.textlength(candidate,font=self.sign_font)>width:
                    board_lines.append(pending)
                    pending=word
                else:
                    pending=candidate
            board_lines.append(pending)
            if len(board_lines)<=2 and all(draw.textlength(line,font=self.sign_font)<=width for line in board_lines):
                top = board_top-px(5)*(len(board_lines)-1)
                for i,line in enumerate(board_lines):
                    draw.text((board_x,top+px(10*i)),line,anchor="mm",font=self.sign_font,fill="#283242")
                return
            draw.text((board_x,board_top),self.sign_title,anchor="mm",font=self.sign_font,fill="#283242")
        lines, line = [], ""
        for word in words:
            new = (line+" "+word).strip()
            if draw.textlength(new,font=self.font)>px(211) and line:
                lines.append(line)
                line=word
            else:
                line=new
        lines.append(line)
        if len(lines)>3:
            lines = lines[:3]
            lines[-1] += "…"
        y = 55-17*len(lines) if sign else 67-17*len(lines)
        draw.rounded_rectangle(tuple(map(px,(13,y-8,247,y+17*len(lines)+4))),radius=px(10),
                               fill=(24,40,58,246),outline=(125,199,244,255),width=px(2))
        for i,line in enumerate(lines):
            while draw.textlength(line,font=self.font)>px(212):
                line = line[:-2]+"…"
            draw.text((ANCHOR_X,px(y+17*i)),line,anchor="mt",font=self.font,fill="white")

    def close(self):
        self.library.close()
        self.world.close()
        if self.shadow_overlay:
            self.shadow_overlay.close()
        if self.overlay:
            self.overlay.close()









