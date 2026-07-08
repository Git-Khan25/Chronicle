"""
main.py - The Story Bible: a terminal-based worldbuilding & continuity
tracker for a novel saga.

Run with:  python main.py

All data is stored in benora_bible.db (SQLite), created automatically
next to this file on first run, and auto-loaded on every run after that.
"""

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.prompt import Prompt, IntPrompt, Confirm

import db
import prompt_export
import export_bible
import backup
import readers

console = Console()


# ---------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------
def pause():
    Prompt.ask("\n[dim]Press Enter to continue[/dim]", default="", show_default=False)


def ask_optional_int(label, current=None):
    default_str = str(current) if current is not None else ""
    val = Prompt.ask(label, default=default_str, show_default=bool(default_str))
    val = val.strip()
    return int(val) if val else None


def ask(label, current=""):
    return Prompt.ask(label, default=current or "", show_default=False)


def ask_choice(label, options, current=None):
    default = current if current in options else options[0]
    return Prompt.ask(label, choices=options, default=default)


def status_dot(status):
    if status == "Deceased":
        return "[red]\u271d Deceased[/red]"
    elif status == "Missing":
        return "[yellow]? Missing[/yellow]"
    elif status == "Unknown":
        return "[dim]? Unknown[/dim]"
    return "[green]\u25cf Alive[/green]"


# ---------------------------------------------------------------------
# CHARACTERS
# ---------------------------------------------------------------------
def characters_menu():
    while True:
        console.clear()
        console.print(Panel("CHARACTERS", style="bold magenta"))
        console.print("1. List characters")
        console.print("2. Add character")
        console.print("3. Edit character")
        console.print("4. Delete character")
        console.print("5. Filter by affiliation")
        console.print("0. Back")
        choice = Prompt.ask("Choose", choices=["0", "1", "2", "3", "4", "5"])

        if choice == "1":
            list_characters()
            pause()
        elif choice == "2":
            add_character()
        elif choice == "3":
            edit_character()
        elif choice == "4":
            delete_character()
        elif choice == "5":
            filter_characters_by_affiliation()
        elif choice == "0":
            return


def list_characters(characters=None):
    chars = characters if characters is not None else db.all_characters()
    if not chars:
        console.print("[dim]No characters recorded yet.[/dim]")
        return
    table = Table(title="Characters")
    table.add_column("ID", style="dim")
    table.add_column("Name")
    table.add_column("Age / Status")
    table.add_column("Role")
    table.add_column("Affiliation")
    table.add_column("Part")

    for ch in chars:
        age, frozen, label = db.character_age_info(ch)
        status_str = status_dot(ch["status"])
        age_str = f"{status_str}\n{label}" if age is not None else status_str
        intro = ch.get("intro_chapter_id")
        chapter = db.get_chapter(intro) if intro else None
        chapter_label = chapter["title"] if chapter else "\u2014"
        table.add_row(
            str(ch["id"]), ch["name"], age_str, ch["role"] or "\u2014",
            ch["affiliation"] or "\u2014", chapter_label
        )
    console.print(table)


def filter_characters_by_affiliation():
    aff = ask("Affiliation to filter by")
    matches = [c for c in db.all_characters() if (c.get("affiliation") or "").strip().lower() == aff.strip().lower()]
    list_characters(matches)
    pause()


def _character_form(existing=None):
    existing = existing or {}
    name = ask("Name", existing.get("name", ""))
    aliases = ask("Aliases (comma-separated)", existing.get("aliases", ""))
    birth_year = ask_optional_int("Birth year (story calendar)", existing.get("birth_year"))
    status = ask_choice("Status", ["Alive", "Deceased", "Unknown", "Missing"], existing.get("status"))
    death_year = None
    death_chapter_id = existing.get("death_chapter_id")
    if status == "Deceased":
        death_year = ask_optional_int("Death year", existing.get("death_year"))
        list_chapters(quiet=True)
        death_chapter_id = ask_optional_int("Chapter ID they died in (blank if none)", existing.get("death_chapter_id"))
    role = ask("Role / title", existing.get("role", ""))
    affiliation = ask("House / affiliation", existing.get("affiliation", ""))
    physical = ask("Physical traits", existing.get("physical", ""))
    description = ask("Description", existing.get("description", ""))
    arc = ask("Arc notes", existing.get("arc", ""))
    keywords = ask("Tags (comma-separated, e.g. prophecy, betrayal)", existing.get("keywords", ""))
    list_chapters(quiet=True)
    intro_chapter_id = ask_optional_int("Chapter ID introduced in (blank if none)", existing.get("intro_chapter_id"))
    console.print("[dim]Parents (for family tree) -- optional[/dim]")
    list_characters()
    father_id = ask_optional_int("Father's character ID (blank if none/unknown)", existing.get("father_id"))
    mother_id = ask_optional_int("Mother's character ID (blank if none/unknown)", existing.get("mother_id"))

    return {
        "name": name, "aliases": aliases, "birth_year": birth_year,
        "status": status, "death_year": death_year, "death_chapter_id": death_chapter_id,
        "role": role, "affiliation": affiliation, "physical": physical,
        "description": description, "arc": arc, "intro_chapter_id": intro_chapter_id,
        "keywords": keywords, "father_id": father_id, "mother_id": mother_id,
    }


def add_character():
    console.print(Panel("Add Character", style="bold green"))
    fields = _character_form()
    cid = db.add_character(fields)
    console.print(f"[green]Added character #{cid}: {fields['name']}[/green]")
    pause()


def edit_character():
    list_characters()
    cid = IntPrompt.ask("Character ID to edit (0 to cancel)")
    if cid == 0:
        return
    existing = db.get_character(cid)
    if not existing:
        console.print("[red]Not found.[/red]")
        pause()
        return
    console.print(Panel(f"Editing {existing['name']}", style="bold yellow"))
    fields = _character_form(existing)
    db.update_character(cid, fields)
    console.print("[green]Updated.[/green]")
    pause()


def delete_character():
    list_characters()
    cid = IntPrompt.ask("Character ID to delete (0 to cancel)")
    if cid == 0:
        return
    existing = db.get_character(cid)
    if not existing:
        console.print("[red]Not found.[/red]")
        pause()
        return
    if Confirm.ask(f"Delete {existing['name']}? (moved to Trash -- can be restored later)"):
        db.delete_character(cid)
        console.print("[green]Deleted (moved to Trash).[/green]")
    pause()


# ---------------------------------------------------------------------
# RELATIONSHIPS
# ---------------------------------------------------------------------
def relationships_menu():
    while True:
        console.clear()
        console.print(Panel("CHARACTER RELATIONSHIPS", style="bold magenta"))
        console.print("1. List relationships")
        console.print("2. Add relationship")
        console.print("3. Delete relationship")
        console.print("4. View relationship web for a character")
        console.print("0. Back")
        choice = Prompt.ask("Choose", choices=["0", "1", "2", "3", "4"])

        if choice == "1":
            list_relationships()
            pause()
        elif choice == "2":
            add_relationship()
        elif choice == "3":
            delete_relationship_flow()
        elif choice == "4":
            relationship_web()
        elif choice == "0":
            return


def list_relationships():
    rels = db.all_relationships()
    if not rels:
        console.print("[dim]No relationships recorded yet.[/dim]")
        return
    table = Table(title="Relationships")
    table.add_column("ID", style="dim")
    table.add_column("Character A")
    table.add_column("Type")
    table.add_column("Character B")
    table.add_column("Notes")
    for r in rels:
        a = db.get_character(r["char_a_id"])
        b = db.get_character(r["char_b_id"])
        table.add_row(
            str(r["id"]), a["name"] if a else "?", r["relation_type"] or "\u2014",
            b["name"] if b else "?", r["notes"] or "\u2014"
        )
    console.print(table)


def add_relationship():
    list_characters()
    a_id = IntPrompt.ask("Character A ID")
    b_id = IntPrompt.ask("Character B ID")
    relation_type = ask("Relationship type (e.g. sibling, rival, mentor)")
    notes = ask("Notes")
    if not db.get_character(a_id) or not db.get_character(b_id):
        console.print("[red]One or both character IDs don't exist.[/red]")
        pause()
        return
    db.add_relationship({"char_a_id": a_id, "char_b_id": b_id, "relation_type": relation_type, "notes": notes})
    console.print("[green]Relationship added.[/green]")
    pause()


def delete_relationship_flow():
    list_relationships()
    rid = IntPrompt.ask("Relationship ID to delete (0 to cancel)")
    if rid == 0:
        return
    db.delete_relationship(rid)
    console.print("[green]Deleted.[/green]")
    pause()


def relationship_web():
    list_characters()
    cid = IntPrompt.ask("Character ID to view their relationship web (0 to cancel)")
    if cid == 0:
        return
    ch = db.get_character(cid)
    if not ch:
        console.print("[red]Not found.[/red]")
        pause()
        return
    rels = db.relationships_for_character(cid)
    console.print(Panel(f"Relationship web for {ch['name']}", style="bold cyan"))
    if not rels:
        console.print("[dim]No relationships recorded for this character.[/dim]")
    else:
        table = Table()
        table.add_column("Connected to")
        table.add_column("Relationship")
        table.add_column("Notes")
        for r in rels:
            other_id = r["char_b_id"] if r["char_a_id"] == cid else r["char_a_id"]
            other = db.get_character(other_id)
            table.add_row(other["name"] if other else "?", r["relation_type"] or "\u2014", r["notes"] or "\u2014")
        console.print(table)

    # family
    father, mother = db.parents_of(ch)
    kids = db.children_of(cid)
    if father or mother or kids:
        console.print("\n[bold]Family:[/bold]")
        if father:
            console.print(f"  Father: {father['name']}")
        if mother:
            console.print(f"  Mother: {mother['name']}")
        if kids:
            console.print(f"  Children: {', '.join(k['name'] for k in kids)}")
    pause()


# ---------------------------------------------------------------------
# PLACES
# ---------------------------------------------------------------------
def places_menu():
    while True:
        console.clear()
        console.print(Panel("PLACES", style="bold magenta"))
        console.print("1. List places")
        console.print("2. Add place")
        console.print("3. Edit place")
        console.print("4. Delete place")
        console.print("5. Filter by kingdom")
        console.print("0. Back")
        choice = Prompt.ask("Choose", choices=["0", "1", "2", "3", "4", "5"])

        if choice == "1":
            list_places()
            pause()
        elif choice == "2":
            add_place()
        elif choice == "3":
            edit_place()
        elif choice == "4":
            delete_place()
        elif choice == "5":
            filter_places_by_kingdom()
        elif choice == "0":
            return


def list_places(places=None, quiet=False):
    result = places if places is not None else db.all_places()
    if not result:
        if not quiet:
            console.print("[dim]No places recorded yet.[/dim]")
        return
    table = Table(title="Places")
    table.add_column("ID", style="dim")
    table.add_column("Name")
    table.add_column("Kingdom")
    table.add_column("Type")
    for p in result:
        kname = "\u2014"
        if p.get("kingdom_id"):
            k = db.get_kingdom(p["kingdom_id"])
            kname = k["name"] if k else "\u2014"
        table.add_row(str(p["id"]), p["name"], kname, p["type"] or "\u2014")
    console.print(table)


def filter_places_by_kingdom():
    list_kingdoms()
    kid = IntPrompt.ask("Kingdom ID to filter by")
    matches = db.places_in_kingdom(kid)
    list_places(matches)
    pause()


def _place_form(existing=None):
    existing = existing or {}
    name = ask("Name", existing.get("name", ""))
    aliases = ask("Aliases", existing.get("aliases", ""))
    list_kingdoms(quiet=True)
    kingdom_id = ask_optional_int("Kingdom ID (blank if none)", existing.get("kingdom_id"))
    place_type = ask_choice("Type", ["City", "Castle / hold", "Ruins", "Wilderness", "Kingdom", "Other"], existing.get("type"))
    description = ask("Description", existing.get("description", ""))
    events = ask("Key events here", existing.get("events", ""))
    keywords = ask("Tags (comma-separated)", existing.get("keywords", ""))
    return {"name": name, "aliases": aliases, "kingdom_id": kingdom_id, "type": place_type,
            "description": description, "events": events, "keywords": keywords}


def add_place():
    console.print(Panel("Add Place", style="bold green"))
    fields = _place_form()
    pid = db.add_place(fields)
    console.print(f"[green]Added place #{pid}: {fields['name']}[/green]")
    pause()


def edit_place():
    list_places()
    pid = IntPrompt.ask("Place ID to edit (0 to cancel)")
    if pid == 0:
        return
    existing = db.get_place(pid)
    if not existing:
        console.print("[red]Not found.[/red]")
        pause()
        return
    fields = _place_form(existing)
    db.update_place(pid, fields)
    console.print("[green]Updated.[/green]")
    pause()


def delete_place():
    list_places()
    pid = IntPrompt.ask("Place ID to delete (0 to cancel)")
    if pid == 0:
        return
    db.delete_place(pid)
    console.print("[green]Deleted (moved to Trash).[/green]")
    pause()


# ---------------------------------------------------------------------
# KINGDOMS
# ---------------------------------------------------------------------
def kingdoms_menu():
    while True:
        console.clear()
        console.print(Panel("KINGDOMS", style="bold magenta"))
        console.print("1. List kingdoms")
        console.print("2. Add kingdom")
        console.print("3. Edit kingdom")
        console.print("4. Delete kingdom")
        console.print("0. Back")
        choice = Prompt.ask("Choose", choices=["0", "1", "2", "3", "4"])

        if choice == "1":
            list_kingdoms()
            pause()
        elif choice == "2":
            add_kingdom()
        elif choice == "3":
            edit_kingdom()
        elif choice == "4":
            delete_kingdom()
        elif choice == "0":
            return


def list_kingdoms(quiet=False):
    kingdoms = db.all_kingdoms()
    if not kingdoms:
        if not quiet:
            console.print("[dim]No kingdoms recorded yet.[/dim]")
        return
    table = Table(title="Kingdoms")
    table.add_column("ID", style="dim")
    table.add_column("Name")
    table.add_column("Rulers")
    for k in kingdoms:
        table.add_row(str(k["id"]), k["name"], k["rulers"] or "\u2014")
    console.print(table)


def _kingdom_form(existing=None):
    existing = existing or {}
    name = ask("Name", existing.get("name", ""))
    rulers = ask("Rulers", existing.get("rulers", ""))
    description = ask("Description", existing.get("description", ""))
    keywords = ask("Tags (comma-separated)", existing.get("keywords", ""))
    return {"name": name, "rulers": rulers, "description": description, "keywords": keywords}


def add_kingdom():
    console.print(Panel("Add Kingdom", style="bold green"))
    fields = _kingdom_form()
    kid = db.add_kingdom(fields)
    console.print(f"[green]Added kingdom #{kid}: {fields['name']}[/green]")
    pause()


def edit_kingdom():
    list_kingdoms()
    kid = IntPrompt.ask("Kingdom ID to edit (0 to cancel)")
    if kid == 0:
        return
    existing = db.get_kingdom(kid)
    if not existing:
        console.print("[red]Not found.[/red]")
        pause()
        return
    fields = _kingdom_form(existing)
    db.update_kingdom(kid, fields)
    console.print("[green]Updated.[/green]")
    pause()


def delete_kingdom():
    list_kingdoms()
    kid = IntPrompt.ask("Kingdom ID to delete (0 to cancel)")
    if kid == 0:
        return
    db.delete_kingdom(kid)
    console.print("[green]Deleted (moved to Trash).[/green]")
    pause()


# ---------------------------------------------------------------------
# TIMELINE
# ---------------------------------------------------------------------
def timeline_menu():
    while True:
        console.clear()
        console.print(Panel("TIMELINE", style="bold magenta"))
        console.print("1. List timeline")
        console.print("2. Add event")
        console.print("3. Edit event")
        console.print("4. Delete event")
        console.print("0. Back")
        choice = Prompt.ask("Choose", choices=["0", "1", "2", "3", "4"])

        if choice == "1":
            list_timeline()
            pause()
        elif choice == "2":
            add_timeline_event()
        elif choice == "3":
            edit_timeline_event()
        elif choice == "4":
            delete_timeline_event()
        elif choice == "0":
            return


def list_timeline():
    events = sorted(db.all_timeline_events(), key=lambda e: e["year"] or 0)
    if not events:
        console.print("[dim]No timeline events recorded yet.[/dim]")
        return
    table = Table(title="Timeline")
    table.add_column("ID", style="dim")
    table.add_column("Year")
    table.add_column("Title")
    table.add_column("Era")
    table.add_column("Chapter")
    for e in events:
        chapter = db.get_chapter(e["chapter_id"]) if e["chapter_id"] else None
        table.add_row(str(e["id"]), str(e["year"] or "\u2014"), e["title"], e["tag"] or "\u2014",
                      chapter["title"] if chapter else "\u2014")
    console.print(table)


def _timeline_form(existing=None):
    existing = existing or {}
    year = ask_optional_int("Year", existing.get("year"))
    title = ask("Event title", existing.get("title", ""))
    tag = ask_choice("Era", ["Past", "Present"], existing.get("tag"))
    description = ask("Description", existing.get("description", ""))
    keywords = ask("Tags (comma-separated)", existing.get("keywords", ""))
    list_chapters(quiet=True)
    chapter_id = ask_optional_int("Chapter ID (blank if none)", existing.get("chapter_id"))
    return {"year": year, "title": title, "tag": tag, "description": description,
            "chapter_id": chapter_id, "keywords": keywords}


def add_timeline_event():
    console.print(Panel("Add Timeline Event", style="bold green"))
    fields = _timeline_form()
    tid = db.add_timeline_event(fields)
    console.print(f"[green]Added event #{tid}[/green]")
    pause()


def edit_timeline_event():
    list_timeline()
    tid = IntPrompt.ask("Event ID to edit (0 to cancel)")
    if tid == 0:
        return
    existing = next((e for e in db.all_timeline_events() if e["id"] == tid), None)
    if not existing:
        console.print("[red]Not found.[/red]")
        pause()
        return
    fields = _timeline_form(existing)
    db.update_timeline_event(tid, fields)
    console.print("[green]Updated.[/green]")
    pause()


def delete_timeline_event():
    list_timeline()
    tid = IntPrompt.ask("Event ID to delete (0 to cancel)")
    if tid == 0:
        return
    db.delete_timeline_event(tid)
    console.print("[green]Deleted (moved to Trash).[/green]")
    pause()


# ---------------------------------------------------------------------
# CHAPTERS
# ---------------------------------------------------------------------
def chapters_menu():
    while True:
        console.clear()
        console.print(Panel("CHAPTERS (unlimited)", style="bold magenta"))
        console.print("1. List chapters")
        console.print("2. Add chapter")
        console.print("3. Edit chapter")
        console.print("4. Delete chapter")
        console.print("5. View chapter snapshot (character ages at this chapter)")
        console.print("6. Export continuity-check prompt for a chapter")
        console.print("0. Back")
        choice = Prompt.ask("Choose", choices=["0", "1", "2", "3", "4", "5", "6"])

        if choice == "1":
            list_chapters()
            pause()
        elif choice == "2":
            add_chapter()
        elif choice == "3":
            edit_chapter()
        elif choice == "4":
            delete_chapter()
        elif choice == "5":
            chapter_snapshot()
        elif choice == "6":
            export_prompt_flow()
        elif choice == "0":
            return


def list_chapters(quiet=False):
    chapters = sorted(db.all_chapters(), key=lambda c: (c["number"] is None, c["number"] or 0))
    if not chapters:
        if not quiet:
            console.print("[dim]No chapters recorded yet.[/dim]")
        return
    table = Table(title=f"Chapters (total words: {db.total_word_count():,})")
    table.add_column("ID", style="dim")
    table.add_column("#")
    table.add_column("Title")
    table.add_column("Status")
    table.add_column("Story Year")
    table.add_column("Words")
    table.add_column("File")
    for c in chapters:
        wc = f"{c['word_count']:,}" if c.get("word_count") else "\u2014"
        table.add_row(str(c["id"]), str(c["number"] or "\u2014"), c["title"],
                      c["status"] or "\u2014", str(c["story_year"] or "\u2014"), wc, c["file_path"] or "\u2014")
    console.print(table)


def _chapter_form(existing=None):
    existing = existing or {}
    number = ask_optional_int("Chapter number", existing.get("number"))
    title = ask("Title", existing.get("title", ""))
    status = ask_choice("Status", ["Planned", "Outlining", "Drafting", "Rewriting", "Editing", "Complete"], existing.get("status"))
    story_year = ask_optional_int("Story year this chapter is set in", existing.get("story_year"))
    file_path = ask("File path to .docx/.pdf (blank if none)", existing.get("file_path", ""))
    notes = ask("Notes", existing.get("notes", ""))

    word_count = existing.get("word_count")
    if file_path:
        console.print("[dim]Reading file to count words...[/dim]")
        counted = readers.count_words(file_path)
        if counted is not None:
            word_count = counted
            console.print(f"[green]Word count: {counted:,}[/green]")
        else:
            console.print("[yellow]Couldn't read that file for a word count -- check the path.[/yellow]")

    return {"number": number, "title": title, "status": status, "story_year": story_year,
            "file_path": file_path, "notes": notes, "word_count": word_count}


def add_chapter():
    console.print(Panel("Add Chapter", style="bold green"))
    fields = _chapter_form()
    chid = db.add_chapter(fields)
    console.print(f"[green]Added chapter #{chid}: {fields['title']}[/green]")
    pause()


def edit_chapter():
    list_chapters()
    chid = IntPrompt.ask("Chapter ID to edit (0 to cancel)")
    if chid == 0:
        return
    existing = db.get_chapter(chid)
    if not existing:
        console.print("[red]Not found.[/red]")
        pause()
        return
    fields = _chapter_form(existing)
    db.update_chapter(chid, fields)
    console.print("[green]Updated.[/green]")
    pause()


def delete_chapter():
    list_chapters()
    chid = IntPrompt.ask("Chapter ID to delete (0 to cancel)")
    if chid == 0:
        return
    db.delete_chapter(chid)
    console.print("[green]Deleted (moved to Trash).[/green]")
    pause()


def chapter_snapshot():
    list_chapters()
    chid = IntPrompt.ask("Chapter ID to view snapshot for (0 to cancel)")
    if chid == 0:
        return
    chapter = db.get_chapter(chid)
    if not chapter:
        console.print("[red]Not found.[/red]")
        pause()
        return
    ref_year = chapter.get("story_year")
    table = Table(title=f"Character ages as of '{chapter['title']}' (Year {ref_year or '?'})")
    table.add_column("Name")
    table.add_column("Age / Status")
    for ch in db.all_characters():
        age, frozen, label = db.character_age_info(ch, reference_year=ref_year)
        table.add_row(ch["name"], f"{status_dot(ch['status'])} {label}")
    console.print(table)
    pause()


def export_prompt_flow():
    list_chapters()
    chid = IntPrompt.ask("Chapter ID to export a continuity-check prompt for (0 to cancel)")
    if chid == 0:
        return
    try:
        out_path = prompt_export.save_prompt_for_chapter(chid)
        console.print(f"[green]Saved to: {out_path}[/green]")
        console.print("[dim]Open that file, copy everything in it, and paste it into a chat with Claude.[/dim]")
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
    pause()


# ---------------------------------------------------------------------
# SEARCH
# ---------------------------------------------------------------------
def search_menu():
    console.clear()
    console.print(Panel("SEARCH EVERYTHING", style="bold magenta"))
    console.print("1. Search by keyword (any field)")
    console.print("2. Search by tag")
    console.print("0. Back")
    choice = Prompt.ask("Choose", choices=["0", "1", "2"])

    if choice == "1":
        query = ask("Search for")
        results = db.global_search(query)
        _print_search_results(results)
        pause()
    elif choice == "2":
        tag = ask("Tag to search for")
        results = db.search_by_tag(tag)
        _print_search_results(results)
        pause()


def _print_search_results(results):
    total = sum(len(v) for v in results.values())
    if total == 0:
        console.print("[dim]No matches found.[/dim]")
        return
    if results.get("characters"):
        console.print("\n[bold]Characters[/bold]")
        list_characters(results["characters"])
    if results.get("places"):
        console.print("\n[bold]Places[/bold]")
        list_places(results["places"])
    if results.get("kingdoms"):
        console.print("\n[bold]Kingdoms[/bold]")
        table = Table()
        table.add_column("ID")
        table.add_column("Name")
        table.add_column("Rulers")
        for k in results["kingdoms"]:
            table.add_row(str(k["id"]), k["name"], k["rulers"] or "\u2014")
        console.print(table)
    if results.get("timeline"):
        console.print("\n[bold]Timeline[/bold]")
        table = Table()
        table.add_column("ID")
        table.add_column("Year")
        table.add_column("Title")
        for e in results["timeline"]:
            table.add_row(str(e["id"]), str(e["year"] or "\u2014"), e["title"])
        console.print(table)


# ---------------------------------------------------------------------
# FAMILY TREE
# ---------------------------------------------------------------------
def family_tree_menu():
    console.clear()
    console.print(Panel("FAMILY TREE", style="bold magenta"))
    list_characters()
    cid = IntPrompt.ask("Character ID to view their family tree (0 to cancel)")
    if cid == 0:
        return
    ch = db.get_character(cid)
    if not ch:
        console.print("[red]Not found.[/red]")
        pause()
        return

    console.print(Panel(f"Family tree: {ch['name']}", style="bold cyan"))
    father, mother = db.parents_of(ch)
    console.print(f"Father: {father['name'] if father else '(unknown)'}")
    console.print(f"Mother: {mother['name'] if mother else '(unknown)'}")
    console.print(f"\n[bold]{ch['name']}[/bold]")
    _print_descendants(cid, depth=1)
    pause()


def _print_descendants(cid, depth):
    kids = db.children_of(cid)
    for k in kids:
        indent = "  " * depth
        age, frozen, label = db.character_age_info(k)
        console.print(f"{indent}\u2514\u2500 {k['name']} ({status_dot(k['status'])} {label})")
        _print_descendants(k["id"], depth + 1)


# ---------------------------------------------------------------------
# TRASH
# ---------------------------------------------------------------------
def trash_menu():
    while True:
        console.clear()
        console.print(Panel("TRASH", style="bold red"))
        trash = db.all_trash()
        if not trash:
            console.print("[dim]Trash is empty.[/dim]")
            pause()
            return

        for table_name, rows in trash.items():
            console.print(f"\n[bold]{table_name}[/bold]")
            for r in rows:
                label = r.get("name") or r.get("title") or f"id {r['id']}"
                console.print(f"  [{table_name}#{r['id']}] {label}")

        console.print("\n1. Restore an item")
        console.print("2. Permanently delete an item (cannot be undone)")
        console.print("0. Back")
        choice = Prompt.ask("Choose", choices=["0", "1", "2"])

        if choice == "1":
            table_name = ask("Table (characters/places/kingdoms/timeline/relationships/chapters)")
            rid = IntPrompt.ask("ID to restore")
            if table_name in db.SOFT_DELETE_TABLES:
                db.restore(table_name, rid)
                console.print("[green]Restored.[/green]")
            else:
                console.print("[red]Unknown table name.[/red]")
            pause()
        elif choice == "2":
            table_name = ask("Table (characters/places/kingdoms/timeline/relationships/chapters)")
            rid = IntPrompt.ask("ID to permanently delete")
            if Confirm.ask("This cannot be undone. Are you sure?"):
                db.purge(table_name, rid)
                console.print("[green]Permanently deleted.[/green]")
            pause()
        elif choice == "0":
            return


# ---------------------------------------------------------------------
# FULL BIBLE EXPORT & BACKUP
# ---------------------------------------------------------------------
def export_menu():
    console.clear()
    console.print(Panel("EXPORT FULL BIBLE", style="bold magenta"))
    console.print("Generates one readable document with every character, place, kingdom, and timeline event.")
    if Confirm.ask("Generate now?"):
        out_path = export_bible.save_full_bible()
        console.print(f"[green]Saved to: {out_path}[/green]")
    pause()


def backup_menu():
    while True:
        console.clear()
        console.print(Panel("BACKUP / RESTORE", style="bold magenta"))
        console.print("1. Create backup (JSON)")
        console.print("2. Restore from backup")
        console.print("3. List backups")
        console.print("0. Back")
        choice = Prompt.ask("Choose", choices=["0", "1", "2", "3"])

        if choice == "1":
            out_path = backup.export_to_json()
            console.print(f"[green]Backup saved to: {out_path}[/green]")
            pause()
        elif choice == "2":
            backups = backup.list_backups()
            if not backups:
                console.print("[dim]No backups found.[/dim]")
                pause()
                continue
            for b in backups:
                console.print(f"  - {b}")
            fname = ask("Filename to restore from")
            full_path = f"{backup.BACKUP_DIR}/{fname}"
            if Confirm.ask("This will REPLACE your current data with the backup. Continue?"):
                try:
                    count = backup.import_from_json(full_path)
                    console.print(f"[green]Restored {count} records.[/green]")
                except Exception as e:
                    console.print(f"[red]Error: {e}[/red]")
            pause()
        elif choice == "3":
            for b in backup.list_backups():
                console.print(f"  - {b}")
            pause()
        elif choice == "0":
            return


# ---------------------------------------------------------------------
# SETTINGS
# ---------------------------------------------------------------------
def settings_menu():
    while True:
        console.clear()
        console.print(Panel("SETTINGS", style="bold magenta"))
        current_override = db.get_setting("current_year")
        computed = db.current_story_year()
        console.print(f"Current story year override: [bold]{current_override or '(none set)'}[/bold]")
        console.print(f"Computed 'present' (latest chapter's story year): [bold]{computed or '(no chapters yet)'}[/bold]")
        console.print("\n1. Set current story year override")
        console.print("2. Clear override (use latest chapter year instead)")
        console.print("0. Back")
        choice = Prompt.ask("Choose", choices=["0", "1", "2"])

        if choice == "1":
            year = IntPrompt.ask("Set current story year to")
            db.set_setting("current_year", str(year))
            console.print("[green]Saved.[/green]")
            pause()
        elif choice == "2":
            db.set_setting("current_year", "")
            console.print("[green]Cleared.[/green]")
            pause()
        elif choice == "0":
            return


# ---------------------------------------------------------------------
# MAIN MENU
# ---------------------------------------------------------------------
def main():
    db.init_db()
    while True:
        console.clear()
        console.print(Panel.fit(
            "[bold gold1]THE STORY BIBLE[/bold gold1]\n[dim italic]a chronicle for The Shadow of Benora[/dim italic]",
            border_style="magenta"
        ))
        console.print(f"1. Characters        ({len(db.all_characters())})")
        console.print(f"2. Relationships      ({len(db.all_relationships())})")
        console.print(f"3. Places             ({len(db.all_places())})")
        console.print(f"4. Kingdoms           ({len(db.all_kingdoms())})")
        console.print(f"5. Timeline           ({len(db.all_timeline_events())})")
        console.print(f"6. Chapters           ({len(db.all_chapters())})")
        console.print("7. Search everything")
        console.print("8. Family tree")
        console.print("9. Export full bible (document)")
        console.print("10. Backup / Restore")
        console.print("11. Trash (restore deleted items)")
        console.print("12. Settings")
        console.print("0. Exit")

        choice = Prompt.ask("\nChoose", choices=[str(i) for i in range(13)])

        if choice == "1":
            characters_menu()
        elif choice == "2":
            relationships_menu()
        elif choice == "3":
            places_menu()
        elif choice == "4":
            kingdoms_menu()
        elif choice == "5":
            timeline_menu()
        elif choice == "6":
            chapters_menu()
        elif choice == "7":
            search_menu()
        elif choice == "8":
            family_tree_menu()
        elif choice == "9":
            export_menu()
        elif choice == "10":
            backup_menu()
        elif choice == "11":
            trash_menu()
        elif choice == "12":
            settings_menu()
        elif choice == "0":
            console.print("[dim]Farewell, chronicler.[/dim]")
            break


if __name__ == "__main__":
    main()
