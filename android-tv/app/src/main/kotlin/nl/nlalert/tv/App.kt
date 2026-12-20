package nl.nlalert.tv

import android.app.Application
import org.osmdroid.config.Configuration

class App : Application() {
    override fun onCreate() {
        super.onCreate()
        // OpenStreetMap asks tile clients to set a unique agent; keep it generic
        // so no personal data leaves the device.
        Configuration.getInstance().userAgentValue = "nl-alert-tv"
    }
}
