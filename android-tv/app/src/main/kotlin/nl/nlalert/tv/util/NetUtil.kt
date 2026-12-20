package nl.nlalert.tv.util

import java.net.Inet4Address
import java.net.NetworkInterface

/** Network helpers for the pairing server's local address. */
object NetUtil {

    /**
     * The TV's LAN IPv4 address (Ethernet or Wi-Fi). We need a routable address
     * the phone can reach for the OAuth redirect, so loopback and link-local are
     * skipped in favour of a site-local one.
     */
    fun localIpv4(): String? {
        val candidates = runCatching {
            NetworkInterface.getNetworkInterfaces().toList()
                .filter { it.isUp && !it.isLoopback }
                .flatMap { it.inetAddresses.toList() }
                .filterIsInstance<Inet4Address>()
                .filterNot { it.isLoopbackAddress || it.isLinkLocalAddress }
        }.getOrDefault(emptyList())
        return candidates.firstOrNull { it.isSiteLocalAddress }?.hostAddress
            ?: candidates.firstOrNull()?.hostAddress
    }
}
