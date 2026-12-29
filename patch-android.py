import pathlib

variables = pathlib.Path("android/variables.gradle")
if variables.exists():
    txt = variables.read_text(encoding="utf-8")
    txt = txt.replace("compileSdkVersion = 35", "compileSdkVersion = 35")
    txt = txt.replace("targetSdkVersion = 35", "targetSdkVersion = 35")
    variables.write_text(txt, encoding="utf-8")

manifest = pathlib.Path("android/app/src/main/AndroidManifest.xml")
txt = manifest.read_text(encoding="utf-8")
if 'android:usesCleartextTraffic' not in txt:
    txt = txt.replace("<application", '<application android:usesCleartextTraffic="false"', 1)
perms = [
    '<uses-permission android:name="android.permission.INTERNET" />',
    '<uses-permission android:name="android.permission.RECORD_AUDIO" />',
    '<uses-permission android:name="android.permission.CAMERA" />',
    '<uses-permission android:name="android.permission.FLASHLIGHT" />',
    '<uses-permission android:name="android.permission.MODIFY_AUDIO_SETTINGS" />',
    '<uses-permission android:name="android.permission.WAKE_LOCK" />',
    '<uses-permission android:name="android.permission.VIBRATE" />',
    '<uses-permission android:name="android.permission.FOREGROUND_SERVICE" />',
    '<uses-permission android:name="android.permission.FOREGROUND_SERVICE_MICROPHONE" />',
    '<uses-permission android:name="android.permission.POST_NOTIFICATIONS" />',
    '<uses-feature android:name="android.hardware.camera" android:required="false" />',
    '<uses-feature android:name="android.hardware.camera.flash" android:required="false" />',
]
missing = [x for x in perms if x not in txt]
if missing:
    txt = txt.replace("</manifest>", "    " + "\n    ".join(missing) + "\n</manifest>")
service_decl = '<service android:name=".ViriBackgroundService" android:exported="false" android:foregroundServiceType="microphone" />'
if 'ViriBackgroundService' not in txt:
    txt = txt.replace("</application>", "        " + service_decl + "\n    </application>", 1)
manifest.write_text(txt, encoding="utf-8")

bg_java = pathlib.Path("android/app/src/main/java/com/viri/assistant/ViriBackgroundService.java")
bg_java.parent.mkdir(parents=True, exist_ok=True)
bg_code = """package com.viri.assistant;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Intent;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.PowerManager;
import android.speech.RecognitionListener;
import android.speech.RecognizerIntent;
import android.speech.SpeechRecognizer;
import androidx.core.app.NotificationCompat;
import java.util.ArrayList;

public class ViriBackgroundService extends Service {
    public static final String ACTION_STOP = "com.viri.assistant.ACTION_STOP";
    public static final String ACTION_SET_FOREGROUND = "com.viri.assistant.ACTION_SET_FG";
    public static final String EXTRA_IN_FG = "in_fg";
    private static final String CHANNEL_ID = "viri_bg_channel";
    private static final int NOTIF_ID = 4201;
    public static volatile boolean running = false;

    private Handler handler;
    private SpeechRecognizer recognizer;
    private PowerManager.WakeLock wakeLock;
    private boolean appInForeground = true;

    @Override
    public void onCreate() {
        super.onCreate();
        handler = new Handler(Looper.getMainLooper());
        createChannel();
        PowerManager pm = (PowerManager) getSystemService(POWER_SERVICE);
        if (pm != null) {
            wakeLock = pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "viri:bgListen");
            wakeLock.setReferenceCounted(false);
        }
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        if (intent != null && ACTION_STOP.equals(intent.getAction())) {
            stopSelf();
            return START_NOT_STICKY;
        }
        if (!running) {
            running = true;
            startForegroundCompat();
            if (wakeLock != null && !wakeLock.isHeld()) {
                try { wakeLock.acquire(10 * 60 * 60 * 1000L); } catch (Exception ignored) {}
            }
        }
        if (intent != null && intent.hasExtra(EXTRA_IN_FG)) {
            appInForeground = intent.getBooleanExtra(EXTRA_IN_FG, true);
        }
        if (appInForeground) {
            stopNativeRecognizer();
        } else {
            startNativeRecognizerSoon(250);
        }
        return START_STICKY;
    }

    private void startForegroundCompat() {
        Intent openIntent = new Intent(this, MainActivity.class);
        openIntent.addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP);
        int piFlags = PendingIntent.FLAG_UPDATE_CURRENT | (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M ? PendingIntent.FLAG_IMMUTABLE : 0);
        PendingIntent openPi = PendingIntent.getActivity(this, 0, openIntent, piFlags);

        Intent stopIntent = new Intent(this, ViriBackgroundService.class);
        stopIntent.setAction(ACTION_STOP);
        PendingIntent stopPi = PendingIntent.getService(this, 1, stopIntent, piFlags);

        Notification notif = new NotificationCompat.Builder(this, CHANNEL_ID)
            .setContentTitle("VIRI Active")
            .setContentText("Background Hindi voice commands ON")
            .setSmallIcon(android.R.drawable.ic_btn_speak_now)
            .setOngoing(true)
            .setContentIntent(openPi)
            .addAction(0, "Stop", stopPi)
            .build();

        startForeground(NOTIF_ID, notif);
    }

    private void createChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            NotificationChannel ch = new NotificationChannel(CHANNEL_ID, "VIRI Background Voice", NotificationManager.IMPORTANCE_LOW);
            NotificationManager nm = getSystemService(NotificationManager.class);
            if (nm != null) nm.createNotificationChannel(ch);
        }
    }

    private void startNativeRecognizerSoon(long delayMs) {
        handler.removeCallbacksAndMessages(null);
        handler.postDelayed(() -> {
            if (!running || appInForeground) return;
            try {
                if (!SpeechRecognizer.isRecognitionAvailable(this)) return;
                stopNativeRecognizer();
                recognizer = SpeechRecognizer.createSpeechRecognizer(this);
                recognizer.setRecognitionListener(new RecognitionListener() {
                    @Override public void onReadyForSpeech(Bundle params) {}
                    @Override public void onBeginningOfSpeech() {}
                    @Override public void onRmsChanged(float rmsdB) {}
                    @Override public void onBufferReceived(byte[] buffer) {}
                    @Override public void onEndOfSpeech() {}
                    @Override public void onPartialResults(Bundle partialResults) {}
                    @Override public void onEvent(int eventType, Bundle params) {}
                    @Override public void onError(int error) {
                        if (running && !appInForeground) startNativeRecognizerSoon(650);
                    }
                    @Override public void onResults(Bundle results) {
                        ArrayList<String> list = results.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
                        if (list != null && !list.isEmpty()) {
                            String heard = list.get(0);
                            if (heard != null && !heard.trim().isEmpty()) {
                                MainActivity.dispatchBackgroundSpeech(heard.trim());
                            }
                        }
                        if (running && !appInForeground) startNativeRecognizerSoon(900);
                    }
                });
                Intent ri = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
                ri.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
                ri.putExtra(RecognizerIntent.EXTRA_LANGUAGE, "hi-IN");
                ri.putExtra(RecognizerIntent.EXTRA_LANGUAGE_PREFERENCE, "hi-IN");
                ri.putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 3);
                recognizer.startListening(ri);
            } catch (Exception ignored) {
                if (running && !appInForeground) startNativeRecognizerSoon(1000);
            }
        }, delayMs);
    }

    private void stopNativeRecognizer() {
        if (recognizer != null) {
            try { recognizer.cancel(); recognizer.destroy(); } catch (Exception ignored) {}
            recognizer = null;
        }
    }

    @Override
    public void onDestroy() {
        running = false;
        handler.removeCallbacksAndMessages(null);
        stopNativeRecognizer();
        if (wakeLock != null && wakeLock.isHeld()) {
            try { wakeLock.release(); } catch (Exception ignored) {}
        }
        super.onDestroy();
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }
}
"""
bg_java.write_text(bg_code, encoding="utf-8")

main_java = pathlib.Path("android/app/src/main/java/com/viri/assistant/MainActivity.java")
main_java.parent.mkdir(parents=True, exist_ok=True)
java_code = """package com.viri.assistant;

import android.Manifest;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.hardware.camera2.CameraCharacteristics;
import android.hardware.camera2.CameraManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.provider.MediaStore;
import android.provider.Settings;
import android.speech.tts.TextToSpeech;
import android.webkit.JavascriptInterface;
import android.webkit.PermissionRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import androidx.core.app.ActivityCompat;
import androidx.core.content.ContextCompat;
import com.getcapacitor.BridgeActivity;
import com.getcapacitor.BridgeWebChromeClient;
import java.lang.ref.WeakReference;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import org.json.JSONObject;

public class MainActivity extends BridgeActivity {
    private static final int REQ_PERMISSIONS = 1001;
    private static WeakReference<WebView> sWebViewRef = new WeakReference<>(null);
    private TextToSpeech tts;
    private volatile boolean ttsReady = false;
    private volatile boolean bgEnabled = false;

    public static void dispatchBackgroundSpeech(String transcript) {
        WebView wv = sWebViewRef.get();
        if (wv == null || transcript == null) return;
        String quoted = JSONObject.quote(transcript);
        wv.post(() -> wv.evaluateJavascript("window.onViriBackgroundSpeech && window.onViriBackgroundSpeech(" + quoted + ");", null));
    }

    @Override
    public void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        requestAppPermissions();

        tts = new TextToSpeech(this, status -> {
            if (status == TextToSpeech.SUCCESS) {
                ttsReady = true;
                tts.setLanguage(new Locale("hi", "IN"));
            }
        });

        WebView webView = getBridge() != null ? getBridge().getWebView() : null;
        if (webView != null) {
            sWebViewRef = new WeakReference<>(webView);
            WebSettings settings = webView.getSettings();
            settings.setMediaPlaybackRequiresUserGesture(false);
            settings.setJavaScriptEnabled(true);
            settings.setDomStorageEnabled(true);
            settings.setAllowFileAccess(false);
            settings.setAllowContentAccess(false);

            webView.addJavascriptInterface(new TorchBridge(this), "AndroidTorch");
            webView.addJavascriptInterface(new TtsBridge(), "AndroidTTS");
            webView.addJavascriptInterface(new SystemBridge(this), "AndroidSystem");
            webView.addJavascriptInterface(new BackgroundBridge(), "AndroidBackground");

            webView.setWebChromeClient(new BridgeWebChromeClient(getBridge()) {
                @Override
                public void onPermissionRequest(final PermissionRequest request) {
                    String origin = request.getOrigin() != null ? request.getOrigin().toString() : "";
                    if (origin.startsWith("https://localhost") || origin.startsWith("http://localhost")) {
                        runOnUiThread(() -> request.grant(request.getResources()));
                    } else {
                        super.onPermissionRequest(request);
                    }
                }
            });
        }
    }

    @Override
    public void onResume() {
        super.onResume();
        if (bgEnabled && ViriBackgroundService.running) {
            Intent i = new Intent(this, ViriBackgroundService.class);
            i.putExtra(ViriBackgroundService.EXTRA_IN_FG, true);
            startService(i);
        }
    }

    @Override
    public void onPause() {
        if (bgEnabled) {
            Intent i = new Intent(this, ViriBackgroundService.class);
            i.putExtra(ViriBackgroundService.EXTRA_IN_FG, false);
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) startForegroundService(i);
            else startService(i);
        }
        super.onPause();
    }

    @Override
    public void onDestroy() {
        if (tts != null) {
            try { tts.stop(); tts.shutdown(); } catch (Exception ignored) {}
            tts = null; ttsReady = false;
        }
        super.onDestroy();
    }

    private void requestAppPermissions() {
        List<String> needed = new ArrayList<>();
        needed.add(Manifest.permission.RECORD_AUDIO);
        needed.add(Manifest.permission.CAMERA);
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            needed.add(Manifest.permission.POST_NOTIFICATIONS);
        }
        List<String> toAsk = new ArrayList<>();
        for (String perm : needed) {
            if (ContextCompat.checkSelfPermission(this, perm) != PackageManager.PERMISSION_GRANTED) toAsk.add(perm);
        }
        if (!toAsk.isEmpty()) ActivityCompat.requestPermissions(this, toAsk.toArray(new String[0]), REQ_PERMISSIONS);
    }

    private class BackgroundBridge {
        @JavascriptInterface
        public boolean start() {
            bgEnabled = true;
            try {
                Intent i = new Intent(MainActivity.this, ViriBackgroundService.class);
                i.putExtra(ViriBackgroundService.EXTRA_IN_FG, true);
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) startForegroundService(i);
                else startService(i);
                return true;
            } catch (Exception ignored) { return false; }
        }
        @JavascriptInterface
        public boolean stop() {
            bgEnabled = false;
            try {
                stopService(new Intent(MainActivity.this, ViriBackgroundService.class));
                return true;
            } catch (Exception ignored) { return false; }
        }
        @JavascriptInterface
        public boolean isRunning() {
            return ViriBackgroundService.running;
        }
    }

    private class TtsBridge {
        @JavascriptInterface
        public boolean speak(String text, String langTag, double rate, double pitch) {
            if (!ttsReady || tts == null || text == null || text.trim().isEmpty()) return false;
            try {
                String safeText = text.trim();
                if (safeText.length() > 1000) safeText = safeText.substring(0, 1000);
                Locale target = new Locale("hi", "IN");
                tts.setLanguage(target);
                tts.setSpeechRate((float) Math.max(0.6, Math.min(1.6, rate)));
                tts.setPitch((float) Math.max(0.6, Math.min(1.6, pitch)));
                tts.speak(safeText, TextToSpeech.QUEUE_FLUSH, null, "viri-" + System.currentTimeMillis());
                return true;
            } catch (Exception ignored) { return false; }
        }
        @JavascriptInterface
        public void stop() {
            if (tts != null) try { tts.stop(); } catch (Exception ignored) {}
        }
    }

    private static class TorchBridge {
        private final Context context;
        TorchBridge(Context ctx) { this.context = ctx.getApplicationContext(); }
        @JavascriptInterface
        public boolean setTorch(boolean on) {
            if (Build.VERSION.SDK_INT < Build.VERSION_CODES.M) return false;
            try {
                CameraManager manager = (CameraManager) context.getSystemService(Context.CAMERA_SERVICE);
                if (manager == null) return false;
                for (String id : manager.getCameraIdList()) {
                    CameraCharacteristics chars = manager.getCameraCharacteristics(id);
                    Boolean hasFlash = chars.get(CameraCharacteristics.FLASH_INFO_AVAILABLE);
                    Integer facing = chars.get(CameraCharacteristics.LENS_FACING);
                    if (Boolean.TRUE.equals(hasFlash) && facing != null && facing == CameraCharacteristics.LENS_FACING_BACK) {
                        manager.setTorchMode(id, on);
                        return true;
                    }
                }
            } catch (Exception ignored) { return false; }
            return false;
        }
    }

    private static class SystemBridge {
        private final Context context;
        SystemBridge(Context ctx) { this.context = ctx; }

        @JavascriptInterface
        public boolean openUrl(String url) {
            if (url == null || !url.startsWith("https://")) return false;
            try {
                Intent i = new Intent(Intent.ACTION_VIEW, Uri.parse(url));
                i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                context.startActivity(i);
                return true;
            } catch (Exception ignored) { return false; }
        }

        @JavascriptInterface
        public boolean call(String number) {
            if (number == null || !number.matches("\\\\d{3,15}")) return false;
            try {
                Intent i = new Intent(Intent.ACTION_DIAL, Uri.parse("tel:" + number));
                i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                context.startActivity(i);
                return true;
            } catch (Exception ignored) { return false; }
        }

        @JavascriptInterface
        public boolean openCamera(boolean front) {
            try {
                Intent i = new Intent(MediaStore.INTENT_ACTION_STILL_IMAGE_CAMERA);
                if (front) i.putExtra("android.intent.extras.CAMERA_FACING", 1);
                i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                context.startActivity(i);
                return true;
            } catch (Exception ignored) { return false; }
        }

        @JavascriptInterface
        public boolean openSetting(String name) {
            String action = Settings.ACTION_SETTINGS;
            if ("bluetooth".equals(name)) action = Settings.ACTION_BLUETOOTH_SETTINGS;
            else if ("wifi".equals(name)) action = Settings.ACTION_WIFI_SETTINGS;
            else if ("data".equals(name)) action = Settings.ACTION_DATA_ROAMING_SETTINGS;
            try {
                Intent i = new Intent(action);
                i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                context.startActivity(i);
                return true;
            } catch (Exception ignored) { return false; }
        }
    }
}
"""
main_java.write_text(java_code, encoding="utf-8")
