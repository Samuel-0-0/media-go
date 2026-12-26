package {{APP_ID}}

import android.annotation.SuppressLint
import android.content.Context
import android.content.Intent
import android.content.pm.ActivityInfo
import android.graphics.Color
import android.net.Uri
import android.net.http.SslError
import android.os.Build
import android.os.Bundle
import android.view.Gravity
import android.view.KeyEvent
import android.view.View
import android.view.ViewGroup
import android.view.WindowInsets
import android.view.WindowInsetsController
import android.webkit.CookieManager
import android.webkit.SslErrorHandler
import android.webkit.WebChromeClient
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Button
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.TextView
import androidx.activity.OnBackPressedCallback
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat

class MainActivity : AppCompatActivity() {

    private lateinit var rootContainer: FrameLayout
    private lateinit var webView: WebView
    private lateinit var errorOverlay: LinearLayout
    private lateinit var errorDetailText: TextView

    private var customView: View? = null
    private var customViewCallback: WebChromeClient.CustomViewCallback? = null

    private val prefs by lazy {
        getSharedPreferences("mediago_client_prefs", Context.MODE_PRIVATE)
    }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        rootContainer = FrameLayout(this).apply {
            setBackgroundColor(Color.parseColor("#0B0D12"))
        }
        webView = WebView(this).apply {
            layoutParams = FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT
            )
            setBackgroundColor(Color.parseColor("#0B0D12"))
        }
        errorOverlay = buildErrorOverlay()

        rootContainer.addView(webView)
        rootContainer.addView(errorOverlay)
        setContentView(rootContainer)

        configureWebView(webView)
        registerBackHandler()

        if (AppConfig.KEEP_AUDIO_ALIVE) {
            startKeepAliveService()
        }

        loadActiveServer()
    }

    override fun onResume() {
        super.onResume()
        webView.onResume()
        webView.resumeTimers()
    }

    override fun onPause() {
        // Keep WebView timers alive when background audio keep-alive is enabled
        if (!AppConfig.KEEP_AUDIO_ALIVE) {
            webView.onPause()
        }
        super.onPause()
    }

    override fun onKeyLongPress(keyCode: Int, event: KeyEvent?): Boolean {
        if (keyCode == KeyEvent.KEYCODE_BACK && AppConfig.ALLOW_RUNTIME_URL_SWITCH) {
            showUrlSwitchDialog()
            return true
        }
        return super.onKeyLongPress(keyCode, event)
    }

    override fun onDestroy() {
        exitFullscreen()
        if (AppConfig.KEEP_AUDIO_ALIVE) {
            stopService(Intent(this, MediaPlaybackService::class.java))
        }
        webView.destroy()
        super.onDestroy()
    }

    private fun startKeepAliveService() {
        try {
            val intent = Intent(this, MediaPlaybackService::class.java)
            ContextCompat.startForegroundService(this, intent)
        } catch (_: Exception) {
            // Gracefully ignore if OS restricts background foreground-service launch
        }
    }

    private fun getActiveServerUrl(): String {
        if (!AppConfig.ALLOW_RUNTIME_URL_SWITCH) {
            return AppConfig.DEFAULT_SERVER_URL
        }
        val saved = prefs.getString(PREF_SERVER_URL, null)?.trim()
        return if (!saved.isNullOrEmpty()) saved else AppConfig.DEFAULT_SERVER_URL
    }

    private fun getActiveServerHost(): String {
        return Uri.parse(getActiveServerUrl()).host?.lowercase() ?: AppConfig.DEFAULT_SERVER_HOST.lowercase()
    }

    private fun loadActiveServer() {
        errorOverlay.visibility = View.GONE
        webView.loadUrl(getActiveServerUrl())
    }

    @SuppressLint("SetJavaScriptEnabled")
    private fun configureWebView(view: WebView) {
        CookieManager.getInstance().setAcceptCookie(true)
        CookieManager.getInstance().setAcceptThirdPartyCookies(view, true)

        view.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            databaseEnabled = true
            mediaPlaybackRequiresUserGesture = false
            allowFileAccess = true
            useWideViewPort = true
            loadWithOverviewMode = true
            builtInZoomControls = false
            displayZoomControls = false
            mixedContentMode = WebSettings.MIXED_CONTENT_COMPATIBILITY_MODE
            cacheMode = WebSettings.LOAD_DEFAULT
        }

        view.webViewClient = object : WebViewClient() {
            override fun onReceivedSslError(
                view: WebView?,
                handler: SslErrorHandler?,
                error: SslError?
            ) {
                val errHost = error?.url?.let { Uri.parse(it).host?.lowercase() }
                val allowedHost = getActiveServerHost()
                if (AppConfig.ALLOW_INSECURE_TLS && !errHost.isNullOrEmpty() && errHost == allowedHost) {
                    handler?.proceed()
                } else {
                    handler?.cancel()
                }
            }

            override fun onReceivedError(
                view: WebView?,
                request: WebResourceRequest?,
                error: WebResourceError?
            ) {
                if (request?.isForMainFrame == true) {
                    val desc = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
                        error?.description?.toString() ?: "网络连接失败"
                    } else {
                        "网络连接失败"
                    }
                    runOnUiThread {
                        errorDetailText.text = "无法连接到 ${getActiveServerUrl()}\n原因: $desc"
                        errorOverlay.visibility = View.VISIBLE
                    }
                }
            }

            override fun onPageFinished(view: WebView?, url: String?) {
                super.onPageFinished(view, url)
                if (url != null && url != "about:blank") {
                    CookieManager.getInstance().flush()
                }
            }
        }

        view.webChromeClient = object : WebChromeClient() {
            override fun onShowCustomView(view: View?, callback: CustomViewCallback?) {
                if (!AppConfig.FULLSCREEN_VIDEO || view == null) {
                    callback?.onCustomViewHidden()
                    return
                }
                if (customView != null) {
                    callback?.onCustomViewHidden()
                    return
                }
                customView = view
                customViewCallback = callback
                rootContainer.addView(
                    view,
                    FrameLayout.LayoutParams(
                        ViewGroup.LayoutParams.MATCH_PARENT,
                        ViewGroup.LayoutParams.MATCH_PARENT
                    )
                )
                webView.visibility = View.GONE
                requestedOrientation = ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE
                setImmersiveMode(true)
            }

            override fun onHideCustomView() {
                exitFullscreen()
            }
        }
    }

    private fun exitFullscreen() {
        customView?.let {
            rootContainer.removeView(it)
            customView = null
        }
        customViewCallback?.onCustomViewHidden()
        customViewCallback = null
        webView.visibility = View.VISIBLE
        requestedOrientation = ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED
        setImmersiveMode(false)
    }

    private fun setImmersiveMode(enabled: Boolean) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            val controller = window.insetsController ?: return
            if (enabled) {
                controller.hide(WindowInsets.Type.statusBars() or WindowInsets.Type.navigationBars())
                controller.systemBarsBehavior = WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
            } else {
                controller.show(WindowInsets.Type.statusBars() or WindowInsets.Type.navigationBars())
            }
        } else {
            @Suppress("DEPRECATION")
            window.decorView.systemUiVisibility = if (enabled) {
                (View.SYSTEM_UI_FLAG_FULLSCREEN
                    or View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                    or View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY)
            } else {
                View.SYSTEM_UI_FLAG_VISIBLE
            }
        }
    }

    private fun registerBackHandler() {
        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                when {
                    customView != null -> exitFullscreen()
                    webView.canGoBack() -> webView.goBack()
                    else -> finish()
                }
            }
        })
    }

    private fun buildErrorOverlay(): LinearLayout {
        val container = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
            setPadding(64, 64, 64, 64)
            setBackgroundColor(Color.parseColor("#0B0D12"))
            visibility = View.GONE
        }
        val title = TextView(this).apply {
            text = "${AppConfig.APP_NAME} 连接失败"
            textSize = 20f
            setTextColor(Color.WHITE)
            gravity = Gravity.CENTER
        }
        errorDetailText = TextView(this).apply {
            textSize = 14f
            setTextColor(Color.parseColor("#98A2B3"))
            gravity = Gravity.CENTER
            setPadding(0, 24, 0, 48)
        }
        val retryBtn = Button(this).apply {
            text = "重新连接"
            setOnClickListener { loadActiveServer() }
        }
        container.addView(title)
        container.addView(errorDetailText)
        container.addView(retryBtn)

        if (AppConfig.ALLOW_RUNTIME_URL_SWITCH) {
            val switchBtn = Button(this).apply {
                text = "修改服务端地址"
                setOnClickListener { showUrlSwitchDialog() }
            }
            container.addView(switchBtn)
        }
        return container
    }

    private fun showUrlSwitchDialog() {
        val input = EditText(this).apply {
            setText(getActiveServerUrl())
            hint = "https://192.168.88.27"
            setSingleLine(true)
        }
        AlertDialog.Builder(this)
            .setTitle("切换服务端地址")
            .setView(input)
            .setPositiveButton("保存并连接") { _, _ ->
                var nextUrl = input.text.toString().trim()
                if (nextUrl.isNotEmpty()) {
                    if (!nextUrl.startsWith("http://") && !nextUrl.startsWith("https://")) {
                        nextUrl = "https://$nextUrl"
                    }
                    prefs.edit().putString(PREF_SERVER_URL, nextUrl.trimEnd('/')).apply()
                    loadActiveServer()
                }
            }
            .setNeutralButton("恢复默认") { _, _ ->
                prefs.edit().remove(PREF_SERVER_URL).apply()
                loadActiveServer()
            }
            .setNegativeButton("取消", null)
            .show()
    }

    companion object {
        private const val PREF_SERVER_URL = "custom_server_url"
    }
}
