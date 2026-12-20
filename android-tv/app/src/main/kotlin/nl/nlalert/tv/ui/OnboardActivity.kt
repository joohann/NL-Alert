package nl.nlalert.tv.ui

import android.app.Activity
import android.content.Intent
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.View
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import nl.nlalert.tv.R
import nl.nlalert.tv.data.Prefs
import nl.nlalert.tv.databinding.ActivityOnboardBinding
import nl.nlalert.tv.net.HaDiscovery
import nl.nlalert.tv.net.HaOAuth
import nl.nlalert.tv.net.PairingServer
import nl.nlalert.tv.util.NetUtil
import nl.nlalert.tv.util.Qr
import java.security.SecureRandom

/**
 * First-run pairing. Finds Home Assistant on the network (mDNS), then shows a QR
 * the user scans with a phone to log in to HA. HA redirects back to a local
 * server on the TV, which hands us the code; we swap it for tokens. No address
 * and no token are ever typed on the remote.
 */
class OnboardActivity : AppCompatActivity() {

    private lateinit var binding: ActivityOnboardBinding
    private lateinit var prefs: Prefs
    private lateinit var discovery: HaDiscovery
    private lateinit var oauth: HaOAuth
    private val main = Handler(Looper.getMainLooper())

    private var server: PairingServer? = null
    private var clientId: String = ""
    private var state: String = ""
    private var pairingStarted = false
    private var finished = false

    private val noServerTimeout = Runnable { if (!pairingStarted) showManual() }

    // The disclaimer must be acknowledged before the first pairing. If the user
    // backs out instead of confirming, pairing does not start.
    private val disclaimer = registerForActivityResult(
        ActivityResultContracts.StartActivityForResult()
    ) { result ->
        if (result.resultCode == Activity.RESULT_OK) {
            prefs.disclaimerAccepted = true
            startDiscovery()
        } else {
            finish()
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        binding = ActivityOnboardBinding.inflate(layoutInflater)
        setContentView(binding.root)
        prefs = Prefs(this)
        discovery = HaDiscovery(this)
        oauth = HaOAuth(prefs)

        binding.btnManual.setOnClickListener {
            val url = binding.etManualUrl.text.toString().trim().trimEnd('/')
            if (url.startsWith("http")) startPairing(getString(R.string.onb_manual_name), url)
        }
        binding.btnCancel.setOnClickListener { finish() }

        if (prefs.disclaimerAccepted) {
            startDiscovery()
        } else {
            disclaimer.launch(
                Intent(this, DisclaimerActivity::class.java)
                    .putExtra(DisclaimerActivity.EXTRA_ONBOARD, true)
            )
        }
    }

    private fun startDiscovery() {
        binding.tvOnbStatus.setText(R.string.onb_searching)
        binding.tvOnbSub.setText(R.string.onb_searching_sub)
        binding.progress.visibility = View.VISIBLE
        discovery.start { found ->
            if (!pairingStarted) startPairing(found.name, found.baseUrl)
        }
        main.postDelayed(noServerTimeout, DISCOVERY_TIMEOUT_MS)
    }

    private fun showManual() {
        binding.progress.visibility = View.GONE
        binding.tvOnbStatus.setText(R.string.onb_not_found)
        binding.tvOnbSub.visibility = View.VISIBLE
        binding.tvOnbSub.setText(R.string.onb_not_found_sub)
        binding.manualGroup.visibility = View.VISIBLE
        binding.etManualUrl.requestFocus()
    }

    private fun startPairing(serverName: String, baseUrl: String) {
        if (pairingStarted) return
        pairingStarted = true
        main.removeCallbacks(noServerTimeout)
        discovery.stop()
        binding.manualGroup.visibility = View.GONE
        binding.progress.visibility = View.GONE

        prefs.baseUrl = baseUrl
        prefs.serverName = serverName

        val ip = NetUtil.localIpv4()
        if (ip == null) {
            fail(getString(R.string.onb_no_network)); return
        }
        state = randomState()
        val redirectUri = startServer(ip)
        if (redirectUri == null) {
            fail(getString(R.string.onb_server_failed)); return
        }

        val authorizeUrl = HaOAuth.authorizeUrl(baseUrl, clientId, redirectUri, state)
        showQr(serverName, authorizeUrl)
    }

    /** Bind the pairing server on the first free port; returns the redirect URI. */
    private fun startServer(ip: String): String? {
        for (port in PORT_RANGE) {
            val redirectUri = "http://$ip:$port/callback"
            val s = PairingServer(port, redirectUri, state, getString(R.string.app_name)) { code -> main.post { onCode(code) } }
            if (runCatching { s.start(SOCKET_TIMEOUT_MS, false) }.isSuccess) {
                server = s
                clientId = "http://$ip:$port/"
                return redirectUri
            }
            s.stop()
        }
        return null
    }

    private fun showQr(serverName: String, authorizeUrl: String) {
        binding.tvOnbStatus.setText(R.string.onb_scan)
        binding.tvOnbSub.visibility = View.GONE
        binding.stepsGroup.visibility = View.VISIBLE
        binding.tvServerPill.text = serverName
        binding.qrCard.visibility = View.VISIBLE
        binding.imgQr.post {
            val size = binding.imgQr.width.takeIf { it > 0 } ?: 640
            binding.imgQr.setImageBitmap(Qr.bitmap(authorizeUrl, size))
        }
        binding.btnCancel.requestFocus()
    }

    private fun onCode(code: String) {
        if (finished) return
        binding.tvOnbStatus.setText(R.string.onb_finishing)
        binding.tvOnbSub.text = ""
        binding.qrCard.visibility = View.GONE
        binding.progress.visibility = View.VISIBLE
        oauth.exchangeCode(code, clientId) { ok ->
            binding.progress.visibility = View.GONE
            if (ok) {
                finished = true
                server?.stop(); server = null
                finish()
            } else {
                fail(getString(R.string.onb_exchange_failed))
            }
        }
    }

    private fun fail(message: String) {
        server?.stop(); server = null
        binding.progress.visibility = View.GONE
        binding.qrCard.visibility = View.GONE
        binding.stepsGroup.visibility = View.GONE
        binding.tvOnbStatus.setText(R.string.onb_failed)
        binding.tvOnbSub.visibility = View.VISIBLE
        binding.tvOnbSub.text = message
        binding.manualGroup.visibility = View.VISIBLE
        binding.etManualUrl.requestFocus()
        pairingStarted = false
    }

    private fun randomState(): String {
        val bytes = ByteArray(16)
        SecureRandom().nextBytes(bytes)
        return bytes.joinToString("") { "%02x".format(it) }
    }

    override fun onDestroy() {
        super.onDestroy()
        main.removeCallbacks(noServerTimeout)
        discovery.stop()
        server?.stop()
    }

    companion object {
        private val PORT_RANGE = 8723..8733
        private const val SOCKET_TIMEOUT_MS = 10_000
        private const val DISCOVERY_TIMEOUT_MS = 6_000L
    }
}
