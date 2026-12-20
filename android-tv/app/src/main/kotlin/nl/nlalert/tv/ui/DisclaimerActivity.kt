package nl.nlalert.tv.ui

import android.app.Activity
import android.content.Intent
import android.os.Bundle
import androidx.appcompat.app.AppCompatActivity
import nl.nlalert.tv.R
import nl.nlalert.tv.databinding.ActivityDisclaimerBinding

/**
 * Plain-language disclaimer: this is a private project, not an official NL-Alert
 * channel, and must never be relied on alone. Shown once before the first
 * pairing and re-readable from settings. The same screen serves both; the button
 * label and result differ only by [EXTRA_ONBOARD].
 */
class DisclaimerActivity : AppCompatActivity() {

    private lateinit var binding: ActivityDisclaimerBinding

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        binding = ActivityDisclaimerBinding.inflate(layoutInflater)
        setContentView(binding.root)

        val onboarding = intent.getBooleanExtra(EXTRA_ONBOARD, false)
        binding.btnDisc.setText(if (onboarding) R.string.disc_ack else R.string.disc_close)
        binding.btnDisc.setOnClickListener {
            setResult(Activity.RESULT_OK)
            finish()
        }
        binding.btnDisc.requestFocus()
    }

    companion object {
        const val EXTRA_ONBOARD = "onboard"
    }
}
