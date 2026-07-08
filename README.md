# The Story Bible

A terminal-based worldbuilding and continuity tracker for a novel saga — built for *The Shadow of Benora*, but usable by any writer for any story.

Tracks characters (with ages that auto-update based on birth year and story time — no more manually retyping ages as your saga spans years), relationships, places, kingdoms, a timeline, and an unlimited number of chapters/parts.

## Setup

```bash
pip install -r requirements.txt
python main.py
```

That's it. On first run it creates `benora_bible.db` (a SQLite file) next to the script — that's where all your data lives. Every run after that, it just picks up where you left off automatically.

## What's in here

- **Characters** — name, aliases, birth year, role, affiliation, physical traits, description, arc notes, tags, which chapter they were introduced in, and parents (for the family tree). Age is *never* manually typed — it's always computed from birth year vs. the story's current year.
- **Alive/Death tracking** — a green ● for alive, a red ✝ for deceased. Mark someone deceased and give a death year, and their age freezes permanently at that point — it will never keep counting up in later chapters.
- **Relationships** — a proper table linking two characters with a relationship type (sibling, rival, mentor, enemy...) and notes. There's also a "relationship web" view that shows everything connected to one character in one place, including family.
- **Family tree** — set a character's father/mother, and view a full descendant tree for any character, ages included.
- **Places & Kingdoms** — places belong to kingdoms; kingdoms track rulers and their own lore. Filter places by kingdom, or characters by affiliation.
- **Timeline** — year-by-year events, each optionally linked to the chapter it belongs to.
- **Chapters — unlimited.** Add as many as your story needs; there's no fixed count. Each chapter tracks its title, status, the in-world year it's set in, a path to its document file, and its word count (auto-counted from the file when you attach one).
- **Chapter snapshot** — view every character's computed age (or age-at-death) as of any specific chapter's story year, generated automatically.
- **Tags** — add free-text tags to characters, places, kingdoms, and timeline events (e.g. "prophecy", "betrayal"), then pull up everything tagged with a given word later.
- **Search everything** — search every field across every entity type at once, or search by tag.
- **Export full bible** — generates one readable Markdown document with everything in your bible: chapters, kingdoms, places, characters (with their relationships and family), and the timeline. Saved to `exports/`.
- **Continuity-check prompt export** — since the AI check itself isn't wired into this app (by choice, to avoid needing an API key), there's a menu option that reads a chapter's actual .docx/.pdf file, extracts its text with page numbers, fills in your current canon automatically, and saves the whole thing as a `.txt` file in `continuity_prompts/`. Open that file, copy it, and paste it into a chat with Claude (or any AI) to get a manual continuity check with real page-number citations.
- **Backup / Restore** — export your entire database to a portable JSON file, and restore from one. A real backup beyond just copying the `.db` file.
- **Trash** — deleting anything (a character, place, relationship, etc.) doesn't erase it immediately; it moves to Trash, where you can restore it or permanently purge it later.

## On page numbers

- **.pdf chapters** get real, reliable page numbers, since PDF is a fixed-layout format.
- **.docx chapters** only get page numbers if you've inserted explicit manual page breaks (Ctrl+Enter in Word). Word's real pagination is calculated at print/render time and isn't stored in the file itself — so if your chapter has no manual breaks, it'll be treated as one single page. For reliable page numbers, export your chapter to PDF before running a continuity check.

## Data & privacy

- `benora_bible.db` (your actual story data) is `.gitignore`'d — it stays local to your machine and is never pushed to GitHub. If you clone this repo somewhere else, you start with a fresh empty database there.
- The same goes for the `continuity_prompts/` folder and any `config.json` — your canon and any API keys never end up in version control.
- If you want to back up or move your data to another computer, just copy `benora_bible.db` along with the project.

## Requirements

- Python 3.8+
- `rich`, `python-docx`, `pdfplumber` (installed via `requirements.txt`)
