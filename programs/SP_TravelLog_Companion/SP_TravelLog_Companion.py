import json
import os
import re
import shutil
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

FLAG_RATIO = 3 / 2              # width : height of every country icon
FLAG_RATIO_TOLERANCE = 0.03     # allowed deviation when importing icons
FLAG_STORE_SIZE = (120, 80)     # imported icons are normalised to this size
FLAG_EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp")

IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp")
IMAGE_FILE_PATTERN = "*.png *.jpg *.jpeg *.gif *.bmp *.webp"
MAX_IMAGE_CACHE_ENTRIES = 600
RESAMPLE = getattr(Image, "Resampling", Image).LANCZOS

# --- Verdicts & Rating Categories ---
VERDICTS = ("Good", "OK", "Bad")
VERDICT_COLORS = {"Good": GO_COLOR, "OK": WARN_COLOR, "Bad": DANGER_COLOR}

RATING_CATEGORIES = [
    ("public_transport", "Public Transport"),
    ("city_climate", "City Climate"),
    ("nature_proximity", "Nature Proximity"),
    ("hiking_friendliness", "Hiking Friendliness"),
    ("fun_factor", "Fun Factor"),
    ("hospitality", "Hospitality"),
    ("art_culture", "Art & Culture"),
]

# Texts shown in the "?" info box next to each rating category (New Entry / Edit Entry).
# These are placeholders - replace them with your own descriptions.
RATING_DESCRIPTIONS = {
    "public_transport": "Placeholder: describe what the Public Transport rating covers. Edit RATING_DESCRIPTIONS in the code.",
    "city_climate": "Placeholder: describe what the City Climate rating covers. Edit RATING_DESCRIPTIONS in the code.",
    "nature_proximity": "Placeholder: describe what the Nature Proximity rating covers. Edit RATING_DESCRIPTIONS in the code.",
    "hiking_friendliness": "Placeholder: describe what the Hiking Friendliness rating covers. Edit RATING_DESCRIPTIONS in the code.",
    "fun_factor": "Placeholder: describe what the Fun Factor rating covers. Edit RATING_DESCRIPTIONS in the code.",
    "hospitality": "Placeholder: describe what the Hospitality rating covers. Edit RATING_DESCRIPTIONS in the code.",
    "art_culture": "Placeholder: describe what the Art & Culture rating covers. Edit RATING_DESCRIPTIONS in the code.",
}

SORT_OPTIONS = ["Date Added", "City Name", "Country", "Population", "Average Rating", "Last Visited"] + [
    label for _, label in RATING_CATEGORIES
]
NAME_SORT_OPTIONS = ("City Name", "Country")   # these default to ascending order

WISHLIST_SORT_NEWEST = "Last Added"
WISHLIST_SORT_OLDEST = "Oldest"
WISHLIST_SORT_AZ = "Alphabetically (A\u2013Z)"
WISHLIST_SORT_ZA = "Alphabetically (Z\u2013A)"
WISHLIST_SORT_OPTIONS = [WISHLIST_SORT_NEWEST, WISHLIST_SORT_OLDEST, WISHLIST_SORT_AZ, WISHLIST_SORT_ZA]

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

ARCHIVE_DATA_NAME = "travel_log_data.json"   # name of the JSON file inside export archives
DATA_VERSION = 1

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
    return f"{value:,}" if value else "unknown"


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
    """Validate a raw dictionary (from JSON) and return a clean entry, or None if unusable."""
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
        "ratings": {key: clamp_rating(ratings_raw.get(key, 0)) for key, _ in RATING_CATEGORIES},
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


def create_box(parent, title=None, bg=WINDOW_BACKGROUND_COLOR, required=False, help_text=None):
    """Bordered group box (same look as the reference). Returns (box, body); pack/grid the box, fill the body.

    The title row can optionally show a red '*required' marker and a '?' icon with a help tooltip.
    """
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
    return tk.Label(parent, text="*required", bg=bg, fg=DANGER_COLOR, font=FONT_HINT)


class Tooltip:
    """Small popup text that appears while hovering (or clicking) a widget."""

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
    """Small, unobtrusive back button used on sub pages."""
    hover_color = "#D6D6D6"
    button = tk.Button(
        parent, text="\u2190 Back", command=command, relief="flat", bd=0, highlightthickness=0,
        bg=WINDOW_BACKGROUND_COLOR, activebackground=hover_color, fg="#444444", font=FONT_NORMAL,
        cursor="hand2", padx=8, pady=2,
    )
    button.bind("<Enter>", lambda _event: button.configure(bg=hover_color))
    button.bind("<Leave>", lambda _event: button.configure(bg=WINDOW_BACKGROUND_COLOR))
    return button


def create_help_icon(parent, text):
    """Small '?' field that reveals extra information while hovered."""
    icon = tk.Label(
        parent, text="?", width=2, bg="white", fg=HINT_COLOR, font=(FONT_FAMILY, 8, "bold"),
        relief="solid", bd=1, cursor="question_arrow",
    )
    Tooltip(icon, text)
    return icon


def create_verdict_badge(parent, verdict):
    return tk.Label(
        parent, text=verdict, bg=VERDICT_COLORS.get(verdict, GROUP_BORDER_COLOR), fg="white",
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
    """Make a widget and all its children clickable, with a highlighted border while hovered."""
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
    """Limit a Text widget to max_length characters and keep a live 'n / max' counter updated."""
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
# ISO 3166-1 alpha-2 codes with common English names (plus XK for Kosovo, which is widely used).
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

# Alternative names a user might type; they resolve to the same code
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
    """Return the country code for an exactly typed country name (or alias), otherwise None."""
    return COUNTRY_NAME_INDEX.get(normalize_search_text(text))


def search_countries(text, limit=6):
    """Return up to `limit` (code, name) suggestions for typed text, best matches first."""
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
    """Load an image as a Tk photo. mode 'fit' keeps the whole image, 'cover' crops to fill the size."""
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
    """Flag icon if one exists, otherwise just the country code as text."""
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
        self.config = {"last_dirs": {}, "sort_key": "Date Added", "sort_descending": True}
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
        """Add or replace an entry. Returns the wishlist names that were removed automatically."""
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
        """Keep the ranking lists consistent with the entries; new entries are appended at the end."""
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
        """Copy the chosen images into the image folder under sensible names and drop the old files.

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
    def export_archive(self, target_path):
        """Write a ZIP with the JSON data, all referenced images and all country icons."""
        with zipfile.ZipFile(target_path, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(ARCHIVE_DATA_NAME, json.dumps(self.to_payload(), indent=2, ensure_ascii=False))
            for entry in self.entries:
                for name in entry["images"]:
                    path = os.path.join(IMAGES_DIR, name)
                    if os.path.isfile(path):
                        archive.write(path, f"images/{name}")
            for name in os.listdir(FLAGS_DIR):
                path = os.path.join(FLAGS_DIR, name)
                if os.path.isfile(path) and os.path.splitext(name)[1].lower() in FLAG_EXTENSIONS:
                    archive.write(path, f"flags/{name}")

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

    def import_archive(self, source_path, replace):
        """Import an export archive. Returns (added, skipped) entry counts."""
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
                for name in os.listdir(IMAGES_DIR):
                    remove_file(os.path.join(IMAGES_DIR, name))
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
                available = []
                for name in entry["images"]:
                    member = f"images/{name}"
                    if member in names and self.extract_member(archive, member, IMAGES_DIR, overwrite=False):
                        available.append(name)
                entry["images"] = available
                self.entries.append(entry)
                added += 1

            for member in names:
                if member.startswith("flags/") and not member.endswith("/"):
                    if os.path.splitext(member)[1].lower() in FLAG_EXTENSIONS:
                        self.extract_member(archive, member, FLAGS_DIR, overwrite=replace)

        self.wishlist = clean_wishlist(self.wishlist + clean_wishlist(payload.get("wishlist", [])))
        self.sync_rankings()
        self.purge_wishlist()
        self.save()
        return added, skipped


# --- Reusable Widgets ---
class StarRating(tk.Canvas):
    """Row of 10 clickable stars. The small circle on the left sets the rating to 0."""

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
    """A frame with a vertical scrollbar. Put content into .inner"""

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
    """One global handler that scrolls whichever ScrollableFrame is under the mouse pointer."""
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
    """Image gallery: large preview, previous/next buttons, thumbnail strip and a per-image save button."""

    def __init__(self, parent, image_paths, view_size=GALLERY_VIEW_SIZE, start_index=0,
                 on_image_click=None, on_toggle_fullscreen=None, bg=WINDOW_BACKGROUND_COLOR):
        super().__init__(parent, bg=bg)
        self.image_paths = list(image_paths)
        self.view_size = view_size
        self.on_image_click = on_image_click
        self.bg = bg
        self.index = 0
        self._photo = None
        self.thumb_labels = []

        self.index = min(max(start_index, 0), max(len(self.image_paths) - 1, 0))
        has_images = bool(self.image_paths)

        # The same widgets are always built, so a card looks identical with or without images
        self.view_frame = tk.Frame(self, width=view_size[0], height=view_size[1], bg=PLACEHOLDER_COLOR)
        self.view_frame.pack()
        self.image_label = tk.Label(self.view_frame, bg=PLACEHOLDER_COLOR, fg=MUTED_TEXT_COLOR, font=FONT_NORMAL)
        self.image_label.place(relx=0.5, rely=0.5, anchor="center")
        if on_image_click and has_images:
            self.image_label.configure(cursor="hand2")
            self.image_label.bind("<Button-1>", lambda _event: self.on_image_click(self.index))

        button_state = tk.NORMAL if has_images else tk.DISABLED
        controls = tk.Frame(self, bg=bg)
        controls.pack(fill="x", pady=(6, 4))
        tk.Button(controls, text="\u25C0 Previous", width=10, state=button_state, command=self.show_previous).pack(side="left")
        self.counter_label = tk.Label(controls, bg=bg, font=FONT_BOLD, width=8)
        self.counter_label.pack(side="left", padx=4)
        tk.Button(controls, text="Next \u25B6", width=10, state=button_state, command=self.show_next).pack(side="left")
        tk.Button(controls, text="Save Image\u2026", width=14, state=button_state, command=self.save_current_image).pack(side="right")
        self.fullscreen_button = None
        if on_toggle_fullscreen:
            self.fullscreen_button = tk.Button(
                controls, text="Fullscreen", width=14, state=button_state, command=on_toggle_fullscreen,
            )
            self.fullscreen_button.pack(side="right", padx=(0, 6))

        # Thumbnail strip with a fixed height (stays empty for 0 or 1 images)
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
            self.image_label.configure(text="No images added.")
            self.counter_label.configure(text="0 / 0")

    def show_image(self, index):
        self.index = index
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
        """Resize the large preview (used when switching between windowed and fullscreen)."""
        self.view_size = size
        self.view_frame.configure(width=size[0], height=size[1])
        if self.image_paths:
            self.show_image(self.index)

    def extra_height(self):
        """Height taken by everything except the large preview (buttons, thumbnails, spacing)."""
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
            parent=self.winfo_toplevel(), title="Save Image", initialfile=os.path.basename(source),
            defaultextension=extension, filetypes=[("Image", f"*{extension}"), ("All files", "*.*")],
        )
        if not target:
            return
        try:
            shutil.copyfile(source, target)
        except OSError as error:
            messagebox.showerror("Save Failed", f"Could not save the image:\n{error}", parent=self.winfo_toplevel())
        else:
            messagebox.showinfo("Image Saved", f"Saved to:\n{target}", parent=self.winfo_toplevel())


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
        self.history = []                # pages the user came from, so Back returns to the right place
        self.current_page = None
        self.page_scrollable = None      # the page's main ScrollableFrame (to restore the scroll position)

        self.button_font = tkFont.Font(family="Arial", size=9, weight="bold")
        self._configure_styles()
        self._create_state_variables()
        self.create_widgets()
        bind_global_mousewheel(root)

        self.show_overview()
        if self.store.load_warning:
            messagebox.showwarning("Data File Problem", self.store.load_warning)

    # --- Widget Setup ---
    def _configure_styles(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("TCombobox", fieldbackground="white", background=WINDOW_BACKGROUND_COLOR)

    def _create_state_variables(self):
        # Overview filter/sort state lives here so it survives switching pages
        config = self.store.config
        self.search_var = tk.StringVar()
        self.verdict_filter_var = tk.StringVar(value="All")
        self.country_filter_var = tk.StringVar(value="All")
        self.population_min_var = tk.StringVar()
        self.population_max_var = tk.StringVar()
        self.has_images_var = tk.BooleanVar(value=False)
        self.min_rating_vars = {key: tk.StringVar(value="0") for key, _ in RATING_CATEGORIES}

        sort_key = config.get("sort_key")
        self.sort_var = tk.StringVar(value=sort_key if sort_key in SORT_OPTIONS else "Date Added")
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
        # Packed before the main content area so it reliably reserves its strip at the bottom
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

        # Buttons fit their content, share the same height and have equal spacing
        button_options = {"font": self.button_font, "padx": 14, "pady": 3, "highlightthickness": 1}
        nav_items = (
            ("overview", "Overview", self.show_overview),
            ("new_entry", "New Entry", self.show_new_entry),
            ("profile", "Your Profile", self.show_profile),
        )
        for position, (key, text, command) in enumerate(nav_items):
            button = tk.Button(top_bar, text=text, command=command, **button_options)
            button.pack(side="left", padx=(8 if position == 0 else 6, 0), pady=6)
            self.nav_buttons[key] = button

        # A normal button that opens the menu, so it has exactly the same size as the other buttons
        self.settings_button = tk.Button(top_bar, text="Settings \u25BE", command=self._show_settings_menu, **button_options)
        self.settings_menu = tk.Menu(self.root, tearoff=0)
        self.settings_menu.add_command(label="Export Data\u2026", command=self.export_data)
        self.settings_menu.add_command(label="Import Data\u2026", command=self.import_data)
        self.settings_menu.add_separator()
        self.settings_menu.add_command(label="Import Country Icons\u2026", command=self.import_country_icons)
        self.settings_menu.add_command(label="Country Icon Requirements", command=self.show_icon_requirements)
        self.settings_menu.add_separator()
        self.settings_menu.add_command(label="Open Flag Folder", command=lambda: open_folder(FLAGS_DIR))
        self.settings_menu.add_command(label="Open Data Folder", command=lambda: open_folder(DOCUMENTS_DIR))
        self.settings_button.pack(side="right", padx=8, pady=6)

    def _show_settings_menu(self):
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
        """Run the page's leave guard once (used before actions that replace data)."""
        if self.leave_guard is not None:
            if not self.leave_guard():
                return False
            self.leave_guard = None
        return True

    def show_overview(self):
        shown = self.show_page("overview", self._build_overview_page, "overview")
        if shown:
            self.history.clear()   # top bar pages start a fresh navigation path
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
        """Open a page and remember the current one, so the Back button leads back to it."""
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
        """Return to the page the user came from; use `fallback` if there is no history."""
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

        tk.Label(row, text="Search:", bg=WINDOW_BACKGROUND_COLOR, font=FONT_BOLD).pack(side="left")
        tk.Entry(row, textvariable=self.search_var, width=28).pack(side="left", padx=(6, 2))
        tk.Button(row, text="\u2715", width=2, command=lambda: self.search_var.set("")).pack(side="left")

        self.filter_toggle_button = tk.Button(row, width=12, command=self._toggle_filters)
        self.filter_toggle_button.pack(side="left", padx=(10, 0))

        tk.Label(row, text="Sort by:", bg=WINDOW_BACKGROUND_COLOR, font=FONT_BOLD).pack(side="left", padx=(14, 4))
        sort_combo = ttk.Combobox(row, textvariable=self.sort_var, values=SORT_OPTIONS, state="readonly", width=17)
        sort_combo.pack(side="left")
        sort_combo.bind("<<ComboboxSelected>>", self._on_sort_changed)
        self.direction_button = tk.Button(row, width=13, command=self._toggle_direction)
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

        label(first_row, "Verdict:").pack(side="left")
        ttk.Combobox(
            first_row, textvariable=self.verdict_filter_var, values=["All", *VERDICTS], state="readonly", width=7,
        ).pack(side="left", padx=(4, 14))

        countries = sorted({entry["country"] for entry in self.store.entries if entry["country"]})
        if self.country_filter_var.get() not in ["All", *countries]:
            self.country_filter_var.set("All")
        label(first_row, "Country:").pack(side="left")
        ttk.Combobox(
            first_row, textvariable=self.country_filter_var, values=["All", *countries], state="readonly", width=7,
        ).pack(side="left", padx=(4, 14))

        label(first_row, "Population:").pack(side="left")
        tk.Entry(first_row, textvariable=self.population_min_var, width=11).pack(side="left", padx=(4, 2))
        label(first_row, "to").pack(side="left")
        tk.Entry(first_row, textvariable=self.population_max_var, width=11).pack(side="left", padx=(2, 14))

        tk.Checkbutton(
            first_row, text="Has images", variable=self.has_images_var, bg=WINDOW_BACKGROUND_COLOR,
            activebackground=WINDOW_BACKGROUND_COLOR,
        ).pack(side="left")
        tk.Button(first_row, text="Reset Filters", width=12, command=self._reset_filters).pack(side="right")

        # Minimum ratings in a grid (four per row) so the panel fits however many categories exist
        ratings_row = tk.Frame(inner, bg=WINDOW_BACKGROUND_COLOR)
        ratings_row.pack(fill="x", pady=(8, 0))
        label(ratings_row, "Min. rating:").grid(row=0, column=0, sticky="nw", padx=(0, 10), pady=2)
        for index, (key, text) in enumerate(RATING_CATEGORIES):
            grid_row = index // 4
            grid_column = 1 + (index % 4) * 2
            tk.Label(ratings_row, text=text, bg=WINDOW_BACKGROUND_COLOR, font=FONT_NORMAL).grid(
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
        self.descending_var.set(self.sort_var.get() not in NAME_SORT_OPTIONS)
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
        arrow = "\u25B4" if self.filters_visible else "\u25BE"
        suffix = f" ({active})" if active else ""
        self.filter_toggle_button.configure(text=f"Filters{suffix} {arrow}")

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
            if self.has_images_var.get() and not entry["images"]:
                continue
            if any(entry["ratings"][key] < minimum for key, minimum in minimums.items()):
                continue
            if tokens:
                haystack = self._search_text(entry)
                if not all(token in haystack for token in tokens):
                    continue
            result.append(entry)

        sort_key = self.sort_var.get()
        label_to_key = {label: key for key, label in RATING_CATEGORIES}
        if sort_key == "City Name":
            key_function = lambda entry: entry["city"].lower()
        elif sort_key == "Country":
            key_function = lambda entry: (entry["country"], entry["city"].lower())
        elif sort_key == "Population":
            key_function = lambda entry: entry["population"]
        elif sort_key == "Average Rating":
            key_function = average_rating
        elif sort_key == "Last Visited":
            key_function = lambda entry: entry["last_visited"]
        elif sort_key in label_to_key:
            rating_key = label_to_key[sort_key]
            key_function = lambda entry: entry["ratings"][rating_key]
        else:
            key_function = lambda entry: entry["created"]

        # Newest first as the base order, so ties always show the most recent entry first
        result.sort(key=lambda entry: entry["created"], reverse=True)
        if sort_key == "Last Visited":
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
        self.result_label.configure(text=f"Showing {len(entries)} of {total} entries")
        self.direction_button.configure(text="\u25BC Descending" if self.descending_var.get() else "\u25B2 Ascending")
        self._update_filter_button_text()

        inner = self.cards_scroll.inner
        for widget in inner.winfo_children():
            widget.destroy()
        self.card_widgets = []
        self.card_columns = 0

        if not entries:
            message = (
                "No entries yet. Click \u201cNew Entry\u201d to add your first place."
                if total == 0 else "No entries match your search or filters."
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
        if entry["images"]:
            photo = load_photo(os.path.join(IMAGES_DIR, entry["images"][0]), CARD_PHOTO_SIZE, "cover")
        if photo is not None:
            photo_label = tk.Label(photo_frame, image=photo, bd=0, bg=PLACEHOLDER_COLOR)
            photo_label.image = photo
            photo_label.pack(expand=True)
        else:
            tk.Label(photo_frame, text="No photo", bg=PLACEHOLDER_COLOR, fg=MUTED_TEXT_COLOR).pack(expand=True)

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
        tk.Button(
            header, text="Delete Entry", font=self.button_font, fg=DANGER_COLOR, width=14,
            command=lambda: self._delete_entry(entry_id),
        ).pack(side="right")
        tk.Button(
            header, text="Edit Entry", font=self.button_font, width=14,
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
        details = (
            f"Population: {format_population(entry['population'])}    \u00B7    "
            f"Average rating: {average_rating(entry):.1f} / {MAX_RATING}    \u00B7    "
            f"Last visited: {last_visited}"
        )
        tk.Label(details_row, text=details, bg=WINDOW_BACKGROUND_COLOR, fg=MUTED_TEXT_COLOR, font=FONT_NORMAL).pack(side="left")
        tk.Label(
            details_row, text=f"Added: {entry['created'][:10]}", bg=WINDOW_BACKGROUND_COLOR, fg=MUTED_TEXT_COLOR,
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
        gallery_box, gallery_body = create_box(columns, "Gallery")
        gallery_box.grid(row=0, column=0, sticky="nw", padx=(0, 10))
        GalleryViewer(
            gallery_body, image_paths,
            on_image_click=lambda index: self._open_image_popup(image_paths, index),
        ).pack()
        tk.Label(
            gallery_body, text="Click the image to enlarge it." if image_paths else "", height=1,
            bg=WINDOW_BACKGROUND_COLOR, fg=HINT_COLOR, font=FONT_HINT, anchor="w",
        ).pack(fill="x", pady=(4, 0))

        right = tk.Frame(columns, bg=WINDOW_BACKGROUND_COLOR)
        right.grid(row=0, column=1, sticky="new")

        # --- Ratings Box ---
        ratings_box, ratings_body = create_box(right, "Ratings")
        ratings_box.pack(fill="x", pady=(0, 10))
        for row, (key, label) in enumerate(RATING_CATEGORIES):
            tk.Label(
                ratings_body, text=label, bg=WINDOW_BACKGROUND_COLOR, anchor="w", width=20, font=FONT_NORMAL,
            ).grid(row=row, column=0, sticky="w", pady=2)
            StarRating(ratings_body, value=entry["ratings"][key], readonly=True).grid(
                row=row, column=1, sticky="w", padx=(8, 0)
            )

        # --- Review Box ---
        review_box, review_body = create_box(right, "Review")
        review_box.pack(fill="x", pady=(0, 10))
        review_text = entry["review"] or "No general review written."
        tk.Label(
            review_body, text=review_text, bg=WINDOW_BACKGROUND_COLOR, justify="left", anchor="w",
            wraplength=480, font=FONT_NORMAL, fg="#222222" if entry["review"] else MUTED_TEXT_COLOR,
        ).pack(fill="x")

        # --- Quote Box ---
        if entry["quote"]:
            quote_box, quote_body = create_box(right, "Quote")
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
            "Delete Entry",
            f"Delete the entry for \u201c{entry['city']}\u201d including all of its images?\n\nThis cannot be undone.",
        ):
            return
        self.store.delete_entry(entry_id)
        self.set_status(f"Deleted the entry for {entry['city']}.")
        self.go_back(self.show_overview)

    def _open_image_popup(self, image_paths, index):
        popup = tk.Toplevel(self.root)
        popup.title("Gallery")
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
                popup.geometry("")   # back to the natural window size
                viewer.set_view_size(windowed_size)
                center_popup(popup, self.root)
            if viewer.fullscreen_button is not None:
                viewer.fullscreen_button.configure(text="Exit Fullscreen" if state["fullscreen"] else "Fullscreen")

        def on_escape(_event=None):
            if state["fullscreen"]:
                toggle_fullscreen()
            else:
                popup.destroy()

        viewer = GalleryViewer(
            popup, image_paths, view_size=windowed_size, start_index=index, on_toggle_fullscreen=toggle_fullscreen,
        )
        viewer.pack(expand=True, padx=BOX_EXTERNAL_PADDING, pady=BOX_EXTERNAL_PADDING)
        popup.bind("<Escape>", on_escape)
        popup.bind("<F11>", toggle_fullscreen)
        popup.bind("<f>", toggle_fullscreen)
        popup.bind("<Left>", lambda _event: viewer.show_previous())
        popup.bind("<Right>", lambda _event: viewer.show_next())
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
        self.form_overlay_parent = None   # set below; the suggestion list floats on top of the whole form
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
        title = f"Edit Entry \u2013 {existing['city']}" if existing else "New Entry"
        tk.Label(header, text=title, font=FONT_TITLE, bg=WINDOW_BACKGROUND_COLOR).pack(side="left")

        if existing:
            tk.Button(
                header, text="Cancel", font=self.button_font, fg=DANGER_COLOR, width=14,
                command=lambda: self.show_entry_detail(existing["id"]),
            ).pack(side="right")
        else:
            tk.Button(
                header, text="Clear Form", font=self.button_font, fg=DANGER_COLOR, width=14,
                command=self._clear_form,
            ).pack(side="right")
        tk.Button(
            header, text="Save Changes" if existing else "Save Entry", font=self.button_font, fg=GO_COLOR,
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
        box, body = create_box(parent, "Place")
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

        label(0, "City / Place", required=True)
        tk.Entry(body, textvariable=self.form_city_var).grid(row=0, column=1, sticky="ew", padx=(10, 0))

        # --- Country Name (with suggestions) ---
        label(
            1, "Country",
            help_text="Start typing a country name, e.g. Germany, and pick it from the list. "
                      "The country code below is filled in automatically.",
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
            2, "Country Code", required=True,
            help_text="Two-letter country code (ISO 3166-1 alpha-2), e.g. DE or JP. You can also type it directly; "
                      "the country name is then filled in. If no flag icon exists for the code, "
                      "the code itself is shown on the cards.",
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

        label(3, "Approx. Population", required=True,
              help_text="Approximate number of inhabitants as a whole number, e.g. 1460000.")
        tk.Entry(body, textvariable=self.form_population_var).grid(row=3, column=1, sticky="ew", padx=(10, 0))

    def _on_country_changed(self, *_args):
        """The code field changed: keep it to two uppercase letters, mirror the country name and validate."""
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
            self.form_country_status.configure(text="\u2717 Unknown country code", fg=DANGER_COLOR)
        else:
            self.form_country_status.configure(text="")

    def _on_country_name_key(self, event):
        """The name field was edited: fill in the code on an exact match and update the suggestions."""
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
            results = []   # the typed text already is the full name
        self.form_country_suggestions = results
        self.form_country_list.delete(0, tk.END)
        if not results:
            self.form_country_list.place_forget()
            return

        for code, name in results:
            self.form_country_list.insert(tk.END, f"{name}  ({code})")
        # Position the list directly below the country field, floating above everything else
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
        """Hide the list once focus has left both the country field and the list itself."""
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
            parent, "Ratings",
            help_text=f"Click a star to set a rating from 0 to {MAX_RATING}. The small circle on the left sets it to 0.",
        )
        box.pack(fill="x", pady=(0, 10))
        self.form_rating_widgets = {}
        for row, (key, label) in enumerate(RATING_CATEGORIES):
            label_holder = tk.Frame(body, bg=WINDOW_BACKGROUND_COLOR)
            label_holder.grid(row=row, column=0, sticky="w", pady=2)
            tk.Label(
                label_holder, text=label, bg=WINDOW_BACKGROUND_COLOR, anchor="w", width=19, font=FONT_NORMAL,
            ).pack(side="left")
            create_help_icon(label_holder, RATING_DESCRIPTIONS.get(key, "")).pack(side="left", padx=(2, 0))
            stars = StarRating(
                body, value=existing["ratings"][key] if existing else 0, command=self._update_form_average,
            )
            stars.grid(row=row, column=1, sticky="w", padx=(8, 0))
            self.form_rating_widgets[key] = stars

        self.form_average_label = tk.Label(
            body, bg=WINDOW_BACKGROUND_COLOR, font=FONT_BOLD, fg=HINT_COLOR, anchor="w",
        )
        self.form_average_label.grid(row=len(RATING_CATEGORIES), column=0, columnspan=2, sticky="w", pady=(6, 0))

    def _update_form_average(self):
        values = [widget.get() for widget in self.form_rating_widgets.values()]
        average = sum(values) / len(values) if values else 0
        self.form_average_label.configure(text=f"Average: {average:.1f} / {MAX_RATING}")

    def _build_form_category_box(self, parent):
        box, body = create_box(parent, "Verdict", required=True)
        box.pack(fill="x", pady=(0, 10))
        self.form_verdict_vars = {}
        for verdict in VERDICTS:
            variable = tk.BooleanVar(value=self.form_category_var.get() == verdict)
            self.form_verdict_vars[verdict] = variable
            tk.Checkbutton(
                body, text=verdict, variable=variable, command=lambda v=verdict: self._on_verdict_toggled(v),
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
            parent, "Last Visited",
            help_text="Optional. When you were last there, as YYYY-MM-DD. "
                      "A month or a year only is fine too (YYYY-MM or YYYY).",
        )
        box.pack(fill="x", pady=(0, 10))
        tk.Entry(body, textvariable=self.form_last_visited_var, width=14).pack(side="left")
        tk.Button(
            body, text="Today", width=8,
            command=lambda: self.form_last_visited_var.set(datetime.now().strftime("%Y-%m-%d")),
        ).pack(side="left", padx=(8, 0))

    def _build_form_images_box(self, parent):
        box, body = create_box(
            parent, "Images",
            help_text=(
                f"Add up to {MAX_IMAGES} images of the place or your trip.\n"
                "The first image is used as the cover photo on the overview card. "
                "Use the arrow buttons below an image to change the order."
            ),
        )
        box.pack(fill="x", pady=(0, 10))

        self.form_images_frame = tk.Frame(body, bg=WINDOW_BACKGROUND_COLOR)
        self.form_images_frame.pack(fill="x")

        controls = tk.Frame(body, bg=WINDOW_BACKGROUND_COLOR)
        controls.pack(fill="x", pady=(8, 0))
        self.form_add_images_button = tk.Button(
            controls, text="Add Images\u2026", width=BUTTON_WIDTH, command=self._add_form_images,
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
            tk.Button(buttons, text="\u25C0", width=2, command=lambda i=position: self._move_form_image(i, -1)).pack(side="left")
            tk.Button(buttons, text="\u2715", width=2, fg=DANGER_COLOR, command=lambda i=position: self._remove_form_image(i)).pack(side="left", padx=2)
            tk.Button(buttons, text="\u25B6", width=2, command=lambda i=position: self._move_form_image(i, 1)).pack(side="left")

        count = len(self.form_images)
        self.form_image_counter.configure(text=f"{count} / {MAX_IMAGES}")
        self.form_add_images_button.configure(state=tk.NORMAL if count < MAX_IMAGES else tk.DISABLED)

    def _add_form_images(self):
        remaining = MAX_IMAGES - len(self.form_images)
        if remaining <= 0:
            messagebox.showinfo("Limit Reached", f"You can add up to {MAX_IMAGES} images per entry.")
            return
        paths = filedialog.askopenfilenames(
            parent=self.root, title="Select Images", initialdir=self._dialog_dir("images"),
            filetypes=[("Images", IMAGE_FILE_PATTERN), ("All files", "*.*")],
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
            notes.append(f"Only {MAX_IMAGES} images are allowed per entry; the rest was skipped.")
        if unreadable:
            notes.append("These files are not valid images and were skipped:\n- " + "\n- ".join(unreadable))
        if notes:
            messagebox.showwarning("Images", "\n\n".join(notes))

    def _remove_form_image(self, index):
        del self.form_images[index]
        self._refresh_form_images()

    def _move_form_image(self, index, delta):
        target = index + delta
        if 0 <= target < len(self.form_images):
            self.form_images[index], self.form_images[target] = self.form_images[target], self.form_images[index]
            self._refresh_form_images()

    def _build_form_reviews_box(self, parent, existing):
        box, body = create_box(parent, "Reviews")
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

        title_row("General Review", "Optional. A longer, free-form review of the place.")
        self.form_review_text = text_widget(6)

        short_counter = title_row(
            "Short Review",
            f"Optional. Shown on the overview card. Limited to {SHORT_REVIEW_MAX_LENGTH} characters.",
            with_counter=True,
        )
        self.form_short_text = text_widget(3)

        quote_counter = title_row(
            "Quote",
            f"Optional. A line or quote about the place, shown in italics on the rating card. "
            f"Limited to {QUOTE_MAX_LENGTH} characters.",
            with_counter=True,
        )
        self.form_quote_text = text_widget(3, italic=True)

        if existing:
            self.form_review_text.insert("1.0", existing["review"])
            self.form_short_text.insert("1.0", existing["short_review"])
            self.form_quote_text.insert("1.0", existing["quote"])

        # The limiter also initialises the live character counters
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
        return messagebox.askyesno("Unsaved Changes", "You have unsaved changes. Leave this page and discard them?")

    def _clear_form(self):
        if self._form_snapshot() != self.form_snapshot:
            if not messagebox.askyesno("Clear Form", "Clear all fields of this form?"):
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
            errors.append("Please enter a city or place name.")
        if not is_valid_country_code(country):
            errors.append("Please enter a valid two-letter country code (e.g. DE), or pick a country by name.")
        if population is None:
            errors.append("Please enter the approximate population as a whole number.")
        if category not in VERDICTS:
            errors.append("Please choose a verdict: Good, OK or Bad.")
        if last_visited is None:
            errors.append("Last Visited must look like 2024-05-17 (a month like 2024-05 or a year like 2024 also works).")
        if errors:
            messagebox.showwarning("Input Error", "\n".join(f"\u2022 {error}" for error in errors))
            return

        duplicate = any(
            entry["id"] != self.form_entry_id
            and entry["city"].strip().lower() == city.lower()
            and entry["country"] == country
            for entry in self.store.entries
        )
        if duplicate and not messagebox.askyesno(
            "Duplicate Entry", f"There is already an entry for {city} ({country}).\n\nCreate another one anyway?"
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

        message = f"Saved the entry for {city}."
        if removed_from_wishlist:
            message += f" Removed from wishlist: {', '.join(removed_from_wishlist)}."
        self.leave_guard = None
        self.show_entry_detail(entry_id)
        self.set_status(message, GO_COLOR)

    # --- Profile Page ---
    def _build_profile_page(self, page):
        tk.Label(page, text="Your Profile", font=FONT_TITLE, bg=WINDOW_BACKGROUND_COLOR).pack(anchor="w", pady=(0, 8))
        scroll = ScrollableFrame(page)
        scroll.pack(fill="both", expand=True)
        body = scroll.inner
        self.page_scrollable = scroll

        # --- Navigation Buttons ---
        button_options = {"font": self.button_font, "anchor": "w", "padx": 14, "pady": 8}
        tk.Button(
            body, text=f"Wishlist   ({len(self.store.wishlist)} places)  \u203A", command=self.open_wishlist, **button_options,
        ).pack(fill="x", pady=(0, 8))
        ranked = sum(len(ids) for ids in self.store.rankings.values())
        tk.Button(
            body, text=f"Ranking List   ({ranked} places)  \u203A", command=self.open_ranking, **button_options,
        ).pack(fill="x", pady=(0, 10))

        # --- Statistics ---
        self._build_stats_box(body)

        # --- Top Places ---
        ranked_entries = sorted(self.store.entries, key=average_rating, reverse=True)
        best = ranked_entries[:3]
        worst = sorted(ranked_entries[3:], key=average_rating)[:3]
        self._build_top_places_box(body, "Top 3 Best Rated Places", best, GO_COLOR)
        self._build_top_places_box(body, "Top 3 Worst Rated Places", worst, DANGER_COLOR)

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
        box, body = create_box(parent, "Statistics")
        box.pack(fill="x", pady=(0, 10))
        for column in range(3):
            body.grid_columnconfigure(column, weight=1, uniform="stats")

        # --- Visited Panel ---
        country_counts = {}
        for entry in entries:
            country_counts[entry["country"]] = country_counts.get(entry["country"], 0) + 1

        visited = self._create_stat_panel(body, "Visited")
        visited.grid(row=0, column=0, sticky="new", padx=(0, 12), pady=(0, 12))
        self._add_stat_row(visited, "Cities", str(len(entries)))
        self._add_stat_row(visited, "Countries", str(len(country_counts)))

        # --- Population Panel ---
        with_population = [entry for entry in entries if entry["population"]]
        population_panel = self._create_stat_panel(body, "Population")
        population_panel.grid(row=0, column=1, sticky="new", padx=12, pady=(0, 12))
        if with_population:
            largest = max(with_population, key=lambda entry: entry["population"])
            smallest = min(with_population, key=lambda entry: entry["population"])
            self._add_stat_row(
                population_panel, "Most inhabitants",
                f"{largest['city']} ({largest['country']}) \u00B7 {format_population(largest['population'])}",
            )
            self._add_stat_row(
                population_panel, "Fewest inhabitants",
                f"{smallest['city']} ({smallest['country']}) \u00B7 {format_population(smallest['population'])}",
            )
        else:
            self._add_stat_row(population_panel, "No data yet", "\u2014")

        # --- Verdict Panel ---
        verdict_panel = self._create_stat_panel(body, "Verdicts")
        verdict_panel.grid(row=0, column=2, sticky="new", padx=(12, 0), pady=(0, 12))
        for verdict in VERDICTS:
            count = sum(1 for entry in entries if entry["category"] == verdict)
            percent = f" ({round(100 * count / len(entries))}%)" if entries else ""
            self._add_stat_row(verdict_panel, verdict, f"{count}{percent}", VERDICT_COLORS[verdict])

        # --- Countries Panel ---
        countries_panel = self._create_stat_panel(body, "Cities per Country")
        countries_panel.grid(row=1, column=0, sticky="new", padx=(0, 12))
        if country_counts:
            for code, count in sorted(country_counts.items(), key=lambda item: (-item[1], item[0])):
                row = tk.Frame(countries_panel, bg=WINDOW_BACKGROUND_COLOR)
                row.pack(fill="x", pady=1)
                create_flag_label(row, code, height=16, show_code=True).pack(side="left")
                tk.Label(
                    row, text=f"{count} {'city' if count == 1 else 'cities'}", bg=WINDOW_BACKGROUND_COLOR,
                    font=FONT_BOLD,
                ).pack(side="right")
        else:
            self._add_stat_row(countries_panel, "No data yet", "\u2014")

        # --- Best Per Category Panel ---
        best_panel = self._create_stat_panel(body, "Best Place per Category")
        best_panel.grid(row=1, column=1, columnspan=2, sticky="new", padx=(12, 0))
        for key, label in RATING_CATEGORIES:
            if entries:
                top = max(entries, key=lambda entry: (entry["ratings"][key], average_rating(entry)))
                value = f"{top['city']} ({top['country']}) \u00B7 {top['ratings'][key]}/{MAX_RATING}"
            else:
                value = "\u2014"
            self._add_stat_row(best_panel, label, value)

    def _build_top_places_box(self, parent, title, entries, accent):
        box, body = create_box(parent, title)
        box.pack(fill="x", pady=(0, 10))
        if not entries:
            tk.Label(
                body, text="Not enough rated places yet.", bg=WINDOW_BACKGROUND_COLOR, fg=MUTED_TEXT_COLOR,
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
        tk.Label(header, text="Wishlist", font=FONT_TITLE, bg=WINDOW_BACKGROUND_COLOR).pack(side="left", padx=16)

        box, body = create_box(page, "Places I Want to Visit")
        box.pack(fill="both", expand=True)

        add_row = tk.Frame(body, bg=WINDOW_BACKGROUND_COLOR)
        add_row.pack(fill="x")
        self.wishlist_var = tk.StringVar()
        entry = tk.Entry(add_row, textvariable=self.wishlist_var, width=40)
        entry.pack(side="left")
        entry.bind("<Return>", lambda _event: self._add_wishlist_item())
        tk.Button(add_row, text="Add", width=10, command=self._add_wishlist_item).pack(side="left", padx=(6, 0))
        entry.focus_set()

        saved_sort = self.store.config.get("wishlist_sort")
        self.wishlist_sort_var = tk.StringVar(value=saved_sort if saved_sort in WISHLIST_SORT_OPTIONS else WISHLIST_SORT_NEWEST)
        sort_combo = ttk.Combobox(
            add_row, textvariable=self.wishlist_sort_var, values=WISHLIST_SORT_OPTIONS, state="readonly", width=20,
        )
        sort_combo.pack(side="right")
        sort_combo.bind("<<ComboboxSelected>>", self._on_wishlist_sort_changed)
        tk.Label(add_row, text="Sort by:", bg=WINDOW_BACKGROUND_COLOR, font=FONT_BOLD).pack(side="right", padx=(0, 6))

        tk.Label(
            body, text="Places are removed automatically as soon as you create a rating card with the same name.",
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
        tk.Button(
            buttons, text="Create Entry\u2026", font=self.button_font, fg=GO_COLOR, width=BUTTON_WIDTH,
            command=self._create_entry_from_wishlist,
        ).pack(side="left")
        tk.Button(
            buttons, text="Remove Selected", font=self.button_font, fg=DANGER_COLOR, width=BUTTON_WIDTH,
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
        if mode == WISHLIST_SORT_NEWEST:
            names.reverse()
        elif mode == WISHLIST_SORT_AZ:
            names.sort(key=str.lower)
        elif mode == WISHLIST_SORT_ZA:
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
            messagebox.showinfo("Already Rated", f"You already have a rating card for \u201c{name}\u201d.")
            return
        if any(item.lower() == key for item in self.store.wishlist):
            messagebox.showinfo("Already Listed", f"\u201c{name}\u201d is already on your wishlist.")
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
        tk.Label(header, text="Ranking List", font=FONT_TITLE, bg=WINDOW_BACKGROUND_COLOR).pack(side="left", padx=16)
        tk.Label(
            header, text="Select a place and move it up or down. Double-click opens its rating card.",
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
                body, text=verdict, font=(FONT_FAMILY, 11, "bold"), fg=VERDICT_COLORS[verdict],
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
            tk.Button(buttons, text="\u2B06 Up", width=7, command=lambda v=verdict: self._move_rank(v, -1)).pack(side="left")
            tk.Button(buttons, text="\u2B07 Down", width=7, command=lambda v=verdict: self._move_rank(v, 1)).pack(side="left", padx=4)
            tk.Button(buttons, text="Position\u2026", width=9, command=lambda v=verdict: self._set_rank_position(v)).pack(side="left")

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
            "Set Position", f"New position for {entry['city']} (1\u2013{len(ids)}):",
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
    def export_data(self):
        default_name = f"TravelLog_Export_{datetime.now():%Y-%m-%d}.zip"
        path = filedialog.asksaveasfilename(
            parent=self.root, title="Export Data", initialdir=self._dialog_dir("export"),
            initialfile=default_name, defaultextension=".zip", filetypes=[("Travel-Log archive", "*.zip")],
        )
        if not path:
            return
        self._remember_dir("export", os.path.dirname(path))
        try:
            self.store.export_archive(path)
        except OSError as error:
            messagebox.showerror("Export Failed", f"Could not write the export file:\n{error}")
            return
        messagebox.showinfo(
            "Export Complete",
            f"Exported {len(self.store.entries)} entries with their images and the country icons to:\n{path}",
        )

    def _ask_import_mode(self):
        """Small dialog with three choices. Returns 'merge', 'replace' or None."""
        result = {"mode": None}
        dialog = tk.Toplevel(self.root)
        dialog.title("Import Data")
        dialog.configure(bg=WINDOW_BACKGROUND_COLOR)
        dialog.transient(self.root)
        dialog.resizable(False, False)

        tk.Label(
            dialog, bg=WINDOW_BACKGROUND_COLOR, justify="left", font=FONT_NORMAL,
            text="How should the data be imported?\n\n"
                 "Merge: new entries are added, existing entries stay untouched.\n"
                 "Replace: all current entries and images are replaced by the imported data.",
        ).pack(padx=16, pady=(16, 10))

        def choose(mode):
            result["mode"] = mode
            dialog.destroy()

        buttons = tk.Frame(dialog, bg=WINDOW_BACKGROUND_COLOR)
        buttons.pack(pady=(0, 14))
        tk.Button(buttons, text="Merge", font=self.button_font, fg=GO_COLOR, width=12, command=lambda: choose("merge")).pack(side="left", padx=4)
        tk.Button(buttons, text="Replace", font=self.button_font, fg=DANGER_COLOR, width=12, command=lambda: choose("replace")).pack(side="left", padx=4)
        tk.Button(buttons, text="Cancel", width=12, command=lambda: choose(None)).pack(side="left", padx=4)

        dialog.protocol("WM_DELETE_WINDOW", lambda: choose(None))
        center_popup(dialog, self.root)
        dialog.wait_visibility()
        dialog.grab_set()
        self.root.wait_window(dialog)
        return result["mode"]

    def import_data(self):
        path = filedialog.askopenfilename(
            parent=self.root, title="Import Data", initialdir=self._dialog_dir("import"),
            filetypes=[("Travel-Log archive", "*.zip"), ("All files", "*.*")],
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
        message = f"Imported {added} entries."
        if skipped:
            message += f" Skipped {skipped} that already existed."
        if mode == "replace":
            message += " A backup of the previous data was saved in the backups folder."
        messagebox.showinfo("Import Complete", message)
        self.set_status(message, GO_COLOR)

    # --- Country Icons ---
    def show_icon_requirements(self):
        messagebox.showinfo(
            "Country Icon Requirements",
            "Country icons are shown instead of the country code on rating cards.\n\n"
            "\u2022 File name = two-letter country code (ISO 3166-1 alpha-2), e.g. DE.png or JP.png\n"
            "\u2022 Image formats: PNG, JPG or WEBP\n"
            "\u2022 Aspect ratio 3:2 (width : height), e.g. 300 \u00D7 200 px\n"
            f"\u2022 Imported icons are stored as {FLAG_STORE_SIZE[0]} \u00D7 {FLAG_STORE_SIZE[1]} px PNG files\n\n"
            "If no icon exists for a code, the code itself is shown.\n\n"
            f"Icon folder:\n{FLAGS_DIR}",
        )

    def import_country_icons(self):
        paths = filedialog.askopenfilenames(
            parent=self.root, title="Import Country Icons", initialdir=self._dialog_dir("flags"),
            filetypes=[("Images", "*.png *.jpg *.jpeg *.webp"), ("All files", "*.*")],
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
            lines.append(f"Imported {len(imported)} icon(s): {', '.join(imported)}")
        if rejected:
            lines.append("Rejected:\n- " + "\n- ".join(rejected))
        (messagebox.showwarning if rejected else messagebox.showinfo)("Country Icons", "\n\n".join(lines))

        if imported:
            self._rebuild_current_page()

    def _rebuild_current_page(self):
        """Refresh the visible page so newly imported icons show up (only pages without unsaved input)."""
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