import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import json
import os
from pathlib import Path
import sys
import shutil
import uuid
import colorsys
from datetime import datetime

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from helper.SP_footer_picture import add_footer
from helper.SP_window_utils import center_window


# --- Configuration ---
OLD_DOCUMENTS_DIR = os.path.join(os.path.expanduser("~"), "Documents", "Series Tracker")
OLD_DATA_FILENAME = os.path.join(OLD_DOCUMENTS_DIR, "series_tracker_data.json")

DOCUMENTS_DIR = os.path.join(os.path.expanduser("~"), "Documents", "SimplePrograms", "Series Tracker")
PROFILES_DIR = os.path.join(DOCUMENTS_DIR, "profiles")
BACKUPS_DIR = os.path.join(DOCUMENTS_DIR, "backups")
os.makedirs(PROFILES_DIR, exist_ok=True)

# Single-user data file from before profiles existed (only used for the first-start migration)
LEGACY_DATA_FILENAME = os.path.join(DOCUMENTS_DIR, "series_tracker_data.json")
PROFILES_INDEX_FILENAME = os.path.join(DOCUMENTS_DIR, "profiles.json")

WINDOW_BACKGROUND_COLOR = "#E6E6E6"

HINT_COLOR = "#1B5FA8"
DANGER_COLOR = "#C55E5E"
GO_COLOR = "#3A8B63"
SELECTION_COLOR = "#CFE3F7"

MAX_SEASONS = 57


# --- Profile options ---
EMOJI_FONT = "Segoe UI Emoji" if sys.platform == "win32" else "Arial"
MAX_PROFILE_NAME_LENGTH = 20
PROFILE_BUTTON_SIZE = 24
PROFILE_BUTTON_EMOJI_OFFSET = (0, 0)

GUEST_PROFILE = {"name": "Guest", "color": "#90A4AE", "emoji": "👤"}

PROFILE_COLORS = [
    "#E57373", "#F4A261", "#F2CC5C", "#81C784", "#4DB6AC", "#64B5F6", "#7986CB", "#BA68C8", "#F06292",
    "#A1887F", "#90A4AE", "#455A64", "#DCE775", "#4DD0E1", "#FF8A65", "#F8BBD0", "#B39DDB", "#ECEFF1",
]

PROFILE_EMOJIS = [
    "😀", "😎", "🤓", "🥳", "😺", "🐶", "🦊", "🐼",
    "🦁", "🐸", "🐙", "🦄", "👾", "🤖", "👻", "💀",
    "🎬", "🍿", "📺", "🎮", "🎧", "🚀", "🌈", "⭐",
    "🔥", "🍕", "🍔", "⚽", "🎸", "🌙", "🌸", "🐉",
    "👽", "🐱", "🐭", "🐰", "🐻", "🐨", "🐯", "🐮",
    "🐷", "🐵", "🐧", "🦉", "🦋", "🐢", "🐬", "🐘",
]


# --- Data migration ---
# One-time migration: bring existing data over from the old folder, if any.
if not os.path.exists(LEGACY_DATA_FILENAME) and os.path.exists(OLD_DATA_FILENAME):
    try:
        shutil.copy2(OLD_DATA_FILENAME, LEGACY_DATA_FILENAME)
    except OSError:
        pass


# --- Application ---
class SeriesTrackerApp:
    # --- Setup ---
    def __init__(self, root):
        self.root = root
        self.root.title("Series Tracker")
        self.root.geometry("550x400")
        self.root.minsize(550,400)
        self.series_data = []
        self.archive_data = []
        self.filtered_data = []
        self.archive_window = None
        self.archive_list_frame = None
        self.archive_search_var = None
        self.completed_labels = []
        self.rainbow_enabled = False  #Effect starts OFF by default
        self._default_label_fg = "black"
        self.profiles = []
        self.active_profile_id = None
        self.profile_window = None
        self.profile_list_frame = None
        self._closing = False
        add_footer(root, image_path="assets/footer.png")
        center_window(root)
        
        self.setup_ui()
        self._init_profiles()
        self._start_rainbow_animation()

    # --- Window helpers ---
    def _create_child_window(self, title, width, height, x_offset=60, y_offset=60):
        self.root.update_idletasks()
        x = self.root.winfo_x() + x_offset
        y = self.root.winfo_y() + y_offset
        x = max(0, min(x, self.root.winfo_screenwidth() - width))
        y = max(0, min(y, self.root.winfo_screenheight() - height - 60))

        window = tk.Toplevel(self.root)
        window.title(title)
        window.geometry(f"{width}x{height}+{x}+{y}")
        window.minsize(width, height)
       
        return window

    def _bind_mousewheel(self, canvas):
        """Let the mouse wheel scroll this canvas while the pointer is over it."""
        def on_wheel(event):
            if sys.platform == "darwin":
                canvas.yview_scroll(int(-1 * event.delta), "units")
            else:
                canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

        def on_wheel_up(event):
            canvas.yview_scroll(-1, "units")

        def on_wheel_down(event):
            canvas.yview_scroll(1, "units")

        def bind_wheel(event):
            canvas.bind_all("<MouseWheel>", on_wheel)      # Windows / macOS
            canvas.bind_all("<Button-4>", on_wheel_up)      # Linux scroll up
            canvas.bind_all("<Button-5>", on_wheel_down)    # Linux scroll down

        def unbind_wheel(event):
            canvas.unbind_all("<MouseWheel>")
            canvas.unbind_all("<Button-4>")
            canvas.unbind_all("<Button-5>")

        canvas.bind("<Enter>", bind_wheel)
        canvas.bind("<Leave>", unbind_wheel)

    def _make_scrollable_frame(self, parent, stretch=False):
        """Canvas+Scrollbar pair inside parent; returns the scrollable inner frame.
        stretch=True makes the inner frame (and so its rows) as wide as the window."""
        canvas = tk.Canvas(parent, bg=WINDOW_BACKGROUND_COLOR)
        scroll_y = tk.Scrollbar(parent, orient="vertical", command=canvas.yview)
        inner_frame = tk.Frame(canvas, bg=WINDOW_BACKGROUND_COLOR)

        inner_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        window_id = canvas.create_window((0, 0), window=inner_frame, anchor="nw")
        if stretch:
            canvas.bind("<Configure>", lambda e: canvas.itemconfigure(window_id, width=e.width))
        canvas.configure(yscrollcommand=scroll_y.set)

        canvas.pack(side="left", fill="both", expand=True)
        scroll_y.pack(side="right", fill="y")

        self._bind_mousewheel(canvas)

        return inner_frame

    # --- Main UI ---
    def setup_ui(self):
        top_frame = tk.Frame(self.root)
        top_frame.pack(fill=tk.X, padx=10, pady=5)

        toolbar = tk.Frame(top_frame)
        toolbar.pack(fill=tk.X)
        tk.Button(toolbar, text="Add Series", command=self.add_series).pack(side=tk.LEFT)
        tk.Button(toolbar, text="View Archive", command=self.view_archive).pack(side=tk.LEFT, padx=5)
        tk.Button(toolbar, text="Export", command=self.save_as).pack(side=tk.LEFT)
        tk.Button(toolbar, text="Import", command=self.load_from_file).pack(side=tk.LEFT, padx=5)

        self._toggle_bg_hex = toolbar.cget("bg")
        self.profile_button_canvas = tk.Canvas(
            toolbar, width=PROFILE_BUTTON_SIZE, height=PROFILE_BUTTON_SIZE,
            highlightthickness=0, bg=self._toggle_bg_hex, cursor="hand2"
        )
        self.profile_button_canvas.pack(side=tk.RIGHT, padx=(8, 0))
        self.profile_button_canvas.bind("<Button-1>", lambda e: self.open_profile_center())
        self._draw_profile_button()

        self.rainbow_toggle_canvas = tk.Canvas(
            toolbar, width=20, height=20, highlightthickness=0, bg=self._toggle_bg_hex, cursor="hand2"
        )
        self.rainbow_toggle_canvas.pack(side=tk.RIGHT, padx=(5, 0))
        self.rainbow_toggle_canvas.bind("<Button-1>", lambda e: self.toggle_rainbow_effect())
        self._draw_rainbow_toggle()

        tk.Label(toolbar, text="Search:").pack(side=tk.LEFT)
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", self.search_series)
        tk.Entry(toolbar, textvariable=self.search_var, width=12).pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)

        separator = ttk.Separator(top_frame, orient="horizontal")
        separator.pack(fill=tk.X, pady=(8, 0))

        self.frame = self._make_scrollable_frame(self.root)
        

    # --- Series form (add / edit) ---
    def add_series(self):
        self._open_series_form()

    def edit_series(self, index):
        self._open_series_form(self.filtered_data[index])

    def _open_series_form(self, series=None):
        editing = series is not None
        form_window = self._create_child_window("Edit Series" if editing else "Add Series", 425, 400)
        form_window.transient(self.root)
        form_window.grab_set()

        # --- Series name ---
        name_frame = tk.Frame(form_window, padx=10, pady=10)
        name_frame.pack(fill=tk.X)
        tk.Label(name_frame, text="Series Name:").pack(side=tk.LEFT)
        name_entry = tk.Entry(name_frame)
        name_entry.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)
        if editing:
            name_entry.insert(0, series["name"])
        name_entry.focus_set()

        # --- Season count ---
        season_frame = tk.Frame(form_window, padx=10, pady=10)
        season_frame.pack(fill=tk.X)
        tk.Label(season_frame, text="Number of Seasons:").pack(side=tk.LEFT)
        season_var = tk.StringVar(value=str(len(series["episodes"])) if editing else "1")
        season_spin = tk.Spinbox(season_frame, from_=1, to=MAX_SEASONS, width=5, textvariable=season_var)
        season_spin.pack(side=tk.LEFT, padx=5)
        tk.Button(season_frame, text="Set Seasons", command=lambda: build_season_fields()).pack(side=tk.LEFT, padx=5)

        ttk.Separator(form_window, orient="horizontal").pack(fill=tk.X, padx=10)

        button_frame = tk.Frame(form_window, padx=10, pady=10)
        button_frame.pack(side=tk.BOTTOM, fill=tk.X)

        # --- Scrollable area for per-season episode counts ---
        list_container = tk.Frame(form_window)
        list_container.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        episodes_frame = self._make_scrollable_frame(list_container)

        episode_entries = []
        # Values already typed (or loaded from the series) are kept when the season count changes.
        carried_values = [str(count) for count in series["episodes"]] if editing else []

        def build_season_fields():
            nonlocal carried_values
            try:
                count = int(season_var.get())
                if count <= 0 or count > MAX_SEASONS:
                    raise ValueError
            except ValueError:
                messagebox.showerror("Invalid input", f"Please enter a valid number of seasons (1-{MAX_SEASONS}).")
                return

            if episode_entries:
                carried_values = [entry.get() for entry in episode_entries]
            for widget in episodes_frame.winfo_children():
                widget.destroy()
            episode_entries.clear()

            for i in range(count):
                row = tk.Frame(episodes_frame)
                row.pack(fill=tk.X, pady=2, anchor='w')
                tk.Label(row, text=f"Season {i + 1} Episodes:", width=18, anchor='w').pack(side=tk.LEFT)
                entry = tk.Entry(row, width=8)
                entry.pack(side=tk.LEFT, padx=5)
                if i < len(carried_values):
                    entry.insert(0, carried_values[i])
                episode_entries.append(entry)

        # --- Save / Cancel ---
        def save_series():
            name = name_entry.get().strip()
            if not name:
                messagebox.showerror("Invalid input", "Please enter a series name.")
                return
            if not episode_entries:
                messagebox.showerror("Invalid input", "Please set the number of seasons first.")
                return

            episodes = []
            for i, entry in enumerate(episode_entries):
                try:
                    value = int(entry.get())
                    if value <= 0:
                        raise ValueError
                except ValueError:
                    messagebox.showerror("Invalid input", f"Please enter a valid episode count for season {i + 1}.")
                    return
                episodes.append(value)

            if editing:
                series["name"] = name
                series["episodes"] = episodes
                self._normalize_progress(series)
            else:
                new_series = {
                    "id": uuid.uuid4().hex,
                    "name": name,
                    "episodes": episodes,
                    "current_season": 0,
                    "current_episode": 0,
                }
                # Insert at the beginning to make newest at top
                self.series_data.insert(0, new_series)
            self.refresh_display()
            form_window.destroy()

        tk.Button(button_frame, text="Cancel", command=form_window.destroy).pack(side=tk.RIGHT)
        tk.Button(button_frame, text="Save Changes" if editing else "Add Series", command=save_series).pack(side=tk.RIGHT, padx=5)

        # Build the initial season fields (matches the Spinbox value)
        build_season_fields()

    # --- Series helpers ---
    def _index_by_id(self, data_list, series_id):
        for i, s in enumerate(data_list):
            if s.get("id") == series_id:
                return i
        return -1

    def _remove_by_id(self, data_list, series_id):
        index = self._index_by_id(data_list, series_id)
        if index != -1:
            return data_list.pop(index)
        return None

    def _ensure_ids(self):
        """Backfill an id for entries loaded from older data files that predate it."""
        for series in self.series_data + self.archive_data:
            series.setdefault("id", uuid.uuid4().hex)

    def _get_progress(self, series):
        total_episodes = sum(series["episodes"])
        watched = sum(series["episodes"][:series["current_season"]]) + series["current_episode"]
        return watched, total_episodes

    def _is_completed(self, series):
        watched, total_episodes = self._get_progress(series)
        return watched >= total_episodes

    def _normalize_progress(self, series):
        """Keeps the current position valid after the season/episode counts were edited."""
        episodes = series["episodes"]
        if series["current_season"] >= len(episodes):
            series["current_season"] = len(episodes)
            series["current_episode"] = 0
        elif series["current_episode"] >= episodes[series["current_season"]]:
            # The season got shorter than the progress: continue with the next season.
            series["current_season"] += 1
            series["current_episode"] = 0

    # --- Series actions ---
    def next_episode(self, index):
        series = self.filtered_data[index]
        real_index = self._index_by_id(self.series_data, series["id"])
        if real_index == -1:
            return
        if series["current_season"] < len(series["episodes"]):
            series["current_episode"] += 1
            if series["current_episode"] >= series["episodes"][series["current_season"]]:
                series["current_season"] += 1
                series["current_episode"] = 0
        # Move updated series to top
        self.series_data.pop(real_index)
        self.series_data.insert(0, series)
        self.refresh_display()

    def previous_episode(self, index):
        series = self.filtered_data[index]
        real_index = self._index_by_id(self.series_data, series["id"])
        if real_index == -1:
            return
        if series["current_episode"] > 0:
            series["current_episode"] -= 1
        elif series["current_season"] > 0:
            series["current_season"] -= 1
            series["current_episode"] = series["episodes"][series["current_season"]] - 1
        # Move updated series to top
        self.series_data.pop(real_index)
        self.series_data.insert(0, series)
        self.refresh_display()

    def delete_series(self, index):
        series = self.filtered_data[index]
        if messagebox.askyesno("Delete Series", f"Delete '{series['name']}'?"):
            self._remove_by_id(self.series_data, series["id"])
            self.refresh_display()

    def archive_series(self, index):
        series = self.filtered_data[index]
        self._remove_by_id(self.series_data, series["id"])
        self.archive_data.insert(0, series)  # newest archived on top
        self.refresh_display()
        self.refresh_archive_display()

    # --- Archive ---
    def view_archive(self):
        if self.archive_window is not None and self.archive_window.winfo_exists():
            self.archive_window.lift()
            return

        self.archive_window = self._create_child_window("Archived Series", 460, 400)

        # --- Archive search ---
        search_frame = tk.Frame(self.archive_window, padx=10, pady=8)
        search_frame.pack(side=tk.TOP, fill=tk.X)
        tk.Label(search_frame, text="Search:").pack(side=tk.LEFT)
        self.archive_search_var = tk.StringVar()
        self.archive_search_var.trace_add("write", lambda *args: self.refresh_archive_display())
        search_entry = tk.Entry(search_frame, textvariable=self.archive_search_var)
        search_entry.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)
        search_entry.focus_set()

        ttk.Separator(self.archive_window, orient="horizontal").pack(fill=tk.X, padx=10)

        # --- Archive list ---
        list_container = tk.Frame(self.archive_window)
        list_container.pack(fill=tk.BOTH, expand=True)
        self.archive_list_frame = self._make_scrollable_frame(list_container)

        self.archive_window.protocol("WM_DELETE_WINDOW", self._close_archive_window)
        self.refresh_archive_display()

    def _close_archive_window(self):
        if self.archive_window is not None and self.archive_window.winfo_exists():
            self.archive_window.destroy()
        self.archive_window = None
        self.archive_list_frame = None
        self.archive_search_var = None

    def _make_completion_box(self, parent, completed):
        size = 18
        box = tk.Canvas(parent, width=size, height=size, highlightthickness=0, bg=parent.cget("bg"))
        box.create_rectangle(1, 1, size - 2, size - 2, outline="#555555", width=2)
        if completed:
            box.create_line(4, 9, 8, 13, 14, 4, fill=GO_COLOR, width=3, capstyle=tk.ROUND, joinstyle=tk.ROUND)
        return box

    def refresh_archive_display(self):
        # No-op if the archive window isn't currently open.
        if self.archive_list_frame is None or not self.archive_list_frame.winfo_exists():
            return

        for widget in self.archive_list_frame.winfo_children():
            widget.destroy()

        search_text = self.archive_search_var.get().lower() if self.archive_search_var else ""

        for series in self.archive_data:
            if search_text not in series['name'].lower():
                continue

            container = tk.Frame(self.archive_list_frame, relief=tk.RIDGE, bd=2, padx=5, pady=5)
            container.pack(fill=tk.X, padx=5, pady=5)

            self._make_completion_box(container, self._is_completed(series)).pack(side=tk.LEFT, padx=(0, 8))
            tk.Label(container, text=series['name'], font=("Arial", 12)).pack(side=tk.LEFT)
            tk.Button(container, text="Retrieve", command=lambda s=series: self.retrieve_series(s)).pack(side=tk.RIGHT)
            tk.Button(container, text="Delete", command=lambda s=series: self.delete_archive_series(s)).pack(side=tk.RIGHT, padx=5)

    def retrieve_series(self, series):
        self._remove_by_id(self.archive_data, series["id"])
        self.series_data.append(series)
        self.refresh_display()
        self.refresh_archive_display()

    def delete_archive_series(self, series):
        if messagebox.askyesno("Delete Archive", f"Delete '{series['name']}'?"):
            self._remove_by_id(self.archive_data, series["id"])
            self.refresh_archive_display()

    # --- Main list display ---
    def refresh_display(self):
        for widget in self.frame.winfo_children():
            widget.destroy()

        self.completed_labels = []
        self.filtered_data = [s for s in self.series_data if self.search_var.get().lower() in s['name'].lower()]

        for i, series in enumerate(self.filtered_data):
            container = tk.Frame(self.frame, relief=tk.RIDGE, bd=2, padx=5, pady=5)
            container.pack(fill=tk.X, padx=5, pady=5)

            name = series['name']
            season = series['current_season'] + 1
            episode = series['current_episode'] + 1
            watched, total_episodes = self._get_progress(series)
            progress = watched / total_episodes if total_episodes > 0 else 0

            progress_text = "Completed" if watched >= total_episodes else f"S{season}E{episode}"
            title_row = tk.Frame(container)
            title_row.pack(side=tk.TOP, anchor='w')

            tk.Label(title_row, text=f"{name} - ", font=("Arial", 12, "bold")).pack(side=tk.LEFT)

            if progress_text == "Completed":
                status_holder = tk.Frame(title_row)
                status_holder.pack(side=tk.LEFT)

                status_label = tk.Label(status_holder, text=progress_text, font=("Arial", 12, "bold"))
                status_label.place(x=0, y=0)

                status_holder.update_idletasks()
                status_holder.config(
                    width=status_label.winfo_reqwidth() + 2,
                    height=status_label.winfo_reqheight() + 2,
                )

                self.completed_labels.append(status_label)
            else:
                tk.Label(title_row, text=progress_text, font=("Arial", 12, "bold")).pack(side=tk.LEFT)

            progress_bar = tk.Canvas(container, width=225, height=12, bg="#929292")
            progress_bar.pack(anchor='w', pady=5)
            progress_bar.create_rectangle(0, 0, 225 * progress, 12, fill="#3A8B63")

            button_frame = tk.Frame(container)
            button_frame.pack(anchor='w')
            tk.Button(button_frame, text="➖", command=lambda i=i: self.previous_episode(i)).pack(side=tk.LEFT, padx=5)
            tk.Button(button_frame, text="➕", command=lambda i=i: self.next_episode(i)).pack(side=tk.LEFT)
            tk.Button(button_frame, text="Delete", command=lambda i=i: self.delete_series(i)).pack(side=tk.LEFT, padx=5)
            tk.Button(button_frame, text="Archive", command=lambda i=i: self.archive_series(i)).pack(side=tk.LEFT)
            tk.Button(button_frame, text="✏", command=lambda i=i: self.edit_series(i)).pack(side=tk.LEFT, padx=5)

    def search_series(self, *args):
        self.refresh_display()

    # --- Rainbow effect ---
    def _start_rainbow_animation(self):
        self._rainbow_hue = 0.0
        self._animate_rainbow()

    def _animate_rainbow(self):
        self._rainbow_hue = (self._rainbow_hue + 0.01) % 1.0 #Speed
        # Drop references to labels that got destroyed by a refresh in the meantime.
        self.completed_labels = [lbl for lbl in self.completed_labels if lbl.winfo_exists()]

        if self.rainbow_enabled:
            for i, label in enumerate(self.completed_labels):
                hue = (self._rainbow_hue + i * 0.08) % 1.0      
                r, g, b = colorsys.hsv_to_rgb(hue, 0.60, 0.85)  #Saturation, Brightness
                label.config(fg=f'#{int(r * 255):02x}{int(g * 255):02x}{int(b * 255):02x}')

        self.root.after(50, self._animate_rainbow)

    def _make_rainbow_colors(self, n, alpha=1.0):
        """n evenly-spaced rainbow colors, faded toward the toolbar background by alpha (0-1)."""
        bg_r, bg_g, bg_b = (c / 256 for c in self.root.winfo_rgb(self._toggle_bg_hex))
        colors = []
        for i in range(n):
            r, g, b = colorsys.hsv_to_rgb(i / n, 0.75, 0.9)
            r, g, b = r * 255, g * 255, b * 255
            r = alpha * r + (1 - alpha) * bg_r
            g = alpha * g + (1 - alpha) * bg_g
            b = alpha * b + (1 - alpha) * bg_b
            colors.append(f'#{int(r):02x}{int(g):02x}{int(b):02x}')
        return colors

    def _draw_rainbow_toggle(self):
        canvas = self.rainbow_toggle_canvas
        canvas.delete("all")
        n = 12
        alpha = 1.0 if self.rainbow_enabled else 0.35  # faded = "slightly transparent" look
        colors = self._make_rainbow_colors(n, alpha=alpha)
        cx, cy, r = 10, 10, 9
        for i, color in enumerate(colors):
            canvas.create_arc(
                cx - r, cy - r, cx + r, cy + r,
                start=i * (360 / n), extent=360 / n,
                fill=color, outline=color,
            )

    def toggle_rainbow_effect(self):
        self.rainbow_enabled = not self.rainbow_enabled
        self._draw_rainbow_toggle()
        if not self.rainbow_enabled:
            # Immediately reset any currently rainbow-colored labels back to normal.
            for label in self.completed_labels:
                if label.winfo_exists():
                    label.config(fg=self._default_label_fg)

    # --- Profile storage ---
    def _profile_file(self, profile_id):
        return os.path.join(PROFILES_DIR, f"{profile_id}.json")

    def _get_profile(self, profile_id):
        for profile in self.profiles:
            if profile["id"] == profile_id:
                return profile
        return None

    def _safe_filename(self, name):
        cleaned = "".join(c for c in name if c.isalnum() or c in " -_").strip()
        return cleaned or "profile"

    def _load_profile_index(self):
        self.profiles = []
        self.active_profile_id = None
        if not os.path.exists(PROFILES_INDEX_FILENAME):
            return

        try:
            with open(PROFILES_INDEX_FILENAME, 'r') as f:
                data = json.load(f)
        except (json.JSONDecodeError, OSError) as e:
            try:
                shutil.copy2(PROFILES_INDEX_FILENAME, PROFILES_INDEX_FILENAME + ".corrupt")
            except OSError:
                pass
            messagebox.showerror(
                "Load Error",
                f"Could not read the profile list:\n{e}\n\n"
                "A new profile list will be started. The damaged file was kept as 'profiles.json.corrupt'."
            )
            return

        if not isinstance(data, dict):
            data = {}
        for profile in data.get("profiles", []):
            if isinstance(profile, dict) and profile.get("id") and profile.get("name"):
                profile.setdefault("color", GUEST_PROFILE["color"])
                profile.setdefault("emoji", GUEST_PROFILE["emoji"])
                self.profiles.append(profile)
        self.active_profile_id = data.get("active")

    def _save_profile_index(self):
        with open(PROFILES_INDEX_FILENAME, 'w') as f:
            json.dump({"active": self.active_profile_id, "profiles": self.profiles}, f, indent=4)

    def _add_profile(self, name, color, emoji):
        profile = {"id": uuid.uuid4().hex, "name": name, "color": color, "emoji": emoji}
        self.profiles.append(profile)
        self._save_profile_index()
        return profile

    def _backup_profile_file(self, profile):
        source = self._profile_file(profile["id"])
        if not os.path.exists(source):
            return True  # Nothing saved yet, nothing to back up.
        try:
            os.makedirs(BACKUPS_DIR, exist_ok=True)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            shutil.copy2(source, os.path.join(BACKUPS_DIR, f"{self._safe_filename(profile['name'])}_{timestamp}.json"))
        except OSError:
            return False
        return True

    # --- Profile startup ---
    def _init_profiles(self):
        """Loads the profile list; on the first start, existing data gets assigned to a profile."""
        self._load_profile_index()

        if not self.profiles:
            if os.path.exists(LEGACY_DATA_FILENAME):
                # Dialogs need a visible window, so ask as soon as the main loop is running.
                self.root.after(0, self._offer_profile_for_legacy_data)
                return
            self._add_profile(**GUEST_PROFILE)

        if self._get_profile(self.active_profile_id) is None:
            self.active_profile_id = self.profiles[0]["id"]
        self._activate_profile(self.active_profile_id, save_current=False)

    def _offer_profile_for_legacy_data(self):
        profile = self._open_profile_form(
            intro_text=(
                "Welcome! Profiles let several people use this app. "
                "Your existing data will be assigned to the profile you create here."
            ),
            cancel_text="Use Guest",
        )
        if self._closing:
            return
        if profile is None:
            profile = self._add_profile(**GUEST_PROFILE)

        try:
            shutil.copy2(LEGACY_DATA_FILENAME, self._profile_file(profile["id"]))
        except OSError as e:
            messagebox.showerror("Profile Error", f"Could not copy your existing data to the new profile:\n{e}")
        self._activate_profile(profile["id"], save_current=False)

    # --- Profile switching ---
    def _activate_profile(self, profile_id, save_current=True):
        if save_current and self.active_profile_id is not None:
            self.save_data()  # Persist the profile we are leaving

        self.active_profile_id = profile_id
        self._save_profile_index()

        self._close_archive_window()
        self.series_data = []
        self.archive_data = []
        self.rainbow_enabled = False
        self.search_var.set("")
        self.load_data()

        self._refresh_active_profile_display()
        self._draw_rainbow_toggle()
        self.refresh_display()

    def switch_profile(self, profile_id):
        if profile_id != self.active_profile_id:
            self._activate_profile(profile_id)

    # --- Profile avatar ---
    def _draw_avatar(self, canvas, color, emoji, size, emoji_offset=(0, 0)):
        canvas.delete("all")
        canvas.create_oval(1, 1, size - 1, size - 1, fill=color, outline=color)
        canvas.create_text(
            size / 2 + emoji_offset[0], size / 2 + emoji_offset[1],
            text=emoji, font=(EMOJI_FONT, max(8, int(size * 0.4)))
        )

    def _make_avatar(self, parent, color, emoji, size):
        canvas = tk.Canvas(parent, width=size, height=size, highlightthickness=0, bg=parent.cget("bg"))
        self._draw_avatar(canvas, color, emoji, size)
        return canvas

    def _draw_profile_button(self):
        profile = self._get_profile(self.active_profile_id) or GUEST_PROFILE
        self._draw_avatar(
            self.profile_button_canvas, profile["color"], profile["emoji"], PROFILE_BUTTON_SIZE,
            emoji_offset=PROFILE_BUTTON_EMOJI_OFFSET
        )

    def _refresh_active_profile_display(self):
        profile = self._get_profile(self.active_profile_id)
        if profile is not None:
            self.root.title(f"Series Tracker - {profile['name']}")
        self._draw_profile_button()

    # --- Profile center ---
    def open_profile_center(self):
        if self.profile_window is not None and self.profile_window.winfo_exists():
            self.profile_window.lift()
            return

        self.profile_window = self._create_child_window("Profiles", 420, 420)
        self.profile_window.transient(self.root)
        self.profile_window.grab_set()
        self.profile_window.protocol("WM_DELETE_WINDOW", self._close_profile_center)

        tk.Label(self.profile_window, text="Click a profile to switch to it.", fg=HINT_COLOR).pack(
            side=tk.TOP, anchor="w", padx=10, pady=(10, 5)
        )

        button_frame = tk.Frame(self.profile_window, padx=10, pady=10)
        button_frame.pack(side=tk.BOTTOM, fill=tk.X)
        tk.Button(button_frame, text="➕ New Profile", command=self._create_profile_from_center).pack(side=tk.LEFT)
        tk.Button(button_frame, text="Close", command=self._close_profile_center).pack(side=tk.RIGHT)

        list_container = tk.Frame(self.profile_window)
        list_container.pack(fill=tk.BOTH, expand=True)
        self.profile_list_frame = self._make_scrollable_frame(list_container, stretch=True)

        self.refresh_profile_list()

    def _close_profile_center(self):
        if self.profile_window is not None and self.profile_window.winfo_exists():
            self.profile_window.destroy()
        self.profile_window = None
        self.profile_list_frame = None

    def refresh_profile_list(self):
        if self.profile_list_frame is None or not self.profile_list_frame.winfo_exists():
            return

        for widget in self.profile_list_frame.winfo_children():
            widget.destroy()

        for profile in self.profiles:
            is_active = profile["id"] == self.active_profile_id

            row = tk.Frame(self.profile_list_frame, relief=tk.RIDGE, bd=2, padx=8, pady=6, cursor="hand2")
            row.pack(fill=tk.X, padx=5, pady=4)

            avatar = self._make_avatar(row, profile["color"], profile["emoji"], 40)
            avatar.config(cursor="hand2")
            avatar.pack(side=tk.LEFT)

            name_label = tk.Label(
                row, text=profile["name"], font=("Arial", 12, "bold" if is_active else "normal"), cursor="hand2"
            )
            name_label.pack(side=tk.LEFT, padx=10)

            tk.Button(
                row, text="Delete", fg=DANGER_COLOR, command=lambda pid=profile["id"]: self._delete_profile(pid)
            ).pack(side=tk.RIGHT)
            tk.Button(
                row, text="✏", command=lambda pid=profile["id"]: self._edit_profile(pid)
            ).pack(side=tk.RIGHT, padx=5)
            if is_active:
                tk.Label(row, text="Active", fg=GO_COLOR, font=("Arial", 10, "bold")).pack(side=tk.RIGHT, padx=8)

            for clickable in (row, avatar, name_label):
                clickable.bind("<Button-1>", lambda e, pid=profile["id"]: self._switch_from_center(pid))

    def _switch_from_center(self, profile_id):
        self._close_profile_center()
        self.switch_profile(profile_id)

    def _restore_profile_center_grab(self):
        """The form window's grab ended together with that window: restore it for the profile center."""
        if self.profile_window is not None and self.profile_window.winfo_exists():
            self.profile_window.grab_set()

    def _create_profile_from_center(self):
        profile = self._open_profile_form(parent=self.profile_window)
        if profile is None:
            self._restore_profile_center_grab()
            return
        self._close_profile_center()
        self._activate_profile(profile["id"])  # Continue straight away with the new profile

    def _edit_profile(self, profile_id):
        profile = self._get_profile(profile_id)
        if profile is None:
            return
        edited = self._open_profile_form(profile=profile, parent=self.profile_window)
        self._restore_profile_center_grab()
        if edited is None:
            return
        if edited["id"] == self.active_profile_id:
            self._refresh_active_profile_display()
        self.refresh_profile_list()

    def _delete_profile(self, profile_id):
        profile = self._get_profile(profile_id)
        if profile is None:
            return
        if not messagebox.askyesno(
            "Delete Profile", f"Delete profile '{profile['name']}' and all of its data?", parent=self.profile_window
        ):
            return

        was_active = profile_id == self.active_profile_id
        if was_active:
            self.save_data()  # So the backup contains the latest state
        if not self._backup_profile_file(profile):
            messagebox.showerror(
                "Backup Error", "The data could not be backed up, so the profile was not deleted.",
                parent=self.profile_window
            )
            return

        try:
            os.remove(self._profile_file(profile_id))
        except OSError:
            pass
        self.profiles = [p for p in self.profiles if p["id"] != profile_id]
        if not self.profiles:
            self._add_profile(**GUEST_PROFILE)  # There is always at least one profile

        if was_active:
            self._activate_profile(self.profiles[0]["id"], save_current=False)
        else:
            self._save_profile_index()
        self.refresh_profile_list()

    # --- Profile form (create / edit) ---
    def _open_profile_form(self, profile=None, intro_text=None, cancel_text="Cancel", parent=None):
        editing = profile is not None
        height = 600 if intro_text else 540
        window = self._create_child_window(
            "Edit Profile" if editing else "New Profile", 420, height, x_offset=80, y_offset=40
        )
        window.transient(parent or self.root)
        window.grab_set()

        result = {"profile": None}
        if editing:
            selected = {"color": profile["color"], "emoji": profile["emoji"]}
        else:
            selected = {"color": PROFILE_COLORS[5], "emoji": PROFILE_EMOJIS[0]}
        swatches = {}
        emoji_buttons = {}

        # --- Buttons ---
        button_frame = tk.Frame(window, padx=10, pady=10)
        button_frame.pack(side=tk.BOTTOM, fill=tk.X)

        # --- Intro text ---
        if intro_text:
            tk.Label(window, text=intro_text, fg=HINT_COLOR, wraplength=430, justify=tk.LEFT).pack(
                side=tk.TOP, anchor="w", padx=10, pady=(10, 0)
            )

        # --- Nickname ---
        name_frame = tk.Frame(window, padx=10, pady=10)
        name_frame.pack(fill=tk.X)
        tk.Label(name_frame, text="Nickname:").pack(side=tk.LEFT)
        name_entry = tk.Entry(name_frame)
        name_entry.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)
        if editing:
            name_entry.insert(0, profile["name"])
        name_entry.focus_set()

        # --- Avatar preview ---
        preview = self._make_avatar(window, selected["color"], selected["emoji"], 72)
        preview.pack(pady=(0, 10))

        def refresh_selection():
            self._draw_avatar(preview, selected["color"], selected["emoji"], 72)
            for color, swatch in swatches.items():
                swatch.config(highlightbackground="black" if color == selected["color"] else swatch.master.cget("bg"))
            for emoji, button in emoji_buttons.items():
                is_selected = emoji == selected["emoji"]
                button.config(bg=SELECTION_COLOR if is_selected else button.master.cget("bg"))

        def select_color(color):
            selected["color"] = color
            refresh_selection()

        def select_emoji(emoji):
            selected["emoji"] = emoji
            refresh_selection()

        # --- Background colors ---
        tk.Label(window, text="Background color:").pack(anchor="w", padx=10)
        color_frame = tk.Frame(window, padx=10, pady=5)
        color_frame.pack(fill=tk.X)
        for i, color in enumerate(PROFILE_COLORS):
            swatch = tk.Frame(
                color_frame, width=28, height=28, bg=color, highlightthickness=3,
                highlightbackground=color_frame.cget("bg"), cursor="hand2"
            )
            swatch.grid(row=i // 9, column=i % 9, padx=3, pady=3)
            swatch.bind("<Button-1>", lambda e, c=color: select_color(c))
            swatches[color] = swatch

        # --- Emoji ---
        tk.Label(window, text="Emoji:").pack(anchor="w", padx=10)
        emoji_frame = tk.Frame(window, padx=10, pady=5)
        emoji_frame.pack(fill=tk.X)
        for i, emoji in enumerate(PROFILE_EMOJIS):
            button = tk.Button(
                emoji_frame, text=emoji, font=(EMOJI_FONT, 14), width=2, relief=tk.FLAT, bd=1,
                command=lambda e=emoji: select_emoji(e)
            )
            button.grid(row=i // 10, column=i % 10, padx=1, pady=1)
            emoji_buttons[emoji] = button

        refresh_selection()

        # --- Save / Cancel ---
        def save():
            name = name_entry.get().strip()
            if not name:
                messagebox.showerror("Invalid input", "Please enter a nickname.", parent=window)
                return
            if len(name) > MAX_PROFILE_NAME_LENGTH:
                messagebox.showerror(
                    "Invalid input", f"The nickname can have at most {MAX_PROFILE_NAME_LENGTH} characters.", parent=window
                )
                return
            if any(p is not profile and p["name"].lower() == name.lower() for p in self.profiles):
                messagebox.showerror("Invalid input", "A profile with this nickname already exists.", parent=window)
                return

            if editing:
                profile["name"] = name
                profile["color"] = selected["color"]
                profile["emoji"] = selected["emoji"]
                self._save_profile_index()
                result["profile"] = profile
            else:
                result["profile"] = self._add_profile(name, selected["color"], selected["emoji"])
            window.destroy()

        tk.Button(button_frame, text=cancel_text, command=window.destroy).pack(side=tk.RIGHT)
        tk.Button(button_frame, text="Save Changes" if editing else "Create", command=save).pack(side=tk.RIGHT, padx=5)
        name_entry.bind("<Return>", lambda e: save())

        self.root.wait_window(window)
        return result["profile"]

    # --- Data storage ---
    def _write_to_path(self, path, include_settings=False):
        payload = {"series": self.series_data, "archive": self.archive_data}
        if include_settings:
            payload["settings"] = {"rainbow_enabled": self.rainbow_enabled}
        with open(path, 'w') as f:
            json.dump(payload, f, indent=4)

    def _load_from_path(self, path, load_settings=False):
        try:
            with open(path, 'r') as f:
                data = json.load(f)
        except (json.JSONDecodeError, OSError) as e:
            messagebox.showerror("Load Error", f"Could not load '{path}':\n{e}")
            return False

        self.series_data = data.get("series", [])
        self.archive_data = data.get("archive", [])
        self._ensure_ids()

        if load_settings:
            self.rainbow_enabled = data.get("settings", {}).get("rainbow_enabled", False)
            self._draw_rainbow_toggle()

        self.refresh_display()
        self.refresh_archive_display()
        return True

    def load_data(self):
        path = self._profile_file(self.active_profile_id)
        if os.path.exists(path):
            self._load_from_path(path, load_settings=True)

    def save_data(self):
        if self.active_profile_id is None:
            return  # First-start profile prompt still pending, nothing to save
        self._write_to_path(self._profile_file(self.active_profile_id), include_settings=True)

    def save_as(self):
        file_path = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON files", "*.json")])
        if file_path:
            self._write_to_path(file_path) 

    def load_from_file(self):
        file_path = filedialog.askopenfilename(filetypes=[("JSON files", "*.json")])
        if file_path and messagebox.askyesno("Load Data", "This will overwrite current data. Continue?"):
            self._load_from_path(file_path)

    # --- Shutdown ---
    def on_close(self):
        self._closing = True
        self.save_data()
        self.root.destroy()


# --- Entry point ---
if __name__ == '__main__':
    root = tk.Tk()
    root.withdraw()
    app = SeriesTrackerApp(root)
    root.protocol("WM_DELETE_WINDOW", app.on_close)
    root.deiconify()
    root.mainloop()