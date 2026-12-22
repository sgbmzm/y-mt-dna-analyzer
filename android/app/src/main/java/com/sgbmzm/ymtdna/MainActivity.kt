package com.sgbmzm.ymtdna

// y-mt-dna-analyzer לאנדרואיד: אפליקציה אחת לשני הקווים - כרומוזום Y (הקו האבהי) ו-mtDNA (הקו האימהי).
// הממשק ב-Kotlin, וכל החישוב בפייתון (Chaquopy): yda_android.py -> yda_core.py, mtda_android.py -> mtda_core.py
// "פתח קובץ DNA" שולח קובץ אחד לשני החלקים. קבצי mtDNA בלבד (AB1, FASTA) הולכים רק ל-mtDNA.

import android.app.Activity
import android.app.AlertDialog
import android.content.Context
import android.content.Intent
import android.graphics.Color
import android.graphics.Typeface
import android.net.Uri
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.provider.OpenableColumns
import android.text.SpannableStringBuilder
import android.text.Spanned
import android.text.style.ForegroundColorSpan
import android.text.style.RelativeSizeSpan
import android.text.style.StyleSpan
import android.text.style.UnderlineSpan
import android.view.Gravity
import android.view.View
import android.widget.*
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import kotlin.concurrent.thread

class MainActivity : Activity() {

    private val REQ_OPEN_BOTH = 1
    private val REQ_OPEN_Y = 2
    private val REQ_OPEN_MT = 3
    private val REQ_DB = 4
    private val REQ_SAVE_CRAM = 22
    private val REQ_CRAM_REFERENCE = 23
    private val REQ_SAVE_TEXT = 24
    private var pendingSave = ""  // הטקסט של הדוח שנשמר עכשיו (אחרי שהמשתמש בוחר איפה)
    private var pendingCram: Uri? = null
    private var pendingCrai: Uri? = null
    private var cramBam: File? = null
    private var cramName = "extracted_Y_MT.bam"
    private val MT_ONLY = listOf(".ab1", ".abi", ".fasta", ".fa", ".fas", ".seq")

    private val prefs by lazy { getSharedPreferences("ymtda", Context.MODE_PRIVATE) }
    private var lang = "en"
    private val he get() = lang == "he"
    private fun t(en: String, heb: String) = if (he) heb else en
    private val main = Handler(Looper.getMainLooper())
    private val green = Color.rgb(0, 110, 0)

    private lateinit var statusView: TextView
    private lateinit var yPanel: LinearLayout
    private lateinit var mtPanel: LinearLayout
    private lateinit var jewPanel: ScrollView
    private lateinit var homePanel: ScrollView
    private lateinit var updateBar: TextView
    private var newVersion: String? = null
    private lateinit var lineButtons: Map<Int, Button>
    private var line = 3  // 0 = Y-DNA, 1 = mtDNA, 2 = שושלות יהודיות, 3 = התוצאות שלי (הלשונית הראשונה, כמו במחשב)
    private val pathNames = mutableMapOf<String, String>()  // קובץ זמני -> השם שהמשתמש בחר (BAM שחולץ מ-CRAM)
    private val TYPED = "\u0000typed"  // מקור התוצאה: קלט שהוקלד (לא קובץ)

    /** השם של מקור התוצאה, להצגה: שם הקובץ שנבחר, או "הוקלד" */
    private fun sourceName(path: String) = pathNames[path] ?: File(path).name
    private var busy = false
    // ביטול (כמו "ביטול" בחלון ההתקדמות במחשב): רק בטעינת CRAM ובהורדה מ-EBI
    @Volatile private var cancelRequested = false
    private lateinit var cancelButton: Button

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        lang = intent.getStringExtra("test_lang")
            ?: prefs.getString("lang", null)
            // כמו במחשב: בפתיחה הראשונה - שפת המכשיר; אחר כך מה שהמשתמש בחר
            ?: if (java.util.Locale.getDefault().language in setOf("he", "iw")) "he" else "en"
        // שגיאה לא צפויה: נרשמת ביומן השגיאות (עזרה -> יומן שגיאות, לשליחה למפתח) לפני שהאפליקציה נסגרת
        val previous = Thread.getDefaultUncaughtExceptionHandler()
        Thread.setDefaultUncaughtExceptionHandler { th, e ->
            runCatching { logError(android.util.Log.getStackTraceString(e)) }
            previous?.uncaughtException(th, e)
        }
        if (!Python.isStarted()) Python.start(AndroidPlatform(this))
        buildUi()
        if (intent.getStringExtra("test_lang") == null) acceptTerms()
        status(t("Preparing the data files ...", "מכין את קבצי הנתונים ..."), Color.BLUE)
        thread {
            copyRequiredFiles()
            // samtools של האפליקציה - לשורה "כנראה גם ענף צעיר יותר" ב-BAM בכיסוי נמוך (כמו במחשב)
            runCatching {
                Python.getInstance().getModule("yda_android")
                    .callAttr("set_samtools", File(applicationInfo.nativeLibraryDir, "libymt_samtools.so").path)
            }
            main.post {
                status(t("Ready. Open a DNA file.", "מוכן. פתח קובץ DNA."), Color.rgb(0, 120, 0))
                // לבדיקה אוטומטית (adb)
                val testMt = intent.getStringExtra("test_line") == "mt"
                intent.getStringExtra("test_path")?.let { openPaths(listOf(it)) { if (testMt) showLine(1) } }
                intent.getStringExtra("test_snps")?.let { showLine(0); y.analyzeSnps(it) }
                if (intent.getStringExtra("test_line") == "jew")  // לבדיקה: הלשונית "שושלות יהודיות" אחרי החישוב
                    Handler(Looper.getMainLooper()).postDelayed({ showLine(2) }, 60_000)
                intent.getStringExtra("test_mutations")?.let {
                    showLine(1); mt.analyze(emptyList(), it, intent.getStringExtra("test_coverage") ?: "listed")
                }
                if (testMt) showLine(1)
                if (intent.getStringExtra("test_lang") == null) checkNewVersion(force = false)
                when (intent.getStringExtra("test_paste")) {  // לבדיקה: הדבקה בשדות ההקלדה (testPaste)
                    "search" -> search.open("", "y")
                    "snps" -> y.typeSnps()
                    "mutations", "ranges" -> mt.manualInput()
                }
                // לבדיקה: "חיפוש בעץ" עם שאילתה (test_search_line: y / mt)
                intent.getStringExtra("test_search")?.let { search.open(it, intent.getStringExtra("test_search_line") ?: "y") }
            }
        }
    }

    // ---------- תנאי השימוש: חובה להסכים בכניסה (פעם אחת לכל גרסה). מי שלא מסכים - האפליקציה נסגרת ----------
    private fun acceptTerms() {
        val ver = packageManager.getPackageInfo(packageName, 0).versionName ?: "?"
        if (prefs.getString("terms_accepted", "") == ver) return
        AlertDialog.Builder(this)
            .setTitle("Terms of use / תנאי שימוש")
            .setMessage(
                "The results of this app are estimates only, and may be wrong. They do not prove Jewish (or any other) " +
                "ancestry, and must not be used alone for any decision. Use them with care, and only if you understand " +
                "what they mean. All use is at your own responsibility; the authors are not responsible for any result or its use.\n\n" +
                "תוצאות האפליקציה הן הערכה בלבד, והן עלולות להיות שגויות. הן אינן מוכיחות מוצא יהודי (או כל מוצא אחר), " +
                "ואין להסתמך עליהן לבדן בשום החלטה. יש להשתמש בהן בזהירות, ורק מי שמבין את משמעותן. " +
                "כל שימוש הוא על אחריות המשתמש בלבד; לכותבי האפליקציה אין אחריות על שום תוצאה או על השימוש בה.")
            .setCancelable(false)
            .setPositiveButton("I agree / מסכים") { _, _ -> prefs.edit().putString("terms_accepted", ver).apply() }
            .setNegativeButton("Exit / יציאה") { _, _ -> finish() }
            .show()
    }

    // ---------- קבצי הנתונים: מועתקים מתוך ה-APK לתיקיית האפליקציה (פעם אחת לכל גרסה) ----------
    private fun filesDirPath(): String = File(filesDir, "required_files").absolutePath

    private fun copyRequiredFiles() {
        val dir = File(filesDir, "required_files")
        dir.mkdirs()
        val stamp = File(dir, ".app_version")
        val ver = packageManager.getPackageInfo(packageName, 0).lastUpdateTime.toString()
        if (stamp.exists() && stamp.readText() == ver) return
        for (name in assets.list("required_files") ?: arrayOf()) {
            // קבצי gz. נארזים עם סיומת dat. (אחרת כלי האריזה פותח אותם) - מחזירים את השם המקורי
            assets.open("required_files/$name").use { inp -> File(dir, name.removeSuffix(".dat")).outputStream().use { inp.copyTo(it) } }
        }
        stamp.writeText(ver)
    }

    // ---------- כלים משותפים ----------
    private fun dp(v: Int) = (v * resources.displayMetrics.density).toInt()

    private fun button(text: String, onClick: () -> Unit) = Button(this).apply {
        this.text = text
        isAllCaps = false
        textSize = 13f
        setOnClickListener { onClick() }
    }

    // כפתור שמתחלק ברוחב השורה עם אחרים: טקסט קטן, שוליים קטנים, בלי רוחב מינימלי
    private fun compact(b: Button) = b.apply {
        textSize = 12f; minWidth = 0; minimumWidth = 0; maxLines = 2
        setPadding(dp(2), paddingTop, dp(2), paddingBottom)
    }

    // העתקה שנעצרת באמצע כשלוחצים "ביטול" (קובץ CRAM יכול להיות עשרות GB)
    private fun copyStoppable(input: java.io.InputStream, output: java.io.OutputStream) {
        val buffer = ByteArray(1 shl 20)
        while (true) {
            if (cancelRequested) throw java.util.concurrent.CancellationException("cancelled")
            val n = input.read(buffer)
            if (n < 0) break
            output.write(buffer, 0, n)
        }
    }

    private fun weighted() = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.MATCH_PARENT, 1f)

    private fun status(text: String, color: Int = Color.DKGRAY) {
        statusView.text = text
        statusView.setTextColor(color)
    }

    private fun toast(text: String) = Toast.makeText(this, text, Toast.LENGTH_SHORT).show()

    /** הדבקה (או הקלדה) שתעבור את הגבול נדחית כולה, עם הודעה. הגבולות וההודעה: input_limits.py, כמו במחשב */
    private fun limitInput(edit: EditText, kind: String) {
        val limits = Python.getInstance().getModule("input_limits")
        val max = limits.callAttr("limit", kind).toInt()
        edit.filters = arrayOf<android.text.InputFilter>(android.text.InputFilter { _, start, end, dest, dstart, dend ->
            val total = dest.length - (dend - dstart) + (end - start)
            if (total <= max) null
            else {
                Toast.makeText(this, limits.callAttr("message", kind, total, he).toString(), Toast.LENGTH_LONG).show()
                dest.subSequence(dstart, dend)  // מה שהיה שם קודם נשאר
            }
        })
        if (intent.getStringExtra("test_paste") == kind) testPaste(edit, kind, max)
    }

    /** לבדיקה אוטומטית (adb, test_paste): הדבקה אמיתית מהלוח - קצרה (מתקבלת) ואחריה ארוכה מדי (נדחית). התוצאה ביומן */
    private fun testPaste(edit: EditText, kind: String, max: Int) {
        Handler(Looper.getMainLooper()).postDelayed({
            val clipboard = getSystemService(Context.CLIPBOARD_SERVICE) as android.content.ClipboardManager
            fun paste(text: String): Int {
                clipboard.setPrimaryClip(android.content.ClipData.newPlainText("test", text))
                edit.requestFocus()
                edit.onTextContextMenuItem(android.R.id.paste)
                return edit.text.length
            }
            val before = edit.text.length
            val short = paste("M172")
            val long = paste("A".repeat(max + 1))
            android.util.Log.i("ymtdna", "PASTE TEST $kind: " + (if (short == before + 4 && long == short) "ok" else "FAILED") +
                " (before $before, short $short, too long $long)")
        }, 3000)
    }

    private fun elapsedText(start: Long): String {
        val seconds = (android.os.SystemClock.elapsedRealtime() - start) / 1000L
        val clock = String.format(java.util.Locale.ROOT, "%02d:%02d:%02d", seconds / 3600, seconds / 60 % 60, seconds % 60)
        return t("Elapsed time", "זמן שחלף") + "  " + clock
    }

    private fun alignmentStage(): String {
        return when (Python.getInstance().getModule("cram_import").callAttr("android_stage").toString()) {
            "copy" -> t("This file cannot be read directly. Copying it to local temporary storage…", "אי אפשר לקרוא את הקובץ ישירות. מעתיק אותו לאחסון זמני מקומי…")
            "header" -> t("Checking the CRAM header and reference…", "בודק את כותרת ה־CRAM ואת הייחוס…")
            "index" -> t("Scanning CRAM to build a temporary CRAI…", "סורק CRAM כדי ליצור אינדקס זמני…")
            "extract" -> t("Extracting Y and MT using the CRAM index…", "מחלץ Y ו־MT בעזרת האינדקס…")
            "output-index" -> t("Indexing the extracted BAM…", "יוצר אינדקס ל־BAM שחולץ…")
            "bam-index" -> t("Checking mapped records using the BAM index…", "בודק רשומות ממופות בעזרת אינדקס ה־BAM…")
            "bam-scan" -> t("Scanning mapped records without a BAM index…", "סורק רשומות ממופות ללא אינדקס BAM…")
            else -> ""
        }
    }

    // onCancel: כשיש - יש כפתור "ביטול", ואחרי ביטול נקרא onCancel במקום done
    private fun runPython(waitText: String, call: () -> String, progress: (() -> String)? = null,
                          onCancel: (() -> Unit)? = null, done: (JSONObject) -> Unit) {
        if (busy) {
            toast(t("Still working ...", "עדיין עובד ..."))
            return
        }
        busy = true
        cancelRequested = false
        if (onCancel != null) {
            cancelButton.isEnabled = true
            cancelButton.visibility = View.VISIBLE
        }
        val started = android.os.SystemClock.elapsedRealtime()
        var finished = false
        var phase = ""
        status("$waitText\n" + elapsedText(started), Color.BLUE)
        val poll = object : Runnable {
            override fun run() {
                if (finished) return
                status(listOf(waitText, phase, elapsedText(started)).filter { it.isNotEmpty() }.joinToString("\n"), Color.BLUE)
                if (progress != null) thread {
                    val next = try { progress() } catch (e: Throwable) { "" }
                    main.post { if (!finished) phase = next }
                }
                main.postDelayed(this, 1000)
            }
        }
        main.postDelayed(poll, 1000)
        thread {
            if (onCancel != null) runCatching { Python.getInstance().getModule("cram_import").callAttr("android_reset_cancel") }
            val json = try { call() } catch (e: Throwable) {
                JSONObject().put("ok", false).put("error", e.toString() + "\n\n" + android.util.Log.getStackTraceString(e)).toString()
            }
            val result = JSONObject(json)
            // שגיאה עם פירוט טכני (Traceback): נרשמת ביומן השגיאות
            val error = result.optString("error")
            if (!result.optBoolean("ok", true) && ("Traceback" in error || "\tat " in error)) runCatching { logError(error) }
            main.post {
                finished = true
                main.removeCallbacks(poll)
                busy = false
                cancelButton.visibility = View.GONE
                if (onCancel != null && cancelRequested) onCancel()
                else done(result.put("elapsedText", elapsedText(started)))
            }
        }
    }

    // ---------- המסך ----------
    private fun buildUi() {
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(8), dp(6), dp(8), dp(4))
            layoutDirection = if (he) View.LAYOUT_DIRECTION_RTL else View.LAYOUT_DIRECTION_LTR
        }
        // כמו במחשב: כפתור אחד לפתיחת קובץ (גם CRAM), ותפריטים: קובץ / כלים / נתונים והגדרות / עזרה
        // הכל ברוחב המסך, בלי גלילה הצידה: הכפתור בשורה אחת, והתפריטים מתחלקים בשורה שמתחתיו
        root.addView(button(t("Open DNA file (Y + mtDNA)", "פתח קובץ DNA (Y + mtDNA)")) { pick(REQ_OPEN_BOTH) }.apply {
            setTypeface(null, Typeface.BOLD)
        }, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT))
        val menus = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        for ((key, name) in listOf("file" to t("File", "קובץ"), "tools" to t("Tools", "כלים"),
                                   "data" to t("Data &\nsettings", "נתונים\nוהגדרות"), "help" to t("Help", "עזרה"))) {
            menus.addView(compact(button("$name ▾") {}.apply { setOnClickListener { menu(this, key) } }),
                          LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.MATCH_PARENT, 1f))
        }
        root.addView(menus)
        // הודעה על גרסה חדשה (כמו השורה שבראש החלון במחשב). מוסתרת כשאין
        updateBar = TextView(this).apply {
            textSize = 13f; setTypeface(null, Typeface.BOLD); setTextColor(Color.WHITE)
            setBackgroundColor(Color.rgb(31, 79, 160)); setPadding(dp(10), dp(6), dp(10), dp(6))
            visibility = View.GONE
        }
        root.addView(updateBar)
        newVersion?.let { showUpdateBar(it) }

        val lines = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        lineButtons = listOf(3 to t("My\nresults", "התוצאות\nשלי"), 0 to t("Y-DNA\n(paternal)", "Y-DNA\n(אבהי)"),
                             1 to t("mtDNA\n(maternal)", "mtDNA\n(אימהי)"), 2 to t("Jewish\nlineages", "שושלות\nיהודיות"))
            .associate { (i, n) ->
                // שורה במקום שבירה באמצע מילה: הכיתוב בשתי שורות קבועות, ושוליים קטנים
                i to compact(button(n) { showLine(i) })
                    .also { lines.addView(it, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.MATCH_PARENT, 1f)) }
            }
        root.addView(lines)
        statusView = TextView(this).apply { textSize = 13f }
        root.addView(statusView)
        cancelButton = button(t("Cancel", "ביטול")) {
            cancelRequested = true
            cancelButton.isEnabled = false
            thread { runCatching { Python.getInstance().getModule("cram_import").callAttr("android_cancel") } }
        }.apply { visibility = View.GONE }
        root.addView(cancelButton, LinearLayout.LayoutParams(LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT))

        yPanel = y.build()
        mtPanel = mt.build()
        val params = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f)
        root.addView(yPanel, params)
        root.addView(mtPanel, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f))
        jewPanel = ScrollView(this)
        root.addView(jewPanel, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f))
        homePanel = ScrollView(this)
        root.addView(homePanel, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f))
        setContentView(root)
        showLine(line)
    }

    private fun showLine(i: Int) {
        line = i
        yPanel.visibility = if (i == 0) View.VISIBLE else View.GONE
        mtPanel.visibility = if (i == 1) View.VISIBLE else View.GONE
        jewPanel.visibility = if (i == 2) View.VISIBLE else View.GONE
        homePanel.visibility = if (i == 3) View.VISIBLE else View.GONE
        if (i == 2) jewish.render()
        if (i == 3) home.render()
        lineButtons.forEach { (k, b) ->
            b.setTypeface(null, if (k == i) Typeface.BOLD else Typeface.NORMAL)
            b.setTextColor(if (k == i) green else Color.DKGRAY)
        }
    }

    /** התפריטים, כמו במחשב. פריט null = קו מפריד (קבוצה חדשה) */
    private class Item(val text: String, val enabled: Boolean = true, val action: () -> Unit)

    private fun menuItems(key: String): List<Item?> = when (key) {
        "file" -> listOf(
            Item(t("Open DNA file...", "פתח קובץ דנ״א...")) { pick(REQ_OPEN_BOTH) },
            Item(t("Open a file for Y-DNA only...", "פתח קובץ ל־Y-DNA בלבד...")) { pick(REQ_OPEN_Y) },
            Item(t("Open a file for mtDNA only...", "פתח קובץ ל־mtDNA בלבד...")) { pick(REQ_OPEN_MT) },
            Item(t("Type Y-DNA SNPs...", "הקלד ווריאנטים של Y-DNA...")) { showLine(0); y.typeSnps() },
            Item(t("Type mtDNA mutations / paste a sequence...", "הקלד מוטציות mtDNA / הדבק רצף...")) { showLine(1); mt.manualInput() },
            null,
            Item(t("Save the Y and MT extracted from CRAM as BAM...", "שמור את Y ו־MT שחולצו מ־CRAM כ־BAM..."), cramBam != null) {
                startActivityForResult(Intent(Intent.ACTION_OPEN_DOCUMENT_TREE), REQ_SAVE_CRAM)
            },
            Item(t("Save the Y-DNA branches to TXT...", "שמור את ענפי Y-DNA לקובץ TXT..."), y.result() != null) {
                saveText { Python.getInstance().getModule("yda_android").callAttr("report", lang).toString() }
            },
            Item(t("Save the full mtDNA report to TXT...", "שמור דוח mtDNA מלא לקובץ TXT..."), mt.result() != null) { mt.export("report") },
            Item(t("Export the mtDNA sequence (FASTA)...", "ייצוא רצף mtDNA (FASTA)..."), mt.result() != null) { mt.export("fasta") },
            Item(t("Export mtDNA for Haplogrep (HSD)...", "ייצוא mtDNA ל־Haplogrep (HSD)..."), mt.result() != null) { mt.export("hsd") },
            null,
            Item(t("Clear the sample", "נקה את הדגימה")) { clearSample() })
        "tools" -> listOf(
            Item(t("Search the tree (mutation / position / branch)", "חיפוש בעץ (מוטציה / מיקום / ענף)")) { search.open() },
            null,
            // כמו במחשב (כלים): הענפים המועמדים והפירוט, למומחים. ב-Y: בחירה מהרשימה מציגה את הענף (במקום "התוצאה הבאה")
            Item(t("Y-DNA candidate branches (experts)...", "ענפים מועמדים Y-DNA (למומחים)..."), y.result() != null) { showLine(0); y.candidatesDialog() },
            Item(t("mtDNA candidate branches table (experts)", "טבלת ענפים מועמדים mtDNA (למומחים)"), mt.result() != null) { showLine(1); mt.showTab(5) },
            Item(t("Y-DNA details (experts)", "פירוט Y-DNA (למומחים)"), y.result() != null) { showLine(0); y.showDetailTab(0) },
            Item(t("mtDNA details (experts)", "פירוט mtDNA (למומחים)"), mt.result() != null) { showLine(1); mt.showTab(1) })
        "data" -> listOf(
            Item(t("Add a data file (Jewish groups lists, private mtDNA database)...",
                   "הוסף קובץ נתונים (רשימות קבוצות יהודיות, מאגר mtDNA פרטי)...")) { pick(REQ_DB) },
            Item(t("Added data files...", "קבצי נתונים שנוספו...")) { addedDataFiles() },
            null,
            Item(t("Check for a new version", "בדיקת גרסה חדשה")) { checkNewVersion(force = true) },
            null,
            Item(if (he) "English" else "עברית") { switchLanguage() })
        else -> listOf(
            Item(t("Help", "עזרה")) { showHelp() },
            Item(t("Error log (to send to the developer)", "יומן שגיאות (לשליחה למפתח)")) { showErrorLog() },
            null,
            Item(t("About", "אודות")) { showAbout() })
    }

    private fun menu(anchor: View, key: String) {
        val popup = PopupMenu(this, anchor)
        var group = 0
        val items = menuItems(key)
        items.forEachIndexed { k, item ->
            if (item == null) group++
            else popup.menu.add(group, k, k, item.text).isEnabled = item.enabled
        }
        if (android.os.Build.VERSION.SDK_INT >= 28) popup.menu.setGroupDividerEnabled(true)
        popup.setOnMenuItemClickListener { mi -> items[mi.itemId]?.action?.invoke(); true }
        popup.show()
    }

    // ---------- פתיחת קבצים ----------
    private fun pick(req: Int) {
        val i = Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
            addCategory(Intent.CATEGORY_OPENABLE)
            type = "*/*"
            if (req != REQ_DB && req != REQ_OPEN_Y && req != REQ_CRAM_REFERENCE) putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true)
        }
        startActivityForResult(i, req)
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (resultCode != RESULT_OK || data == null) return
        if (requestCode == REQ_CRAM_REFERENCE) {
            val source = pendingCram
            pendingCram = null
            val crai = pendingCrai
            pendingCrai = null
            if (source != null) data.data?.let { importCram(source, it, crai) }
            return
        }
        if (requestCode == REQ_SAVE_TEXT) {
            val text = pendingSave
            pendingSave = ""
            data.data?.let { uri ->
                try {
                    requireNotNull(contentResolver.openOutputStream(uri)).use { it.write(text.toByteArray(Charsets.UTF_8)) }
                    status(t("Saved.", "נשמר."), Color.rgb(0, 120, 0))
                } catch (e: Exception) {
                    status(t("Could not save the file: ", "לא הצלחתי לשמור את הקובץ: ") + e, Color.RED)
                }
            }
            return
        }
        if (requestCode == REQ_SAVE_CRAM) {
            data.data?.let { saveCram(it) }
            return
        }
        if (requestCode == REQ_DB) {
            data.data?.let { addDataFile(it) }
            return
        }
        val uris = mutableListOf<Uri>()
        data.clipData?.let { c -> for (k in 0 until c.itemCount) uris.add(c.getItemAt(k).uri) }
        if (uris.isEmpty()) data.data?.let { uris.add(it) }
        if (uris.isEmpty()) return
        // CRAM (בפתיחה הרגילה): אפשר לבחור אותו יחד עם ה-CRAI שלו - אז אין צורך לסרוק את כל הקובץ כדי לבנות אינדקס
        val names = uris.map { displayName(it) }
        val cramAt = names.indexOfFirst { it.endsWith(".cram", true) }
        if (cramAt >= 0 && requestCode == REQ_OPEN_BOTH) {
            val craiAt = names.indexOfFirst { it.endsWith(".crai", true) }
            if (uris.size > (if (craiAt >= 0) 2 else 1)) {
                toast(t("Choose one CRAM file (and its CRAI).", "בחר קובץ CRAM אחד (ואת ה־CRAI שלו)."))
                return
            }
            importCram(uris[cramAt], crai = if (craiAt >= 0) uris[craiAt] else null)
            return
        }
        if (names.any { it.endsWith(".cram", true) || it.endsWith(".crai", true) }) {
            toast(t("A CRAM file is opened with 'Open DNA file' (both lines).", "קובץ CRAM נפתח ב'פתח קובץ דנ״א' (שני הקווים)."))
            return
        }
        runPython(t("Copying the file to local storage. Large files can take several minutes or longer.",
                    "מעתיק את הקובץ לאחסון מקומי. קבצים גדולים עשויים להצריך כמה דקות או יותר."), call = {
            val dir = File(cacheDir, "input")
            dir.deleteRecursively()
            dir.mkdirs()
            val paths = org.json.JSONArray()
            for (uri in uris) {
                val file = File(dir, displayName(uri))
                requireNotNull(contentResolver.openInputStream(uri)).use { input ->
                    file.outputStream().use { output -> input.copyTo(output) }
                }
                paths.put(file.absolutePath)
            }
            JSONObject().put("ok", true).put("paths", paths).toString()
        }) { result ->
            if (!result.optBoolean("ok")) {
                status(result.optString("error") + "\n" + result.optString("elapsedText"), Color.RED)
                return@runPython
            }
            val array = result.getJSONArray("paths")
            val paths = (0 until array.length()).map { array.getString(it) }
            when (requestCode) {
                REQ_OPEN_Y -> { showLine(0); y.analyzeFile(paths[0], "", "") }
                REQ_OPEN_MT -> { showLine(1); mt.open(paths) }
                else -> if (paths.size == 1 && paths[0].endsWith(".bam", true)) inspectBam(paths[0])
                        else openPaths(paths)
            }
        }
    }

    private fun inspectBam(path: String) {
        val engine = File(applicationInfo.nativeLibraryDir, "libymt_samtools.so")
        runPython(t("Checking BAM. Large whole-genome files can take several minutes or longer.",
                    "בודק BAM. קובץ גנום מלא גדול עשוי להצריך כמה דקות או יותר."), call = {
            val counts = JSONObject(Python.getInstance().getModule("cram_import")
                .callAttr("inspect_bam_android", path, engine.path).toString())
            counts.put("ok", true).toString()
        }, progress = ::alignmentStage) { counts ->
            if (!counts.optBoolean("ok")) {
                status(counts.optString("error") + "\n" + counts.optString("elapsedText"), Color.RED)
                return@runPython
            }
            val summary = listOf("Y", "MT").joinToString("\n") { "$it: ${counts.optLong(it)}" }
            AlertDialog.Builder(this).setTitle("BAM").setMessage(summary + "\n" + counts.optString("elapsedText")).setPositiveButton("OK", null).show()
            analyzeMappedBam(path, counts.optLong("Y"), counts.optLong("MT"))
        }
    }

    private fun analyzeMappedBam(path: String, yCount: Long, mtCount: Long) {
        if (mtCount > 0 && yCount > 0) {
            openPaths(listOf(path))
        } else if (mtCount > 0) {
            y.clear(t("No Y reads.", "אין קריאות Y."))
            showLine(1)
            mt.open(listOf(path)) { showLine(3) }
        } else {
            mt.clear()
            showLine(0)
            if (yCount > 0) y.analyzeFile(path, "", "") { showLine(3) }
            else { y.clear(t("No primary Y reads.", "אין קריאות בכרומוזום Y הראשי.")); showLine(3) }
        }
    }

    private fun offerCramReference(uri: Uri, crai: Uri?, details: String) {
        AlertDialog.Builder(this).setTitle("CRAM").setMessage(details)
            .setPositiveButton(t("Choose reference FASTA", "בחר ייחוס FASTA")) { _, _ ->
                pendingCram = uri
                pendingCrai = crai
                pick(REQ_CRAM_REFERENCE)
            }.setNegativeButton(t("Close", "סגור"), null).show()
    }

    private val refCache by lazy { File(filesDir, "cram_reference_cache") }
    private var cramWork: File? = null
    @Volatile private var downloadPhase = ""

    /** ידית פתוחה לקובץ שנבחר, כשאפשר לקפוץ בתוכו (קובץ בטלפון). null: אי אפשר (למשל בענן) - אז מעתיקים */
    private fun openSeekable(uri: Uri): android.os.ParcelFileDescriptor? = try {
        contentResolver.openFileDescriptor(uri, "r")?.also { pfd ->
            try {
                android.system.Os.lseek(pfd.fileDescriptor, 0L, android.system.OsConstants.SEEK_SET)
            } catch (e: Exception) {
                pfd.close(); throw e
            }
        }
    } catch (e: Exception) { null }

    private fun importCram(uri: Uri, reference: Uri? = null, crai: Uri? = null, downloaded: Boolean = false) {
        if (busy) return
        val display = displayName(uri)
        val work = File(cacheDir, "ymt-cram-" + java.util.UUID.randomUUID()).apply { mkdirs() }
        val tip = if (crai != null) "" else t("\nTip: choose the CRAI file together with the CRAM - then it is faster.",
                                               "\nעצה: בחר את קובץ ה־CRAI יחד עם ה־CRAM – כך זה מהיר יותר.")
        runPython(t("Opening CRAM. Large whole-genome files can take several minutes or longer.",
                    "פותח CRAM. קובץ גנום מלא גדול עשוי להצריך כמה דקות או יותר.") + tip, call = {
            val decoder = Python.getInstance().getModule("cram_import")
            decoder.callAttr("set_android_stage", "header")
            val refs = File(work, "bundled").apply { mkdirs() }
            val copied = File(work, "input.cram")
            val opened = mutableListOf<android.os.ParcelFileDescriptor>()
            try {
                for (name in assets.list("cram_ref").orEmpty()) {
                    assets.open("cram_ref/$name").use { input ->
                        File(refs, name).outputStream().use { copyStoppable(input, it) }
                    }
                }
                val engine = File(applicationInfo.nativeLibraryDir, "libymt_samtools.so")
                val localReference = reference?.let { selected ->
                    val suffix = if (displayName(selected).endsWith(".gz", true)) ".gz" else ""
                    File(work, "reference.fa" + suffix).also { file ->
                        requireNotNull(contentResolver.openInputStream(selected)).use { input ->
                            file.outputStream().use { copyStoppable(input, it) }
                        }
                    }
                }
                fun extract(attempt: String, source: String, index: String?, fds: String): String {
                    val dir = File(work, attempt).apply { mkdirs() }
                    return decoder.callAttr("extract_android", source, dir.path, refs.path, engine.path,
                        localReference?.path, index, refCache.path, fds).toString()
                }
                // קודם: קריאה ישירה של הקובץ שנבחר (בלי להעתיק עשרות GB), עם ה-CRAI אם נבחר יחד איתו
                var json: String? = null
                val cramFd = openSeekable(uri)
                if (cramFd != null) {
                    opened.add(cramFd)
                    val craiFd = crai?.let { openSeekable(it) }?.also { opened.add(it) }
                    json = try {
                        extract("direct", "/proc/self/fd/${cramFd.fd}", craiFd?.let { "/proc/self/fd/${it.fd}" },
                                opened.joinToString(",") { it.fd.toString() })
                    } catch (e: Throwable) {
                        if (cancelRequested || e.toString().contains("not a CRAM")) throw e
                        null  // לא הצליח לקרוא ישירות - חוזרים להעתקה
                    }
                }
                if (json == null) {
                    decoder.callAttr("set_android_stage", "copy")
                    val size = contentResolver.query(uri, arrayOf(OpenableColumns.SIZE), null, null, null)
                        ?.use { if (it.moveToFirst() && !it.isNull(0)) it.getLong(0) else -1L } ?: -1L
                    if (size > 0 && cacheDir.usableSpace < size + (512L shl 20))
                        throw IllegalStateException(t("Not enough free storage: the CRAM (${size shr 20} MB) is copied to the phone before reading. Free space and try again.",
                                                      "אין מספיק מקום פנוי: ה־CRAM (${size shr 20} MB) מועתק לטלפון לפני הקריאה. פנה מקום ונסה שוב."))
                    requireNotNull(contentResolver.openInputStream(uri)).use { input ->
                        copied.outputStream().use { copyStoppable(input, it) }
                    }
                    val copiedIndex = crai?.let { selected ->
                        File(copied.path + ".crai").also { file ->
                            requireNotNull(contentResolver.openInputStream(selected)).use { input ->
                                file.outputStream().use { copyStoppable(input, it) }
                            }
                        }
                    }
                    json = extract("copy", copied.path, copiedIndex?.path, "")
                }
                JSONObject(json).put("ok", true).toString()
            } finally {
                opened.forEach { runCatching { it.close() } }
                copied.delete()
                File(copied.path + ".crai").delete()
                refs.deleteRecursively()
                work.walkBottomUp().filter { it.isDirectory && it.name == "ref" }.forEach { it.deleteRecursively() }
                work.walkTopDown().filter { it.isFile && (it.name.startsWith("reference.fa") || it.name.startsWith("verified-reference.fa") || it.name.startsWith("selected.fa")) }
                    .forEach { it.delete() }
            }
        }, progress = ::alignmentStage, onCancel = {
            work.deleteRecursively()
            status(t("CRAM import cancelled.", "טעינת ה־CRAM בוטלה."))
        }) { result ->
            if (!result.optBoolean("ok")) {
                work.deleteRecursively()
                val error = result.optString("error")
                status(error + "\n" + result.optString("elapsedText"), Color.RED)
                if (reference == null && error.contains("samtools view")) offerCramReference(uri, crai, error)
                return@runPython
            }
            val missing = result.optJSONArray("missing")
            if (missing != null && missing.length() > 0 && !downloaded) {
                work.deleteRecursively()
                offerEbi(uri, reference, crai, missing)
                return@runPython
            }
            if (!result.has("status") || result.getJSONObject("status").length() == 0) {
                work.deleteRecursively()
                status(result.optString("error"), Color.RED)
                if (reference == null) offerCramReference(uri, crai, result.optString("error"))
                return@runPython
            }
            val states = result.getJSONObject("status")
            fun count(key: String) = states.getJSONObject(key).optLong("count")
            val keys = listOf("Y", "MT")
            val summary = result.optString("build").takeUnless { it == "null" || it.isBlank() }.orEmpty() + "\n" + keys.joinToString("\n") { key ->
                val state = states.getJSONObject(key)
                val value = when (state.optString("state")) {
                    "count" -> t("${count(key)} mapped records", "${count(key)} רשומות ממופות")
                    "missing" -> t("absent from header", "חסר בכותרת")
                    "ambiguous" -> t("ambiguous chromosome name", "יש יותר משם אפשרי אחד")
                    else -> t("reference not supported", "רצף הייחוס אינו נתמך")
                }
                "$key: $value " + state.optString("verification")
            }
            if (reference == null && keys.any { states.getJSONObject(it).optString("state") == "reference" }) {
                offerCramReference(uri, crai, summary)
            } else {
                AlertDialog.Builder(this).setTitle("CRAM").setMessage(summary + "\n" + result.optString("elapsedText")).setPositiveButton("OK", null).show()
            }
            if (result.isNull("bam")) {
                work.deleteRecursively()
                return@runPython
            }
            val bam = File(result.getString("bam"))
            cramBam = bam
            cramName = display.substringBeforeLast('.') + "_Y_MT.bam"
            pathNames[bam.path] = display
            cramWork?.deleteRecursively()
            cramWork = work
            analyzeMappedBam(bam.path, count("Y"), count("MT"))
        }
    }

    /** רצפי ייחוס חסרים: הודעה, ורק באישור המשתמש - הורדה מהשרת הציבורי של EBI (נשלח רק ה-MD5 של הרצף) */
    private fun offerEbi(uri: Uri, reference: Uri?, crai: Uri?, missing: JSONArray) {
        val items = (0 until missing.length()).map { missing.getJSONObject(it) }
        val names = items.joinToString(", ") { it.getString("SN") }
        val mb = items.sumOf { it.optLong("LN") } / 1_000_000
        AlertDialog.Builder(this).setTitle("CRAM")
            .setMessage(t("To read this CRAM, reference sequences that are not in the app are needed: $names (about $mb MB).\n\n" +
                          "Download them now from the public reference server of EBI (ebi.ac.uk)? Only the identifier (MD5) of each " +
                          "reference sequence is sent - nothing from your DNA file. Each sequence is checked and kept for next time.",
                          "כדי לקרוא את ה־CRAM הזה צריך רצפי ייחוס שאינם באפליקציה: $names (בערך $mb MB).\n\n" +
                          "להוריד אותם עכשיו מהשרת הציבורי של EBI (ebi.ac.uk)? נשלח רק המזהה (MD5) של כל רצף ייחוס - " +
                          "שום דבר מקובץ הדנ״א שלך. כל רצף נבדק ונשמר לפעם הבאה."))
            .setPositiveButton(t("Download", "הורד")) { _, _ ->
                runPython(t("Downloading reference sequences from EBI…", "מוריד רצפי ייחוס מ־EBI…"), call = {
                    val decoder = Python.getInstance().getModule("cram_import")
                    refCache.mkdirs()
                    items.forEachIndexed { i, item ->
                        val md5 = item.getString("M5")
                        downloadPhase = "${i + 1} / ${items.size}: ${item.getString("SN")}"
                        val part = File(refCache, "$md5.download")
                        try {
                            val connection = java.net.URL("https://www.ebi.ac.uk/ena/cram/md5/$md5").openConnection() as java.net.HttpURLConnection
                            connection.connectTimeout = 30000
                            connection.readTimeout = 60000
                            try {
                                connection.inputStream.use { input -> part.outputStream().use { copyStoppable(input, it) } }
                            } finally { connection.disconnect() }
                            decoder.callAttr("store_reference_file", part.path, md5, refCache.path)
                        } finally { part.delete() }
                    }
                    JSONObject().put("ok", true).toString()
                }, progress = { downloadPhase }, onCancel = { status(t("Download cancelled.", "ההורדה בוטלה.")) }) { result ->
                    if (result.optBoolean("ok")) importCram(uri, reference, crai, downloaded = true)
                    else status(t("The download failed: ", "ההורדה נכשלה: ") + result.optString("error"), Color.RED)
                }
            }.setNegativeButton(t("Close", "סגור")) { _, _ ->
                if (reference == null) offerCramReference(uri, crai, names)
            }.show()
    }

    private fun saveCram(tree: Uri) {
        val bam = cramBam ?: return
        val filename = cramName
        runPython(t("Saving BAM and BAI…", "שומר BAM ו־BAI…"), call = {
            val parent = android.provider.DocumentsContract.buildDocumentUriUsingTree(
                tree, android.provider.DocumentsContract.getTreeDocumentId(tree))
            val created = mutableListOf<Uri>()
            try {
                for (suffix in listOf("", ".bai")) {
                    val output = requireNotNull(android.provider.DocumentsContract.createDocument(
                        contentResolver, parent, "application/octet-stream", filename + suffix))
                    created.add(output)
                    requireNotNull(contentResolver.openOutputStream(output)).use { stream ->
                        File(bam.path + suffix).inputStream().use { it.copyTo(stream) }
                    }
                }
                JSONObject().put("ok", true).toString()
            } catch (error: Exception) {
                for (output in created) runCatching {
                    android.provider.DocumentsContract.deleteDocument(contentResolver, output)
                }
                throw error
            }
        }) { result ->
            if (result.optBoolean("ok")) status(t("BAM and BAI saved.", "קובצי BAM ו־BAI נשמרו."))
            else status(result.optString("error"), Color.RED)
        }
    }

    // ---------- גרסה חדשה: פעם ביום, ברקע - כמו במחשב (updates.py). נקרא רק מספר הגרסה האחרונה מ-GitHub,
    // ורק גרסה שיש בה אפליקציית אנדרואיד. שום מידע מהמשתמש לא נשלח ----------
    private val RELEASES_API = "https://api.github.com/repos/sgbmzm/y-mt-dna-analyzer/releases/latest"
    private val DOWNLOAD_PAGE = "https://github.com/sgbmzm/y-mt-dna-analyzer/releases/latest"

    private fun versionTuple(text: String): List<Int> =
        Regex("\\d+(\\.\\d+)*").find(text)?.value?.split(".")?.map { it.toInt() } ?: emptyList()

    private fun newer(a: List<Int>, b: List<Int>): Boolean {
        for (k in 0 until maxOf(a.size, b.size)) {
            val x = a.getOrElse(k) { 0 }; val y = b.getOrElse(k) { 0 }
            if (x != y) return x > y
        }
        return false
    }

    private fun checkNewVersion(force: Boolean) {
        val now = System.currentTimeMillis()
        if (!force && now - prefs.getLong("update_checked", 0L) < 24L * 3600 * 1000) {
            prefs.getString("update_found", null)?.let { showUpdateBar(it) }  // מה שנמצא בבדיקה הקודמת
            return
        }
        if (force) status(t("Checking for a new version ...", "בודק אם יש גרסה חדשה ..."), Color.BLUE)
        thread {
            val found: String? = try {
                val c = java.net.URL(RELEASES_API).openConnection() as java.net.HttpURLConnection
                c.connectTimeout = 15000; c.readTimeout = 20000
                c.setRequestProperty("User-Agent", "y-mt-dna-analyzer")
                c.setRequestProperty("Accept", "application/vnd.github+json")
                val release = try { JSONObject(c.inputStream.bufferedReader().use { it.readText() }) } finally { c.disconnect() }
                val tag = release.optString("tag_name")
                val assets = release.optJSONArray("assets") ?: JSONArray()
                val hasApk = (0 until assets.length()).any { assets.getJSONObject(it).optString("name").startsWith("y-mt-dna-analyzer_android") }
                val mine = packageManager.getPackageInfo(packageName, 0).versionName ?: "0"
                prefs.edit().putLong("update_checked", now).apply()
                (if (hasApk && newer(versionTuple(tag), versionTuple(mine))) tag.removePrefix("v") else null)
                    .also { prefs.edit().putString("update_found", it).apply() }
            } catch (e: Exception) {
                main.post { if (force) status(t("Could not check (no internet?).", "לא הצלחתי לבדוק (אין אינטרנט?)."), Color.RED) }
                return@thread
            }
            main.post {
                if (found != null) showUpdateBar(found)
                else if (force) status(t("You have the latest version.", "יש לך את הגרסה האחרונה."), Color.rgb(0, 120, 0))
            }
        }
    }

    private fun showUpdateBar(version: String) {
        newVersion = version
        updateBar.text = t("A new version is available: $version  -  tap to download   ✕", "יש גרסה חדשה: $version  -  הקש להורדה   ✕")
        updateBar.visibility = View.VISIBLE
        updateBar.setOnClickListener {
            AlertDialog.Builder(this).setTitle(t("New version", "גרסה חדשה"))
                .setMessage(t("Version $version is available. Open the download page?", "גרסה $version זמינה. לפתוח את דף ההורדה?"))
                .setPositiveButton(t("Open", "פתח")) { _, _ -> openUrl(DOWNLOAD_PAGE) }
                .setNeutralButton(t("Hide", "הסתר")) { _, _ -> updateBar.visibility = View.GONE; newVersion = null }
                .setNegativeButton(t("Close", "סגור"), null).show()
        }
    }

    // ---------- שמירת דוחות (כמו בתפריט "קובץ" במחשב): הטקסט מפייתון, והמשתמש בוחר איפה לשמור ----------
    private fun saveText(make: () -> String) {
        runPython(t("Preparing the file ...", "מכין את הקובץ ..."), call = make) { r ->
            if (!r.optBoolean("ok")) { status(r.optString("error"), Color.RED); return@runPython }
            pendingSave = r.optString("text")
            startActivityForResult(Intent(Intent.ACTION_CREATE_DOCUMENT).apply {
                addCategory(Intent.CATEGORY_OPENABLE)
                type = "text/plain"
                putExtra(Intent.EXTRA_TITLE, r.optString("name"))
            }, REQ_SAVE_TEXT)
        }
    }

    /** נקה את הדגימה: שוכחים את הקובץ ואת התוצאות של שני הקווים */
    private fun clearSample() {
        if (busy) { toast(t("Still working ...", "עדיין עובד ...")); return }
        y.clear()
        mt.clear()
        runCatching { Python.getInstance().getModule("mtda_android").callAttr("clear") }
        cramWork?.deleteRecursively()
        cramWork = null
        cramBam = null
        pathNames.clear()
        File(cacheDir, "input").deleteRecursively()
        status(t("The sample was cleared.", "הדגימה נוקתה."), Color.rgb(0, 120, 0))
        showLine(3)
    }

    // ---------- עזרה: אותו טקסט כמו במחשב (help_content.py) ----------
    private fun showHelp() {
        val groups = JSONArray(dataPy().callAttr("present", filesDirPath(), lang).toString()).let { list ->
            (0 until list.length()).any { list.getJSONArray(it).getString(0) in listOf("ab", "mb") }
        }
        val sections = JSONArray(Python.getInstance().getModule("yda_android").callAttr("help_sections", lang, groups).toString())
        val titles = Array(sections.length()) { sections.getJSONArray(it).getString(0) }
        AlertDialog.Builder(this).setTitle(t("Help", "עזרה"))
            .setItems(titles) { _, k ->
                AlertDialog.Builder(this).setTitle(titles[k])
                    .setView(ScrollView(this).apply {
                        addView(TextView(this@MainActivity).apply {
                            text = sections.getJSONArray(k).getString(1); textSize = 14f; setTextIsSelectable(true)
                            android.text.util.Linkify.addLinks(this, android.text.util.Linkify.WEB_URLS)
                            textDirection = if (he) View.TEXT_DIRECTION_RTL else View.TEXT_DIRECTION_LTR
                            setPadding(dp(20), dp(12), dp(20), dp(8))
                        })
                    })
                    .setPositiveButton("OK") { _, _ -> showHelp() }.show()
            }
            .setPositiveButton(t("Close", "סגור"), null).show()
    }

    // ---------- יומן שגיאות: שגיאות עם פירוט טכני נרשמות כאן; המשתמש יכול לשלוח אותו למפתח (שיתוף) ----------
    private val errorLog by lazy { File(filesDir, "error_log.txt") }

    @Synchronized private fun logError(text: String) {
        val ver = runCatching { packageManager.getPackageInfo(packageName, 0).versionName }.getOrNull() ?: "?"
        val stamp = java.text.SimpleDateFormat("yyyy-MM-dd HH:mm:ss", java.util.Locale.ROOT).format(java.util.Date())
        errorLog.appendText("===== $stamp  ·  version $ver  ·  Android ${android.os.Build.VERSION.RELEASE}\n$text\n\n")
        if (errorLog.length() > 300_000) errorLog.writeText(errorLog.readText().takeLast(200_000))  // רק השגיאות האחרונות
    }

    private fun showErrorLog() {
        if (!errorLog.exists() || errorLog.length() == 0L) {
            AlertDialog.Builder(this).setTitle(t("Error log", "יומן שגיאות"))
                .setMessage(t("No errors were recorded.", "לא נרשמו שגיאות.")).setPositiveButton("OK", null).show()
            return
        }
        val text = errorLog.readText()
        AlertDialog.Builder(this).setTitle(t("Error log", "יומן שגיאות"))
            .setView(ScrollView(this).apply {
                addView(TextView(this@MainActivity).apply {
                    this.text = text.takeLast(30_000); textSize = 11f; typeface = Typeface.MONOSPACE; setTextIsSelectable(true)
                    textDirection = View.TEXT_DIRECTION_LTR; setPadding(dp(16), dp(12), dp(16), dp(4))
                })
            })
            .setPositiveButton(t("Share / send", "שיתוף / שליחה")) { _, _ ->
                startActivity(Intent.createChooser(Intent(Intent.ACTION_SEND).apply {
                    type = "text/plain"
                    putExtra(Intent.EXTRA_SUBJECT, "y-mt-dna-analyzer - error log")
                    putExtra(Intent.EXTRA_TEXT, text.takeLast(100_000))
                }, t("Send the error log", "שליחת יומן השגיאות")))
            }
            .setNeutralButton(t("Clear the log", "נקה את היומן")) { _, _ -> errorLog.delete(); toast(t("Cleared", "נוקה")) }
            .setNegativeButton(t("Close", "סגור"), null).show()
    }

    // ---------- קבצי נתונים שהמשתמש מוסיף (לא מופצים עם האפליקציה). הסוג מזוהה לפי התוכן ----------
    private fun dataPy() = Python.getInstance().getModule("data_files_android")

    private fun addDataFile(uri: Uri) {
        runPython(t("Adding the data file ...", "מוסיף את קובץ הנתונים ..."), call = {
            val tmp = File(cacheDir, "added_data_file")
            try {
                requireNotNull(contentResolver.openInputStream(uri)).use { input -> tmp.outputStream().use { input.copyTo(it) } }
                dataPy().callAttr("add", filesDirPath(), lang, tmp.path).toString()
            } finally { tmp.delete() }
        }) { r ->
            if (!r.optBoolean("ok")) {
                status(t("The data file was not added.", "קובץ הנתונים לא נוסף."), Color.RED)
                AlertDialog.Builder(this).setMessage(r.optString("error")).setPositiveButton("OK", null).show()
                return@runPython
            }
            status(r.optString("text"), Color.rgb(0, 120, 0))
            // התוצאות מחושבות שוב, כדי שהקבוצות יופיעו (בלשונית "שושלות יהודיות")
            y.relabel { mt.relabel { showLine(line) } }
        }
    }

    private fun addedDataFiles() {
        val list = JSONArray(dataPy().callAttr("present", filesDirPath(), lang).toString())
        if (list.length() == 0) {
            AlertDialog.Builder(this).setTitle(t("Added data files", "קבצי נתונים שנוספו"))
                .setMessage(t("No data files were added. 'Add a data file' adds the Jewish groups lists of JewishDNA, " +
                              "or a private mtDNA database.",
                              "לא נוספו קבצי נתונים. 'הוסף קובץ נתונים' מוסיף את רשימות הקבוצות היהודיות של JewishDNA, " +
                              "או מאגר mtDNA פרטי."))
                .setPositiveButton("OK", null).show()
            return
        }
        val kinds = (0 until list.length()).map { list.getJSONArray(it).getString(0) }
        val names = (0 until list.length()).map { list.getJSONArray(it).getString(1) }.toTypedArray()
        val chosen = BooleanArray(names.size)
        AlertDialog.Builder(this).setTitle(t("Added data files - mark to remove", "קבצי נתונים שנוספו – סמן כדי להסיר"))
            .setMultiChoiceItems(names, chosen) { _, k, on -> chosen[k] = on }
            .setPositiveButton(t("Remove marked", "הסר את המסומנים")) { _, _ ->
                if (chosen.none { it }) return@setPositiveButton
                kinds.filterIndexed { k, _ -> chosen[k] }.forEach { dataPy().callAttr("remove", filesDirPath(), it) }
                status(t("Removed.", "הוסר."), Color.rgb(0, 120, 0))
                y.relabel { mt.relabel { showLine(line) } }
            }
            .setNegativeButton(t("Close", "סגור"), null).show()
    }

    private fun displayName(u: Uri): String {
        var name = "input"
        contentResolver.query(u, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { c ->
            if (c.moveToFirst()) name = c.getString(0) ?: name
        }
        return name.replace("/", "_")
    }

    private fun isMtOnly(p: String) = MT_ONLY.any { p.lowercase().endsWith(it) }

    /** הכפתור הראשי: קובץ אחד לשני החלקים. קבצי mtDNA בלבד - רק ל-mtDNA (ותוצאת Y קודמת נמחקת) */
    /** then: אחרי ששני החלקים הסתיימו (בבדיקה האוטומטית - לעבור לשורה שצריך לצלם) */
    private fun openPaths(paths: List<String>, then: (() -> Unit)? = null) {
        val mtOnly = paths.all { isMtOnly(it) }
        if (paths.size > 1 && !mtOnly) {
            AlertDialog.Builder(this)
                .setMessage(t("Choose one DNA file (or several AB1 files of the same Sanger test, or a CRAM with its CRAI).\n\nSeparate files for each line: the 'File' menu.",
                              "בחר קובץ DNA אחד (או כמה קבצי AB1 של אותה בדיקת סנגר, או CRAM עם ה־CRAI שלו).\n\nקבצים נפרדים לכל קו: התפריט 'קובץ'."))
                .setPositiveButton("OK", null).show()
            return
        }
        // בסוף: "התוצאות שלי" (שני הקווים), כמו במחשב. then - לבדיקה האוטומטית
        val finished = { showLine(3); then?.invoke() }
        if (mtOnly) {
            y.clear(t("This kind of file has no Y-DNA.", "בקובץ מהסוג הזה אין Y-DNA."))
            showLine(1)
            mt.open(paths) { finished() }
            return
        }
        // קודם mtDNA (מהיר), ואחר כך Y
        showLine(1)
        mt.open(paths) { showLine(0); y.analyzeFile(paths[0], "", "") { finished() } }
    }

    // ---------- שפה, מידע ----------
    private fun switchLanguage() {
        if (busy) return
        lang = if (he) "en" else "he"
        prefs.edit().putString("lang", lang).apply()
        buildUi()
        status(t("Ready.", "מוכן."), Color.rgb(0, 120, 0))
        // התוצאות מחושבות שוב בשפה החדשה: קודם Y, ואחריו mtDNA (לא שני חישובים בבת אחת)
        y.relabel { mt.relabel { showLine(line) } }
    }

    /** אודות - כמו במחשב: גרסה, פרטיות, מקורות הנתונים (YFull ברישיון CC BY 4.0 ...) והרכיבים, עם נוסח הרישיונות */
    private fun showAbout() {
        val ver = packageManager.getPackageInfo(packageName, 0).versionName ?: "?"
        val text = t(
            "Y-mt DNA Analyzer $ver (Android)\nBy Dr. Simcha-Gershon Bohrer (PhD)\n\n" +
            "Finds the branch of the direct paternal line (Y-DNA) and of the direct maternal line (mtDNA) from a DNA file.\n\n" +
            "Privacy: everything is calculated on the phone. The app uses the internet only to check once a day for a new " +
            "version (only the version number is read), and - only after you agree - to download a missing reference " +
            "sequence for a CRAM file (only its MD5 identifier is sent). Nothing from your DNA file is sent.\n\n" +
            "Data sources:\n" +
            "- YTree and MTree © YFull (https://github.com/YFullTeam), licensed under CC BY 4.0 " +
            "(https://creativecommons.org/licenses/by/4.0/). The trees are used as published, converted to the app's format.\n" +
            "- SNP names and positions: ISOGG YBrowse (https://ybrowse.org), by Thomas Krahn.\n" +
            "- Jewish groups: JewishDNA (https://jewishdna.net) with Avotaynu Online. Kohen and Levite branches: Leveitavotam " +
            "(https://sgbmzm.github.io/leveitavotam/).\n" +
            "- Mutations that are not on the YFull tree: the merged tree of Open Y (https://ysnp.info), by Michael " +
            "Cooley - a merge of the public trees of FTDNA, YFull and TheYTree. The app uses a table built from its " +
            "downloadable files (no automatic access to any company's site).\n" +
            "- Reference sequences of chrY and mtDNA: UCSC / GRCh37 and GRCh38.\n\n" +
            "Components: samtools and HTSlib (MIT/Expat license - the 'Licenses' button), yclade, networkx, platformdirs, Chaquopy.\n\n" +
            "Source code: https://github.com/sgbmzm/y-mt-dna-analyzer\n\n" +
            "The results are estimates only. Use at your own risk.",
            "Y-mt DNA Analyzer $ver (אנדרואיד)\nמאת ד\"ר שמחה־גרשון בורר\n\n" +
            "האפליקציה מוצאת את הענף בקו האבהי הישיר (Y-DNA) ובקו האימהי הישיר (mtDNA) מתוך קובץ דנ״א.\n\n" +
            "פרטיות: הכל מחושב בטלפון. האפליקציה משתמשת באינטרנט רק כדי לבדוק פעם ביום אם יש גרסה חדשה (נקרא רק מספר " +
            "הגרסה), ורק באישורך – כדי להוריד רצף ייחוס חסר לקובץ CRAM (נשלח רק המזהה MD5 שלו). שום מידע מקובץ הדנ״א שלך לא נשלח.\n\n" +
            "מקורות הנתונים:\n" +
            "- העצים YTree ו־MTree © YFull ‏(https://github.com/YFullTeam), ברישיון CC BY 4.0 " +
            "(https://creativecommons.org/licenses/by/4.0/). העצים משמשים כפי שפורסמו, אחרי המרה לפורמט של האפליקציה.\n" +
            "- שמות ומיקומים של מוטציות: ISOGG YBrowse ‏(https://ybrowse.org), של תומאס קראן.\n" +
            "- הקבוצות היהודיות: JewishDNA ‏(https://jewishdna.net) עם Avotaynu Online. ענפי כוהנים ולוויים: לבית אבותם " +
            "(https://sgbmzm.github.io/leveitavotam/).\n" +
            "- מוטציות שאינן בעץ של YFull: העץ המאוחד של Open Y ‏(https://ysnp.info), של מייקל קולי – מיזוג של העצים " +
            "הציבוריים של FTDNA, YFull ו-TheYTree. האפליקציה משתמשת בטבלה שנבנית מהקבצים שהוא מפרסם להורדה " +
            "(בלי שום גישה אוטומטית לאתר של חברה כלשהי).\n" +
            "- רצפי הייחוס של chrY ושל mtDNA: ‏UCSC / GRCh37 ו־GRCh38.\n\n" +
            "רכיבים: samtools ו־HTSlib (רישיון MIT/Expat – הכפתור 'רישיונות'), yclade, networkx, platformdirs, Chaquopy.\n\n" +
            "קוד המקור: https://github.com/sgbmzm/y-mt-dna-analyzer\n\n" +
            "התוצאות הן הערכה בלבד. השימוש באחריות המשתמש.")
        val view = TextView(this).apply {
            this.text = text; textSize = 14f; setTextIsSelectable(true)
            android.text.util.Linkify.addLinks(this, android.text.util.Linkify.WEB_URLS)
            textDirection = if (he) View.TEXT_DIRECTION_RTL else View.TEXT_DIRECTION_LTR
            setPadding(dp(20), dp(12), dp(20), dp(4))
        }
        AlertDialog.Builder(this).setTitle(t("About", "אודות"))
            .setView(ScrollView(this).apply { addView(view) })
            .setPositiveButton("OK", null)
            .setNeutralButton(t("Licenses", "רישיונות")) { _, _ -> showLicenses() }
            .setNegativeButton(t("More information", "מידע נוסף")) { _, _ -> showInfo() }
            .show()
    }

    private fun showLicenses() {
        val text = (assets.list("licenses") ?: arrayOf()).sorted().joinToString("\n\n") { name ->
            "===== " + name.removeSuffix(".txt") + " =====\n" + assets.open("licenses/$name").bufferedReader().use { it.readText() }
        }.ifEmpty { "samtools / HTSlib: MIT/Expat license" }
        AlertDialog.Builder(this).setTitle(t("Licenses", "רישיונות"))
            .setView(ScrollView(this).apply {
                addView(TextView(this@MainActivity).apply {
                    this.text = text; textSize = 11f; typeface = Typeface.MONOSPACE; setTextIsSelectable(true)
                    textDirection = View.TEXT_DIRECTION_LTR; setPadding(dp(16), dp(12), dp(16), dp(4))
                })
            })
            .setPositiveButton("OK", null).show()
    }

    private fun showInfo() {
        thread {
            val text = try {
                Python.getInstance().getModule("yda_android").callAttr("info", lang).toString() + "\n\n" +
                    Python.getInstance().getModule("mtda_android").callAttr("info", lang).toString()
            } catch (e: Throwable) { e.toString() }
            main.post {
                AlertDialog.Builder(this).setTitle(t("Information", "מידע")).setMessage(text).setPositiveButton("OK", null).show()
            }
        }
    }

    /** שורת הגיל, כמו במחשב (ui_parts.set_age): מתי הענף נוצר, ומתי חי האב / האם המשותפים האחרונים */
    private fun ageText(formed: String, common: String, maternal: Boolean): String {
        val bad = listOf("", "?", "None", "Unknown", "null")
        val parts = mutableListOf<String>()
        if (formed !in bad) parts.add(t("The branch formed about $formed years ago", "הענף נוצר לפני כ־$formed שנה"))
        if (common !in bad) parts.add(if (he) "${if (maternal) "האם המשותפת האחרונה" else "האב המשותף האחרון"} של כל מי שנבדק בו חי${if (maternal) "תה" else ""} לפני כ־$common שנה"
                                      else "${if (maternal) "the most recent common maternal ancestor" else "the most recent common paternal ancestor"} of everyone tested in it lived about $common years ago")
        val text = parts.joinToString(" · ")
        return if (he) text else text.replaceFirstChar { it.uppercase() }
    }

    private fun qualityColor(level: String) = when (level) {
        "low" -> Color.rgb(192, 88, 0); "medium" -> Color.rgb(31, 79, 160); "good" -> green; else -> Color.DKGRAY
    }

    /** איכות הנתונים (רמה, טקסט) בשורה צבעונית; ריק - השורה מוסתרת */
    private fun showQuality(view: TextView, quality: JSONArray?) {
        if (quality != null && quality.length() == 2) {
            view.text = quality.getString(1); view.setTextColor(qualityColor(quality.getString(0))); view.visibility = View.VISIBLE
        } else { view.text = ""; view.visibility = View.GONE }
    }

    private fun openUrl(url: String) {
        if (url.isEmpty()) toast(t("No result yet", "אין עדיין תוצאה"))
        else startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
    }

    // =====================================================================================
    // חלק Y-DNA
    // =====================================================================================
    private val y = YPart()

    inner class YPart {
        private val py get() = Python.getInstance().getModule("yda_android")
        private lateinit var cladeView: TextView
        private lateinit var headlineView: TextView
        private lateinit var evidenceView: TextView
        private lateinit var warningView: TextView
        private lateinit var briefView: TextView
        private lateinit var infoView: TextView
        private lateinit var bodyView: TextView
        private lateinit var bodyScroll: ScrollView
        private lateinit var ageView: TextView
        private lateinit var qualityView: TextView
        private val detailTabs = mutableListOf<Button>()
        private var detailTab = 0
        private var last: JSONObject? = null
        var noYNote = ""  // למה אין תוצאה בקו האבהי (קובץ של אישה, מוטציות מיטו שהוקלדו ...)
        var source = ""   // מאיפה התוצאה: שם הקובץ, או TYPED
        fun result() = last

        fun build(): LinearLayout {
            val panel = LinearLayout(this@MainActivity).apply { orientation = LinearLayout.VERTICAL }
            val links = LinearLayout(this@MainActivity).apply { orientation = LinearLayout.HORIZONTAL }
            // כמו במחשב: שם הכפתור אומר מה הוא עושה - פותח את הענף שלך באתר
            links.addView(compact(button(t("Open in YFull", "פתח ב־YFull")) { openLink("yfull") }), weighted())
            links.addView(compact(button(t("Open in FTDNA Discover", "פתח ב־FTDNA Discover")) { openLink("ftdna") }), weighted())
            panel.addView(links)
            cladeView = TextView(this@MainActivity).apply {
                textSize = 26f; setTypeface(null, Typeface.BOLD); setTextColor(green); textDirection = View.TEXT_DIRECTION_LTR
            }
            headlineView = TextView(this@MainActivity).apply { textSize = 17f; setTypeface(null, Typeface.BOLD) }
            // כמו במחשב: שורה ירוקה כשהווריאנטים תומכים בענף, אזהרה אדומה רק כשיש סתירה ממשית, והערות קצרות
            evidenceView = TextView(this@MainActivity).apply { textSize = 14f; setTypeface(null, Typeface.BOLD); setTextColor(green) }
            warningView = TextView(this@MainActivity).apply { textSize = 14f; setTypeface(null, Typeface.BOLD); setTextColor(Color.RED) }
            briefView = TextView(this@MainActivity).apply { textSize = 13f; setTextColor(Color.DKGRAY) }
            infoView = TextView(this@MainActivity).apply { textSize = 13f }
            ageView = TextView(this@MainActivity).apply { textSize = 13f; setTextColor(Color.DKGRAY) }
            qualityView = TextView(this@MainActivity).apply { textSize = 13f }
            panel.addView(cladeView); panel.addView(ageView); panel.addView(headlineView); panel.addView(evidenceView); panel.addView(warningView)
            panel.addView(qualityView); panel.addView(briefView); panel.addView(infoView)
            // כמו במחשב: לשוניות פנימיות מתחת לתוצאה - "פירוט (למומחים)" ו"ענפים מועמדים (למומחים)"
            val tabs = LinearLayout(this@MainActivity).apply { orientation = LinearLayout.HORIZONTAL }
            detailTabs.clear()
            listOf(t("Details (for experts)", "פירוט (למומחים)"), t("Candidate branches (experts)", "ענפים מועמדים (למומחים)"))
                .forEachIndexed { i, n -> button(n) { showDetailTab(i) }.also { detailTabs.add(it); tabs.addView(it) } }
            panel.addView(HorizontalScrollView(this@MainActivity).apply { addView(tabs) })
            // כל הפרטים: טקסט רגיל (לא מונוספייס) ובכיוון של השפה - הפרטים כתובים בעברית כשהאפליקציה בעברית
            bodyView = TextView(this@MainActivity).apply {
                textSize = 14f; setTextIsSelectable(true)
                setPadding(dp(4), dp(8), dp(4), dp(40)); textDirection = View.TEXT_DIRECTION_LOCALE
            }
            bodyScroll = ScrollView(this@MainActivity).apply { addView(bodyView) }
            panel.addView(bodyScroll, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f))
            last?.let { show(it) }
            return panel
        }

        private fun run(wait: String, call: () -> String, done: (JSONObject) -> Unit) =
            runPython(wait, call, { py.callAttr("progress").toString() }, done = done)

        fun clear(note: String = "") {
            last = null
            noYNote = note
            source = ""
            cladeView.text = ""; headlineView.text = ""; bodyView.text = ""
            evidenceView.text = ""; warningView.text = ""; briefView.text = ""
            ageView.text = ""; showQuality(qualityView, null)
            infoView.text = note; infoView.setTextColor(Color.RED)
            try { py.callAttr("clear_file") } catch (e: Throwable) {}
        }

        fun analyzeFile(path: String, ref: String, sample: String, then: (() -> Unit)? = null) {
            clear()
            source = sourceName(path)
            run(t("Y-DNA: analyzing ... (a BAM file, or the first time with each reference, can take a few minutes)",
                  "Y-DNA: מנתח ... (קובץ BAM, או הפעם הראשונה עם כל רפרנס, יכולים לקחת כמה דקות)"),
                { py.callAttr("analyze_file", filesDirPath(), lang, path, ref, sample).toString() }) { r ->
                when {
                    !r.optBoolean("ok") -> error(r)
                    r.optBoolean("need_ref") -> askRef { analyzeFile(path, it, sample, then) }
                    r.has("need_sample") -> {
                        val names = r.getJSONArray("need_sample")
                        val list = Array(names.length()) { names.getString(it) }
                        AlertDialog.Builder(this@MainActivity)
                            .setTitle(t("Several samples in the file - choose one", "יש בקובץ כמה דגימות - בחר אחת"))
                            .setItems(list) { _, k -> analyzeFile(path, ref, list[k], then) }.show()
                    }
                    else -> { show(r); then?.invoke() }
                }
            }
        }

        private fun askRef(then: (String) -> Unit) {
            AlertDialog.Builder(this@MainActivity)
                .setTitle(t("Reference", "רפרנס"))
                .setMessage(t("The reference was not detected automatically. Which reference?", "הרפרנס לא זוהה אוטומטית. איזה רפרנס?"))
                .setPositiveButton("hg38") { _, _ -> then("hg38") }
                .setNegativeButton("hg19") { _, _ -> then("hg19") }
                .setNeutralButton(t("Cancel", "ביטול"), null).show()
        }

        fun typeSnps() {
            val edit = EditText(this@MainActivity).apply {
                minLines = 3; gravity = Gravity.TOP; textDirection = View.TEXT_DIRECTION_LTR; hint = "M172+, L24+"
            }
            limitInput(edit, "snps")
            AlertDialog.Builder(this@MainActivity)
                .setTitle(t("Positive SNPs", "ווריאנטים חיוביים"))
                .setMessage(t("Positive SNPs, separated by commas or spaces. A minus (-) marks a negative SNP.",
                              "ווריאנטים חיוביים, מופרדים בפסיקים או ברווחים. מינוס (-) מסמן ווריאנט שלילי."))
                .setView(edit)
                .setPositiveButton(t("Find branch", "מצא ענף")) { _, _ -> analyzeSnps(edit.text.toString()) }
                .setNegativeButton(t("Cancel", "ביטול"), null).show()
        }

        fun analyzeSnps(snps: String) {
            clear()
            source = TYPED
            run(t("Y-DNA: finding the branch ...", "Y-DNA: מחפש את הענף ..."),
                { py.callAttr("analyze_snps", filesDirPath(), lang, snps).toString() }) { r ->
                if (!r.optBoolean("ok")) error(r) else show(r)
            }
        }

        /** הענפים המועמדים לפי הציון (במקום "התוצאה הבאה"): בחירה בענף מציגה אותו כתוצאה */
        fun candidatesDialog() {
            val list = try { JSONArray(py.callAttr("candidates").toString()) } catch (e: Throwable) { JSONArray() }
            if (list.length() == 0) { toast(t("No result yet", "אין עדיין תוצאה")); return }
            val current = (last?.optInt("index") ?: 1) - 1
            val items = Array(list.length()) { k ->
                val c = list.getJSONArray(k)
                "${k + 1}. ${c.getString(0)}   (score ${c.getString(1)})" + if (k == current) "   ◀" else ""
            }
            AlertDialog.Builder(this@MainActivity)
                .setTitle(t("Candidate branches, by score (experts)", "ענפים מועמדים לפי ציון (למומחים)"))
                .setItems(items) { _, k ->
                    run(t("Showing the branch ...", "מציג את הענף ..."), { py.callAttr("result_at", lang, k).toString() }) { r ->
                        if (!r.optBoolean("ok")) error(r) else show(r)
                    }
                }
                .setNegativeButton(t("Close", "סגור"), null).show()
        }

        fun relabel(then: () -> Unit) {
            if (last == null) { then(); return }
            run(t("Ready.", "מוכן."), { py.callAttr("current_result", lang).toString() }) { r ->
                if (r.optBoolean("ok")) show(r)
                then()
            }
        }

        private fun show(r: JSONObject) {
            last = r
            noYNote = if (r.optBoolean("female")) r.optString("text") else ""
            cladeView.text = r.optString("clade")
            headlineView.text = ""  // הקבוצה היהודית: בלשונית "שושלות יהודיות", כמו במחשב
            headlineView.visibility = View.GONE
            headlineView.setTextColor(when (r.optString("category")) {
                "in" -> green
                "maybe" -> Color.rgb(230, 120, 0)
                "old" -> Color.rgb(192, 88, 0)
                else -> Color.rgb(31, 79, 160)
            })
            evidenceView.text = r.optString("evidence")
            warningView.text = r.optString("warning")
            // שורה ריקה לא תופסת מקום
            for (v in listOf(evidenceView, warningView)) v.visibility = if (v.text.isNullOrEmpty()) View.GONE else View.VISIBLE
            warningView.setTextColor(if (r.optString("warning_level") == "orange") Color.rgb(192, 88, 0) else Color.RED)
            // כמו במחשב: "כנראה גם ענף צעיר יותר" (BAM בכיסוי נמוך) לפני ההסבר הקצר
            briefView.text = listOf(r.optString("deeper"), r.optString("brief")).filter { it.isNotEmpty() }.joinToString("\n")
            briefView.visibility = if (briefView.text.isNullOrEmpty()) View.GONE else View.VISIBLE
            ageView.text = ageText(r.optString("formed"), r.optString("tmrca"), false)
            showQuality(qualityView, r.optJSONArray("quality"))
            val count = r.optInt("count")
            infoView.text = if (count > 1 && (r.optBoolean("has_tie") || r.optInt("index") > 1))
                t("Branch ${r.optInt("index")} of $count candidates", "ענף ${r.optInt("index")} מתוך $count מועמדים") +
                (if (r.optBoolean("has_tie")) t("  -  another branch has the same score! (Tools -> candidate branches)",
                                                "  -  לענף נוסף יש אותו ציון! (כלים -> ענפים מועמדים)") else "")
                else ""
            infoView.setTextColor(if (r.optBoolean("has_tie")) Color.RED else Color.DKGRAY)
            status(t("Y-DNA: done.", "Y-DNA: הסתיים."), Color.rgb(0, 120, 0))
            showDetailTab(0)
        }

        /** 0: הפירוט (כמו "כל הפרטים" במחשב, מסודר בפרקים), 1: כל הענפים שחזרו מ-yclade */
        fun showDetailTab(i: Int) {
            detailTab = i
            detailTabs.forEachIndexed { k, b -> b.setTypeface(null, if (k == i) Typeface.BOLD else Typeface.NORMAL) }
            val r = last ?: return
            if (i == 0) {
                val file = r.optString("file")
                bodyView.typeface = Typeface.DEFAULT; bodyView.textSize = 14f
                bodyView.text = r.optString("text") + if (file.isNotEmpty()) "\n\n$file" else ""
            } else {
                bodyView.typeface = Typeface.MONOSPACE; bodyView.textSize = 11f
                bodyView.text = r.optString("candidates_text")
            }
            bodyScroll.scrollTo(0, 0)
        }

        /** קישור לענף. כשהשליליים לא מסכימים עם הענף הראשון מוצג הענף המשותף, ושואלים אם לפתוח גם את שתי האפשרויות */
        private fun openLink(kind: String) {
            val r = last ?: return
            val main = r.optString(kind).ifEmpty { if (kind == "ab") "https://jewishdna.net/index.html" else "" }
            openUrl(main)
            val alts = r.optJSONArray("alternatives") ?: return
            val urls = (0 until alts.length()).map { alts.getJSONObject(it) }
                .map { it.optString("name") to it.optString(kind) }.filter { it.second.isNotEmpty() && it.second != main }
            if (urls.isEmpty()) return
            AlertDialog.Builder(this@MainActivity)
                .setTitle(t("Two possibilities", "שתי אפשרויות"))
                .setMessage(t("Opened the common branch. Open also the two possibilities?\n", "נפתח הענף המשותף. לפתוח גם את שתי האפשרויות?\n") +
                            urls.joinToString("\n") { it.first })
                .setPositiveButton(t("Open", "פתח")) { _, _ -> urls.forEach { openUrl(it.second) } }
                .setNegativeButton(t("No", "לא"), null).show()
        }

        private fun error(r: JSONObject) {
            status(t("Y-DNA: error", "Y-DNA: שגיאה"), Color.RED)
            bodyView.text = r.optString("error")
        }
    }

    // =====================================================================================
    // חלק mtDNA
    // =====================================================================================
    private val mt = MtPart()

    inner class MtPart {
        private val py get() = Python.getInstance().getModule("mtda_android")
        private lateinit var resultView: TextView
        private lateinit var maybeView: TextView
        private lateinit var infoView: TextView
        private lateinit var bodyView: TextView
        private lateinit var bodyScroll: ScrollView
        private lateinit var ageView: TextView
        private lateinit var qualityView: TextView
        private val tabButtons = mutableListOf<Button>()
        private var last: JSONObject? = null
        private var lastInput: Triple<List<String>, String, String>? = null
        private var tab = 0
        var source = ""   // מאיפה התוצאה: שם הקובץ (וכמה קבצים), או TYPED
        fun result() = last

        fun build(): LinearLayout {
            val panel = LinearLayout(this@MainActivity).apply { orientation = LinearLayout.VERTICAL }
            val links = LinearLayout(this@MainActivity).apply { orientation = LinearLayout.HORIZONTAL }
            links.addView(compact(button(t("Open in YFull MTree", "פתח ב־YFull MTree")) { openUrl(last?.optString("yfull").orEmpty()) }), weighted())
            links.addView(compact(button(t("Open in FTDNA Discover", "פתח ב־FTDNA Discover")) { openUrl(last?.optString("ftdna").orEmpty()) }), weighted())
            panel.addView(links)
            resultView = TextView(this@MainActivity).apply { textSize = 26f; setTypeface(null, Typeface.BOLD); setTextColor(green) }
            maybeView = TextView(this@MainActivity).apply { textSize = 15f; setTypeface(null, Typeface.BOLD); setTextColor(Color.rgb(31, 79, 160)) }
            infoView = TextView(this@MainActivity).apply { textSize = 13f }
            ageView = TextView(this@MainActivity).apply { textSize = 13f; setTextColor(Color.DKGRAY) }
            qualityView = TextView(this@MainActivity).apply { textSize = 13f }
            panel.addView(resultView); panel.addView(ageView); panel.addView(maybeView); panel.addView(qualityView); panel.addView(infoView)
            val tabs = LinearLayout(this@MainActivity).apply { orientation = LinearLayout.HORIZONTAL }
            tabButtons.clear()
            // הלשוניות של המחשב, באותו סדר; טבלת הענפים המועמדים (למומחים) בסוף
            listOf(t("Summary", "תקציר"), t("Details (for experts)", "פירוט (למומחים)"), t("Sample mutations", "המוטציות בדגימה"),
                   t("Branch population", "אוכלוסיית הענף"), t("Your sequence", "הרצף שלך"),
                   t("Candidate branches (experts)", "ענפים מועמדים (למומחים)")).forEachIndexed { i, n ->
                button(n) { showTab(i) }.also { tabButtons.add(it); tabs.addView(it) }
            }
            panel.addView(HorizontalScrollView(this@MainActivity).apply { addView(tabs) })
            bodyView = TextView(this@MainActivity).apply {
                textSize = 15f; setTextIsSelectable(true); setPadding(dp(4), dp(4), dp(4), dp(40))
                textDirection = if (he) View.TEXT_DIRECTION_RTL else View.TEXT_DIRECTION_LTR
            }
            bodyScroll = ScrollView(this@MainActivity).apply { addView(bodyView) }
            panel.addView(bodyScroll, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f))
            last?.let { show(it) }
            return panel
        }

        fun export(kind: String) = saveText { py.callAttr("export", kind, lang).toString() }

        fun clear() {
            last = null
            lastInput = null
            source = ""
            for (view in listOf(resultView, maybeView, infoView, bodyView, ageView)) view.text = ""
            showQuality(qualityView, null)
        }

        /** קבצים (כמה AB1 של אותה בדיקה מותר). VCF: שואלים אם הוא מרצף מלא */
        fun open(paths: List<String>, then: (() -> Unit)? = null) {
            if (paths.size == 1 && Regex("\\.vcf(\\.gz)?$", RegexOption.IGNORE_CASE).containsMatchIn(paths[0])) {
                AlertDialog.Builder(this@MainActivity)
                    .setTitle("VCF")
                    .setMessage(t("mtDNA: is this VCF from a FULL mitochondrial sequence (whole genome / full mtDNA test)?\n\nYes = every position not in the file is like rCRS\nNo = only the positions in the file are known",
                                  "mtDNA: האם קובץ ה-VCF הזה הוא מרצף מיטוכונדריאלי מלא (גנום שלם / בדיקת mtDNA מלאה)?\n\nכן = כל מיקום שלא בקובץ זהה ל-rCRS\nלא = ידועים רק המיקומים שבקובץ"))
                    .setPositiveButton(t("Yes", "כן")) { _, _ -> analyze(paths, "", "full", then) }
                    .setNegativeButton(t("No", "לא")) { _, _ -> analyze(paths, "", "listed", then) }
                    .show()
            } else analyze(paths, "", "", then)
        }

        fun manualInput() {
            val box = LinearLayout(this@MainActivity).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(16), dp(8), dp(16), 0) }
            box.addView(TextView(this@MainActivity).apply {
                text = t("Mutations relative to rCRS, e.g. 73G 263G 16519C - or paste a DNA sequence.",
                         "מוטציות ביחס ל-rCRS, לדוגמה 73G 263G 16519C - או הדבק רצף DNA.")
            })
            val edit = EditText(this@MainActivity).apply { minLines = 3; gravity = Gravity.TOP; textDirection = View.TEXT_DIRECTION_LTR }
            limitInput(edit, "mutations")
            box.addView(edit)
            box.addView(TextView(this@MainActivity).apply {
                text = t("What was tested? (this changes the result a lot)", "מה נבדק? (זה משנה מאוד את התוצאה)")
                setTypeface(null, Typeface.BOLD)
            })
            // כמו במחשב: רק המיקומים שברשימה / רצף מלא / טווחים שהמשתמש כותב (עם כפתורים לטווחים הנפוצים)
            val group = RadioGroup(this@MainActivity)
            listOf(t("Only the positions in my list (everything else is unknown)  - the safe choice",
                     "רק המיקומים שברשימה שלי (כל השאר לא ידוע)  - הבחירה הבטוחה"),
                   t("The FULL mitochondrial sequence (every position not in the list is like rCRS)",
                     "רצף מיטוכונדריאלי מלא (כל מיקום שלא ברשימה זהה ל-rCRS)"),
                   t("These ranges (inside them, positions not in the list are like rCRS):",
                     "הטווחים האלה (בתוכם, מיקום שלא ברשימה זהה ל-rCRS):"))
                .forEachIndexed { i, label -> group.addView(RadioButton(this@MainActivity).apply { id = 100 + i; text = label }) }
            group.check(100)
            box.addView(group)
            val ranges = EditText(this@MainActivity).apply {
                hint = "16024-16383, 57-372"; textDirection = View.TEXT_DIRECTION_LTR; isSingleLine = true
                setOnFocusChangeListener { _, focused -> if (focused) group.check(102) }
            }
            limitInput(ranges, "ranges")
            box.addView(ranges)
            val presets = LinearLayout(this@MainActivity).apply { orientation = LinearLayout.HORIZONTAL }
            for ((name, value) in listOf("HVR1" to "16024-16383", "HVR2" to "57-372", "HVR1+HVR2" to "16024-16383,57-372",
                                         t("control region", "אזור הבקרה") to "16024-16569,1-576")) {
                presets.addView(compact(button(name) { ranges.setText(value); group.check(102) }), weighted())
            }
            box.addView(presets)
            AlertDialog.Builder(this@MainActivity)
                .setTitle(t("Type mutations", "הקלדת מוטציות"))
                .setView(ScrollView(this@MainActivity).apply { addView(box) })
                .setPositiveButton(t("Find haplogroup", "מצא הפלוגרופ")) { _, _ ->
                    // קלט חדש: אין בו Y, והתוצאה של Y מהקובץ הקודם (אולי של אדם אחר) נמחקת
                    y.clear(t("Typed mutations have only mtDNA, so there is no paternal line.",
                              "במוטציות שהוקלדו יש רק mtDNA, ולכן אין בהן את הקו האבהי."))
                    val coverage = when (group.checkedRadioButtonId) {
                        101 -> "full"
                        102 -> ranges.text.toString().trim().ifEmpty { "listed" }
                        else -> "listed"
                    }
                    analyze(emptyList(), edit.text.toString(), coverage)
                }
                .setNegativeButton(t("Cancel", "ביטול"), null).show()
        }

        fun analyze(paths: List<String>, mutations: String, coverage: String, then: (() -> Unit)? = null) {
            lastInput = Triple(paths, mutations, coverage)
            last = null
            source = if (paths.isEmpty()) TYPED else sourceName(paths[0]) + (if (paths.size > 1) " (+${paths.size - 1})" else "")
            resultView.text = ""; maybeView.text = ""; infoView.text = ""; bodyView.text = ""; ageView.text = ""
            showQuality(qualityView, null)
            runPython(t("mtDNA: calculating ... (may take a while for a BAM file)", "mtDNA: מחשב ... (בקובץ BAM זה יכול לקחת זמן)"),
                { py.callAttr("analyze", filesDirPath(), lang, JSONArray(paths).toString(), mutations, coverage).toString() }) { r ->
                show(r)
                then?.invoke()
            }
        }

        fun relabel(then: (() -> Unit)? = null) {
            val li = lastInput
            if (li == null) then?.invoke() else analyze(li.first, li.second, li.third, then)
        }

        private fun show(r: JSONObject) {
            if (!r.optBoolean("ok")) {
                status(t("mtDNA: error", "mtDNA: שגיאה"), Color.RED)
                bodyView.text = r.optString("error")
                last = null
                return
            }
            last = r
            resultView.text = r.optString("safe")
            maybeView.text = r.optString("maybe")
            ageView.text = ageText(r.optString("formed"), r.optString("tmrca"), true)
            showQuality(qualityView, r.optJSONArray("quality"))
            infoView.text = t("Sample: ", "דגימה: ") + r.optString("sample") + "   |   YFull MTree " + r.optString("tree")
            status(t("mtDNA: done.", "mtDNA: הסתיים."), Color.rgb(0, 120, 0))
            showTab(intent.getIntExtra("test_tab", 0))
        }

        fun showTab(i: Int) {
            tab = i
            tabButtons.forEachIndexed { k, b -> b.setTypeface(null, if (k == i) Typeface.BOLD else Typeface.NORMAL) }
            val r = last ?: return
            bodyView.typeface = Typeface.DEFAULT
            bodyView.textSize = 15f
            when (i) {
                0 -> bodyView.text = spans(r.getJSONArray("summary"))
                // בעברית - הגופן הרגיל (כמו Arial במחשב): בגופן קבוע-רוחב שורה מעורבת עברית-אנגלית "קופצת"
                1 -> { bodyView.typeface = if (he) Typeface.DEFAULT else Typeface.MONOSPACE; bodyView.textSize = 11f; bodyView.text = r.optString("details") }
                2 -> { bodyView.typeface = if (he) Typeface.DEFAULT else Typeface.MONOSPACE; bodyView.textSize = 12f; bodyView.text = r.optString("mutations") }
                3 -> bodyView.text = spans(r.getJSONArray("population"))
                4 -> bodyView.text = spans(r.getJSONArray("own"))
                5 -> {
                    val c = r.getJSONArray("candidates")
                    val sb = StringBuilder(t("Candidate branches, by score (for experts)\n\n", "ענפים מועמדים לפי ציון (למומחים)\n\n"))
                    for (k in 0 until c.length()) {
                        val x = c.getJSONArray(k)
                        sb.append("${k + 1}. ${x.getString(0)}   ${x.getString(1)}   ${x.getString(2)}\n")
                    }
                    bodyView.typeface = Typeface.MONOSPACE; bodyView.textSize = 13f
                    bodyView.text = sb.toString()
                }
            }
            bodyScroll.scrollTo(0, 0)
        }

        /** רשימה של (טקסט, סגנון) מ-mtda_core - לטקסט צבעוני */
        private fun spans(arr: JSONArray): CharSequence {
            val sb = SpannableStringBuilder()
            val orange = Color.rgb(192, 88, 0)
            for (k in 0 until arr.length()) {
                val x = arr.getJSONArray(k)
                val start = sb.length
                sb.append(x.getString(0))
                val end = sb.length
                fun span(o: Any) = sb.setSpan(o, start, end, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
                when (x.optString(1)) {
                    "title" -> { span(StyleSpan(Typeface.BOLD)); span(RelativeSizeSpan(1.6f)); span(ForegroundColorSpan(green)) }
                    "title_s" -> { span(StyleSpan(Typeface.BOLD)); span(RelativeSizeSpan(1.2f)); span(ForegroundColorSpan(green)) }
                    "maybe" -> { span(StyleSpan(Typeface.BOLD)); span(ForegroundColorSpan(Color.rgb(230, 120, 0))) }
                    "warn" -> { span(StyleSpan(Typeface.BOLD)); span(ForegroundColorSpan(Color.RED)) }
                    "caution" -> span(ForegroundColorSpan(orange))
                    "caution_b" -> { span(StyleSpan(Typeface.BOLD)); span(ForegroundColorSpan(orange)) }
                    "head" -> { span(StyleSpan(Typeface.BOLD)); span(UnderlineSpan()) }
                    "good" -> span(ForegroundColorSpan(green))
                    "good_b" -> { span(StyleSpan(Typeface.BOLD)); span(ForegroundColorSpan(green)) }
                    "hint" -> { span(StyleSpan(Typeface.BOLD)); span(ForegroundColorSpan(Color.rgb(31, 79, 160))) }
                }
            }
            return sb
        }
    }

    // =====================================================================================
    // חיפוש בעץ - כמו הלשונית במחשב: קו אבהי או אימהי, מוטציה / מיקום / ענף, ומה בקובץ הפתוח.
    // הקוד המשותף: yda_core.y_search_lookup (דרך yda_android.search) ו-mtda_core.mt_search_lookup
    // =====================================================================================
    private val search = SearchPart()

    inner class SearchPart {
        private var line = "y"
        private var build = ""        // hg38 / hg19 למיקום שמוקלד (קו אבהי). ריק: לפי הקובץ הפתוח
        private var lastText = ""
        private var lastLinks = JSONArray()
        private var pathOpen = false
        private val orange = Color.rgb(230, 120, 0)
        private val blue = Color.rgb(31, 79, 160)

        fun open(query: String = "", startLine: String = "") {
            if (startLine.isNotEmpty()) line = startLine
            val box = LinearLayout(this@MainActivity).apply {
                orientation = LinearLayout.VERTICAL; setPadding(dp(14), dp(8), dp(14), 0)
                layoutDirection = if (he) View.LAYOUT_DIRECTION_RTL else View.LAYOUT_DIRECTION_LTR
            }
            fun note(text: String, size: Float = 13f, color: Int = Color.DKGRAY) = TextView(this@MainActivity).apply {
                this.text = text; textSize = size; setTextColor(color)
                textDirection = if (he) View.TEXT_DIRECTION_RTL else View.TEXT_DIRECTION_LTR
            }
            box.addView(note(t("Which branch does a mutation belong to, is it a Jewish branch, and - if a file is open - do you have it. Works without a DNA file too.",
                               "לאיזה ענף שייכת מוטציה, האם זה ענף יהודי, ואם פתוח קובץ – האם יש לך אותה. עובד גם בלי קובץ דנ״א.")))
            val lines = RadioGroup(this@MainActivity).apply { orientation = RadioGroup.HORIZONTAL }
            lines.addView(RadioButton(this@MainActivity).apply { id = 201; text = t("Paternal (Y-DNA)", "אבהי (Y-DNA)") })
            lines.addView(RadioButton(this@MainActivity).apply { id = 202; text = t("Maternal (mtDNA)", "אימהי (mtDNA)") })
            box.addView(lines)
            // רק לקו האבהי: מיקום שמוקלד - לפי איזה רפרנס (ברירת המחדל: של הקובץ הפתוח). במיטו יש מערכת מיקומים אחת
            val builds = RadioGroup(this@MainActivity).apply { orientation = RadioGroup.HORIZONTAL }
            builds.addView(note(t("A position is on: ", "מיקום שמוקלד הוא לפי: ")))
            builds.addView(RadioButton(this@MainActivity).apply { id = 211; text = "hg38" })
            builds.addView(RadioButton(this@MainActivity).apply { id = 212; text = "hg19" })
            box.addView(builds)
            val edit = EditText(this@MainActivity).apply {
                isSingleLine = true; textDirection = View.TEXT_DIRECTION_LTR; setText(query)
                imeOptions = android.view.inputmethod.EditorInfo.IME_ACTION_SEARCH
            }
            limitInput(edit, "search")
            box.addView(edit)
            val hint = note("", 12f)
            box.addView(hint)
            val searchButton = button(t("Search", "חפש")) {}.apply { setTypeface(null, Typeface.BOLD) }
            box.addView(searchButton, LinearLayout.LayoutParams(LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT))
            val linksRow = LinearLayout(this@MainActivity).apply { orientation = LinearLayout.HORIZONTAL }
            box.addView(HorizontalScrollView(this@MainActivity).apply { addView(linksRow) })
            val result = TextView(this@MainActivity).apply {
                textSize = 14f; setTextIsSelectable(true); setPadding(0, dp(6), 0, dp(20))
                textDirection = if (he) View.TEXT_DIRECTION_RTL else View.TEXT_DIRECTION_LTR
                movementMethod = android.text.method.LinkMovementMethod.getInstance()
            }
            box.addView(result)

            fun lineChanged() {
                val y = line == "y"
                hint.text = if (y) t("A mutation, a position or a branch, for example: Y3088 · J-FT245638 · J-L283\n" +
                                     "Several Y branches separated by commas: their most recent common ancestor",
                                     "מוטציה, מיקום או ענף, למשל: Y3088 · J-FT245638 · J-L283\nכמה ענפי Y מופרדים בפסיק: האב המשותף האחרון שלהם")
                            else t("A mutation, a position or a branch, for example: T8286C · 16519 · K1a · H1b2a",
                                   "מוטציה, מיקום או ענף, למשל: T8286C · 16519 · K1a · H1b2a")
                builds.visibility = if (y) View.VISIBLE else View.GONE
            }
            lines.check(if (line == "y") 201 else 202)
            if (build.isEmpty()) build = try {
                Python.getInstance().getModule("yda_android").callAttr("file_build").toString()
            } catch (e: Throwable) { "" }.ifEmpty { "hg38" }
            builds.check(if (build == "hg19") 212 else 211)
            lines.setOnCheckedChangeListener { _, id -> line = if (id == 201) "y" else "mt"; lineChanged() }
            builds.setOnCheckedChangeListener { _, id -> build = if (id == 212) "hg19" else "hg38" }
            lineChanged()

            fun doSearch() {
                val q = edit.text.toString().trim()
                if (q.isEmpty()) return
                val forLine = line
                runPython(t("Searching ...", "מחפש ..."), call = {
                    if (forLine == "y") Python.getInstance().getModule("yda_android").callAttr("search", filesDirPath(), lang, q, build).toString()
                    else Python.getInstance().getModule("mtda_android").callAttr("search", filesDirPath(), lang, q).toString()
                }, progress = { if (forLine == "y") Python.getInstance().getModule("yda_android").callAttr("progress").toString() else "" }) { r ->
                    if (!r.optBoolean("ok")) {
                        status(t("Search: error", "חיפוש: שגיאה"), Color.RED)
                        result.text = r.optString("error"); linksRow.removeAllViews()
                        return@runPython
                    }
                    status(t("Search done.", "החיפוש הסתיים."), Color.rgb(0, 120, 0))
                    lastText = r.optString("text"); lastLinks = r.optJSONArray("links") ?: JSONArray(); pathOpen = false
                    render(result, linksRow)
                }
            }
            searchButton.setOnClickListener { doSearch() }
            searchFor = { name -> edit.setText(name); doSearch() }
            edit.setOnEditorActionListener { _, _, _ -> doSearch(); true }
            if (lastText.isNotEmpty() && query.isEmpty()) render(result, linksRow)
            AlertDialog.Builder(this@MainActivity).setTitle(t("Search the tree", "חיפוש בעץ"))
                .setView(ScrollView(this@MainActivity).apply { addView(box) })
                .setPositiveButton(t("Close", "סגור"), null).show()
            if (query.isNotEmpty()) doSearch()
        }

        /** חיפוש של שם מוצע (הכפתור "כן, חפש ...") - נקבע כשהמסך נפתח */
        private var searchFor: ((String) -> Unit)? = null

        /** הטקסט בצבעים כמו במחשב. המסלול בעץ מקופל - לחיצה על "▸" פותחת / סוגרת */
        private fun render(view: TextView, linksRow: LinearLayout) {
            val sb = SpannableStringBuilder()
            for (row in lastText.split("\n")) {
                if (row.startsWith("  ›") && !pathOpen) continue
                val start = sb.length
                sb.append(row).append("\n")
                val end = sb.length
                fun span(o: Any) = sb.setSpan(o, start, end, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
                when {
                    row.startsWith("■") || (!row.startsWith("✓") && !row.startsWith("?") &&
                        (" מגדירה את הענף " in row || " defines the branch " in row)) ->
                        { span(StyleSpan(Typeface.BOLD)); span(ForegroundColorSpan(blue)); span(RelativeSizeSpan(1.1f)) }
                    row.startsWith("✓") || row.startsWith("בקובץ שלך: ✓") || row.startsWith("In your file: ✓") ->
                        { span(StyleSpan(Typeface.BOLD)); span(ForegroundColorSpan(green)) }
                    row.startsWith("?") || row.startsWith("בקובץ שלך: ✗") || row.startsWith("In your file: ✗") ->
                        { span(StyleSpan(Typeface.BOLD)); span(ForegroundColorSpan(orange)) }
                    row.startsWith("▸") -> {
                        span(ForegroundColorSpan(blue)); span(UnderlineSpan())
                        span(object : android.text.style.ClickableSpan() {
                            override fun onClick(widget: View) { pathOpen = !pathOpen; render(view, linksRow) }
                        })
                    }
                    row.startsWith("  ›") -> span(ForegroundColorSpan(Color.DKGRAY))
                    row.startsWith("   (") -> span(ForegroundColorSpan(Color.GRAY))
                }
            }
            view.text = sb
            linksRow.removeAllViews()
            for (k in 0 until lastLinks.length()) {
                val l = lastLinks.getJSONArray(k)
                val url = l.getString(1)
                // "search:..." - הצעה לחפש שם אחר (למשל כשנראה שנפלה טעות באות), ולא כתובת באינטרנט
                linksRow.addView(button(l.getString(0)) {
                    if (url.startsWith("search:")) searchFor?.invoke(url.removePrefix("search:")) else openUrl(url)
                })
            }
        }
    }

    // =====================================================================================
    // התוצאות שלי - כמו במחשב: שני הקווים זה לצד זה, ומאיזה קובץ כל תוצאה
    // =====================================================================================
    private val home = HomePart()

    inner class HomePart {
        private val orange = Color.rgb(192, 88, 0)
        private val blue = Color.rgb(31, 79, 160)

        private fun label(parent: LinearLayout, text: String, size: Float = 14f, bold: Boolean = false,
                          color: Int = Color.BLACK, ltr: Boolean = false) {
            if (text.isEmpty()) return
            parent.addView(TextView(this@MainActivity).apply {
                this.text = text; textSize = size; setTextColor(color); gravity = Gravity.CENTER_HORIZONTAL
                if (bold) setTypeface(null, Typeface.BOLD)
                textDirection = if (ltr) View.TEXT_DIRECTION_LTR else if (he) View.TEXT_DIRECTION_RTL else View.TEXT_DIRECTION_LTR
                setPadding(dp(4), dp(3), dp(4), dp(3))
            }, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT))
        }

        private fun sourceText(src: String) = when (src) {
            "" -> ""
            TYPED -> t("Source: typed by you", "מקור: הוקלד על ידך")
            else -> t("File: ", "קובץ: ") + src
        }

        /** כרטיס של קו אחד: הענף, שורה קצרה, איכות הנתונים, המקור, וכפתור "לכל הפרטים" */
        private fun card(parent: LinearLayout, title: String, name: String, text: String, textColor: Int,
                         quality: JSONArray?, src: String, noData: String, details: () -> Unit) {
            val c = LinearLayout(this@MainActivity).apply {
                orientation = LinearLayout.VERTICAL; setPadding(dp(6), dp(10), dp(6), dp(10))
                setBackgroundColor(Color.rgb(245, 247, 250))
            }
            parent.addView(c, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f).apply {
                marginStart = dp(4); marginEnd = dp(4)
            })
            label(c, title, 14f, true, Color.DKGRAY)
            when {
                name.isNotEmpty() -> {
                    label(c, name, 22f, true, green, ltr = true)
                    label(c, text, 13f, true, textColor)
                    if (quality != null && quality.length() == 2)
                        label(c, quality.getString(1), 12f, false, qualityColor(quality.getString(0)))
                    label(c, sourceText(src), 12f, false, Color.DKGRAY)
                    c.addView(button(t("All details", "לכל הפרטים")) { details() },
                        LinearLayout.LayoutParams(LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT).apply {
                            gravity = Gravity.CENTER_HORIZONTAL
                        })
                }
                noData.isNotEmpty() -> { label(c, noData, 14f, true, orange); label(c, sourceText(src), 12f, false, Color.DKGRAY) }
                else -> label(c, t("No result", "אין תוצאה"), 14f, false, Color.DKGRAY)
            }
        }

        fun render() {
            val box = LinearLayout(this@MainActivity).apply {
                orientation = LinearLayout.VERTICAL; setPadding(dp(4), dp(8), dp(4), dp(40))
                layoutDirection = if (he) View.LAYOUT_DIRECTION_RTL else View.LAYOUT_DIRECTION_LTR
            }
            homePanel.removeAllViews()
            homePanel.addView(box)
            val yr = y.result()
            val yName = yr?.optString("clade").orEmpty()
            val mr = mt.result()
            val mName = mr?.optString("safe").orEmpty()
            if (yName.isEmpty() && mName.isEmpty() && y.noYNote.isEmpty()) {  // עוד לא נפתח קובץ: מסך פתיחה
                label(box, t("Welcome to Y-mt DNA Analyzer", "ברוכים הבאים ל־Y-mt DNA Analyzer"), 20f, true, blue)
                label(box, t("Find your branch on the direct paternal line (Y-DNA) and the direct maternal line (mtDNA), " +
                             "from the DNA file of a testing company.",
                             "מציאת הענף שלך בקו האבהי הישיר (Y-DNA) ובקו האימהי הישיר (mtDNA), מתוך קובץ הדנ״א של חברת הבדיקה."), 15f)
                box.addView(button(t("Open DNA file", "פתח קובץ דנ״א")) { pick(REQ_OPEN_BOTH) }.apply {
                    setTypeface(null, Typeface.BOLD)
                }, LinearLayout.LayoutParams(LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT).apply {
                    gravity = Gravity.CENTER_HORIZONTAL; topMargin = dp(8); bottomMargin = dp(8)
                })
                label(box, t("BAM, CRAM, VCF, raw files of 23andMe / FTDNA / MyHeritage / Ancestry, AB1, FASTA",
                             "BAM, CRAM, VCF, קבצים גולמיים של 23andMe / FTDNA / MyHeritage / Ancestry, AB1, FASTA"), 13f, false, Color.DKGRAY)
                box.addView(button(t("Only want to check a mutation or a branch? Search the tree", "רוצה רק לבדוק מוטציה או ענף? חיפוש בעץ")) {
                    search.open()
                }, LinearLayout.LayoutParams(LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT).apply {
                    gravity = Gravity.CENTER_HORIZONTAL; bottomMargin = dp(8)
                })
                label(box, t("Everything is calculated on the phone. Nothing from your DNA file is sent anywhere.",
                             "הכל מחושב בטלפון. שום מידע מקובץ הדנ״א שלך לא נשלח לשום מקום."), 14f, true, green)
                return
            }
            label(box, t("Your results", "התוצאות שלך"), 18f, true, blue)
            val cards = LinearLayout(this@MainActivity).apply { orientation = LinearLayout.HORIZONTAL }
            box.addView(cards)
            // הקו האבהי ראשון: משמאל באנגלית, מימין בעברית (כיוון המסך)
            val warn = yr?.optString("warning").orEmpty()
            card(cards, t("Paternal line · Y-DNA", "הקו האבהי · Y-DNA"), yName,
                 warn.ifEmpty { yr?.optString("evidence").orEmpty() }, if (warn.isNotEmpty()) orange else green,
                 yr?.optJSONArray("quality"), y.source, y.noYNote) { showLine(0) }
            card(cards, t("Maternal line · mtDNA", "הקו האימהי · mtDNA"), mName, mr?.optString("maybe").orEmpty(), blue,
                 mr?.optJSONArray("quality"), mt.source, "") { showLine(1) }
            // אזהרה כתומה כשהקווים ממקורות שונים (כמו בפס שבראש החלון במחשב)
            if (y.source.isNotEmpty() && mt.source.isNotEmpty() && y.source != mt.source && yName.isNotEmpty() && mName.isNotEmpty())
                label(box, t("Note: the two lines are from different sources (maybe of different people).",
                             "שים לב: שני הקווים ממקורות שונים (אולי של אנשים שונים)."), 13f, true, orange)
            label(box, t("Estimates only, according to the YFull trees published so far (a newer tree may give a younger branch). " +
                         "See Help for what the result means.",
                         "הערכה בלבד, לפי העצים של YFull שפורסמו עד עכשיו (בעץ חדש יותר ייתכן ענף צעיר יותר). מה המשמעות של התוצאה: ראה עזרה."),
                  12f, false, Color.DKGRAY)
        }
    }

    // =====================================================================================
    // שושלות יהודיות - כמו הלשונית במחשב: הקו האבהי, הקו האימהי, וענפי כוהנים ולוויים
    // =====================================================================================
    private val jewish = JewishPart()

    inner class JewishPart {
        private val AB_SITE = "https://jewishdna.net/index.html"
        private val MB_SITE = "https://jewishdna.net/Mtdna.html"
        private val KL_SITE = "https://sgbmzm.github.io/leveitavotam/"
        private val orange = Color.rgb(192, 88, 0)
        private lateinit var box: LinearLayout

        private fun label(parent: LinearLayout, text: String, size: Float = 14f, bold: Boolean = false, color: Int = Color.BLACK) {
            if (text.isEmpty()) return
            parent.addView(TextView(this@MainActivity).apply {
                this.text = text; textSize = size; setTextColor(color); setTextIsSelectable(true)
                if (bold) setTypeface(null, Typeface.BOLD)
                textDirection = if (he) View.TEXT_DIRECTION_RTL else View.TEXT_DIRECTION_LTR
                setPadding(0, dp(2), 0, dp(2))
            })
        }

        private fun section(title: String): LinearLayout {
            label(box, title, 15f, true, Color.rgb(31, 79, 160))
            val f = LinearLayout(this@MainActivity).apply {
                orientation = LinearLayout.VERTICAL; setPadding(dp(10), dp(4), dp(10), dp(10))
                setBackgroundColor(Color.rgb(245, 245, 245))
            }
            box.addView(f, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT).apply {
                bottomMargin = dp(12)
            })
            return f
        }

        private fun stateColor(state: String) = when (state) {
            "in" -> green; "maybe" -> orange; "unknown" -> orange; else -> Color.DKGRAY
        }

        private fun stateLine(f: LinearLayout, state: String, headline: String) {
            val icon = when (state) { "in" -> "✓ "; "maybe" -> "? "; "unknown" -> "⚠ "; else -> "" }
            label(f, icon + headline, 16f, true, stateColor(state))
        }

        /** כפתורים + "פרטים נוספים (למומחים)" שנפתחים כאן, בתוך המסגרת */
        private fun buttons(f: LinearLayout, items: List<Pair<String, () -> Unit>>, technical: String = "") {
            val row = LinearLayout(this@MainActivity).apply { orientation = LinearLayout.HORIZONTAL }
            items.forEach { (text, action) -> row.addView(button(text) { action() }) }
            val details = LinearLayout(this@MainActivity).apply { orientation = LinearLayout.VERTICAL; visibility = View.GONE }
            if (technical.isNotBlank()) {
                label(details, t("Why this is not certain: your branch is an estimate (less certain in a low-quality file); the group is built from those who tested and joined; and DNA shows only one biological line out of thousands of ancestors. An estimate only, not proof of ancestry.",
                                 "למה זה לא ודאי: הענף שלך הוא הערכה (בקובץ באיכות נמוכה – פחות ודאי); הקבוצה נבנית ממי שנבדק והצטרף; והדנ״א מראה רק קו ביולוגי אחד מתוך אלפי אבות קדמונים. זו הערכה בלבד, לא הוכחה למוצא."),
                      12f, false, Color.DKGRAY)
                label(details, technical, 13f)
                val more = t("More details (experts)", "פרטים נוספים (למומחים)")
                val less = t("Hide the details", "הסתר את הפרטים")
                row.addView(button(more) {}.apply {
                    setOnClickListener {
                        val open = details.visibility != View.VISIBLE
                        details.visibility = if (open) View.VISIBLE else View.GONE
                        text = if (open) less else more
                    }
                })
            }
            if (row.childCount > 0) f.addView(HorizontalScrollView(this@MainActivity).apply { addView(row) })
            f.addView(details)
        }

        fun render() {
            box = LinearLayout(this@MainActivity).apply {
                orientation = LinearLayout.VERTICAL; setPadding(dp(4), dp(8), dp(4), dp(40))
                layoutDirection = if (he) View.LAYOUT_DIRECTION_RTL else View.LAYOUT_DIRECTION_LTR
            }
            jewPanel.removeAllViews()
            jewPanel.addView(box)
            label(box, t("Information on relevant Jewish lineages", "מידע על שושלות יהודיות רלוונטיות"), 18f, true, Color.rgb(31, 79, 160))
            val yr = y.result()
            val yName = yr?.optString("clade").orEmpty().trimEnd('*')
            val mr = mt.result()
            val mName = mr?.optString("safe").orEmpty()
            if (yName.isEmpty() && mName.isEmpty() && y.noYNote.isEmpty()) {
                label(box, t("After you open a DNA file, this tab shows the Jewish groups related to your branches, and whether your branch is in a Kohen or Levite branch.",
                             "אחרי שתפתח קובץ דנ״א, יופיעו כאן הקבוצות היהודיות שקשורות לענפים שלך, והאם הענף שלך נמצא בענף של כוהנים או לוויים."),
                      14f, false, Color.DKGRAY)
                return
            }
            val noY = t("This file has no Y-DNA, so there is no information on the paternal line.", "בקובץ הזה אין Y-DNA, ולכן אין מידע על הקו האבהי.")
            val notYet = t("No result yet on the paternal line.", "עוד אין תוצאה בקו האבהי.")

            // הקו האבהי
            var f = section(t("Paternal line · Avotaynu groups (JewishDNA)", "הקו האבהי · קבוצות אבותינו (JewishDNA)"))
            val g = yr?.optJSONObject("group")
            when {
                yName.isEmpty() -> label(f, if (y.noYNote.isNotEmpty()) noY else notYet, 14f, false, Color.DKGRAY)
                g == null || !g.optBoolean("available") -> {
                    label(f, t("The paternal-line groups can be checked on the JewishDNA site.", "את קבוצות הקו האבהי אפשר לבדוק באתר JewishDNA."))
                    label(f, t("Your branch, to search on the site: ", "הענף שלך, לחיפוש באתר: ") + yName, 13f, false, Color.DKGRAY)
                    buttons(f, listOf(t("Paternal groups on JewishDNA", "קבוצות הקו האבהי באתר JewishDNA") to { openUrl(AB_SITE) }))
                }
                else -> {
                    val state = g.optString("state")
                    stateLine(f, state, g.optString("headline"))
                    label(f, g.optString("meaning"))
                    val link = g.optString("link")
                    val items = when {
                        link.isNotEmpty() -> listOf(t("Open the group on JewishDNA", "פתח את הקבוצה באתר JewishDNA") to { openUrl(link) })
                        state == "unknown" -> listOf(t("The groups on JewishDNA", "הקבוצות באתר JewishDNA") to { openUrl(AB_SITE) })
                        else -> emptyList()
                    }
                    buttons(f, items, g.optString("technical"))
                }
            }

            // הקו האימהי
            f = section(t("Maternal line · maternal groups (JewishDNA)", "הקו האימהי · קבוצות אמותינו (JewishDNA)"))
            val mg = mr?.optJSONObject("group")
            when {
                mName.isEmpty() -> label(f, t("No result yet on the maternal line.", "עוד אין תוצאה בקו האימהי."), 14f, false, Color.DKGRAY)
                mg == null || !mg.optBoolean("available") -> {
                    label(f, t("The maternal-line groups can be checked on the JewishDNA site.", "את קבוצות הקו האימהי אפשר לבדוק באתר JewishDNA."))
                    label(f, t("Your branch, to search on the site: ", "הענף שלך, לחיפוש באתר: ") + mName, 13f, false, Color.DKGRAY)
                    buttons(f, listOf(t("Maternal groups on JewishDNA", "קבוצות הקו האימהי באתר JewishDNA") to { openUrl(MB_SITE) }))
                }
                else -> {
                    val state = mg.optString("state")
                    label(f, t("Your branch: ", "הענף שלך: ") + mName, 13f, false, Color.DKGRAY)
                    stateLine(f, state, mg.optString("headline"))
                    label(f, mg.optString("meaning"))
                    val items = when {
                        state == "in" || state == "maybe" -> listOf(t("Open the group on JewishDNA", "פתח את הקבוצה באתר JewishDNA") to { openUrl(MB_SITE) })
                        state == "unknown" && !mg.optBoolean("too_partial") -> listOf(t("The groups on JewishDNA", "הקבוצות באתר JewishDNA") to { openUrl(MB_SITE) })
                        else -> emptyList()
                    }
                    buttons(f, items, mg.optString("technical"))
                }
            }

            // ענפי כוהנים ולוויים
            f = section(t("Kohen and Levite branches (Leveitavotam)", "ענפי כוהנים ולוויים (לבית אבותם)"))
            val k = yr?.optJSONObject("kohen")
            when {
                yName.isEmpty() && y.noYNote.isNotEmpty() -> label(f, noY, 14f, false, Color.DKGRAY)
                yName.isEmpty() -> label(f, notYet, 14f, false, Color.DKGRAY)
                k == null || k.optString("state") == "none" -> {
                    label(f, t("Your branch is not in one of the Kohen and Levite branches listed on the 'Leveitavotam' site.",
                               "הענף שלך לא נמצא באחד מענפי הכוהנים והלוויים שמופיעים באתר 'לבית אבותם'."))
                    buttons(f, listOf(t("Open Leveitavotam", "פתח את 'לבית אבותם'") to { openUrl(KL_SITE) }))
                }
                else -> {
                    stateLine(f, k.optString("state"), k.optString("headline"))
                    label(f, k.optString("ids"), 15f, true)
                    label(f, k.optString("details"), 13f, false, Color.DKGRAY)
                    buttons(f, listOf(t("Open Leveitavotam", "פתח את 'לבית אבותם'") to { openUrl(KL_SITE) }))
                }
            }
            label(box, t("Genetic information on the direct lines only. It does not determine lineage or status.",
                         "מידע גנטי על הקווים הישירים בלבד. הוא אינו קובע יחוס או מעמד."), 12f, false, Color.DKGRAY)
        }
    }
}
