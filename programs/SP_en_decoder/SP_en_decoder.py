import tkinter as tk
import tkinter.font as tkFont
from tkinter import filedialog, messagebox, ttk
from pathlib import Path
import os
import queue
import sys
import threading
import base64
import bz2
import codecs
import gzip
import lzma
import urllib.parse
import zlib

from tkinterdnd2 import DND_FILES, TkinterDnD

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from helper.SP_footer_picture import add_footer
from helper.SP_window_utils import center_window


# --- Configuration ---
WINDOW_BACKGROUND_COLOR = "#E6E6E6"
GROUP_BORDER_COLOR = "#A7A7A7"
SIDEBAR_WIDTH = 210
BOX_BORDER_THICKNESS = 0.5
BOX_INTERNAL_PADDING = 4
BOX_EXTERNAL_PADDING = 10
FILE_BUTTON_WIDTH = 14

HINT_COLOR = "#1B5FA8"
DANGER_COLOR = "#C55E5E"
GO_COLOR = "#3A8B63"
MUTED_TEXT_COLOR = "#666666"
DROP_ZONE_COLOR = "#F2F2F2"
DROP_ZONE_ACTIVE_COLOR = "#D5E8DD"
PROGRESS_TROUGH_COLOR = "#929292"
TOOLTIP_BACKGROUND_COLOR = "#FFFFE1"

MAX_FILE_SIZE = 100 * 1024 * 1024  # largest input file in bytes; files are processed in memory
MAX_DISPLAY_CHARS = 2_000_000     # longer results are not shown in the output box
MAX_DECOMPRESSED_SIZE = 200 * 1024 * 1024  # decompressing stops with an error above this size ("zip bombs")
POLL_INTERVAL_MS = 40             # how often the UI checks the background worker

KIND_TEXT = "text"
KIND_FILE = "file"
KIND_OPTIONS = [(KIND_TEXT, "Text"), (KIND_FILE, "File")]

DROP_PROMPT = "Drop a file here"
NO_RESULT_PROMPT = "No result yet"
NO_METHOD_INFO = "Select a method from the list to see its format info."


# --- Codec definitions ---
# Every entry in CODECS below fully describes one method. There are three kinds:
#
#   "bytes" - turns any data into a text code and back, so it handles any file:
#             encode(data: bytes) -> str,   decode(code: str) -> bytes
#   "text"  - works on characters (ciphers etc.), so it only handles text:
#             encode(text: str) -> str,     decode(text: str) -> str
#   "raw"   - turns bytes into bytes in both directions (compression); needs
#             an "extension" (e.g. ".gz") used to name the saved file:
#             encode(data: bytes) -> bytes, decode(data: bytes) -> bytes
# Functions may raise ValueError (or a subclass, e.g. UnicodeEncodeError or
# binascii.Error, which are both ValueError subclasses) on invalid input -
# convert() catches this generically.

# --- Byte-based codecs ---
def _strip_whitespace(code):
    # Files usually wrap long lines and end with a newline. None of these
    # formats can contain whitespace, so it is safe to ignore when decoding.
    return "".join(code.split())

def _hex_encode(data):
    return data.hex()
def _hex_decode(code):
    return bytes.fromhex(code)

def _base64_encode(data):
    return base64.b64encode(data).decode("ascii")
def _base64_decode(code):
    return base64.b64decode(_strip_whitespace(code).encode("ascii"), validate=True)

def _base32_encode(data):
    return base64.b32encode(data).decode("ascii")
def _base32_decode(code):
    return base64.b32decode(_strip_whitespace(code).encode("ascii"))

def _base85_encode(data):
    return base64.b85encode(data).decode("ascii")
def _base85_decode(code):
    return base64.b85decode(_strip_whitespace(code).encode("ascii"))

_BINARY_TABLE = [format(value, "08b") for value in range(256)]  # a lookup is much faster than formatting every byte of a big file
def _binary_encode(data):
    return " ".join(map(_BINARY_TABLE.__getitem__, data))
def _binary_decode(code):
    values = []
    for chunk in code.split():
        value = int(chunk, 2)
        if not (0 <= value <= 255):
            raise ValueError(f"'{chunk}' is not a single byte (0-255) in binary")
        values.append(value)
    return bytes(values)

_OCTAL_TABLE = [format(value, "03o") for value in range(256)]
def _octal_encode(data):
    return " ".join(map(_OCTAL_TABLE.__getitem__, data))
def _octal_decode(code):
    values = []
    for chunk in code.split():
        value = int(chunk, 8)
        if not (0 <= value <= 255):
            raise ValueError(f"'{chunk}' is not a single byte (0-255) in octal")
        values.append(value)
    return bytes(values)

def _url_encode(data):
    return urllib.parse.quote_from_bytes(data, safe="")
def _url_decode(code):
    return urllib.parse.unquote_to_bytes(code)

_URLSAFE_TO_STANDARD = str.maketrans("-_", "+/")
def _base64url_encode(data):
    return base64.urlsafe_b64encode(data).decode("ascii")
def _base64url_decode(code):
    code = _strip_whitespace(code)
    if "+" in code or "/" in code:
        raise ValueError("'+' and '/' are not part of the URL-safe alphabet")
    code += "=" * (-len(code) % 4)  # URL-safe Base64 is often written without '=' padding
    return base64.b64decode(code.translate(_URLSAFE_TO_STANDARD).encode("ascii"), validate=True)

def _base64mime_encode(data):
    return base64.encodebytes(data).decode("ascii").rstrip("\n")  # lines of 76 characters

def _hexdump_encode(data):
    lines = []
    for offset in range(0, len(data), 16):
        chunk = data[offset:offset + 16]
        left = " ".join(f"{value:02x}" for value in chunk[:8])
        right = " ".join(f"{value:02x}" for value in chunk[8:])
        text = "".join(chr(value) if 32 <= value < 127 else "." for value in chunk)
        lines.append(f"{offset:08x}  {left:<23}  {right:<23}  |{text}|")
    return "\n".join(lines)
def _hexdump_decode(code):
    values = bytearray()
    for line in code.splitlines():
        tokens = line.split("|", 1)[0].split()  # everything before the text column
        if not tokens:
            continue
        int(tokens[0], 16)  # the offset column; raises ValueError if it is not hexadecimal
        for token in tokens[1:]:
            if len(token) != 2:
                raise ValueError(f"'{token}' is not a hex byte")
            values += bytes.fromhex(token)
    return bytes(values)

# --- Raw codecs (bytes in, bytes out) ---
_DECOMPRESS_ERRORS = (OSError, EOFError, zlib.error, lzma.LZMAError)

def _decompress(make_decompressor, data):
    if not data:
        raise ValueError("there is no data to decompress")
    result = bytearray()
    try:
        while data:
            decompressor = make_decompressor()
            result += decompressor.decompress(data, MAX_DECOMPRESSED_SIZE - len(result) + 1)
            if len(result) > MAX_DECOMPRESSED_SIZE:
                raise ValueError(f"the decompressed data is larger than {format_size(MAX_DECOMPRESSED_SIZE)}")
            if not decompressor.eof:
                raise ValueError("the compressed data is incomplete or corrupt")
            data = decompressor.unused_data
    except _DECOMPRESS_ERRORS as error:
        raise ValueError(str(error)) from None
    return bytes(result)

def _gzip_encode(data):
    return gzip.compress(data, mtime=0)  # mtime=0: the same input always gives the same output
def _gzip_decode(data):
    return _decompress(lambda: zlib.decompressobj(wbits=31), data)  # wbits=31: gzip container

def _bzip2_encode(data):
    return bz2.compress(data)
def _bzip2_decode(data):
    return _decompress(bz2.BZ2Decompressor, data)

def _lzma_encode(data):
    return lzma.compress(data)
def _lzma_decode(data):
    return _decompress(lzma.LZMADecompressor, data)

# --- Text-based codecs ---
def _rot13_encode(text):
    return codecs.encode(text, "rot13")
def _rot13_decode(text):
    return codecs.encode(text, "rot13")  # ROT13 is its own inverse

def _atbash_encode(text):
    result = []
    for ch in text:
        if "A" <= ch <= "Z":
            result.append(chr(ord("Z") - (ord(ch) - ord("A"))))
        elif "a" <= ch <= "z":
            result.append(chr(ord("z") - (ord(ch) - ord("a"))))
        else:
            result.append(ch)
    return "".join(result)
def _atbash_decode(text):
    return _atbash_encode(text)  # mirroring the alphabet twice returns the original

MORSE_CODE = {
    "A": ".-", "B": "-...", "C": "-.-.", "D": "-..", "E": ".", "F": "..-.",
    "G": "--.", "H": "....", "I": "..", "J": ".---", "K": "-.-", "L": ".-..",
    "M": "--", "N": "-.", "O": "---", "P": ".--.", "Q": "--.-", "R": ".-.",
    "S": "...", "T": "-", "U": "..-", "V": "...-", "W": ".--", "X": "-..-",
    "Y": "-.--", "Z": "--..",
    "0": "-----", "1": ".----", "2": "..---", "3": "...--", "4": "....-",
    "5": ".....", "6": "-....", "7": "--...", "8": "---..", "9": "----.",
    ".": ".-.-.-", ",": "--..--", "?": "..--..", "'": ".----.", "!": "-.-.--",
    "/": "-..-.", "(": "-.--.", ")": "-.--.-", "&": ".-...", ":": "---...",
    ";": "-.-.-.", "=": "-...-", "+": ".-.-.", "-": "-....-", "_": "..--.-",
    '"': ".-..-.", "$": "...-..-", "@": ".--.-.",
}
REVERSE_MORSE = {code: char for char, code in MORSE_CODE.items()}
def _morse_encode(text):
    # Words (split on whitespace) are separated by " / "; letters within a
    # word are separated by a single space.
    encoded_words = []
    for word in text.split():
        letters = []
        for ch in word.upper():
            if ch not in MORSE_CODE:
                raise ValueError(f"'{ch}' has no Morse code representation")
            letters.append(MORSE_CODE[ch])
        encoded_words.append(" ".join(letters))
    return " / ".join(encoded_words)
def _morse_decode(text):
    text = text.strip()
    if not text:
        return ""
    decoded_words = []
    for word in text.split(" / "):
        chars = []
        for code in word.split():
            if code not in REVERSE_MORSE:
                raise ValueError(f"'{code}' is not a valid Morse code sequence")
            chars.append(REVERSE_MORSE[code])
        decoded_words.append("".join(chars))
    return " ".join(decoded_words)

NATO_WORDS = {
    "A": "Alpha", "B": "Bravo", "C": "Charlie", "D": "Delta", "E": "Echo",
    "F": "Foxtrot", "G": "Golf", "H": "Hotel", "I": "India", "J": "Juliett",
    "K": "Kilo", "L": "Lima", "M": "Mike", "N": "November", "O": "Oscar",
    "P": "Papa", "Q": "Quebec", "R": "Romeo", "S": "Sierra", "T": "Tango",
    "U": "Uniform", "V": "Victor", "W": "Whiskey", "X": "X-ray", "Y": "Yankee",
    "Z": "Zulu",
    "0": "Zero", "1": "One", "2": "Two", "3": "Three", "4": "Four",
    "5": "Five", "6": "Six", "7": "Seven", "8": "Eight", "9": "Nine",
}
REVERSE_NATO = {word.upper(): char for char, word in NATO_WORDS.items()}
SPACE_TOKEN = "//"  # two characters, so it can never collide with a single
                     # passed-through character (see _nato_encode/_a1z26_encode)
def _nato_encode(text):
    tokens = []
    for ch in text:
        if ch == " ":
            tokens.append(SPACE_TOKEN)
        elif ch.upper() in NATO_WORDS:
            tokens.append(NATO_WORDS[ch.upper()])
        else:
            tokens.append(ch)
    return " ".join(tokens)
def _nato_decode(text):
    chars = []
    for token in text.split():
        if token == SPACE_TOKEN:
            chars.append(" ")
        elif token.upper() in REVERSE_NATO:
            chars.append(REVERSE_NATO[token.upper()])
        elif len(token) == 1:
            chars.append(token)
        else:
            raise ValueError(f"'{token}' is not a recognized NATO alphabet word")
    return "".join(chars)

def _a1z26_encode(text):
    tokens = []
    for ch in text:
        if ch == " ":
            tokens.append(SPACE_TOKEN)
        elif "A" <= ch.upper() <= "Z":
            tokens.append(str(ord(ch.upper()) - ord("A") + 1))
        else:
            tokens.append(ch)
    return " ".join(tokens)
def _a1z26_decode(text):
    chars = []
    for token in text.split():
        if token == SPACE_TOKEN:
            chars.append(" ")
        elif token.isdigit() and 1 <= int(token) <= 26:
            chars.append(chr(ord("A") + int(token) - 1))
        elif len(token) == 1:
            chars.append(token)
        else:
            raise ValueError(f"'{token}' is not a valid A1Z26 token")
    return "".join(chars)

LEET_MAP = {"a": "4", "b": "8", "e": "3", "g": "9", "i": "1", "o": "0", "s": "5", "t": "7"}
REVERSE_LEET = {digit: letter for letter, digit in LEET_MAP.items()}
def _leet_encode(text):
    return "".join(LEET_MAP.get(ch.lower(), ch) for ch in text)
def _leet_decode(text):
    return "".join(REVERSE_LEET.get(ch, ch) for ch in text)

# --- Codec registry ---
CODECS = {
    "Hex": {
        "kind": "bytes",
        "encode": _hex_encode,
        "decode": _hex_decode,
        "info": "Allowed characters: 0-9 and a-f/A-F (two hex digits per byte).\n"
                "Example: 'Hi' -> '4869'",
    },
    "Base64": {
        "kind": "bytes",
        "encode": _base64_encode,
        "decode": _base64_decode,
        "info": "Allowed characters: A-Z, a-z, 0-9, '+', '/', padded with '='.\n"
                "Example: 'Hi' -> 'SGk='",
    },
    "Base32": {
        "kind": "bytes",
        "encode": _base32_encode,
        "decode": _base32_decode,
        "info": "Allowed characters: A-Z and 2-7, padded with '='.\n"
                "Example: 'Hi' -> 'JBUQ===='",
    },
    "Base85": {
        "kind": "bytes",
        "encode": _base85_encode,
        "decode": _base85_decode,
        "info": "Allowed characters: a wide range of printable ASCII letters,\n"
                "digits and punctuation.\n"
                "Example: 'Hi' -> 'NNE'",
    },
    "Binary": {
        "kind": "bytes",
        "encode": _binary_encode,
        "decode": _binary_decode,
        "info": "Allowed characters: '0' and '1', grouped into 8-digit bytes\n"
                "separated by spaces.\n"
                "Example: 'Hi' -> '01001000 01101001'",
    },
    "Octal": {
        "kind": "bytes",
        "encode": _octal_encode,
        "decode": _octal_decode,
        "info": "Allowed characters: digits 0-7, grouped into 3-digit bytes\n"
                "separated by spaces.\n"
                "Example: 'Hi' -> '110 151'",
    },
    "URL Encoding": {
        "kind": "bytes",
        "encode": _url_encode,
        "decode": _url_decode,
        "info": "Reserved characters become '%' followed by two hex digits;\n"
                "letters, digits and '-_.~' stay unchanged. Malformed '%..'\n"
                "sequences are left as-is instead of raising an error.\n"
                "Example: 'Hello, World!' -> 'Hello%2C%20World%21'",
    },
    "ROT13": {
        "kind": "text",
        "encode": _rot13_encode,
        "decode": _rot13_decode,
        "info": "Every letter is shifted 13 places through the alphabet;\n"
                "case and non-letters stay unchanged. Applying it twice\n"
                "returns the original text, so Encode and Decode do exactly\n"
                "the same thing here.\n"
                "Example: 'Hello' -> 'Uryyb'",
    },
    "Atbash Cipher": {
        "kind": "text",
        "encode": _atbash_encode,
        "decode": _atbash_decode,
        "info": "Each letter A-Z/a-z is mirrored in the alphabet (A<->Z,\n"
                "B<->Y, ...); case is preserved, and anything else (accented\n"
                "letters, digits, punctuation) stays unchanged. Just like\n"
                "ROT13, this cipher is its own inverse.\n"
                "Example: 'Hello' -> 'Svool'",
    },
    "Morse Code": {
        "kind": "text",
        "encode": _morse_encode,
        "decode": _morse_decode,
        "info": "Allowed characters: letters, digits and common punctuation\n"
                "(.,?'!/()&:;=+-_\"$@); anything else can't be encoded.\n"
                "Dots/dashes within one letter have no separator, letters\n"
                "within a word are separated by a space, and words by ' / '.\n"
                "Decoded text always comes out upper-case.\n"
                "Example: 'Hi there' -> '.... .. / - .... . .-. .'",
    },
    "NATO Phonetic Alphabet": {
        "kind": "text",
        "encode": _nato_encode,
        "decode": _nato_decode,
        "info": "Letters and digits become their phonetic spelling word\n"
                "(Alpha, Bravo, ... Zero, One, ...), separated by spaces; a\n"
                "space in the input becomes '//'. Other characters pass\n"
                "through unchanged, and letter case is not preserved on\n"
                "decoding.\n"
                "Example: 'Hi 5' -> 'Hotel India // Five'",
    },
    "A1Z26 Cipher": {
        "kind": "text",
        "encode": _a1z26_encode,
        "decode": _a1z26_decode,
        "info": "Each letter becomes its position in the alphabet (A=1 ...\n"
                "Z=26), separated by spaces; a space in the input becomes\n"
                "'//'. Other characters pass through unchanged, but any\n"
                "number already in the text will decode back into a letter\n"
                "too, so digits don't round-trip. Letter case isn't\n"
                "preserved either.\n"
                "Example: 'Hi' -> '8 9'",
    },
    "Leetspeak": {
        "kind": "text",
        "encode": _leet_encode,
        "decode": _leet_decode,
        "info": "A simple substitution: a/b/e/g/i/o/s/t <-> 4/8/3/9/1/0/5/7;\n"
                "every other character stays unchanged. Not a strict,\n"
                "uniquely-reversible standard - decoding turns any of these\n"
                "digits back into letters, even ones that were already\n"
                "digits in the original text.\n"
                "Example: 'Leet speak' -> 'L337 5p34k'",
    },
    "Base64 (URL-safe)": {
        "kind": "bytes",
        "encode": _base64url_encode,
        "decode": _base64url_decode,
        "info": "Like Base64, but '-' and '_' replace '+' and '/', so the result\n"
                "is safe in URLs and file names. Missing '=' padding is accepted\n"
                "when decoding.\n"
                "Example: '???' -> 'Pz8_' (Base64: 'Pz8/')",
    },
    "Base64 (MIME)": {
        "kind": "bytes",
        "encode": _base64mime_encode,
        "decode": _base64_decode,
        "info": "Base64 split into lines of 76 characters, as used for e-mail\n"
                "attachments and PEM files. Decoding ignores line breaks.\n"
                "Example: 'Hi' -> 'SGk=' (longer data wraps every 76 characters)",
    },
    "Hex Dump": {
        "kind": "bytes",
        "encode": _hexdump_encode,
        "decode": _hexdump_decode,
        "info": "Classic hex dump to inspect files: an offset, 16 bytes per line\n"
                "in hex, and a text column between '|'. Decoding reads only the\n"
                "hex columns, so the offset and text column are ignored.\n"
                "Example: 'Hello, World!!!!' ->\n"
                "'00000000  48 65 6c 6c 6f 2c 20 57  6f 72 6c 64 21 21 21 21  |Hello, World!!!!|'",
    },
    "Gzip": {
        "kind": "raw",
        "extension": ".gz",
        "encode": _gzip_encode,
        "decode": _gzip_decode,
        "info": "Compresses data into the widely used .gz format (Encode =\n"
                "compress, Decode = decompress). Works best on text and other\n"
                "uncompressed data; files that are already compressed (zip,\n"
                "jpg, mp4, ...) barely shrink.",
    },
    "Bzip2": {
        "kind": "raw",
        "extension": ".bz2",
        "encode": _bzip2_encode,
        "decode": _bzip2_decode,
        "info": "Compresses data into the .bz2 format (Encode = compress,\n"
                "Decode = decompress). Usually smaller than Gzip, but slower.",
    },
    "LZMA (XZ)": {
        "kind": "raw",
        "extension": ".xz",
        "encode": _lzma_encode,
        "decode": _lzma_decode,
        "info": "Compresses data into the .xz format (Encode = compress,\n"
                "Decode = decompress). Usually the smallest result of the three\n"
                "compression methods, but also the slowest.",
    },
}
METHOD_NAMES = sorted(CODECS.keys(), key=str.lower)


# --- Conversion ---
class ConversionError(Exception):
    """A conversion failed for a reason that is shown to the user as-is."""

def _to_bytes(value):
    return value.encode("utf-8") if isinstance(value, str) else value

def _to_text(value):
    if isinstance(value, str):
        return value
    try:
        return value.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ConversionError("The selected file is not a UTF-8 text file.") from None

def _result_to_text(result):
    if isinstance(result, str):
        return result
    try:
        return result.decode("utf-8")
    except UnicodeDecodeError:
        raise ConversionError(
            "The result is not valid UTF-8 text - choose File as the output to save it."
        ) from None

def _is_text(result):
    try:
        _result_to_text(result)
    except ConversionError:
        return False
    return True

def convert(method, mode, source):
    codec = CODECS[method]
    if codec["kind"] == "raw" or (codec["kind"] == "bytes" and mode == "encode"):
        source = _to_bytes(source)
    else:
        source = _to_text(source)
    try:
        return codec[mode](source)
    except ValueError:
        raise ConversionError(
            f"Invalid input for {method} encoding" if mode == "encode" else f"Invalid {method} input"
        ) from None


# --- File helpers ---
def format_size(size_in_bytes):
    size = float(size_in_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{int(size)} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024

def file_size_error(path):
    try:
        size = os.path.getsize(path)
    except OSError as error:
        return f"Could not access the file:\n{error}"
    if size > MAX_FILE_SIZE:
        return (
            f"The file is too large ({format_size(size)}). "
            f"The maximum supported size is {format_size(MAX_FILE_SIZE)}."
        )
    return None

def read_file(path):
    error = file_size_error(path)
    if error:
        raise ConversionError(error)
    with open(path, "rb") as file:
        return file.read()

def output_extension(method):
    return CODECS[method].get("extension", ".txt")

def suggest_output_name(source_path, mode, result, method):
    extension = output_extension(method)
    if source_path:
        name = os.path.basename(source_path)
        if mode == "encode":
            return f"{name}{extension}"
        if name.lower().endswith(extension) and len(name) > len(extension):
            return name[:-len(extension)]
        return f"{name}.decoded"
    if mode == "encode":
        return f"encoded{extension}"
    return "decoded.txt" if _is_text(result) else "decoded.bin"


# --- Tooltip ---
class Tooltip:

    def __init__(self, widget, text, delay_ms=300):
        self.widget = widget
        self.text = text
        self.delay_ms = delay_ms
        self._after_id = None
        self._window = None
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<ButtonPress>", self._hide, add="+")

    def set_text(self, text):
        self.text = text

    def _schedule(self, _event=None):
        self._cancel()
        self._after_id = self.widget.after(self.delay_ms, self._show)

    def _cancel(self):
        if self._after_id is not None:
            self.widget.after_cancel(self._after_id)
            self._after_id = None

    def _show(self):
        self._after_id = None
        if self._window is not None or not self.text:
            return
        window = tk.Toplevel(self.widget)
        window.withdraw()
        window.wm_overrideredirect(True)
        tk.Label(
            window, text=self.text, justify="left", bg=TOOLTIP_BACKGROUND_COLOR, fg="#222222",
            relief="solid", bd=1, font=("Segoe UI", 9), padx=6, pady=4,
        ).pack()
        window.update_idletasks()
        width = window.winfo_reqwidth()
        x = self.widget.winfo_rootx() + self.widget.winfo_width() - width
        x = max(0, min(x, window.winfo_screenwidth() - width))
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
        window.wm_geometry(f"+{x}+{y}")
        window.deiconify()
        self._window = window

    def _hide(self, _event=None):
        self._cancel()
        if self._window is not None:
            self._window.destroy()
            self._window = None


# --- UI helpers ---
def create_info_icon(parent, text):
    icon = tk.Label(
        parent, text="?", width=2, bg="white", fg=HINT_COLOR, font=("Segoe UI", 8, "bold"),
        relief="solid", bd=1, cursor="question_arrow",
    )
    return icon, Tooltip(icon, text)

def create_option_row(parent, options, initial, command):
    row = tk.Frame(parent, bg=WINDOW_BACKGROUND_COLOR)
    checkbox_vars = {}

    def select(value):
        for key, checkbox_var in checkbox_vars.items():
            checkbox_var.set(key == value)  # keeps the clicked box ticked even if it was already selected
        command(value)

    for value, label in options:
        checkbox_vars[value] = tk.BooleanVar(value=value == initial)
        tk.Checkbutton(
            row, text=label, variable=checkbox_vars[value], command=lambda v=value: select(v),
            font=text_other_font, bg=WINDOW_BACKGROUND_COLOR, activebackground=WINDOW_BACKGROUND_COLOR,
            highlightthickness=0, anchor="w",
        ).pack(side=tk.LEFT, padx=(8, 0))
    return row

# --- Application state ---
app_state = {
    "selected_method": None,   # name of the currently selected method, or None
    "mode": None,              # "encode", "decode", or None
    "input_kind": KIND_TEXT,   # where the input comes from: typed text or a file
    "output_kind": KIND_TEXT,  # where the output goes: shown as text or saved as a file
    "input_file": None,        # path of the selected input file, or None
    "result": None,            # latest conversion result (str or bytes), or None
    "result_size": 0,          # size of the result in bytes
    "error": None,             # message if the latest conversion failed, else None
    "busy": False,             # True while a file is being converted in the background
}
visible_methods = list(METHOD_NAMES)

# --- Background jobs ---
# Files are converted in a worker thread so the window stays responsive. Only the
# newest job counts: if the input or settings change meanwhile, the old result is ignored.
job_queue = queue.Queue()
job_state = {"generation": 0, "running": False, "polling": False}

def _worker(generation, method, mode, path):
    """Runs in a background thread - must not touch any widget."""
    try:
        result = convert(method, mode, read_file(path))
        job_queue.put((generation, result, None))
    except ConversionError as error:
        job_queue.put((generation, None, str(error)))
    except OSError as error:
        job_queue.put((generation, None, f"Could not read the file:\n{error}"))
    except MemoryError:
        job_queue.put((generation, None, "Not enough memory to process this file."))
    except Exception as error:  # last resort, so the window never stays stuck on "Processing ..."
        job_queue.put((generation, None, f"Unexpected error: {error}"))

def _start_job(method, mode, path):
    job_state["generation"] += 1
    job_state["running"] = True
    app_state["result"] = None
    app_state["error"] = None
    app_state["result_size"] = 0
    _set_busy(True)
    threading.Thread(
        target=_worker, args=(job_state["generation"], method, mode, path), daemon=True
    ).start()
    if not job_state["polling"]:
        job_state["polling"] = True
        root.after(POLL_INTERVAL_MS, _poll_jobs)

def _cancel_jobs():
    job_state["generation"] += 1
    job_state["running"] = False
    _set_busy(False)

def _poll_jobs():
    while True:
        try:
            generation, result, error = job_queue.get_nowait()
        except queue.Empty:
            break
        if generation != job_state["generation"]:
            continue  # outdated: the input or settings changed while this job was running
        job_state["running"] = False
        _set_busy(False)
        _set_result(result, error)
    if job_state["running"]:
        root.after(POLL_INTERVAL_MS, _poll_jobs)
    else:
        job_state["polling"] = False

def _set_busy(busy):
    if app_state["busy"] == busy:
        return
    app_state["busy"] = busy
    if busy:
        progress_bar.config(mode="indeterminate")
        progress_bar.start(15)
    else:
        progress_bar.stop()
        progress_bar.config(mode="determinate", value=0)
    _render_output()


# --- Output display ---
def _set_result(result, error):
    app_state["result"] = result
    app_state["error"] = error
    app_state["result_size"] = len(_to_bytes(result)) if result is not None else 0
    _render_output()

def _render_output():
    result = app_state["result"]
    error = app_state["error"]
    busy = app_state["busy"]

    if app_state["output_kind"] == KIND_TEXT:
        if busy:
            text = "Processing ..."
        elif error:
            text = error
        elif result is None:
            text = ""
        else:
            try:
                text = _result_to_text(result)
            except ConversionError as problem:
                text = str(problem)
            else:
                if len(text) > MAX_DISPLAY_CHARS:
                    text = (
                        f"The result is too large to display ({format_size(app_state['result_size'])}) "
                        "- choose File as the output to save it."
                    )
        output_field.delete("1.0", "end")
        output_field.insert("1.0", text.replace("\r\n", "\n"))
        return

    if busy:
        message, color = "Processing ...", MUTED_TEXT_COLOR
    elif error:
        message, color = error, DANGER_COLOR
    elif result is None:
        message, color = NO_RESULT_PROMPT, MUTED_TEXT_COLOR
    else:
        message = f"Result ready: {format_size(app_state['result_size'])}\nClick \"Save As...\" to save it as a file."
        color = GO_COLOR
    output_file_label.config(text=message, fg=color)
    can_save = result is not None and not busy
    save_button.config(state=tk.NORMAL if can_save else tk.DISABLED)

def _show_output_panel():
    if app_state["output_kind"] == KIND_TEXT:
        output_file_frame.grid_remove()
        output_frame.grid()
    else:
        output_frame.grid_remove()
        output_file_frame.grid()

def save_output_file():
    result = app_state["result"]
    if result is None:
        return
    source = app_state["input_file"] if app_state["input_kind"] == KIND_FILE else None
    mode = app_state["mode"]
    path = filedialog.asksaveasfilename(
        title="Save result as",
        initialfile=suggest_output_name(source, mode, result, app_state["selected_method"]),
        defaultextension=output_extension(app_state["selected_method"]) if mode == "encode" else "",
        filetypes=[("All files", "*.*")],
    )
    if not path:
        return
    try:
        with open(path, "wb") as file:
            file.write(_to_bytes(result))
    except OSError as error:
        messagebox.showerror("Cannot Save File", f"Could not write the file:\n{error}")
        return
    output_file_label.config(
        text=f"Saved: {os.path.basename(path)}\n{format_size(app_state['result_size'])}  -  {os.path.dirname(path)}",
        fg=GO_COLOR,
    )


# --- Input handling ---
def _show_input_panel():
    if app_state["input_kind"] == KIND_TEXT:
        input_file_frame.grid_remove()
        input_frame.grid()
    else:
        input_frame.grid_remove()
        input_file_frame.grid()

def _show_input_file(path):
    if path is None:
        drop_label.config(text=DROP_PROMPT)
        return
    try:
        size_text = format_size(os.path.getsize(path))
    except OSError:
        size_text = "size unknown"
    drop_label.config(text=f"{os.path.basename(path)}\n{size_text}  -  {os.path.dirname(path)}")

def _set_input_file(path):
    if not os.path.isfile(path):
        messagebox.showwarning("Not a File", f"This is not a file and cannot be used:\n{path}")
        return
    error = file_size_error(path)
    if error:
        messagebox.showwarning("Cannot Use File", error)
        return
    app_state["input_file"] = path
    _show_input_file(path)
    _apply_transform()

def select_input_file():
    selected = filedialog.askopenfilename(title="Select input file", filetypes=[("All files", "*.*")])
    if selected:
        _set_input_file(selected)

def _on_drop(event):
    drop_label.config(bg=DROP_ZONE_COLOR)
    paths = root.tk.splitlist(event.data)
    if paths:
        _set_input_file(paths[0])
        if len(paths) > 1:
            status_label.config(text="Only one file is supported - the first dropped file was used.")
    return event.action

def _on_drop_enter(event):
    drop_label.config(bg=DROP_ZONE_ACTIVE_COLOR)
    return event.action

def _on_drop_leave(event):
    drop_label.config(bg=DROP_ZONE_COLOR)
    return event.action

def _on_input_kind_changed(kind):
    app_state["input_kind"] = kind
    _show_input_panel()
    _update_labels()
    _apply_transform()

def _on_output_kind_changed(kind):
    app_state["output_kind"] = kind
    _show_output_panel()
    _update_labels()
    _render_output()  # the stored result is simply shown in the other form - no new conversion needed


# --- Core logic ---
def _apply_transform():
    method = app_state["selected_method"]
    mode = app_state["mode"]
    if method is None or mode is None:
        return
    _cancel_jobs()  # a running file conversion is outdated as soon as anything changes
    if app_state["input_kind"] == KIND_TEXT:
        text = input_field.get("1.0", "end-1c")
        if not text:
            _set_result(None, None)
            return
        try:
            _set_result(convert(method, mode, text), None)
        except ConversionError as error:
            _set_result(None, str(error))
    elif app_state["input_file"]:
        _start_job(method, mode, app_state["input_file"])
    else:
        _set_result(None, None)

def run_encode():
    method = app_state["selected_method"]
    if method is None:
        return
    _set_mode("encode")
    _apply_transform()

def run_decode():
    method = app_state["selected_method"]
    if method is None:
        return
    _set_mode("decode")
    _apply_transform()

def _on_input_modified(_event=None):
    if input_field.edit_modified():
        input_field.edit_modified(False)
        _apply_transform()

def _update_labels():
    method = app_state["selected_method"]
    mode = app_state["mode"]
    input_is_file = app_state["input_kind"] == KIND_FILE
    output_is_file = app_state["output_kind"] == KIND_FILE
    if method is None or mode is None:
        input_label.config(text="Input")
        output_label.config(text="Output")
    elif mode == "encode":
        input_label.config(text="Input (File)" if input_is_file else "Input (Text)")
        output_label.config(text=f"Output ({method} file)" if output_is_file else f"Output ({method})")
    else:
        input_label.config(text=f"Input ({method} file)" if input_is_file else f"Input ({method})")
        output_label.config(text="Output (File)" if output_is_file else "Output (Text)")

def _style_mode_button(button, active):
    if active:
        button.config(fg=GO_COLOR, activeforeground=GO_COLOR, relief="sunken")
    else:
        button.config(fg=button_default_fg, activeforeground=button_default_active_fg, relief="raised")

def _set_mode(mode):
    app_state["mode"] = mode
    _style_mode_button(encode_button, mode == "encode")
    _style_mode_button(decode_button, mode == "decode")
    _update_labels()

def _method_info_text(name):
    codec = CODECS[name]
    scope = {
        "bytes": "Files of any type can be encoded and decoded.",
        "text": "Text only - files must be UTF-8 text files.",
        "raw": "Files of any type work; the result is binary, so save it as a file.",
    }[codec["kind"]]
    return f"{codec['info']}\n{scope}"

def select_method(name):
    _cancel_jobs()
    app_state["selected_method"] = name
    app_state["mode"] = None
    app_state["input_file"] = None
    input_field.delete("1.0", "end")
    _show_input_file(None)
    _set_result(None, None)
    _update_labels()
    for button in (encode_button, decode_button):
        _style_mode_button(button, False)
        button.config(state=tk.NORMAL)
    status_label.config(text=f"Selected method: {name}  \u2014  choose Encode or Decode to begin.")
    info_tooltip.set_text(_method_info_text(name))

def _on_listbox_select(_event):
    selection = method_listbox.curselection()
    if not selection:
        return
    name = visible_methods[selection[0]]
    select_method(name)

def _filter_methods(*_args):
    global visible_methods
    query = search_var.get().strip().lower()
    if query:
        visible_methods = [m for m in METHOD_NAMES if query in m.lower()]
    else:
        visible_methods = list(METHOD_NAMES)

    method_listbox.delete(0, tk.END)
    for m in visible_methods:
        method_listbox.insert(tk.END, m)

    if app_state["selected_method"] in visible_methods:
        method_listbox.selection_set(visible_methods.index(app_state["selected_method"]))


# --- Application ---
root = TkinterDnD.Tk()
root.withdraw()
root.title("Encoder and Decoder")
root.geometry("900x560")
root.minsize(900, 560)
add_footer(root, image_path="assets/footer.png")
if WINDOW_BACKGROUND_COLOR:
    root.configure(bg=WINDOW_BACKGROUND_COLOR)
center_window(root)

label_font = tkFont.Font(family="Arial", size=10, weight="bold")
text_other_font = tkFont.Font(family="Arial", size=10)

# --- Progress bar UI (shows file processing) ---
# Packed before the main content area so it reliably reserves its strip at the
# bottom of the window
bottom_frame = tk.Frame(root, bg=WINDOW_BACKGROUND_COLOR)
bottom_frame.pack(side="bottom", fill="x", padx=BOX_EXTERNAL_PADDING, pady=(0, BOX_EXTERNAL_PADDING))

progress_style = ttk.Style(root)
progress_style.theme_use("clam")
progress_style.configure(
    "Custom.Horizontal.TProgressbar",
    troughcolor=PROGRESS_TROUGH_COLOR,
    background=GO_COLOR,
    bordercolor=PROGRESS_TROUGH_COLOR,
    lightcolor=GO_COLOR,
    darkcolor=GO_COLOR,
)
progress_bar = ttk.Progressbar(
    bottom_frame, style="Custom.Horizontal.TProgressbar", orient="horizontal", mode="determinate"
)
progress_bar.pack(fill="x", expand=True)

main_frame = tk.Frame(root, bg=WINDOW_BACKGROUND_COLOR)
main_frame.pack(fill=tk.BOTH, expand=True, padx=BOX_EXTERNAL_PADDING, pady=BOX_EXTERNAL_PADDING)
main_frame.columnconfigure(0, weight=0)
main_frame.columnconfigure(1, weight=1)
main_frame.rowconfigure(0, weight=1)

# --- Sidebar UI (method search & list) ---
sidebar_frame = tk.Frame(
    main_frame,
    width=SIDEBAR_WIDTH,
    bg=WINDOW_BACKGROUND_COLOR,
    highlightbackground=GROUP_BORDER_COLOR,
    highlightthickness=BOX_BORDER_THICKNESS,
)
sidebar_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
sidebar_frame.grid_propagate(False)
sidebar_frame.columnconfigure(0, weight=1)
sidebar_frame.rowconfigure(2, weight=1)

sidebar_title = tk.Label(
    sidebar_frame, text="Methods", font=label_font, bg=WINDOW_BACKGROUND_COLOR, anchor="w"
)
sidebar_title.grid(row=0, column=0, sticky="ew", padx=BOX_INTERNAL_PADDING, pady=(8, 4))

search_var = tk.StringVar()
search_entry = tk.Entry(sidebar_frame, textvariable=search_var)
search_entry.grid(row=1, column=0, sticky="ew", padx=BOX_INTERNAL_PADDING, pady=(0, 6))
search_var.trace_add("write", _filter_methods)

list_frame = tk.Frame(sidebar_frame)
list_frame.grid(row=2, column=0, sticky="nsew", padx=BOX_INTERNAL_PADDING, pady=(0, 8))
list_frame.rowconfigure(0, weight=1)
list_frame.columnconfigure(0, weight=1)

list_scrollbar = tk.Scrollbar(list_frame, orient=tk.VERTICAL)
method_listbox = tk.Listbox(
    list_frame,
    exportselection=False,
    activestyle="none",
    yscrollcommand=list_scrollbar.set,
)
list_scrollbar.config(command=method_listbox.yview)
method_listbox.grid(row=0, column=0, sticky="nsew")
list_scrollbar.grid(row=0, column=1, sticky="ns")

for _name in METHOD_NAMES:
    method_listbox.insert(tk.END, _name)
method_listbox.bind("<<ListboxSelect>>", _on_listbox_select)

# --- Content UI (input / buttons / output) ---
content_frame = tk.Frame(
    main_frame,
    bg=WINDOW_BACKGROUND_COLOR,
    highlightbackground=GROUP_BORDER_COLOR,
    highlightthickness=BOX_BORDER_THICKNESS,
)
content_frame.grid(row=0, column=1, sticky="nsew")
content_frame.columnconfigure(0, weight=1)
content_frame.rowconfigure(2, weight=1)
content_frame.rowconfigure(5, weight=1)

status_frame = tk.Frame(content_frame, bg=WINDOW_BACKGROUND_COLOR)
status_frame.grid(row=0, column=0, sticky="ew", padx=8, pady=(8, 4))
status_frame.columnconfigure(0, weight=1)

status_label = tk.Label(
    status_frame,
    text="Select a method from the list on the left to enable encoding and decoding.",
    font=text_other_font,
    fg=HINT_COLOR,
    bg=WINDOW_BACKGROUND_COLOR,
    anchor="w",
    justify="left",
    wraplength=1,  # updated on <Configure> below so long status text wraps instead of clipping
)
status_label.grid(row=0, column=0, sticky="ew")
status_frame.bind(
    "<Configure>", lambda e: status_label.config(wraplength=max(e.width - 40, 100))
)

info_icon, info_tooltip = create_info_icon(status_frame, NO_METHOD_INFO)
info_icon.grid(row=0, column=1, sticky="ne", padx=(6, 0))

# Input: label + Text/File switch, then either the text field or the file drop zone
input_header = tk.Frame(content_frame, bg=WINDOW_BACKGROUND_COLOR)
input_header.grid(row=1, column=0, sticky="ew", padx=8, pady=(6, 2))
input_label = tk.Label(
    input_header, text="Input", font=label_font, bg=WINDOW_BACKGROUND_COLOR, anchor="w"
)
input_label.pack(side=tk.LEFT)
create_option_row(
    input_header, KIND_OPTIONS, app_state["input_kind"], _on_input_kind_changed
).pack(side=tk.RIGHT)

input_frame = tk.Frame(content_frame)
input_frame.grid(row=2, column=0, sticky="nsew", padx=8)
input_frame.rowconfigure(0, weight=1)
input_frame.columnconfigure(0, weight=1)

input_scrollbar = tk.Scrollbar(input_frame, orient=tk.VERTICAL)
input_field = tk.Text(
    input_frame, height=8, width=40, wrap="char", font="TkFixedFont",
    yscrollcommand=input_scrollbar.set,
)
input_scrollbar.config(command=input_field.yview)
input_field.grid(row=0, column=0, sticky="nsew")
input_scrollbar.grid(row=0, column=1, sticky="ns")
input_field.bind("<<Modified>>", _on_input_modified)

input_file_frame = tk.Frame(content_frame, bg=WINDOW_BACKGROUND_COLOR)
input_file_frame.grid(row=2, column=0, sticky="nsew", padx=8)
input_file_frame.rowconfigure(0, weight=1)
input_file_frame.columnconfigure(0, weight=1)

drop_label = tk.Label(
    input_file_frame, text=DROP_PROMPT, bg=DROP_ZONE_COLOR, fg=MUTED_TEXT_COLOR,
    relief="groove", bd=2, justify="center",
)
drop_label.grid(row=0, column=0, sticky="nsew")
drop_label.bind("<Configure>", lambda e: drop_label.config(wraplength=max(e.width - 20, 100)))

select_button = tk.Button(
    input_file_frame, text="Select File...", width=FILE_BUTTON_WIDTH, command=select_input_file
)
select_button.grid(row=1, column=0, sticky="w", pady=(5, 0))

for _widget in (input_file_frame, drop_label, select_button):
    _widget.drop_target_register(DND_FILES)
    _widget.dnd_bind("<<Drop>>", _on_drop)
    _widget.dnd_bind("<<DropEnter>>", _on_drop_enter)
    _widget.dnd_bind("<<DropLeave>>", _on_drop_leave)

button_frame = tk.Frame(content_frame, bg=WINDOW_BACKGROUND_COLOR)
button_frame.grid(row=3, column=0, pady=8)

mode_button_font = tkFont.Font(family="Arial", size=9, weight="bold")

encode_button = tk.Button(
    button_frame, text="Encode", width=10, font=mode_button_font, state=tk.DISABLED, command=run_encode
)
encode_button.pack(side=tk.LEFT, padx=5)

decode_button = tk.Button(
    button_frame, text="Decode", width=10, font=mode_button_font, state=tk.DISABLED, command=run_decode
)
decode_button.pack(side=tk.LEFT, padx=5)

# The platform's normal button colors, restored when a button is not the active mode
button_default_fg = encode_button.cget("fg")
button_default_active_fg = encode_button.cget("activeforeground")

# Output: label + Text/File switch, then either the text field or the file result panel
output_header = tk.Frame(content_frame, bg=WINDOW_BACKGROUND_COLOR)
output_header.grid(row=4, column=0, sticky="ew", padx=8, pady=(6, 2))
output_label = tk.Label(
    output_header, text="Output", font=label_font, bg=WINDOW_BACKGROUND_COLOR, anchor="w"
)
output_label.pack(side=tk.LEFT)
create_option_row(
    output_header, KIND_OPTIONS, app_state["output_kind"], _on_output_kind_changed
).pack(side=tk.RIGHT)

output_frame = tk.Frame(content_frame)
output_frame.grid(row=5, column=0, sticky="nsew", padx=8, pady=(0, 8))
output_frame.rowconfigure(0, weight=1)
output_frame.columnconfigure(0, weight=1)

output_scrollbar = tk.Scrollbar(output_frame, orient=tk.VERTICAL)
output_field = tk.Text(
    output_frame, height=8, width=40, wrap="char", font="TkFixedFont",
    yscrollcommand=output_scrollbar.set,
)
output_scrollbar.config(command=output_field.yview)
output_field.grid(row=0, column=0, sticky="nsew")
output_scrollbar.grid(row=0, column=1, sticky="ns")

output_file_frame = tk.Frame(content_frame, bg=WINDOW_BACKGROUND_COLOR)
output_file_frame.grid(row=5, column=0, sticky="nsew", padx=8, pady=(0, 8))
output_file_frame.rowconfigure(0, weight=1)
output_file_frame.columnconfigure(0, weight=1)

output_file_label = tk.Label(
    output_file_frame, text=NO_RESULT_PROMPT, bg=DROP_ZONE_COLOR, fg=MUTED_TEXT_COLOR,
    relief="groove", bd=2, justify="center",
)
output_file_label.grid(row=0, column=0, sticky="nsew")
output_file_label.bind(
    "<Configure>", lambda e: output_file_label.config(wraplength=max(e.width - 20, 100))
)

save_button = tk.Button(
    output_file_frame, text="Save As...", width=FILE_BUTTON_WIDTH, state=tk.DISABLED,
    command=save_output_file,
)
save_button.grid(row=1, column=0, sticky="w", pady=(5, 0))

_show_input_panel()
_show_output_panel()


# --- Run application ---
root.deiconify()
root.mainloop()