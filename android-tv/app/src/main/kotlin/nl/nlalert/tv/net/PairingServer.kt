package nl.nlalert.tv.net

import fi.iki.elonen.NanoHTTPD

/**
 * A tiny HTTP server that runs on the TV only during pairing. Home Assistant's
 * login happens in the phone's browser; HA then redirects the phone to this
 * server's `/callback`, which is how the authorization code reaches the TV
 * without anything being typed on the remote.
 *
 * `/` doubles as the OAuth (IndieAuth) client-id page: HA fetches it to show the
 * app's name on the consent screen, and it declares the allowed redirect.
 */
class PairingServer(
    port: Int,
    private val redirectUri: String,
    private val expectedState: String,
    private val appName: String,
    private val onCode: (String) -> Unit,
) : NanoHTTPD(port) {

    @Volatile private var delivered = false

    override fun serve(session: IHTTPSession): Response {
        return when (session.uri.trimEnd('/')) {
            "" -> newFixedLengthResponse(Response.Status.OK, MIME_HTML, clientPage())
            "/callback" -> handleCallback(session)
            else -> newFixedLengthResponse(Response.Status.NOT_FOUND, MIME_HTML, page("404", ""))
        }
    }

    private fun handleCallback(session: IHTTPSession): Response {
        val params = session.parameters
        val code = params["code"]?.firstOrNull()
        val state = params["state"]?.firstOrNull()
        if (code.isNullOrBlank() || state != expectedState) {
            return newFixedLengthResponse(
                Response.Status.BAD_REQUEST, MIME_HTML,
                page("Koppelen mislukt", "Probeer het opnieuw vanaf je tv."),
            )
        }
        if (!delivered) {
            delivered = true
            onCode(code)
        }
        return newFixedLengthResponse(
            Response.Status.OK, MIME_HTML,
            page("Gelukt", "Je tv is gekoppeld. Je kunt dit venster sluiten en weer naar je tv kijken."),
        )
    }

    // IndieAuth client-id document: an h-app name plus the allowed redirect_uri.
    private fun clientPage(): String = """
        <!doctype html><html lang="nl"><head><meta charset="utf-8">
        <title>$appName</title>
        <link rel="redirect_uri" href="$redirectUri">
        </head><body>
        <div class="h-app"><a href="/" class="u-url p-name">$appName</a></div>
        </body></html>
    """.trimIndent()

    private fun page(title: String, body: String): String = """
        <!doctype html><html lang="nl"><head><meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <title>$title</title>
        <style>
          body{margin:0;font-family:-apple-system,system-ui,sans-serif;background:#0d0f12;color:#fff;
               display:flex;min-height:100vh;align-items:center;justify-content:center;text-align:center}
          .c{max-width:22rem;padding:2rem}
          h1{color:#ffe500;font-size:1.6rem;margin:0 0 .5rem}
          p{color:#b8b8b8;line-height:1.5}
        </style></head><body>
        <div class="c"><h1>$title</h1><p>$body</p></div>
        </body></html>
    """.trimIndent()
}
