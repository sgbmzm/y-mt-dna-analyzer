# גשר בין האפליקציה לאנדרואיד (Kotlin) לבין mtda_core.py. מחזיר את כל התוצאות כ-JSON
import json
import os
import re
import traceback

_cache = {}


def _base(files_dir):
    import mtda_core as m
    if _cache.get("dir") != files_dir:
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
        out = {"ok": True, "tree": mtree.version, "sample": sample.name}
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
            out["yfull"] = m.yfull_mtree_link(safe["name"])
            out["ftdna"] = m.ftdna_branch(mtree, safe["idx"])[1] or ""
        out["summary"] = m.plain_summary_segments(mtree, sample, results)
        out["population"] = m.population_segments(mtree, sample, results, pop) if pop else \
            [[m.T("The population summary is not available. ", "סיכום האוכלוסיות לא זמין. ") + m.POPULATION_LOAD_ERROR, ""]]
        out["own"] = m.private_segments(sample, files_dir)
        out["details"] = m.full_report(mtree, sample, results)
        out["candidates"] = [[r["name"], f"{r['score']:.4f}", f"{r['found']}/{r['expected']}"] for r in results]
        return json.dumps(out, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"ok": False, "error": f"{e}\n\n{traceback.format_exc()}"}, ensure_ascii=False)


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
