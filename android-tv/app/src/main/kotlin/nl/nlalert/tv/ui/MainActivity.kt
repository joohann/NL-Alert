package nl.nlalert.tv.ui

import android.app.Activity
import android.content.Intent
import android.os.Bundle
import android.view.View
import androidx.activity.result.ActivityResultLauncher
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import nl.nlalert.tv.R
import nl.nlalert.tv.data.Alert
import nl.nlalert.tv.data.Prefs
import nl.nlalert.tv.databinding.ActivityMainBinding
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
    private var checking = false
    private var disclaimerLaunched = false
    private lateinit var disclaimerLauncher: ActivityResultLauncher<Intent>

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        binding = ActivityMainBinding.inflate(layoutInflater)
        setContentView(binding.root)
        prefs = Prefs(this)
        rest = HaRest(prefs)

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
