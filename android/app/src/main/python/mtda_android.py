# גשר בין האפליקציה לאנדרואיד (Kotlin) לבין mtda_core.py. מחזיר את כל התוצאות כ-JSON
import json
import os
import re
import traceback

_cache = {}


def _base(files_dir):
    import mtda_core as m
    if _cache.get("dir") != files_dir:
        m.mtda_dir_path = files_dir  # mb_groups.csv - רק כשהמשתמש שם אותו שם (לא מופץ עם התוכנה)
        rcrs, mtree = m.load_base_data(files_dir)
        _cache.update(dir=files_dir, rcrs=rcrs, mtree=mtree, pop=m.load_population_summary(files_dir, mtree))
    return m, _cache["rcrs"], _cache["mtree"], _cache["pop"]


def analyze(files_dir, lang, paths_json, mutations, coverage):
    """
    paths_json: רשימת קבצים (JSON). mutations: טקסט של מוטציות או רצף מודבק (אם אין קבצים).
    coverage: listed / full / טווחים - לרשימת מוטציות
    """
    try:
        os.environ.setdefault("HOME", files_dir)
        m, rcrs, mtree, pop = _base(files_dir)
        m.LANG = lang
        paths = json.loads(paths_json or "[]")
        if paths:
            sample = m.load_sample(paths if len(paths) > 1 else paths[0], rcrs, mtree=mtree,
                                   vcf_coverage=coverage or "full")
        elif m.looks_like_sequence(mutations):
            seq = re.sub(r"[\s-]+", "", mutations).upper()
            sample = m.process_sanger([("pasted sequence", seq, [40] * len(seq))], rcrs, "pasted", source="pasted sequence")
        else:
            sample = m.parse_mutation_list(mutations, rcrs, coverage=coverage or "listed")
        results = m.score_tree(mtree, sample, top_n=15)
        _cache.update(sample=sample, results=results)
        out = {"ok": True, "tree": mtree.version, "sample": sample.name,
               "quality": list(m.sample_quality(sample) or [])}  # איכות הנתונים (רמה, טקסט) - ל"התוצאות שלי"
        if results:  # הקבוצה היהודית בקו האימהי - כמו הלשונית "שושלות יהודיות" במחשב
            if m.mb_groups_path():
                state, headline, meaning, technical = m.mb_groups_window(mtree, sample, results)
                out["group"] = {"available": True, "state": state, "headline": headline, "meaning": meaning,
                                "technical": technical, "too_partial": headline in m.MB_TOO_PARTIAL}
            else:
                out["group"] = {"available": False}
        if results:
            best = results[0]
            safe = results.safe or {"idx": best["idx"], "name": best["name"]}
            out["safe"] = safe["name"]
            if m.deeper_shown(results):
                lvl = results.safe.get("level")
                out["maybe"] = m.T(f"{'very likely' if lvl == 'very likely' else 'possibly'} {best['name']}",
                                   f"{'סביר מאוד' if lvl == 'very likely' else 'אולי'} {best['name']}") + \
                    f" ({m.percent_text(results.safe.get('p_best', 0))})"
            note = m.broad_note(mtree, sample, results)
            if note:
                out["maybe"] = note
            ex = mtree.extra[safe["idx"]] if safe.get("idx") is not None and safe["idx"] < len(mtree.extra) else {}
            out["formed"], out["tmrca"] = str(ex.get("formed") or ""), str(ex.get("tmrca") or "")  # שורת הגיל
            out["yfull"] = m.yfull_mtree_link(safe["name"])
            out["ftdna"] = m.ftdna_branch(mtree, safe["idx"])[1] or ""
        out["summary"] = m.plain_summary_segments(mtree, sample, results)
        out["population"] = m.population_segments(mtree, sample, results, pop) if pop else \
            [[m.T("The population summary is not available. ", "סיכום האוכלוסיות לא זמין. ") + m.POPULATION_LOAD_ERROR, ""]]
        out["own"] = m.private_segments(sample, files_dir)
        out["details"] = m.full_report(mtree, sample, results)
        out["mutations"] = m.mutations_text(sample)  # "המוטציות בדגימה" - כמו במחשב
        out["candidates"] = [[r["name"], f"{r['score']:.4f}", f"{r['found']}/{r['expected']}"] for r in results]
        return json.dumps(out, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"ok": False, "error": f"{e}\n\n{traceback.format_exc()}"}, ensure_ascii=False)


def search(files_dir, lang, query):
    """חיפוש בעץ לקו האימהי - כמו במחשב: (טקסט, קישורים, שושלות יהודיות)"""
    try:
        m, rcrs, mtree, pop = _base(files_dir)
        m.LANG = lang
        results = _cache.get("results")
        result_idx = (results.safe or results[0])["idx"] if results else None
        text, links, jewish = m.mt_search_lookup(mtree, _cache.get("sample"), query, result_idx,
                                                 with_groups=bool(m.mb_groups_path()))
        if jewish:
            text += "\n\n" + "\n".join(["── " + m.T("Jewish lineages", "שושלות יהודיות") + " ──"] + jewish)
        return json.dumps({"ok": True, "text": text, "links": links}, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"ok": False, "error": f"{e}\n\n{traceback.format_exc()}"}, ensure_ascii=False)


def export(kind, lang):
    """
    שמירה מתפריט "קובץ", כמו במחשב. kind: report (הדוח המלא, TXT), fasta (הרצף), hsd (ל-Haplogrep).
    מחזיר שם קובץ מוצע וטקסט
    """
    try:
        import mtda_core as m
        m.LANG = lang
        sample, results = _cache.get("sample"), _cache.get("results")
        if sample is None:
            return json.dumps({"ok": False, "error": m.T("There is no mtDNA result to save yet.", "עוד אין תוצאת mtDNA לשמור.")},
                              ensure_ascii=False)
        mtree = _cache["mtree"]
        if kind == "report":
            from app_version import report_header
            text = report_header(lang == "he", "mtDNA", mtree.version, m.sample_quality(sample), sample.name) + \
                m.full_report(mtree, sample, results) + "\n"
            name = f"{sample.name}_mtDNA.txt"
        elif kind == "fasta":
            text, name = sample.consensus_fasta(), f"{sample.name}_mtDNA.fasta"
        else:
            text, name = m.hsd_line(sample, results[0]["name"] if results else "?"), f"{sample.name}_mtDNA.hsd"
        return json.dumps({"ok": True, "name": name, "text": text}, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"ok": False, "error": f"{e}\n\n{traceback.format_exc()}"}, ensure_ascii=False)


def clear():
    """קלט חדש: שוכחים את הדגימה הקודמת"""
    _cache.pop("sample", None)
    _cache.pop("results", None)
    return "ok"


def info(lang):
    import mtda_core as m
    m.LANG = lang
    head = m.T("mt-dna-analyzer for Android - finds the mtDNA haplogroup on the YFull MTree.\n"
               "The tree: YFull MTree (https://github.com/YFullTeam/MTree), licence CC BY 4.0.\n"
               "Jewish maternal groups: jewishdna.net. Population data: a private independent collection (counts only).\n"
               "Everything is calculated on the phone - no data is sent anywhere.\n\n",
               "mt-dna-analyzer לאנדרואיד - מציאת ההפלוגרופ המיטוכונדריאלי בעץ MTree של YFull.\n"
               "העץ: YFull MTree (https://github.com/YFullTeam/MTree), ברישיון CC BY 4.0.\n"
               "קבוצות אמותינו: jewishdna.net. נתוני אוכלוסיות: אוסף פרטי עצמאי (ספירות בלבד).\n"
               "הכל מחושב בטלפון - שום מידע לא נשלח לשום מקום.\n\n")
    return head + m.INFORMATION
