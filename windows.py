import ctypes as C
from ctypes import wintypes as W
from dataclasses import dataclass
import os

user = C.WinDLL("user32", use_last_error=True)
dwm = C.WinDLL("dwmapi", use_last_error=True)
gdi = C.WinDLL("gdi32", use_last_error=True)
kernel = C.WinDLL("kernel32", use_last_error=True)
HANDLE = W.HANDLE
COMPANION_WINDOWS = {"Project T mascot", "Project T · Blauwe Pluisbol", "Wuzzy Desktop", "Wuzzy sprite"}
LRESULT = C.c_ssize_t

def bind(lib, name, result, *args):
    method = getattr(lib, name)
    method.restype = result
    method.argtypes = args
    return method

class Blend(C.Structure):
    _fields_ = [(name,C.c_ubyte) for name in ("operation","flags","alpha","format")]

class Bitmap(C.Structure):
    _fields_ = [("size",W.DWORD),("w",W.LONG),("h",W.LONG),("planes",W.WORD),
                ("bits",W.WORD),("compression",W.DWORD),("size_image",W.DWORD),
                ("xp",W.LONG),("yp",W.LONG),("used",W.DWORD),("important",W.DWORD)]

class Monitor(C.Structure):
    _fields_ = [("size",W.DWORD),("bounds",W.RECT),("work",W.RECT),("flags",W.DWORD)]

class Title(C.Structure):
    _fields_ = [("size",W.DWORD),("bar",W.RECT),("state",W.DWORD*6),("items",W.RECT*6)]

class LastInput(C.Structure):
    _fields_ = [("size",W.UINT),("tick",W.DWORD)]

def dpi_awareness():
    try:
        user.SetProcessDpiAwarenessContext(C.c_void_p(-4))
    except AttributeError:
        user.SetProcessDPIAware()

create = bind(user,"CreateWindowExW",W.HWND,W.DWORD,W.LPCWSTR,W.LPCWSTR,W.DWORD,C.c_int,C.c_int,C.c_int,C.c_int,W.HWND,HANDLE,HANDLE,C.c_void_p)
destroy = bind(user,"DestroyWindow",W.BOOL,W.HWND)
show = bind(user,"ShowWindow",W.BOOL,W.HWND,C.c_int)
set_position = bind(user,"SetWindowPos",W.BOOL,W.HWND,W.HWND,C.c_int,C.c_int,C.c_int,C.c_int,W.UINT)
visibility = bind(user,"IsWindowVisible",W.BOOL,W.HWND)
iconic = bind(user,"IsIconic",W.BOOL,W.HWND)
zoomed = bind(user,"IsZoomed",W.BOOL,W.HWND)
valid = bind(user,"IsWindow",W.BOOL,W.HWND)
foreground = bind(user,"GetForegroundWindow",W.HWND)
pid = bind(user,"GetWindowThreadProcessId",W.DWORD,W.HWND,C.POINTER(W.DWORD))
get_rect = bind(user,"GetWindowRect",W.BOOL,W.HWND,C.POINTER(W.RECT))
get_style = bind(user,"GetWindowLongPtrW" if C.sizeof(C.c_void_p)==8 else "GetWindowLongW",C.c_ssize_t,W.HWND,C.c_int)
get_text = bind(user,"GetWindowTextW",C.c_int,W.HWND,W.LPWSTR,C.c_int)
system_metric = bind(user,"GetSystemMetrics",C.c_int,C.c_int)
attribute = bind(dwm,"DwmGetWindowAttribute",C.c_long,W.HWND,W.DWORD,C.c_void_p,W.DWORD)
send_timeout = bind(user,"SendMessageTimeoutW",LRESULT,W.HWND,W.UINT,W.WPARAM,W.LPARAM,W.UINT,W.UINT,C.POINTER(C.c_size_t))
nearest = bind(user,"MonitorFromPoint",HANDLE,W.POINT,W.DWORD)
monitor_info = bind(user,"GetMonitorInfoW",W.BOOL,HANDLE,C.POINTER(Monitor))
monitor_callback = C.WINFUNCTYPE(W.BOOL,HANDLE,HANDLE,C.POINTER(W.RECT),W.LPARAM)
enumerate_monitors = bind(user,"EnumDisplayMonitors",W.BOOL,HANDLE,C.POINTER(W.RECT),monitor_callback,W.LPARAM)
callback_type = C.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)
enumerate_windows = bind(user,"EnumWindows",W.BOOL,callback_type,W.LPARAM)
button_state = bind(user,"GetAsyncKeyState",C.c_short,C.c_int)
last_input = bind(user,"GetLastInputInfo",W.BOOL,C.POINTER(LastInput))
tick_count = bind(kernel,"GetTickCount",W.DWORD)
wnd_proc_type = C.WINFUNCTYPE(LRESULT,W.HWND,W.UINT,W.WPARAM,W.LPARAM)
set_proc = bind(user,"SetWindowLongPtrW" if C.sizeof(C.c_void_p)==8 else "SetWindowLongW",C.c_void_p,W.HWND,C.c_int,C.c_void_p)
call_proc = bind(user,"CallWindowProcW",LRESULT,C.c_void_p,W.HWND,W.UINT,W.WPARAM,W.LPARAM)
cursor = bind(user,"GetCursorPos",W.BOOL,C.POINTER(W.POINT))
set_cursor = bind(user,"SetCursorPos",W.BOOL,C.c_int,C.c_int)
module = bind(kernel,"GetModuleHandleW",HANDLE,W.LPCWSTR)
open_process = bind(kernel,"OpenProcess",HANDLE,W.DWORD,W.BOOL,W.DWORD)
close_handle = bind(kernel,"CloseHandle",W.BOOL,HANDLE)
process_image = bind(kernel,"QueryFullProcessImageNameW",W.BOOL,HANDLE,W.DWORD,W.LPWSTR,C.POINTER(W.DWORD))
get_dc = bind(user,"GetDC",HANDLE,W.HWND)
release_dc = bind(user,"ReleaseDC",C.c_int,W.HWND,HANDLE)
create_dc = bind(gdi,"CreateCompatibleDC",HANDLE,HANDLE)
delete_dc = bind(gdi,"DeleteDC",W.BOOL,HANDLE)
create_dib = bind(gdi,"CreateDIBSection",HANDLE,HANDLE,C.POINTER(Bitmap),W.UINT,C.POINTER(C.c_void_p),HANDLE,W.DWORD)
select = bind(gdi,"SelectObject",HANDLE,HANDLE,HANDLE)
delete = bind(gdi,"DeleteObject",W.BOOL,HANDLE)
update = bind(user,"UpdateLayeredWindow",W.BOOL,W.HWND,HANDLE,C.POINTER(W.POINT),C.POINTER(W.SIZE),HANDLE,C.POINTER(W.POINT),W.DWORD,C.POINTER(Blend),W.DWORD)

class JobBasicLimits(C.Structure):
    _fields_ = [("user_time",C.c_int64),("job_time",C.c_int64),("flags",W.DWORD),
                ("min_set",C.c_size_t),("max_set",C.c_size_t),("processes",W.DWORD),
                ("affinity",C.c_size_t),("priority",W.DWORD),("scheduling",W.DWORD)]

class JobLimits(C.Structure):
    _fields_ = [("basic",JobBasicLimits),("io",C.c_uint64*6),("process_memory",C.c_size_t),
                ("job_memory",C.c_size_t),("peak_process",C.c_size_t),("peak_job",C.c_size_t)]

create_job = bind(kernel,"CreateJobObjectW",HANDLE,C.c_void_p,W.LPCWSTR)
set_job = bind(kernel,"SetInformationJobObject",W.BOOL,HANDLE,C.c_int,C.c_void_p,W.DWORD)
assign_job = bind(kernel,"AssignProcessToJobObject",W.BOOL,HANDLE,HANDLE)
_children_job = None

def bind_child(process):
    """End a helper process together with Wuzzy, also after a crash or a forced stop."""
    global _children_job
    if _children_job is None:
        job = create_job(None,None)
        limits = JobLimits()
        limits.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not job or not set_job(job,9,C.byref(limits),C.sizeof(limits)):
            if job:
                close_handle(job)
            return False
        _children_job = job
    return bool(assign_job(_children_job,int(process._handle)))

create_mutex = bind(kernel,"CreateMutexW",HANDLE,C.c_void_p,W.BOOL,W.LPCWSTR)
find_window = bind(user,"FindWindowW",W.HWND,W.LPCWSTR,W.LPCWSTR)
bring_forward = bind(user,"SetForegroundWindow",W.BOOL,W.HWND)
_instance_lock = None

def claim_single_instance(name="Local\\WuzzyDesktop"):
    """Return False when another Wuzzy already holds the lock."""
    global _instance_lock
    handle = create_mutex(None,False,name)
    if handle and C.get_last_error()==183:  # ERROR_ALREADY_EXISTS
        close_handle(handle)
        return False
    _instance_lock = handle  # kept open for the lifetime of this process
    return True


set_dwm = bind(dwm,"DwmSetWindowAttribute",C.c_long,W.HWND,W.DWORD,C.c_void_p,W.DWORD)
get_parent = bind(user,"GetParent",W.HWND,W.HWND)

def dark_title_bar(widget_id, color=None):
    """Dark caption for a Tk window; on Windows 11 also in the window's own colour."""
    h = get_parent(widget_id) or widget_id
    on = C.c_int(1)
    set_dwm(h,20,C.byref(on),C.sizeof(on))  # DWMWA_USE_IMMERSIVE_DARK_MODE
    if color:
        r,g,b = (int(color[i:i+2],16) for i in (1,3,5))
        caption = W.DWORD(r | g<<8 | b<<16)
        set_dwm(h,35,C.byref(caption),C.sizeof(caption))  # DWMWA_CAPTION_COLOR

@dataclass(frozen=True)
class Rect:
    left: int
    top: int
    right: int
    bottom: int

    @property
    def width(self):
        return self.right - self.left

    @property
    def height(self):
        return self.bottom - self.top

    @property
    def center(self):
        return ((self.left+self.right)//2,(self.top+self.bottom)//2)

    @classmethod
    def from_win(cls, r):
        return cls(r.left,r.top,r.right,r.bottom)

def mouse_position():
    p = W.POINT()
    cursor(C.byref(p))
    return p.x,p.y

def left_button_down():
    return bool(button_state(1) & 0x8000)

def idle_seconds():
    info = LastInput(C.sizeof(LastInput),0)
    if not last_input(C.byref(info)):
        return 0
    return ((tick_count()-info.tick)&0xFFFFFFFF)/1000

def work_area(point=None):
    if point is None:
        p = W.POINT()
        cursor(C.byref(p))
    else:
        p = W.POINT(*point)
    info = Monitor()
    info.size = C.sizeof(info)
    if not monitor_info(nearest(p,2),C.byref(info)):
        raise C.WinError(C.get_last_error())
    return Rect.from_win(info.work)

def desktop_bounds():
    x,y,width,height = (system_metric(i) for i in (76,77,78,79))
    return Rect(x,y,x+width,y+height)

def display_areas():
    areas = []
    @monitor_callback
    def collect(monitor,dc,rect,param):
        info = Monitor()
        info.size = C.sizeof(info)
        if monitor_info(monitor,C.byref(info)):
            areas.append(Rect.from_win(info.work))
        return True
    enumerate_monitors(None,None,collect,0)
    return areas or [work_area()]

def window_platforms():
    own = os.getpid()
    result = []
    desktop = desktop_bounds()
    owner = W.DWORD()
    @callback_type
    def collect(h,_):
        if not visibility(h) or iconic(h):
            return True
        pid(h,C.byref(owner))
        title = window_title(h)
        if owner.value==own or not title or title=="Program Manager" or title in COMPANION_WINDOWS:
            return True
        cloaked = W.DWORD()
        attribute(h,14,C.byref(cloaked),C.sizeof(cloaked))
        if cloaked.value:
            return True
        rect = window_rect(h)
        if rect and rect.right>desktop.left and rect.left<desktop.right and rect.bottom>desktop.top and rect.top<desktop.bottom:
            result.append((h,rect))
        return True
    enumerate_windows(collect,0)
    return result

def target_window(previous=None):
    h = foreground()
    owner = W.DWORD()
    if h:
        pid(h,C.byref(owner))
    if not h or owner.value == os.getpid() or window_title(h) in COMPANION_WINDOWS:
        h = previous
        if not h:
            candidates = []
            @callback_type
            def choose(candidate, _):
                pid(candidate,C.byref(owner))
                if (owner.value != os.getpid() and visibility(candidate) and not iconic(candidate)
                        and window_title(candidate) not in COMPANION_WINDOWS | {"", "Program Manager"}
                        and window_rect(candidate)):
                    candidates.append(candidate)
                    return False
                return True
            enumerate_windows(choose,0)
            h = next(iter(candidates),None)
    if not h or not valid(h) or not visibility(h) or iconic(h):
        return None
    cloaked = W.DWORD()
    attribute(h,14,C.byref(cloaked),C.sizeof(cloaked))
    if cloaked.value:
        return None
    return h

def window_rect(h):
    r = W.RECT()
    if attribute(h,9,C.byref(r),C.sizeof(r)) and not get_rect(h,C.byref(r)):
        return None
    if r.right-r.left < 140 or r.bottom-r.top < 85:
        return None
    return Rect.from_win(r)

def window_title(h):
    text = C.create_unicode_buffer(512)
    get_text(h,text,len(text))
    return text.value

def window_application(h):
    owner = W.DWORD()
    pid(h,C.byref(owner))
    handle = open_process(0x1000,False,owner.value)
    if not handle:
        return ""
    try:
        text = C.create_unicode_buffer(1024)
        size = W.DWORD(len(text))
        if process_image(handle,0,text,C.byref(size)):
            return text.value.rsplit("\\",1)[-1].casefold()
        return ""
    finally:
        close_handle(handle)

def shift_window(h,visible_left):
    if not valid(h) or not visibility(h) or iconic(h) or zoomed(h):
        return False
    bounds = window_rect(h)
    raw = W.RECT()
    if bounds is None or not get_rect(h,C.byref(raw)):
        return False
    left = raw.left+round(visible_left-bounds.left)
    return bool(set_position(h,None,left,raw.top,0,0,0x4015))

def move_window(h, left, top, width=None, height=None):
    """Put a window's visible frame at (left, top), optionally with a new size.
    Never activates it or changes its z-order."""
    if not valid(h) or not visibility(h) or iconic(h) or zoomed(h):
        return False
    bounds = window_rect(h)
    raw = W.RECT()
    if bounds is None or not get_rect(h,C.byref(raw)):
        return False
    x = raw.left+round(left-bounds.left)
    y = raw.top+round(top-bounds.top)
    flags = 0x4014  # async, no activate, no z-order
    if width is None or height is None:
        flags |= 0x0001
        w = h_ = 0
    else:
        w = round(width)+(raw.right-raw.left)-bounds.width
        h_ = round(height)+(raw.bottom-raw.top)-bounds.height
    return bool(set_position(h,None,x,y,w,h_,flags))

def window_style(h):
    """True for ordinary top-level windows with a caption that may be moved."""
    style = get_style(h,-16)
    extended = get_style(h,-20)
    caption = 0x00C00000
    toolwindow, topmost = 0x80, 0x8
    return bool(style & caption == caption and not extended & toolwindow and not extended & topmost)

def close_position(h, rect):
    title = Title()
    title.size = C.sizeof(title)
    result = C.c_size_t()
    ok = send_timeout(h,0x033F,0,C.addressof(title),0x0002,75,C.byref(result))
    box = Rect.from_win(title.items[5])
    x,y = box.center
    if ok and 8 <= box.width <= 100 and 8 <= box.height <= 90 and rect.left < x <= rect.right+3 and rect.top-8 <= y < rect.top+85:
        return x,y,True
    try:
        get_dpi = bind(user,"GetDpiForWindow",W.UINT,W.HWND)
        scale = (get_dpi(h) or 96)/96
    except AttributeError:
        scale = 1
    return rect.right-round(23*scale), rect.top+round(15*scale), False

class Overlay:
    def __init__(self,width,height,on_grab=None,on_drop=None):
        self.old_proc = None
        self.client_box = (0,0,width,height)
        self.hit_alpha = None
        self.hit_origin = (0, 0)
        flags = 0x00080000|0x00000008|0x00000080|0x08000000
        if on_grab is None:
            flags |= 0x00000020
        self.hwnd = create(flags,
                           "Static","Wuzzy sprite",0x80000000,0,0,width,height,
                           None,None,module(None),None)
        if not self.hwnd:
            raise C.WinError(C.get_last_error())
        self.size = W.SIZE(width,height)
        self.screen = get_dc(None)
        self.dc = create_dc(self.screen)
        self.bits = C.c_void_p()
        info = Bitmap(C.sizeof(Bitmap),width,-height,1,32,0,0,0,0,0,0)
        self.dib = create_dib(self.screen,C.byref(info),0,C.byref(self.bits),None,0)
        if not self.screen or not self.dc or not self.dib:
            self.close()
            raise C.WinError(C.get_last_error())
        self.old = select(self.dc,self.dib)
        self.source = W.POINT(0,0)
        self.blend = Blend(0,0,255,1)
        if on_grab is not None:
            @wnd_proc_type
            def procedure(hwnd,message,wparam,lparam):
                if message == 0x0021:  # WM_MOUSEACTIVATE
                    return 3
                if message == 0x0084:  # WM_NCHITTEST
                    bounds = W.RECT()
                    get_rect(hwnd,C.byref(bounds))
                    x = C.c_short(lparam & 0xffff).value-bounds.left
                    y = C.c_short((lparam>>16)&0xffff).value-bounds.top
                    left,top,right,bottom = self.client_box
                    if not (left <= x < right and top <= y < bottom):
                        return -1
                    if self.hit_alpha is None:
                        return 1
                    origin_x, origin_y = self.hit_origin
                    px, py = x-origin_x, y-origin_y
                    width, height = self.hit_alpha.size
                    if not (0 <= px < width and 0 <= py < height):
                        return -1
                    return 1 if self.hit_alpha.getpixel((px, py)) >= 40 else -1
                if message == 0x0201:  # WM_LBUTTONDOWN
                    on_grab()
                    return 0
                if message == 0x0202:  # WM_LBUTTONUP
                    on_drop()
                    return 0
                return call_proc(self.old_proc,hwnd,message,wparam,lparam)
            self.procedure = procedure
            self.old_proc = set_proc(self.hwnd,-4,C.cast(procedure,C.c_void_p))
            if not self.old_proc:
                self.close()
                raise C.WinError(C.get_last_error())

    def draw(self,x,y,pixels=None):
        if pixels is not None:
            C.memmove(self.bits,pixels,len(pixels))
        dest = W.POINT(round(x),round(y))
        if not update(self.hwnd,self.screen,C.byref(dest),C.byref(self.size),self.dc,C.byref(self.source),0,C.byref(self.blend),2):
            raise C.WinError(C.get_last_error())

    def hide(self):
        show(self.hwnd,0)

    def reveal(self):
        show(self.hwnd,4)

    def below(self,other):
        set_position(self.hwnd,other.hwnd,0,0,0,0,0x0013)

    def close(self):
        if getattr(self,"old",None):
            select(self.dc,self.old)
        if self.dib:
            delete(self.dib)
        if self.dc:
            delete_dc(self.dc)
        if self.screen:
            release_dc(None,self.screen)
        if self.hwnd:
            if self.old_proc:
                set_proc(self.hwnd,-4,self.old_proc)
            destroy(self.hwnd)
            self.hwnd = None




class NotifyIcon(C.Structure):
    _fields_ = [("size",W.DWORD),("hwnd",W.HWND),("id",W.UINT),("flags",W.UINT),("callback",W.UINT),
                ("icon",HANDLE),("tip",W.WCHAR*128),("state",W.DWORD),("state_mask",W.DWORD),
                ("info",W.WCHAR*256),("version",W.UINT),("info_title",W.WCHAR*64),("info_flags",W.DWORD),
                ("guid",C.c_byte*16),("balloon_icon",HANDLE)]

shell = C.WinDLL("shell32",use_last_error=True)
notify_icon = bind(shell,"Shell_NotifyIconW",W.BOOL,W.DWORD,C.POINTER(NotifyIcon))
load_image = bind(user,"LoadImageW",HANDLE,HANDLE,W.LPCWSTR,W.UINT,C.c_int,C.c_int,W.UINT)
destroy_icon = bind(user,"DestroyIcon",W.BOOL,HANDLE)
register_message = bind(user,"RegisterWindowMessageW",W.UINT,W.LPCWSTR)
create_menu = bind(user,"CreatePopupMenu",HANDLE)
append_menu = bind(user,"AppendMenuW",W.BOOL,HANDLE,W.UINT,C.c_size_t,W.LPCWSTR)
track_menu = bind(user,"TrackPopupMenu",C.c_int,HANDLE,W.UINT,C.c_int,C.c_int,C.c_int,W.HWND,C.c_void_p)
destroy_menu = bind(user,"DestroyMenu",W.BOOL,HANDLE)
post_message = bind(user,"PostMessageW",W.BOOL,W.HWND,W.UINT,W.WPARAM,W.LPARAM)


class Tray:
    """A small icon by the clock. Its only menu entry closes Wuzzy."""
    CALLBACK = 0x8000+1  # WM_APP+1

    def __init__(self, icon_path, tip, on_quit):
        self.on_quit = on_quit
        self.hwnd = create(0,"Static","Wuzzy tray",0,0,0,0,0,None,None,module(None),None)
        if not self.hwnd:
            raise C.WinError(C.get_last_error())
        self.icon = load_image(None,str(icon_path),1,0,0,0x10|0x40)  # IMAGE_ICON, LR_LOADFROMFILE|LR_DEFAULTSIZE
        self.taskbar_created = register_message("TaskbarCreated")
        self.data = NotifyIcon()
        self.data.size = C.sizeof(NotifyIcon)
        self.data.hwnd, self.data.id = self.hwnd, 1
        self.data.flags = 0x1|0x2|0x4  # message, icon, tip
        self.data.callback, self.data.icon, self.data.tip = self.CALLBACK, self.icon, tip[:127]

        @wnd_proc_type
        def procedure(hwnd,message,wparam,lparam):
            if message == self.CALLBACK and (lparam & 0xffff) in (0x0202,0x0205):  # left or right button up
                self.menu()
                return 0
            if message == self.taskbar_created:   # Explorer restarted: put the icon back
                notify_icon(0,C.byref(self.data))
            return call_proc(self.old_proc,hwnd,message,wparam,lparam)
        self.procedure = procedure
        self.old_proc = set_proc(self.hwnd,-4,C.cast(procedure,C.c_void_p))
        self.shown = bool(notify_icon(0,C.byref(self.data)))  # NIM_ADD

    def menu(self):
        handle = create_menu()
        append_menu(handle,0,1,"Wuzzy afsluiten")
        point = W.POINT()
        cursor(C.byref(point))
        bring_forward(self.hwnd)
        choice = track_menu(handle,0x0100|0x0020,point.x,point.y,0,self.hwnd,None)  # RETURNCMD|RIGHTBUTTON
        post_message(self.hwnd,0,0,0)
        destroy_menu(handle)
        if choice == 1:
            self.on_quit()

    def close(self):
        if self.hwnd:
            notify_icon(2,C.byref(self.data))  # NIM_DELETE
            if self.icon:
                destroy_icon(self.icon)
            destroy(self.hwnd)
            self.hwnd = None
