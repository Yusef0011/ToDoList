"""Gangsta To-Do  -  Python + CustomTkinter
Run:   python todo.py
Build: see build commands in the chat (PyInstaller)
Data is stored in  %APPDATA%/GangstaToDo  (tasks.json, settings.json, fonts/)
"""
import json, math, os, random, uuid
from datetime import datetime, timedelta
from pathlib import Path
from tkinter import TclError, filedialog, colorchooser
import customtkinter as ctk

APP = "Gangsta To-Do"
DATA = Path(os.getenv("APPDATA") or Path.home()) / "GangstaToDo"
(DATA / "fonts").mkdir(parents=True, exist_ok=True)
DB, CFG = DATA / "tasks.json", DATA / "settings.json"

THEMES = {
    "Gangster":   dict(bg="#090909", panel="#131313", card="#1b1b1b", accent="#e10600", text="#ffffff", muted="#8c8c8c"),
    "Gold Chain": dict(bg="#0a0a0a", panel="#141210", card="#1c1a16", accent="#d4a017", text="#fff8e1", muted="#8f8672"),
    "Toxic":      dict(bg="#070b07", panel="#0e150e", card="#141d14", accent="#39ff14", text="#eaffea", muted="#7a8f7a"),
    "Ice":        dict(bg="#080a0f", panel="#10141c", card="#171c27", accent="#2d9cff", text="#f0f6ff", muted="#7d8799"),
    "Snow":       dict(bg="#f2f2f2", panel="#ffffff", card="#ffffff", accent="#e10600", text="#111111", muted="#777777"),
}
PRIO = ["Low", "Medium", "High"]
PRIO_COL = ["#5b8def", "#f5a623", "#ff3b3b"]
SORTS = ["Due date", "Priority", "Newest", "A-Z"]
FILTERS = ["All", "Today", "Upcoming", "Overdue", "Done"]
REPEATS = ["none", "daily", "weekly", "monthly"]
HYPE = ["Respect.", "Boss move.", "Job done.", "Clean.", "Another one.", "No cap, nice."]
DEFAULT = dict(theme="Gangster", accent="", font="Segoe UI", opacity=1.0, topmost=False, sort="Due date")


# ---------------------------------------------------------------- helpers
def load(p, d):
    try:
        return json.loads(p.read_text("utf-8"))
    except Exception:
        return d


def save(p, o):
    p.write_text(json.dumps(o, ensure_ascii=False, indent=1), "utf-8")


def rgb(c):
    return [int(c[i:i + 2], 16) for i in (1, 3, 5)]


def mix(a, b, t):
    return "#%02x%02x%02x" % tuple(int(x + (y - x) * t) for x, y in zip(rgb(a), rgb(b)))


def on(c):  # readable text color on top of c
    r, g, b = rgb(c)
    return "#000000" if 0.299 * r + 0.587 * g + 0.114 * b > 150 else "#ffffff"


def tween(w, fn, frames=14, ms=15, done=None):
    """Tiny animation engine: calls fn(eased 0..1) every frame."""
    def step(k=0):
        try:
            fn(1 - (1 - k / frames) ** 3)
            if k < frames:
                w.after(ms, step, k + 1)
            elif done:
                done()
        except TclError:  # widget was destroyed mid-animation
            pass
    step()


def parse_due(s):
    for f in ("%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            d = datetime.strptime(s, f)
            return d if " " in s else d.replace(hour=23, minute=59)
        except (ValueError, TypeError):
            pass
    return None


def due_text(s):
    d = parse_due(s)
    if not d:
        return ""
    days = (d.date() - datetime.now().date()).days
    if days == 0: lab = "Today"
    elif days == 1: lab = "Tomorrow"
    elif days == -1: lab = "Yesterday"
    elif days < 0: lab = f"{-days}d ago"
    else: lab = d.strftime("%a %d %b")
    return lab + (d.strftime("  %H:%M") if " " in s else "")


def add_month(d):
    y, m = divmod(d.month, 12)
    return d.replace(year=d.year + y, month=m + 1, day=min(d.day, 28))


def new_task(**k):
    t = dict(id=uuid.uuid4().hex, title="", desc="", tag="", prio=1, due="", repeat="none",
             done=False, pinned=False, created=datetime.now().timestamp())
    t.update(k)
    return t


# ---------------------------------------------------------------- app
class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.cfg = {**DEFAULT, **load(CFG, {})}
        if self.cfg.get("font") == "Impact":
            self.cfg["font"] = "Segoe UI"
        self.tasks = load(DB, [])
        self.trash, self.filter, self.tagf, self.notified, self._p = [], "All", None, set(), 0.0
        for f in (DATA / "fonts").glob("*.[to]tf"):  # drop your gangster font here
            try: ctk.FontManager.load_font(str(f))
            except Exception: pass
        self.title(APP)
        self.geometry("1240x820")
        self.minsize(1040, 700)
        self.attributes("-topmost", self.cfg["topmost"])
        self.attributes("-alpha", 0)
        self.bind("<Control-n>", lambda e: self.edit())
        self.bind("<Control-f>", lambda e: self.search.focus())
        self.bind("<Control-z>", lambda e: self.undo())
        self.build()
        self.refresh()
        tween(self, lambda e: self.attributes("-alpha", self.cfg["opacity"] * e), 20)
        self.after(1500, self.check_due)

    # --- theme / fonts
    @property
    def t(self):
        t = dict(THEMES[self.cfg["theme"]])
        if self.cfg["accent"]:
            t["accent"] = self.cfg["accent"]
        return t

    def F(self, size=14, bold=False, strike=False):
        return ctk.CTkFont(family=self.cfg["font"], size=size, weight="bold" if bold else "normal", overstrike=strike)

    def typewrite(self, lbl, text, i=0):
        try:
            lbl.configure(text=text[:i] + ("_" if i < len(text) else ""))
            if i < len(text):
                lbl.after(70, self.typewrite, lbl, text, i + 1)
        except TclError:
            pass

    # --- layout
    def build(self):
        if getattr(self, "shell", None):
            self.shell.destroy()

        t = self.t
        acc = t["accent"]
        self.configure(fg_color=t["bg"])
        ctk.set_appearance_mode("light" if self.cfg["theme"] == "Snow" else "dark")

        # New app shell
        self.shell = ctk.CTkFrame(self, fg_color="transparent")
        self.shell.pack(fill="both", expand=True)

        # Sidebar
        side = ctk.CTkFrame(self.shell, width=252, corner_radius=0, fg_color=t["panel"])
        side.pack(side="left", fill="y")
        side.pack_propagate(False)

        brand = ctk.CTkFrame(side, fg_color="transparent")
        brand.pack(fill="x", padx=22, pady=(28, 30))
        ctk.CTkFrame(brand, width=5, height=42, corner_radius=4, fg_color=acc).pack(side="left", padx=(0, 12))
        brand_text = ctk.CTkFrame(brand, fg_color="transparent")
        brand_text.pack(side="left")
        ctk.CTkLabel(brand_text, text="GANGSTA", font=self.F(22, True),
                     text_color=t["text"]).pack(anchor="w")
        ctk.CTkLabel(brand_text, text="TASK WORKSPACE", font=self.F(10, True),
                     text_color=t["muted"]).pack(anchor="w", pady=(1, 0))

        ctk.CTkLabel(side, text="OVERVIEW", font=self.F(10, True),
                     text_color=t["muted"]).pack(anchor="w", padx=22, pady=(0, 10))

        self.nav = {}
        nav_items = [("▦", "All"), ("◷", "Today"), ("↗", "Upcoming"),
                     ("!", "Overdue"), ("✓", "Done")]
        for icon, name in nav_items:
            b = ctk.CTkButton(
                side, text=f"{icon}     {name}", anchor="w", height=43,
                corner_radius=9, font=self.F(13, name == self.filter),
                fg_color="transparent", hover_color=t["card"],
                text_color=t["text"], command=lambda n=name: self.set_filter(n)
            )
            b.pack(fill="x", padx=13, pady=3)
            self.nav[name] = b

        ctk.CTkLabel(side, text="YOUR TAGS", font=self.F(10, True),
                     text_color=t["muted"]).pack(anchor="w", padx=22, pady=(28, 9))
        self.tagbox = ctk.CTkScrollableFrame(side, fg_color="transparent", corner_radius=0)
        self.tagbox.pack(fill="both", expand=True, padx=9)

        side_bottom = ctk.CTkFrame(side, fg_color="transparent")
        side_bottom.pack(fill="x", padx=18, pady=(10, 20))
        self.stat = ctk.CTkLabel(side_bottom, text="", font=self.F(11, True),
                                 text_color=t["muted"], anchor="w")
        self.stat.pack(fill="x", pady=(0, 9))
        self.prog = ctk.CTkProgressBar(side_bottom, height=7, corner_radius=5,
                                      progress_color=acc, fg_color=t["card"])
        self.prog.pack(fill="x")
        self.prog.set(0)
        ctk.CTkButton(
            side_bottom, text="⚙   Preferences", height=42, corner_radius=9,
            font=self.F(12, True), fg_color=t["card"], hover_color=mix(t["card"], acc, .25),
            text_color=t["text"], command=lambda: Settings(self)
        ).pack(fill="x", pady=(17, 0))

        # Main area
        main = ctk.CTkFrame(self.shell, fg_color="transparent")
        main.pack(side="left", fill="both", expand=True, padx=30, pady=26)

        top = ctk.CTkFrame(main, fg_color="transparent")
        top.pack(fill="x")
        title_group = ctk.CTkFrame(top, fg_color="transparent")
        title_group.pack(side="left", fill="x", expand=True)
        self.head = ctk.CTkLabel(title_group, text="Your workspace",
                                 font=self.F(28, True), text_color=t["text"])
        self.head.pack(anchor="w")
        ctk.CTkLabel(title_group, text="Plan your day. Focus on what matters.",
                     font=self.F(11), text_color=t["muted"]).pack(anchor="w", pady=(4, 0))
        ctk.CTkButton(
            top, text="+  Create task", width=142, height=42, corner_radius=9,
            font=self.F(12, True), fg_color=acc, hover_color=mix(acc, "#000000", .22),
            text_color=on(acc), command=self.edit
        ).pack(side="right")

        # Summary cards
        summary = ctk.CTkFrame(main, fg_color="transparent")
        summary.pack(fill="x", pady=(25, 22))
        self.summary_values = {}
        summary_specs = [
            ("total", "TOTAL TASKS", "—"),
            ("today", "DUE TODAY", "—"),
            ("overdue", "OVERDUE", "—"),
            ("completed", "COMPLETED", "—"),
        ]
        for key, label, value in summary_specs:
            tile = ctk.CTkFrame(summary, fg_color=t["panel"], corner_radius=12,
                                border_width=1, border_color=mix(t["panel"], t["muted"], .18))
            tile.pack(side="left", fill="x", expand=True, padx=(0, 10))
            ctk.CTkLabel(tile, text=label, font=self.F(9, True),
                         text_color=t["muted"]).pack(anchor="w", padx=15, pady=(13, 3))
            val = ctk.CTkLabel(tile, text=value, font=self.F(25, True),
                               text_color=acc if key in ("today", "overdue") else t["text"])
            val.pack(anchor="w", padx=15, pady=(0, 13))
            self.summary_values[key] = val

        # List toolbar
        toolbar = ctk.CTkFrame(main, fg_color="transparent")
        toolbar.pack(fill="x", pady=(0, 13))
        section = ctk.CTkFrame(toolbar, fg_color="transparent")
        section.pack(side="left")
        self.section_label = ctk.CTkLabel(section, text="TASKS",
                                           font=self.F(14, True), text_color=t["text"])
        self.section_label.pack(anchor="w")
        ctk.CTkLabel(section, text="Keep your next move clear.",
                     font=self.F(10), text_color=t["muted"]).pack(anchor="w", pady=(2, 0))

        self.q = ctk.StringVar()
        self.q.trace_add("write", lambda *a: self.refresh(False))
        self.search = ctk.CTkEntry(
            toolbar, textvariable=self.q, width=230, height=38,
            corner_radius=9, font=self.F(11), placeholder_text="Search tasks  (Ctrl + F)",
            fg_color=t["panel"], border_color=t["card"], text_color=t["text"]
        )
        self.search.pack(side="right", padx=(9, 0))
        self.sortm = ctk.CTkOptionMenu(
            toolbar, values=SORTS, width=125, height=38, corner_radius=9,
            font=self.F(11), command=self.set_sort, fg_color=t["panel"],
            button_color=t["card"], button_hover_color=acc, text_color=t["text"]
        )
        self.sortm.set(self.cfg["sort"])
        self.sortm.pack(side="right")

        self.list = ctk.CTkScrollableFrame(main, fg_color="transparent", corner_radius=0)
        self.list.pack(fill="both", expand=True)

        # Quick capture footer
        quick = ctk.CTkFrame(main, fg_color=t["panel"], corner_radius=10,
                             border_width=1, border_color=mix(t["panel"], t["muted"], .2))
        quick.pack(fill="x", pady=(15, 0))
        ctk.CTkLabel(quick, text="＋", font=self.F(18, True),
                     text_color=acc, width=36).pack(side="left")
        self.qa = ctk.CTkEntry(
            quick, height=43, corner_radius=0, border_width=0,
            fg_color="transparent", font=self.F(11), text_color=t["text"],
            placeholder_text="Quick capture  ·  Try: buy milk #home !high @tomorrow 18:00"
        )
        self.qa.pack(side="left", fill="x", expand=True, padx=(0, 12))
        self.qa.bind("<Return>", self.quick)

    # --- data views
    def match(self, x, f, now):
        d = parse_due(x["due"])
        if f == "Done": return x["done"]
        if x["done"]: return f == "All"
        if f == "Today": return bool(d) and d.date() == now.date()
        if f == "Upcoming": return bool(d) and d.date() > now.date()
        if f == "Overdue": return bool(d) and d < now
        return True

    def all_tags(self):
        return sorted({x["tag"] for x in self.tasks if x["tag"]})

    def visible(self):
        now, q = datetime.now(), self.q.get().lower().strip()
        items = [x for x in self.tasks if self.match(x, self.filter, now) and (not self.tagf or x["tag"] == self.tagf)
                 and (not q or q in (x["title"] + " " + x["desc"] + " " + x["tag"]).lower())]
        key = {"Due date": lambda x: parse_due(x["due"]) or datetime.max, "Priority": lambda x: -x["prio"],
               "Newest": lambda x: -x["created"], "A-Z": lambda x: x["title"].lower()}[self.cfg["sort"]]
        return sorted(items, key=lambda x: (x["done"], not x["pinned"], key(x)))

    def refresh(self, anim=True):
        t, now = self.t, datetime.now()
        for w in self.list.winfo_children():
            w.destroy()

        items = self.visible()
        self.head.configure(text="Your workspace" if self.filter == "All" and not self.tagf else
                            (("#" + self.tagf) if self.tagf else self.filter))
        self.section_label.configure(text=(("#" + self.tagf) if self.tagf else self.filter.upper()))

        total = len(self.tasks)
        done = sum(bool(x.get("done")) for x in self.tasks)
        today_count = sum(1 for x in self.tasks if not x.get("done") and
                          parse_due(x.get("due", "")) and parse_due(x.get("due", "")).date() == now.date())
        overdue_count = sum(1 for x in self.tasks if self.match(x, "Overdue", now))
        self.summary_values["total"].configure(text=str(total))
        self.summary_values["today"].configure(text=str(today_count))
        self.summary_values["overdue"].configure(text=str(overdue_count))
        self.summary_values["completed"].configure(text=str(done))

        for n, b in self.nav.items():
            count = sum(self.match(x, n, now) for x in self.tasks)
            selected = n == self.filter and not self.tagf
            b.configure(
                text=f"{ {'All':'▦','Today':'◷','Upcoming':'↗','Overdue':'!','Done':'✓'}[n] }     {n}   {count}",
                fg_color=mix(t["panel"], t["accent"], .17) if selected else "transparent",
                text_color=t["accent"] if selected else t["text"],
                font=self.F(13, selected)
            )

        for w in self.tagbox.winfo_children():
            w.destroy()
        tags = self.all_tags()
        if not tags:
            ctk.CTkLabel(self.tagbox, text="No tags yet", font=self.F(11),
                         text_color=t["muted"]).pack(anchor="w", padx=12, pady=4)
        for tag in tags:
            ctk.CTkButton(
                self.tagbox, text="  # " + tag, anchor="w", height=32,
                corner_radius=7, font=self.F(11, tag == self.tagf),
                fg_color=mix(t["panel"], t["accent"], .15) if tag == self.tagf else "transparent",
                hover_color=t["card"], text_color=t["accent"] if tag == self.tagf else t["muted"],
                command=lambda tag=tag: self.set_tag(tag)
            ).pack(fill="x", padx=3, pady=2)

        self.stat.configure(text=f"{done} of {total} completed")
        progress = done / total if total else 0
        self.prog.set(progress)

        if not items:
            empty = ctk.CTkFrame(self.list, fg_color=t["panel"], corner_radius=14)
            empty.pack(fill="x", padx=2, pady=12)
            ctk.CTkLabel(empty, text="Nothing on your list yet",
                         font=self.F(18, True), text_color=t["text"]).pack(pady=(28, 5))
            ctk.CTkLabel(empty, text="Create a task or try another filter.",
                         font=self.F(11), text_color=t["muted"]).pack(pady=(0, 28))
        else:
            for i, task in enumerate(items):
                self.card(task, i, anim, now)

    def card(self, x, i, anim, now):
        t = self.t
        acc = t["accent"]
        due = parse_due(x["due"])
        overdue = bool(due) and due < now and not x["done"]

        shell = ctk.CTkFrame(
            self.list, fg_color=t["panel"], corner_radius=12,
            border_width=1, border_color=mix(t["panel"], t["muted"], .18)
        )
        shell.pack(fill="x", padx=2, pady=(0, 9))

        stripe = PRIO_COL[x["prio"]]
        ctk.CTkFrame(shell, width=4, corner_radius=3, fg_color=stripe).pack(
            side="left", fill="y", padx=(0, 14), pady=12
        )

        var = ctk.BooleanVar(value=x["done"])
        ctk.CTkCheckBox(
            shell, text="", width=22, checkbox_width=19, checkbox_height=19,
            variable=var, fg_color=acc, hover_color=mix(acc, "#000000", .2),
            border_color=t["muted"], checkmark_color=on(acc),
            command=lambda: self.toggle(x, var.get())
        ).pack(side="left", padx=(13, 12), pady=17)

        content = ctk.CTkFrame(shell, fg_color="transparent")
        content.pack(side="left", fill="both", expand=True, pady=14)

        title_row = ctk.CTkFrame(content, fg_color="transparent")
        title_row.pack(fill="x")
        ctk.CTkLabel(
            title_row, text=x["title"], anchor="w",
            font=self.F(14, True, strike=x["done"]),
            text_color=t["muted"] if x["done"] else t["text"]
        ).pack(side="left", fill="x", expand=True)

        if x["pinned"]:
            ctk.CTkLabel(title_row, text="★", font=self.F(12, True),
                         text_color=acc).pack(side="right", padx=(8, 0))

        if x["desc"]:
            ctk.CTkLabel(
                content, text=x["desc"], anchor="w", justify="left",
                wraplength=760, font=self.F(11), text_color=t["muted"]
            ).pack(fill="x", pady=(5, 0))

        meta = ctk.CTkFrame(content, fg_color="transparent")
        meta.pack(fill="x", pady=(9, 0))

        def chip(label, color=None, foreground=None):
            ctk.CTkLabel(
                meta, text=f" {label} ", height=22, corner_radius=5,
                font=self.F(10, True), fg_color=color or t["card"],
                text_color=foreground or t["muted"]
            ).pack(side="left", padx=(0, 6))

        if due:
            chip(due_text(x["due"]), "#4a2020" if overdue else None,
                 "#ff8b82" if overdue else t["muted"])
        if x["tag"]:
            chip("#" + x["tag"], mix(t["card"], acc, .18), acc)
        chip(PRIO[x["prio"]], mix(t["card"], stripe, .16), stripe)
        if x["repeat"] != "none":
            chip("Repeats · " + x["repeat"])

        actions = ctk.CTkFrame(shell, fg_color="transparent")
        actions.pack(side="right", padx=12)
        for label, command, danger in (
            ("☆" if not x["pinned"] else "★", lambda: self.pin(x), False),
            ("Edit", lambda: self.edit(x), False),
            ("Delete", lambda: self.delete(x), True),
        ):
            ctk.CTkButton(
                actions, text=label, width=54 if label in ("Edit", "Delete") else 32,
                height=30, corner_radius=7, font=self.F(10, True),
                fg_color="transparent", hover_color=t["card"],
                text_color="#ff7777" if danger else t["muted"],
                command=command
            ).pack(side="left", padx=2)

        if anim:
            shell.configure(border_color=mix(t["panel"], acc, .45))
            self.after(min(i, 8) * 25, lambda w=shell: w.configure(
                border_color=mix(t["panel"], t["muted"], .18)
            ))

    def pulse(self, lbl, a, b, k=0):
        try:
            lbl.configure(text_color=mix(a, b, abs(math.sin(k / 6))))
            lbl.after(60, self.pulse, lbl, a, b, k + 1)
        except TclError:
            pass

    # --- actions
    def set_filter(self, n): self.filter, self.tagf = n, None; self.refresh()
    def set_tag(self, tg): self.tagf = None if self.tagf == tg else tg; self.refresh()
    def set_sort(self, s): self.cfg["sort"] = s; save(CFG, self.cfg); self.refresh()
    def edit(self, task=None): Editor(self, task)
    def commit(self): save(DB, self.tasks); self.refresh()
    def pin(self, x): x["pinned"] = not x["pinned"]; self.commit()

    def toggle(self, x, v):
        x["done"] = v
        d, r = parse_due(x["due"]), x["repeat"]
        if v:
            self.toast(random.choice(HYPE))
            if d and r != "none":
                nd = d + timedelta(1) if r == "daily" else d + timedelta(7) if r == "weekly" else add_month(d)
                fmt = "%Y-%m-%d %H:%M" if " " in x["due"] else "%Y-%m-%d"
                self.tasks.append(dict(x, id=uuid.uuid4().hex, done=False, due=nd.strftime(fmt), created=datetime.now().timestamp()))
                x["repeat"] = "none"
        save(DB, self.tasks)
        self.after(280, lambda: self.refresh(False))

    def delete(self, x):
        self.tasks.remove(x)
        self.trash.append(x)
        self.toast("Deleted  -  Ctrl+Z to undo")
        self.commit()

    def undo(self):
        if self.trash:
            self.tasks.append(self.trash.pop())
            self.toast("Task is back")
            self.commit()

    def quick(self, e):
        s = self.qa.get().strip()
        if not s: return
        tag, pr, date, tm, words = "", 1, "", "", []
        today = datetime.now().date()
        for w in s.split():
            lw = w.lower()
            if w.startswith("#") and len(w) > 1: tag = w[1:]
            elif lw in ("!low", "!med", "!high"): pr = {"!low": 0, "!med": 1, "!high": 2}[lw]
            elif w.startswith("@") and lw[1:] == "today": date = str(today)
            elif w.startswith("@") and lw[1:] == "tomorrow": date = str(today + timedelta(1))
            elif w.startswith("@+") and lw[2:].isdigit(): date = str(today + timedelta(int(lw[2:])))
            elif w.startswith("@") and parse_due(lw[1:]): date = lw[1:]
            elif len(w) == 5 and w[2] == ":" and parse_due("2000-01-01 " + w): tm = w
            else: words.append(w)
        if tm and not date: date = str(today)
        self.tasks.append(new_task(title=" ".join(words) or s, tag=tag, prio=pr, due=(date + " " + tm).strip()))
        self.qa.delete(0, "end")
        self.commit()

    # --- toast + reminders
    def toast(self, msg, beep=False):
        t = self.t
        try: self._toast.destroy()
        except Exception: pass
        lb = ctk.CTkLabel(self, text="   " + msg + "   ", height=40, corner_radius=10, fg_color=t["accent"],
                          text_color=on(t["accent"]), font=self.F(15, True))
        self._toast = lb
        lb.place(relx=1, rely=0.97, anchor="se", x=320)
        out = lambda: tween(lb, lambda e: lb.place_configure(x=-24 + 344 * e), 12, 15, lb.destroy)
        tween(lb, lambda e: lb.place_configure(x=320 - 344 * e), 14, 15, lambda: lb.after(2200, out))
        if beep:
            try:
                import winsound
                winsound.MessageBeep()
            except Exception:
                pass

    def check_due(self):
        now = datetime.now()
        for x in self.tasks:
            d = parse_due(x["due"])
            if d and not x["done"] and x["id"] not in self.notified and " " in x["due"] \
                    and timedelta(minutes=-1) <= d - now <= timedelta(minutes=10):
                self.notified.add(x["id"])
                self.toast("Due soon: " + x["title"][:40], beep=True)
        self.after(30000, self.check_due)


# ---------------------------------------------------------------- dialogs
def dialog_base(win, app, w, h):
    win.geometry(f"{w}x{h}+{app.winfo_x() + (app.winfo_width() - w) // 2}+{app.winfo_y() + 40}")
    win.configure(fg_color=app.t["panel"])
    win.resizable(False, False)
    win.attributes("-alpha", 0)
    tween(win, lambda e: win.attributes("-alpha", e), 10)
    win.after(150, lambda: (win.lift(), win.focus(), win.grab_set()))


class Editor(ctk.CTkToplevel):
    def __init__(self, app, task=None):
        super().__init__(app)
        self.app, self.task, t = app, task, app.t
        self.title("Edit task" if task else "New task")
        dialog_base(self, app, 460, 690)

        def lab(s):
            ctk.CTkLabel(self, text=s, font=app.F(11, True), text_color=t["muted"]).pack(anchor="w", padx=22, pady=(12, 2))
        kw = dict(fg_color=t["card"], border_color=t["card"], text_color=t["text"])
        lab("TITLE")
        self.title_e = ctk.CTkEntry(self, height=38, **kw)
        self.title_e.pack(fill="x", padx=22)
        lab("DESCRIPTION")
        self.desc = ctk.CTkTextbox(self, height=90, fg_color=t["card"], text_color=t["text"])
        self.desc.pack(fill="x", padx=22)
        lab("TAG")
        self.tag = ctk.CTkComboBox(self, values=app.all_tags() or [""], fg_color=t["card"], border_color=t["card"],
                                   button_color=t["accent"], text_color=t["text"])
        self.tag.pack(fill="x", padx=22)
        lab("PRIORITY")
        self.prio = ctk.CTkSegmentedButton(self, values=PRIO, selected_color=t["accent"], selected_hover_color=t["accent"],
                                           unselected_color=t["card"], text_color=on(t["accent"]))
        self.prio.pack(fill="x", padx=22)
        lab("DUE DATE  /  TIME")
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=22)
        self.date_e = ctk.CTkEntry(row, placeholder_text="YYYY-MM-DD", height=36, **kw)
        self.date_e.pack(side="left", fill="x", expand=True)
        self.time_e = ctk.CTkEntry(row, placeholder_text="HH:MM", width=90, height=36, **kw)
        self.time_e.pack(side="left", padx=(8, 0))
        qb = ctk.CTkFrame(self, fg_color="transparent")
        qb.pack(fill="x", padx=22, pady=6)
        today = datetime.now().date()
        for txt, n in (("Today", 0), ("Tomorrow", 1), ("+1 Week", 7)):
            ctk.CTkButton(qb, text=txt, width=80, height=28, fg_color=t["card"], hover_color=t["accent"], text_color=t["text"],
                          command=lambda n=n: self.setdate(str(today + timedelta(n)))).pack(side="left", padx=(0, 6))
        ctk.CTkButton(qb, text="Clear", width=60, height=28, fg_color=t["card"], hover_color="#444444", text_color=t["text"],
                      command=lambda: self.setdate("")).pack(side="left")
        lab("REPEAT")
        self.rep = ctk.CTkOptionMenu(self, values=REPEATS, fg_color=t["card"], button_color=t["card"],
                                     button_hover_color=t["accent"], text_color=t["text"])
        self.rep.pack(anchor="w", padx=22)
        bt = ctk.CTkFrame(self, fg_color="transparent")
        bt.pack(side="bottom", fill="x", padx=22, pady=18)
        ctk.CTkButton(bt, text="SAVE", height=42, font=app.F(13, True), fg_color=t["accent"], text_color=on(t["accent"]),
                      hover_color=mix(t["accent"], "#000000", .3), command=self.save).pack(side="left", fill="x", expand=True)
        ctk.CTkButton(bt, text="Cancel", height=42, width=90, fg_color=t["card"], text_color=t["text"],
                      hover_color="#444444", command=self.destroy).pack(side="left", padx=(8, 0))
        # prefill
        x = task or new_task()
        self.title_e.insert(0, x["title"])
        self.desc.insert("1.0", x["desc"])
        self.tag.set(x["tag"])
        self.prio.set(PRIO[x["prio"]])
        self.rep.set(x["repeat"])
        if x["due"]:
            self.date_e.insert(0, x["due"][:10])
            if " " in x["due"]: self.time_e.insert(0, x["due"][11:])
        self.title_e.focus()

    def setdate(self, s):
        self.date_e.delete(0, "end")
        if s: self.date_e.insert(0, s)

    def save(self):
        title, ds, tm = self.title_e.get().strip(), self.date_e.get().strip(), self.time_e.get().strip()
        bad = "#ff3b3b"
        if not title:
            self.title_e.configure(border_color=bad)
            return
        due = (ds + (" " + tm if tm else "")) if ds else ""
        if due and not parse_due(due):
            self.date_e.configure(border_color=bad)
            self.time_e.configure(border_color=bad)
            return
        data = dict(title=title, desc=self.desc.get("1.0", "end").strip(), tag=self.tag.get().strip().lstrip("#"),
                    prio=PRIO.index(self.prio.get()), due=due, repeat=self.rep.get())
        if self.task: self.task.update(data)
        else: self.app.tasks.append(new_task(**data))
        self.app.commit()
        self.destroy()


class Settings(ctk.CTkToplevel):
    def __init__(self, app):
        super().__init__(app)
        self.app, t = app, app.t
        self.title("Settings")
        dialog_base(self, app, 440, 600)
        self.theme = app.cfg["theme"]
        self.accent = app.cfg["accent"]

        def lab(s):
            ctk.CTkLabel(self, text=s, font=app.F(11, True), text_color=t["muted"]).pack(anchor="w", padx=22, pady=(14, 2))
        lab("THEME")
        self.tm = ctk.CTkOptionMenu(self, values=list(THEMES), fg_color=t["card"], button_color=t["card"],
                                    button_hover_color=t["accent"], text_color=t["text"], command=lambda v: setattr(self, "theme", v))
        self.tm.set(self.theme)
        self.tm.pack(anchor="w", padx=22)
        lab("ACCENT COLOR  (overrides theme accent)")
        r = ctk.CTkFrame(self, fg_color="transparent")
        r.pack(anchor="w", padx=22)
        ctk.CTkButton(r, text="Pick color", width=110, fg_color=t["card"], hover_color=t["accent"], text_color=t["text"],
                      command=self.pick).pack(side="left")
        ctk.CTkButton(r, text="Reset", width=70, fg_color=t["card"], hover_color="#444444", text_color=t["text"],
                      command=lambda: setattr(self, "accent", "")).pack(side="left", padx=6)
        lab("FONT FAMILY  (put .ttf/.otf files in the fonts folder, then type the font name)")
        self.font = ctk.CTkEntry(self, height=36, fg_color=t["card"], border_color=t["card"], text_color=t["text"])
        self.font.insert(0, app.cfg["font"])
        self.font.pack(fill="x", padx=22)
        ctk.CTkLabel(self, text=str(DATA / "fonts"), font=app.F(10), text_color=t["muted"]).pack(anchor="w", padx=22)
        lab("WINDOW OPACITY")
        ctk.CTkSlider(self, from_=0.5, to=1, progress_color=t["accent"], button_color=t["accent"],
                      command=self.opacity).pack(fill="x", padx=22)
        self.top = ctk.CTkSwitch(self, text="Always on top", progress_color=t["accent"], text_color=t["text"], command=self.ontop)
        self.top.pack(anchor="w", padx=22, pady=14)
        if app.cfg["topmost"]: self.top.select()
        r2 = ctk.CTkFrame(self, fg_color="transparent")
        r2.pack(anchor="w", padx=22)
        for txt, cmd in (("Export", self.export), ("Import", self.imp), ("Clear done", self.clear)):
            ctk.CTkButton(r2, text=txt, width=90, fg_color=t["card"], hover_color=t["accent"], text_color=t["text"],
                          command=cmd).pack(side="left", padx=(0, 6))
        ctk.CTkButton(self, text="APPLY", height=42, font=app.F(13, True), fg_color=t["accent"], text_color=on(t["accent"]),
                      hover_color=mix(t["accent"], "#000000", .3), command=self.apply).pack(side="bottom", fill="x", padx=22, pady=18)

    def pick(self):
        c = colorchooser.askcolor(parent=self)[1]
        if c: self.accent = c

    def opacity(self, v):
        self.app.cfg["opacity"] = round(v, 2)
        self.app.attributes("-alpha", v)

    def ontop(self):
        self.app.cfg["topmost"] = bool(self.top.get())
        self.app.attributes("-topmost", self.app.cfg["topmost"])

    def export(self):
        p = filedialog.asksaveasfilename(parent=self, defaultextension=".json", initialfile="tasks_backup.json")
        if p: save(Path(p), self.app.tasks)

    def imp(self):
        p = filedialog.askopenfilename(parent=self, filetypes=[("JSON", "*.json")])
        if p:
            have = {x["id"] for x in self.app.tasks}
            self.app.tasks += [new_task(**x) for x in load(Path(p), []) if x.get("id") not in have]
            self.app.commit()

    def clear(self):
        self.app.tasks = [x for x in self.app.tasks if not x["done"]]
        self.app.commit()

    def apply(self):
        c = self.app.cfg
        if self.theme != c["theme"]: self.accent = ""
        c.update(theme=self.theme, accent=self.accent, font=self.font.get().strip() or "Segoe UI")
        save(CFG, c)
        self.app.build()
        self.app.refresh()
        self.destroy()


if __name__ == "__main__":
    ctk.set_default_color_theme("dark-blue")
    App().mainloop()
