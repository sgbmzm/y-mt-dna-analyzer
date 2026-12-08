# גרסת התוכנה - המקום היחיד שבו היא כתובה. כל השאר (החלונות, הדוחות, המתקין, האנדרואיד) קוראים מכאן.
#
# SemVer: גדול.בינוני.תיקון
#   גדול   - שינוי בשיטת החישוב: תוצאות קודמות עלולות להשתנות באופן רחב
#   בינוני - תכונה חדשה, או תיקון שעשוי לשנות תוצאות במקרים מסוימים (ב-CHANGELOG.md כתוב באילו)
#   תיקון  - שינוי שלא משנה שום תוצאה (טקסט, תצוגה, בעיה טכנית)
# גרסאות העצים של YFull הן נפרדות, ומוצגות לצד גרסת התוכנה.
APP_NAME = "y-mt-dna-analyzer"
APP_VERSION = "1.2.2"


def report_header(he, part, tree_version, quality=None, source=""):
    """כותרת אחידה לכל דוח שנשמר (במחשב ובאנדרואיד): התוכנה וגרסתה, התאריך, הקובץ, גרסת העץ ואיכות הנתונים"""
    import datetime
    tree_version = str(tree_version or "").replace("( !!!)", "").strip() or "?"
    lines = [f"{APP_NAME} {APP_VERSION}  -  {part}",
             ("תאריך: " if he else "Date: ") + datetime.date.today().isoformat()]
    if source:
        lines.append(("קובץ: " if he else "File: ") + str(source))
    lines.append(("התוצאה לפי העץ של YFull שפורסם עד עכשיו, גרסה: " if he else
                  "Result according to the YFull tree published so far, version: ") + tree_version)
    if quality:
        lines.append(quality[1])
    lines.append("https://github.com/sgbmzm/y-mt-dna-analyzer")
    return "\n".join(lines) + "\n" + "=" * 60 + "\n\n"
