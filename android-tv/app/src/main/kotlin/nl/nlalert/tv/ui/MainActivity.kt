package nl.nlalert.tv.ui

import android.app.Activity
import android.content.Intent
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.View
import androidx.activity.result.ActivityResultLauncher
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import nl.nlalert.tv.R
import nl.nlalert.tv.config.AppConfig
import nl.nlalert.tv.data.Alert
import nl.nlalert.tv.data.Prefs
import nl.nlalert.tv.databinding.ActivityMainBinding
import nl.nlalert.tv.net.AlertAnswer
import nl.nlalert.tv.net.HaRest
import nl.nlalert.tv.net.Provisioning

/**
 * Launcher screen. Home Assistant starts the app (over ADB) when an alert
 * fires; on launch we read the current alert and, if one is active, jump
 * straight to the fullscreen [AlertActivity]. Otherwise it is a status screen.
 */
class MainActivity : AppCompatActivity() {

    private lateinit var binding: ActivityMainBinding
    private lateinit var prefs: Prefs
    private lateinit var rest: HaRest
    private val handler = Handler(Looper.getMainLooper())
    private var checking = false

    /** Set while Home Assistant's launch still has to be answered. */
    private var fromHomeAssistant = false
    private var testId: String? = null

    /** The alert already shown, so dismissing it does not bring it right back. */
    private var shownKey: String? = null
    private var disclaimerLaunched = false
    private lateinit var disclaimerLauncher: ActivityResultLauncher<Intent>

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        binding = ActivityMainBinding.inflate(layoutInflater)
        setContentView(binding.root)
        prefs = Prefs(this)
        rest = HaRest(prefs)
        // Only a fresh launch counts; a restored screen has been answered.
        if (savedInstanceState == null) {
            fromHomeAssistant = intent.getBooleanExtra(AppConfig.EXTRA_FROM_HA, false)
            testId = intent.getStringExtra(AppConfig.EXTRA_TEST_ID)
        }

        // Shown once when Home Assistant auto-paired the TV (the QR flow gates
        // the disclaimer itself); acknowledging it here records consent.
        disclaimerLauncher = registerForActivityResult(
            ActivityResultContracts.StartActivityForResult()
        ) { result ->
            if (result.resultCode == Activity.RESULT_OK) prefs.disclaimerAccepted = true
            disclaimerLaunched = false
            render()
        }

        binding.btnTest.setOnClickListener { showPreview() }
        binding.btnSettings.requestFocus()
    }

    override fun onResume() {
        super.onResume()
        // Home Assistant may have dropped a pairing file into our private dir
        // during install; import it before deciding paired vs not.
        Provisioning.importIfPresent(this, prefs)
        // Even when auto-paired, the disclaimer is acknowledged once on the TV.
        if (prefs.isConfigured && !prefs.disclaimerAccepted) {
            if (!disclaimerLaunched) {
                disclaimerLaunched = true
                disclaimerLauncher.launch(
                    Intent(this, DisclaimerActivity::class.java)
                        .putExtra(DisclaimerActivity.EXTRA_ONBOARD, true)
                )
            }
            return
        }
        render()
    }

    private fun render() {
        if (prefs.isConfigured) {
            // Paired and nothing live: reassure that it is watching. An active
            // alert sends us straight to the fullscreen screen (see fetchAndShow).
            binding.imgStatus.visibility = View.VISIBLE
            binding.tvStatus.text = getString(R.string.status_no_alerts)
            binding.tvHint.visibility = View.GONE
            binding.btnSettings.text = getString(R.string.btn_settings)
            binding.btnSettings.setOnClickListener {
                startActivity(Intent(this, SettingsActivity::class.java))
            }
            if (!checking) {
                checking = true
                fetchAndShow(AppConfig.FETCH_ATTEMPTS)
            }
        } else {
            binding.imgStatus.visibility = View.GONE
            binding.tvStatus.text = getString(R.string.status_not_configured)
            binding.tvHint.visibility = View.VISIBLE
            binding.tvHint.text = getString(R.string.main_hint_setup)
            // Unpaired: the primary action is to scan the QR and connect.
            binding.btnSettings.text = getString(R.string.btn_connect)
            binding.btnSettings.setOnClickListener {
                startActivity(Intent(this, OnboardActivity::class.java))
            }
        }
    }

    /** Pull the current alert from HA; open the alert screen if one is live. */
    private fun fetchAndShow(attemptsLeft: Int) {
        rest.loadCurrentAlert(testId) { answer ->
            if (isFinishing || isDestroyed) return@loadCurrentAlert
            when (answer) {
                is AlertAnswer.Active -> {
                    checking = false
                    show(answer.alert)
                }
                AlertAnswer.Quiet -> checking = false
                AlertAnswer.Failed ->
                    if (attemptsLeft > 1) {
                        handler.postDelayed(
                            { fetchAndShow(attemptsLeft - 1) }, AppConfig.FETCH_RETRY_MS
                        )
                    } else {
                        checking = false
                        showUnreachable()
                    }
            }
        }
    }

    private fun show(alert: Alert) {
        val key = alert.id ?: alert.message
        if (key == shownKey) return
        shownKey = key
        testId = null
        startActivity(Intent(this, AlertActivity::class.java).putExtra(Alert.EXTRA, alert))
        // Opened by Home Assistant: step aside, so closing the alert returns to
        // whatever was on the TV instead of to this screen.
        if (fromHomeAssistant) finish()
    }

    /** Never claim "no alerts" when we could not ask. */
    private fun showUnreachable() {
        binding.imgStatus.visibility = View.GONE
        binding.tvStatus.text = getString(R.string.status_unreachable)
        binding.tvHint.text = getString(R.string.main_hint_unreachable)
        binding.tvHint.visibility = View.VISIBLE
    }

    override fun onDestroy() {
        handler.removeCallbacksAndMessages(null)
        super.onDestroy()
    }

    private fun showPreview() {
        val sample = Alert(
            id = Alert.PREVIEW_ID,
            message = getString(R.string.preview_message),
            type = "test",
            scope = "national",
            startAt = null,
            stopAt = null,
            latitude = 52.3676,
            longitude = 4.9041,
        )
        startActivity(
            Intent(this, AlertActivity::class.java).putExtra(Alert.EXTRA, sample)
        )
    }
}
