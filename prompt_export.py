"""
prompt_export.py - Auto-fills the continuity-check prompt template with a
chapter's actual data (canon + extracted chapter text), and saves it as a
.txt file you can open and paste straight into a chat with Claude.

This exists because the AI check itself isn't wired up automatically in
this project (by choice) -- this just saves you the manual copy-pasting
of your canon every time.
"""

import os
import db
from readers import get_chapter_pages, format_pages_with_markers

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "continuity_prompts")


def _character_line(ch):
    bits = [f"{ch['name']}"]
    if ch["aliases"]:
        bits.append(f'(aka "{ch["aliases"]}")')
    if ch["birth_year"]:
        bits.append(f"— born Year {ch['birth_year']}")
    if ch["status"] == "Deceased" and ch["death_year"]:
        age_at_death = (ch["death_year"] - ch["birth_year"]) if ch["birth_year"] else "?"
        bits.append(f", Deceased (died Year {ch['death_year']}, age {age_at_death})")
    elif ch["status"]:
        bits.append(f", {ch['status']}")
    if ch["role"]:
        bits.append(f", Role: {ch['role']}")
    if ch["affiliation"]:
        bits.append(f", Affiliation: {ch['affiliation']}")
    if ch["physical"]:
        bits.append(f". Physical: {ch['physical']}")
    if ch["description"]:
        bits.append(f". {ch['description']}")
    return "- " + " ".join(bits)


def _place_line(pl):
    bits = [pl["name"]]
    if pl["aliases"]:
        bits.append(f'(aka "{pl["aliases"]}")')
    if pl["type"]:
        bits.append(f"— {pl['type']}")
    if pl["description"]:
        bits.append(f". {pl['description']}")
    return "- " + " ".join(bits)


def _kingdom_line(k):
    bits = [k["name"]]
    if k["rulers"]:
        bits.append(f"— ruled by {k['rulers']}")
    if k["description"]:
        bits.append(f". {k['description']}")
    return "- " + " ".join(bits)


def _timeline_line(ev):
    return f"- Year {ev['year']}: {ev['title']}" + (f" — {ev['description']}" if ev["description"] else "")


def _relationship_line(rel):
    a = db.get_character(rel["char_a_id"])
    b = db.get_character(rel["char_b_id"])
    a_name = a["name"] if a else "?"
    b_name = b["name"] if b else "?"
    line = f"- {a_name} & {b_name} — {rel['relation_type'] or 'relationship'}"
    if rel["notes"]:
        line += f" ({rel['notes']})"
    return line


def build_prompt_for_chapter(chapter_id, chapter_file_path=None):
    """
    Builds the full continuity-check prompt text for a given chapter,
    including all canon data and the chapter's extracted text (with
    page markers if a file is available). Returns the prompt as a string.
    """
    chapter = db.get_chapter(chapter_id)
    if not chapter:
        raise ValueError("Chapter not found")

    characters = db.all_characters()
    places = db.all_places()
    kingdoms = db.all_kingdoms()
    timeline = db.all_timeline_events()
    relationships = db.all_relationships()

    char_lines = "\n".join(_character_line(c) for c in characters) or "(none recorded yet)"
    place_lines = "\n".join(_place_line(p) for p in places) or "(none recorded yet)"
    kingdom_lines = "\n".join(_kingdom_line(k) for k in kingdoms) or "(none recorded yet)"
    timeline_lines = "\n".join(_timeline_line(e) for e in sorted(timeline, key=lambda x: x["year"] or 0)) or "(none recorded yet)"
    rel_lines = "\n".join(_relationship_line(r) for r in relationships) or "(none recorded yet)"

    file_path = chapter_file_path or chapter.get("file_path")
    if file_path and os.path.exists(file_path):
        pages = get_chapter_pages(file_path)
        chapter_text = format_pages_with_markers(pages)
    else:
        chapter_text = "[No chapter file attached or file not found -- paste your chapter text here manually, marking pages like:\n\n[Page 1]\n...text...\n\n[Page 2]\n...text...]"

    prompt = f"""You are my continuity checker for my novel, The Shadow of Benora. I'm going to give you my established canon, then a new chapter. Compare the chapter against the canon and flag anything that contradicts it.

Check specifically for:
1. Age mismatches -- a character's stated or implied age doesn't match birth year + the chapter's story year
2. Dead-but-active -- a character marked deceased appears alive/active in a chapter set after their death year
3. Trait contradictions -- physical traits that don't match what's already established
4. Name errors -- misspelled names, wrong character name used, or a name that doesn't match anyone in my character list
5. Status/location oddities -- anything that conflicts with where a character or place should logically be
6. Relationship contradictions -- a relationship in the chapter that conflicts with what's already recorded

For each issue found, give me: character/place name, what's wrong, exact quote, page number, canon value vs. chapter value, and a one-line explanation.

Also separately list any new facts in the chapter worth adding to my canon.

Don't rewrite or fix my chapter. Just flag things for me to review.

---

## MY CANON

Story's current year context: Year {chapter.get('story_year', '(not set)')} (this chapter)

Characters:
{char_lines}

Places:
{place_lines}

Kingdoms:
{kingdom_lines}

Timeline:
{timeline_lines}

Relationships:
{rel_lines}

---

## THIS CHAPTER

Chapter: {chapter.get('title', '(untitled)')} (Chapter #{chapter.get('number', '?')})
Story year this chapter is set in: {chapter.get('story_year', '(not set)')}

Chapter text (with page markers):

{chapter_text}
"""
    return prompt


def save_prompt_for_chapter(chapter_id, chapter_file_path=None):
    """Builds the prompt and writes it to a .txt file. Returns the output path."""
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    chapter = db.get_chapter(chapter_id)
    prompt = build_prompt_for_chapter(chapter_id, chapter_file_path)
    safe_title = "".join(c if c.isalnum() else "_" for c in (chapter.get("title") or f"chapter_{chapter_id}"))
    out_path = os.path.join(OUTPUT_DIR, f"{safe_title}_continuity_prompt.txt")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(prompt)
    return out_path
