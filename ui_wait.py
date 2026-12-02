# הרצת חישוב ארוך (פייתון בלבד, בלי Tk) בתהליך צדדי, כשהחלון ממשיך להתעדכן בינתיים.
# כך החלון לא נהיה "לא מגיב" גם במחשב איטי. אסור שהפונקצייה תיגע בחלון (Tk עובד רק בתהליך הראשי).
import threading
import time


def run(root, func, *args, **kwargs):
    """מריץ func(*args, **kwargs) ומחזיר את התוצאה (או מעלה את השגיאה שלה). בינתיים מעדכן את החלון"""
    box = {}

    def work():
        try:
            box["result"] = func(*args, **kwargs)
        except BaseException as e:  # מועבר לתהליך הראשי
            box["error"] = e

    t = threading.Thread(target=work, daemon=True)
    t.start()
    while t.is_alive():
        t.join(0.03)
        try:
            root.update()
        except Exception:
            pass
    if "error" in box:
        raise box["error"]
    return box["result"]
