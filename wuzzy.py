"""Wuzzy Desktop: only Wuzzy on the screen, with his own life. No menu, no control window.

Everything is on. A small icon by the clock closes him.
"""
import argparse
import ctypes
import json
import logging
import math
from logging.handlers import RotatingFileHandler
import os
import sys
from pathlib import Path
import tempfile
import time
import tkinter as tk

from PIL import Image

from pet import BASE_MOTION_RATE, BEHAVIOR_PACES, Pet, IDLE_ACTION, MOTION_MODES
from media import MediaWatch
import windows as win
from notifications import NotificationWatch
from mind import Mind
from plans import Planner
from weather import WidgetWeather

DATA = Path(os.environ.get("LOCALAPPDATA",Path.home()))/"Wuzzy Desktop"/"settings.json"
LOG = DATA.with_name("activity.log")
DISPLAY_SCALE = .75

# What can still be tuned by hand in settings.json; everything else is simply on.
FLAGS = {"notify_text":False}
NUMBERS = {"long_after":(15,1800,90),"long_seconds":(6,60,15),"visit_every":(5,240,20),"visit_length":(1,60,5)}
CHOICES = {"pace":(tuple(BEHAVIOR_PACES),"Standaard"),
           "presence":(("Op bezoek","Altijd"),"Op bezoek"),
           "motion_speed":(("75%","90%","100%","115%","130%"),"100%")}

def validate_settings(data):
    """Keep known settings only when their type and range are valid."""
    if not isinstance(data,dict):
        return {}
    clean = {key:value for key,value in data.items()
             if key not in (*FLAGS,*NUMBERS,*CHOICES,"reminders")}
    for key,default in FLAGS.items():
        clean[key] = data[key] if isinstance(data.get(key),bool) else default
    for key,(low,high,default) in NUMBERS.items():
        value = data.get(key)
        clean[key] = value if type(value) is int and low<=value<=high else default
    for key,(allowed,default) in CHOICES.items():
        clean[key] = data[key] if data.get(key) in allowed else default
    reminders = []
    for item in data.get("reminders") if isinstance(data.get("reminders"),list) else ():
        if not isinstance(item,dict):
            continue
        when,label = item.get("when"),item.get("label")
        if (type(when) in (int,float) and math.isfinite(when) and isinstance(label,str)
                and label.strip()):
            reminders.append({"when":float(when),"label":label.strip()[:180]})
    clean["reminders"] = sorted(reminders,key=lambda r:r["when"])
    return clean

def load_settings():
    try:
        data = json.loads(DATA.read_text(encoding="utf-8"))
    except (OSError,ValueError):
        data = {}
    return validate_settings(data)

def save_settings(data):
    DATA.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=DATA.parent,delete=False) as out:
        path = Path(out.name)
        json.dump(data,out,ensure_ascii=False,indent=2)
    try:
        path.replace(DATA)
    finally:
        path.unlink(missing_ok=True)

def make_icon(path):
    """Write Wuzzy's standing pose as a Windows icon."""
    with Image.open(Path(__file__).resolve().parent/"assets"/"idle.webp") as sprite:
        figure = sprite.convert("RGBA")
    figure = figure.crop(figure.getbbox())
    side = max(figure.size)
    square = Image.new("RGBA",(side,side))
    square.paste(figure,((side-figure.width)//2,side-figure.height))
    path.parent.mkdir(parents=True,exist_ok=True)
    square.save(path,sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
    return path


class App:
    def __init__(self,root,*,tray=True):
        self.closing=False
        self.after_id=None
        self.slow_report_after=0.0
        self.logger=logging.getLogger("wuzzy")
        if not self.logger.handlers:
            try:
                LOG.parent.mkdir(parents=True,exist_ok=True)
                handler=RotatingFileHandler(LOG,maxBytes=300000,backupCount=1,encoding="utf-8")
                handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
                self.logger.addHandler(handler)
                self.logger.setLevel(logging.INFO)
            except OSError:
                pass
        self.root=root
        root.withdraw()
        root.report_callback_exception=self.error
        self.pet=Pet()
        self.media=MediaWatch()
        self.data=load_settings()
        self.reminders=self.data["reminders"]
        pet=self.pet
        now=time.monotonic()
        pet.set_auto(True,now)
        pet.visible=True
        pet.pace=self.data["pace"]
        pet.next_idle=now+BEHAVIOR_PACES[pet.pace]
        pet.long_after,pet.long_seconds=self.data["long_after"],self.data["long_seconds"]
        pet.display_scale=DISPLAY_SCALE
        pet.set_motion_rate(BASE_MOTION_RATE*int(self.data["motion_speed"].rstrip("%"))/100)
        pet.set_presence(self.data["presence"],self.data["visit_every"],self.data["visit_length"],now)
        self.notes=NotificationWatch()
        self.note_queue=[]
        self.next_note=0.0
        # His inner life: needs, moods and plans, remembered between runs.
        self.mind=Mind(DATA.with_name("mind.json"))
        self.mind.load()
        self.planner=Planner(pet,self.mind,desktop=pet.overlay is not None)
        self.planner.enabled=True
        self.planner.build=True
        self.weather=WidgetWeather()
        self.tray=None
        if tray:
            try:
                self.tray=win.Tray(make_icon(DATA.with_name("wuzzy.ico")),"Wuzzy",
                                   lambda:self.root.after_idle(self.quit))
            except Exception:
                self.logger.exception("Icoon bij de klok lukt niet")
        self.tick()

    def save(self):
        self.data["reminders"]=self.reminders
        try:
            save_settings(self.data)
        except OSError:
            self.logger.warning("Instellingen konden niet worden opgeslagen")

    def note_text(self,notes):
        apps=list(dict.fromkeys(note["app"] for note in notes))
        if len(notes)>1:
            return f"{len(notes)} meldingen: {', '.join(apps[:3])}"
        note=notes[0]
        if self.data.get("notify_text") and note["text"]:
            return f"{note['app']}: {note['text']}"
        return f"Melding van {note['app']}"

    def tick(self):
        now=time.monotonic()
        interval = .028
        try:
            self.update_frame(now)
            if self.pet.mode in MOTION_MODES or self.pet.transition_source is not None:
                interval = .016
            elif self.pet.mode == "away":
                interval = .25  # nothing to draw; reminders and notifications still get checked
        except Exception as error:
            self.error(type(error),error,error.__traceback__)
            self.recover(now)
            interval = .16
        finally:
            spent=time.monotonic()-now
            if spent>.25 and now>=self.slow_report_after:
                self.logger.info("Langzame update %.0f ms · %s",spent*1000,self.pet.mode)
                self.slow_report_after=now+3
            if not self.closing:
                # Keep a single loop, also when tick() is called by hand.
                if self.after_id is not None:
                    self.root.after_cancel(self.after_id)
                self.after_id=self.root.after(max(1, round((interval - spent) * 1000)), self.tick)

    def recover(self,now):
        """Return to a plain idle pose after an error, even if entering idle fails too."""
        pet=self.pet
        try:
            pet.enter("idle",now,IDLE_ACTION)
            return
        except Exception:
            self.logger.exception("Herstel naar rust mislukt; toestand hard teruggezet")
        pet.mode,pet.action,pet.started,pet.duration,pet.message = "idle",IDLE_ACTION,now,0,""
        pet.transition_source=pet.transition=pet.pending_preview=None
        pet.animation_waiting=False
        pet.pixels_key=None
        pet.visual_delay=0.0
        pet.phase_offset=0
        pet.idle_queue.clear()
        pet.idle_until=now+10

    def update_frame(self,now):
        pet=self.pet
        kind,track,energy,pulse=self.media.poll(now,pet.window_context)
        if kind=="Muziek" and pet.media_kind!="Muziek":
            self.planner.feel("muziek",now)
        pet.observe_media(kind,track,energy,pulse,now)
        pet.tick(now)
        weather=self.weather.poll(now,pet.application)
        if weather:
            self.mind.set_weather(*weather)
        # A sign may interrupt his plans, but not while he is held or falling.
        ready=(pet.mode not in ("grab_pending","drag","fall","land","vanish","appear")
               and not pet.message and not pet.pending_preview)
        if self.reminders and self.reminders[0]["when"]<=time.time() and ready:
            pet.attention(self.reminders.pop(0)["label"])
            self.save()
        else:
            self.note_queue+=self.notes.poll(now)
            if self.note_queue and ready and now>=self.next_note:
                pet.attention(self.note_text(self.note_queue),"Melding",8)
                self.note_queue=[]
                self.next_note=now+15

    def quit(self):
        if self.closing:
            return
        self.closing=True
        if self.after_id is not None:
            self.root.after_cancel(self.after_id)
            self.after_id=None
        # Each step may fail on its own; Wuzzy must close regardless.
        for step in (self.save,self.media.close,self.planner.close,self.pet.close,
                     lambda:self.tray and self.tray.close()):
            try:
                step()
            except Exception:
                self.logger.exception("Afsluitstap mislukt")
        self.root.destroy()

    def error(self,kind,error,trace):
        self.logger.error("Fout in animatie of gedrag",exc_info=(kind,error,trace))

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--smoke",action="store_true")
    args=parser.parse_args()
    if not args.smoke and not win.claim_single_instance():
        return  # Wuzzy already runs
    win.dpi_awareness()
    root=tk.Tk()
    if args.smoke:
        root.withdraw()
        pet=Pet()
        for action in ("idle","walk","jump","hang","fall","land","exit_angry","pull_cord","sign_still","water"):
            pet.preview(action,.15,"Vergadering over vijf minuten" if action=="sign_still" else "")
            deadline=time.monotonic()+3
            while pet.library.request(action) is None:
                if time.monotonic()>deadline:
                    raise RuntimeError(f"Animatie {action} blijft laden.")
                root.update()
                time.sleep(.01)
            pet.tick()
            root.update()
        pet.close()
        root.destroy()
        if sys.stdout:  # a windowed build has no console; its exit code tells the result
            print("Overlay, animaties en bordje werken.")
        return
    App(root)
    root.mainloop()

if __name__=="__main__":
    try:
        main()
    except Exception as error:
        import traceback
        log=LOG.with_name("crash.txt")
        try:
            log.parent.mkdir(parents=True,exist_ok=True)
            log.write_text(traceback.format_exc(),encoding="utf-8")
        except OSError:
            log=Path(tempfile.gettempdir())/"wuzzy-crash.txt"
            log.write_text(traceback.format_exc(),encoding="utf-8")
        ctypes.windll.user32.MessageBoxW(None,f"{error}\n\nDetails: {log}","Wuzzy Desktop",0x10)
        raise
