package com.jarvis.personalassistant

import android.Manifest
import android.content.BroadcastReceiver
import android.content.Context
import android.content.IntentFilter
import android.app.Activity
import android.app.AlertDialog
import android.app.ActivityManager
import android.icu.text.Transliterator
import android.content.ActivityNotFoundException
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Intent
import android.content.pm.PackageManager
import android.hardware.camera2.CameraCharacteristics
import android.hardware.camera2.CameraManager
import android.media.AudioManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.AlarmClock
import android.provider.ContactsContract
import android.provider.MediaStore
import android.provider.Settings
import android.speech.RecognitionListener
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer
import android.speech.tts.TextToSpeech
import android.speech.tts.UtteranceProgressListener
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
    private val contactsRequest = 4103
    private val cameraRequest = 4104
    private var waitingForSpeechPermission = false
    private var pendingContactAction: PendingContactAction? = null
    private var awaitingContactChoice: Pair<PendingContactAction, List<ContactOption>>? = null
    private var pendingTorchAction: PendingTorchAction? = null
    private val wakePermissionRequest = 4105
    private val wakePreferences by lazy { getSharedPreferences("jarvis_wake_word", MODE_PRIVATE) }
    private var wakeReceiverRegistered = false
    private var webPageLoaded = false
    private var pendingWakeWord = false
    private val wakeWordReceiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context?, intent: Intent?) {
            when (intent?.action) {
                WakeWordService.ACTION_WAKE_DETECTED -> handleWakeWordDetected()
                WakeWordService.ACTION_STATUS -> {
                    val active = intent.getBooleanExtra(WakeWordService.EXTRA_ACTIVE, false)
                    val message = intent.getStringExtra(WakeWordService.EXTRA_MESSAGE).orEmpty()
                    notifyWakeWordStatus(active, message)
                }
            }
        }
    }

    private data class PendingContactAction(
        val type: String,
        val target: String,
        val message: String,
        val callback: String
    )
    private data class PendingTorchAction(val enabled: Boolean, val callback: String)
    private data class ContactOption(val name: String, val number: String)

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
                view: WebView?,
                request: WebResourceRequest?,
                error: android.webkit.WebResourceError?
            ) {
                if (request?.isForMainFrame == true) showBackendHelp()
            }

            override fun onPageFinished(view: WebView?, url: String?) {
                webPageLoaded = true
                if (pendingWakeWord) {
                    pendingWakeWord = false
                    handleWakeWordDetected()
                }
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
                    type = fileChooserParams?.acceptTypes?.firstOrNull()
                        ?.takeIf { it.isNotBlank() } ?: "image/*"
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
        registerWakeWordReceiver()
        webView.loadUrl("http://127.0.0.1:8000/")
        if (intent?.getBooleanExtra(WakeWordService.EXTRA_WAKE_WORD, false) == true) {
            webView.post { handleWakeWordDetected() }
        }
    }

    private fun registerWakeWordReceiver() {
        if (wakeReceiverRegistered) return
        val filter = IntentFilter().apply {
            addAction(WakeWordService.ACTION_WAKE_DETECTED)
            addAction(WakeWordService.ACTION_STATUS)
        }
        if (Build.VERSION.SDK_INT >= 33) {
            registerReceiver(wakeWordReceiver, filter, Context.RECEIVER_NOT_EXPORTED)
        } else {
            @Suppress("DEPRECATION")
            registerReceiver(wakeWordReceiver, filter)
        }
        wakeReceiverRegistered = true
    }

    private fun handleWakeWordDetected() {
        if (!::webView.isInitialized) return
        if (!webPageLoaded) {
            pendingWakeWord = true
            return
        }
        webView.evaluateJavascript(
            "window.onJarvisWakeWordDetected && window.onJarvisWakeWordDetected();",
            null
        )
        startVoiceRecognition()
    }

    private fun notifyWakeWordStatus(active: Boolean, message: String) {
        if (!::webView.isInitialized) return
        val safe = JSONObject.quote(message)
        webView.evaluateJavascript(
            "window.onJarvisWakeWordStatus && window.onJarvisWakeWordStatus($active, $safe);",
            null
        )
    }

    private fun requestWakeWordStart() {
        val missing = mutableListOf<String>()
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            missing.add(Manifest.permission.RECORD_AUDIO)
        }
        if (Build.VERSION.SDK_INT >= 33 &&
            checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            missing.add(Manifest.permission.POST_NOTIFICATIONS)
        }
        if (missing.isNotEmpty()) {
            requestPermissions(missing.toTypedArray(), wakePermissionRequest)
        } else {
            launchWakeWordService()
        }
    }

    private fun launchWakeWordService() {
        speechRecognizer?.cancel()
        speechRecognizer?.destroy()
        speechRecognizer = null
        wakePreferences.edit().putBoolean("enabled", true).apply()
        val serviceIntent = Intent(this, WakeWordService::class.java).setAction(WakeWordService.ACTION_START)
        try {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) startForegroundService(serviceIntent)
            else startService(serviceIntent)
            notifyWakeWordStatus(true, "Wake word service start ho rahi hai…")
        } catch (error: Exception) {
            wakePreferences.edit().putBoolean("enabled", false).apply()
            notifyWakeWordStatus(false, "Wake word start nahi hua: ${error.message ?: "Android ne rok diya"}")
        }
    }

    private fun stopWakeWordService() {
        wakePreferences.edit().putBoolean("enabled", false).apply()
        stopService(Intent(this, WakeWordService::class.java))
        notifyWakeWordStatus(false, "Wake word band hai.")
    }

    @Suppress("DEPRECATION")
    private fun isWakeWordServiceRunning(): Boolean {
        val manager = getSystemService(ACTIVITY_SERVICE) as ActivityManager
        return manager.getRunningServices(Int.MAX_VALUE).any {
            it.service.className == WakeWordService::class.java.name
        }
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
            override fun onReadyForSpeech(params: Bundle?) {}
            override fun onBeginningOfSpeech() {}
            override fun onRmsChanged(rmsdB: Float) {}
            override fun onBufferReceived(buffer: ByteArray?) {}
            override fun onEndOfSpeech() {}
            override fun onError(error: Int) {
                runOnUiThread {
                    speechRecognizer?.destroy()
                    speechRecognizer = null
                    if (error == SpeechRecognizer.ERROR_NO_MATCH ||
                        error == SpeechRecognizer.ERROR_SPEECH_TIMEOUT) {
                        resumeWakeWordAfterEmptyInput()
                        return@runOnUiThread
                    }
                    val message = when (error) {
                        SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS ->
                            "Microphone permission allow karein."
                        SpeechRecognizer.ERROR_NETWORK, SpeechRecognizer.ERROR_NETWORK_TIMEOUT ->
                            "Voice service ke liye internet connection check karein."
                        else -> "Voice input fail hua. Dobara koshish karein."
                    }
                    Toast.makeText(this@MainActivity, message, Toast.LENGTH_SHORT).show()
                    notifySpeechError(message)
                }
            }
            override fun onResults(results: Bundle?) {
                val text = results?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)?.firstOrNull()
                runOnUiThread {
                    speechRecognizer?.destroy()
                    speechRecognizer = null
                    if (!text.isNullOrBlank()) {
                        if (!handleContactChoice(text)) sendSpeechResult(text)
                    } else {
                        resumeWakeWordAfterEmptyInput()
                    }
                }
            }
            override fun onPartialResults(partialResults: Bundle?) {}
            override fun onEvent(eventType: Int, params: Bundle?) {}
        })
        val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
            putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            putExtra(RecognizerIntent.EXTRA_LANGUAGE, "hi-IN")
            putExtra(RecognizerIntent.EXTRA_LANGUAGE_PREFERENCE, "hi-IN")
            putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, false)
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

    private fun resumeWakeWordAfterEmptyInput() {
        if (wakePreferences.getBoolean("enabled", false)) {
            sendBroadcast(Intent(WakeWordService.ACTION_RESUME).setPackage(packageName))
        }
    }

    private fun sendSpeechResult(text: String) {
        val safe = JSONObject.quote(text)
        runOnUiThread {
            webView.evaluateJavascript("window.onJarvisSpeechResult && window.onJarvisSpeechResult($safe);", null)
        }
    }

    override fun onRequestPermissionsResult(
        requestCode: Int,
        permissions: Array<out String>,
        grantResults: IntArray
    ) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == wakePermissionRequest) {
            if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) {
                launchWakeWordService()
                if (Build.VERSION.SDK_INT >= 33 &&
                    checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
                    notifyWakeWordStatus(true, "Wake word chalu hai. Notification permission doge to standby status dikhega.")
                }
            } else {
                notifyWakeWordStatus(false, "Wake word ke liye microphone permission zaroori hai.")
            }
            return
        }
        if (requestCode == microphoneRequest && waitingForSpeechPermission) {
            waitingForSpeechPermission = false
            if (grantResults.isNotEmpty() && grantResults[0] == PackageManager.PERMISSION_GRANTED) beginListening()
            else {
                val message = "Microphone permission is needed for voice input."
                Toast.makeText(this, message, Toast.LENGTH_LONG).show()
                notifySpeechError(message)
            }
            return
        }
        if (requestCode == contactsRequest) {
            val pending = pendingContactAction
            pendingContactAction = null
            if (pending == null) return
            if (grantResults.isNotEmpty() && grantResults[0] == PackageManager.PERMISSION_GRANTED) {
                performContactAction(pending)
            } else {
                notifyAction(pending.callback, false, "Contacts permission nahi mili. Contact ka number bolkar dobara koshish karo.")
            }
            return
        }
        if (requestCode == cameraRequest) {
            val pending = pendingTorchAction
            pendingTorchAction = null
            if (pending == null) return
            if (grantResults.isNotEmpty() && grantResults[0] == PackageManager.PERMISSION_GRANTED) {
                applyFlashlight(pending.enabled, pending.callback)
            } else {
                notifyAction(pending.callback, false, "Flashlight control ke liye Camera permission chahiye.")
            }
        }
    }

    override fun onInit(status: Int) {
        if (status == TextToSpeech.SUCCESS) {
            val result = tts?.setLanguage(Locale("hi", "IN")) ?: TextToSpeech.LANG_NOT_SUPPORTED
            if (result < TextToSpeech.LANG_AVAILABLE) tts?.language = Locale.getDefault()
            tts?.setOnUtteranceProgressListener(object : UtteranceProgressListener() {
                override fun onStart(utteranceId: String?) {}
                override fun onDone(utteranceId: String?) {
                    runOnUiThread {
                        if (::webView.isInitialized) {
                            webView.evaluateJavascript("window.onJarvisSpeechFinished && window.onJarvisSpeechFinished();", null)
                        }
                    }
                }
                override fun onError(utteranceId: String?) {
                    runOnUiThread {
                        if (::webView.isInitialized) {
                            webView.evaluateJavascript("window.onJarvisSpeechFinished && window.onJarvisSpeechFinished();", null)
                        }
                    }
                }
            })
        }
    }

    private inner class JarvisBridge {
        @JavascriptInterface fun startListening() { runOnUiThread { startVoiceRecognition() } }
        @JavascriptInterface fun speak(text: String) {
            runOnUiThread {
                val value = text.take(2500)
                val romanHindi = Regex("(?i)\\b(haan|bhai|mujhe|mera|meri|hai|nahi|batao|kar raha|kar do)\\b")
                    .containsMatchIn(value)
                val hindiScript = value.any { it in '\u0900'..'\u097F' }
                val locale = if (hindiScript || romanHindi) Locale("hi", "IN") else Locale("en", "IN")
                val languageResult = tts?.setLanguage(locale) ?: TextToSpeech.LANG_NOT_SUPPORTED
                if (languageResult < TextToSpeech.LANG_AVAILABLE) tts?.setLanguage(Locale.getDefault())
                tts?.speak(value, TextToSpeech.QUEUE_FLUSH, null, "jarvis-" + System.nanoTime())
            }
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
        @JavascriptInterface fun stopListening() {
            runOnUiThread {
                speechRecognizer?.cancel()
                speechRecognizer?.destroy()
                speechRecognizer = null
            }
        }
        @JavascriptInterface fun startWakeWord() {
            runOnUiThread { requestWakeWordStart() }
        }
        @JavascriptInterface fun stopWakeWord() {
            runOnUiThread { stopWakeWordService() }
        }
        @JavascriptInterface fun resumeWakeWord() {
            runOnUiThread {
                if (wakePreferences.getBoolean("enabled", false)) {
                    sendBroadcast(Intent(WakeWordService.ACTION_RESUME).setPackage(packageName))
                }
            }
        }
        @JavascriptInterface fun isWakeWordEnabled(): Boolean =
            wakePreferences.getBoolean("enabled", false) && isWakeWordServiceRunning()
        @JavascriptInterface fun executeAction(action: String, argsJson: String, callbackName: String) {
            if (!callbackName.matches(Regex("[A-Za-z_$][A-Za-z0-9_$]*"))) return
            runOnUiThread { executeDeviceAction(action, argsJson, callbackName) }
        }
    }

    private fun notifySpeechError(message: String) {
        val safe = JSONObject.quote(message)
        if (::webView.isInitialized) {
            webView.evaluateJavascript("window.onJarvisSpeechError && window.onJarvisSpeechError($safe);", null)
        }
    }

    private fun notifyAction(callback: String, success: Boolean, message: String) {
        val callbackExpression = JSONObject.quote(callback)
        val safe = JSONObject.quote(message)
        webView.evaluateJavascript(
            "window[$callbackExpression] && window[$callbackExpression]($success, $safe);",
            null
        )
    }

    private fun executeDeviceAction(action: String, argsJson: String, callback: String) {
        val args = try {
            JSONObject(argsJson)
        } catch (_: Exception) {
            notifyAction(callback, false, "Action details samajh nahi aaye.")
            return
        }
        when (action) {
            "open_app" -> openApp(args.optString("app"), callback)
            "play_youtube" -> {
                val query = args.optString("query").trim()
                if (query.isBlank()) notifyAction(callback, false, "YouTube par kya chalana hai?")
                else try {
                    val intent = Intent(
                        Intent.ACTION_VIEW,
                        Uri.parse("https://www.youtube.com/results?search_query=${Uri.encode(query)}")
                    )
                    if (packageManager.getLaunchIntentForPackage("com.google.android.youtube") != null) {
                        intent.setPackage("com.google.android.youtube")
                    }
                    startActivity(intent)
                    notifyAction(callback, true, "YouTube search khol diya. Video select kar lo.")
                } catch (_: ActivityNotFoundException) {
                    notifyAction(callback, false, "YouTube khol nahi paaya.")
                }
            }
            "send_whatsapp_message" -> {
                val contact = args.optString("contact_name").trim()
                val message = args.optString("message").trim()
                if (contact.isBlank() || message.isBlank()) {
                    notifyAction(callback, false, "Contact aur message dono chahiye.")
                } else {
                    requestContactAction(PendingContactAction("whatsapp", contact, message, callback))
                }
            }
            "send_instagram_message" -> {
                val username = args.optString("username").trim().removePrefix("@")
                val message = args.optString("message").trim()
                openInstagramMessage(username, message, callback)
            }
            "place_call" -> {
                val target = args.optString("contact_name_or_number").trim()
                if (target.isBlank()) notifyAction(callback, false, "Kise call karna hai?")
                else if (target.any { it.isDigit() } && target.all { it.isDigit() || it == '+' || it == ' ' || it == '-' }) {
                    openDialer(target, callback)
                } else {
                    requestContactAction(PendingContactAction("call", target, "", callback))
                }
            }
            "set_flashlight" -> setFlashlight(args.optBoolean("enabled", false), callback)
            "adjust_volume" -> adjustVolume(args.optString("direction"), callback)
            "open_system_panel" -> openSystemPanel(args.optString("panel"), callback)
            else -> notifyAction(callback, false, "Ye action allowed nahi hai.")
        }
    }

    private fun openApp(app: String, callback: String) {
        val key = app.lowercase()
        val intent: Intent? = when (key) {
            "phone" -> Intent(Intent.ACTION_DIAL)
            "settings" -> Intent(Settings.ACTION_SETTINGS)
            "camera" -> Intent(MediaStore.INTENT_ACTION_STILL_IMAGE_CAMERA)
            "clock" -> Intent(AlarmClock.ACTION_SHOW_ALARMS)
            "calculator" -> Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_APP_CALCULATOR)
            "youtube" -> packageManager.getLaunchIntentForPackage("com.google.android.youtube")
            "whatsapp" -> packageManager.getLaunchIntentForPackage("com.whatsapp")
            "instagram" -> packageManager.getLaunchIntentForPackage("com.instagram.android")
            "chrome" -> packageManager.getLaunchIntentForPackage("com.android.chrome")
            "maps" -> packageManager.getLaunchIntentForPackage("com.google.android.apps.maps")
            "messages" -> packageManager.getLaunchIntentForPackage("com.google.android.apps.messaging")
            else -> null
        }
        if (intent == null) {
            notifyAction(callback, false, "Ye supported app phone par installed nahi mili.")
            return
        }
        try {
            startActivity(intent)
            notifyAction(callback, true, "App khul gayi.")
        } catch (_: ActivityNotFoundException) {
            notifyAction(callback, false, "App khol nahi paaya.")
        }
    }

    private fun openDialer(number: String, callback: String) {
        val cleaned = number.filter { it.isDigit() || it == '+' }
        if (cleaned.isBlank()) {
            notifyAction(callback, false, "Phone number sahi nahi hai.")
            return
        }
        try {
            startActivity(Intent(Intent.ACTION_DIAL, Uri.fromParts("tel", cleaned, null)))
            notifyAction(callback, true, "Dialer khul gaya. Number check karke call laga lena.")
        } catch (_: ActivityNotFoundException) {
            notifyAction(callback, false, "Phone dialer available nahi hai.")
        }
    }

    private fun openWhatsApp(number: String, message: String, callback: String) {
        val digits = number.filter { it.isDigit() }
        val international = when {
            digits.length == 10 -> "91$digits"
            digits.length == 11 && digits.startsWith("0") -> "91${digits.drop(1)}"
            digits.length == 12 && digits.startsWith("91") -> digits
            else -> ""
        }
        if (international.isBlank()) {
            notifyAction(callback, false, "WhatsApp ke liye contact mein 10 digit Indian mobile number chahiye.")
            return
        }
        val uri = Uri.parse("https://wa.me/$international?text=${Uri.encode(message.take(1200))}")
        try {
            val intent = Intent(Intent.ACTION_VIEW, uri)
            if (packageManager.getLaunchIntentForPackage("com.whatsapp") != null) {
                intent.setPackage("com.whatsapp")
            }
            startActivity(intent)
            notifyAction(callback, true, "WhatsApp chat khul gayi. Message check karke Send dabana; abhi bheja nahi hai.")
        } catch (_: ActivityNotFoundException) {
            notifyAction(callback, false, "WhatsApp installed nahi hai ya chat nahi khul paayi.")
        }
    }

    private fun openInstagramMessage(username: String, message: String, callback: String) {
        if (!username.matches(Regex("[A-Za-z0-9._]{1,30}")) || message.isBlank()) {
            notifyAction(callback, false, "Instagram username aur message sahi se batao.")
            return
        }
        val clipboard = getSystemService(CLIPBOARD_SERVICE) as ClipboardManager
        clipboard.setPrimaryClip(ClipData.newPlainText("JARVIS message", message.take(1200)))
        try {
            startActivity(Intent(Intent.ACTION_VIEW, Uri.parse("https://ig.me/m/$username")))
            notifyAction(callback, true, "Instagram chat khol di aur message copy kar diya. Chat mein paste karke Send dabana.")
        } catch (_: ActivityNotFoundException) {
            notifyAction(callback, false, "Instagram chat link nahi khul paaya.")
        }
    }

    private fun requestContactAction(pending: PendingContactAction) {
        if (checkSelfPermission(Manifest.permission.READ_CONTACTS) != PackageManager.PERMISSION_GRANTED) {
            pendingContactAction = pending
            requestPermissions(arrayOf(Manifest.permission.READ_CONTACTS), contactsRequest)
            return
        }
        performContactAction(pending)
    }

    private fun normalizeContactText(value: String): String =
        value.lowercase(Locale.ROOT)
            .replace(Regex("[\\p{M}\\p{P}\\p{S}\\s]+"), "")

    private fun contactSearchForms(value: String): Set<String> {
        val forms = linkedSetOf(normalizeContactText(value))
        // Compare both scripts using Android ICU transliteration, while retaining
        // the original form so native Contacts filtering still gets first chance.
        val directions = listOf("Devanagari-Latin", "Latin-Devanagari")
        for (direction in directions) {
            try {
                val converted = Transliterator.getInstance(direction).transliterate(value)
                forms.add(normalizeContactText(converted))
            } catch (_: Exception) {
                // Keep exact-script matching available if a transliterator is absent.
            }
        }
        return forms.filter { it.isNotBlank() }.toSet()
    }

    private fun searchContacts(query: String): List<ContactOption> {
        val results = mutableListOf<ContactOption>()
        val queryForms = contactSearchForms(query)
        val projection = arrayOf(
            ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME,
            ContactsContract.CommonDataKinds.Phone.NUMBER
        )
        // First use Android's indexed contact filter for speed.
        val filterUri = Uri.withAppendedPath(
            ContactsContract.CommonDataKinds.Phone.CONTENT_FILTER_URI,
            Uri.encode(query)
        )
        contentResolver.query(filterUri, projection, null, null,
            ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME + " ASC")?.use { cursor ->
            val nameIndex = cursor.getColumnIndex(ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME)
            val numberIndex = cursor.getColumnIndex(ContactsContract.CommonDataKinds.Phone.NUMBER)
            while (cursor.moveToNext()) {
                val name = if (nameIndex >= 0) cursor.getString(nameIndex).orEmpty() else ""
                val number = if (numberIndex >= 0) cursor.getString(numberIndex).orEmpty() else ""
                if (number.isNotBlank()) results.add(ContactOption(name, number))
            }
        }

        // Android's filter is script-sensitive on some devices. Scan the phone
        // contact index as a fallback and compare transliterated name forms.
        contentResolver.query(
            ContactsContract.CommonDataKinds.Phone.CONTENT_URI,
            projection, null, null,
            ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME + " ASC"
        )?.use { cursor ->
            val nameIndex = cursor.getColumnIndex(ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME)
            val numberIndex = cursor.getColumnIndex(ContactsContract.CommonDataKinds.Phone.NUMBER)
            while (cursor.moveToNext()) {
                val name = if (nameIndex >= 0) cursor.getString(nameIndex).orEmpty() else ""
                val number = if (numberIndex >= 0) cursor.getString(numberIndex).orEmpty() else ""
                if (number.isBlank() || name.isBlank()) continue
                val nameForms = contactSearchForms(name)
                val matched = queryForms.any { q ->
                    nameForms.any { n -> n == q || n.startsWith(q) || q.startsWith(n) }
                }
                if (matched) results.add(ContactOption(name, number))
            }
        }
        return results.distinctBy { it.number.filter { ch -> ch.isDigit() } }.take(8)
    }

    private fun speakContactPrompt(message: String) {
        tts?.setLanguage(Locale("hi", "IN"))
        tts?.speak(message.take(1000), TextToSpeech.QUEUE_FLUSH, null, "jarvis-contact-choice-" + System.nanoTime())
    }

    private fun handleContactChoice(spoken: String): Boolean {
        val awaiting = awaitingContactChoice ?: return false
        val (pending, contacts) = awaiting
        val value = normalizeContactText(spoken)
        val patterns = listOf(
            listOf("1", "एक", "पहला", "पहली", "पहले", "pehla", "pahla", "first", "one"),
            listOf("2", "दो", "दूसरा", "दूसरी", "dusra", "doosra", "second", "two"),
            listOf("3", "तीन", "तीसरा", "तीसरी", "teesra", "third", "three"),
            listOf("4", "चार", "चौथा", "chautha", "four"),
            listOf("5", "पांच", "पाँच", "पांचवा", "paanch", "five"),
            listOf("6", "छह", "छठा", "chhatha", "six"),
            listOf("7", "सात", "सातवां", "saat", "seven"),
            listOf("8", "आठ", "आठवां", "aath", "eight")
        )
        var selectedIndex = -1
        for (i in contacts.indices) {
            if (i < patterns.size && patterns[i].any { value.contains(normalizeContactText(it)) }) {
                selectedIndex = i
                break
            }
            val tail = contacts[i].number.filter { it.isDigit() }.takeLast(4)
            if (tail.length == 4 && value.contains(tail)) { selectedIndex = i; break }
            val name = normalizeContactText(contacts[i].name)
            if (name.isNotBlank() && value.contains(name)) { selectedIndex = i; break }
        }
        if (selectedIndex !in contacts.indices) {
            speakContactPrompt("Samajh nahi aaya. Pehla, doosra ya teesra number boliye, phir mic dabaiye.")
            return true
        }
        awaitingContactChoice = null
        val selected = contacts[selectedIndex]
        if (pending.type == "whatsapp") openWhatsApp(selected.number, pending.message, pending.callback)
        else openDialer(selected.number, pending.callback)
        return true
    }

    private fun performContactAction(pending: PendingContactAction) {
        val contacts = try {
            searchContacts(pending.target)
        } catch (_: SecurityException) {
            emptyList()
        }
        if (contacts.isEmpty()) {
            notifyAction(pending.callback, false, "Contact nahi mila. Saved naam ya mobile number dobara bolo.")
            return
        }
        val choose: (Int) -> Unit = { index ->
            val selected = contacts[index]
            if (pending.type == "whatsapp") openWhatsApp(selected.number, pending.message, pending.callback)
            else openDialer(selected.number, pending.callback)
        }
        if (contacts.size == 1) {
            choose(0)
        } else {
            awaitingContactChoice = pending to contacts
            val options = contacts.mapIndexed { index, contact ->
                val tail = contact.number.filter { it.isDigit() }.takeLast(4)
                "${index + 1}: ${contact.name}, number ke aakhri ank $tail"
            }
            val prompt = "${pending.target} ke ${contacts.size} number mile hain. " +
                options.joinToString(". ") +
                ". Kis number par call karun? Pehla, doosra ya teesra boliye. Jawab dene ke liye mic dabaiye."
            speakContactPrompt(prompt)
        }
    }

    private fun setFlashlight(enabled: Boolean, callback: String) {
        if (checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) {
            pendingTorchAction = PendingTorchAction(enabled, callback)
            requestPermissions(arrayOf(Manifest.permission.CAMERA), cameraRequest)
            return
        }
        applyFlashlight(enabled, callback)
    }

    private fun applyFlashlight(enabled: Boolean, callback: String) {
        try {
            val manager = getSystemService(CAMERA_SERVICE) as CameraManager
            val cameraId = manager.cameraIdList.firstOrNull { id ->
                manager.getCameraCharacteristics(id)
                    .get(CameraCharacteristics.FLASH_INFO_AVAILABLE) == true
            }
            if (cameraId == null) {
                notifyAction(callback, false, "Is phone mein flashlight hardware nahi mila.")
                return
            }
            manager.setTorchMode(cameraId, enabled)
            notifyAction(callback, true, if (enabled) "Flashlight on ho gayi." else "Flashlight off ho gayi.")
        } catch (_: SecurityException) {
            notifyAction(callback, false, "Camera permission nahi mili.")
        } catch (_: Exception) {
            notifyAction(callback, false, "Flashlight abhi control nahi ho paayi. Camera use ho raha ho sakta hai.")
        }
    }

    private fun adjustVolume(direction: String, callback: String) {
        val adjustment = when (direction.lowercase()) {
            "up" -> AudioManager.ADJUST_RAISE
            "down" -> AudioManager.ADJUST_LOWER
            else -> {
                notifyAction(callback, false, "Volume up ya down bolo.")
                return
            }
        }
        try {
            val audio = getSystemService(AUDIO_SERVICE) as AudioManager
            audio.adjustStreamVolume(AudioManager.STREAM_MUSIC, adjustment, AudioManager.FLAG_SHOW_UI)
            notifyAction(callback, true, if (direction == "up") "Media volume badh gaya." else "Media volume kam ho gaya.")
        } catch (_: Exception) {
            notifyAction(callback, false, "Volume control nahi ho paaya.")
        }
    }

    private fun openSystemPanel(panel: String, callback: String) {
        val action = when (panel.lowercase()) {
            "wifi" -> if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                Settings.Panel.ACTION_WIFI
            } else {
                Settings.ACTION_WIFI_SETTINGS
            }
            "bluetooth" -> if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                Settings.ACTION_BLUETOOTH_SETTINGS
            } else {
                Settings.ACTION_BLUETOOTH_SETTINGS
            }
            else -> {
                notifyAction(callback, false, "Wi-Fi ya Bluetooth panel bolo.")
                return
            }
        }
        try {
            startActivity(Intent(action))
            notifyAction(
                callback,
                true,
                if (panel == "wifi") "Wi-Fi settings khul gayi. Toggle tum yahin kar sakte ho."
                else "Bluetooth settings khul gayi. Toggle tum yahin kar sakte ho."
            )
        } catch (_: ActivityNotFoundException) {
            notifyAction(callback, false, "Android settings panel nahi khul paaya.")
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

    override fun onNewIntent(intent: Intent?) {
        super.onNewIntent(intent)
        setIntent(intent)
        if (intent?.getBooleanExtra(WakeWordService.EXTRA_WAKE_WORD, false) == true) {
            if (::webView.isInitialized) webView.post { handleWakeWordDetected() }
        }
    }

    override fun onDestroy() {
        if (wakeReceiverRegistered) {
            runCatching { unregisterReceiver(wakeWordReceiver) }
            wakeReceiverRegistered = false
        }
        speechRecognizer?.destroy()
        tts?.stop()
        tts?.shutdown()
        if (::webView.isInitialized) webView.destroy()
        super.onDestroy()
    }
}
