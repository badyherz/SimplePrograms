import json
import os
import re
import shutil
import string
import subprocess
import sys
import tkinter as tk
import tkinter.font as tkFont
import unicodedata
import uuid
import zipfile
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

from PIL import Image, ImageOps, ImageTk

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from helper.SP_footer_picture import add_footer
from helper.SP_window_utils import center_window


# --- Configuration ---
WINDOW_BACKGROUND_COLOR = "#E6E6E6"
GROUP_BORDER_COLOR = "#A7A7A7"
BOX_BORDER_THICKNESS = 0.5
BOX_INTERNAL_PADDING = 4
BOX_EXTERNAL_PADDING = 10
BUTTON_WIDTH = 20

HINT_COLOR = "#1B5FA8"
DANGER_COLOR = "#C55E5E"
GO_COLOR = "#3A8B63"
WARN_COLOR = "#C98A1B"

CARD_BACKGROUND_COLOR = "#F5F5F5"
PLACEHOLDER_COLOR = "#CFCFCF"
ACTIVE_NAV_COLOR = "#CFCFCF"
STAR_FILLED_COLOR = "#E0A800"
STAR_EMPTY_COLOR = "#B9B9B9"
MUTED_TEXT_COLOR = "#666666"

FONT_FAMILY = "Segoe UI"
FONT_NORMAL = (FONT_FAMILY, 9)
FONT_BOLD = (FONT_FAMILY, 9, "bold")
FONT_HINT = (FONT_FAMILY, 8)
FONT_TITLE = (FONT_FAMILY, 14, "bold")
FONT_CARD_TITLE = (FONT_FAMILY, 11, "bold")
FONT_ITALIC = (FONT_FAMILY, 10, "italic")

# --- Limits & Layout ---
MAX_IMAGES = 5
MAX_RATING = 10
SHORT_REVIEW_MAX_LENGTH = 120
QUOTE_MAX_LENGTH = 200

CARD_WIDTH = 250
CARD_GAP = 12
CARD_PHOTO_SIZE = (234, 150)
FORM_THUMB_SIZE = (84, 63)
GALLERY_VIEW_SIZE = (460, 330)
GALLERY_THUMB_SIZE = (64, 48)

FLAG_RATIO = 3 / 2              # aspect ratio (width : height) of country flags
FLAG_RATIO_TOLERANCE = 0.03
FLAG_STORE_SIZE = (120, 80)
FLAG_EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp")

IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp")
IMAGE_FILE_PATTERN = "*.png *.jpg *.jpeg *.gif *.bmp *.webp"
MAX_IMAGE_CACHE_ENTRIES = 600
RESAMPLE = getattr(Image, "Resampling", Image).LANCZOS
RESAMPLE_FAST = getattr(Image, "Resampling", Image).BILINEAR

ZOOM_MIN = 1.0
ZOOM_MAX = 6.0
ZOOM_WHEEL_FACTOR = 1.15
ZOOM_PAN_STEP = 0.15            # share of the preview moved per arrow key press
ZOOM_SOURCE_MAX_SIDE = 5000

# --- Verdicts & Rating Categories ---
VERDICTS = ("Good", "OK", "Bad")
VERDICT_COLORS = {"Good": GO_COLOR, "OK": WARN_COLOR, "Bad": DANGER_COLOR}

RATING_KEYS = [
    "public_transport", "city_climate", "nature_proximity", "hiking_friendliness",
    "fun_factor", "hospitality", "art_culture",
]

SORT_KEYS = ["date_added", "city_name", "country", "population", "average_rating", "last_visited", *RATING_KEYS]
NAME_SORT_KEYS = ("city_name", "country")   # these default to ascending order
WISHLIST_SORT_KEYS = ["newest", "oldest", "az", "za"]

# --- Storage Paths ---
DOCUMENTS_DIR = os.path.join(os.path.expanduser("~"), "Documents", "SimplePrograms", "TravelLogCompanion")
os.makedirs(DOCUMENTS_DIR, exist_ok=True)

DATA_FILE = os.path.join(DOCUMENTS_DIR, "travel_log_data.json")
CONFIG_FILE = os.path.join(DOCUMENTS_DIR, "config.json")
IMAGES_DIR = os.path.join(DOCUMENTS_DIR, "images")
FLAGS_DIR = os.path.join(DOCUMENTS_DIR, "flags")
BACKUP_DIR = os.path.join(DOCUMENTS_DIR, "backups")
for _folder in (IMAGES_DIR, FLAGS_DIR, BACKUP_DIR):
    os.makedirs(_folder, exist_ok=True)

ARCHIVE_DATA_NAME = "travel_log_data.json"
DATA_VERSION = 1


# --- Language System ---
LANGUAGE_FILE = os.path.join(DOCUMENTS_DIR, "languages.json")
DEFAULT_LANGUAGE = "English"
MAX_LANGUAGE_ISSUES_SHOWN = 12

DEFAULT_STRINGS = {
    "common.required": "*required",
    "common.back": "Back",
    "common.cancel": "Cancel",
    "common.all": "All",
    "common.all_files": "All files",
    "common.sort_by": "Sort by:",
    "common.unknown": "unknown",
    "nav.overview": "Overview",
    "nav.new_entry": "New Entry",
    "nav.profile": "Your Profile",
    "nav.settings": "Settings",
    "menu.export_with_images": "Export Data (with Images)…",
    "menu.export_without_images": "Export Data (without Images)…",
    "menu.export_images": "Export Images Only…",
    "menu.import_data": "Import Data…",
    "menu.import_images": "Import Images…",
    "menu.import_icons": "Import Flag Icons…",
    "menu.icon_requirements": "Flag Icon Requirements",
    "menu.open_flags": "Open Flag Folder",
    "menu.open_data": "Open Data Folder",
    "menu.language": "Language",
    "verdict.good": "Good",
    "verdict.ok": "OK",
    "verdict.bad": "Bad",
    "rating.public_transport": "Public Transport",
    "rating.city_climate": "Urban Climate",
    "rating.nature_proximity": "Proximity to Nature ",
    "rating.hiking_friendliness": "Hiking-Friendliness",
    "rating.fun_factor": "Fun Factor",
    "rating.hospitality": "Hospitality",
    "rating.art_culture": "Art & Culture",
    "rating_help.public_transport": "How easy it is to get to this place, and get around without a car. Consider the availability, coverage, and quality of public transport.",
    "rating_help.city_climate": "Is it easy to get around by foot or bike? How much traffic, noise, and pollution is there? How pleasant is the urban environment? How beautiful are the buildings and parks?",
    "rating_help.nature_proximity": "Are there many parks, forests, lakes, or beaches nearby? How easy is it to reach them? How well are they maintained?",
    "rating_help.hiking_friendliness": "Are there hiking trails nearby? How easy is it to find and follow them? How well are they maintained? Are there signs, maps, or apps to help you navigate? Is there public transport to get around or back to the place?",
    "rating_help.fun_factor": "How many fun activities are there? Shops, events, amusement parks, attractions and restaurants? How lively is the nightlife?",
    "rating_help.hospitality": "How friendly and welcoming are the locals? How easy is it to get help or information if needed? How are the vibes on the streets? Is the place tourist-friendly?",
    "rating_help.art_culture": "How accessible are museums, galleries and theaters? How rich is the local culture and history? How many cultural events are there? How much free cultural activities are available like infoboards, attractions, art and events?",
    "sort.date_added": "Date Added",
    "sort.city_name": "City Name",
    "sort.country": "Country",
    "sort.population": "Population",
    "sort.average_rating": "Average Rating",
    "sort.last_visited": "Last Visited",
    "section.ratings": "Ratings",
    "section.quote": "Quote",
    "overview.search": "Search:",
    "overview.ascending": "Ascending",
    "overview.descending": "Descending",
    "overview.empty": "No entries yet. Click “New Entry” to add your first place.",
    "overview.no_matches": "No entries match your search or filters.",
    "overview.showing": "Showing {shown} of {total} entries",
    "filter.toggle": "Filters",
    "filter.verdict": "Verdict:",
    "filter.country": "Country:",
    "filter.population": "Population:",
    "filter.to": "to",
    "filter.has_images": "Has images",
    "filter.reset": "Reset Filters",
    "filter.min_rating": "Min. rating:",
    "card.no_photo": "No photo",
    "detail.delete": "Delete Entry",
    "detail.edit": "Edit Entry",
    "detail.gallery": "Gallery",
    "detail.enlarge_hint": "Click the image to enlarge it.",
    "detail.review": "Review",
    "detail.no_review": "No general review written.",
    "detail.population": "Population: {value}",
    "detail.average": "Average rating: {value} / {max}",
    "detail.last_visited": "Last visited: {value}",
    "detail.added": "Added: {value}",
    "detail.delete_confirm": "Delete the entry for “{city}” including all of its images?\n\nThis cannot be undone.",
    "detail.deleted": "Deleted the entry for {city}.",
    "form.title_new": "New Entry",
    "form.title_edit": "Edit Entry – {city}",
    "form.clear": "Clear Form",
    "form.save_entry": "Save Entry",
    "form.save_changes": "Save Changes",
    "form.place": "Place",
    "form.city": "City / Place",
    "form.country": "Country",
    "form.country_code": "Country Code",
    "form.population": "Approx. Population",
    "form.unknown_code": "Unknown country code",
    "form.verdict": "Verdict",
    "form.last_visited": "Last Visited",
    "form.today": "Today",
    "form.images": "Images",
    "form.add_images": "Add Images…",
    "form.limit_title": "Limit Reached",
    "form.limit_message": "You can add up to {max} images per entry.",
    "form.select_images": "Select Images",
    "form.too_many": "Only {max} images are allowed per entry; the rest was skipped.",
    "form.invalid_images": "These files are not valid images and were skipped:",
    "form.reviews": "Reviews",
    "form.general_review": "General Review",
    "form.short_review": "Short Review",
    "form.average": "Average: {value} / {max}",
    "help.country": "Start typing a country name in English, e.g. Germany, and pick it from the list. The country code below is filled in automatically.",
    "help.country_code": "Two-letter country code (ISO 3166-1 alpha-2), e.g. DE or JP. You can also directly type it; the country name is then filled in. If no flag icon exists for the code, the code itself is shown on the cards.",
    "help.population": "Approximate number of inhabitants as a whole number, e.g. 1460000.",
    "help.ratings": "Click a star to set a rating from 0 to {max}. The small circle on the left sets it to 0.",
    "help.last_visited": "[Optional] When you were last there, as YYYY-MM-DD. A month or a year only is fine too (YYYY-MM or YYYY).",
    "help.images": "[Optional] Add up to {max} images of the place or your trip.\nThe first image is used as the cover photo on the overview card. Use the arrow buttons below an image to change the order.",
    "help.general_review": "[Optional] A longer, free-form review of the place.",
    "help.short_review": "[Optional] Shown on the overview card. Limited to {max} characters.",
    "help.quote": "[Optional] A line or quote about the place, shown on the rating card. Limited to {max} characters.",
    "help.gallery_zoom": "Mouse wheel: zoom in and out. Drag with the mouse or use the arrow keys to move a zoomed image. At 100% the arrow keys switch between images.",
    "msg.unsaved_title": "Unsaved Changes",
    "msg.unsaved_message": "You have unsaved changes. Leave this page and discard them?",
    "msg.clear_message": "Clear all fields of this form?",
    "msg.duplicate_title": "Duplicate Entry",
    "msg.duplicate_message": "There is already an entry for {city} ({country}).\n\nCreate another one anyway?",
    "error.input_title": "Input Error",
    "error.city": "Please enter a city or place name.",
    "error.country": "Please enter a valid two-letter country code (e.g. DE), or pick a country by name.",
    "error.population": "Please enter the approximate population as a whole number.",
    "error.verdict": "Please choose a verdict: Good, OK or Bad.",
    "error.last_visited": "Last Visited must look like 2024-05-17 (a month like 2024-05 or a year like 2024 also works).",
    "status.saved": "Saved the entry for {city}.",
    "status.wishlist_removed": "Removed from wishlist: {names}.",
    "profile.wishlist_button": "Wishlist   ({count} places)",
    "profile.ranking_button": "Ranking List   ({count} places)",
    "profile.top_best": "Top 3 Best Rated Places",
    "profile.top_worst": "Top 3 Worst Rated Places",
    "profile.top_empty": "Not enough rated places yet.",
    "stats.title": "Statistics",
    "stats.visited": "Visited",
    "stats.cities": "Cities",
    "stats.countries": "Countries",
    "stats.population": "Population",
    "stats.most": "Most inhabitants",
    "stats.fewest": "Fewest inhabitants",
    "stats.no_data": "No data yet",
    "stats.verdicts": "Verdicts",
    "stats.per_country": "Cities per Country",
    "stats.city_one": "{count} city",
    "stats.city_other": "{count} cities",
    "stats.best_per_category": "Best Place per Category",
    "wishlist.title": "Wishlist",
    "wishlist.box": "Places that are up for a future visit:",
    "wishlist.add": "Add",
    "wishlist.hint": "Places are removed automatically as soon as you create a rating card with the same name.",
    "wishlist.create_entry": "Create Entry…",
    "wishlist.remove": "Remove Selected",
    "wishlist.already_rated_title": "Already Rated",
    "wishlist.already_rated_message": "You already have a rating card for “{name}”.",
    "wishlist.already_listed_title": "Already Listed",
    "wishlist.already_listed_message": "“{name}” is already on your wishlist.",
    "wishlist_sort.newest": "Last Added",
    "wishlist_sort.oldest": "Oldest",
    "wishlist_sort.az": "Alphabetically (A–Z)",
    "wishlist_sort.za": "Alphabetically (Z–A)",
    "ranking.title": "Ranking List",
    "ranking.hint": "Select a place and move it up or down. Double-click opens its rating card.",
    "ranking.up": "Up",
    "ranking.down": "Down",
    "ranking.position": "Position…",
    "ranking.set_position_title": "Set Position",
    "ranking.set_position_prompt": "New position for {city} (1–{count}):",
    "gallery.previous": "Previous",
    "gallery.next": "Next",
    "gallery.save_image": "Save Image…",
    "gallery.save_image_title": "Save Image",
    "gallery.saved_title": "Image Saved",
    "gallery.saved_message": "Saved to:\n{path}",
    "gallery.fullscreen": "Fullscreen (F11)",
    "gallery.exit_fullscreen": "Exit Fullscreen (F11)",
    "gallery.no_images": "No images added.",
    "gallery.zoom": "Zoom:",
    "gallery.zoom_reset": "Reset",
    "filetype.image": "Image",
    "filetype.images": "Images",
    "filetype.archive": "Travel-Log archive",
    "filetype.image_archive": "Image archive",
    "export.data_title": "Export Data",
    "export.images_title": "Export Images",
    "export.done_title": "Export Complete",
    "export.done_with_images": "Exported {count} entries with their images and the flag icons to:\n{path}",
    "export.done_without_images": "Exported {count} entries without images and the flag icons to:\n{path}",
    "export.no_images": "There are no images to export yet.",
    "export.images_done": "Exported {count} images to:\n{path}",
    "import.data_title": "Import Data",
    "import.images_title": "Import Images",
    "import.done_title": "Import Complete",
    "import.mode_text": "How should the data be imported?\n\nMerge: new entries are added, existing entries stay untouched.\nReplace: all current entries are replaced by the imported data.",
    "import.merge": "Merge",
    "import.replace": "Replace",
    "import.entries_done": "Imported {count} entries.",
    "import.entries_skipped": "Skipped {count} that already existed.",
    "import.backup_note": "A backup of the previous data was saved in the backups folder.",
    "import.images_done": "Imported {count} images.",
    "import.images_unmatched": "Skipped {count} without a matching entry.",
    "import.images_present": "{count} were already present.",
    "icons.requirements_title": "Flag Icon Requirements",
    "icons.requirements_text": "Flag icons are shown instead of the country code on rating cards.\n\n• File name = two-letter country code (ISO 3166-1 alpha-2), e.g. DE.png or JP.png\n• Image formats: PNG, JPG or WEBP\n• Aspect ratio 3:2 (width : height), e.g. 300 × 200 px\n• Imported icons are stored as {width} × {height} px PNG files.\n\nIcon folder:\n{folder}",
    "icons.import_title": "Import Flag Icons",
    "icons.title": "Flag Icons",
    "icons.imported": "Imported {count} icon(s): {codes}",
    "icons.rejected": "Rejected:",
}

def get_placeholders(text):
    return {field for _literal, field, _spec, _conversion in string.Formatter().parse(text) if field is not None}

def placeholder_problem(reference, text):
    try:
        found = get_placeholders(text)
    except ValueError:
        return "contains a single { or } (placeholders must look like {name})"
    expected = get_placeholders(reference)
    if found == expected:
        return ""
    parts = []
    missing = sorted(expected - found)
    unknown = sorted(found - expected)
    if missing:
        parts.append("missing " + ", ".join("{" + name + "}" for name in missing))
    if unknown:
        parts.append("unknown " + ", ".join("{" + name + "}" for name in unknown))
    return "; ".join(parts)

def find_json_line(lines, name, start=0):
    pattern = re.compile(r'^\s*"' + re.escape(name) + r'"\s*:')
    for index in range(start, len(lines)):
        if pattern.match(lines[index]):
            return index + 1
    return start + 1

def language_file_signature():
    try:
        stat = os.stat(LANGUAGE_FILE)
    except OSError:
        return None
    return (stat.st_mtime_ns, stat.st_size)

class LanguageManager:
    def __init__(self):
        self.languages = {DEFAULT_LANGUAGE: dict(DEFAULT_STRINGS)}
        self.current = DEFAULT_LANGUAGE
        self.strings = self.languages[DEFAULT_LANGUAGE]
        self.signature = None

    def ensure_file(self):
        if not os.path.exists(LANGUAGE_FILE):
            try:
                write_json_atomic(LANGUAGE_FILE, {DEFAULT_LANGUAGE: DEFAULT_STRINGS})
            except OSError:
                pass

    def names(self):
        return list(self.languages)

    def set_language(self, name):
        self.current = name if name in self.languages else DEFAULT_LANGUAGE
        self.strings = self.languages[self.current]

    def load(self):
        """Read and validate the language file. Returns the problems found, each with its line number.

        Broken strings are skipped, so the English text is shown for them instead.
        """
        self.languages = {DEFAULT_LANGUAGE: dict(DEFAULT_STRINGS)}
        self.signature = language_file_signature()
        issues = []
        try:
            with open(LANGUAGE_FILE, "r", encoding="utf-8-sig") as file:
                text = file.read()
            data = json.loads(text)
        except OSError:
            data = None
        except json.JSONDecodeError as error:
            issues.append(f"Line {error.lineno}, column {error.colno}: JSON syntax error ({error.msg}); check this line and the one above it")
            data = None
        else:
            if not isinstance(data, dict):
                issues.append("Line 1: the file must contain one object per language")
                data = None

        if data is not None:
            lines = text.splitlines()
            for language, entries in data.items():
                header_line = find_json_line(lines, language)
                if not isinstance(entries, dict):
                    issues.append(f"Line {header_line}: language '{language}' must contain key/value pairs")
                    continue
                strings = dict(DEFAULT_STRINGS)
                for key, value in entries.items():
                    line = find_json_line(lines, key, start=header_line)
                    if key not in DEFAULT_STRINGS:
                        issues.append(f"Line {line}: unknown key '{key}' in '{language}' (ignored)")
                    elif not isinstance(value, str):
                        issues.append(f"Line {line}: '{key}' in '{language}' must be text in quotes")
                    else:
                        problem = placeholder_problem(DEFAULT_STRINGS[key], value)
                        if problem:
                            issues.append(f"Line {line}: '{key}' in '{language}': {problem}")
                        else:
                            strings[key] = value
                self.languages[language] = strings
        self.set_language(self.current)
        return issues

    def reload_if_changed(self):
        if language_file_signature() == self.signature:
            return False, []
        return True, self.load()

    def translate(self, key, **values):
        text = self.strings.get(key)
        if text is None:
            text = DEFAULT_STRINGS.get(key, key)
        if not values:
            return text
        try:
            return text.format(**values)
        except (KeyError, IndexError, ValueError):
            return DEFAULT_STRINGS.get(key, key).format(**values)

LANGUAGE = LanguageManager()

def t(key, **values):
    return LANGUAGE.translate(key, **values)

def report_language_issues(issues):
    shown = issues[:MAX_LANGUAGE_ISSUES_SHOWN]
    text = (
        "The language file has problems. Broken strings are skipped and shown in English instead.\n"
        "Fix the lines below, then open Settings > Language again:\n"
        f"{LANGUAGE_FILE}\n\n" + "\n".join(f"- {issue}" for issue in shown)
    )
    if len(issues) > len(shown):
        text += f"\n... and {len(issues) - len(shown)} more"
    messagebox.showwarning("Language File Problem", text)


# --- Helper Functions ---
def open_folder(path):
    if os.name == "nt":
        os.startfile(path)
    elif shutil.which("open"):
        subprocess.run(["open", path])
    else:
        subprocess.run(["xdg-open", path])

def now_iso():
    return datetime.now().isoformat(timespec="seconds")

def new_id():
    return uuid.uuid4().hex[:8]

def slugify(text):
    normalized = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", normalized).strip("-").lower()
    return slug or "place"

def parse_population(text):
    cleaned = re.sub(r"[\s.,'_\u2019]", "", text or "")
    if not cleaned.isdigit():
        return None
    value = int(cleaned)
    return value if value > 0 else None

def format_population(value):
    return f"{value:,}" if value else t("common.unknown")

def normalize_country_code(text):
    return re.sub(r"[^A-Za-z]", "", text or "").upper()

def is_valid_country_code(code):
    return code in COUNTRY_NAMES

def parse_visit_date(text):
    """Return a normalised date string (YYYY-MM-DD, YYYY-MM or YYYY), '' if empty, or None if invalid."""
    text = (text or "").strip()
    if not text:
        return ""
    for pattern in ("%Y-%m-%d", "%Y-%m", "%Y"):
        try:
            return datetime.strptime(text, pattern).strftime(pattern)
        except ValueError:
            continue
    return None

def clamp_rating(value):
    try:
        return max(0, min(MAX_RATING, int(value)))
    except (TypeError, ValueError):
        return 0

def average_rating(entry):
    values = list(entry["ratings"].values())
    return sum(values) / len(values) if values else 0.0

def existing_image_paths(entry):
    paths = [os.path.join(IMAGES_DIR, name) for name in entry["images"]]
    return [path for path in paths if os.path.isfile(path)]

def remove_file(path):
    try:
        os.remove(path)
    except OSError:
        pass

def write_json_atomic(path, payload):
    temp_path = f"{path}.tmp"
    with open(temp_path, "w", encoding="utf-8") as file:
        json.dump(payload, file, indent=2, ensure_ascii=False)
    os.replace(temp_path, path)

def clean_wishlist(items):
    cleaned = []
    seen = set()
    for item in items if isinstance(items, list) else []:
        name = str(item).strip()
        if name and name.lower() not in seen:
            seen.add(name.lower())
            cleaned.append(name)
    return cleaned

def normalize_entry(raw):
    if not isinstance(raw, dict):
        return None
    city = str(raw.get("city", "")).strip()
    if not city:
        return None

    ratings_raw = raw.get("ratings") if isinstance(raw.get("ratings"), dict) else {}
    category = raw.get("category") if raw.get("category") in VERDICTS else "OK"
    images = [os.path.basename(name) for name in raw.get("images", []) if isinstance(name, str) and name.strip()]
    try:
        population = max(0, int(raw.get("population") or 0))
    except (TypeError, ValueError):
        population = 0

    created = str(raw.get("created") or now_iso())
    return {
        "id": str(raw.get("id") or new_id()),
        "city": city,
        "country": normalize_country_code(str(raw.get("country", ""))),
        "ratings": {key: clamp_rating(ratings_raw.get(key, 0)) for key in RATING_KEYS},
        "population": population,
        "review": str(raw.get("review", "")).strip(),
        "images": images[:MAX_IMAGES],
        "category": category,
        "last_visited": parse_visit_date(str(raw.get("last_visited") or "")) or "",
        "short_review": str(raw.get("short_review", "")).strip()[:SHORT_REVIEW_MAX_LENGTH],
        "quote": str(raw.get("quote", "")).strip()[:QUOTE_MAX_LENGTH],
        "created": created,
        "modified": str(raw.get("modified") or created),
    }

def verdict_label(verdict):
    return t("verdict." + verdict.lower())

def rating_label(key):
    return t("rating." + key)

def sort_label(key):
    return rating_label(key) if key in RATING_KEYS else t("sort." + key)

def create_choice_combobox(parent, options, variable, width=None, on_select=None):
    """Read-only combobox that shows translated labels while `variable` keeps the internal value."""
    values = [value for value, _label in options]
    if width is None:
        width = max(len(label) for _value, label in options) + 1
    combo = ttk.Combobox(parent, values=[label for _value, label in options], state="readonly", width=width)

    def refresh(*_args):
        try:
            combo.current(values.index(variable.get()))
        except (ValueError, tk.TclError):
            pass

    def selected(_event=None):
        variable.set(values[combo.current()])
        if on_select:
            on_select()

    combo.bind("<<ComboboxSelected>>", selected)
    trace_id = variable.trace_add("write", refresh)
    combo.bind("<Destroy>", lambda _event: variable.trace_remove("write", trace_id))
    refresh()
    return combo

def create_box(parent, title=None, bg=WINDOW_BACKGROUND_COLOR, required=False, help_text=None):
    box = tk.Frame(
        parent, bg=bg,
        highlightbackground=GROUP_BORDER_COLOR, highlightthickness=BOX_BORDER_THICKNESS,
    )
    if title:
        title_row = tk.Frame(box, bg=bg)
        title_row.pack(fill="x", padx=BOX_INTERNAL_PADDING * 2, pady=(BOX_INTERNAL_PADDING * 2, 2))
        tk.Label(title_row, text=title, bg=bg, font=FONT_BOLD, anchor="w").pack(side="left")
        if required:
            create_required_label(title_row, bg).pack(side="left", padx=(6, 0))
        if help_text:
            create_help_icon(title_row, help_text).pack(side="left", padx=(6, 0))
    body = tk.Frame(box, bg=bg)
    body.pack(
        fill="both", expand=True,
        padx=BOX_INTERNAL_PADDING * 2, pady=(BOX_INTERNAL_PADDING, BOX_INTERNAL_PADDING * 2),
    )
    return box, body

def create_required_label(parent, bg=WINDOW_BACKGROUND_COLOR):
    return tk.Label(parent, text=t("common.required"), bg=bg, fg=DANGER_COLOR, font=FONT_HINT)

class Tooltip:
    def __init__(self, widget, text, wraplength=320):
        self.widget = widget
        self.text = text
        self.wraplength = wraplength
        self.window = None
        widget.bind("<Enter>", self.show, add="+")
        widget.bind("<Button-1>", self.show, add="+")
        widget.bind("<Leave>", self.hide, add="+")
        widget.bind("<Destroy>", self.hide, add="+")

    def show(self, _event=None):
        if self.window is not None:
            return
        self.window = tk.Toplevel(self.widget)
        self.window.wm_overrideredirect(True)
        tk.Label(
            self.window, text=self.text, justify="left", bg="#FFFFE1", fg="#222222", relief="solid", bd=1,
            font=FONT_NORMAL, wraplength=self.wraplength, padx=8, pady=5,
        ).pack()
        self.window.update_idletasks()
        x = self.widget.winfo_rootx()
        x = min(x, self.widget.winfo_screenwidth() - self.window.winfo_reqwidth() - 10)
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
        self.window.wm_geometry(f"+{max(0, x)}+{y}")

    def hide(self, _event=None):
        if self.window is not None:
            try:
                self.window.destroy()
            except tk.TclError:
                pass
            self.window = None

def create_back_button(parent, command):
    hover_color = "#D6D6D6"
    button = Button(
        parent, text="\u2190 " + t("common.back"), command=command, relief="flat", bd=0, highlightthickness=0,
        bg=WINDOW_BACKGROUND_COLOR, activebackground=hover_color, fg="#444444", font=FONT_NORMAL,
        cursor="hand2", padx=8, pady=2,
    )
    button.bind("<Enter>", lambda _event: button.configure(bg=hover_color))
    button.bind("<Leave>", lambda _event: button.configure(bg=WINDOW_BACKGROUND_COLOR))
    return button

def create_help_icon(parent, text):
    icon = tk.Label(
        parent, text="?", width=2, bg="white", fg=HINT_COLOR, font=(FONT_FAMILY, 8, "bold"),
        relief="solid", bd=1, cursor="question_arrow",
    )
    Tooltip(icon, text)
    return icon

def create_verdict_badge(parent, verdict):
    return tk.Label(
        parent, text=verdict_label(verdict), bg=VERDICT_COLORS.get(verdict, GROUP_BORDER_COLOR), fg="white",
        font=(FONT_FAMILY, 8, "bold"), padx=10, pady=1,
    )

def center_popup(popup, parent):
    popup.update_idletasks()
    x = parent.winfo_rootx() + (parent.winfo_width() - popup.winfo_reqwidth()) // 2
    y = parent.winfo_rooty() + (parent.winfo_height() - popup.winfo_reqheight()) // 2
    popup.geometry(f"+{max(0, x)}+{max(0, y)}")

def is_descendant(widget, ancestor):
    while widget is not None:
        if widget is ancestor:
            return True
        widget = widget.master
    return False

def make_clickable(widget, command):

    def on_click(_event):
        command()

    def on_enter(_event):
        try:
            widget.configure(highlightbackground=HINT_COLOR)
        except tk.TclError:
            pass

    def check_leave():
        try:
            x, y = widget.winfo_pointerxy()
            under = widget.winfo_containing(x, y)
            if not is_descendant(under, widget):
                widget.configure(highlightbackground=GROUP_BORDER_COLOR)
        except (KeyError, tk.TclError):
            pass

    def on_leave(_event):
        widget.after(30, check_leave)

    def bind_tree(current):
        current.bind("<Button-1>", on_click)
        current.bind("<Enter>", on_enter)
        current.bind("<Leave>", on_leave)
        try:
            current.configure(cursor="hand2")
        except tk.TclError:
            pass
        for child in current.winfo_children():
            bind_tree(child)

    bind_tree(widget)

def limit_text_widget(widget, max_length, counter_label, single_line=False):

    def update_counter(content):
        counter_label.configure(
            text=f"{len(content)} / {max_length}",
            fg=DANGER_COLOR if len(content) >= max_length else MUTED_TEXT_COLOR,
        )

    def enforce(_event=None):
        content = widget.get("1.0", "end-1c")
        if single_line and "\n" in content:
            content = content.replace("\n", " ")
            widget.delete("1.0", "end")
            widget.insert("1.0", content)
        if len(content) > max_length:
            widget.delete(f"1.0+{max_length}c", "end")
            content = widget.get("1.0", "end-1c")
        update_counter(content)

    def block_key(event):
        if single_line and event.keysym in ("Return", "KP_Enter"):
            return "break"
        content = widget.get("1.0", "end-1c")
        has_selection = bool(widget.tag_ranges("sel"))
        is_printable = bool(event.char) and event.char.isprintable()
        if len(content) >= max_length and is_printable and not has_selection and not (event.state & 0x4):
            return "break"
        return None

    widget.bind("<Key>", block_key)
    widget.bind("<KeyRelease>", enforce)
    widget.bind("<<Paste>>", lambda _event: widget.after_idle(enforce))
    enforce()

def is_valid_image(path):
    try:
        with Image.open(path) as image:
            image.verify()
        return True
    except Exception:
        return False


# --- Country Data ---
_COUNTRY_TABLE = """
AD Andorra
AE United Arab Emirates
AF Afghanistan
AG Antigua and Barbuda
AI Anguilla
AL Albania
AM Armenia
AO Angola
AQ Antarctica
AR Argentina
AS American Samoa
AT Austria
AU Australia
AW Aruba
AX Åland Islands
AZ Azerbaijan
BA Bosnia and Herzegovina
BB Barbados
BD Bangladesh
BE Belgium
BF Burkina Faso
BG Bulgaria
BH Bahrain
BI Burundi
BJ Benin
BL Saint Barthélemy
BM Bermuda
BN Brunei
BO Bolivia
BQ Caribbean Netherlands
BR Brazil
BS Bahamas
BT Bhutan
BV Bouvet Island
BW Botswana
BY Belarus
BZ Belize
CA Canada
CC Cocos (Keeling) Islands
CD Democratic Republic of the Congo
CF Central African Republic
CG Republic of the Congo
CH Switzerland
CI Côte d'Ivoire
CK Cook Islands
CL Chile
CM Cameroon
CN China
CO Colombia
CR Costa Rica
CU Cuba
CV Cape Verde
CW Curaçao
CX Christmas Island
CY Cyprus
CZ Czechia
DE Germany
DJ Djibouti
DK Denmark
DM Dominica
DO Dominican Republic
DZ Algeria
EC Ecuador
EE Estonia
EG Egypt
EH Western Sahara
ER Eritrea
ES Spain
ET Ethiopia
FI Finland
FJ Fiji
FK Falkland Islands
FM Micronesia
FO Faroe Islands
FR France
GA Gabon
GB United Kingdom
GD Grenada
GE Georgia
GF French Guiana
GG Guernsey
GH Ghana
GI Gibraltar
GL Greenland
GM Gambia
GN Guinea
GP Guadeloupe
GQ Equatorial Guinea
GR Greece
GS South Georgia and the South Sandwich Islands
GT Guatemala
GU Guam
GW Guinea-Bissau
GY Guyana
HK Hong Kong
HM Heard Island and McDonald Islands
HN Honduras
HR Croatia
HT Haiti
HU Hungary
ID Indonesia
IE Ireland
IL Israel
IM Isle of Man
IN India
IO British Indian Ocean Territory
IQ Iraq
IR Iran
IS Iceland
IT Italy
JE Jersey
JM Jamaica
JO Jordan
JP Japan
KE Kenya
KG Kyrgyzstan
KH Cambodia
KI Kiribati
KM Comoros
KN Saint Kitts and Nevis
KP North Korea
KR South Korea
KW Kuwait
KY Cayman Islands
KZ Kazakhstan
LA Laos
LB Lebanon
LC Saint Lucia
LI Liechtenstein
LK Sri Lanka
LR Liberia
LS Lesotho
LT Lithuania
LU Luxembourg
LV Latvia
LY Libya
MA Morocco
MC Monaco
MD Moldova
ME Montenegro
MF Saint Martin
MG Madagascar
MH Marshall Islands
MK North Macedonia
ML Mali
MM Myanmar
MN Mongolia
MO Macao
MP Northern Mariana Islands
MQ Martinique
MR Mauritania
MS Montserrat
MT Malta
MU Mauritius
MV Maldives
MW Malawi
MX Mexico
MY Malaysia
MZ Mozambique
NA Namibia
NC New Caledonia
NE Niger
NF Norfolk Island
NG Nigeria
NI Nicaragua
NL Netherlands
NO Norway
NP Nepal
NR Nauru
NU Niue
NZ New Zealand
OM Oman
PA Panama
PE Peru
PF French Polynesia
PG Papua New Guinea
PH Philippines
PK Pakistan
PL Poland
PM Saint Pierre and Miquelon
PN Pitcairn Islands
PR Puerto Rico
PS Palestine
PT Portugal
PW Palau
PY Paraguay
QA Qatar
RE Réunion
RO Romania
RS Serbia
RU Russia
RW Rwanda
SA Saudi Arabia
SB Solomon Islands
SC Seychelles
SD Sudan
SE Sweden
SG Singapore
SH Saint Helena, Ascension and Tristan da Cunha
SI Slovenia
SJ Svalbard and Jan Mayen
SK Slovakia
SL Sierra Leone
SM San Marino
SN Senegal
SO Somalia
SR Suriname
SS South Sudan
ST São Tomé and Príncipe
SV El Salvador
SX Sint Maarten
SY Syria
SZ Eswatini
TC Turks and Caicos Islands
TD Chad
TF French Southern Territories
TG Togo
TH Thailand
TJ Tajikistan
TK Tokelau
TL Timor-Leste
TM Turkmenistan
TN Tunisia
TO Tonga
TR Türkiye
TT Trinidad and Tobago
TV Tuvalu
TW Taiwan
TZ Tanzania
UA Ukraine
UG Uganda
UM United States Minor Outlying Islands
US United States
UY Uruguay
UZ Uzbekistan
VA Vatican City
VC Saint Vincent and the Grenadines
VE Venezuela
VG British Virgin Islands
VI U.S. Virgin Islands
VN Vietnam
VU Vanuatu
WF Wallis and Futuna
WS Samoa
XK Kosovo
YE Yemen
YT Mayotte
ZA South Africa
ZM Zambia
ZW Zimbabwe
"""

COUNTRY_NAMES = dict(line.split(" ", 1) for line in _COUNTRY_TABLE.strip().splitlines())

COUNTRY_ALIASES = {
    "US": ["USA", "United States of America", "America"],
    "GB": ["UK", "Great Britain", "Britain", "England", "Scotland", "Wales", "Northern Ireland"],
    "AE": ["UAE"],
    "BA": ["Bosnia"],
    "BN": ["Brunei Darussalam"],
    "CD": ["DR Congo", "DRC", "Congo-Kinshasa"],
    "CG": ["Congo", "Congo-Brazzaville"],
    "CI": ["Ivory Coast"],
    "CV": ["Cabo Verde"],
    "CZ": ["Czech Republic"],
    "FM": ["Federated States of Micronesia"],
    "KP": ["DPRK"],
    "KR": ["Republic of Korea"],
    "MK": ["Macedonia"],
    "MM": ["Burma"],
    "NL": ["Holland"],
    "PS": ["State of Palestine"],
    "RU": ["Russian Federation"],
    "SZ": ["Swaziland"],
    "TL": ["East Timor"],
    "TR": ["Turkey"],
    "TT": ["Trinidad"],
    "VA": ["Vatican", "Holy See"],
}

def normalize_search_text(text):
    folded = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", " ", folded.lower()).strip()

COUNTRY_SEARCH_NAMES = {
    code: [normalize_search_text(name) for name in [official, *COUNTRY_ALIASES.get(code, [])]]
    for code, official in COUNTRY_NAMES.items()
}
COUNTRY_NAME_INDEX = {}
for _code, _names in COUNTRY_SEARCH_NAMES.items():
    for _name in _names:
        COUNTRY_NAME_INDEX.setdefault(_name, _code)

def resolve_country_name(text):
    return COUNTRY_NAME_INDEX.get(normalize_search_text(text))

def search_countries(text, limit=6):
    query = normalize_search_text(text)
    if not query:
        return []
    ranked = []
    for code, names in COUNTRY_SEARCH_NAMES.items():
        best = None
        for name in names:
            if name.startswith(query):
                rank = 0
            elif any(word.startswith(query) for word in name.split()):
                rank = 1
            elif query in name:
                rank = 2
            else:
                continue
            best = rank if best is None else min(best, rank)
        if best is not None:
            ranked.append((best, COUNTRY_NAMES[code], code))
    ranked.sort()
    return [(code, name) for _rank, name, code in ranked[:limit]]


# --- Image Utilities ---
_image_cache = {}
_flag_index = {}

def clear_image_cache():
    _image_cache.clear()

def load_photo(path, size, mode="fit"):
    try:
        stat = os.stat(path)
    except OSError:
        return None
    key = (path, stat.st_mtime_ns, stat.st_size, size, mode)
    cached = _image_cache.get(key)
    if cached is not None:
        return cached

    try:
        with Image.open(path) as source:
            if source.format == "JPEG":
                source.draft("RGB", (size[0] * 2, size[1] * 2))
            image = ImageOps.exif_transpose(source).convert("RGBA")
            if mode == "cover":
                image = ImageOps.fit(image, size, RESAMPLE)
            else:
                image.thumbnail(size, RESAMPLE)
            photo = ImageTk.PhotoImage(image)
    except Exception:
        return None

    if len(_image_cache) > MAX_IMAGE_CACHE_ENTRIES:
        _image_cache.clear()
    _image_cache[key] = photo
    return photo

def refresh_flag_index():
    _flag_index.clear()
    try:
        names = os.listdir(FLAGS_DIR)
    except OSError:
        return
    for name in names:
        stem, extension = os.path.splitext(name)
        if extension.lower() in FLAG_EXTENSIONS:
            _flag_index[stem.upper()] = os.path.join(FLAGS_DIR, name)

def get_flag_photo(code, height):
    path = _flag_index.get((code or "").upper())
    if not path:
        return None
    return load_photo(path, (round(height * FLAG_RATIO), height), "fit")

def create_flag_label(parent, code, height=20, bg=WINDOW_BACKGROUND_COLOR, show_code=False):
    photo = get_flag_photo(code, height)
    if photo is None:
        return tk.Label(parent, text=code or "??", bg=bg, fg="#444444", font=FONT_BOLD)
    if show_code:
        label = tk.Label(parent, image=photo, text=f" {code}", compound="left", bg=bg, font=FONT_BOLD, bd=0)
    else:
        label = tk.Label(parent, image=photo, bg=bg, bd=0)
    label.image = photo
    return label


# --- Data Store ---
class DataStore:
    def __init__(self):
        self.entries = []
        self.wishlist = []
        self.rankings = {verdict: [] for verdict in VERDICTS}
        self.config = {"last_dirs": {}, "sort_key": "date_added", "sort_descending": True}
        self.load_warning = ""
        self.load_config()
        self.load_data()

    # --- Loading ---
    def load_config(self):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as file:
                stored = json.load(file)
            if isinstance(stored, dict):
                self.config.update(stored)
        except (OSError, json.JSONDecodeError):
            pass
        if not isinstance(self.config.get("last_dirs"), dict):
            self.config["last_dirs"] = {}

    def load_data(self):
        if not os.path.exists(DATA_FILE):
            return
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as file:
                payload = json.load(file)
            if not isinstance(payload, dict):
                raise ValueError("unexpected file structure")
        except (OSError, ValueError) as error:
            backup = f"{DATA_FILE}.corrupt-{datetime.now():%Y%m%d-%H%M%S}"
            try:
                shutil.copyfile(DATA_FILE, backup)
            except OSError:
                backup = "(copy failed)"
            self.load_warning = f"The data file could not be read ({error}).\nA copy was kept as:\n{backup}"
            return
        self.apply_payload(payload)

    def apply_payload(self, payload):
        entries = []
        seen = set()
        for raw in payload.get("entries", []):
            entry = normalize_entry(raw)
            if entry and entry["id"] not in seen:
                seen.add(entry["id"])
                entries.append(entry)
        self.entries = entries
        self.wishlist = clean_wishlist(payload.get("wishlist", []))
        self.rankings = self.read_rankings(payload.get("rankings"))
        self.sync_rankings()
        self.purge_wishlist()

    @staticmethod
    def read_rankings(raw):
        rankings = {verdict: [] for verdict in VERDICTS}
        if isinstance(raw, dict):
            for verdict in VERDICTS:
                if isinstance(raw.get(verdict), list):
                    rankings[verdict] = [str(entry_id) for entry_id in raw[verdict]]
        return rankings

    # --- Saving ---
    def to_payload(self):
        return {
            "version": DATA_VERSION,
            "entries": self.entries,
            "wishlist": self.wishlist,
            "rankings": self.rankings,
        }

    def save(self):
        try:
            write_json_atomic(DATA_FILE, self.to_payload())
        except OSError as error:
            messagebox.showerror("Save Error", f"Could not save the data file:\n{error}")

    def save_config(self):
        try:
            write_json_atomic(CONFIG_FILE, self.config)
        except OSError:
            pass

    # --- Entries ---
    def get_entry(self, entry_id):
        for entry in self.entries:
            if entry["id"] == entry_id:
                return entry
        return None

    def upsert_entry(self, entry):
        for index, existing in enumerate(self.entries):
            if existing["id"] == entry["id"]:
                self.entries[index] = entry
                break
        else:
            self.entries.append(entry)
        self.sync_rankings()
        removed = self.purge_wishlist()
        self.save()
        return removed

    def delete_entry(self, entry_id):
        entry = self.get_entry(entry_id)
        if entry is None:
            return
        for name in entry["images"]:
            remove_file(os.path.join(IMAGES_DIR, name))
        self.entries = [item for item in self.entries if item["id"] != entry_id]
        self.sync_rankings()
        self.save()

    def sync_rankings(self):
        category_by_id = {entry["id"]: entry["category"] for entry in self.entries}
        for verdict in VERDICTS:
            kept = []
            for entry_id in self.rankings.get(verdict, []):
                if category_by_id.get(entry_id) == verdict and entry_id not in kept:
                    kept.append(entry_id)
            missing = [
                entry["id"]
                for entry in sorted(self.entries, key=lambda item: item["created"])
                if entry["category"] == verdict and entry["id"] not in kept
            ]
            self.rankings[verdict] = kept + missing

    def purge_wishlist(self):
        rated = {entry["city"].strip().lower() for entry in self.entries}
        removed = [name for name in self.wishlist if name.strip().lower() in rated]
        self.wishlist = [name for name in self.wishlist if name.strip().lower() not in rated]
        return removed

    # --- Image Files ---
    def finalize_images(self, entry_id, city, country, sources, old_names):
        """
        Naming scheme: <city-slug>_<country>_<entry-id>_<n><ext>, for example kyoto_JP_3fa91c2b_1.jpg
        """
        prefix = f"{slugify(city)}_{country}_{entry_id}"
        temp_paths = []
        try:
            for index, source in enumerate(sources, start=1):
                extension = Path(source).suffix.lower() or ".jpg"
                if extension == ".jpeg":
                    extension = ".jpg"
                temp_path = os.path.join(IMAGES_DIR, f"__tmp_{entry_id}_{index}{extension}")
                shutil.copyfile(source, temp_path)
                temp_paths.append(temp_path)
        except OSError:
            for temp_path in temp_paths:
                remove_file(temp_path)
            raise

        for name in old_names:
            remove_file(os.path.join(IMAGES_DIR, name))

        final_names = []
        for index, temp_path in enumerate(temp_paths, start=1):
            name = f"{prefix}_{index}{Path(temp_path).suffix}"
            os.replace(temp_path, os.path.join(IMAGES_DIR, name))
            final_names.append(name)
        return final_names

    # --- Export & Import ---
    def image_count(self):
        return sum(len(existing_image_paths(entry)) for entry in self.entries)

    def write_images_to_archive(self, archive):
        count = 0
        for entry in self.entries:
            for name in entry["images"]:
                path = os.path.join(IMAGES_DIR, name)
                if os.path.isfile(path):
                    archive.write(path, f"images/{name}")
                    count += 1
        return count

    def export_archive(self, target_path, include_images=True):
        with zipfile.ZipFile(target_path, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(ARCHIVE_DATA_NAME, json.dumps(self.to_payload(), indent=2, ensure_ascii=False))
            if include_images:
                self.write_images_to_archive(archive)
            for name in os.listdir(FLAGS_DIR):
                path = os.path.join(FLAGS_DIR, name)
                if os.path.isfile(path) and os.path.splitext(name)[1].lower() in FLAG_EXTENSIONS:
                    archive.write(path, f"flags/{name}")

    def export_images_archive(self, target_path):
        with zipfile.ZipFile(target_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            return self.write_images_to_archive(archive)

    @staticmethod
    def extract_member(archive, member, folder, overwrite):
        base = os.path.basename(member)
        if not base or os.path.splitext(base)[1].lower() not in IMAGE_EXTENSIONS:
            return False
        target = os.path.join(folder, base)
        if os.path.exists(target) and not overwrite:
            return True
        try:
            with archive.open(member) as source, open(target, "wb") as destination:
                shutil.copyfileobj(source, destination)
        except OSError:
            return False
        return True

    def remove_unreferenced_images(self):
        referenced = {name for entry in self.entries for name in entry["images"]}
        for name in os.listdir(IMAGES_DIR):
            if name not in referenced:
                remove_file(os.path.join(IMAGES_DIR, name))

    def import_archive(self, source_path, replace):
        with zipfile.ZipFile(source_path, "r") as archive:
            names = set(archive.namelist())
            if ARCHIVE_DATA_NAME not in names:
                raise ValueError(f"The archive does not contain '{ARCHIVE_DATA_NAME}'.")
            payload = json.loads(archive.read(ARCHIVE_DATA_NAME).decode("utf-8"))
            if not isinstance(payload, dict):
                raise ValueError("The data file in the archive has an unexpected structure.")

            imported = []
            seen = set()
            for raw in payload.get("entries", []):
                entry = normalize_entry(raw)
                if entry and entry["id"] not in seen:
                    seen.add(entry["id"])
                    imported.append(entry)

            if replace:
                self.entries = []
                self.wishlist = []
                self.rankings = self.read_rankings(payload.get("rankings"))

            existing_ids = {entry["id"] for entry in self.entries}
            added = 0
            skipped = 0
            for entry in imported:
                if entry["id"] in existing_ids:
                    skipped += 1
                    continue
                # Image names stay on the entry even if the archive has no images; they can be added later
                for name in entry["images"]:
                    member = f"images/{name}"
                    if member in names:
                        self.extract_member(archive, member, IMAGES_DIR, overwrite=replace)
                self.entries.append(entry)
                added += 1

            for member in names:
                if member.startswith("flags/") and not member.endswith("/"):
                    if os.path.splitext(member)[1].lower() in FLAG_EXTENSIONS:
                        self.extract_member(archive, member, FLAGS_DIR, overwrite=replace)

        if replace:
            self.remove_unreferenced_images()
        self.wishlist = clean_wishlist(self.wishlist + clean_wishlist(payload.get("wishlist", [])))
        self.sync_rankings()
        self.purge_wishlist()
        self.save()
        return added, skipped

    def import_images_archive(self, source_path):
        """Import images from a ZIP, but only those that belong to an existing entry.

        Returns (imported, unmatched, already_present).
        """
        referenced = {name for entry in self.entries for name in entry["images"]}
        imported = unmatched = already_present = 0
        with zipfile.ZipFile(source_path, "r") as archive:
            members = [
                member for member in archive.namelist()
                if member.startswith("images/") and not member.endswith("/")
            ]
            if not members:
                raise ValueError("The archive does not contain any images.")
            for member in members:
                name = os.path.basename(member)
                if name not in referenced:
                    unmatched += 1
                elif os.path.exists(os.path.join(IMAGES_DIR, name)):
                    already_present += 1
                elif self.extract_member(archive, member, IMAGES_DIR, overwrite=False):
                    imported += 1
                else:
                    unmatched += 1
        return imported, unmatched, already_present


# --- Reusable Widgets ---
class Button(tk.Button):
    """Button whose `width` is only a minimum, so longer translated texts are never cut off."""

    def __init__(self, parent, **options):
        if options.get("width") and options.get("text"):
            options["width"] = max(options["width"], len(options["text"]) + 2)
        super().__init__(parent, **options)

class StarRating(tk.Canvas):
    def __init__(self, parent, value=0, readonly=False, star_size=20, bg=WINDOW_BACKGROUND_COLOR, command=None):
        self.star_size = star_size
        self.readonly = readonly
        self.command = command
        self.value = clamp_rating(value)
        self.hover_value = None
        self.zero_width = 0 if readonly else 22
        self.label_width = 48
        width = self.zero_width + MAX_RATING * star_size + self.label_width
        super().__init__(parent, width=width, height=star_size + 4, bg=bg, highlightthickness=0, bd=0)
        self.star_font = (FONT_FAMILY + " Symbol", max(8, int(star_size * 0.7)))

        if not readonly:
            self.configure(cursor="hand2")
            self.bind("<Button-1>", self._on_click)
            self.bind("<Motion>", self._on_motion)
            self.bind("<Leave>", self._on_leave)
        self._draw()

    def get(self):
        return self.value

    def set(self, value):
        self.value = clamp_rating(value)
        self._draw()

    def _value_at(self, x):
        if x < self.zero_width:
            return 0
        if x >= self.zero_width + MAX_RATING * self.star_size:
            return None
        return int((x - self.zero_width) // self.star_size) + 1

    def _on_click(self, event):
        value = self._value_at(event.x)
        if value is None:
            return
        self.value = value
        self._draw()
        if self.command:
            self.command()

    def _on_motion(self, event):
        hover = self._value_at(event.x)
        if hover != self.hover_value:
            self.hover_value = hover
            self._draw()

    def _on_leave(self, _event):
        self.hover_value = None
        self._draw()

    def _draw(self):
        self.delete("all")
        shown = self.value if self.hover_value is None else self.hover_value
        mid_y = (self.star_size + 4) / 2

        if not self.readonly:
            radius = 5
            center_x = self.zero_width / 2 - 1
            self.create_oval(
                center_x - radius, mid_y - radius, center_x + radius, mid_y + radius,
                outline="#777777", fill="#555555" if shown == 0 else "",
            )

        for index in range(MAX_RATING):
            x = self.zero_width + index * self.star_size + self.star_size / 2
            color = STAR_FILLED_COLOR if index < shown else STAR_EMPTY_COLOR
            self.create_text(x, mid_y, text="\u2605", fill=color, font=self.star_font)

        label_x = self.zero_width + MAX_RATING * self.star_size + 8
        self.create_text(label_x, mid_y, text=f"{shown}/{MAX_RATING}", anchor="w", font=FONT_BOLD, fill="#333333")

class ScrollableFrame(tk.Frame):
    def __init__(self, parent, bg=WINDOW_BACKGROUND_COLOR):
        super().__init__(parent, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, yscrollincrement=20)
        self.scrollbar = tk.Scrollbar(self, orient=tk.VERTICAL, command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.scrollbar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)

        self.inner = tk.Frame(self.canvas, bg=bg)
        self._window = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda _event: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda event: self.canvas.itemconfigure(self._window, width=event.width))

    def scroll_by(self, event):
        if self.inner.winfo_reqheight() <= self.canvas.winfo_height():
            return
        if event.num == 4:
            direction = -1
        elif event.num == 5:
            direction = 1
        else:
            direction = -1 if event.delta > 0 else 1
        self.canvas.yview_scroll(direction * 3, "units")

def bind_global_mousewheel(root):
    def on_wheel(event):
        try:
            widget = root.winfo_containing(event.x_root, event.y_root)
        except (KeyError, tk.TclError):
            return
        if isinstance(widget, (tk.Text, tk.Listbox)):
            return
        while widget is not None:
            if isinstance(widget, ScrollableFrame):
                widget.scroll_by(event)
                return
            widget = widget.master

    root.bind_all("<MouseWheel>", on_wheel)
    root.bind_all("<Button-4>", on_wheel)
    root.bind_all("<Button-5>", on_wheel)

class GalleryViewer(tk.Frame):
    def __init__(self, parent, image_paths, view_size=GALLERY_VIEW_SIZE, start_index=0,
                 on_image_click=None, on_toggle_fullscreen=None, zoomable=False, bg=WINDOW_BACKGROUND_COLOR):
        super().__init__(parent, bg=bg)
        self.image_paths = list(image_paths)
        self.view_size = view_size
        self.on_image_click = on_image_click
        self.zoomable = zoomable
        self.bg = bg
        self.index = min(max(start_index, 0), max(len(self.image_paths) - 1, 0))
        self.thumb_labels = []
        self.view_canvas = None
        self.zoom_scale = None
        self.zoom_label = None
        self.fullscreen_button = None
        self.zoom = ZOOM_MIN
        self.center = (0.0, 0.0)
        self._photo = None
        self._source = None
        self._render_pending = False
        self._drag_origin = None
        self._syncing_zoom = False
        has_images = bool(self.image_paths)

        self.view_frame = tk.Frame(self, width=view_size[0], height=view_size[1], bg=PLACEHOLDER_COLOR)
        self.view_frame.pack()
        self.image_label = tk.Label(self.view_frame, bg=PLACEHOLDER_COLOR, fg=MUTED_TEXT_COLOR, font=FONT_NORMAL)
        if zoomable and has_images:
            self._build_zoom_canvas()
        else:
            self.image_label.place(relx=0.5, rely=0.5, anchor="center")
            if on_image_click and has_images:
                self.image_label.configure(cursor="hand2")
                self.image_label.bind("<Button-1>", lambda _event: self.on_image_click(self.index))

        if zoomable and has_images:
            self._build_zoom_bar()

        button_state = tk.NORMAL if has_images else tk.DISABLED
        controls = tk.Frame(self, bg=bg)
        controls.pack(fill="x", pady=(6, 4))
        Button(controls, text="\u25C0 " + t("gallery.previous"), width=10, state=button_state, command=self.show_previous).pack(side="left")
        self.counter_label = tk.Label(controls, bg=bg, font=FONT_BOLD, width=8)
        self.counter_label.pack(side="left", padx=4)
        Button(controls, text=t("gallery.next") + " \u25B6", width=10, state=button_state, command=self.show_next).pack(side="left")
        Button(controls, text=t("gallery.save_image"), width=14, state=button_state, command=self.save_current_image).pack(side="right")
        if on_toggle_fullscreen:
            self.fullscreen_button = Button(
                controls, text=t("gallery.fullscreen"), width=20, state=button_state, command=on_toggle_fullscreen,
            )
            self.fullscreen_button.pack(side="right", padx=(0, 6))

        strip = tk.Frame(self, bg=bg, height=GALLERY_THUMB_SIZE[1] + 8)
        strip.pack(fill="x", pady=(2, 0))
        strip.pack_propagate(False)
        if len(self.image_paths) > 1:
            for position, path in enumerate(self.image_paths):
                label = tk.Label(strip, bg=PLACEHOLDER_COLOR, cursor="hand2", highlightthickness=2)
                photo = load_photo(path, GALLERY_THUMB_SIZE, "cover")
                if photo is not None:
                    label.configure(image=photo)
                    label.image = photo
                else:
                    label.configure(text="?", width=8, height=3)
                label.pack(side="left", padx=(0, 6))
                label.bind("<Button-1>", lambda _event, i=position: self.show_image(i))
                self.thumb_labels.append(label)

        if has_images:
            self.show_image(self.index)
        else:
            self.image_label.configure(text=t("gallery.no_images"))
            self.counter_label.configure(text="0 / 0")

    # --- Zoom Widgets ---
    def _build_zoom_canvas(self):
        self.view_canvas = tk.Canvas(self.view_frame, bg=PLACEHOLDER_COLOR, highlightthickness=0)
        self.view_canvas.place(x=0, y=0, relwidth=1, relheight=1)
        self.view_canvas.bind("<Configure>", lambda _event: self._schedule_render())
        self.view_canvas.bind("<ButtonPress-1>", self._on_drag_start)
        self.view_canvas.bind("<B1-Motion>", self._on_drag)
        self.view_canvas.bind("<ButtonRelease-1>", lambda _event: setattr(self, "_drag_origin", None))
        # Bound on the window, because Windows may deliver wheel events to the focused widget
        window = self.winfo_toplevel()
        for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            window.bind(sequence, self._on_mousewheel, add="+")

    def _build_zoom_bar(self):
        row = tk.Frame(self, bg=self.bg)
        row.pack(fill="x", pady=(6, 0))
        tk.Label(row, text=t("gallery.zoom"), bg=self.bg, font=FONT_BOLD).pack(side="left")
        self.zoom_scale = tk.Scale(
            row, from_=int(ZOOM_MIN * 100), to=int(ZOOM_MAX * 100), orient="horizontal", showvalue=False,
            length=260, takefocus=0, bg=self.bg, highlightthickness=0, command=self._on_zoom_slider,
        )
        self.zoom_scale.pack(side="left", padx=8)
        self.zoom_label = tk.Label(row, bg=self.bg, font=FONT_BOLD, width=6)
        self.zoom_label.pack(side="left")
        Button(row, text=t("gallery.zoom_reset"), width=8, takefocus=0, command=self.reset_zoom).pack(side="left", padx=6)
        create_help_icon(
            row,
            t("help.gallery_zoom")
            ,
        ).pack(side="left")

    def _on_zoom_slider(self, value):
        if not self._syncing_zoom:
            self.set_zoom(float(value) / 100)
        self.winfo_toplevel().focus_set()

    def _sync_zoom_widgets(self):
        if self.zoom_scale is None:
            return
        self._syncing_zoom = True
        try:
            self.zoom_scale.set(round(self.zoom * 100))
        finally:
            self._syncing_zoom = False
        self.zoom_label.configure(text=f"{round(self.zoom * 100)}%")
        self.view_canvas.configure(cursor="fleur" if self.is_zoomed() else "")

    # --- Zoom Logic ---
    def is_zoomed(self):
        return self.zoomable and self.zoom > ZOOM_MIN + 0.001

    def _view_scale(self, zoom=None):
        width, height = self._source.size
        base = min(self.view_size[0] / width, self.view_size[1] / height, 1.0)
        return base * (self.zoom if zoom is None else zoom)

    def _clamped_center(self, scale):
        width, height = self._source.size
        half_width = min(self.view_size[0], width * scale) / scale / 2
        half_height = min(self.view_size[1], height * scale) / scale / 2
        center_x = min(max(self.center[0], half_width), width - half_width)
        center_y = min(max(self.center[1], half_height), height - half_height)
        return center_x, center_y

    def set_zoom(self, zoom, anchor=None):
        """Zoom within the limits; the point under `anchor` (or the preview center) stays where it is."""
        if self._source is None:
            return
        zoom = min(max(zoom, ZOOM_MIN), ZOOM_MAX)
        if zoom == self.zoom:
            return
        old_scale = self._view_scale()
        new_scale = self._view_scale(zoom)
        view_width, view_height = self.view_size
        anchor_x, anchor_y = anchor if anchor is not None else (view_width / 2, view_height / 2)
        center_x, center_y = self._clamped_center(old_scale)
        source_x = center_x + (anchor_x - view_width / 2) / old_scale
        source_y = center_y + (anchor_y - view_height / 2) / old_scale
        self.center = (
            source_x - (anchor_x - view_width / 2) / new_scale,
            source_y - (anchor_y - view_height / 2) / new_scale,
        )
        self.zoom = zoom
        self._sync_zoom_widgets()
        self._schedule_render()

    def reset_zoom(self):
        if self._source is None:
            return
        self.zoom = ZOOM_MIN
        self.center = (self._source.size[0] / 2, self._source.size[1] / 2)
        self._sync_zoom_widgets()
        self._schedule_render()

    def pan(self, step_x, step_y):
        if not self.is_zoomed():
            return
        scale = self._view_scale()
        center_x, center_y = self._clamped_center(scale)
        self.center = (
            center_x + step_x * ZOOM_PAN_STEP * self.view_size[0] / scale,
            center_y + step_y * ZOOM_PAN_STEP * self.view_size[1] / scale,
        )
        self._schedule_render()

    def _on_mousewheel(self, event):
        if self.view_canvas is None or self._source is None:
            return
        local_x = event.x_root - self.view_canvas.winfo_rootx()
        local_y = event.y_root - self.view_canvas.winfo_rooty()
        if not (0 <= local_x < self.view_canvas.winfo_width() and 0 <= local_y < self.view_canvas.winfo_height()):
            return
        zoom_in = event.num == 4 or getattr(event, "delta", 0) > 0
        factor = ZOOM_WHEEL_FACTOR if zoom_in else 1 / ZOOM_WHEEL_FACTOR
        self.set_zoom(self.zoom * factor, anchor=(local_x, local_y))

    def _on_drag_start(self, event):
        self._drag_origin = (event.x, event.y)

    def _on_drag(self, event):
        if self._drag_origin is None or self._source is None or not self.is_zoomed():
            return
        scale = self._view_scale()
        center_x, center_y = self._clamped_center(scale)
        self.center = (
            center_x - (event.x - self._drag_origin[0]) / scale,
            center_y - (event.y - self._drag_origin[1]) / scale,
        )
        self._drag_origin = (event.x, event.y)
        self._schedule_render()

    def _schedule_render(self):
        if not self._render_pending:
            self._render_pending = True
            self.after_idle(self._render)

    def _load_source(self):
        try:
            with Image.open(self.image_paths[self.index]) as opened:
                image = ImageOps.exif_transpose(opened).convert("RGB")
            if max(image.size) > ZOOM_SOURCE_MAX_SIDE:
                image.thumbnail((ZOOM_SOURCE_MAX_SIDE, ZOOM_SOURCE_MAX_SIDE), RESAMPLE)
            self._source = image
        except Exception:
            self._source = None

    def _render(self):
        self._render_pending = False
        canvas = self.view_canvas
        if canvas is None or not canvas.winfo_exists():
            return
        canvas.delete("all")
        view_width, view_height = self.view_size
        if self._source is None:
            canvas.create_text(view_width / 2, view_height / 2, text="Image could not be loaded", fill=MUTED_TEXT_COLOR)
            return

        width, height = self._source.size
        scale = self._view_scale()
        visible_width = min(view_width, width * scale)
        visible_height = min(view_height, height * scale)
        center_x, center_y = self._clamped_center(scale)
        self.center = (center_x, center_y)
        half_width = visible_width / scale / 2
        half_height = visible_height / scale / 2
        box = (
            max(0.0, center_x - half_width), max(0.0, center_y - half_height),
            min(float(width), center_x + half_width), min(float(height), center_y + half_height),
        )
        size = (max(1, round(visible_width)), max(1, round(visible_height)))
        self._photo = ImageTk.PhotoImage(self._source.resize(size, RESAMPLE_FAST, box=box))
        canvas.create_image(view_width / 2, view_height / 2, image=self._photo)

    # --- Gallery Navigation ---
    def show_image(self, index):
        self.index = index
        if self.view_canvas is not None:
            self._load_source()
            self.zoom = ZOOM_MIN
            if self._source is not None:
                self.center = (self._source.size[0] / 2, self._source.size[1] / 2)
            self._sync_zoom_widgets()
            self._render()
        else:
            photo = load_photo(self.image_paths[index], self.view_size, "fit")
            if photo is not None:
                self._photo = photo
                self.image_label.configure(image=photo, text="")
            else:
                self._photo = None
                self.image_label.configure(image="", text="Image could not be loaded")
        self.counter_label.configure(text=f"{index + 1} / {len(self.image_paths)}")
        for position, label in enumerate(self.thumb_labels):
            label.configure(highlightbackground=HINT_COLOR if position == index else self.bg)

    def set_view_size(self, size):
        self.view_size = size
        self.view_frame.configure(width=size[0], height=size[1])
        if self.view_canvas is not None:
            self._schedule_render()
        elif self.image_paths:
            self.show_image(self.index)

    def extra_height(self):
        self.update_idletasks()
        return self.winfo_reqheight() - self.view_size[1]

    def show_previous(self):
        if not self.image_paths:
            return
        self.show_image((self.index - 1) % len(self.image_paths))

    def show_next(self):
        if not self.image_paths:
            return
        self.show_image((self.index + 1) % len(self.image_paths))

    def save_current_image(self):
        source = self.image_paths[self.index]
        extension = os.path.splitext(source)[1]
        target = filedialog.asksaveasfilename(
            parent=self.winfo_toplevel(), title=t("gallery.save_image_title"), initialfile=os.path.basename(source),
            defaultextension=extension, filetypes=[(t("filetype.image"), f"*{extension}"), (t("common.all_files"), "*.*")],
        )
        if not target:
            return
        try:
            shutil.copyfile(source, target)
        except OSError as error:
            messagebox.showerror("Save Failed", f"Could not save the image:\n{error}", parent=self.winfo_toplevel())
        else:
            messagebox.showinfo(t("gallery.saved_title"), t("gallery.saved_message", path=target), parent=self.winfo_toplevel())


# --- Application ---
class TravelLogCompanion:
    def __init__(self, root):
        self.root = root
        self.root.title("Travel-Log Companion")
        self.root.geometry("1120x780")
        self.root.minsize(1000, 700)
        add_footer(root, image_path="assets/footer.png")
        if WINDOW_BACKGROUND_COLOR:
            root.configure(bg=WINDOW_BACKGROUND_COLOR)
        center_window(root)

        self.store = DataStore()
        LANGUAGE.ensure_file()
        language_issues = LANGUAGE.load()
        LANGUAGE.set_language(self.store.config.get("language", DEFAULT_LANGUAGE))
        refresh_flag_index()

        self.page = None
        self.page_key = None
        self.leave_guard = None          # callable that returns False if leaving the page should be cancelled
        self.nav_buttons = {}
        self.status_after_id = None
        self.refresh_after_id = None
        self.card_widgets = []
        self.card_columns = 0
        self.filters_visible = False
        self.current_detail_id = None
        self.history = []
        self.current_page = None
        self.page_scrollable = None

        self.button_font = tkFont.Font(family="Arial", size=9, weight="bold")
        self._configure_styles()
        self._create_state_variables()
        self.create_widgets()
        bind_global_mousewheel(root)

        self.show_overview()
        if self.store.load_warning:
            messagebox.showwarning("Data File Problem", self.store.load_warning)
        if language_issues:
            report_language_issues(language_issues)

    # --- Widget Setup ---
    def _configure_styles(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("TCombobox", fieldbackground="white", background=WINDOW_BACKGROUND_COLOR)

    def _create_state_variables(self):
        config = self.store.config
        self.search_var = tk.StringVar()
        self.verdict_filter_var = tk.StringVar(value="All")
        self.country_filter_var = tk.StringVar(value="All")
        self.population_min_var = tk.StringVar()
        self.population_max_var = tk.StringVar()
        self.has_images_var = tk.BooleanVar(value=False)
        self.min_rating_vars = {key: tk.StringVar(value="0") for key in RATING_KEYS}

        self.language_var = tk.StringVar(value=LANGUAGE.current)
        sort_key = config.get("sort_key")
        self.sort_var = tk.StringVar(value=sort_key if sort_key in SORT_KEYS else "date_added")
        self.descending_var = tk.BooleanVar(value=bool(config.get("sort_descending", True)))

        watched = [
            self.search_var, self.verdict_filter_var, self.country_filter_var, self.population_min_var,
            self.population_max_var, self.has_images_var, self.sort_var, self.descending_var,
            *self.min_rating_vars.values(),
        ]
        for variable in watched:
            variable.trace_add("write", self._schedule_overview_refresh)

    def create_widgets(self):
        self._build_status_bar()
        self._build_top_bar()

        self.content_frame = tk.Frame(self.root, bg=WINDOW_BACKGROUND_COLOR)
        self.content_frame.pack(
            side="top", fill="both", expand=True, padx=BOX_EXTERNAL_PADDING, pady=BOX_EXTERNAL_PADDING
        )

    def _build_status_bar(self):
        bottom_frame = tk.Frame(self.root, bg=WINDOW_BACKGROUND_COLOR)
        bottom_frame.pack(side="bottom", fill="x", padx=BOX_EXTERNAL_PADDING, pady=(0, BOX_EXTERNAL_PADDING))
        self.status_label = tk.Label(
            bottom_frame, text="", bg=WINDOW_BACKGROUND_COLOR, fg=HINT_COLOR, font=FONT_HINT, anchor="w",
        )
        self.status_label.pack(side="left", fill="x", expand=True)

    def _build_top_bar(self):
        top_bar = tk.Frame(
            self.root, bg=WINDOW_BACKGROUND_COLOR,
            highlightbackground=GROUP_BORDER_COLOR, highlightthickness=BOX_BORDER_THICKNESS,
        )
        top_bar.pack(side="top", fill="x", padx=BOX_EXTERNAL_PADDING, pady=(BOX_EXTERNAL_PADDING, 0))

        button_options = {"font": self.button_font, "padx": 14, "pady": 3, "highlightthickness": 1}
        nav_items = (
            ("overview", t("nav.overview"), self.show_overview),
            ("new_entry", t("nav.new_entry"), self.show_new_entry),
            ("profile", t("nav.profile"), self.show_profile),
        )
        for position, (key, text, command) in enumerate(nav_items):
            button = Button(top_bar, text=text, command=command, **button_options)
            button.pack(side="left", padx=(8 if position == 0 else 6, 0), pady=6)
            self.nav_buttons[key] = button

        # A normal button that opens the menu, so it has exactly the same size as the other buttons
        self.settings_button = Button(top_bar, text="⚙ " + t("nav.settings") + " \u25BE", command=self._show_settings_menu, **button_options)
        self.settings_menu = tk.Menu(self.root, tearoff=0)
        self.language_menu = tk.Menu(self.settings_menu, tearoff=0)
        self.settings_button.pack(side="right", padx=8, pady=6)

    def _populate_settings_menu(self):
        menu = self.settings_menu
        menu.delete(0, "end")
        menu.add_command(label=t("menu.export_with_images"), command=lambda: self.export_data(include_images=True))
        menu.add_command(label=t("menu.export_without_images"), command=lambda: self.export_data(include_images=False))
        menu.add_command(label=t("menu.export_images"), command=self.export_images)
        menu.add_separator()
        menu.add_command(label=t("menu.import_data"), command=self.import_data)
        menu.add_command(label=t("menu.import_images"), command=self.import_images)
        menu.add_separator()
        menu.add_command(label=t("menu.import_icons"), command=self.import_country_icons)
        menu.add_command(label=t("menu.icon_requirements"), command=self.show_icon_requirements)
        menu.add_separator()
        menu.add_command(label=t("menu.open_flags"), command=lambda: open_folder(FLAGS_DIR))
        menu.add_command(label=t("menu.open_data"), command=lambda: open_folder(DOCUMENTS_DIR))
        menu.add_separator()
        menu.add_cascade(label=t("menu.language"), menu=self.language_menu)

    def _update_top_bar_texts(self):
        for key, button in self.nav_buttons.items():
            button.configure(text=t("nav." + key))
        self.settings_button.configure(text="⚙ " + t("nav.settings") + " \u25BE")

    def _populate_language_menu(self):
        self.language_var.set(LANGUAGE.current)
        self.language_menu.delete(0, "end")
        for name in LANGUAGE.names():
            self.language_menu.add_radiobutton(
                label=name, variable=self.language_var, value=name, command=lambda n=name: self.change_language(n),
            )

    def _check_language_file(self):
        changed, issues = LANGUAGE.reload_if_changed()
        if changed:
            LANGUAGE.set_language(self.store.config.get("language", DEFAULT_LANGUAGE))
            self._update_top_bar_texts()
            if issues:
                report_language_issues(issues)
        self._populate_language_menu()

    def change_language(self, name):
        if name == LANGUAGE.current:
            return
        if not self.confirm_page_leave():
            self.language_var.set(LANGUAGE.current)
            return
        LANGUAGE.set_language(name)
        self.store.config["language"] = name
        self.store.save_config()
        self._update_top_bar_texts()
        self.status_label.configure(text="")
        if self.current_page is not None:
            self.current_page["restore"]()

    def _show_settings_menu(self):
        self._check_language_file()
        self._populate_settings_menu()
        x = self.settings_button.winfo_rootx()
        y = self.settings_button.winfo_rooty() + self.settings_button.winfo_height()
        try:
            self.settings_menu.tk_popup(x, y)
        finally:
            self.settings_menu.grab_release()

    # --- Navigation ---
    def show_page(self, page_key, builder, nav_key, *args):
        if self.leave_guard is not None and not self.leave_guard():
            return False
        self._destroy_page()
        refresh_flag_index()

        self.page_key = page_key
        self.page = tk.Frame(self.content_frame, bg=WINDOW_BACKGROUND_COLOR)
        self.page.pack(fill="both", expand=True)
        self._highlight_nav(nav_key)
        builder(self.page, *args)
        if self.page_key == page_key:
            self.current_page = {
                "nav_key": nav_key,
                "restore": lambda: self.show_page(page_key, builder, nav_key, *args),
            }
        return True

    def _destroy_page(self):
        if self.refresh_after_id is not None:
            self.root.after_cancel(self.refresh_after_id)
            self.refresh_after_id = None
        if self.page is not None:
            self.page.destroy()
            self.page = None
        self.leave_guard = None
        self.page_scrollable = None
        self.card_widgets = []
        self.card_columns = 0

    def _highlight_nav(self, active_key):
        for key, button in self.nav_buttons.items():
            if key == active_key:
                button.configure(bg=ACTIVE_NAV_COLOR, relief="sunken")
            else:
                button.configure(bg=WINDOW_BACKGROUND_COLOR, relief="raised")

    def confirm_page_leave(self):
        if self.leave_guard is not None:
            if not self.leave_guard():
                return False
            self.leave_guard = None
        return True

    def show_overview(self):
        shown = self.show_page("overview", self._build_overview_page, "overview")
        if shown:
            self.history.clear()
        return shown

    def show_new_entry(self, prefill_city=""):
        shown = self.show_page("form", self._build_form_page, "new_entry", None, prefill_city)
        if shown:
            self.history.clear()
        return shown

    def show_edit_entry(self, entry_id):
        return self.show_page("form", self._build_form_page, None, entry_id, "")

    def show_entry_detail(self, entry_id, nav_key=None):
        if nav_key is None:
            nav_key = self.history[-1]["nav_key"] if self.history else "overview"
        return self.show_page("detail", self._build_detail_page, nav_key, entry_id)

    def show_profile(self):
        shown = self.show_page("profile", self._build_profile_page, "profile")
        if shown:
            self.history.clear()
        return shown

    def show_wishlist(self):
        return self.show_page("wishlist", self._build_wishlist_page, "profile")

    def show_ranking(self):
        return self.show_page("ranking", self._build_ranking_page, "profile")

    # --- Navigation History ---
    def _open_with_history(self, show_function, *args):
        origin = self.current_page
        scroll_fraction = self._current_scroll_fraction()
        if show_function(*args) and origin is not None:
            self.history.append({**origin, "scroll": scroll_fraction})

    def open_entry_detail(self, entry_id):
        origin_nav_key = self.current_page["nav_key"] if self.current_page else "overview"
        self._open_with_history(self.show_entry_detail, entry_id, origin_nav_key)

    def open_wishlist(self):
        self._open_with_history(self.show_wishlist)

    def open_ranking(self):
        self._open_with_history(self.show_ranking)

    def go_back(self, fallback):
        if not self.history:
            fallback()
            return
        previous = self.history.pop()
        if previous["restore"]():
            if previous.get("scroll"):
                self.root.after(150, lambda: self._restore_scroll(previous["scroll"]))
        else:
            self.history.append(previous)

    def _current_scroll_fraction(self):
        if self.page_scrollable is None:
            return 0.0
        try:
            return self.page_scrollable.canvas.yview()[0]
        except tk.TclError:
            return 0.0

    def _restore_scroll(self, fraction):
        if self.page_scrollable is None:
            return
        try:
            self.page_scrollable.canvas.yview_moveto(fraction)
        except tk.TclError:
            pass

    def set_status(self, message, color=HINT_COLOR):
        self.status_label.configure(text=message, fg=color)
        if self.status_after_id is not None:
            self.root.after_cancel(self.status_after_id)
        self.status_after_id = self.root.after(6000, lambda: self.status_label.configure(text=""))

    def _dialog_dir(self, key):
        folder = self.store.config.get("last_dirs", {}).get(key, "")
        return folder if folder and os.path.isdir(folder) else os.path.expanduser("~")

    def _remember_dir(self, key, folder):
        self.store.config.setdefault("last_dirs", {})[key] = folder
        self.store.save_config()

    # --- Overview Page ---
    def _build_overview_page(self, page):
        # --- Search Bar ---
        search_box = tk.Frame(
            page, bg=WINDOW_BACKGROUND_COLOR,
            highlightbackground=GROUP_BORDER_COLOR, highlightthickness=BOX_BORDER_THICKNESS,
        )
        search_box.pack(fill="x")
        row = tk.Frame(search_box, bg=WINDOW_BACKGROUND_COLOR)
        row.pack(fill="x", padx=8, pady=8)

        tk.Label(row, text=t("overview.search"), bg=WINDOW_BACKGROUND_COLOR, font=FONT_BOLD).pack(side="left")
        tk.Entry(row, textvariable=self.search_var, width=28).pack(side="left", padx=(6, 2))
        Button(row, text="\u2715", width=2, command=lambda: self.search_var.set("")).pack(side="left")

        self.filter_toggle_button = Button(row, width=12, command=self._toggle_filters)
        self.filter_toggle_button.pack(side="left", padx=(10, 0))

        tk.Label(row, text=t("common.sort_by"), bg=WINDOW_BACKGROUND_COLOR, font=FONT_BOLD).pack(side="left", padx=(14, 4))
        sort_combo = create_choice_combobox(
            row, [(key, sort_label(key)) for key in SORT_KEYS], self.sort_var, on_select=self._on_sort_changed,
        )
        sort_combo.pack(side="left")
        self.direction_button = Button(row, width=13, command=self._toggle_direction)
        self.direction_button.pack(side="left", padx=(4, 0))

        self.result_label = tk.Label(row, bg=WINDOW_BACKGROUND_COLOR, fg=HINT_COLOR, font=FONT_HINT)
        self.result_label.pack(side="right")

        # --- Filter Panel ---
        self.filter_panel = self._build_filter_panel(page)
        if self.filters_visible:
            self.filter_panel.pack(fill="x", pady=(6, 0))

        # --- Cards Area ---
        self.cards_scroll = ScrollableFrame(page)
        self.cards_scroll.pack(fill="both", expand=True, pady=(8, 0))
        self.page_scrollable = self.cards_scroll
        self.cards_scroll.canvas.bind("<Configure>", lambda _event: self._layout_cards(), add="+")

        self._refresh_overview()

    def _build_filter_panel(self, parent):
        panel = tk.Frame(
            parent, bg=WINDOW_BACKGROUND_COLOR,
            highlightbackground=GROUP_BORDER_COLOR, highlightthickness=BOX_BORDER_THICKNESS,
        )
        inner = tk.Frame(panel, bg=WINDOW_BACKGROUND_COLOR)
        inner.pack(fill="x", padx=8, pady=8)

        def label(master, text):
            return tk.Label(master, text=text, bg=WINDOW_BACKGROUND_COLOR, font=FONT_BOLD)

        first_row = tk.Frame(inner, bg=WINDOW_BACKGROUND_COLOR)
        first_row.pack(fill="x")

        label(first_row, t("filter.verdict")).pack(side="left")
        create_choice_combobox(
            first_row, [("All", t("common.all")), *[(verdict, verdict_label(verdict)) for verdict in VERDICTS]],
            self.verdict_filter_var,
        ).pack(side="left", padx=(4, 14))

        countries = sorted({entry["country"] for entry in self.store.entries if entry["country"]})
        if self.country_filter_var.get() not in ["All", *countries]:
            self.country_filter_var.set("All")
        label(first_row, t("filter.country")).pack(side="left")
        create_choice_combobox(
            first_row, [("All", t("common.all")), *[(code, code) for code in countries]], self.country_filter_var,
        ).pack(side="left", padx=(4, 14))

        label(first_row, t("filter.population")).pack(side="left")
        tk.Entry(first_row, textvariable=self.population_min_var, width=11).pack(side="left", padx=(4, 2))
        label(first_row, t("filter.to")).pack(side="left")
        tk.Entry(first_row, textvariable=self.population_max_var, width=11).pack(side="left", padx=(2, 14))

        tk.Checkbutton(
            first_row, text=t("filter.has_images"), variable=self.has_images_var, bg=WINDOW_BACKGROUND_COLOR,
            activebackground=WINDOW_BACKGROUND_COLOR,
        ).pack(side="left")
        Button(first_row, text=t("filter.reset"), width=12, command=self._reset_filters).pack(side="right")

        ratings_row = tk.Frame(inner, bg=WINDOW_BACKGROUND_COLOR)
        ratings_row.pack(fill="x", pady=(8, 0))
        label(ratings_row, t("filter.min_rating")).grid(row=0, column=0, sticky="nw", padx=(0, 10), pady=2)
        for index, key in enumerate(RATING_KEYS):
            grid_row = index // 4
            grid_column = 1 + (index % 4) * 2
            tk.Label(ratings_row, text=rating_label(key), bg=WINDOW_BACKGROUND_COLOR, font=FONT_NORMAL).grid(
                row=grid_row, column=grid_column, sticky="e", pady=2
            )
            tk.Spinbox(
                ratings_row, from_=0, to=MAX_RATING, width=3, textvariable=self.min_rating_vars[key],
            ).grid(row=grid_row, column=grid_column + 1, sticky="w", padx=(3, 16), pady=2)
        return panel

    def _toggle_filters(self):
        self.filters_visible = not self.filters_visible
        if self.filters_visible:
            self.filter_panel.pack(fill="x", pady=(6, 0), before=self.cards_scroll)
        else:
            self.filter_panel.pack_forget()
        self._update_filter_button_text()

    def _reset_filters(self):
        self.verdict_filter_var.set("All")
        self.country_filter_var.set("All")
        self.population_min_var.set("")
        self.population_max_var.set("")
        self.has_images_var.set(False)
        for variable in self.min_rating_vars.values():
            variable.set("0")

    def _on_sort_changed(self, _event=None):
        # Names default to A-Z, everything else to highest/newest first
        self.descending_var.set(self.sort_var.get() not in NAME_SORT_KEYS)
        self._save_sort_config()

    def _toggle_direction(self):
        self.descending_var.set(not self.descending_var.get())
        self._save_sort_config()

    def _save_sort_config(self):
        self.store.config["sort_key"] = self.sort_var.get()
        self.store.config["sort_descending"] = self.descending_var.get()
        self.store.save_config()

    def _read_int(self, variable, default=0):
        try:
            return int(variable.get())
        except (ValueError, tk.TclError):
            return default

    def _active_filter_count(self):
        count = 0
        count += self.verdict_filter_var.get() != "All"
        count += self.country_filter_var.get() != "All"
        count += parse_population(self.population_min_var.get()) is not None
        count += parse_population(self.population_max_var.get()) is not None
        count += bool(self.has_images_var.get())
        count += sum(1 for variable in self.min_rating_vars.values() if self._read_int(variable) > 0)
        return count

    def _update_filter_button_text(self):
        active = self._active_filter_count()
        arrow = "\u25B2" if self.filters_visible else "\u25BC"
        suffix = f" ({active})" if active else ""
        self.filter_toggle_button.configure(text=f"{t('filter.toggle')}{suffix} {arrow}")

    def _search_text(self, entry):
        parts = [
            entry["city"], entry["country"], entry["category"], entry["review"], entry["short_review"],
            entry["quote"], str(entry["population"]), format_population(entry["population"]), entry["created"][:10],
            entry["last_visited"],
        ]
        return " ".join(parts).lower()

    def _get_filtered_entries(self):
        tokens = self.search_var.get().lower().split()
        verdict = self.verdict_filter_var.get()
        country = self.country_filter_var.get()
        population_min = parse_population(self.population_min_var.get())
        population_max = parse_population(self.population_max_var.get())
        minimums = {key: self._read_int(variable) for key, variable in self.min_rating_vars.items()}

        result = []
        for entry in self.store.entries:
            if verdict != "All" and entry["category"] != verdict:
                continue
            if country != "All" and entry["country"] != country:
                continue
            if population_min is not None and entry["population"] < population_min:
                continue
            if population_max is not None and entry["population"] > population_max:
                continue
            if self.has_images_var.get() and not existing_image_paths(entry):
                continue
            if any(entry["ratings"][key] < minimum for key, minimum in minimums.items()):
                continue
            if tokens:
                haystack = self._search_text(entry)
                if not all(token in haystack for token in tokens):
                    continue
            result.append(entry)

        sort_key = self.sort_var.get()
        if sort_key == "city_name":
            key_function = lambda entry: entry["city"].lower()
        elif sort_key == "country":
            key_function = lambda entry: (entry["country"], entry["city"].lower())
        elif sort_key == "population":
            key_function = lambda entry: entry["population"]
        elif sort_key == "average_rating":
            key_function = average_rating
        elif sort_key == "last_visited":
            key_function = lambda entry: entry["last_visited"]
        elif sort_key in RATING_KEYS:
            key_function = lambda entry: entry["ratings"][sort_key]
        else:
            key_function = lambda entry: entry["created"]

        # Newest first as the base order, so ties always show the most recent entry first
        result.sort(key=lambda entry: entry["created"], reverse=True)
        if sort_key == "last_visited":
            # Entries without a visit date always come last, whatever the direction
            dated = [entry for entry in result if entry["last_visited"]]
            undated = [entry for entry in result if not entry["last_visited"]]
            dated.sort(key=key_function, reverse=self.descending_var.get())
            return dated + undated
        result.sort(key=key_function, reverse=self.descending_var.get())
        return result

    def _schedule_overview_refresh(self, *_args):
        if self.page_key != "overview":
            return
        if self.refresh_after_id is not None:
            self.root.after_cancel(self.refresh_after_id)
        self.refresh_after_id = self.root.after(200, self._refresh_overview)

    def _refresh_overview(self):
        self.refresh_after_id = None
        if self.page_key != "overview" or not self.cards_scroll.winfo_exists():
            return

        entries = self._get_filtered_entries()
        total = len(self.store.entries)
        self.result_label.configure(text=t("overview.showing", shown=len(entries), total=total))
        self.direction_button.configure(text="\u25BC " + t("overview.descending") if self.descending_var.get() else "\u25B2 " + t("overview.ascending"))
        self._update_filter_button_text()

        inner = self.cards_scroll.inner
        for widget in inner.winfo_children():
            widget.destroy()
        self.card_widgets = []
        self.card_columns = 0

        if not entries:
            message = (
                t("overview.empty")
                if total == 0 else t("overview.no_matches")
            )
            tk.Label(
                inner, text=message, bg=WINDOW_BACKGROUND_COLOR, fg=HINT_COLOR, font=FONT_NORMAL,
            ).grid(row=0, column=0, padx=20, pady=40)
            self.cards_scroll.canvas.yview_moveto(0)
            return

        for entry in entries:
            self.card_widgets.append(self._create_entry_card(inner, entry))
        self._layout_cards()
        self.cards_scroll.canvas.yview_moveto(0)

    def _layout_cards(self):
        if not self.card_widgets:
            return
        inner = self.cards_scroll.inner
        width = self.cards_scroll.canvas.winfo_width()
        columns = max(1, width // (CARD_WIDTH + CARD_GAP))
        if columns == self.card_columns:
            return

        for column in range(max(columns, self.card_columns)):
            if column < columns:
                inner.grid_columnconfigure(column, weight=1, uniform="cards")
            else:
                inner.grid_columnconfigure(column, weight=0, uniform="")
        for card in self.card_widgets:
            card.grid_forget()
        for index, card in enumerate(self.card_widgets):
            card.grid(
                row=index // columns, column=index % columns,
                padx=CARD_GAP // 2, pady=CARD_GAP // 2, sticky="ns",
            )
        self.card_columns = columns

    def _create_entry_card(self, parent, entry):
        card = tk.Frame(
            parent, bg=CARD_BACKGROUND_COLOR, highlightbackground=GROUP_BORDER_COLOR, highlightthickness=1,
        )
        body = tk.Frame(card, bg=CARD_BACKGROUND_COLOR)
        body.pack(fill="both", expand=True, padx=8, pady=8)

        header = tk.Frame(body, bg=CARD_BACKGROUND_COLOR)
        header.pack(fill="x")
        create_flag_label(header, entry["country"], height=18, bg=CARD_BACKGROUND_COLOR).pack(
            side="right", padx=(6, 0)
        )
        tk.Label(
            header, text=entry["city"], font=FONT_CARD_TITLE, bg=CARD_BACKGROUND_COLOR, anchor="w",
            justify="left", wraplength=CARD_PHOTO_SIZE[0] - 60,
        ).pack(side="left", fill="x", expand=True)

        photo_frame = tk.Frame(body, width=CARD_PHOTO_SIZE[0], height=CARD_PHOTO_SIZE[1], bg=PLACEHOLDER_COLOR)
        photo_frame.pack(pady=6)
        photo_frame.pack_propagate(False)
        photo = None
        image_paths = existing_image_paths(entry)
        if image_paths:
            photo = load_photo(image_paths[0], CARD_PHOTO_SIZE, "cover")
        if photo is not None:
            photo_label = tk.Label(photo_frame, image=photo, bd=0, bg=PLACEHOLDER_COLOR)
            photo_label.image = photo
            photo_label.pack(expand=True)
        else:
            tk.Label(photo_frame, text=t("card.no_photo"), bg=PLACEHOLDER_COLOR, fg=MUTED_TEXT_COLOR).pack(expand=True)

        create_verdict_badge(body, entry["category"]).pack(anchor="w")
        tk.Label(
            body, text=entry["short_review"] or "\u2014", bg=CARD_BACKGROUND_COLOR, fg="#333333",
            font=FONT_NORMAL, anchor="w", justify="left", wraplength=CARD_PHOTO_SIZE[0],
        ).pack(fill="x", pady=(6, 0))

        make_clickable(card, lambda entry_id=entry["id"]: self.open_entry_detail(entry_id))
        return card

    # --- Rating Card Page ---
    def _build_detail_page(self, page, entry_id):
        entry = self.store.get_entry(entry_id)
        if entry is None:
            self.show_overview()
            return
        self.current_detail_id = entry_id

        # --- Header Buttons ---
        header = tk.Frame(page, bg=WINDOW_BACKGROUND_COLOR)
        header.pack(fill="x", pady=(0, 8))
        create_back_button(header, lambda: self.go_back(self.show_overview)).pack(side="left")
        Button(
            header, text=t("detail.delete"), font=self.button_font, fg=DANGER_COLOR, width=14,
            command=lambda: self._delete_entry(entry_id),
        ).pack(side="right")
        Button(
            header, text=t("detail.edit"), font=self.button_font, width=14,
            command=lambda: self.show_edit_entry(entry_id),
        ).pack(side="right", padx=(0, 8))

        scroll = ScrollableFrame(page)
        scroll.pack(fill="both", expand=True)
        body = scroll.inner

        # --- Title Box ---
        title_box, title_body = create_box(body)
        title_box.pack(fill="x", pady=(0, 10))
        title_row = tk.Frame(title_body, bg=WINDOW_BACKGROUND_COLOR)
        title_row.pack(fill="x")
        create_flag_label(title_row, entry["country"], height=34).pack(side="left", padx=(0, 10))
        tk.Label(
            title_row, text=entry["city"], font=(FONT_FAMILY, 20, "bold"), bg=WINDOW_BACKGROUND_COLOR,
        ).pack(side="left")
        create_verdict_badge(title_row, entry["category"]).pack(side="left", padx=12)

        last_visited = entry["last_visited"] or "\u2014"
        details_row = tk.Frame(title_body, bg=WINDOW_BACKGROUND_COLOR)
        details_row.pack(fill="x", pady=(4, 0))
        details = "    \u00B7    ".join([
            t("detail.population", value=format_population(entry["population"])),
            t("detail.average", value=f"{average_rating(entry):.1f}", max=MAX_RATING),
            t("detail.last_visited", value=last_visited),
        ])
        tk.Label(details_row, text=details, bg=WINDOW_BACKGROUND_COLOR, fg=MUTED_TEXT_COLOR, font=FONT_NORMAL).pack(side="left")
        tk.Label(
            details_row, text=t("detail.added", value=entry["created"][:10]), bg=WINDOW_BACKGROUND_COLOR, fg=MUTED_TEXT_COLOR,
            font=FONT_NORMAL,
        ).pack(side="right")

        columns = tk.Frame(body, bg=WINDOW_BACKGROUND_COLOR)
        columns.pack(fill="both", expand=True)
        columns.grid_columnconfigure(0, weight=0)
        columns.grid_columnconfigure(1, weight=1)

        # --- Gallery Box ---
        image_paths = [
            os.path.join(IMAGES_DIR, name) for name in entry["images"]
            if os.path.isfile(os.path.join(IMAGES_DIR, name))
        ]
        gallery_box, gallery_body = create_box(columns, t("detail.gallery"))
        gallery_box.grid(row=0, column=0, sticky="nw", padx=(0, 10))
        GalleryViewer(
            gallery_body, image_paths,
            on_image_click=lambda index: self._open_image_popup(image_paths, index),
        ).pack()
        tk.Label(
            gallery_body, text=t("detail.enlarge_hint") if image_paths else "", height=1,
            bg=WINDOW_BACKGROUND_COLOR, fg=HINT_COLOR, font=FONT_HINT, anchor="w",
        ).pack(fill="x", pady=(4, 0))

        right = tk.Frame(columns, bg=WINDOW_BACKGROUND_COLOR)
        right.grid(row=0, column=1, sticky="new")

        # --- Ratings Box ---
        ratings_box, ratings_body = create_box(right, t("section.ratings"))
        ratings_box.pack(fill="x", pady=(0, 10))
        label_width = max(20, *(len(rating_label(key)) for key in RATING_KEYS))
        for row, key in enumerate(RATING_KEYS):
            tk.Label(
                ratings_body, text=rating_label(key), bg=WINDOW_BACKGROUND_COLOR, anchor="w", width=label_width,
                font=FONT_NORMAL,
            ).grid(row=row, column=0, sticky="w", pady=2)
            StarRating(ratings_body, value=entry["ratings"][key], readonly=True).grid(
                row=row, column=1, sticky="w", padx=(8, 0)
            )

        # --- Review Box ---
        review_box, review_body = create_box(right, t("detail.review"))
        review_box.pack(fill="x", pady=(0, 10))
        review_text = entry["review"] or t("detail.no_review")
        tk.Label(
            review_body, text=review_text, bg=WINDOW_BACKGROUND_COLOR, justify="left", anchor="w",
            wraplength=480, font=FONT_NORMAL, fg="#222222" if entry["review"] else MUTED_TEXT_COLOR,
        ).pack(fill="x")

        # --- Quote Box ---
        if entry["quote"]:
            quote_box, quote_body = create_box(right, t("section.quote"))
            quote_box.pack(fill="x", pady=(0, 10))
            tk.Label(
                quote_body, text=entry["quote"], bg=WINDOW_BACKGROUND_COLOR, justify="left", anchor="w",
                wraplength=480, font=FONT_ITALIC,
            ).pack(fill="x")

    def _delete_entry(self, entry_id):
        entry = self.store.get_entry(entry_id)
        if entry is None:
            return
        if not messagebox.askyesno(
            t("detail.delete"),
            t("detail.delete_confirm", city=entry["city"]),
        ):
            return
        self.store.delete_entry(entry_id)
        self.set_status(t("detail.deleted", city=entry["city"]))
        self.go_back(self.show_overview)

    def _open_image_popup(self, image_paths, index):
        popup = tk.Toplevel(self.root)
        popup.title(t("detail.gallery"))
        popup.configure(bg=WINDOW_BACKGROUND_COLOR)
        screen_width = popup.winfo_screenwidth()
        screen_height = popup.winfo_screenheight()
        windowed_size = (int(screen_width * 0.75), int(screen_height * 0.62))
        state = {"fullscreen": False}

        def toggle_fullscreen(_event=None):
            state["fullscreen"] = not state["fullscreen"]
            popup.attributes("-fullscreen", state["fullscreen"])
            if state["fullscreen"]:
                margin = BOX_EXTERNAL_PADDING * 2
                size = (screen_width - margin, screen_height - viewer.extra_height() - margin)
                viewer.set_view_size((max(size[0], 200), max(size[1], 200)))
            else:
                popup.geometry("")
                viewer.set_view_size(windowed_size)
                center_popup(popup, self.root)
            if viewer.fullscreen_button is not None:
                viewer.fullscreen_button.configure(
                    text=t("gallery.exit_fullscreen") if state["fullscreen"] else t("gallery.fullscreen")
                )

        def on_escape(_event=None):
            if state["fullscreen"]:
                toggle_fullscreen()
            else:
                popup.destroy()

        viewer = GalleryViewer(
            popup, image_paths, view_size=windowed_size, start_index=index,
            on_toggle_fullscreen=toggle_fullscreen, zoomable=True,
        )
        viewer.pack(expand=True, padx=BOX_EXTERNAL_PADDING, pady=BOX_EXTERNAL_PADDING)
        popup.bind("<Escape>", on_escape)
        popup.bind("<F11>", toggle_fullscreen)
        popup.bind("<f>", toggle_fullscreen)

        def on_arrow(step_x, step_y):
            if viewer.is_zoomed():
                viewer.pan(step_x, step_y)
            elif step_x < 0:
                viewer.show_previous()
            elif step_x > 0:
                viewer.show_next()

        popup.bind("<Left>", lambda _event: on_arrow(-1, 0))
        popup.bind("<Right>", lambda _event: on_arrow(1, 0))
        popup.bind("<Up>", lambda _event: on_arrow(0, -1))
        popup.bind("<Down>", lambda _event: on_arrow(0, 1))
        center_popup(popup, self.root)
        popup.focus_set()

    # --- New Entry / Edit Page ---
    def _build_form_page(self, page, entry_id, prefill_city):
        existing = self.store.get_entry(entry_id) if entry_id else None
        self.form_entry_id = existing["id"] if existing else None
        self.form_old_images = list(existing["images"]) if existing else []

        self.form_city_var = tk.StringVar(value=existing["city"] if existing else prefill_city)
        self.form_country_var = tk.StringVar(value=existing["country"] if existing else "")
        self.form_country_name_var = tk.StringVar(
            value=COUNTRY_NAMES.get(existing["country"], "") if existing else ""
        )
        self.form_country_suggestions = []
        self.form_overlay_parent = None
        self._country_syncing = False   # True while the name field is updating the code field
        self.form_population_var = tk.StringVar(
            value=str(existing["population"]) if existing and existing["population"] else ""
        )
        self.form_category_var = tk.StringVar(value=existing["category"] if existing else "")
        self.form_last_visited_var = tk.StringVar(value=existing.get("last_visited", "") if existing else "")
        self.form_images = []
        if existing:
            self.form_images = [
                os.path.join(IMAGES_DIR, name) for name in existing["images"]
                if os.path.isfile(os.path.join(IMAGES_DIR, name))
            ]

        # --- Form Header ---
        header = tk.Frame(page, bg=WINDOW_BACKGROUND_COLOR)
        header.pack(fill="x", pady=(0, 8))
        title = t("form.title_edit", city=existing["city"]) if existing else t("form.title_new")
        tk.Label(header, text=title, font=FONT_TITLE, bg=WINDOW_BACKGROUND_COLOR).pack(side="left")

        if existing:
            Button(
                header, text=t("common.cancel"), font=self.button_font, fg=DANGER_COLOR, width=14,
                command=lambda: self.show_entry_detail(existing["id"]),
            ).pack(side="right")
        else:
            Button(
                header, text=t("form.clear"), font=self.button_font, fg=DANGER_COLOR, width=14,
                command=self._clear_form,
            ).pack(side="right")
        Button(
            header, text=t("form.save_changes") if existing else t("form.save_entry"), font=self.button_font, fg=GO_COLOR,
            width=14, command=self._save_form,
        ).pack(side="right", padx=(0, 8))

        scroll = ScrollableFrame(page)
        scroll.pack(fill="both", expand=True)
        form = scroll.inner
        self.form_overlay_parent = form
        form.grid_columnconfigure(0, weight=1, uniform="form")
        form.grid_columnconfigure(1, weight=1, uniform="form")

        left = tk.Frame(form, bg=WINDOW_BACKGROUND_COLOR)
        left.grid(row=0, column=0, sticky="new", padx=(0, 6))
        right = tk.Frame(form, bg=WINDOW_BACKGROUND_COLOR)
        right.grid(row=0, column=1, sticky="new", padx=(6, 0))

        self._build_form_place_box(left)
        self._build_form_ratings_box(left, existing)
        self._build_form_category_box(left)
        self._build_form_last_visited_box(left)
        self._build_form_images_box(right)
        self._build_form_reviews_box(right, existing)

        self._update_form_average()
        self.form_snapshot = self._form_snapshot()
        self.leave_guard = self._confirm_leave_form

    def _build_form_place_box(self, parent):
        box, body = create_box(parent, t("form.place"))
        box.pack(fill="x", pady=(0, 10))
        body.grid_columnconfigure(1, weight=1)

        def label(row, text, help_text=None, required=False):
            holder = tk.Frame(body, bg=WINDOW_BACKGROUND_COLOR)
            holder.grid(row=row, column=0, sticky="w", pady=3)
            tk.Label(holder, text=text, bg=WINDOW_BACKGROUND_COLOR, anchor="w", font=FONT_NORMAL).pack(side="left")
            if required:
                create_required_label(holder).pack(side="left", padx=(6, 0))
            if help_text:
                create_help_icon(holder, help_text).pack(side="left", padx=(6, 0))

        label(0, t("form.city"), required=True)
        tk.Entry(body, textvariable=self.form_city_var).grid(row=0, column=1, sticky="ew", padx=(10, 0))

        # --- Country Name (with suggestions) ---
        label(
            1, t("form.country"),
            help_text=t("help.country")
                      ,
        )
        self.form_country_entry = tk.Entry(body, textvariable=self.form_country_name_var)
        self.form_country_entry.grid(row=1, column=1, sticky="ew", padx=(10, 0))
        self.form_country_entry.bind("<KeyRelease>", self._on_country_name_key)
        self.form_country_entry.bind("<Down>", self._focus_country_suggestions)
        self.form_country_entry.bind("<Return>", self._accept_first_country_suggestion)
        self.form_country_entry.bind("<Escape>", lambda _event: self._hide_country_suggestions())
        self.form_country_entry.bind("<FocusOut>", lambda _event: self.root.after(150, self._hide_suggestions_if_unfocused))

        # The list is a child of the whole form and placed on top of it, so it overlays the fields below
        self.form_country_list = tk.Listbox(
            self.form_overlay_parent, height=5, exportselection=False, font=FONT_NORMAL, activestyle="none",
            relief="solid", bd=1,
        )
        self.form_country_list.bind("<ButtonRelease-1>", self._pick_country_from_click)
        self.form_country_list.bind("<Return>", self._pick_country_from_key)
        self.form_country_list.bind("<Escape>", lambda _event: self._hide_country_suggestions())
        self.form_country_list.bind("<FocusOut>", lambda _event: self.root.after(150, self._hide_suggestions_if_unfocused))

        # --- Country Code (validated) ---
        label(
            2, t("form.country_code"), required=True,
            help_text=t("help.country_code")
                      
                      ,
        )
        code_row = tk.Frame(body, bg=WINDOW_BACKGROUND_COLOR)
        code_row.grid(row=2, column=1, sticky="w", padx=(10, 0))
        tk.Entry(code_row, textvariable=self.form_country_var, width=4).pack(side="left")
        self.form_flag_holder = tk.Frame(code_row, bg=WINDOW_BACKGROUND_COLOR)
        self.form_flag_holder.pack(side="left", padx=(10, 0))
        self.form_country_status = tk.Label(code_row, bg=WINDOW_BACKGROUND_COLOR, font=FONT_BOLD)
        self.form_country_status.pack(side="left", padx=(8, 0))
        self.form_country_var.trace_add("write", self._on_country_changed)
        self._refresh_country_status()

        label(3, t("form.population"), required=True,
              help_text=t("help.population"))
        tk.Entry(body, textvariable=self.form_population_var).grid(row=3, column=1, sticky="ew", padx=(10, 0))

    def _on_country_changed(self, *_args):
        value = self.form_country_var.get()
        cleaned = normalize_country_code(value)[:2]
        if cleaned != value:
            self.form_country_var.set(cleaned)
            return
        if not self._country_syncing:
            self.form_country_name_var.set(COUNTRY_NAMES.get(cleaned, ""))
        self._refresh_country_status()

    def _refresh_country_status(self):
        for widget in self.form_flag_holder.winfo_children():
            widget.destroy()
        code = normalize_country_code(self.form_country_var.get())
        if is_valid_country_code(code):
            if get_flag_photo(code, 22) is not None:
                create_flag_label(self.form_flag_holder, code, height=22).pack()
            self.form_country_status.configure(text=f"\u2713 {COUNTRY_NAMES[code]}", fg=GO_COLOR)
        elif len(code) == 2:
            self.form_country_status.configure(text="\u2717 " + t("form.unknown_code"), fg=DANGER_COLOR)
        else:
            self.form_country_status.configure(text="")

    def _on_country_name_key(self, event):
        if event.keysym in ("Down", "Up", "Left", "Right", "Return", "Escape", "Tab",
                            "Shift_L", "Shift_R", "Control_L", "Control_R"):
            return
        query = self.form_country_name_var.get()
        self._country_syncing = True
        try:
            self.form_country_var.set(resolve_country_name(query) or "")
        finally:
            self._country_syncing = False
        self._show_country_suggestions(query)

    def _show_country_suggestions(self, query):
        results = search_countries(query) if len(query.strip()) >= 2 else []
        if len(results) == 1 and normalize_search_text(results[0][1]) == normalize_search_text(query):
            results = []
        self.form_country_suggestions = results
        self.form_country_list.delete(0, tk.END)
        if not results:
            self.form_country_list.place_forget()
            return

        for code, name in results:
            self.form_country_list.insert(tk.END, f"{name}  ({code})")
        entry = self.form_country_entry
        parent = self.form_overlay_parent
        entry.update_idletasks()
        x = entry.winfo_rootx() - parent.winfo_rootx()
        y = entry.winfo_rooty() - parent.winfo_rooty() + entry.winfo_height()
        self.form_country_list.configure(height=len(results))
        self.form_country_list.place(x=x, y=y, width=entry.winfo_width())
        self.form_country_list.lift()

    def _hide_country_suggestions(self):
        self.form_country_suggestions = []
        try:
            self.form_country_list.place_forget()
        except tk.TclError:
            pass

    def _hide_suggestions_if_unfocused(self):
        try:
            focused = self.root.focus_get()
        except (KeyError, tk.TclError):
            focused = None
        if focused is self.form_country_entry or focused is self.form_country_list:
            return
        self._hide_country_suggestions()

    def _select_country(self, index):
        if not 0 <= index < len(self.form_country_suggestions):
            return
        code, name = self.form_country_suggestions[index]
        self.form_country_var.set(code)
        self.form_country_name_var.set(name)
        self._hide_country_suggestions()
        self.form_country_entry.focus_set()
        self.form_country_entry.icursor(tk.END)

    def _pick_country_from_click(self, event):
        self._select_country(self.form_country_list.nearest(event.y))

    def _pick_country_from_key(self, _event):
        selection = self.form_country_list.curselection()
        if selection:
            self._select_country(selection[0])
        return "break"

    def _accept_first_country_suggestion(self, _event):
        if self.form_country_suggestions:
            self._select_country(0)
            return "break"
        return None

    def _focus_country_suggestions(self, _event):
        if self.form_country_suggestions:
            self.form_country_list.focus_set()
            self.form_country_list.selection_clear(0, tk.END)
            self.form_country_list.selection_set(0)
            self.form_country_list.activate(0)
            return "break"
        return None

    def _build_form_ratings_box(self, parent, existing):
        box, body = create_box(
            parent, t("section.ratings"),
            help_text=t("help.ratings", max=MAX_RATING),
        )
        box.pack(fill="x", pady=(0, 10))
        self.form_rating_widgets = {}
        label_width = max(19, *(len(rating_label(key)) for key in RATING_KEYS))
        for row, key in enumerate(RATING_KEYS):
            label_holder = tk.Frame(body, bg=WINDOW_BACKGROUND_COLOR)
            label_holder.grid(row=row, column=0, sticky="w", pady=2)
            tk.Label(
                label_holder, text=rating_label(key), bg=WINDOW_BACKGROUND_COLOR, anchor="w", width=label_width,
                font=FONT_NORMAL,
            ).pack(side="left")
            create_help_icon(label_holder, t("rating_help." + key)).pack(side="left", padx=(2, 0))
            stars = StarRating(
                body, value=existing["ratings"][key] if existing else 0, command=self._update_form_average,
            )
            stars.grid(row=row, column=1, sticky="w", padx=(8, 0))
            self.form_rating_widgets[key] = stars

        self.form_average_label = tk.Label(
            body, bg=WINDOW_BACKGROUND_COLOR, font=FONT_BOLD, fg=HINT_COLOR, anchor="w",
        )
        self.form_average_label.grid(row=len(RATING_KEYS), column=0, columnspan=2, sticky="w", pady=(6, 0))

    def _update_form_average(self):
        values = [widget.get() for widget in self.form_rating_widgets.values()]
        average = sum(values) / len(values) if values else 0
        self.form_average_label.configure(text=t("form.average", value=f"{average:.1f}", max=MAX_RATING))

    def _build_form_category_box(self, parent):
        box, body = create_box(parent, t("form.verdict"), required=True)
        box.pack(fill="x", pady=(0, 10))
        self.form_verdict_vars = {}
        for verdict in VERDICTS:
            variable = tk.BooleanVar(value=self.form_category_var.get() == verdict)
            self.form_verdict_vars[verdict] = variable
            tk.Checkbutton(
                body, text=verdict_label(verdict), variable=variable, command=lambda v=verdict: self._on_verdict_toggled(v),
                bg=WINDOW_BACKGROUND_COLOR, activebackground=WINDOW_BACKGROUND_COLOR, selectcolor="white",
                fg=VERDICT_COLORS[verdict], activeforeground=VERDICT_COLORS[verdict],
                font=(FONT_FAMILY, 10, "bold"),
            ).pack(side="left", padx=(0, 20))

    def _on_verdict_toggled(self, verdict):
        # Only one verdict can be ticked at a time; ticking the active one again clears the choice
        selected = self.form_verdict_vars[verdict].get()
        self.form_category_var.set(verdict if selected else "")
        for other, variable in self.form_verdict_vars.items():
            variable.set(other == self.form_category_var.get())

    def _build_form_last_visited_box(self, parent):
        box, body = create_box(
            parent, t("form.last_visited"),
            help_text=t("help.last_visited")
                      ,
        )
        box.pack(fill="x", pady=(0, 10))
        tk.Entry(body, textvariable=self.form_last_visited_var, width=14).pack(side="left")
        Button(
            body, text=t("form.today"), width=8,
            command=lambda: self.form_last_visited_var.set(datetime.now().strftime("%Y-%m-%d")),
        ).pack(side="left", padx=(8, 0))

    def _build_form_images_box(self, parent):
        box, body = create_box(
            parent, t("form.images"),
            help_text=t("help.images", max=MAX_IMAGES),
        )
        box.pack(fill="x", pady=(0, 10))

        self.form_images_frame = tk.Frame(body, bg=WINDOW_BACKGROUND_COLOR)
        self.form_images_frame.pack(fill="x")

        controls = tk.Frame(body, bg=WINDOW_BACKGROUND_COLOR)
        controls.pack(fill="x", pady=(8, 0))
        self.form_add_images_button = Button(
            controls, text=t("form.add_images"), width=BUTTON_WIDTH, command=self._add_form_images,
        )
        self.form_add_images_button.pack(side="left")
        self.form_image_counter = tk.Label(controls, bg=WINDOW_BACKGROUND_COLOR, font=FONT_BOLD)
        self.form_image_counter.pack(side="left", padx=10)
        self._refresh_form_images()

    def _refresh_form_images(self):
        for widget in self.form_images_frame.winfo_children():
            widget.destroy()

        for position, path in enumerate(self.form_images):
            slot = tk.Frame(self.form_images_frame, bg=WINDOW_BACKGROUND_COLOR)
            slot.grid(row=0, column=position, padx=(0, 8), sticky="n")

            thumb_frame = tk.Frame(slot, width=FORM_THUMB_SIZE[0], height=FORM_THUMB_SIZE[1], bg=PLACEHOLDER_COLOR)
            thumb_frame.pack()
            thumb_frame.pack_propagate(False)
            photo = load_photo(path, FORM_THUMB_SIZE, "cover")
            if photo is not None:
                thumb = tk.Label(thumb_frame, image=photo, bd=0, bg=PLACEHOLDER_COLOR)
                thumb.image = photo
                thumb.pack(expand=True)
            else:
                tk.Label(thumb_frame, text="?", bg=PLACEHOLDER_COLOR).pack(expand=True)

            buttons = tk.Frame(slot, bg=WINDOW_BACKGROUND_COLOR)
            buttons.pack(pady=(3, 0))
            Button(buttons, text="\u25C0", width=2, command=lambda i=position: self._move_form_image(i, -1)).pack(side="left")
            Button(buttons, text="\u2715", width=2, fg=DANGER_COLOR, command=lambda i=position: self._remove_form_image(i)).pack(side="left", padx=2)
            Button(buttons, text="\u25B6", width=2, command=lambda i=position: self._move_form_image(i, 1)).pack(side="left")

        count = len(self.form_images)
        self.form_image_counter.configure(text=f"{count} / {MAX_IMAGES}")
        self.form_add_images_button.configure(state=tk.NORMAL if count < MAX_IMAGES else tk.DISABLED)

    def _add_form_images(self):
        remaining = MAX_IMAGES - len(self.form_images)
        if remaining <= 0:
            messagebox.showinfo(t("form.limit_title"), t("form.limit_message", max=MAX_IMAGES))
            return
        paths = filedialog.askopenfilenames(
            parent=self.root, title=t("form.select_images"), initialdir=self._dialog_dir("images"),
            filetypes=[(t("filetype.images"), IMAGE_FILE_PATTERN), (t("common.all_files"), "*.*")],
        )
        if not paths:
            return
        self._remember_dir("images", os.path.dirname(paths[0]))

        unreadable = []
        too_many = False
        for path in paths:
            if path in self.form_images:
                continue
            if len(self.form_images) >= MAX_IMAGES:
                too_many = True
                break
            if os.path.splitext(path)[1].lower() not in IMAGE_EXTENSIONS or not is_valid_image(path):
                unreadable.append(os.path.basename(path))
                continue
            self.form_images.append(path)
        self._refresh_form_images()

        notes = []
        if too_many:
            notes.append(t("form.too_many", max=MAX_IMAGES))
        if unreadable:
            notes.append(t("form.invalid_images") + "\n- " + "\n- ".join(unreadable))
        if notes:
            messagebox.showwarning(t("form.images"), "\n\n".join(notes))

    def _remove_form_image(self, index):
        del self.form_images[index]
        self._refresh_form_images()

    def _move_form_image(self, index, delta):
        target = index + delta
        if 0 <= target < len(self.form_images):
            self.form_images[index], self.form_images[target] = self.form_images[target], self.form_images[index]
            self._refresh_form_images()

    def _build_form_reviews_box(self, parent, existing):
        box, body = create_box(parent, t("form.reviews"))
        box.pack(fill="x", pady=(0, 10))

        def text_widget(height, italic=False):
            widget = tk.Text(
                body, height=height, width=48, wrap="word", relief="solid", bd=1,
                font=FONT_ITALIC if italic else FONT_NORMAL,
            )
            widget.pack(fill="x")
            return widget

        def title_row(text, help_text, with_counter=False):
            row = tk.Frame(body, bg=WINDOW_BACKGROUND_COLOR)
            row.pack(fill="x", pady=(8, 2))
            tk.Label(row, text=text, bg=WINDOW_BACKGROUND_COLOR, font=FONT_NORMAL).pack(side="left")
            create_help_icon(row, help_text).pack(side="left", padx=(6, 0))
            if not with_counter:
                return None
            counter = tk.Label(row, bg=WINDOW_BACKGROUND_COLOR, font=FONT_HINT)
            counter.pack(side="right")
            return counter

        title_row(t("form.general_review"), t("help.general_review"))
        self.form_review_text = text_widget(6)

        short_counter = title_row(
            t("form.short_review"),
            t("help.short_review", max=SHORT_REVIEW_MAX_LENGTH),
            with_counter=True,
        )
        self.form_short_text = text_widget(3)

        quote_counter = title_row(
            t("section.quote"),
            t("help.quote", max=QUOTE_MAX_LENGTH),
            with_counter=True,
        )
        self.form_quote_text = text_widget(3, italic=True)

        if existing:
            self.form_review_text.insert("1.0", existing["review"])
            self.form_short_text.insert("1.0", existing["short_review"])
            self.form_quote_text.insert("1.0", existing["quote"])

        limit_text_widget(self.form_short_text, SHORT_REVIEW_MAX_LENGTH, short_counter, single_line=True)
        limit_text_widget(self.form_quote_text, QUOTE_MAX_LENGTH, quote_counter, single_line=True)

    def _form_snapshot(self):
        return (
            self.form_city_var.get().strip(),
            self.form_country_var.get(),
            self.form_country_name_var.get().strip(),
            self.form_population_var.get().strip(),
            self.form_category_var.get(),
            self.form_last_visited_var.get().strip(),
            tuple(widget.get() for widget in self.form_rating_widgets.values()),
            self.form_review_text.get("1.0", "end-1c").strip(),
            self.form_short_text.get("1.0", "end-1c").strip(),
            self.form_quote_text.get("1.0", "end-1c").strip(),
            tuple(self.form_images),
        )

    def _confirm_leave_form(self):
        if self._form_snapshot() == self.form_snapshot:
            return True
        return messagebox.askyesno(t("msg.unsaved_title"), t("msg.unsaved_message"))

    def _clear_form(self):
        if self._form_snapshot() != self.form_snapshot:
            if not messagebox.askyesno(t("form.clear"), t("msg.clear_message")):
                return
        self.leave_guard = None
        self.show_new_entry()

    def _save_form(self):
        city = self.form_city_var.get().strip()
        country = normalize_country_code(self.form_country_var.get())
        population = parse_population(self.form_population_var.get())
        category = self.form_category_var.get()
        last_visited = parse_visit_date(self.form_last_visited_var.get())

        errors = []
        if not city:
            errors.append(t("error.city"))
        if not is_valid_country_code(country):
            errors.append(t("error.country"))
        if population is None:
            errors.append(t("error.population"))
        if category not in VERDICTS:
            errors.append(t("error.verdict"))
        if last_visited is None:
            errors.append(t("error.last_visited"))
        if errors:
            messagebox.showwarning(t("error.input_title"), "\n".join(f"\u2022 {error}" for error in errors))
            return

        duplicate = any(
            entry["id"] != self.form_entry_id
            and entry["city"].strip().lower() == city.lower()
            and entry["country"] == country
            for entry in self.store.entries
        )
        if duplicate and not messagebox.askyesno(
            t("msg.duplicate_title"), t("msg.duplicate_message", city=city, country=country)
        ):
            return

        existing = self.store.get_entry(self.form_entry_id) if self.form_entry_id else None
        entry_id = self.form_entry_id or new_id()
        try:
            image_names = self.store.finalize_images(entry_id, city, country, self.form_images, self.form_old_images)
        except OSError as error:
            messagebox.showerror("Image Error", f"Could not store the images:\n{error}")
            return

        timestamp = now_iso()
        entry = {
            "id": entry_id,
            "city": city,
            "country": country,
            "ratings": {key: widget.get() for key, widget in self.form_rating_widgets.items()},
            "population": population,
            "review": self.form_review_text.get("1.0", "end-1c").strip(),
            "images": image_names,
            "category": category,
            "last_visited": last_visited,
            "short_review": self.form_short_text.get("1.0", "end-1c").strip(),
            "quote": self.form_quote_text.get("1.0", "end-1c").strip(),
            "created": existing["created"] if existing else timestamp,
            "modified": timestamp,
        }
        removed_from_wishlist = self.store.upsert_entry(entry)

        message = t("status.saved", city=city)
        if removed_from_wishlist:
            message += " " + t("status.wishlist_removed", names=", ".join(removed_from_wishlist))
        self.leave_guard = None
        self.show_entry_detail(entry_id)
        self.set_status(message, GO_COLOR)

    # --- Profile Page ---
    def _build_profile_page(self, page):
        tk.Label(page, text=t("nav.profile"), font=FONT_TITLE, bg=WINDOW_BACKGROUND_COLOR).pack(anchor="w", pady=(0, 8))
        scroll = ScrollableFrame(page)
        scroll.pack(fill="both", expand=True)
        body = scroll.inner
        self.page_scrollable = scroll

        # --- Navigation Buttons ---
        button_options = {"font": self.button_font, "anchor": "w", "padx": 14, "pady": 8}
        Button(
            body, text=t("profile.wishlist_button", count=len(self.store.wishlist)) + "  \u203A", command=self.open_wishlist, **button_options,
        ).pack(fill="x", pady=(0, 8))
        ranked = sum(len(ids) for ids in self.store.rankings.values())
        Button(
            body, text=t("profile.ranking_button", count=ranked) + "  \u203A", command=self.open_ranking, **button_options,
        ).pack(fill="x", pady=(0, 10))

        # --- Statistics ---
        self._build_stats_box(body)

        # --- Top Places ---
        ranked_entries = sorted(self.store.entries, key=average_rating, reverse=True)
        best = ranked_entries[:3]
        worst = sorted(ranked_entries[3:], key=average_rating)[:3]
        self._build_top_places_box(body, t("profile.top_best"), best, GO_COLOR)
        self._build_top_places_box(body, t("profile.top_worst"), worst, DANGER_COLOR)

    def _create_stat_panel(self, parent, title):
        panel = tk.Frame(parent, bg=WINDOW_BACKGROUND_COLOR)
        tk.Label(panel, text=title, font=FONT_BOLD, bg=WINDOW_BACKGROUND_COLOR, anchor="w").pack(fill="x")
        tk.Frame(panel, bg=GROUP_BORDER_COLOR, height=1).pack(fill="x", pady=(2, 6))
        return panel

    def _add_stat_row(self, panel, label, value, value_color="#222222"):
        row = tk.Frame(panel, bg=WINDOW_BACKGROUND_COLOR)
        row.pack(fill="x", pady=1)
        tk.Label(row, text=label, bg=WINDOW_BACKGROUND_COLOR, fg=MUTED_TEXT_COLOR, font=FONT_NORMAL, anchor="w").pack(side="left")
        tk.Label(
            row, text=value, bg=WINDOW_BACKGROUND_COLOR, fg=value_color, font=FONT_BOLD, anchor="e",
            justify="right", wraplength=230,
        ).pack(side="right", padx=(10, 0))

    def _build_stats_box(self, parent):
        entries = self.store.entries
        box, body = create_box(parent, t("stats.title"))
        box.pack(fill="x", pady=(0, 10))
        for column in range(3):
            body.grid_columnconfigure(column, weight=1, uniform="stats")

        # --- Visited Panel ---
        country_counts = {}
        for entry in entries:
            country_counts[entry["country"]] = country_counts.get(entry["country"], 0) + 1

        visited = self._create_stat_panel(body, t("stats.visited"))
        visited.grid(row=0, column=0, sticky="new", padx=(0, 12), pady=(0, 12))
        self._add_stat_row(visited, t("stats.cities"), str(len(entries)))
        self._add_stat_row(visited, t("stats.countries"), str(len(country_counts)))

        # --- Population Panel ---
        with_population = [entry for entry in entries if entry["population"]]
        population_panel = self._create_stat_panel(body, t("stats.population"))
        population_panel.grid(row=0, column=1, sticky="new", padx=12, pady=(0, 12))
        if with_population:
            largest = max(with_population, key=lambda entry: entry["population"])
            smallest = min(with_population, key=lambda entry: entry["population"])
            self._add_stat_row(
                population_panel, t("stats.most"),
                f"{largest['city']} ({largest['country']}) \u00B7 {format_population(largest['population'])}",
            )
            self._add_stat_row(
                population_panel, t("stats.fewest"),
                f"{smallest['city']} ({smallest['country']}) \u00B7 {format_population(smallest['population'])}",
            )
        else:
            self._add_stat_row(population_panel, t("stats.no_data"), "\u2014")

        # --- Verdict Panel ---
        verdict_panel = self._create_stat_panel(body, t("stats.verdicts"))
        verdict_panel.grid(row=0, column=2, sticky="new", padx=(12, 0), pady=(0, 12))
        for verdict in VERDICTS:
            count = sum(1 for entry in entries if entry["category"] == verdict)
            percent = f" ({round(100 * count / len(entries))}%)" if entries else ""
            self._add_stat_row(verdict_panel, verdict_label(verdict), f"{count}{percent}", VERDICT_COLORS[verdict])

        # --- Countries Panel ---
        countries_panel = self._create_stat_panel(body, t("stats.per_country"))
        countries_panel.grid(row=1, column=0, sticky="new", padx=(0, 12))
        if country_counts:
            for code, count in sorted(country_counts.items(), key=lambda item: (-item[1], item[0])):
                row = tk.Frame(countries_panel, bg=WINDOW_BACKGROUND_COLOR)
                row.pack(fill="x", pady=1)
                create_flag_label(row, code, height=16, show_code=True).pack(side="left")
                tk.Label(
                    row, text=t("stats.city_one" if count == 1 else "stats.city_other", count=count), bg=WINDOW_BACKGROUND_COLOR,
                    font=FONT_BOLD,
                ).pack(side="right")
        else:
            self._add_stat_row(countries_panel, t("stats.no_data"), "\u2014")

        # --- Best Per Category Panel ---
        best_panel = self._create_stat_panel(body, t("stats.best_per_category"))
        best_panel.grid(row=1, column=1, columnspan=2, sticky="new", padx=(12, 0))
        for key in RATING_KEYS:
            if entries:
                top = max(entries, key=lambda entry: (entry["ratings"][key], average_rating(entry)))
                value = f"{top['city']} ({top['country']}) \u00B7 {top['ratings'][key]}/{MAX_RATING}"
            else:
                value = "\u2014"
            self._add_stat_row(best_panel, rating_label(key), value)

    def _build_top_places_box(self, parent, title, entries, accent):
        box, body = create_box(parent, title)
        box.pack(fill="x", pady=(0, 10))
        if not entries:
            tk.Label(
                body, text=t("profile.top_empty"), bg=WINDOW_BACKGROUND_COLOR, fg=MUTED_TEXT_COLOR,
                font=FONT_NORMAL,
            ).pack(anchor="w")
            return

        for rank, entry in enumerate(entries, start=1):
            row = tk.Frame(
                body, bg=CARD_BACKGROUND_COLOR, highlightbackground=GROUP_BORDER_COLOR, highlightthickness=1,
            )
            row.pack(fill="x", pady=2)
            inner = tk.Frame(row, bg=CARD_BACKGROUND_COLOR)
            inner.pack(fill="x", padx=8, pady=5)
            tk.Label(
                inner, text=f"#{rank}", font=FONT_CARD_TITLE, fg=accent, bg=CARD_BACKGROUND_COLOR, width=3,
            ).pack(side="left")
            create_flag_label(inner, entry["country"], height=18, bg=CARD_BACKGROUND_COLOR).pack(side="left", padx=(0, 8))
            tk.Label(
                inner, text=entry["city"], font=FONT_CARD_TITLE, bg=CARD_BACKGROUND_COLOR,
            ).pack(side="left")
            create_verdict_badge(inner, entry["category"]).pack(side="right", padx=(10, 0))
            tk.Label(
                inner, text=f"{average_rating(entry):.1f} / {MAX_RATING}", font=FONT_BOLD, bg=CARD_BACKGROUND_COLOR,
            ).pack(side="right")
            make_clickable(row, lambda entry_id=entry["id"]: self.open_entry_detail(entry_id))

    # --- Wishlist Page ---
    def _build_wishlist_page(self, page):
        header = tk.Frame(page, bg=WINDOW_BACKGROUND_COLOR)
        header.pack(fill="x", pady=(0, 8))
        create_back_button(header, lambda: self.go_back(self.show_profile)).pack(side="left")
        tk.Label(header, text=t("wishlist.title"), font=FONT_TITLE, bg=WINDOW_BACKGROUND_COLOR).pack(side="left", padx=16)

        box, body = create_box(page, t("wishlist.box"))
        box.pack(fill="both", expand=True)

        add_row = tk.Frame(body, bg=WINDOW_BACKGROUND_COLOR)
        add_row.pack(fill="x")
        self.wishlist_var = tk.StringVar()
        entry = tk.Entry(add_row, textvariable=self.wishlist_var, width=40)
        entry.pack(side="left")
        entry.bind("<Return>", lambda _event: self._add_wishlist_item())
        Button(add_row, text=t("wishlist.add"), width=10, command=self._add_wishlist_item).pack(side="left", padx=(6, 0))
        entry.focus_set()

        saved_sort = self.store.config.get("wishlist_sort")
        self.wishlist_sort_var = tk.StringVar(value=saved_sort if saved_sort in WISHLIST_SORT_KEYS else "newest")
        sort_combo = create_choice_combobox(
            add_row, [(key, t("wishlist_sort." + key)) for key in WISHLIST_SORT_KEYS], self.wishlist_sort_var,
            on_select=self._on_wishlist_sort_changed,
        )
        sort_combo.pack(side="right")
        tk.Label(add_row, text=t("common.sort_by"), bg=WINDOW_BACKGROUND_COLOR, font=FONT_BOLD).pack(side="right", padx=(0, 6))

        tk.Label(
            body, text=t("wishlist.hint"),
            bg=WINDOW_BACKGROUND_COLOR, fg=HINT_COLOR, font=FONT_HINT,
        ).pack(anchor="w", pady=(4, 6))

        list_frame = tk.Frame(body, bg=WINDOW_BACKGROUND_COLOR)
        list_frame.pack(fill="both", expand=True)
        self.wishlist_listbox = tk.Listbox(list_frame, selectmode=tk.SINGLE, exportselection=False, font=FONT_NORMAL)
        self.wishlist_listbox.pack(side="left", fill="both", expand=True)
        self.wishlist_listbox.bind("<Double-Button-1>", lambda _event: self._create_entry_from_wishlist())
        scrollbar = tk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.wishlist_listbox.yview)
        scrollbar.pack(side="right", fill="y")
        self.wishlist_listbox.config(yscrollcommand=scrollbar.set)

        buttons = tk.Frame(body, bg=WINDOW_BACKGROUND_COLOR)
        buttons.pack(fill="x", pady=(8, 0))
        Button(
            buttons, text=t("wishlist.create_entry"), font=self.button_font, fg=GO_COLOR, width=BUTTON_WIDTH,
            command=self._create_entry_from_wishlist,
        ).pack(side="left")
        Button(
            buttons, text=t("wishlist.remove"), font=self.button_font, fg=DANGER_COLOR, width=BUTTON_WIDTH,
            command=self._remove_wishlist_item,
        ).pack(side="left", padx=(8, 0))

        self._refresh_wishlist_listbox()

    def _on_wishlist_sort_changed(self, _event=None):
        self.store.config["wishlist_sort"] = self.wishlist_sort_var.get()
        self.store.save_config()
        self._refresh_wishlist_listbox()

    def _refresh_wishlist_listbox(self):
        # The stored list is in the order the places were added (oldest first)
        names = list(self.store.wishlist)
        mode = self.wishlist_sort_var.get()
        if mode == "newest":
            names.reverse()
        elif mode == "az":
            names.sort(key=str.lower)
        elif mode == "za":
            names.sort(key=str.lower, reverse=True)
        self.wishlist_display = names
        self.wishlist_listbox.delete(0, tk.END)
        for name in names:
            self.wishlist_listbox.insert(tk.END, name)

    def _add_wishlist_item(self):
        name = self.wishlist_var.get().strip()
        if not name:
            return
        key = name.lower()
        if any(entry["city"].strip().lower() == key for entry in self.store.entries):
            messagebox.showinfo(t("wishlist.already_rated_title"), t("wishlist.already_rated_message", name=name))
            return
        if any(item.lower() == key for item in self.store.wishlist):
            messagebox.showinfo(t("wishlist.already_listed_title"), t("wishlist.already_listed_message", name=name))
            return
        self.store.wishlist.append(name)
        self.store.save()
        self.wishlist_var.set("")
        self._refresh_wishlist_listbox()

    def _selected_wishlist_name(self):
        selection = self.wishlist_listbox.curselection()
        return self.wishlist_display[selection[0]] if selection else None

    def _remove_wishlist_item(self):
        name = self._selected_wishlist_name()
        if name is None:
            return
        self.store.wishlist.remove(name)
        self.store.save()
        self._refresh_wishlist_listbox()

    def _create_entry_from_wishlist(self):
        name = self._selected_wishlist_name()
        if name:
            self.show_new_entry(prefill_city=name)

    # --- Ranking Page ---
    def _build_ranking_page(self, page):
        header = tk.Frame(page, bg=WINDOW_BACKGROUND_COLOR)
        header.pack(fill="x", pady=(0, 8))
        create_back_button(header, lambda: self.go_back(self.show_profile)).pack(side="left")
        tk.Label(header, text=t("ranking.title"), font=FONT_TITLE, bg=WINDOW_BACKGROUND_COLOR).pack(side="left", padx=16)
        tk.Label(
            header, text=t("ranking.hint"),
            bg=WINDOW_BACKGROUND_COLOR, fg=HINT_COLOR, font=FONT_HINT,
        ).pack(side="left")

        columns = tk.Frame(page, bg=WINDOW_BACKGROUND_COLOR)
        columns.pack(fill="both", expand=True)
        columns.grid_rowconfigure(0, weight=1)

        self.ranking_listboxes = {}
        for column, verdict in enumerate(VERDICTS):
            columns.grid_columnconfigure(column, weight=1, uniform="ranking")
            box, body = create_box(columns)
            box.grid(row=0, column=column, sticky="nsew", padx=(0 if column == 0 else 6, 0 if column == 2 else 6))

            tk.Label(
                body, text=verdict_label(verdict), font=(FONT_FAMILY, 11, "bold"), fg=VERDICT_COLORS[verdict],
                bg=WINDOW_BACKGROUND_COLOR,
            ).pack(anchor="w", pady=(0, 4))

            list_frame = tk.Frame(body, bg=WINDOW_BACKGROUND_COLOR)
            list_frame.pack(fill="both", expand=True)
            listbox = tk.Listbox(list_frame, selectmode=tk.SINGLE, exportselection=False, font=FONT_NORMAL)
            listbox.pack(side="left", fill="both", expand=True)
            scrollbar = tk.Scrollbar(list_frame, orient=tk.VERTICAL, command=listbox.yview)
            scrollbar.pack(side="right", fill="y")
            listbox.config(yscrollcommand=scrollbar.set)
            listbox.bind("<Double-Button-1>", lambda _event, v=verdict: self._open_ranked_entry(v))
            self.ranking_listboxes[verdict] = listbox

            buttons = tk.Frame(body, bg=WINDOW_BACKGROUND_COLOR)
            buttons.pack(fill="x", pady=(6, 0))
            Button(buttons, text="\u2B06 " + t("ranking.up"), width=7, command=lambda v=verdict: self._move_rank(v, -1)).pack(side="left")
            Button(buttons, text="\u2B07 " + t("ranking.down"), width=7, command=lambda v=verdict: self._move_rank(v, 1)).pack(side="left", padx=4)
            Button(buttons, text=t("ranking.position"), width=9, command=lambda v=verdict: self._set_rank_position(v)).pack(side="left")

            self._refresh_ranking_list(verdict)

    def _refresh_ranking_list(self, verdict, select_index=None):
        listbox = self.ranking_listboxes[verdict]
        listbox.delete(0, tk.END)
        for position, entry_id in enumerate(self.store.rankings[verdict], start=1):
            entry = self.store.get_entry(entry_id)
            if entry:
                listbox.insert(tk.END, f"{position}.  {entry['city']} ({entry['country']})")
        if select_index is not None and 0 <= select_index < listbox.size():
            listbox.selection_set(select_index)
            listbox.see(select_index)

    def _move_rank(self, verdict, delta):
        selection = self.ranking_listboxes[verdict].curselection()
        if not selection:
            return
        index = selection[0]
        target = index + delta
        ids = self.store.rankings[verdict]
        if not 0 <= target < len(ids):
            return
        ids[index], ids[target] = ids[target], ids[index]
        self.store.save()
        self._refresh_ranking_list(verdict, target)

    def _set_rank_position(self, verdict):
        selection = self.ranking_listboxes[verdict].curselection()
        ids = self.store.rankings[verdict]
        if not selection or len(ids) < 2:
            return
        index = selection[0]
        entry = self.store.get_entry(ids[index])
        position = simpledialog.askinteger(
            t("ranking.set_position_title"), t("ranking.set_position_prompt", city=entry["city"], count=len(ids)),
            parent=self.root, minvalue=1, maxvalue=len(ids),
        )
        if position is None:
            return
        ids.insert(position - 1, ids.pop(index))
        self.store.save()
        self._refresh_ranking_list(verdict, position - 1)

    def _open_ranked_entry(self, verdict):
        selection = self.ranking_listboxes[verdict].curselection()
        if selection:
            self.open_entry_detail(self.store.rankings[verdict][selection[0]])

    # --- Export & Import ---
    def export_data(self, include_images):
        suffix = "" if include_images else "_NoImages"
        default_name = f"TravelLog_Export{suffix}_{datetime.now():%Y-%m-%d}.zip"
        path = filedialog.asksaveasfilename(
            parent=self.root, title=t("export.data_title"), initialdir=self._dialog_dir("export"),
            initialfile=default_name, defaultextension=".zip", filetypes=[(t("filetype.archive"), "*.zip")],
        )
        if not path:
            return
        self._remember_dir("export", os.path.dirname(path))
        try:
            self.store.export_archive(path, include_images)
        except OSError as error:
            messagebox.showerror("Export Failed", f"Could not write the export file:\n{error}")
            return
        done_key = "export.done_with_images" if include_images else "export.done_without_images"
        messagebox.showinfo(t("export.done_title"), t(done_key, count=len(self.store.entries), path=path))

    def export_images(self):
        if self.store.image_count() == 0:
            messagebox.showinfo(t("export.images_title"), t("export.no_images"))
            return
        default_name = f"TravelLog_Images_{datetime.now():%Y-%m-%d}.zip"
        path = filedialog.asksaveasfilename(
            parent=self.root, title=t("export.images_title"), initialdir=self._dialog_dir("export"),
            initialfile=default_name, defaultextension=".zip", filetypes=[(t("filetype.image_archive"), "*.zip")],
        )
        if not path:
            return
        self._remember_dir("export", os.path.dirname(path))
        try:
            count = self.store.export_images_archive(path)
        except OSError as error:
            messagebox.showerror("Export Failed", f"Could not write the export file:\n{error}")
            return
        messagebox.showinfo(t("export.done_title"), t("export.images_done", count=count, path=path))

    def import_images(self):
        path = filedialog.askopenfilename(
            parent=self.root, title=t("import.images_title"), initialdir=self._dialog_dir("import"),
            filetypes=[(t("filetype.image_archive"), "*.zip"), (t("common.all_files"), "*.*")],
        )
        if not path:
            return
        self._remember_dir("import", os.path.dirname(path))
        try:
            imported, unmatched, already_present = self.store.import_images_archive(path)
        except (zipfile.BadZipFile, ValueError, OSError) as error:
            messagebox.showerror("Import Failed", f"The file could not be imported:\n{error}")
            return

        clear_image_cache()
        self._rebuild_current_page()
        parts = [t("import.images_done", count=imported)]
        if unmatched:
            parts.append(t("import.images_unmatched", count=unmatched))
        if already_present:
            parts.append(t("import.images_present", count=already_present))
        message = " ".join(parts)
        messagebox.showinfo(t("import.done_title"), message)
        self.set_status(message, GO_COLOR)

    def _ask_import_mode(self):
        result = {"mode": None}
        dialog = tk.Toplevel(self.root)
        dialog.title(t("import.data_title"))
        dialog.configure(bg=WINDOW_BACKGROUND_COLOR)
        dialog.transient(self.root)
        dialog.resizable(False, False)

        tk.Label(
            dialog, bg=WINDOW_BACKGROUND_COLOR, justify="left", font=FONT_NORMAL,
            text=t("import.mode_text")
                 
                 ,
        ).pack(padx=16, pady=(16, 10))

        def choose(mode):
            result["mode"] = mode
            dialog.destroy()

        buttons = tk.Frame(dialog, bg=WINDOW_BACKGROUND_COLOR)
        buttons.pack(pady=(0, 14))
        Button(buttons, text=t("import.merge"), font=self.button_font, fg=GO_COLOR, width=12, command=lambda: choose("merge")).pack(side="left", padx=4)
        Button(buttons, text=t("import.replace"), font=self.button_font, fg=DANGER_COLOR, width=12, command=lambda: choose("replace")).pack(side="left", padx=4)
        Button(buttons, text=t("common.cancel"), width=12, command=lambda: choose(None)).pack(side="left", padx=4)

        dialog.protocol("WM_DELETE_WINDOW", lambda: choose(None))
        center_popup(dialog, self.root)
        dialog.wait_visibility()
        dialog.grab_set()
        self.root.wait_window(dialog)
        return result["mode"]

    def import_data(self):
        path = filedialog.askopenfilename(
            parent=self.root, title=t("import.data_title"), initialdir=self._dialog_dir("import"),
            filetypes=[(t("filetype.archive"), "*.zip"), (t("common.all_files"), "*.*")],
        )
        if not path:
            return
        self._remember_dir("import", os.path.dirname(path))

        mode = self._ask_import_mode()
        if mode is None:
            return
        if not self.confirm_page_leave():
            return

        if mode == "replace" and self.store.entries:
            backup_path = os.path.join(BACKUP_DIR, f"backup_before_import_{datetime.now():%Y%m%d-%H%M%S}.zip")
            try:
                self.store.export_archive(backup_path)
            except OSError as error:
                messagebox.showerror("Backup Failed", f"Could not create a safety backup, so nothing was imported:\n{error}")
                return

        try:
            added, skipped = self.store.import_archive(path, replace=(mode == "replace"))
        except (zipfile.BadZipFile, ValueError, OSError) as error:
            messagebox.showerror("Import Failed", f"The file could not be imported:\n{error}")
            return

        clear_image_cache()
        refresh_flag_index()
        self.show_overview()
        parts = [t("import.entries_done", count=added)]
        if skipped:
            parts.append(t("import.entries_skipped", count=skipped))
        if mode == "replace":
            parts.append(t("import.backup_note"))
        message = " ".join(parts)
        messagebox.showinfo(t("import.done_title"), message)
        self.set_status(message, GO_COLOR)

    # --- Country Icons ---
    def show_icon_requirements(self):
        messagebox.showinfo(
            t("icons.requirements_title"),
            t("icons.requirements_text", width=FLAG_STORE_SIZE[0], height=FLAG_STORE_SIZE[1], folder=FLAGS_DIR),
        )

    def import_country_icons(self):
        paths = filedialog.askopenfilenames(
            parent=self.root, title=t("icons.import_title"), initialdir=self._dialog_dir("flags"),
            filetypes=[(t("filetype.images"), "*.png *.jpg *.jpeg *.webp"), (t("common.all_files"), "*.*")],
        )
        if not paths:
            return
        self._remember_dir("flags", os.path.dirname(paths[0]))

        imported = []
        rejected = []
        for path in paths:
            name = os.path.basename(path)
            stem, extension = os.path.splitext(name)
            if not (stem.isalpha() and is_valid_country_code(stem.upper())):
                rejected.append(f"{name}: the file name must be a known two-letter country code, e.g. DE")
                continue
            if extension.lower() not in FLAG_EXTENSIONS:
                rejected.append(f"{name}: unsupported image format")
                continue
            try:
                with Image.open(path) as source:
                    width, height = source.size
                    ratio = width / height if height else 0
                    if abs(ratio - FLAG_RATIO) / FLAG_RATIO > FLAG_RATIO_TOLERANCE:
                        rejected.append(f"{name}: aspect ratio is {width}:{height}, but 3:2 is required")
                        continue
                    icon = source.convert("RGBA").resize(FLAG_STORE_SIZE, RESAMPLE)
                code = stem.upper()
                for existing_name in os.listdir(FLAGS_DIR):
                    if os.path.splitext(existing_name)[0].upper() == code:
                        remove_file(os.path.join(FLAGS_DIR, existing_name))
                icon.save(os.path.join(FLAGS_DIR, f"{code}.png"), "PNG")
                imported.append(code)
            except (OSError, ValueError) as error:
                rejected.append(f"{name}: could not be read ({error})")

        clear_image_cache()
        refresh_flag_index()
        lines = []
        if imported:
            lines.append(t("icons.imported", count=len(imported), codes=", ".join(imported)))
        if rejected:
            lines.append(t("icons.rejected") + "\n- " + "\n- ".join(rejected))
        (messagebox.showwarning if rejected else messagebox.showinfo)(t("icons.title"), "\n\n".join(lines))

        if imported:
            self._rebuild_current_page()

    def _rebuild_current_page(self):
        if self.page_key == "overview":
            self.show_overview()
        elif self.page_key == "profile":
            self.show_profile()
        elif self.page_key == "detail":
            self.show_entry_detail(self.current_detail_id)


# --- Program Entry ---
if __name__ == "__main__":
    root = tk.Tk()
    root.withdraw()
    app = TravelLogCompanion(root)
    root.deiconify()
    root.mainloop()