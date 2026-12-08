<p align="center">
  <img src="assets/logo_simple_programs_1024.png" alt="SimplePrograms logo" width="128">
</p>

<h1 align="center">SimplePrograms</h1>

<p align="center">
  <strong>A growing collection of simple, helpful tools for Windows.</strong><br>
  Small programs that do one specific thing well, written in Python.
</p>

<p align="center">
  <a href="https://github.com/badyherz/SimplePrograms/releases/latest"><img src="https://raw.githubusercontent.com/Kunzisoft/Github-badge/main/get-it-on-github.png" alt="Get it on GitHub" height="60"></a>
</p>

<p align="center">
  <a href="https://github.com/badyherz/SimplePrograms/releases/latest"><img alt="Latest GitHub release" src="https://img.shields.io/github/v/release/badyherz/SimplePrograms?label=release&amp;style=flat"></a>
  <a href="https://github.com/badyherz/SimplePrograms/releases"><img alt="Total GitHub release downloads" src="https://img.shields.io/github/downloads/badyherz/SimplePrograms/total?label=downloads&amp;style=flat"></a>
  <img alt="Programs: 15" src="https://img.shields.io/badge/programs-15-147D72?style=flat">
  <img alt="Platform: Windows" src="https://img.shields.io/badge/platform-Windows-2563EB?style=flat">
  <img alt="Made with Python" src="https://img.shields.io/badge/made%20with-Python-3776AB?style=flat&amp;logo=python&amp;logoColor=white">
  <a href="LICENSE"><img alt="License GPL-3.0" src="https://img.shields.io/github/license/badyherz/SimplePrograms?style=flat"></a>
</p>

<p align="center">
  <a href="#why-simpleprograms">Why</a> ·
  <a href="#getting-started">Getting Started</a> ·
  <a href="#programs">Programs</a> ·
  <a href="#build-it-yourself">Build It Yourself</a> ·
  <a href="#android-apps">Android Apps</a> ·
  <a href="#license">License</a> ·
  <a href="https://github.com/badyherz/SimplePrograms/issues">Report an issue</a>
</p>

<br>

## Why SimplePrograms?

| | |
| --- | --- |
| **No online services** | Everything runs locally on your PC. These tools exist because I didn't want to use online services. |
| **Very specific** | Each program does one specific thing, because I couldn't find anything simple enough for it. |
| **Simple, but it works** | They are really simple and lack modern design, but they work, and that's the point. |

<br>

## Getting Started

The programs are built for Windows with PyInstaller. [Support for Linux coming, maybe]

| Option | How |
| --- | --- |
| **Download** | Go to the newest [release](https://github.com/badyherz/SimplePrograms/releases/latest), download the program you want and run it. |
| **Build it yourself** | Clone the repository and build the `.exe` with the included `build.bat`. See [Build It Yourself](#build-it-yourself). |

<br>

## Programs

**15 programs**, grouped by topic and listed A to Z within each group.

| Program | Group | What it does |
| --- | --- | --- |
| [Bulk File-Extension Changer](#bulk-file-extension-changer) | Files & Media | Rename the file extension of one or multiple files |
| [Bulk File-Name Changer](#bulk-file-name-changer) | Files & Media | Change or delete parts of file names |
| [Bulk File-Renamer for TV Series](#bulk-file-renamer-for-tv-series) | Files & Media | Rename whole TV series for home media use |
| [EXE File Search](#exe-file-search) | Files & Media | Search and sort .EXE files in folders |
| [GIF to PNG Converter](#gif-to-png-converter) | Files & Media | Extract GIF frames as PNG, or build simple GIFs |
| [Metadata Remover](#metadata-remover) | Files & Media | Delete metadata from images and videos |
| [Checksums](#checksums) | Text & Data | Create and compare checksums of text/files |
| [Encoder and Decoder](#encoder-and-decoder) | Text & Data | Encode and decode text/files with different methods |
| [Text Comparison](#text-comparison) | Text & Data | Compare two texts and highlight differences |
| [ERICards Collector](#ericards-collector) | Trackers & Organizers | Collect ERICards and substances via dangerous goods signs |
| [Grade Calculator](#grade-calculator) | Trackers & Organizers | Overview with graphs of exam results |
| [Simple Expense Manager](#simple-expense-manager) | Trackers & Organizers | Track electricity and grocery expenses |
| [Travel-Log Companion](#travel-log-companion) | Trackers & Organizers | Create entries for cities and rate them |
| [TV Series Tracker](#tv-series-tracker) | Trackers & Organizers | Track TV series and episodes |
| [Simulated Button Pressing](#simulated-button-pressing) | Gaming | Simulate mouse and keyboard presses |

<br>

## Files & Media

### Bulk File-Extension Changer

Renames the file extension of one or multiple files.

- Does **not** convert files, it only changes the extension
- Handy if you know what you're doing, for example changing `.webp` to `.jpg`

### Bulk File-Name Changer

Changes or deletes specific parts of the file name of one or multiple files.

### Bulk File-Renamer for TV Series

Created for renaming TV series for home media use, because who wants to rename 30 files or so?

- Can be useful for general renaming too

### EXE File Search

Searches for `.EXE` files in folders and sorts them. Created because I wanted to find a specific old hidden program.

- Simple cache system to remember searches

### GIF to PNG Converter

Extracts all the frames of a `.GIF` and saves them in a folder as `.PNG` files.

- Used for creating manual gifs
- Can also create simple gifs from frames

### Metadata Remover

Deletes almost all metadata from images and videos. I used it for uploading simple images onto the internet.

- Needs [FFmpeg](https://ffmpeg.org/) for videos

<br>

## Text & Data

### Checksums

Creates and compares checksums of text and files.

### Encoder and Decoder

Encodes and decodes text and files with different methods (a few, may get more in the future). Used for hidden messages in games and hidden web links.

### Text Comparison

Compares two strings of text and highlights the difference. I used it to compare hash codes, but it can also be used for bigger texts.

<br>

## Trackers & Organizers

### ERICards Collector

Look up and collect ERICards, UN numbers, ADR classes and GHS H/P statements..

- Also available as an [Android app](#android-apps)

### Grade Calculator

Shows a simple overview with graphs of the results of exams.

- Needs manual input for each exam

### Simple Expense Manager

Tracks, at the moment, electricity and grocery expenses with all the necessary statistics and even charts.

- Settings for different currencies and language file support
- Data import/export and a simple backup system if something goes wrong
- More information on setup [here](https://github.com/badyherz/SimplePrograms/tree/main/programs/SP_simple_expense_manager)

### Travel-Log Companion

Creates entries for cities and lets you rate them. A simple travel log companion.

### TV Series Tracker

Lets you track TV series.

- Add and remove episodes
- Progress bar
- Archive to clean up a bit
- Import and export functions to save your data
- Automatically saves when you close the program

<br>

## Gaming

### Simulated Button Pressing

Simulates key presses for the mouse and keyboard with custom activation key and hold and toggle option. Intended for gaming.

<br>

## Build It Yourself

*Every program has its own `build.bat`, which builds a single `.exe` with PyInstaller.*

The build scripts use the shared `assets` and `helper` folders of this repository through relative paths, so the easiest way is a **local clone of the whole repository**.

1. Install [Python 3](https://www.python.org/downloads/) and [Git](https://git-scm.com/downloads).
2. Clone the repository and install PyInstaller:

   ```bat
   git clone https://github.com/badyherz/SimplePrograms.git
   pip install pyinstaller
   ```

3. Open the folder of the program you want to build inside `programs`, for example:

   ```bat
   cd SimplePrograms\programs\SP_simple_expense_manager
   ```

4. Run `build.bat`.
5. Your program is waiting in the `dist` folder of that program as a single `.exe`.

> [!NOTE]
> The `build.bat` files are slightly different for every program. Some programs need additional Python packages, which you can find in the imports at the top of the script. Install them with `pip install <package>` before building.

| Folder | What it contains |
| --- | --- |
| `programs` | One folder per program, with its source code and its own `build.bat` |
| `assets` | Shared icons and images used by the programs |
| `helper` | Shared helper files used by the programs |

<br>

## Android Apps

A few of these tools are also available as Android apps in the sister repository **[SimpleAndroid](https://github.com/badyherz/SimpleAndroid)**.

| App | What it does |
| --- | --- |
| [ERICards Collector](https://github.com/badyherz/SimpleAndroid/tree/main/ERICards_Collector) | Collect ERICards, track your collection and learn about them. |
| [TravelLog Companion](https://github.com/badyherz/SimpleAndroid/tree/main/TravelLogCompanion) | Rate places, collect memories and organize your travel experiences. |

All apps need Android 13 (API 33) or newer. Download via. F-Droid (**[Add the repository](https://fdroid.link/#https://badyherz.github.io/SimpleAndroid/fdroid/repo?fingerprint=3BC7D07C9C5597DCCD592D513A1D4C4212B22136622D20CA30F6DFC1DACA3030)**) or download the `.apk` from the [releases of SimpleAndroid](https://github.com/badyherz/SimpleAndroid/releases).

<br>

## About

All of the programs are created with the help of AI coding tools and other tools/internet help, and all are written in Python because I'm not great at coding at all. (And I kinda enjoy Python.)

I only make them when I need them, and I will add more when I create more. I'm sharing them here because maybe someone finds them as helpful as I do.

<br>

## Feedback & Contributing

- Feel free to edit or improve the programs.
- If you encounter any problems, [open an issue](https://github.com/badyherz/SimplePrograms/issues) and I'll try to have a look at it.
- You can request features, but I may not implement them, or if I do, then not regularly.
- I will update the programs from time to time.

<br>

## License

The programs are free software under the [GNU General Public License v3.0](LICENSE).