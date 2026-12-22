# גשר בין האפליקציה לאנדרואיד (Kotlin) לבין yda_core.py. כל הפונקציות מחזירות JSON
# המצב (העץ, הרפרנס הטעון, קובץ הדנ"א והתוצאות) נשמר כאן בין קריאה לקריאה
import json
import os
import traceback

_s = {}               # מצב: m, dir, paths, tree, ab, ref_key, reference, user, clades, idx ...
_progress = [""]      # טקסט ההתקדמות, האפליקציה קוראת אותו כל שנייה בזמן חישוב ארוך
_samtools = [None]    # samtools של האפליקציה (libymt_samtools.so) - רק לשורה "כנראה גם ענף צעיר יותר" (BAM בכיסוי נמוך)


def set_samtools(path):
    _samtools[0] = path if path and os.path.exists(path) else None
    return "ok"


def progress():
    return _progress[0]


def _set_progress(text):
    _progress[0] = text


def _he(lang, en, he):
    return he if lang == "he" else en


def _init(files_dir):
    """טוען פעם אחת את yda_core, עץ YFull וקבוצות אבותינו"""
    if _s.get("dir") == files_dir:
        return _s["m"]
    os.environ.setdefault("HOME", files_dir)
    import yda_core as m
    paths = m.required_file_paths(lambda name: os.path.join(files_dir, name))
    _set_progress("YFull tree ...")
    tree = m.load_yfull_tree(paths)
    _set_progress("Avotaynu groups ...")
    ab = m.load_ab_data(paths["ab_groups_snp_path"], tree)  # רק כשיש את הקובץ (לא מופץ עם התוכנה)
    m.yda_dir_path = files_dir  # ענפי כוהנים ולוויים (kohanim_leviim.csv) נמצאים שם
    kl = m.load_kl(tree)
    _s.clear()
    _s.update(m=m, dir=files_dir, paths=paths, tree=tree, ab=ab, kl=kl, ref_key=None, reference=None, user=None)
    return m


def _reference(m, ref_path, lift):
    """רפרנס אחד בלבד בזיכרון. בפעם הראשונה בונים אינדקס (לוקח זמן), אחר כך הוא נטען מהר"""
    key = (ref_path, lift)
    if _s.get("ref_key") != key:
        _s["reference"] = None  # לשחרר את הקודם לפני טעינת החדש
        name = os.path.basename(ref_path) + (" (hg38 -> hg19)" if lift else "")
        _set_progress(f"Loading reference {name} ...")
        _s["reference"] = m.load_reference_data(
            ref_path, lift, progress=lambda n: _set_progress(f"Indexing reference {name}: {n:,} rows (only the first time)"))
        _s["ref_key"] = key
    return _s["reference"]


def _result(lang, idx):
    """
    התוצאה כמו במחשב (tab_y.run_calculate_clade): הכותרת של הקבוצה היהודית מ-clade_result (ענף ישן / תתי-ענפים,
    בלי "מעל / מתחת"), אזהרה אדומה רק כשיש סתירה ממשית, כוכבית לפרגרופ, ובדירוג השני עם השליליים -
    כשהוא לא מסכים עם הענף הראשון מוצג הענף המשותף, עם שתי האפשרויות. "text" הוא החלון "כל הפרטים" של המחשב
    """
    m = _s["m"]
    m.LANG = lang  # טקסט התוצאה מהליבה בשפה של האפליקציה
    clades = _s["clades"]
    tree = _s["tree"]
    user = _s.get("user") if _s.get("run_for_user") else None
    positives, negatives = _s.get("evidence") if user else (None, None)
    conflict = None
    if positives is not None and idx == 0:
        conflict = m.negatives_check(clades, positives, negatives, tree)
    alternatives = []
    if conflict:
        r = m.clade_result([m.CladeLike(conflict["split"], tree)], 0, _s["ab"], tree, _s["ref_type"], True,
                           positives=positives, negatives=negatives)
        r["warning"] = m.conflict_text(conflict, _s["ab"], tree)
        r["warning_level"] = "red"
        r["has_tie"] = False
        for nm in (conflict["best"][0], conflict["clean"][0]):
            if nm != conflict["split"]:
                alternatives.append({"name": nm, "yfull": f"https://www.yfull.com/tree/{nm}/",
                                     "ftdna": f"https://discover.familytreedna.com/y-dna/{nm}/tree/",
                                     "ab": m.ab_verdict(nm, _s["ab"], tree)[1] or ""})
    else:
        r = m.clade_result(clades, idx, _s["ab"], tree, _s["ref_type"], bool(user), positives=positives, negatives=negatives)
    _s["idx"] = idx
    _s["mine"] = r["name"]  # הענף של המשתמש - ל"חיפוש בעץ" ("זה הענף שבקו שלך")
    text = r.get("full_details") or r["text"]
    if conflict:
        text = r["warning"] + "\n\n" + text
    if r["has_tie"]:
        text += m.more_result_warning()
    deeper = ""
    if idx == 0 and user is not None and user.is_bam and _samtools[0]:
        try:  # כיסוי נמוך: "כנראה גם ענף צעיר יותר" לפי סבירות - כמו במחשב (שורה נוספת; התוצאה הראשית לא משתנה)
            _set_progress(_he(lang, "Checking younger branches ...", "בודק ענפים צעירים יותר ..."))
            found = m.likely_deeper(user.file_path, user.file_info.get("y_name"), r["name"], tree, _s.get("reference"),
                                    executable=_samtools[0])
            if found:
                deeper = _he(lang, f"Probably also a younger branch: {found[0]} (likelihood about {found[1]:.0%})",
                             f"כנראה גם ענף צעיר יותר: {found[0]} (סבירות כ־{found[1]:.0%})")
        except Exception as e:
            print("likely deeper:", e)
    return {"ok": True, "clade": r["name"] + ("*" if r.get("paragroup") else ""), "category": r.get("ab_category") or "",
            "formed": str(r.get("formed") or ""), "tmrca": str(r.get("tmrca") or ""), "deeper": deeper,
            # "ענפים מועמדים (למומחים)" - כמו הלשונית הפנימית במחשב: כל הענפים שחזרו מ-yclade
            "candidates_text": m.clades_report_text(
                (user.display_name or os.path.basename(user.file_path)) if user is not None else "",
                ((_s.get("ref_key") or ("",))[0] or "") if user is not None else "",
                _s.get("snp_string", ""), clades, getattr(tree, "version", "")),
            "headline": r.get("headline") or r.get("verdict", ""),
            "warning": r.get("warning", ""), "warning_level": r.get("warning_level", ""),
            "evidence": r.get("evidence", ""), "brief": r.get("details", ""),
            "alternatives": alternatives,
            "text": text, "has_tie": r["has_tie"], "index": idx + 1, "count": len(clades),
            "yfull": r["yfull_link"] or "", "ftdna": r["ftdna_link"] or "", "ab": r["ab_link"] or "",
            "file": user.summary_text() if user else "",
            "quality": list(user._compute_quality() or []) if user else [],  # איכות הנתונים - ל"התוצאות שלי" (בשפה הנוכחית, לא מהזיכרון)
            "group": _group(r), "kohen": _kohen(lang, r["name"], user)}


def _group(r):
    """הקבוצה היהודית בקו האבהי - כמו הלשונית "שושלות יהודיות" במחשב. בלי רשימת הקבוצות: רק קישור לאתר"""
    if not _s.get("ab"):
        return {"available": False}
    state, headline, meaning, technical = r["group_window"]
    return {"available": True, "state": state, "headline": headline, "meaning": meaning, "technical": technical,
            "link": r.get("ab_link") or ""}


def _kohen(lang, name, user):
    """ענפי כוהנים ולוויים (לבית אבותם) - כמו tab_y.kohen_info במחשב"""
    m = _s["m"]
    found = m.kl_match(name, _s.get("kl") or [], _s["tree"], user)
    if not found:
        return {"state": "none"}
    state = found[0][0]
    rows = [r for s, r in found if s == state]
    headline = {"in": _he(lang, "Your branch is inside a Kohen / Levite branch:", "הענף שלך נמצא בתוך ענף של כוהנים / לוויים:"),
                "maybe": _he(lang, "Your branch may belong to a Kohen / Levite branch:", "ייתכן שהענף שלך שייך לענף של כוהנים / לוויים:"),
                "above": _he(lang, "Below your branch there is a Kohen / Levite branch - your file does not reach deep enough to tell:",
                             "מתחת לענף שלך יש ענף של כוהנים / לוויים – הקובץ לא מגיע מספיק עמוק כדי לדעת:")}[state]
    details = "\n".join((r.get("where") or "") + (f"  ·  TMRCA ~{r['tmrca']}" if r.get("tmrca") else "") for r in rows)
    return {"state": {"in": "in", "maybe": "maybe", "above": "unknown"}[state], "headline": headline,
            "ids": "\n".join(m.kl_name(r) for r in rows), "details": details}


def _run_clades(lang, snp_string, run_for_user):
    m = _s["m"]
    m.LANG = lang  # טקסט התוצאה מהליבה בשפה של האפליקציה
    _set_progress("YFull tree: finding the branch ...")
    clades = m.yda_find_clade(snp_string, _s["tree"])
    if run_for_user:
        clades = m.order_ties_by_contradictions(clades, _s["evidence"][1], _s["tree"])
    if not clades:
        return {"ok": True, "clade": "", "headline": "", "category": "",
                "text": _he(lang, "None of these variants is on the YFull tree, so a branch cannot be found.",
                            "אף אחד מהווריאנטים האלה לא נמצא בעץ YFull, ולכן אי אפשר למצוא ענף."), "count": 0}
    _s["clades"] = clades
    _s["run_for_user"] = run_for_user
    _s["snp_string"] = snp_string
    return _result(lang, 0)


def analyze_file(files_dir, lang, path, ref_choice, sample):
    """
    מנתח קובץ דנ"א. ref_choice: "" / hg19 / hg38 (כשהרפרנס לא זוהה). sample: "" או שם דגימה ב-VCF.
    מחזיר need_ref או need_sample כשצריך לשאול את המשתמש, אחרת את התוצאה
    """
    try:
        m = _init(files_dir)
        m.LANG = lang
        _set_progress("Reading the file ...")
        try:
            is_bam, info = m.detect_user_dna_file(path)
        except m.BamFileError as e:
            return json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False)
        ref = info.get("ref") or ref_choice
        if not ref:
            return json.dumps({"ok": True, "need_ref": True})
        if not is_bam and m.is_vcf_dna_file(path) and not sample:
            _, names = m.vcf_sample_names(path)
            if len(names) > 1:
                return json.dumps({"ok": True, "need_sample": names}, ensure_ascii=False)
        ref_path, lift = m.choose_reference(ref, is_bam, _s["paths"])
        reference = _reference(m, ref_path, lift)
        _set_progress("Reading the file ...")
        user = m.read_user_dna_file(path, info, is_bam, ref, reference,
                                    choose_sample=lambda names: sample if sample in names else names[0],
                                    progress=lambda n: _set_progress(f"Reading BAM: {n:,} Y-reads ..."))
        _s["user"] = user
        _s["ref_type"] = reference.info["ref"]
        if user.looks_female():  # BAM / CRAM של אישה: לא מציגים ענף מזויף
            return json.dumps({"ok": True, "female": True, "clade": "", "headline": "", "category": "", "count": 0,
                               "file": user.summary_text(),
                               "text": _he(lang, "There is no Y chromosome in this file - it is probably a woman's file.\n"
                                                 "(The few reads on Y are from regions that resemble X, so the paternal branch cannot be found.)",
                                           "אין בקובץ הזה כרומוזום Y – כנראה שזה קובץ של אישה.\n"
                                           "(הקריאות המעטות על Y הן מאזורים שדומים ל־X, ולכן אי אפשר לקבוע ענף אבהי.)")},
                              ensure_ascii=False)
        _s["evidence"] = (m.canonical_snps(user.positive_snps, _s["tree"]), m.canonical_snps(user.negative_snps, _s["tree"]))
        if len(user.positive_snps) < m.MIN_POSITIVE_SNPS_FOR_CLADE:
            return json.dumps({"ok": True, "clade": "", "headline": "", "category": "", "count": 0, "file": user.summary_text(),
                               "text": _he(lang, "Too few positive Y variants: a woman's file, or a wrong reference.",
                                           "מעט מדי ווריאנטים חיוביים בכרומוזום Y: קובץ של אישה, או רפרנס לא נכון.")},
                              ensure_ascii=False)
        return json.dumps(_run_clades(lang, user.positive_snp_string, True), ensure_ascii=False)
    except Exception as e:
        return json.dumps({"ok": False, "error": f"{e}\n\n{traceback.format_exc()}"}, ensure_ascii=False)
    finally:
        _set_progress("")


def analyze_snps(files_dir, lang, snp_string):
    """ענף לפי רשימת ווריאנטים חיוביים שהמשתמש הקליד, לדוגמא: M172+, L24+"""
    try:
        m = _init(files_dir)
        m.LANG = lang
        _s["ref_type"] = "-"
        return json.dumps(_run_clades(lang, m.typed_snp_string(snp_string), False), ensure_ascii=False)
    except Exception as e:
        return json.dumps({"ok": False, "error": f"{e}\n\n{traceback.format_exc()}"}, ensure_ascii=False)
    finally:
        _set_progress("")


def current_result(lang):
    """התוצאה הנוכחית שוב (לדוגמא אחרי החלפת שפה)"""
    try:
        if not _s.get("clades"):
            return json.dumps({"ok": False, "error": "no result"})
        return json.dumps(_result(lang, _s["idx"]), ensure_ascii=False)
    except Exception as e:
        return json.dumps({"ok": False, "error": f"{e}\n\n{traceback.format_exc()}"}, ensure_ascii=False)


def candidates():
    """הענפים המועמדים (כל מה שחזר מ-yclade), לפי הציון: [[שם, ציון]] - במקום "התוצאה הבאה" """
    return json.dumps([[c.name, f"{c.score:g}" if isinstance(c.score, float) else str(c.score)]
                       for c in (_s.get("clades") or [])], ensure_ascii=False)


def result_at(lang, idx):
    """התוצאה של ענף מועמד אחד מהרשימה"""
    try:
        if not _s.get("clades"):
            return json.dumps({"ok": False, "error": "no result"})
        return json.dumps(_result(lang, int(idx) % len(_s["clades"])), ensure_ascii=False)
    except Exception as e:
        return json.dumps({"ok": False, "error": f"{e}\n\n{traceback.format_exc()}"}, ensure_ascii=False)


def _search_reference(m):
    """הרפרנס המלא (hg38) לחיפוש בעץ, וההמרה hg38 -> hg19. אם הקובץ הפתוח כבר טען אותו - משתמשים בו"""
    if "search_ref" not in _s:
        path = _s["paths"].get("snps_hg38_path")
        if _s.get("ref_key") == (path, False) and _s.get("reference") is not None:
            _s["search_ref"] = _s["reference"]
        else:
            _set_progress("Preparing the search (only the first time) ...")
            _s["search_ref"] = m.load_reference_data(path, False, progress=lambda n: _set_progress(
                f"Preparing the search (only the first time): {n:,} rows ..."))
        _s["lift"] = m.get_hg38_to_hg19_y_liftover()
    return _s["search_ref"]


def _hg19_to_hg38(pos):
    """המרה הפוכה: רק למיקומים שיש ברפרנס (נבנית פעם אחת)"""
    if "back" not in _s:
        back = {}
        for p38 in _s["search_ref"].positions.keys():
            hit = _s["lift"].convert(p38)
            if hit:
                back[hit[0]] = p38
        _s["back"] = back
    return _s["back"].get(pos)


def file_build():
    """הרפרנס של הקובץ הפתוח (hg19 / hg38), או "" - ברירת המחדל למיקום שמוקלד בחיפוש"""
    user = _s.get("user")
    return str((user.ref_type or (user.file_info or {}).get("ref")) or "") if user is not None else ""


def search(files_dir, lang, query, build):
    """
    "חיפוש בעץ" לקו האבהי - אותו קוד כמו במחשב (yda_core.y_search_lookup): לאיזה ענף שייכת מוטציה / מיקום / ענף,
    שושלות יהודיות, ומה בקובץ הפתוח. כמה ענפים מופרדים בפסיק: האב המשותף. מחזיר טקסט וקישורים
    """
    try:
        m = _init(files_dir)
        m.LANG = lang
        tree = _s["tree"]
        if "," in query:
            return json.dumps({"ok": True, "text": m.y_mrca_text(tree, query), "links": []}, ensure_ascii=False)
        ref = _search_reference(m) if query.strip() else None
        user = _s.get("user") if _s.get("run_for_user") else None
        text, links, state = m.y_search_lookup(
            tree, query, build or "hg38", ref=ref, lift=_s.get("lift"), hg19_to_hg38=_hg19_to_hg38,
            user=user, user_ref=_s.get("reference") if user is not None else None,
            mine=_s.get("mine", "") if user is not None else "",
            bridge=m.load_openy_bridge(_s["paths"].get("openy_bridge_path")))
        extra, extra_links = m.y_search_groups(tree, state, _s.get("ab"), bool(_s.get("ab")), _s.get("kl") or [])
        if extra:  # "שושלות יהודיות": מסגרת נפרדת בתחתית התשובה, כמו במחשב
            text += "\n\n" + "\n".join(["── " + _he(lang, "Jewish lineages", "שושלות יהודיות") + " ──"] + extra)
            links = list(links) + list(extra_links)
        seen, unique = set(), []
        for label, url in links:  # אותו קישור פעם אחת בלבד
            if url not in seen:
                seen.add(url)
                unique.append([label, url])
        return json.dumps({"ok": True, "text": text, "links": unique}, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"ok": False, "error": f"{e}\n\n{traceback.format_exc()}"}, ensure_ascii=False)
    finally:
        _set_progress("")


def report(lang):
    """"שמור את ענפי Y-DNA לקובץ TXT" - אותו דוח כמו במחשב (כל הענפים שחזרו מ-yclade). מחזיר שם קובץ מוצע וטקסט"""
    try:
        m = _s.get("m")
        if m is None or not _s.get("clades"):
            return json.dumps({"ok": False, "error": _he(lang, "There is no result to save yet.", "עוד אין תוצאה לשמור.")},
                              ensure_ascii=False)
        m.LANG = lang
        from app_version import report_header
        user = _s.get("user") if _s.get("run_for_user") else None
        source = (user.display_name or os.path.basename(user.file_path)) if user is not None else ""
        version = getattr(_s["tree"], "version", "")
        quality = user._compute_quality() if user is not None else None
        ref_file = (_s.get("ref_key") or ("",))[0] if user is not None else ""
        text = report_header(lang == "he", "Y-DNA", version, quality, source) + \
            m.clades_report_text(source, ref_file or "", _s.get("snp_string", ""), _s["clades"], version)
        name = f"{source or _s['clades'][0].name}_yclade_results.txt"
        return json.dumps({"ok": True, "name": name, "text": text}, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"ok": False, "error": f"{e}\n\n{traceback.format_exc()}"}, ensure_ascii=False)


def help_sections(lang, groups_present):
    """פרקי העזרה - אותו טקסט כמו במחשב (help_content.py), בלי "המחשב שלך". [[כותרת, טקסט]]"""
    import help_content
    out = []
    for title, body in help_content.sections(lang == "he", bool(groups_present)):
        body = body.replace("במחשב שלך", "בטלפון שלך").replace("on your computer", "on your phone")
        out.append([title, body])
    return json.dumps(out, ensure_ascii=False)


def clear_file():
    """שחרור קובץ הדנ"א (והתוצאות שלו)"""
    _s["user"] = None
    _s["clades"] = None
    return "ok"


def info(lang):
    import yda_core as m
    head = _he(lang,
               "Y-DNA Analyzer for Android - finds the Y-DNA branch on the YFull tree, and the Jewish groups (Avotaynu) of jewishdna.net.\n"
               "Everything is calculated on the phone - no data is sent anywhere.\n"
               "The first analysis of each reference takes longer (an index is built once and saved).\n\n",
               "Y-DNA Analyzer לאנדרואיד - מציאת הענף בעץ YFull של כרומוזום Y, וקבוצות \"אבותינו\" של jewishdna.net.\n"
               "הכל מחושב בטלפון - שום מידע לא נשלח לשום מקום.\n"
               "הניתוח הראשון בכל רפרנס לוקח יותר זמן (נבנה אינדקס פעם אחת ונשמר).\n\n")
    return head + m.INFORMATION
