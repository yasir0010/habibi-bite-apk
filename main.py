import calendar
import csv
from datetime import datetime, timedelta
import json
import os
import threading
import urllib.error
import urllib.request

from kivy.app import App
from kivy.clock import Clock
from kivy.graphics import Color, Line, Rectangle, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.screenmanager import Screen, ScreenManager, SlideTransition
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput

SECRET_PIN = "4008"


def get_storage_dir():
  try:
    from android.storage import app_storage_path

    return app_storage_path()
  except ImportError:
    pass
  android_download = "/storage/emulated/0/Download"
  try:
    if os.path.isdir(android_download) and os.access(
        android_download, os.W_OK
    ):
      return android_download
  except Exception:
    pass
  try:
    return os.path.dirname(os.path.abspath(__file__))
  except Exception:
    return os.getcwd()


STORAGE_DIR = get_storage_dir()
FILE_NAME = os.path.join(STORAGE_DIR, "habibi_bite_daily_profit.csv")
CONFIG_FILE = os.path.join(STORAGE_DIR, "habibi_bite_drive_config.json")


def init_file():
  if STORAGE_DIR:
    os.makedirs(STORAGE_DIR, exist_ok=True)
  if not os.path.exists(FILE_NAME):
    with open(FILE_NAME, mode="w", newline="", encoding="utf-8") as f:
      writer = csv.writer(f)
      writer.writerow([
          "Date",
          "Total_Sale",
          "Total_Expense",
          "Net_Profit",
          "Expense_Note",
      ])
  if not os.path.exists(CONFIG_FILE):
    default_cfg = {
        "account_email": "",
        "webhook_url": "",
        "auto_sync": True,
        "pending_sync": False,
        "last_sync": "Never",
        "last_status": "Pending",
    }
    with open(CONFIG_FILE, mode="w", encoding="utf-8") as f:
      json.dump(default_cfg, f, indent=2)


def load_drive_config():
  init_file()
  try:
    with open(CONFIG_FILE, mode="r", encoding="utf-8") as f:
      data = json.load(f)
  except Exception:
    data = {}
  return {
      "account_email": data.get("account_email", ""),
      "webhook_url": data.get("webhook_url", ""),
      "auto_sync": bool(data.get("auto_sync", True)),
      "pending_sync": bool(data.get("pending_sync", False)),
      "last_sync": data.get("last_sync", "Never"),
      "last_status": data.get("last_status", "Pending"),
  }


def save_drive_config(cfg):
  with open(CONFIG_FILE, mode="w", encoding="utf-8") as f:
    json.dump(cfg, f, indent=2)


BG_APP = (0.06, 0.09, 0.16, 1)
BG_CARD = (0.12, 0.16, 0.23, 1)
BG_INPUT = (0.08, 0.11, 0.18, 1)
BORDER_SUBTLE = (0.22, 0.28, 0.38, 1)
TEXT_MAIN = (0.95, 0.96, 0.98, 1)
TEXT_MUTED = (0.64, 0.70, 0.80, 1)
ACCENT_GREEN = (0.09, 0.64, 0.29, 1)
ACCENT_BLUE = (0.01, 0.52, 0.78, 1)
ACCENT_PURPLE = (0.49, 0.23, 0.93, 1)
ACCENT_AMBER = (0.85, 0.47, 0.02, 1)
ACCENT_RED = (0.86, 0.15, 0.15, 1)


class ProButton(Button):

  def __init__(
      self,
      bg_color=ACCENT_BLUE,
      radius=10,
      font_size_sp=14,
      bold=True,
      **kwargs,
  ):
    super().__init__(**kwargs)
    self.background_normal = ""
    self.background_down = ""
    self.background_color = (0, 0, 0, 0)
    self.color = TEXT_MAIN
    self.bold = bold
    self.font_size = f"{font_size_sp}sp"
    self._bg_color = bg_color
    self._radius = radius
    with self.canvas.before:
      self._color_instr = Color(*self._bg_color)
      self._rect = RoundedRectangle(
          pos=self.pos, size=self.size, radius=[dp(radius)] * 4
      )
    self.bind(
        pos=self._sync,
        size=self._sync,
        state=self._on_state,
        disabled=self._on_state,
    )
    self._on_state()

  def _sync(self, *_):
    self._rect.pos = self.pos
    self._rect.size = self.size

  def _on_state(self, *_):
    r, g, b, a = self._bg_color
    if self.disabled:
      self._color_instr.rgba = (r * 0.42, g * 0.42, b * 0.42, a)
    elif self.state == "down":
      self._color_instr.rgba = (r * 0.72, g * 0.72, b * 0.72, a)
    else:
      self._color_instr.rgba = (r, g, b, a)


class CardBox(BoxLayout):

  def __init__(self, bg_color=BG_CARD, radius=14, border_color=None, **kwargs):
    super().__init__(**kwargs)
    self._bg_color = bg_color
    self._radius = radius
    self._border_color = border_color
    with self.canvas.before:
      self._bg_instr = Color(*self._bg_color)
      self._rect = RoundedRectangle(
          pos=self.pos, size=self.size, radius=[dp(radius)] * 4
      )
      if self._border_color:
        self._bd_instr = Color(*self._border_color)
        self._line = Line(
            rounded_rectangle=(
                self.x,
                self.y,
                self.width,
                self.height,
                dp(radius),
            ),
            width=1.1,
        )
      else:
        self._line = None
    self.bind(pos=self._update_canvas, size=self._update_canvas)

  def _update_canvas(self, *_):
    self._rect.pos = self.pos
    self._rect.size = self.size
    if self._line:
      self._line.rounded_rectangle = (
          self.x,
          self.y,
          self.width,
          self.height,
          dp(self._radius),
      )


class ClickableCard(ButtonBehavior, CardBox):
  pass


class ProInput(TextInput):

  def __init__(self, **kwargs):
    super().__init__(**kwargs)
    self.background_normal = ""
    self.background_active = ""
    self.background_color = BG_INPUT
    self.foreground_color = TEXT_MAIN
    self.hint_text_color = (0.48, 0.55, 0.66, 1)
    self.cursor_color = (0.22, 0.74, 0.97, 1)
    self.multiline = False
    self.padding = [dp(12), dp(12)]
    self.font_size = "15sp"
    with self.canvas.after:
      Color(*BORDER_SUBTLE)
      self._border = Line(
          rounded_rectangle=(self.x, self.y, self.width, self.height, dp(8)),
          width=1,
      )
    self.bind(pos=self._sync_border, size=self._sync_border)

  def _sync_border(self, *_):
    self._border.rounded_rectangle = (
        self.x,
        self.y,
        self.width,
        self.height,
        dp(8),
    )


def make_top_bar(title, on_back=None):
  bar = CardBox(
      orientation="horizontal",
      size_hint_y=None,
      height=dp(58),
      padding=[dp(10), dp(8)],
      spacing=dp(8),
      bg_color=(0.10, 0.14, 0.22, 1),
      border_color=BORDER_SUBTLE,
  )
  if on_back:
    bar.add_widget(
        ProButton(
            text="<- Back",
            bg_color=(0.24, 0.30, 0.40, 1),
            size_hint_x=None,
            width=dp(92),
            font_size_sp=13,
            on_release=lambda *_: on_back(),
        )
    )
  bar.add_widget(
      Label(
          text=title,
          bold=True,
          color=TEXT_MAIN,
          font_size="16sp",
          halign="left",
          valign="middle",
      )
  )
  return bar


def show_alert(title, message, color=ACCENT_BLUE):
  content = BoxLayout(
      orientation="vertical", padding=dp(14), spacing=dp(12)
  )
  content.add_widget(
      Label(text=message, color=TEXT_MAIN, font_size="14sp", halign="center")
  )
  popup = Popup(
      title=title,
      content=content,
      size_hint=(0.88, 0.34),
      background_color=BG_CARD,
  )
  content.add_widget(
      ProButton(
          text="OK",
          bg_color=color,
          size_hint_y=None,
          height=dp(44),
          on_release=popup.dismiss,
      )
  )
  popup.open()


def require_pin(action_name, on_success, accent=ACCENT_AMBER):
  box = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(10))
  box.add_widget(
      Label(
          text=f"{action_name} ke liye secret password dalein:",
          color=TEXT_MAIN,
          font_size="13sp",
          size_hint_y=None,
          height=dp(28),
      )
  )
  pin_input = ProInput(
      hint_text="Password (4 digits)",
      password=True,
      input_filter="int",
      size_hint_y=None,
      height=dp(48),
  )
  err_lbl = Label(
      text="",
      color=(0.97, 0.44, 0.44, 1),
      font_size="12sp",
      size_hint_y=None,
      height=dp(22),
  )
  box.add_widget(pin_input)
  box.add_widget(err_lbl)

  popup = Popup(
      title="Password Required",
      content=box,
      size_hint=(0.88, 0.42),
      background_color=BG_CARD,
      auto_dismiss=False,
  )

  def _verify(*_):
    if pin_input.text.strip() == SECRET_PIN:
      popup.dismiss()
      on_success()
    else:
      err_lbl.text = "Ghalat password! Dobara try karein."
      pin_input.text = ""

  btn_row = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
  btn_row.add_widget(
      ProButton(
          text="Cancel",
          bg_color=(0.24, 0.30, 0.40, 1),
          on_release=popup.dismiss,
      )
  )
  btn_row.add_widget(
      ProButton(
          text="Confirm",
          bg_color=accent,
          on_release=_verify,
      )
  )
  box.add_widget(btn_row)
  pin_input.bind(on_text_validate=_verify)
  popup.open()


class BaseScreen(Screen):

  def __init__(self, **kwargs):
    super().__init__(**kwargs)
    self.root_box = BoxLayout(
        orientation="vertical", padding=dp(12), spacing=dp(10)
    )
    with self.root_box.canvas.before:
      Color(*BG_APP)
      self._bg = Rectangle(pos=self.root_box.pos, size=self.root_box.size)
    self.root_box.bind(
        pos=lambda w, v: setattr(self._bg, "pos", v),
        size=lambda w, v: setattr(self._bg, "size", v),
    )
    self.add_widget(self.root_box)


class DriveSyncScreen(BaseScreen):
  """Google Drive Account + Apps Script Auto-Sync screen."""

  def __init__(self, app_ref, **kwargs):
    super().__init__(**kwargs)
    self.app_ref = app_ref
    self.root_box.add_widget(
        make_top_bar("GOOGLE DRIVE SYNC", on_back=lambda: self.app_ref.go("home"))
    )

    card = CardBox(
        orientation="vertical",
        padding=dp(14),
        spacing=dp(10),
        border_color=BORDER_SUBTLE,
    )
    card.add_widget(
        Label(
            text="Google Account (Email / Label):",
            color=TEXT_MUTED,
            font_size="12sp",
            size_hint_y=None,
            height=dp(22),
            halign="left",
        )
    )
    self.txt_email = ProInput(
        hint_text="e.g. habibibite@gmail.com",
        size_hint_y=None,
        height=dp(48),
    )
    card.add_widget(self.txt_email)

    card.add_widget(
        Label(
            text="Apps Script Web App URL:",
            color=TEXT_MUTED,
            font_size="12sp",
            size_hint_y=None,
            height=dp(22),
            halign="left",
        )
    )
    self.txt_url = ProInput(
        hint_text="https://script.google.com/macros/s/.../exec",
        size_hint_y=None,
        height=dp(48),
    )
    card.add_widget(self.txt_url)

    self.btn_auto = ProButton(
        text="Auto-Sync on Open & Save: ON",
        bg_color=ACCENT_GREEN,
        font_size_sp=14,
        size_hint_y=None,
        height=dp(48),
        on_release=lambda *_: self.toggle_auto_sync(),
    )
    card.add_widget(self.btn_auto)

    card.add_widget(
        ProButton(
            text="Save Account & URL",
            bg_color=ACCENT_BLUE,
            font_size_sp=15,
            size_hint_y=None,
            height=dp(50),
            on_release=lambda *_: self.save_config(),
        )
    )
    card.add_widget(
        ProButton(
            text="Sync Now to Google Drive",
            bg_color=ACCENT_PURPLE,
            font_size_sp=15,
            size_hint_y=None,
            height=dp(52),
            on_release=lambda *_: self.app_ref.trigger_sync(manual=True),
        )
    )

    self.lbl_status = Label(
        text="Status: Pending\nLast Sync: Never",
        color=TEXT_MAIN,
        font_size="13sp",
        halign="center",
    )
    card.add_widget(self.lbl_status)
    self.root_box.add_widget(card)
    self.refresh()

  def refresh(self):
    cfg = self.app_ref.drive_cfg
    self.txt_email.text = cfg.get("account_email", "")
    self.txt_url.text = cfg.get("webhook_url", "")
    auto_on = cfg.get("auto_sync", True)
    self.btn_auto.text = (
        "Auto-Sync on Open & Save: ON"
        if auto_on
        else "Auto-Sync on Open & Save: OFF"
    )
    self.btn_auto._bg_color = ACCENT_GREEN if auto_on else (0.28, 0.34, 0.44, 1)
    self.btn_auto._on_state()
    pending_txt = " (Queued)" if cfg.get("pending_sync") else ""
    self.lbl_status.text = (
        f"Status: {cfg.get('last_status', 'Pending')}{pending_txt}\n"
        f"Last Sync: {cfg.get('last_sync', 'Never')}"
    )

  def toggle_auto_sync(self):
    self.app_ref.drive_cfg["auto_sync"] = not self.app_ref.drive_cfg.get(
        "auto_sync", True
    )
    save_drive_config(self.app_ref.drive_cfg)
    self.refresh()

  def save_config(self):
    self.app_ref.drive_cfg["account_email"] = self.txt_email.text.strip()
    self.app_ref.drive_cfg["webhook_url"] = self.txt_url.text.strip()
    save_drive_config(self.app_ref.drive_cfg)
    self.refresh()
    show_alert("Saved", "Google Drive settings save ho gayin.", ACCENT_GREEN)
    if self.app_ref.drive_cfg.get("auto_sync"):
      self.app_ref.trigger_sync(manual=False)


class HomeScreen(BaseScreen):

  def __init__(self, app_ref, **kwargs):
    super().__init__(**kwargs)
    self.app_ref = app_ref
    self.root_box.add_widget(make_top_bar("HABIBI BITE  •  PROFIT"))

    self.root_box.add_widget(
        Label(
            text=f"File: {FILE_NAME}",
            color=TEXT_MUTED,
            font_size="11sp",
            size_hint_y=None,
            height=dp(22),
            shorten=True,
            shorten_from="left",
        )
    )

    kpi_row = BoxLayout(size_hint_y=None, height=dp(90), spacing=dp(8))
    self.lbl_sale = self._kpi(kpi_row, "TOTAL SALE", "0", ACCENT_BLUE)
    self.lbl_exp = self._kpi(
        kpi_row, "KHARCHA", "0", (0.78, 0.25, 0.25, 1)
    )
    self.lbl_profit = self._kpi(kpi_row, "PROFIT", "0", ACCENT_GREEN)
    self.root_box.add_widget(kpi_row)

    menu_card = CardBox(
        orientation="vertical",
        padding=dp(12),
        spacing=dp(9),
        border_color=BORDER_SUBTLE,
    )
    menu_card.add_widget(
        ProButton(
            text="Entry / Backdate Hisaab",
            bg_color=ACCENT_GREEN,
            font_size_sp=15,
            size_hint_y=None,
            height=dp(52),
            on_release=lambda *_: self.app_ref.go("entry"),
        )
    )
    menu_card.add_widget(
        ProButton(
            text="Calendar Hisaab (Single Date)",
            bg_color=ACCENT_PURPLE,
            font_size_sp=14,
            size_hint_y=None,
            height=dp(52),
            on_release=lambda *_: self.app_ref.open_lookup(),
        )
    )
    menu_card.add_widget(
        ProButton(
            text="Range Calendar (From - To)",
            bg_color=ACCENT_AMBER,
            font_size_sp=14,
            size_hint_y=None,
            height=dp(52),
            on_release=lambda *_: self.app_ref.open_range(),
        )
    )
    menu_card.add_widget(
        ProButton(
            text="Reports (Daily / Weekly / Monthly)",
            bg_color=ACCENT_BLUE,
            font_size_sp=14,
            size_hint_y=None,
            height=dp(52),
            on_release=lambda *_: self.app_ref.go("reports"),
        )
    )
    self.btn_sync_home = ProButton(
        text="Google Drive Sync (Auto)",
        bg_color=(0.10, 0.44, 0.56, 1),
        font_size_sp=14,
        size_hint_y=None,
        height=dp(52),
        on_release=lambda *_: self.app_ref.go("drive_sync"),
    )
    menu_card.add_widget(self.btn_sync_home)
    self.root_box.add_widget(menu_card)

  def _kpi(self, parent, title, val, accent):
    c = CardBox(
        orientation="vertical", padding=[dp(8), dp(8)], border_color=accent
    )
    c.add_widget(Label(text=title, color=TEXT_MUTED, font_size="10sp"))
    lbl = Label(text=val, bold=True, color=TEXT_MAIN, font_size="16sp")
    c.add_widget(lbl)
    parent.add_widget(c)
    return lbl

  def refresh(self):
    rows = self.app_ref.read_rows()
    s = sum(r["Total_Sale"] for r in rows)
    e = sum(r["Total_Expense"] for r in rows)
    p = s - e
    self.lbl_sale.text = f"{s:,.0f}"
    self.lbl_exp.text = f"{e:,.0f}"
    self.lbl_profit.text = f"{p:,.0f}"
    self.lbl_profit.color = (
        (0.29, 0.87, 0.50, 1) if p >= 0 else (0.97, 0.44, 0.44, 1)
    )
    cfg = self.app_ref.drive_cfg
    tag = "Queued" if cfg.get("pending_sync") else cfg.get("last_status", "Auto")
    self.btn_sync_home.text = f"Google Drive Sync ({tag})"


class RangeCalendarScreen(BaseScreen):

  def __init__(self, app_ref, **kwargs):
    super().__init__(**kwargs)
    self.app_ref = app_ref
    now = datetime.now()
    self.current = now
    self.target_field = "from"
    self.from_date = now.replace(day=1).strftime("%Y-%m-%d")
    self.to_date = now.strftime("%Y-%m-%d")

    self.root_box.add_widget(
        make_top_bar("RANGE CALENDAR", on_back=lambda: self.app_ref.go("home"))
    )

    pick_row = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(6))
    self.btn_from_mode = ProButton(
        text="From:",
        bg_color=ACCENT_BLUE,
        size_hint_x=0.22,
        font_size_sp=12,
        on_release=lambda *_: self.set_target("from"),
    )
    self.txt_from = ProInput(
        text=self.from_date, hint_text="YYYY-MM-DD", size_hint_x=0.28
    )
    self.btn_to_mode = ProButton(
        text="To:",
        bg_color=(0.24, 0.30, 0.40, 1),
        size_hint_x=0.18,
        font_size_sp=12,
        on_release=lambda *_: self.set_target("to"),
    )
    self.txt_to = ProInput(
        text=self.to_date, hint_text="YYYY-MM-DD", size_hint_x=0.32
    )
    pick_row.add_widget(self.btn_from_mode)
    pick_row.add_widget(self.txt_from)
    pick_row.add_widget(self.btn_to_mode)
    pick_row.add_widget(self.txt_to)
    self.root_box.add_widget(pick_row)

    q_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(6))
    q_row.add_widget(
        ProButton(
            text="7 Din",
            bg_color=(0.16, 0.27, 0.36, 1),
            font_size_sp=12,
            on_release=lambda *_: self.set_preset(7),
        )
    )
    q_row.add_widget(
        ProButton(
            text="30 Din",
            bg_color=(0.16, 0.27, 0.36, 1),
            font_size_sp=12,
            on_release=lambda *_: self.set_preset(30),
        )
    )
    q_row.add_widget(
        ProButton(
            text="Is Mahine",
            bg_color=(0.16, 0.27, 0.36, 1),
            font_size_sp=12,
            on_release=lambda *_: self.set_month_preset(),
        )
    )
    q_row.add_widget(
        ProButton(
            text="Dekhein",
            bg_color=ACCENT_GREEN,
            font_size_sp=12,
            on_release=lambda *_: self.apply_typed_range(),
        )
    )
    self.root_box.add_widget(q_row)

    cal_card = CardBox(
        orientation="vertical",
        padding=dp(8),
        spacing=dp(4),
        border_color=BORDER_SUBTLE,
        size_hint_y=0.46,
    )
    nav = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(4))
    nav.add_widget(
        ProButton(
            text="<<", font_size_sp=12, on_release=lambda *_: self._shift_y(-1)
        )
    )
    nav.add_widget(
        ProButton(
            text="<", font_size_sp=12, on_release=lambda *_: self._shift_m(-1)
        )
    )
    self.lbl_ym = Label(text="", bold=True, color=TEXT_MAIN, font_size="13sp")
    nav.add_widget(self.lbl_ym)
    nav.add_widget(
        ProButton(
            text=">", font_size_sp=12, on_release=lambda *_: self._shift_m(1)
        )
    )
    nav.add_widget(
        ProButton(
            text=">>", font_size_sp=12, on_release=lambda *_: self._shift_y(1)
        )
    )
    cal_card.add_widget(nav)

    self.grid = GridLayout(cols=7, spacing=dp(3))
    cal_card.add_widget(self.grid)
    self.root_box.add_widget(cal_card)

    self.lbl_summary = Label(
        text="",
        bold=True,
        color=TEXT_MAIN,
        font_size="12sp",
        size_hint_y=None,
        height=dp(32),
    )
    self.root_box.add_widget(self.lbl_summary)

    scroll = ScrollView(do_scroll_x=False)
    self.list_box = BoxLayout(
        orientation="vertical", size_hint_y=None, spacing=dp(6)
    )
    self.list_box.bind(minimum_height=self.list_box.setter("height"))
    scroll.add_widget(self.list_box)
    self.root_box.add_widget(scroll)

    self._sync_mode_colors()
    self._render_calendar()
    self.refresh()

  def set_target(self, target):
    self.target_field = target
    self._sync_mode_colors()

  def _sync_mode_colors(self):
    self.btn_from_mode._bg_color = (
        ACCENT_BLUE if self.target_field == "from" else (0.24, 0.30, 0.40, 1)
    )
    self.btn_from_mode._on_state()
    self.btn_to_mode._bg_color = (
        ACCENT_AMBER if self.target_field == "to" else (0.24, 0.30, 0.40, 1)
    )
    self.btn_to_mode._on_state()

  def set_preset(self, days):
    now = datetime.now()
    self.to_date = now.strftime("%Y-%m-%d")
    self.from_date = (now - timedelta(days=days - 1)).strftime("%Y-%m-%d")
    self.txt_from.text = self.from_date
    self.txt_to.text = self.to_date
    self.current = now
    self._render_calendar()
    self.refresh()

  def set_month_preset(self):
    now = datetime.now()
    self.from_date = now.replace(day=1).strftime("%Y-%m-%d")
    self.to_date = now.strftime("%Y-%m-%d")
    self.txt_from.text = self.from_date
    self.txt_to.text = self.to_date
    self.current = now
    self._render_calendar()
    self.refresh()

  def apply_typed_range(self):
    try:
      f_dt = datetime.strptime(self.txt_from.text.strip(), "%Y-%m-%d")
      t_dt = datetime.strptime(self.txt_to.text.strip(), "%Y-%m-%d")
    except ValueError:
      show_alert("Ghalat Date", "Dono dates YYYY-MM-DD mein likhein.", ACCENT_RED)
      return
    if f_dt > t_dt:
      f_dt, t_dt = t_dt, f_dt
    self.from_date = f_dt.strftime("%Y-%m-%d")
    self.to_date = t_dt.strftime("%Y-%m-%d")
    self.txt_from.text = self.from_date
    self.txt_to.text = self.to_date
    self.current = t_dt
    self._render_calendar()
    self.refresh()

  def _safe(self, y, m, d=1):
    return datetime(y, m, min(d, calendar.monthrange(y, m)[1]))

  def _shift_y(self, d):
    self.current = self._safe(
        self.current.year + d, self.current.month, self.current.day
    )
    self._render_calendar()

  def _shift_m(self, d):
    y, m = self.current.year, self.current.month + d
    while m < 1:
      m += 12
      y -= 1
    while m > 12:
      m -= 12
      y += 1
    self.current = self._safe(y, m, 1)
    self._render_calendar()

  def _pick_day(self, ds):
    if self.target_field == "from":
      self.from_date = ds
      self.txt_from.text = ds
      if self.from_date > self.to_date:
        self.to_date = ds
        self.txt_to.text = ds
      self.set_target("to")
    else:
      self.to_date = ds
      self.txt_to.text = ds
      if self.to_date < self.from_date:
        self.from_date, self.to_date = self.to_date, self.from_date
        self.txt_from.text = self.from_date
        self.txt_to.text = self.to_date
      self.set_target("from")
    self._render_calendar()
    self.refresh()

  def _render_calendar(self):
    self.grid.clear_widgets()
    self.lbl_ym.text = self.current.strftime("%B %Y")
    for week in calendar.monthcalendar(self.current.year, self.current.month):
      for day in week:
        if day == 0:
          self.grid.add_widget(Label(text=""))
        else:
          ds = f"{self.current.year:04d}-{self.current.month:02d}-{day:02d}"
          if ds == self.from_date:
            bg = ACCENT_BLUE
          elif ds == self.to_date:
            bg = ACCENT_AMBER
          elif self.from_date <= ds <= self.to_date:
            bg = (0.24, 0.18, 0.45, 1)
          else:
            bg = (0.18, 0.24, 0.34, 1)
          self.grid.add_widget(
              ProButton(
                  text=str(day),
                  bg_color=bg,
                  font_size_sp=12,
                  on_release=lambda _b, s=ds: self._pick_day(s),
              )
          )

  def refresh(self):
    self.list_box.clear_widgets()
    f_str = self.txt_from.text.strip() or self.from_date
    t_str = self.txt_to.text.strip() or self.to_date
    rows = [
        r for r in self.app_ref.read_rows() if f_str <= r["Date"] <= t_str
    ]
    ts = sum(r["Total_Sale"] for r in rows)
    te = sum(r["Total_Expense"] for r in rows)
    tp = ts - te
    self.lbl_summary.text = (
        f"{len(rows)} din  |  Sale: {ts:,.0f}  |  Exp: {te:,.0f}  |  Profit:"
        f" {tp:,.0f}"
    )
    for r in rows:
      card = ClickableCard(
          orientation="vertical",
          size_hint_y=None,
          height=dp(58 if r["Expense_Note"] else 44),
          padding=[dp(10), dp(5)],
          border_color=BORDER_SUBTLE,
          on_release=lambda _b, row=r: require_pin(
              "Edit", lambda: self.app_ref.open_row_in_entry(row), ACCENT_AMBER
          ),
      )
      line = BoxLayout()
      line.add_widget(
          Label(text=r["Date"], bold=True, color=TEXT_MAIN, font_size="12sp")
      )
      line.add_widget(
          Label(
              text=f"S:{r['Total_Sale']:,.0f}",
              color=(0.38, 0.78, 0.98, 1),
              font_size="12sp",
          )
      )
      line.add_widget(
          Label(
              text=f"E:{r['Total_Expense']:,.0f}",
              color=(0.97, 0.44, 0.44, 1),
              font_size="12sp",
          )
      )
      line.add_widget(
          Label(
              text=f"P:{r['Net_Profit']:,.0f}",
              bold=True,
              color=(0.29, 0.87, 0.50, 1),
              font_size="12sp",
          )
      )
      card.add_widget(line)
      if r["Expense_Note"]:
        card.add_widget(
            Label(
                text=r["Expense_Note"],
                color=TEXT_MUTED,
                font_size="10sp",
                shorten=True,
            )
        )
      self.list_box.add_widget(card)


class DateLookupScreen(BaseScreen):

  def __init__(self, app_ref, **kwargs):
    super().__init__(**kwargs)
    self.app_ref = app_ref
    self.current = datetime.now()
    self.selected_date = datetime.now().strftime("%Y-%m-%d")
    self._current_row = None

    self.root_box.add_widget(
        make_top_bar("CALENDAR HISAAB", on_back=lambda: self.app_ref.go("home"))
    )

    search_row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(6))
    self.txt_lookup_date = ProInput(
        text=self.selected_date,
        hint_text="YYYY-MM-DD",
        size_hint_x=0.50,
    )
    search_row.add_widget(self.txt_lookup_date)
    search_row.add_widget(
        ProButton(
            text="Dekhein",
            bg_color=ACCENT_BLUE,
            size_hint_x=0.28,
            font_size_sp=13,
            on_release=lambda *_: self.lookup_typed_date(),
        )
    )
    search_row.add_widget(
        ProButton(
            text="Aaj",
            bg_color=(0.16, 0.27, 0.36, 1),
            size_hint_x=0.22,
            font_size_sp=13,
            on_release=lambda *_: self.select_date(
                datetime.now().strftime("%Y-%m-%d")
            ),
        )
    )
    self.root_box.add_widget(search_row)

    cal_card = CardBox(
        orientation="vertical",
        padding=dp(8),
        spacing=dp(6),
        border_color=BORDER_SUBTLE,
        size_hint_y=0.52,
    )
    nav = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(4))
    nav.add_widget(
        ProButton(
            text="<<", font_size_sp=12, on_release=lambda *_: self._shift_y(-1)
        )
    )
    nav.add_widget(
        ProButton(
            text="<", font_size_sp=12, on_release=lambda *_: self._shift_m(-1)
        )
    )
    self.lbl_ym = Label(text="", bold=True, color=TEXT_MAIN, font_size="14sp")
    nav.add_widget(self.lbl_ym)
    nav.add_widget(
        ProButton(
            text=">", font_size_sp=12, on_release=lambda *_: self._shift_m(1)
        )
    )
    nav.add_widget(
        ProButton(
            text=">>", font_size_sp=12, on_release=lambda *_: self._shift_y(1)
        )
    )
    cal_card.add_widget(nav)

    days_hdr = GridLayout(cols=7, size_hint_y=None, height=dp(24), spacing=dp(3))
    for dname in ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]:
      days_hdr.add_widget(
          Label(text=dname, bold=True, color=TEXT_MUTED, font_size="11sp")
      )
    cal_card.add_widget(days_hdr)

    self.grid = GridLayout(cols=7, spacing=dp(4))
    cal_card.add_widget(self.grid)
    self.root_box.add_widget(cal_card)

    detail_card = CardBox(
        orientation="vertical",
        padding=dp(12),
        spacing=dp(8),
        border_color=ACCENT_PURPLE,
    )
    self.lbl_day_title = Label(
        text=f"Date: {self.selected_date}",
        bold=True,
        color=TEXT_MAIN,
        font_size="15sp",
        size_hint_y=None,
        height=dp(24),
    )
    detail_card.add_widget(self.lbl_day_title)

    stats = BoxLayout(size_hint_y=None, height=dp(58), spacing=dp(6))
    self.lbl_d_sale = self._stat_box(stats, "SALE", "0", ACCENT_BLUE)
    self.lbl_d_exp = self._stat_box(stats, "KHARCHA", "0", ACCENT_RED)
    self.lbl_d_profit = self._stat_box(stats, "PROFIT", "0", ACCENT_GREEN)
    detail_card.add_widget(stats)

    self.lbl_d_note = Label(
        text="Note: -",
        color=TEXT_MUTED,
        font_size="12sp",
        size_hint_y=None,
        height=dp(24),
        shorten=True,
    )
    detail_card.add_widget(self.lbl_d_note)

    act = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
    self.btn_edit = ProButton(
        text="Edit / Entry",
        bg_color=ACCENT_AMBER,
        font_size_sp=13,
        on_release=lambda *_: require_pin(
            "Edit", self._edit_selected_date, ACCENT_AMBER
        ),
    )
    self.btn_del = ProButton(
        text="Delete",
        bg_color=ACCENT_RED,
        font_size_sp=13,
        disabled=True,
        on_release=lambda *_: require_pin(
            "Delete", self._delete_selected_date, ACCENT_RED
        ),
    )
    act.add_widget(self.btn_edit)
    act.add_widget(self.btn_del)
    detail_card.add_widget(act)

    self.root_box.add_widget(detail_card)
    self._render_calendar()
    self.refresh()

  def _stat_box(self, parent, title, val, accent):
    box = CardBox(
        orientation="vertical", padding=[dp(6), dp(4)], border_color=accent
    )
    box.add_widget(Label(text=title, color=TEXT_MUTED, font_size="9sp"))
    lbl = Label(text=val, bold=True, color=TEXT_MAIN, font_size="14sp")
    box.add_widget(lbl)
    parent.add_widget(box)
    return lbl

  def _safe(self, y, m, d=1):
    return datetime(y, m, min(d, calendar.monthrange(y, m)[1]))

  def _shift_y(self, d):
    self.current = self._safe(
        self.current.year + d, self.current.month, self.current.day
    )
    self._render_calendar()

  def _shift_m(self, d):
    y, m = self.current.year, self.current.month + d
    while m < 1:
      m += 12
      y -= 1
    while m > 12:
      m -= 12
      y += 1
    self.current = self._safe(y, m, 1)
    self._render_calendar()

  def lookup_typed_date(self):
    raw = self.txt_lookup_date.text.strip()
    try:
      dt = datetime.strptime(raw, "%Y-%m-%d")
    except ValueError:
      show_alert(
          "Ghalat Date",
          "Date YYYY-MM-DD mein likhein (e.g. 2026-12-22).",
          ACCENT_RED,
      )
      return
    self.current = dt
    self.select_date(dt.strftime("%Y-%m-%d"))

  def select_date(self, ds):
    self.selected_date = ds
    self.txt_lookup_date.text = ds
    self._render_calendar()
    self.refresh()

  def _render_calendar(self):
    self.grid.clear_widgets()
    self.lbl_ym.text = self.current.strftime("%B %Y")
    rows_by_date = {r["Date"]: r for r in self.app_ref.read_rows()}
    for week in calendar.monthcalendar(self.current.year, self.current.month):
      for day in week:
        if day == 0:
          self.grid.add_widget(Label(text=""))
        else:
          ds = f"{self.current.year:04d}-{self.current.month:02d}-{day:02d}"
          has_data = ds in rows_by_date
          if ds == self.selected_date:
            bg = ACCENT_PURPLE
          elif has_data:
            bg = (0.12, 0.36, 0.25, 1)
          else:
            bg = (0.18, 0.24, 0.34, 1)
          self.grid.add_widget(
              ProButton(
                  text=str(day),
                  bg_color=bg,
                  font_size_sp=13,
                  on_release=lambda _b, s=ds: self.select_date(s),
              )
          )

  def _edit_selected_date(self):
    if self._current_row:
      self.app_ref.open_row_in_entry(self._current_row)
    else:
      self.app_ref.entry_screen.selected_date_key = None
      self.app_ref.entry_screen.txt_date.text = self.selected_date
      self.app_ref.entry_screen.txt_sale.text = ""
      self.app_ref.entry_screen.txt_exp.text = ""
      self.app_ref.entry_screen.txt_note.text = ""
      self.app_ref.entry_screen.btn_update.disabled = True
      self.app_ref.entry_screen.btn_delete.disabled = True
      self.app_ref.go("entry")

  def _delete_selected_date(self):
    ds = self.selected_date
    rows = [r for r in self.app_ref.read_rows() if r["Date"] != ds]
    self.app_ref.write_rows(rows)
    self.app_ref.refresh_all()
    show_alert("Deleted", f"{ds} ka record delete ho gaya.", ACCENT_RED)

  def refresh(self):
    rows_by_date = {r["Date"]: r for r in self.app_ref.read_rows()}
    row = rows_by_date.get(self.selected_date)
    self._current_row = row
    self.lbl_day_title.text = f"Date: {self.selected_date}"
    if row:
      s = row["Total_Sale"]
      e = row["Total_Expense"]
      p = row["Net_Profit"]
      self.lbl_d_sale.text = f"{s:,.0f}"
      self.lbl_d_exp.text = f"{e:,.0f}"
      self.lbl_d_profit.text = f"{p:,.0f}"
      self.lbl_d_profit.color = (
          (0.29, 0.87, 0.50, 1) if p >= 0 else (0.97, 0.44, 0.44, 1)
      )
      self.lbl_d_note.text = f"Note: {row['Expense_Note'] or '-'}"
      self.btn_del.disabled = False
    else:
      self.lbl_d_sale.text = "0"
      self.lbl_d_exp.text = "0"
      self.lbl_d_profit.text = "0"
      self.lbl_d_profit.color = TEXT_MAIN
      self.lbl_d_note.text = "Note: Is date ka koi record nahi mila"
      self.btn_del.disabled = True


class EntryScreen(BaseScreen):

  def __init__(self, app_ref, **kwargs):
    super().__init__(**kwargs)
    self.app_ref = app_ref
    self.root_box.add_widget(
        make_top_bar("ENTRY / BACKDATE", on_back=lambda: self.app_ref.go("home"))
    )

    card = CardBox(
        orientation="vertical",
        padding=dp(14),
        spacing=dp(10),
        border_color=BORDER_SUBTLE,
    )

    date_row = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(8))
    self.txt_date = ProInput(
        text=datetime.now().strftime("%Y-%m-%d"),
        hint_text="YYYY-MM-DD",
        size_hint_x=0.56,
    )
    date_row.add_widget(self.txt_date)
    date_row.add_widget(
        ProButton(
            text="Calendar",
            bg_color=ACCENT_PURPLE,
            size_hint_x=0.44,
            on_release=lambda *_: self.app_ref.go("calendar"),
        )
    )
    card.add_widget(date_row)

    q_row = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(6))
    for label, delta in [
        ("Aaj", 0),
        ("-1d", -1),
        ("-2d", -2),
        ("-3d", -3),
        ("-7d", -7),
    ]:
      q_row.add_widget(
          ProButton(
              text=label,
              bg_color=(0.16, 0.27, 0.36, 1),
              font_size_sp=12,
              on_release=lambda _b, d=delta: self.shift_date(d),
          )
      )
    card.add_widget(q_row)

    self.txt_sale = ProInput(
        hint_text="Total Sale (PKR)", size_hint_y=None, height=dp(50)
    )
    self.txt_exp = ProInput(
        hint_text="Total Kharcha (PKR)", size_hint_y=None, height=dp(50)
    )
    self.txt_note = ProInput(
        hint_text="Kharcha detail (e.g. Cheese, Chicken, Gas)",
        size_hint_y=None,
        height=dp(50),
    )
    card.add_widget(self.txt_sale)
    card.add_widget(self.txt_exp)
    card.add_widget(self.txt_note)

    card.add_widget(
        ProButton(
            text="Save Hisaab",
            bg_color=ACCENT_GREEN,
            font_size_sp=16,
            size_hint_y=None,
            height=dp(54),
            on_release=lambda *_: self.save_record(),
        )
    )

    act_row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
    self.btn_update = ProButton(
        text="Update Selected",
        bg_color=ACCENT_AMBER,
        disabled=True,
        on_release=lambda *_: require_pin(
            "Edit / Update", self.update_selected, ACCENT_AMBER
        ),
    )
    self.btn_delete = ProButton(
        text="Delete",
        bg_color=ACCENT_RED,
        disabled=True,
        on_release=lambda *_: require_pin(
            "Delete", self.delete_selected, ACCENT_RED
        ),
    )
    act_row.add_widget(self.btn_update)
    act_row.add_widget(self.btn_delete)
    card.add_widget(act_row)

    card.add_widget(BoxLayout())
    self.root_box.add_widget(card)

  def shift_date(self, delta):
    if delta == 0:
      dt = datetime.now()
    else:
      try:
        dt = datetime.strptime(self.txt_date.text.strip(), "%Y-%m-%d") + timedelta(
            days=delta
        )
      except ValueError:
        dt = datetime.now()
    self.txt_date.text = dt.strftime("%Y-%m-%d")

  def load_for_edit(self, row):
    self.app_ref.selected_date_key = row["Date"]
    self.txt_date.text = row["Date"]
    self.txt_sale.text = f"{row['Total_Sale']:.0f}"
    self.txt_exp.text = f"{row['Total_Expense']:.0f}"
    self.txt_note.text = row["Expense_Note"]
    self.btn_update.disabled = False
    self.btn_delete.disabled = False

  def _validate(self):
    try:
      dt = datetime.strptime(self.txt_date.text.strip(), "%Y-%m-%d")
    except ValueError:
      show_alert("Ghalat Date", "YYYY-MM-DD use karein.", ACCENT_RED)
      return None
    try:
      sale = float(self.txt_sale.text.strip() or "0")
      exp = float(self.txt_exp.text.strip() or "0")
    except ValueError:
      show_alert(
          "Ghalat Amount", "Sale/Kharcha numbers mein likhein.", ACCENT_RED
      )
      return None
    return dt.strftime("%Y-%m-%d"), sale, exp, self.txt_note.text.strip()

  def save_record(self):
    parsed = self._validate()
    if not parsed:
      return
    ds, sale, exp, note = parsed
    rows = self.app_ref.read_rows()
    existing = next((r for r in rows if r["Date"] == ds), None)
    if existing:
      existing["Total_Sale"] += sale
      existing["Total_Expense"] += exp
      if note:
        existing["Expense_Note"] = (
            f"{existing['Expense_Note']} | {note}"
            if existing["Expense_Note"]
            else note
        )
      existing["Net_Profit"] = existing["Total_Sale"] - existing["Total_Expense"]
      profit = existing["Net_Profit"]
    else:
      profit = sale - exp
      rows.append({
          "Date": ds,
          "Total_Sale": sale,
          "Total_Expense": exp,
          "Net_Profit": profit,
          "Expense_Note": note,
      })
    self.app_ref.write_rows(rows)
    self.txt_sale.text = ""
    self.txt_exp.text = ""
    self.txt_note.text = ""
    self.app_ref.refresh_all()
    show_alert("Saved", f"{ds} saved.\nProfit: {profit:,.0f} PKR", ACCENT_GREEN)

  def update_selected(self):
    key = self.app_ref.selected_date_key
    if not key:
      return
    parsed = self._validate()
    if not parsed:
      return
    ds, sale, exp, note = parsed
    rows = self.app_ref.read_rows()
    for r in rows:
      if r["Date"] == key:
        r["Date"] = ds
        r["Total_Sale"] = sale
        r["Total_Expense"] = exp
        r["Net_Profit"] = sale - exp
        r["Expense_Note"] = note
        break
    self.app_ref.write_rows(rows)
    self.app_ref.selected_date_key = None
    self.btn_update.disabled = True
    self.btn_delete.disabled = True
    self.app_ref.refresh_all()
    show_alert("Updated", f"{ds} update ho gaya.", ACCENT_AMBER)

  def delete_selected(self):
    key = self.app_ref.selected_date_key
    if not key:
      return
    rows = [r for r in self.app_ref.read_rows() if r["Date"] != key]
    self.app_ref.write_rows(rows)
    self.app_ref.selected_date_key = None
    self.btn_update.disabled = True
    self.btn_delete.disabled = True
    self.app_ref.refresh_all()
    show_alert("Deleted", f"{key} delete ho gaya.", ACCENT_RED)


class ReportsScreen(BaseScreen):

  def __init__(self, app_ref, **kwargs):
    super().__init__(**kwargs)
    self.app_ref = app_ref
    self.mode = "all"
    self.root_box.add_widget(
        make_top_bar("REPORTS", on_back=lambda: self.app_ref.go("home"))
    )

    grid = GridLayout(cols=4, size_hint_y=None, height=dp(46), spacing=dp(6))
    for m, t in [
        ("daily", "Daily"),
        ("weekly", "Weekly"),
        ("monthly", "Monthly"),
        ("all", "All"),
    ]:
      grid.add_widget(
          ProButton(
              text=t,
              bg_color=ACCENT_BLUE if m != "all" else ACCENT_PURPLE,
              font_size_sp=12,
              on_release=lambda _b, mode=m: self.load_mode(mode),
          )
      )
    self.root_box.add_widget(grid)

    self.lbl_summary = Label(
        text="",
        bold=True,
        color=TEXT_MAIN,
        font_size="13sp",
        size_hint_y=None,
        height=dp(36),
    )
    self.root_box.add_widget(self.lbl_summary)

    scroll = ScrollView(do_scroll_x=False)
    self.list_box = BoxLayout(
        orientation="vertical", size_hint_y=None, spacing=dp(8)
    )
    self.list_box.bind(minimum_height=self.list_box.setter("height"))
    scroll.add_widget(self.list_box)
    self.root_box.add_widget(scroll)

  def load_mode(self, mode):
    self.mode = mode
    self.refresh()

  def refresh(self):
    self.list_box.clear_widgets()
    try:
      ref = datetime.strptime(
          self.app_ref.entry_screen.txt_date.text.strip(), "%Y-%m-%d"
      )
    except ValueError:
      ref = datetime.now()

    rows = self.app_ref.read_rows()
    ts = te = tp = 0.0
    for r in rows:
      rd = datetime.strptime(r["Date"], "%Y-%m-%d")
      if self.mode == "daily":
        ok = rd.date() == ref.date()
      elif self.mode == "weekly":
        ok = (ref - timedelta(days=6)).date() <= rd.date() <= ref.date()
      elif self.mode == "monthly":
        ok = rd.year == ref.year and rd.month == ref.month
      else:
        ok = True
      if not ok:
        continue

      ts += r["Total_Sale"]
      te += r["Total_Expense"]
      tp += r["Net_Profit"]

      card = ClickableCard(
          orientation="vertical",
          size_hint_y=None,
          height=dp(62 if r["Expense_Note"] else 48),
          padding=[dp(10), dp(6)],
          border_color=BORDER_SUBTLE,
          on_release=lambda _b, row=r: require_pin(
              "Edit", lambda: self.app_ref.open_row_in_entry(row), ACCENT_AMBER
          ),
      )
      line = BoxLayout()
      line.add_widget(
          Label(text=r["Date"], bold=True, color=TEXT_MAIN, font_size="12sp")
      )
      line.add_widget(
          Label(
              text=f"S:{r['Total_Sale']:,.0f}",
              color=(0.38, 0.78, 0.98, 1),
              font_size="12sp",
          )
      )
      line.add_widget(
          Label(
              text=f"E:{r['Total_Expense']:,.0f}",
              color=(0.97, 0.44, 0.44, 1),
              font_size="12sp",
          )
      )
      line.add_widget(
          Label(
              text=f"P:{r['Net_Profit']:,.0f}",
              bold=True,
              color=(0.29, 0.87, 0.50, 1),
              font_size="12sp",
          )
      )
      card.add_widget(line)
      if r["Expense_Note"]:
        card.add_widget(
            Label(
                text=r["Expense_Note"],
                color=TEXT_MUTED,
                font_size="10sp",
                shorten=True,
            )
        )
      self.list_box.add_widget(card)

    self.lbl_summary.text = (
        f"{self.mode.upper()}  |  Sale: {ts:,.0f}  |  Exp: {te:,.0f}  |  Profit:"
        f" {tp:,.0f}"
    )


class CalendarScreen(BaseScreen):

  def __init__(self, app_ref, **kwargs):
    super().__init__(**kwargs)
    self.app_ref = app_ref
    self.current = datetime.now()
    self.root_box.add_widget(
        make_top_bar("CALENDAR", on_back=lambda: self.app_ref.go("entry"))
    )

    nav = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(6))
    nav.add_widget(ProButton(text="<<", on_release=lambda *_: self._shift_y(-1)))
    nav.add_widget(ProButton(text="<", on_release=lambda *_: self._shift_m(-1)))
    self.lbl_ym = Label(text="", bold=True, color=TEXT_MAIN, font_size="16sp")
    nav.add_widget(self.lbl_ym)
    nav.add_widget(ProButton(text=">", on_release=lambda *_: self._shift_m(1)))
    nav.add_widget(ProButton(text=">>", on_release=lambda *_: self._shift_y(1)))
    self.root_box.add_widget(nav)

    self.grid = GridLayout(cols=7, spacing=dp(6))
    self.root_box.add_widget(self.grid)
    self._render()

  def _safe(self, y, m, d=1):
    return datetime(y, m, min(d, calendar.monthrange(y, m)[1]))

  def _shift_y(self, d):
    self.current = self._safe(
        self.current.year + d, self.current.month, self.current.day
    )
    self._render()

  def _shift_m(self, d):
    y, m = self.current.year, self.current.month + d
    while m < 1:
      m += 12
      y -= 1
    while m > 12:
      m -= 12
      y += 1
    self.current = self._safe(y, m, 1)
    self._render()

  def _render(self):
    self.grid.clear_widgets()
    self.lbl_ym.text = self.current.strftime("%B %Y")
    for week in calendar.monthcalendar(self.current.year, self.current.month):
      for day in week:
        if day == 0:
          self.grid.add_widget(Label(text=""))
        else:
          ds = f"{self.current.year:04d}-{self.current.month:02d}-{day:02d}"
          self.grid.add_widget(
              ProButton(
                  text=str(day),
                  bg_color=(0.18, 0.24, 0.34, 1),
                  on_release=lambda _b, s=ds: self._pick(s),
              )
          )

  def _pick(self, ds):
    self.app_ref.entry_screen.txt_date.text = ds
    self.app_ref.go("entry")


class ProfitTrackerApp(App):

  def build(self):
    init_file()
    self.drive_cfg = load_drive_config()
    self.selected_date_key = None
    self.sync_in_progress = False
    self.sm = ScreenManager(transition=SlideTransition(duration=0.15))

    self.home_screen = HomeScreen(self, name="home")
    self.drive_screen = DriveSyncScreen(self, name="drive_sync")
    self.range_screen = RangeCalendarScreen(self, name="range_cal")
    self.lookup_screen = DateLookupScreen(self, name="lookup")
    self.entry_screen = EntryScreen(self, name="entry")
    self.reports_screen = ReportsScreen(self, name="reports")
    self.calendar_screen = CalendarScreen(self, name="calendar")

    self.sm.add_widget(self.home_screen)
    self.sm.add_widget(self.drive_screen)
    self.sm.add_widget(self.range_screen)
    self.sm.add_widget(self.lookup_screen)
    self.sm.add_widget(self.entry_screen)
    self.sm.add_widget(self.reports_screen)
    self.sm.add_widget(self.calendar_screen)

    self.refresh_all()
    if self.drive_cfg.get("auto_sync", True):
      Clock.schedule_once(lambda *_: self.trigger_sync(manual=False), 1.0)
    return self.sm

  def go(self, screen_name):
    self.sm.current = screen_name
    self.refresh_all()

  def open_range(self):
    self.range_screen._render_calendar()
    self.go("range_cal")

  def open_lookup(self):
    self.lookup_screen._render_calendar()
    self.go("lookup")

  def open_row_in_entry(self, row):
    self.entry_screen.load_for_edit(row)
    self.go("entry")

  def read_rows(self):
    rows = []
    with open(FILE_NAME, mode="r", encoding="utf-8") as f:
      for r in csv.DictReader(f):
        try:
          datetime.strptime(r["Date"].strip(), "%Y-%m-%d")
          s = float(r["Total_Sale"])
          e = float(r["Total_Expense"])
          rows.append({
              "Date": r["Date"].strip(),
              "Total_Sale": s,
              "Total_Expense": e,
              "Net_Profit": s - e,
              "Expense_Note": (r.get("Expense_Note") or "").strip(),
          })
        except Exception:
          continue
    return rows

  def write_rows(self, rows):
    rows.sort(key=lambda x: x["Date"], reverse=True)
    with open(FILE_NAME, mode="w", newline="", encoding="utf-8") as f:
      writer = csv.writer(f)
      writer.writerow([
          "Date",
          "Total_Sale",
          "Total_Expense",
          "Net_Profit",
          "Expense_Note",
      ])
      for r in rows:
        writer.writerow([
            r["Date"],
            f"{r['Total_Sale']:.2f}",
            f"{r['Total_Expense']:.2f}",
            f"{r['Net_Profit']:.2f}",
            r["Expense_Note"],
        ])
    self.drive_cfg["pending_sync"] = True
    save_drive_config(self.drive_cfg)
    if self.drive_cfg.get("auto_sync", True):
      self.trigger_sync(manual=False)

  def trigger_sync(self, manual=False):
    url = (self.drive_cfg.get("webhook_url") or "").strip()
    if not url:
      self.drive_cfg["last_status"] = "No URL"
      save_drive_config(self.drive_cfg)
      self.refresh_all()
      if manual:
        show_alert(
            "URL Missing",
            "Pehle Google Drive Sync mein Apps Script URL save karein.",
            ACCENT_AMBER,
        )
      return
    if self.sync_in_progress:
      return
    self.sync_in_progress = True
    self.drive_cfg["last_status"] = "Syncing..."
    save_drive_config(self.drive_cfg)
    self.refresh_all()

    payload = json.dumps({
        "account_email": self.drive_cfg.get("account_email", ""),
        "synced_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "rows": self.read_rows(),
    }).encode("utf-8")

    def _worker():
      ok = False
      msg = "Offline / Failed"
      try:
        req = urllib.request.Request(
            url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=12) as resp:
          code = resp.getcode()
          ok = 200 <= code < 300
          msg = "Synced" if ok else f"HTTP {code}"
      except (urllib.error.URLError, TimeoutError, Exception) as exc:
        msg = f"Offline ({type(exc).__name__})"

      def _done(*_):
        self.sync_in_progress = False
        self.drive_cfg["last_status"] = msg
        if ok:
          self.drive_cfg["pending_sync"] = False
          self.drive_cfg["last_sync"] = datetime.now().strftime(
              "%Y-%m-%d %H:%M:%S"
          )
        save_drive_config(self.drive_cfg)
        self.refresh_all()
        if manual:
          show_alert(
              "Drive Sync",
              f"Status: {msg}",
              ACCENT_GREEN if ok else ACCENT_AMBER,
          )

      Clock.schedule_once(_done, 0)

    threading.Thread(target=_worker, daemon=True).start()

  def refresh_all(self):
    self.home_screen.refresh()
    self.drive_screen.refresh()
    self.range_screen.refresh()
    self.reports_screen.refresh()
    self.lookup_screen.refresh()


if __name__ == "__main__":
  ProfitTrackerApp().run()
