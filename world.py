import math
import time

from props import DesktopProp
import windows as win


WORLD_MODES = ("window_approach","window_act","prop_place","prop_approach",
               "prop_carry")
AVAILABLE = ("idle","preview","step","roam","turn","asleep","doze")
PROP_ACTIONS = {"folder":"carry_box"}


class WorldActions:
    def __init__(self,pet,px,u=None):
        # px: fixed sprite units; u: body distances that follow the size setting.
        self.pet,self.px,self.u = pet,px,u or px
        self.items = []
        self.window = None
        self.item = None
        self.kind = None
        self.relocate = False
        self.auto_window = False
        self.cursor_nudge = False
        self.next_window_act = 0.0
        self.next_poll = 0.0
        self.react_after = 0.0
        self.cursor = None
        self.cursor_still = None
        self.has_bitten = False
        self.last_window = None
        self.peek_edge = None

    def surface_y(self):
        return self.pet.platform[1].top if self.pet.platform else self.pet.area.bottom

    def depart(self,now):
        pet = self.pet
        self.cancel()
        if pet.y<self.surface_y()-self.px(16) and pet.platform is None:
            pet.fall(now,0)
        else:
            pet.y = self.surface_y()
            pet.resume_idle(now)

    def start_window(self,pull=False,now=None):
        now = time.monotonic() if now is None else now
        pet = self.pet
        if pet.mode not in AVAILABLE:
            return False
        pet.refresh_window(now,refresh_close=False)
        h,box = pet.target,pet.box
        if not h or not box or win.zoomed(h):
            return False
        area = win.work_area(box.center)
        min_left,max_left = area.left+self.px(10),area.right-box.width-self.px(10)
        reach = (64 if pull else 78) * pet.display_scale
        candidates = []
        for side in (1,-1):
            edge = box.left if side==1 else box.right
            x = edge-side*reach
            if not area.left+self.u(18)<x<area.right-self.u(18):
                continue
            goal = min(max(box.left+side*(-1 if pull else 1)*self.px(94),min_left),max_left)
            if min_left>max_left or abs(goal-box.left)<self.px(24):
                continue
            # Keep the whole body on this monitor throughout the stroke.
            margin = 85 * pet.display_scale
            end_x = x + goal - box.left
            if min(x,end_x) < area.left+margin or max(x,end_x) > area.right-margin:
                continue
            candidates.append((abs(x-pet.x), side, x, goal))
        if not candidates:
            return False
        _,side,x,goal = min(candidates)
        self.cancel()
        self.window_reach = reach
        self.window = h,box,win.Rect(goal,box.top,goal+box.width,box.bottom),pull,side
        self.act_duration = 2.6 / pet.motion_rate
        self.last_set = box
        pet.platform = None
        pet.area = area
        pet.direction = 1 if x >= pet.x else -1
        y = min(area.bottom,box.bottom)
        self.begin_approach(now,x,y,"window_approach")
        self.next_window_act = now+180
        return True

    def start_move(self,h,goal,now=None):
        """Walk up to window h and push or pull it to the rectangle goal
        (position and size). Returns False when he cannot reach a side."""
        now = time.monotonic() if now is None else now
        pet = self.pet
        if pet.mode not in AVAILABLE or not win.valid(h) or win.zoomed(h) or win.iconic(h):
            return False
        box = win.window_rect(h)
        if box is None:
            return False
        area = win.work_area(box.center)
        dx = goal.left-box.left
        options = []
        for side in (1,-1):
            for pull in (False,True):
                # Pushing moves the window away from him, pulling towards him.
                if dx and (side*dx>0) == pull:
                    continue
                reach = (64 if pull else 78)*pet.display_scale
                edge = box.left if side==1 else box.right
                end = goal.left if side==1 else goal.right
                start_x,end_x = edge-side*reach,end-side*reach
                margin = 70*pet.display_scale
                if min(start_x,end_x)<area.left+margin or max(start_x,end_x)>area.right-margin:
                    continue
                options.append((abs(start_x-pet.x)+(80 if pull else 0),side,pull,reach,start_x))
        if not options:
            return False
        _,side,pull,reach,x = min(options)
        self.cancel()
        pet.focus_window = h
        pet.refresh_window(now)
        self.window_reach = reach
        self.window = h,box,goal,pull,side
        distance = max(abs(goal.left-box.left),abs(goal.top-box.top),abs(goal.width-box.width),abs(goal.height-box.height))
        self.act_duration = min(6.0,max(2.6,distance/320))/pet.motion_rate
        self.last_set = box
        pet.platform = None
        pet.area = area
        pet.direction = 1 if x>=pet.x else -1
        self.begin_approach(now,x,area.bottom,"window_approach")
        return True

    def begin_approach(self,now,x,y,mode):
        pet = self.pet
        self.source = (pet.x,pet.y)
        self.destination = (x,y)
        if mode=="prop_approach":
            pet.direction = 1 if x>=pet.x else -1
        self.approach_duration = min(2.6,max(.40,math.hypot(x-pet.x,y-pet.y)/720))
        if abs(pet.y-y)<=self.px(5):
            self.approach_duration = min(3.2,max(.35,abs(x-pet.x)/200))
            action = "walk_profile"
        else:
            action = "propeller"
        pet.enter(mode,now,action,self.approach_duration)

    def start_placing(self,kind,now=None):
        now = time.monotonic() if now is None else now
        pet = self.pet
        if kind not in PROP_ACTIONS or len(self.items)>=4 or pet.mode not in AVAILABLE:
            return False
        self.cancel()
        self.kind=kind
        pet.enter("prop_place",now,PROP_ACTIONS[kind],1.45)
        return True

    def start_cleanup(self,move=False,now=None,due=False):
        now = time.monotonic() if now is None else now
        pet = self.pet
        if pet.mode not in AVAILABLE:
            return False
        item = next((p for p in self.items if (not move or p.kind=="folder") and (not due or p.expires<=now)),None)
        if item is None:
            return False
        self.cancel()
        self.item,self.relocate = item,move
        pet.area = win.work_area((round(item.x),round(item.y-20)))
        edge = item.x-self.u(46) if pet.x<item.x else item.x+self.u(46)
        x = self.bound_x(edge,item)
        pet.platform = None
        self.begin_approach(now,x,item.y,"prop_approach")
        return True

    def pick_up(self,now):
        """Take the folder in his arms and walk a stretch with it."""
        pet = self.pet
        self.item.show(False)
        self.source = (pet.x,pet.y)
        reach = self.u(130 if self.relocate else 170)
        x = self.bound_x(pet.x+pet.direction*reach,self.item)
        if abs(x-pet.x)<self.u(34):
            x = self.bound_x(pet.x-pet.direction*reach,self.item)
        pet.direction = 1 if x>pet.x else -1
        self.destination = (x,pet.y)
        pet.enter("prop_carry",now,"carry_box",(1.1 if self.relocate else 1.4)/pet.motion_rate)

    def bound_x(self,x,item):
        pet = self.pet
        surface = item.surface[1] if item and item.surface else pet.platform[1] if pet.platform else pet.area
        return min(max(x,surface.left+self.u(26)),surface.right-self.u(26))

    def finish_place(self,now):
        pet = self.pet
        x = self.bound_x(pet.x+pet.direction*self.u(62),None)
        item = DesktopProp(self.kind,x,self.surface_y(),now+55,pet.platform,pet.visible,pet.overlay is not None,
                           width=self.u(58))
        self.items.append(item)
        pet.resume_idle(now)

    def step(self,now,age):
        pet = self.pet
        mode = pet.mode
        if mode in ("window_approach","prop_approach"):
            if mode=="window_approach" and (pet.target!=self.window[0] or not win.visibility(self.window[0])):
                self.depart(now)
                return
            if mode=="prop_approach" and self.item not in self.items:
                self.depart(now)
                return
            t = min(age/self.approach_duration,1)
            ease = t*t*(3-2*t)
            pet.x = self.source[0]+(self.destination[0]-self.source[0])*ease
            pet.y = self.source[1]+(self.destination[1]-self.source[1])*ease
            if t==1:
                if mode=="window_approach":
                    h,box,_,pull,side = self.window
                    if win.window_rect(h) != box:
                        self.depart(now)
                        return
                    pet.direction = side
                    pet.enter("window_act",now,"pull_glass" if pull else "push_glass",self.act_duration)
                    self.next_shift = now
                else:
                    pet.direction = 1 if self.item.x>=pet.x else -1
                    pet.platform = self.item.surface
                    self.pick_up(now)
        elif mode=="window_act":
            h,box,goal,pull,side = self.window
            current = win.window_rect(h)
            last = self.last_set
            if (pet.target!=h or current is None or win.left_button_down() or win.zoomed(h)
                    or abs(current.top-last.top)>28 or abs(current.left-last.left)>40):
                # Someone else took hold of the window: let go.
                self.depart(now)
                return
            t = max(0,min((age/pet.duration-.11)/.62,1))
            e = t*t*(3-2*t)
            mix = lambda a,b: a+(b-a)*e
            left,top = mix(box.left,goal.left),mix(box.top,goal.top)
            width,height = mix(box.width,goal.width),mix(box.height,goal.height)
            if now>=self.next_shift:
                resize = goal.width!=box.width or goal.height!=box.height
                if (abs(current.left-left)>.7 or abs(current.top-top)>.7 or resize) and not win.move_window(
                        h,left,top,*((width,height) if resize else ())):
                    self.depart(now)
                    return
                self.last_set = win.Rect(round(left),round(top),round(left+width),round(top+height))
                self.next_shift = now+.028
            current = win.window_rect(h)
            if current is None:
                self.depart(now)
                return
            edge = current.left if side==1 else current.right
            pet.x = edge-side*self.window_reach
            if age>=pet.duration:
                self.depart(now)
        elif mode=="prop_place" and age>=pet.duration:
            self.finish_place(now)
        elif mode=="prop_carry":
            if self.item not in self.items:
                self.depart(now)
                return
            t = min(age / pet.duration,1)
            pet.x = self.source[0]+(self.destination[0]-self.source[0])*t
            if t==1:
                if self.relocate:
                    self.item.x = self.bound_x(pet.x+pet.direction*self.u(62),self.item)
                    self.item.expires = now+55
                    self.item.show(pet.visible)
                else:  # tidied away: he carries it off and it is gone
                    self.items.remove(self.item)
                    self.item.close()
                    self.item = None
                self.depart(now)

    def react(self,now):
        pet = self.pet
        if now<self.next_poll:
            return
        self.next_poll = now+.11
        for item in self.items.copy():
            if item.surface:
                h,previous = item.surface
                box = win.window_rect(h) if win.visibility(h) and not win.iconic(h) else None
                if not box:
                    self.items.remove(item)
                    item.close()
                    if item==self.item:
                        self.depart(now)
                    continue
                item.x += box.left-previous.left
                item.y = box.top
                item.surface = (h,box)
            item.show(pet.visible and not (item==self.item and pet.mode=="prop_carry"))
        point = win.mouse_position()
        previous,self.cursor = self.cursor,(now,*point)
        existing,self.last_window = self.last_window,pet.target
        if previous is None or not pet.auto or not pet.visible or pet.mode!="idle" or now<self.react_after:
            self.cursor_still = None
            return
        x,y = point
        distance = math.hypot(x-pet.x,y-(pet.y-self.u(88)))
        travel = math.hypot(x-previous[1],y-previous[2])
        speed = travel/max(.04,now-previous[0])
        if travel>self.px(8) or distance>=self.u(108):
            self.has_bitten = False
        if distance<self.u(108) and speed>1100:
            self.react_after = now+24
            pet.preview("scared",1.1,now=now)
        elif not self.has_bitten and distance<self.u(96) and abs(x-pet.x)>self.u(28) and travel<=2:
            if self.cursor_still is None:
                self.cursor_still = now
            elif now-self.cursor_still>=2:
                self.react_after = now+25
                pet.direction = 1 if x>pet.x else -1
                pet.preview("interact_bite_cursor",1.65,now=now)
                self.cursor_still = None
                self.has_bitten = True
                if self.cursor_nudge and not win.left_button_down():
                    win.set_cursor(x+3*pet.direction,y)
        else:
            self.cursor_still = None
            box = pet.box
            near_side = (box and box.top<=pet.y<=box.bottom+self.u(60)
                         and min(abs(pet.x-box.left),abs(pet.x-box.right))<self.u(90))
            if not near_side:
                self.peek_edge = None
            elif (existing and pet.target!=existing) or (self.peek_edge!=pet.target and pet.inactive_for>=8):
                self.peek_edge = pet.target
                self.react_after = now+24
                pet.direction = 1 if pet.x<box.center[0] else -1
                pet.preview("interact_peek_window",1.6,now=now)

    def cancel(self):
        if self.window:
            self.pet.focus_window = None
        if self.item in self.items:
            self.item.show(self.pet.visible)
        self.window = self.item = self.kind = None

    def close(self):
        for item in self.items:
            item.close()

