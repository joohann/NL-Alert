package nl.nlalert.tv.ui

import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.View
import android.view.WindowManager
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import nl.nlalert.tv.R
import nl.nlalert.tv.audio.AttentionTone
import nl.nlalert.tv.config.AppConfig
import nl.nlalert.tv.data.Alert
import nl.nlalert.tv.data.Prefs
import nl.nlalert.tv.databinding.ActivityAlertBinding
import nl.nlalert.tv.net.HaRest
import org.osmdroid.tileprovider.tilesource.TileSourceFactory
import org.osmdroid.util.GeoPoint
import org.osmdroid.views.overlay.Marker
import java.text.SimpleDateFormat
import java.util.Locale

/** Fullscreen alert in NL-Alert house style, over standby and the lock screen. */
class AlertActivity : AppCompatActivity() {

    private lateinit var binding: ActivityAlertBinding
    private lateinit var prefs: Prefs
    private lateinit var rest: HaRest
    private val handler = Handler(Looper.getMainLooper())
    private val attentionTone by lazy { AttentionTone(this) }
    private var isPreview = false

    private val poll = object : Runnable {
        override fun run() {
            rest.isActive { active ->
                if (!active) finish() else handler.postDelayed(this, POLL_MS)
            }
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        turnScreenOn()
        binding = ActivityAlertBinding.inflate(layoutInflater)
        setContentView(binding.root)
        prefs = Prefs(this)
        rest = HaRest(prefs)

        @Suppress("DEPRECATION")
        val alert = (intent.getSerializableExtra(Alert.EXTRA) as? Alert) ?: run {
            finish(); return
        }
        isPreview = alert.id == "preview"

        bind(alert)
        binding.btnDismiss.setOnClickListener { finish() }
        binding.btnDismiss.requestFocus()

        scheduleTimeout(alert)
        if (prefs.soundEnabled) attentionTone.play()

        // Close as soon as Home Assistant reports the alert is over. A preview
        // has nothing to poll, so it just runs out its timeout.
        if (!isPreview) handler.postDelayed(poll, POLL_MS)
    }

    private fun bind(alert: Alert) {
        binding.tvScope.text = scopeBadge(alert)
        binding.tvArea.text = alert.scope?.let { scopeArea(alert) } ?: ""
        binding.tvArea.visibility = if (binding.tvArea.text.isBlank()) View.GONE else View.VISIBLE
        binding.tvMessage.text = alert.message
        binding.tvTime.text = formatTime(alert.startAt)

        val wantMap = prefs.mapEnabled && alert.latitude != null && alert.longitude != null
        if (wantMap) setupMap(alert.latitude!!, alert.longitude!!) else hideMap()
    }

    private fun setupMap(lat: Double, lon: Double) {
        binding.mapCard.visibility = View.VISIBLE
        binding.map.apply {
            setTileSource(TileSourceFactory.MAPNIK)
            setMultiTouchControls(false)
            isTilesScaledToDpi = true
            controller.setZoom(12.0)
            controller.setCenter(GeoPoint(lat, lon))
            overlays.add(Marker(this).apply {
                position = GeoPoint(lat, lon)
                setAnchor(Marker.ANCHOR_CENTER, Marker.ANCHOR_CENTER)
                icon = ContextCompat.getDrawable(context, R.drawable.ic_map_pin)
            })
        }
    }

    private fun hideMap() {
        binding.mapCard.visibility = View.GONE
    }

    private fun scopeBadge(alert: Alert): String = when {
        alert.isTest -> getString(R.string.badge_test)
        alert.isLocal -> getString(R.string.badge_urgent)
        else -> getString(R.string.badge_national)
    }

    private fun scopeArea(alert: Alert): String = when {
        alert.isLocal -> getString(R.string.area_local)
        alert.isTest -> getString(R.string.area_test)
        else -> getString(R.string.area_national)
    }

    private fun formatTime(iso: String?): String {
        if (iso.isNullOrBlank()) return nowLabel()
        return try {
            val parser = SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss", Locale.getDefault())
            val d = parser.parse(iso.take(19)) ?: return iso
            SimpleDateFormat("d MMM, HH:mm", Locale.getDefault()).format(d)
        } catch (e: Exception) {
            iso
        }
    }

    private fun nowLabel(): String =
        SimpleDateFormat("d MMM, HH:mm", Locale.getDefault()).format(System.currentTimeMillis())

    private fun scheduleTimeout(alert: Alert) {
        val millis = stopInMillis(alert.stopAt) ?: (AppConfig.FALLBACK_ALERT_MINUTES * 60_000L)
        handler.postDelayed({ finish() }, millis.coerceIn(5_000L, 6 * 60 * 60_000L))
    }

    private fun stopInMillis(iso: String?): Long? {
        if (iso.isNullOrBlank()) return null
        return try {
            val parser = SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss", Locale.getDefault())
            val stop = parser.parse(iso.take(19)) ?: return null
            stop.time - System.currentTimeMillis()
        } catch (e: Exception) {
            null
        }
    }

    private fun turnScreenOn() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O_MR1) {
            setShowWhenLocked(true)
            setTurnScreenOn(true)
        } else {
            @Suppress("DEPRECATION")
            window.addFlags(
                WindowManager.LayoutParams.FLAG_SHOW_WHEN_LOCKED or
                    WindowManager.LayoutParams.FLAG_TURN_SCREEN_ON,
            )
        }
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
    }

    override fun onDestroy() {
        handler.removeCallbacksAndMessages(null)
        attentionTone.stop()
        binding.map.onDetach()
        super.onDestroy()
    }

    companion object {
        private const val POLL_MS = 20_000L
    }

    override fun onResume() {
        super.onResume()
        binding.map.onResume()
    }

    override fun onPause() {
        binding.map.onPause()
        super.onPause()
    }
}
