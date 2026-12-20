package nl.nlalert.tv.ui

import android.content.Intent
import android.os.Bundle
import android.view.View
import androidx.appcompat.app.AppCompatActivity
import nl.nlalert.tv.R
import nl.nlalert.tv.data.Alert
import nl.nlalert.tv.data.Prefs
import nl.nlalert.tv.databinding.ActivityMainBinding
import nl.nlalert.tv.net.HaRest

/**
 * Launcher screen. Home Assistant starts the app (over ADB) when an alert
 * fires; on launch we read the current alert and, if one is active, jump
 * straight to the fullscreen [AlertActivity]. Otherwise it is a status screen.
 */
class MainActivity : AppCompatActivity() {

    private lateinit var binding: ActivityMainBinding
    private lateinit var prefs: Prefs
    private lateinit var rest: HaRest
    private var checking = false

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        binding = ActivityMainBinding.inflate(layoutInflater)
        setContentView(binding.root)
        prefs = Prefs(this)
        rest = HaRest(prefs)

        binding.btnTest.setOnClickListener { showPreview() }
        binding.btnSettings.requestFocus()
    }

    override fun onResume() {
        super.onResume()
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
            fetchAndShow()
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
    private fun fetchAndShow() {
        if (checking) return
        checking = true
        rest.loadCurrentAlert { alert ->
            checking = false
            if (alert != null && !isFinishing) {
                startActivity(
                    Intent(this, AlertActivity::class.java).putExtra(Alert.EXTRA, alert)
                )
            }
        }
    }

    private fun showPreview() {
        val sample = Alert(
            id = "preview",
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
