"""
export_bible.py - Compiles everything in the database into one readable
Markdown document: every character, place, kingdom, timeline event, and
chapter list. Meant for reading start-to-finish or handing to a co-writer,
as opposed to prompt_export.py which builds a continuity-check prompt for
one specific chapter.
"""

import os
import db

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "exports")


def _char_section(ch):
    lines = [f"### {ch['name']}" + (f" *(\"{ch['aliases']}\")*" if ch['aliases'] else "")]
    age, frozen, label = db.character_age_info(ch)
    lines.append(f"- **Status:** {ch['status'] or 'Unknown'} — {label}")
    if ch.get("role"):
        lines.append(f"- **Role:** {ch['role']}")
    if ch.get("affiliation"):
        lines.append(f"- **Affiliation:** {ch['affiliation']}")
    if ch.get("birth_year"):
        lines.append(f"- **Born:** Year {ch['birth_year']}")
    father, mother = db.parents_of(ch)
    if father or mother:
        parents = ", ".join(p["name"] for p in [father, mother] if p)
        lines.append(f"- **Parents:** {parents}")
    kids = db.children_of(ch["id"])
    if kids:
        lines.append(f"- **Children:** {', '.join(k['name'] for k in kids)}")
    if ch.get("physical"):
        lines.append(f"- **Physical traits:** {ch['physical']}")
    if ch.get("keywords"):
        lines.append(f"- **Tags:** {ch['keywords']}")
    if ch.get("description"):
        lines.append(f"\n{ch['description']}")
    if ch.get("arc"):
        lines.append(f"\n**Arc notes:** {ch['arc']}")

    rels = db.relationships_for_character(ch["id"])
    if rels:
        rel_lines = []
        for r in rels:
            other_id = r["char_b_id"] if r["char_a_id"] == ch["id"] else r["char_a_id"]
            other = db.get_character(other_id)
            if other:
                rel_lines.append(f"  - {r['relation_type'] or 'connected to'}: {other['name']}" + (f" ({r['notes']})" if r["notes"] else ""))
        if rel_lines:
            lines.append("\n**Relationships:**")
            lines.extend(rel_lines)

    return "\n".join(lines)


def _place_section(pl):
    lines = [f"### {pl['name']}" + (f" *(\"{pl['aliases']}\")*" if pl['aliases'] else "")]
    if pl.get("kingdom_id"):
        k = db.get_kingdom(pl["kingdom_id"])
        if k:
            lines.append(f"- **Kingdom:** {k['name']}")
    if pl.get("type"):
        lines.append(f"- **Type:** {pl['type']}")
    if pl.get("keywords"):
        lines.append(f"- **Tags:** {pl['keywords']}")
    if pl.get("description"):
        lines.append(f"\n{pl['description']}")
    if pl.get("events"):
        lines.append(f"\n**Key events here:** {pl['events']}")
    return "\n".join(lines)


def _kingdom_section(k):
    lines = [f"### {k['name']}"]
    if k.get("rulers"):
        lines.append(f"- **Rulers:** {k['rulers']}")
    places = db.places_in_kingdom(k["id"])
    if places:
        lines.append(f"- **Places:** {', '.join(p['name'] for p in places)}")
    if k.get("description"):
        lines.append(f"\n{k['description']}")
    return "\n".join(lines)


def generate_full_bible():
    """Builds the full document as a string."""
    parts = ["# The Story Bible\n"]

    word_total = db.total_word_count()
    if word_total:
        parts.append(f"*Total manuscript word count so far: {word_total:,}*\n")

    parts.append("## Chapters\n")
    chapters = sorted(db.all_chapters(), key=lambda c: (c["number"] is None, c["number"] or 0))
    if chapters:
        for c in chapters:
            wc = f", {c['word_count']:,} words" if c.get("word_count") else ""
            parts.append(f"- **#{c['number'] or '?'} {c['title']}** — {c['status'] or 'Planned'}, Year {c['story_year'] or '?'}{wc}")
    else:
        parts.append("*(none yet)*")

    parts.append("\n## Kingdoms\n")
    kingdoms = db.all_kingdoms()
    if kingdoms:
        for k in kingdoms:
            parts.append(_kingdom_section(k))
            parts.append("")
    else:
        parts.append("*(none yet)*")

    parts.append("\n## Places\n")
    places = db.all_places()
    if places:
        for p in places:
            parts.append(_place_section(p))
            parts.append("")
    else:
        parts.append("*(none yet)*")

    parts.append("\n## Characters\n")
    characters = db.all_characters()
    if characters:
        for ch in characters:
            parts.append(_char_section(ch))
            parts.append("")
    else:
        parts.append("*(none yet)*")

    parts.append("\n## Timeline\n")
    timeline = sorted(db.all_timeline_events(), key=lambda e: e["year"] or 0)
    if timeline:
        for e in timeline:
            parts.append(f"- **Year {e['year']}** — {e['title']}" + (f": {e['description']}" if e["description"] else ""))
    else:
        parts.append("*(none yet)*")

    return "\n".join(parts)


def save_full_bible():
    """Generates and saves the full bible document. Returns the output path."""
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    content = generate_full_bible()
    out_path = os.path.join(OUTPUT_DIR, "story_bible_full.md")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(content)
    return out_path
