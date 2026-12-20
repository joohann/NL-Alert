package nl.nlalert.tv.net

import android.content.Context
import android.net.nsd.NsdManager
import android.net.nsd.NsdServiceInfo
import android.os.Handler
import android.os.Looper
import java.util.concurrent.ConcurrentLinkedQueue

/**
 * Finds Home Assistant on the local network with mDNS/zeroconf (the same record
 * the HA companion apps use), so the user never types a server address. Home
 * Assistant advertises `_home-assistant._tcp` with a TXT record carrying
 * `base_url` / `internal_url`; we prefer those and fall back to host:port.
 */
class HaDiscovery(context: Context) {

    data class Server(val name: String, val baseUrl: String)

    private val nsd = context.applicationContext
        .getSystemService(Context.NSD_SERVICE) as NsdManager
    private val main = Handler(Looper.getMainLooper())

    private var discoveryListener: NsdManager.DiscoveryListener? = null
    private var onFound: ((Server) -> Unit)? = null
    private val seen = HashSet<String>()
    private val resolveQueue = ConcurrentLinkedQueue<NsdServiceInfo>()
    private var resolving = false

    /** Begin browsing. [onFound] is called on the main thread per instance. */
    fun start(onFound: (Server) -> Unit) {
        if (discoveryListener != null) return
        this.onFound = onFound
        val listener = object : NsdManager.DiscoveryListener {
            override fun onDiscoveryStarted(serviceType: String) {}
            override fun onDiscoveryStopped(serviceType: String) {}
            override fun onStartDiscoveryFailed(serviceType: String, errorCode: Int) {}
            override fun onStopDiscoveryFailed(serviceType: String, errorCode: Int) {}
            override fun onServiceLost(serviceInfo: NsdServiceInfo) {}
            override fun onServiceFound(serviceInfo: NsdServiceInfo) {
                resolveQueue.add(serviceInfo)
                pumpResolve()
            }
        }
        discoveryListener = listener
        runCatching { nsd.discoverServices(SERVICE_TYPE, NsdManager.PROTOCOL_DNS_SD, listener) }
    }

    fun stop() {
        discoveryListener?.let { runCatching { nsd.stopServiceDiscovery(it) } }
        discoveryListener = null
        onFound = null
        resolveQueue.clear()
        resolving = false
    }

    // NsdManager resolves one service at a time on older platforms, so serialize.
    private fun pumpResolve() {
        if (resolving) return
        val next = resolveQueue.poll() ?: return
        resolving = true
        nsd.resolveService(next, object : NsdManager.ResolveListener {
            override fun onResolveFailed(serviceInfo: NsdServiceInfo, errorCode: Int) {
                resolving = false; pumpResolve()
            }
            override fun onServiceResolved(serviceInfo: NsdServiceInfo) {
                toServer(serviceInfo)?.let { server ->
                    if (seen.add(server.baseUrl)) main.post { onFound?.invoke(server) }
                }
                resolving = false; pumpResolve()
            }
        })
    }

    private fun toServer(info: NsdServiceInfo): Server? {
        val txt = info.attributes.orEmpty()
        val base = txt["base_url"]?.toString(Charsets.UTF_8)?.trim()?.ifBlank { null }
            ?: txt["internal_url"]?.toString(Charsets.UTF_8)?.trim()?.ifBlank { null }
            ?: info.host?.hostAddress?.let { "http://$it:${info.port}" }
            ?: return null
        val name = txt["location_name"]?.toString(Charsets.UTF_8)?.trim()?.ifBlank { null }
            ?: info.serviceName
        return Server(name, base.trimEnd('/'))
    }

    companion object {
        private const val SERVICE_TYPE = "_home-assistant._tcp."
    }
}
