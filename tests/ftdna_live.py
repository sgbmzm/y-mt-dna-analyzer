# בדיקה חיה (ב-Actions): ההורדה מעץ FTDNA Discover עובדת, והירידה בעץ עובדת עם ענף אמיתי.
import os
import sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")))
import yda_core as c  # noqa: E402

t = c.load_yfull_tree(c.find_required_files())
node, status = c.get_ftdna_tree("J-ZS222")
print("download:", status, node and node.get("name"), node and len(node.get("children") or []), "children")
child = (node.get("children") or [{}])[0] if node else {}
pos = c.canonical_snps(list(child.get("variants") or [])[:3], t)
res = c.ftdna_descend("J-Y3088", pos, set(), t)
print("descend:", res["start"], res["path"])
print(c.ftdna_descend_text(res))
sys.exit(0 if node and res["start"] else 1)
