package com.communicateweather.app

import android.annotation.SuppressLint
import android.content.Context
import android.location.Location
import android.location.LocationManager
import android.os.CancellationSignal
import android.os.Handler
import android.os.Looper
import androidx.core.location.LocationManagerCompat

/** One location fix, without Google's location service. Permission is asked for before this. Answers null when there is none within 12 seconds. */
object Locator {
    @SuppressLint("MissingPermission")
    fun find(c: Context, done: (Location?) -> Unit) {
        val all = c.getSystemService(LocationManager::class.java)
        val from = all.getProviders(true).filter { it != LocationManager.PASSIVE_PROVIDER }
        // with only a rough location allowed, some phones refuse the GPS
        val last = all.getProviders(true).mapNotNull { runCatching { all.getLastKnownLocation(it) }.getOrNull() }.maxByOrNull { it.time }
        if (last != null && System.currentTimeMillis() - last.time < 5 * 60_000) return done(last)
        val stop = CancellationSignal()
        val main = Handler(Looper.getMainLooper())
        var over = false
        fun finish(p: Location?) {
            if (over) return
            over = true
            main.removeCallbacksAndMessages(null)
            stop.cancel()
            done(p ?: last?.takeIf { System.currentTimeMillis() - it.time < 60 * 60_000 })
        }
        main.postDelayed({ finish(null) }, 12_000)
        val asked = from.count { runCatching { LocationManagerCompat.getCurrentLocation(all, it, stop, main::post) { p -> if (p != null) finish(p) } }.isSuccess }
        if (asked == 0) finish(null)
    }
}
