package com.jarvis.personalassistant

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.ServiceInfo
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import android.os.Build
import android.os.IBinder
import android.os.PowerManager
import android.util.Log
import com.k2fsa.sherpa.onnx.KeywordSpotter
import com.k2fsa.sherpa.onnx.KeywordSpotterConfig
import com.k2fsa.sherpa.onnx.getFeatureConfig
import com.k2fsa.sherpa.onnx.getKwsModelConfig
import kotlin.concurrent.thread

class WakeWordService : Service() {
    companion object {
        const val ACTION_START = "com.jarvis.personalassistant.WAKE_START"
        const val ACTION_RESUME = "com.jarvis.personalassistant.WAKE_RESUME"
        const val ACTION_STOP = "com.jarvis.personalassistant.WAKE_STOP"
        const val ACTION_WAKE_DETECTED = "com.jarvis.personalassistant.WAKE_DETECTED"
        const val ACTION_STATUS = "com.jarvis.personalassistant.WAKE_STATUS"
        const val EXTRA_ACTIVE = "active"
        const val EXTRA_MESSAGE = "message"
        const val EXTRA_WAKE_WORD = "wake_word_detected"
        private const val CHANNEL_ID = "jarvis_wake_word"
        private const val NOTIFICATION_ID = 4106
        private const val TAG = "JarvisWakeWord"
        private const val SAMPLE_RATE = 16000
        private const val MODEL_DIR = "sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01"
    }

    private val preferences by lazy { getSharedPreferences("jarvis_wake_word", MODE_PRIVATE) }
    private val loopLock = Any()
    @Volatile private var keepRunning = false
    @Volatile private var waitingForCommand = false
    private var loopThread: Thread? = null
    private var wakeLock: PowerManager.WakeLock? = null
    private var controlReceiverRegistered = false

    private val controlReceiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context?, intent: Intent?) {
            when (intent?.action) {
                ACTION_RESUME -> {
                    if (preferences.getBoolean("enabled", false) && waitingForCommand) {
                        waitingForCommand = false
                        updateNotification("Standby on — locally listening for “Hey JARVIS”.")
                        startKwsLoop()
                    }
                }
                ACTION_STOP -> stopSelf()
            }
        }
    }

    override fun onCreate() {
        super.onCreate()
        createNotificationChannel()
        val filter = IntentFilter().apply {
            addAction(ACTION_RESUME)
            addAction(ACTION_STOP)
        }
        if (Build.VERSION.SDK_INT >= 33) {
            registerReceiver(controlReceiver, filter, Context.RECEIVER_NOT_EXPORTED)
        } else {
            @Suppress("DEPRECATION")
            registerReceiver(controlReceiver, filter)
        }
        controlReceiverRegistered = true
        val power = getSystemService(POWER_SERVICE) as PowerManager
        wakeLock = power.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "JARVIS:WakeWord")
            .apply { setReferenceCounted(false) }
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            ACTION_STOP -> {
                preferences.edit().putBoolean("enabled", false).apply()
                stopSelf()
                return START_NOT_STICKY
            }
            ACTION_START -> {
                preferences.edit().putBoolean("enabled", true).apply()
                val notification = buildNotification("Starting offline wake-word engine…")
                if (Build.VERSION.SDK_INT >= 29) {
                    startForeground(
                        NOTIFICATION_ID,
                        notification,
                        ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE
                    )
                } else {
                    startForeground(NOTIFICATION_ID, notification)
                }
                if (wakeLock?.isHeld != true) wakeLock?.acquire()
                waitingForCommand = false
                startKwsLoop()
            }
        }
        return START_NOT_STICKY
    }

    private fun startKwsLoop() {
        synchronized(loopLock) {
            if (loopThread?.isAlive == true || !preferences.getBoolean("enabled", false)) return
            keepRunning = true
            loopThread = thread(name = "jarvis-wake-word") {
                var spotter: KeywordSpotter? = null
                var stream: com.k2fsa.sherpa.onnx.OnlineStream? = null
                var recorder: AudioRecord? = null
                var detected = false
                try {
                    val model = getKwsModelConfig(1)
                        ?: throw IllegalStateException("English wake-word model config missing")
                    // Use the official GigaSpeech model paths from sherpa-onnx v1.13.5.
                    // This model ships the three regular ONNX files, not int8-suffixed variants.
                    model.numThreads = 2
                    val config = KeywordSpotterConfig(
                        featConfig = getFeatureConfig(sampleRate = SAMPLE_RATE, featureDim = 80),
                        modelConfig = model,
                        keywordsFile = "$MODEL_DIR/keywords.txt",
                        maxActivePaths = 4,
                        keywordsScore = 1.0f,
                        keywordsThreshold = 0.25f,
                        numTrailingBlanks = 1
                    )
                    val keywordSpotter = KeywordSpotter(assetManager = assets, config = config)
                    spotter = keywordSpotter
                    val keywordStream = keywordSpotter.createStream()
                    stream = keywordStream

                    val minBuffer = AudioRecord.getMinBufferSize(
                        SAMPLE_RATE,
                        AudioFormat.CHANNEL_IN_MONO,
                        AudioFormat.ENCODING_PCM_16BIT
                    )
                    if (minBuffer <= 0) throw IllegalStateException("Android microphone buffer unavailable")
                    val audioRecorder = AudioRecord(
                        MediaRecorder.AudioSource.MIC,
                        SAMPLE_RATE,
                        AudioFormat.CHANNEL_IN_MONO,
                        AudioFormat.ENCODING_PCM_16BIT,
                        maxOf(minBuffer * 2, SAMPLE_RATE / 5 * 2)
                    )
                    recorder = audioRecorder
                    if (audioRecorder.state != AudioRecord.STATE_INITIALIZED) {
                        throw IllegalStateException("Android microphone could not start")
                    }
                    audioRecorder.startRecording()
                    updateNotification("Standby on — locally listening for “Hey JARVIS”.")
                    sendStatus(true, "Local wake-word engine ready. Say “Hey JARVIS”.")
                    val buffer = ShortArray(SAMPLE_RATE / 10)
                    while (keepRunning) {
                        val count = audioRecorder.read(buffer, 0, buffer.size)
                        if (count == AudioRecord.ERROR_DEAD_OBJECT || count < 0) {
                            throw IllegalStateException("Microphone stream stopped")
                        }
                        if (count == 0) continue
                        val samples = FloatArray(count) { buffer[it] / 32768.0f }
                        keywordStream.acceptWaveform(samples, sampleRate = SAMPLE_RATE)
                        while (keywordSpotter.isReady(keywordStream)) {
                            keywordSpotter.decode(keywordStream)
                            val result = keywordSpotter.getResult(keywordStream).keyword
                            if (result.isNotBlank()) {
                                keywordSpotter.reset(keywordStream)
                                detected = true
                                keepRunning = false
                                break
                            }
                        }
                    }
                } catch (error: Exception) {
                    Log.e(TAG, "Wake-word engine failed", error)
                    if (keepRunning) {
                        preferences.edit().putBoolean("enabled", false).apply()
                        sendStatus(false, "Wake word start nahi hua: ${error.message ?: "model ya microphone error"}")
                        stopSelf()
                    }
                } finally {
                    keepRunning = false
                    runCatching { recorder?.stop() }
                    runCatching { recorder?.release() }
                    runCatching { stream?.release() }
                    runCatching { spotter?.release() }
                    synchronized(loopLock) { loopThread = null }
                }
                if (detected && preferences.getBoolean("enabled", false)) {
                    waitingForCommand = true
                    updateNotification("“Hey JARVIS” detected — command sun raha hoon.")
                    sendBroadcast(Intent(ACTION_WAKE_DETECTED).setPackage(packageName))
                }
            }
        }
    }

    private fun sendStatus(active: Boolean, message: String) {
        sendBroadcast(
            Intent(ACTION_STATUS).setPackage(packageName)
                .putExtra(EXTRA_ACTIVE, active)
                .putExtra(EXTRA_MESSAGE, message)
        )
    }

    private fun createNotificationChannel() {
        if (Build.VERSION.SDK_INT >= 26) {
            val channel = NotificationChannel(
                CHANNEL_ID,
                "JARVIS wake word",
                NotificationManager.IMPORTANCE_LOW
            ).apply {
                description = "Shows when local Hey JARVIS detection is enabled."
                setShowBadge(false)
            }
            (getSystemService(NOTIFICATION_SERVICE) as NotificationManager)
                .createNotificationChannel(channel)
        }
    }

    private fun buildNotification(message: String): Notification {
        val openIntent = Intent(this, MainActivity::class.java)
            .putExtra(EXTRA_WAKE_WORD, waitingForCommand)
            .addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP)
        val pendingIntent = PendingIntent.getActivity(
            this,
            4107,
            openIntent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
        return Notification.Builder(this, CHANNEL_ID)
            .setSmallIcon(android.R.drawable.ic_btn_speak_now)
            .setContentTitle("JARVIS wake word")
            .setContentText(message)
            .setStyle(Notification.BigTextStyle().bigText(message))
            .setContentIntent(pendingIntent)
            .setOngoing(true)
            .setCategory(Notification.CATEGORY_SERVICE)
            .setOnlyAlertOnce(true)
            .build()
    }

    private fun updateNotification(message: String) {
        val manager = getSystemService(NOTIFICATION_SERVICE) as NotificationManager
        manager.notify(NOTIFICATION_ID, buildNotification(message))
    }

    override fun onDestroy() {
        keepRunning = false
        preferences.edit().putBoolean("enabled", false).apply()
        if (controlReceiverRegistered) {
            runCatching { unregisterReceiver(controlReceiver) }
            controlReceiverRegistered = false
        }
        if (wakeLock?.isHeld == true) runCatching { wakeLock?.release() }
        wakeLock = null
        stopForeground(STOP_FOREGROUND_REMOVE)
        super.onDestroy()
    }

    override fun onBind(intent: Intent?): IBinder? = null
}
