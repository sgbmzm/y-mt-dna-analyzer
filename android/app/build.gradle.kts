plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("com.chaquo.python")
}

android {
    namespace = "com.sgbmzm.ymtdna"
    compileSdk = 35
    defaultConfig {
        applicationId = "com.sgbmzm.ymtdna"
        minSdk = 24
        targetSdk = 35
        versionCode = (System.getenv("GITHUB_RUN_NUMBER") ?: "1").toInt()
        versionName = Regex("APP_VERSION = \"([^\"]+)\"").find(file("../../app_version.py").readText())!!.groupValues[1]
        ndk { abiFilters += listOf("arm64-v8a", "armeabi-v7a", "x86_64") }
    }
    signingConfigs {
        // מפתח פשוט (debug) שנשמר במאגר, כדי שכל בנייה תהיה חתומה באותו מפתח ואפשר יהיה לעדכן את האפליקציה
        // בטלפון בלי למחוק אותה. לחנות Google Play יהיה צריך מפתח אמיתי שנשמר כסוד - לא את זה
        getByName("debug") {
            storeFile = file("../debug.keystore")
            storePassword = "android"
            keyAlias = "androiddebugkey"
            keyPassword = "android"
        }
    }
    buildTypes {
        getByName("release") {
            isMinifyEnabled = false
            signingConfig = signingConfigs.getByName("debug")
        }
    }
    packaging { jniLibs.useLegacyPackaging = true }
    sourceSets {
        getByName("main") {
            assets.srcDirs("build/generated/app_assets")
        }
    }
    // קבצי ה-gz כבר דחוסים (ושמם מקבל סיומת dat.) - לא לדחוס שוב
    androidResources { noCompress += listOf("dat") }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
}

chaquopy {
    defaultConfig {
        version = "3.11"
        pip {
            install("platformdirs")
            install("networkx")
            install("yclade")
        }
    }
    sourceSets {
        getByName("main") {
            srcDir("src/main/python")
            srcDir("build/generated/app_python")
        }
    }
}

// הקוד המשותף (yda_core.py, mtda_core.py) והקבצים הדרושים נלקחים מהתיקייה הראשית של הפרויקט - יש רק עותק אחד שלהם.
// את Msnps_hg38.vcf.gz (גדול) תהליך הבנייה מוריד לתיקייה required_files לפני הבנייה
val copyCore by tasks.registering(Copy::class) {
    from("../../yda_core.py", "../../mtda_core.py", "../../app_version.py", "../../cram_import.py", "../../help_content.py",
         "../../input_limits.py")
    into("build/generated/app_python")
}
val copyData by tasks.registering(Copy::class) {
    from("../../required_files") {
        include("yda_yfull_tree.json", "yda_yfull_tree_version.txt", "Msnps_hg19.vcf.gz", "Msnps_hg38.vcf.gz",
                "mtda_mtree.json", "mtda_mtree_version.txt", "mtda_population_summary.csv", "kohanim_leviim.csv",
                "openy_bridge.tsv.gz")
    }
    // כלי האריזה של אנדרואיד פותח קבצי gz. ומוחק את הסיומת. לכן מוסיפים להם סיומת dat., והאפליקציה מורידה אותה בהעתקה
    rename("(.*\\.gz)$", "$1.dat")
    into("build/generated/app_assets/required_files")
}
val copyCramReferences by tasks.registering(Copy::class) {
    from("../../cram_assets/ref")
    into("build/generated/app_assets/cram_ref")
}
// נוסח הרישיונות של samtools ו-HTSlib (נוצר בבניית samtools) - מוצג מ"אודות"
val copyLicenses by tasks.registering(Copy::class) {
    from("../../cram_assets/licenses")
    into("build/generated/app_assets/licenses")
}
tasks.named("preBuild") { dependsOn(copyCore, copyData, copyCramReferences, copyLicenses) }
// המשימות של Chaquopy שאוספות את קבצי הפייתון - רק אחרי ההעתקה
tasks.matching { it.name.contains("Python") }.configureEach { if (name != "copyCore") dependsOn(copyCore) }
