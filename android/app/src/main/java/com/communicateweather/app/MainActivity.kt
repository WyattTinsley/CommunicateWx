package com.communicateweather.app

import android.Manifest.permission
import android.annotation.SuppressLint
import android.appwidget.AppWidgetManager
import android.content.ActivityNotFoundException
import android.content.ComponentName
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import android.webkit.JavascriptInterface
import android.webkit.MimeTypeMap
import android.webkit.RenderProcessGoneDetail
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.FrameLayout
import androidx.activity.ComponentActivity
import androidx.activity.OnBackPressedCallback
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.browser.customtabs.CustomTabsIntent
import androidx.core.view.ViewCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import org.json.JSONObject
import java.io.IOException

/** Shows the phone app packed in assets/www and gives it the Android parts a web page can't use. The iPhone's twin is ios/App/Web.swift. */
class MainActivity : ComponentActivity() {
    private companion object {
        const val SITE = "https://communicatewx.com"
        const val APP = "/_app/"   // answered from the packed files, so the page has the website's own address and the map server accepts it
        const val HOME = "$SITE${APP}index.html"
    }

    private lateinit var box: FrameLayout
    private lateinit var web: WebView
    @Volatile private var insets = "0,0"
    private var wantsPlace: ((Boolean) -> Unit)? = null
    private var wantsNotes: ((Boolean) -> Unit)? = null
    private var wantsFile: ValueCallback<Array<Uri>>? = null
    private var saving: Pair<Int, String>? = null

    private val askPlace = registerForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { got ->
        wantsPlace?.invoke(got.values.any { it })
        wantsPlace = null
    }
    private val askNotes = registerForActivityResult(ActivityResultContracts.RequestPermission()) { yes ->
        wantsNotes?.invoke(yes)
        wantsNotes = null
    }
    private val openFile = registerForActivityResult(ActivityResultContracts.GetContent()) { uri ->
        wantsFile?.onReceiveValue(uri?.let { arrayOf(it) })
        wantsFile = null
    }
    private val saveFile = registerForActivityResult(ActivityResultContracts.CreateDocument("application/json")) { uri ->
        val (id, text) = saving ?: return@registerForActivityResult
        saving = null
        if (uri == null) return@registerForActivityResult reply(id, true)   // the person closed the save screen
        reply(id, runCatching { contentResolver.openOutputStream(uri, "wt")!!.use { it.write(text.toByteArray()) } }.isSuccess)
    }

    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        enableEdgeToEdge()
        if (Build.VERSION.SDK_INT >= 29) window.isNavigationBarContrastEnforced = false
        box = FrameLayout(this)
        setContentView(box)
        ViewCompat.setOnApplyWindowInsetsListener(box) { v, all ->
            val bars = all.getInsets(WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.displayCutout())
            val keys = all.getInsets(WindowInsetsCompat.Type.ime()).bottom
            v.setPadding(bars.left, 0, bars.right, keys)
            val px = resources.displayMetrics.density
            insets = "${bars.top / px},${if (keys > 0) 0f else bars.bottom / px}"
            js("window.cwxInsets&&cwxInsets($insets)")
            WindowInsetsCompat.CONSUMED
        }
        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                web.evaluateJavascript("window.cwxBack?cwxBack():false") { if (it != "true") finish() }
            }
        })
        start()
    }

    @SuppressLint("SetJavaScriptEnabled")
    private fun start() {
        WebView.setWebContentsDebuggingEnabled(BuildConfig.DEBUG)
        web = WebView(this).apply {
            setBackgroundColor(Color.rgb(10, 27, 48))
            overScrollMode = WebView.OVER_SCROLL_NEVER
            settings.javaScriptEnabled = true
            settings.domStorageEnabled = true
            settings.allowFileAccess = false
            settings.allowContentAccess = false
            settings.setGeolocationEnabled(false)   // the page asks Locator.kt instead
            settings.setSupportMultipleWindows(true)   // target=_blank links come to onCreateWindow
            settings.textZoom = (resources.configuration.fontScale * 100).toInt().coerceIn(85, 130)   // bigger than this breaks the layout
            addJavascriptInterface(Bridge(), "Android")
            webViewClient = Pages()
            webChromeClient = Chrome()
        }
        box.removeAllViews()
        box.addView(web, FrameLayout.LayoutParams(-1, -1))
        web.loadUrl(HOME)
    }

    override fun onPause() { super.onPause(); web.onPause() }
    override fun onResume() { super.onResume(); web.onResume() }
    override fun onDestroy() { box.removeAllViews(); web.destroy(); super.onDestroy() }

    private fun js(code: String) { if (::web.isInitialized) web.evaluateJavascript(code, null) }
    private fun reply(id: Int, good: Boolean, value: String = "null") = js("window.cwxReply&&cwxReply($id,$good,$value)")
    private fun has(p: String) = checkSelfPermission(p) == PackageManager.PERMISSION_GRANTED

    /** Only the packed page can reach this: every link opens outside the app, and the page's own rules allow no frames and no outside scripts. */
    private inner class Bridge {
        @JavascriptInterface fun insets() = insets
        @JavascriptInterface fun ask(what: String, value: String, id: Int) = runOnUiThread { if (!isDestroyed) answer(what, value, id) }
    }

    private fun answer(what: String, value: String, id: Int) {
        when (what) {
            "gps" -> withPlace { yes ->
                if (!yes) reply(id, false) else Locator.find(this) { p -> reply(id, p != null, p?.let { "[${it.latitude},${it.longitude}]" } ?: "null") }
            }
            "share" -> {
                startActivity(Intent.createChooser(Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, value), null))
                reply(id, true)
            }
            "file" -> {   // a backup: {n: file name, t: its text}
                val o = JSONObject(value)
                saving = id to o.getString("t")
                try { saveFile.launch(o.getString("n")) } catch (e: ActivityNotFoundException) { saving = null; reply(id, false) }
            }
            "timer" -> withNotes { yes -> reply(id, yes && Timers.start(this, JSONObject(value))) }
            "timers" -> { Timers.tidy(this, value.split("\n")); reply(id, true) }   // ids still in force, one per line
            "town" -> {
                if (Town.save(this, value)) WidgetJob.run(this)
                reply(id, true)
            }
            "widget" -> {
                val all = getSystemService(AppWidgetManager::class.java)
                reply(id, all.isRequestPinAppWidgetSupported && all.requestPinAppWidget(ComponentName(this, TownWidget::class.java), null, null))
            }
            "phone-settings" -> {
                startActivity(Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE, packageName))
                reply(id, true)
            }
            "bar" -> {   // the status bar's icons, then the bottom bar's: "light" or "dark"
                val (top, bottom) = value.split(" ")
                WindowCompat.getInsetsController(window, box).run {
                    isAppearanceLightStatusBars = top == "dark"
                    isAppearanceLightNavigationBars = bottom == "dark"
                }
                reply(id, true)
            }
            else -> reply(id, false)
        }
    }

    private fun withPlace(then: (Boolean) -> Unit) {
        if (has(permission.ACCESS_COARSE_LOCATION)) return then(true)
        wantsPlace = then
        askPlace.launch(arrayOf(permission.ACCESS_COARSE_LOCATION))   // Google allows exact location only where an app truly needs it, and names weather as one that does not
    }

    private fun withNotes(then: (Boolean) -> Unit) {
        if (Build.VERSION.SDK_INT < 33 || has(permission.POST_NOTIFICATIONS)) return then(true)
        wantsNotes = then
        askNotes.launch(permission.POST_NOTIFICATIONS)
    }

    private inner class Pages : WebViewClient() {
        override fun shouldInterceptRequest(v: WebView, r: WebResourceRequest): WebResourceResponse? {
            if (r.url.scheme != "https" || r.url.host != "communicatewx.com" || r.url.path?.startsWith(APP) != true) return null
            val file = r.url.path!!.removePrefix(APP)
            return try {
                val type = when (val end = file.substringAfterLast('.')) {
                    "js" -> "text/javascript"
                    "woff2" -> "font/woff2"
                    else -> MimeTypeMap.getSingleton().getMimeTypeFromExtension(end) ?: "application/octet-stream"
                }
                WebResourceResponse(type, if (type.startsWith("text/")) "utf-8" else null, assets.open("www/$file"))
            } catch (e: IOException) {
                WebResourceResponse("text/plain", "utf-8", 404, "Not found", emptyMap(), "".byteInputStream())
            }
        }

        // Every link leaves the packed app: website pages (snow.html and so on) open from communicatewx.com, on top of the app.
        override fun shouldOverrideUrlLoading(v: WebView, r: WebResourceRequest): Boolean {
            if (r.url.toString().substringBefore('#') == HOME) return false
            open(r.url)
            return true
        }

        // Android can close the page's process to free memory while the app is in the background.
        override fun onRenderProcessGone(v: WebView, d: RenderProcessGoneDetail): Boolean {
            box.removeAllViews()
            v.destroy()
            start()
            return true
        }
    }

    private inner class Chrome : WebChromeClient() {
        override fun onShowFileChooser(v: WebView, done: ValueCallback<Array<Uri>>, p: FileChooserParams): Boolean {
            wantsFile?.onReceiveValue(null)
            wantsFile = done
            return try { openFile.launch("*/*"); true } catch (e: ActivityNotFoundException) { wantsFile = null; false }   // many phones don't know .json as a type
        }

        // A target=_blank link: a throwaway view only finds out where it goes.
        override fun onCreateWindow(v: WebView, dialog: Boolean, byTap: Boolean, result: android.os.Message): Boolean {
            val probe = WebView(this@MainActivity)
            probe.webViewClient = object : WebViewClient() {
                override fun shouldOverrideUrlLoading(w: WebView, r: WebResourceRequest): Boolean {
                    open(r.url)
                    w.post { w.destroy() }
                    return true
                }
            }
            (result.obj as WebView.WebViewTransport).webView = probe
            result.sendToTarget()
            return true
        }
    }

    private fun open(url: Uri) {
        try {
            if (url.scheme == "mailto") return startActivity(Intent(Intent.ACTION_SENDTO, url))
            if (url.scheme != "https") return
            val real = if (url.host == "communicatewx.com" && url.path?.startsWith(APP) == true) Uri.parse(SITE + "/" + url.toString().substringAfter(APP)) else url
            CustomTabsIntent.Builder().setShowTitle(true).build().launchUrl(this, real)
        } catch (e: ActivityNotFoundException) {
            js("window.cwxToast&&cwxToast('No app on this phone can open that')")
        }
    }
}
