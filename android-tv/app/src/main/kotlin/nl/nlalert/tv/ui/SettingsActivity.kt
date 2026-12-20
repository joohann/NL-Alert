package nl.nlalert.tv.ui

import android.content.Intent
import android.os.Bundle
import androidx.appcompat.app.AppCompatActivity
import nl.nlalert.tv.R
import nl.nlalert.tv.data.Prefs
import nl.nlalert.tv.databinding.ActivitySettingsBinding

/**
 * D-pad friendly settings. The Home Assistant connection is made by scanning a
 * QR code (see [OnboardActivity]); here the user only sees which server is
 * paired, can re-pair, re-read the disclaimer, and toggle the display options.
 * Toggles apply immediately, so there is no separate save step.
 */
class SettingsActivity : AppCompatActivity() {

    private lateinit var binding: ActivitySettingsBinding
    private lateinit var prefs: Prefs

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        binding = ActivitySettingsBinding.inflate(layoutInflater)
        setContentView(binding.root)
        prefs = Prefs(this)

        binding.swSound.isChecked = prefs.soundEnabled
        binding.swMap.isChecked = prefs.mapEnabled

        binding.swSound.setOnCheckedChangeListener { _, checked -> prefs.soundEnabled = checked }
        binding.swMap.setOnCheckedChangeListener { _, checked -> prefs.mapEnabled = checked }

        binding.btnRepair.setOnClickListener {
            startActivity(Intent(this, OnboardActivity::class.java))
        }
        binding.btnDisclaimer.setOnClickListener {
            startActivity(Intent(this, DisclaimerActivity::class.java))
        }
    }

    override fun onResume() {
        super.onResume()
        binding.tvConnected.text = if (prefs.isConfigured) {
            val name = prefs.serverName.ifBlank { prefs.baseUrl }
            getString(R.string.settings_connected, name)
        } else {
            getString(R.string.settings_not_paired)
        }
    }
}
