# הלשונית "שושלות יהודיות": כל המידע על קבוצות יהודיות במקום אחד -
#   אבותינו (AB, הקו האבהי), אמותינו (MB, הקו האימהי) - מהרשימות של JewishDNA,
#   וענפי כוהנים ולוויים - מהאתר "לבית אבותם".
# הלשוניות Y-DNA, mtDNA ו"התוצאות שלי" לא מציגות שום מידע על קבוצות. בלשונית "חיפוש בעץ" המידע מופיע במסגרת נפרדת
# בתחתית התשובה (search_section), שנבנית כאן.
# המתג: ab_available() / mb_available() - לפי קיום קובצי הרשימות. בלי הקובץ החלק הזה מוחלף בקישורים לאתר שלהם,
# ובחיפוש לא מופיעה שורת קבוצה. ענפי הכוהנים (הקובץ kohanim_leviim.csv) תמיד מופיעים.
import os
import tkinter as tk
import webbrowser

import app_lang
import help_window
import ui_style

L = app_lang.L
AB_SITE = "https://jewishdna.net/index.html"
MB_SITE = "https://jewishdna.net/Mtdna.html"
KL_SITE = "https://sgbmzm.github.io/leveitavotam/"


def ab_available(y):
    """יש רשימת קבוצות אבותינו (ab_groups_snp.csv) - לפי הקובץ"""
    path = getattr(y, "ab_groups_snp_path", None) if y else None
    return bool(path and os.path.exists(path))


def mb_available():
    """יש רשימת קבוצות אמותינו (mb_groups.csv) - לפי הקובץ"""
    try:
        import mtda_core
        path = mtda_core.mb_groups_path()
        return bool(path and os.path.exists(path))
    except Exception:
        return False


def search_section(query, y):
    """החלק "שושלות יהודיות" בתשובה של "חיפוש בעץ" (Y): (שורות, קישורים). ריק כשאין מה להציג"""
    if not y or not hasattr(y, "search_groups"):
        return [], []
    lines, links = y.search_groups(query, ab_available(y))
    if not lines:
        return [], []
    return ["", "── " + L("Jewish lineages", "שושלות יהודיות") + " ──"] + lines, links


class JewishTab:
    def __init__(self, parent, parts, he):
        self.parts, self.he = parts, he
        self.anchor, self.justify = ("e", "right") if he else ("w", "left")
        self.box = tk.Frame(parent, padx=18, pady=12)
        self.box.pack(fill="both", expand=True)
        self.refresh()

    # ---------- בניית החלקים ----------
    def _label(self, parent, text, **kw):
        kw.setdefault("wraplength", 820)
        tk.Label(parent, text=text, justify=self.justify, anchor=self.anchor, **kw).pack(fill="x", anchor=self.anchor)

    def _buttons(self, parent, buttons):
        row = tk.Frame(parent)
        row.pack(fill="x", pady=(6, 0))
        for text, command in buttons:
            tk.Button(row, text=text, command=command).pack(side="right" if self.he else "left", padx=4)

    def _section(self, title):
        frame = tk.LabelFrame(self.box, text="  " + title + "  ", font=ui_style.BODY_BOLD, fg=ui_style.BLUE, padx=12, pady=8,
                              labelanchor="ne" if self.he else "nw")
        frame.pack(fill="x", pady=(10, 0))
        return frame

    def _state_line(self, parent, state, headline):
        icon, color = help_window.GROUP_STATES.get(state, help_window.GROUP_STATES["none"])
        self._label(parent, f"{icon} {headline}", fg=color, font=(ui_style.FONT, 12, "bold"))

    def refresh(self):
        for w in self.box.winfo_children():
            w.destroy()
        y, mt = self.parts.get("y"), self.parts.get("mt")
        self._label(self.box, L("Information on relevant Jewish lineages", "מידע על שושלות יהודיות רלוונטיות"),
                    font=ui_style.TITLE, fg=ui_style.BLUE)
        y_name = (y.last_home or {}).get("name") if (y and y.user_loaded) else None
        mt_info = mt["group_info"]() if mt else None
        if not y_name and not mt_info:
            self._label(self.box, L("After you open a DNA file, information on Jewish lineages related to your branches appears "
                                    "here: the Avotaynu groups (paternal line), the maternal groups, and Kohen and Levite branches.",
                                    "אחרי שתפתח קובץ דנ״א, יופיע כאן מידע על שושלות יהודיות שקשורות לענפים שלך: קבוצות אבותינו "
                                    "(הקו האבהי), קבוצות אמותינו (הקו האימהי), וענפי כוהנים ולוויים."), fg=ui_style.MUTED)
        self._paternal(y, y_name)
        self._maternal(mt, mt_info)
        self._kohanim(y, y_name)
        self._label(self.box, L("Genetic information on the direct lines only. It does not determine lineage or status.",
                                "מידע גנטי על הקווים הישירים בלבד. הוא אינו קובע יחוס או מעמד."),
                    fg=ui_style.MUTED, font=ui_style.SMALL, pady=12)

    def _paternal(self, y, y_name):
        f = self._section(L("Paternal line · the Avotaynu groups (JewishDNA)", "הקו האבהי · קבוצות אבותינו (JewishDNA)"))
        if not ab_available(y):
            self._label(f, L("The paternal Jewish groups can be checked on the JewishDNA site.",
                             "את קבוצות הקו האבהי אפשר לבדוק באתר JewishDNA."))
            if y_name:
                self._label(f, L(f"Your branch, to look for on the site: {y_name}", f"הענף שלך, לחיפוש באתר: {y_name}"),
                            fg=ui_style.MUTED)
            self._buttons(f, [(L("The paternal groups on JewishDNA", "קבוצות הקו האבהי באתר JewishDNA"),
                               lambda: webbrowser.open_new(AB_SITE))])
            return
        info = y.group_info() if y_name else None
        if not info:
            self._label(f, L("No result yet on the paternal line.", "עוד אין תוצאה בקו האבהי."), fg=ui_style.MUTED)
            return
        state, headline, meaning, technical, link = info
        self._state_line(f, state, headline)
        if meaning:
            self._label(f, meaning)
        buttons = []
        if link:
            buttons.append((L("Open the group on JewishDNA", "פתח את הקבוצה באתר JewishDNA"), link))
        buttons.append((L("More details (experts)", "פרטים נוספים (למומחים)"), y.show_avotaynu))
        self._buttons(f, buttons)

    def _maternal(self, mt, info):
        f = self._section(L("Maternal line · the maternal groups (JewishDNA)", "הקו האימהי · קבוצות אמותינו (JewishDNA)"))
        if not mb_available():
            self._label(f, L("The maternal Jewish groups can be checked on the JewishDNA site.",
                             "את קבוצות הקו האימהי אפשר לבדוק באתר JewishDNA."))
            name = mt["home"]().get("name") if mt else None
            if name:
                self._label(f, L(f"Your branch, to look for on the site: {name}", f"הענף שלך, לחיפוש באתר: {name}"),
                            fg=ui_style.MUTED)
            self._buttons(f, [(L("The maternal groups on JewishDNA", "קבוצות הקו האימהי באתר JewishDNA"),
                               lambda: webbrowser.open_new(MB_SITE))])
            return
        if not info:
            self._label(f, L("No result yet on the maternal line.", "עוד אין תוצאה בקו האימהי."), fg=ui_style.MUTED)
            return
        state, headline, meaning, technical = info
        self._state_line(f, state, headline)
        if meaning:
            self._label(f, meaning)
        self._buttons(f, [(L("Open the maternal groups on JewishDNA", "פתח את קבוצות אמותינו באתר JewishDNA"),
                           lambda: webbrowser.open_new(MB_SITE)),
                          (L("More details (experts)", "פרטים נוספים (למומחים)"), mt["groups"])])

    def _kohanim(self, y, y_name):
        f = self._section(L("Kohen and Levite branches (Leveitavotam)", "ענפי כוהנים ולוויים (לבית אבותם)"))
        info = y.kohen_info() if (y and y_name) else None
        if not y_name:
            self._label(f, L("No result yet on the paternal line.", "עוד אין תוצאה בקו האבהי."), fg=ui_style.MUTED)
        elif not info:
            self._label(f, L("Your branch is not in one of the Kohen and Levite branches listed on Leveitavotam.",
                             "הענף שלך לא נמצא באחד מענפי הכוהנים והלוויים שמופיעים באתר 'לבית אבותם'."))
        else:
            state, headline, ids, details = info
            self._state_line(f, state, headline)
            if ids:
                self._label(f, ids)
            if details:
                self._label(f, details, fg=ui_style.MUTED, font=ui_style.SMALL)
        self._buttons(f, [(L("Open Leveitavotam", "פתח את 'לבית אבותם'"), lambda: webbrowser.open_new(KL_SITE))])
