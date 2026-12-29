package com.jarvis.personalassistant

import android.Manifest
import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.speech.RecognitionListener
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer
import android.speech.tts.TextToSpeech
import android.webkit.JavascriptInterface
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Toast
import org.json.JSONObject
import java.util.Locale

class MainActivity : Activity(), TextToSpeech.OnInitListener {
    private lateinit var webView: WebView
    private var speechRecognizer: SpeechRecognizer? = null
    private var tts: TextToSpeech? = null
    private var fileCallback: ValueCallback<Array<Uri>>? = null
    private val microphoneRequest = 4101
    private val fileRequest = 4102
    private var waitingForSpeechPermission = false

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.statusBarColor = android.graphics.Color.rgb(17, 28, 46)
        window.navigationBarColor = android.graphics.Color.rgb(11, 18, 32)
        tts = TextToSpeech(this, this)
        webView = WebView(this)
        webView.settings.javaScriptEnabled = true
        webView.settings.domStorageEnabled = true
        webView.settings.allowFileAccess = false
        webView.settings.allowContentAccess = true
        webView.settings.javaScriptCanOpenWindowsAutomatically = false
        webView.settings.setSupportMultipleWindows(false)
        webView.webViewClient = object : WebViewClient() {
            private fun isLocalBackend(uri: Uri): Boolean =
                (uri.host == "127.0.0.1" || uri.host == "localhost") && uri.port == 8000

            override fun shouldOverrideUrlLoading(view: WebView?, request: WebResourceRequest?): Boolean {
                val uri = request?.url ?: return false
                if (isLocalBackend(uri)) return false
                return openExternal(uri)
            }

            @Suppress("DEPRECATION")
            override fun shouldOverrideUrlLoading(view: WebView?, url: String?): Boolean {
                if (url == null) return false
                val uri = Uri.parse(url)
                if (isLocalBackend(uri)) return false
                return openExternal(uri)
            }

            override fun onReceivedError(
                view: WebView?, request: WebResourceRequest?, error: android.webkit.WebResourceError?
            ) {
                if (request?.isForMainFrame == true) showBackendHelp()
            }
        }
        webView.webChromeClient = object : WebChromeClient() {
            override fun onShowFileChooser(
                webView: WebView?,
                filePathCallback: ValueCallback<Array<Uri>>?,
                fileChooserParams: FileChooserParams?
            ): Boolean {
                this@MainActivity.fileCallback?.onReceiveValue(null)
                this@MainActivity.fileCallback = filePathCallback
                val intent = Intent(Intent.ACTION_GET_CONTENT).apply {
                    addCategory(Intent.CATEGORY_OPENABLE)
                    type = fileChooserParams?.acceptTypes?.firstOrNull()?.takeIf { it.isNotBlank() } ?: "image/*"
                }
                return try {
                    startActivityForResult(Intent.createChooser(intent, "Choose image"), fileRequest)
                    true
                } catch (_: ActivityNotFoundException) {
                    this@MainActivity.fileCallback = null
                    false
                }
            }
        }
        webView.addJavascriptInterface(JarvisBridge(), "JarvisNative")
        setContentView(webView)
        webView.loadUrl("http://127.0.0.1:8000/")
    }

    private fun openExternal(uri: Uri): Boolean {
        return try {
            val intent = when (uri.scheme) {
                "tel" -> Intent(Intent.ACTION_DIAL, uri)
                "https", "http", "mailto" -> Intent(Intent.ACTION_VIEW, uri)
                else -> return true
            }
            startActivity(intent)
            true
        } catch (_: ActivityNotFoundException) {
            Toast.makeText(this, "Required app is not installed.", Toast.LENGTH_SHORT).show()
            true
        }
    }

    private fun showBackendHelp() {
        val html = """
            <html><meta name="viewport" content="width=device-width, initial-scale=1">
            <body style="background:#0b1220;color:#edf4ff;font-family:sans-serif;padding:24px">
            <h2>JARVIS backend is not running</h2>
            <p>Open Termux and run:</p>
            <pre style="background:#17263b;padding:14px;border-radius:10px">bash ~/PROJECT-JARVIS/scripts/start-termux.sh</pre>
            <p>Keep Termux running, then return here.</p>
            <button onclick="location.reload()" style="padding:12px">Retry connection</button>
            </body></html>
        """.trimIndent()
        webView.loadDataWithBaseURL(null, html, "text/html", "UTF-8", null)
    }

    fun startVoiceRecognition() {
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            waitingForSpeechPermission = true
            requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO), microphoneRequest)
            return
        }
        beginListening()
    }

    private fun beginListening() {
        if (!SpeechRecognizer.isRecognitionAvailable(this)) {
            sendSpeechResult("Voice recognition service is not available on this phone.")
            return
        }
        speechRecognizer?.destroy()
        speechRecognizer = SpeechRecognizer.createSpeechRecognizer(this)
        speechRecognizer?.setRecognitionListener(object : RecognitionListener {
            override fun onReadyForSpeech(params: Bundle?) { }
            override fun onBeginningOfSpeech() { }
            override fun onRmsChanged(rmsdB: Float) { }
            override fun onBufferReceived(buffer: ByteArray?) { }
            override fun onEndOfSpeech() { }
            override fun onError(error: Int) {
                val message = when (error) {
                    SpeechRecognizer.ERROR_NO_MATCH, SpeechRecognizer.ERROR_SPEECH_TIMEOUT ->
                        "Awaaz saaf samajh nahi aayi. Dobara boliye."
                    SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS ->
                        "Microphone permission allow karein."
                    SpeechRecognizer.ERROR_NETWORK, SpeechRecognizer.ERROR_NETWORK_TIMEOUT ->
                        "Voice service ke liye internet connection check karein."
                    else -> "Voice input fail hua. Dobara koshish karein."
                }
                runOnUiThread {
                    Toast.makeText(this@MainActivity, message, Toast.LENGTH_SHORT).show()
                }
            }
            override fun onResults(results: Bundle?) {
                val text = results?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)?.firstOrNull()
                if (!text.isNullOrBlank()) {
                    sendSpeechResult(text)
                } else {
                    runOnUiThread {
                        Toast.makeText(this@MainActivity, "Awaaz samajh nahi aayi. Dobara boliye.", Toast.LENGTH_SHORT).show()
                    }
                }
            }
            override fun onPartialResults(partialResults: Bundle?) { }
            override fun onEvent(eventType: Int, params: Bundle?) { }
        })
        val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
            putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            putExtra(RecognizerIntent.EXTRA_LANGUAGE, "hi-IN")
            putExtra(RecognizerIntent.EXTRA_LANGUAGE_PREFERENCE, "hi-IN")
            putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, false)
            // Android 14+ speech services may detect Hindi/English automatically.
            // Older or unsupported services safely keep the Hindi preference above.
            if (Build.VERSION.SDK_INT >= 34) {
                putExtra(RecognizerIntent.EXTRA_ENABLE_LANGUAGE_DETECTION, true)
                putStringArrayListExtra(
                    RecognizerIntent.EXTRA_LANGUAGE_DETECTION_ALLOWED_LANGUAGES,
                    arrayListOf("hi-IN", "en-IN")
                )
            }
        }
        speechRecognizer?.startListening(intent)
    }

    private fun sendSpeechResult(text: String) {
        val safe = JSONObject.quote(text)
        runOnUiThread { webView.evaluateJavascript("window.onJarvisSpeechResult && window.onJarvisSpeechResult($safe);", null) }
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == microphoneRequest && waitingForSpeechPermission) {
            waitingForSpeechPermission = false
            if (grantResults.isNotEmpty() && grantResults[0] == PackageManager.PERMISSION_GRANTED) beginListening()
            else Toast.makeText(this, "Microphone permission is needed for voice input.", Toast.LENGTH_LONG).show()
        }
    }

    override fun onInit(status: Int) {
        if (status == TextToSpeech.SUCCESS) {
            val result = tts?.setLanguage(Locale("hi", "IN")) ?: TextToSpeech.LANG_NOT_SUPPORTED
            if (result < TextToSpeech.LANG_AVAILABLE) tts?.language = Locale.getDefault()
        }
    }

    private inner class JarvisBridge {
        @JavascriptInterface fun startListening() { runOnUiThread { startVoiceRecognition() } }
        @JavascriptInterface fun speak(text: String) {
            runOnUiThread { tts?.speak(text.take(2500), TextToSpeech.QUEUE_FLUSH, null, "jarvis-utterance") }
        }
        @JavascriptInterface fun dial(number: String) {
            runOnUiThread {
                val cleaned = number.filter { it.isDigit() || it == '+' }
                if (cleaned.isNotBlank()) openExternal(Uri.parse("tel:$cleaned"))
            }
        }
        @JavascriptInterface fun shareWhatsApp(text: String) {
            runOnUiThread {
                val intent = Intent(Intent.ACTION_SEND).apply {
                    type = "text/plain"
                    putExtra(Intent.EXTRA_TEXT, text.take(5000))
                    setPackage("com.whatsapp")
                }
                try {
                    startActivity(intent)
                } catch (_: ActivityNotFoundException) {
                    val chooser = Intent(Intent.ACTION_SEND).apply {
                        type = "text/plain"
                        putExtra(Intent.EXTRA_TEXT, text.take(5000))
                    }
                    startActivity(Intent.createChooser(chooser, "Share with"))
                }
            }
        }
    }

    @Suppress("DEPRECATION")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode == fileRequest) {
            val result = if (resultCode == RESULT_OK && data?.data != null) arrayOf(data.data!!) else null
            fileCallback?.onReceiveValue(result)
            fileCallback = null
        }
    }

    @Deprecated("Deprecated in Android 13; retained for back navigation on supported API levels.")
    override fun onBackPressed() {
        if (::webView.isInitialized && webView.canGoBack()) webView.goBack() else super.onBackPressed()
    }

    override fun onDestroy() {
        speechRecognizer?.destroy()
        tts?.stop()
        tts?.shutdown()
        if (::webView.isInitialized) webView.destroy()
        super.onDestroy()
    }
}
