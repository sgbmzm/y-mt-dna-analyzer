#!/usr/bin/env bash
# מוריד את קבצי הנתונים הגדולים מה-Release בשם required_large_files אל required_files/
# (העצים של YFull ו-Msnps_hg38). משמש את כל תהליכי הבנייה. דורש GH_TOKEN (המאגר פרטי).
set -e
mkdir -p required_files
gh release download required_large_files -R "$GITHUB_REPOSITORY" -D required_files --clobber \
  -p Msnps_hg38.vcf.gz \
  -p yda_yfull_tree.json -p yda_yfull_tree_version.txt \
  -p mtda_mtree.json -p mtda_mtree_version.txt
# טבלת הגישור של Open Y - לא חובה: אם היא עדיין לא ב-Release, נוצר קובץ ריק כדי שהבנייה לא תיפול
# (התוכנה מתעלמת מקובץ שאינו תקין, והחיפוש עובד בדיוק כמו קודם)
gh release download required_large_files -R "$GITHUB_REPOSITORY" -D required_files --clobber \
  -p openy_bridge.tsv.gz || echo "no Open Y bridge table in the release yet"
[ -f required_files/openy_bridge.tsv.gz ] || : > required_files/openy_bridge.tsv.gz

ls -la required_files
