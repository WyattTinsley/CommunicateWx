package com.communicateweather.app

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.time.OffsetDateTime

private fun store(c: Context) = c.getSharedPreferences("widget", Context.MODE_PRIVATE)

/** The town on screen, written by the app and read by the widget. */
class Town(val json: String) {
    private val o = JSONObject(json)
    val name: String = o.getString("n")
    val spot = "${o.getDouble("la")},${o.getDouble("lo")}"
    private val celsius = o.optBoolean("c")
    fun degrees(f: Int) = "${if (celsius) Math.round((f - 32) * 5 / 9.0) else f}°"

    companion object {
        fun saved(c: Context): Town? = store(c).getString("town", null)?.let { runCatching { Town(it) }.getOrNull() }

        /** True when it is a different town (or °F/°C) than before. "{}" means there is no town any more. */
        fun save(c: Context, json: String): Boolean {
            if (store(c).getString("town", null) == json) return false
            store(c).edit().putString("town", json).apply()
            return true
        }
    }
}

/** What the widget shows, straight from the National Weather Service. The last good answer is kept for when the service doesn't reply. */
class Weather(private val o: JSONObject) {
    class Hour(val at: Long, val temp: Int, val sky: String, val day: Boolean, val chance: Int)

    val made = o.getLong("made")
    val spot: String = o.getString("spot")
    val high = if (o.has("high")) o.getInt("high") else null
    val low = if (o.has("low")) o.getInt("low") else null
    fun hours(now: Long) = o.getJSONArray("hours").objects().map { Hour(it.getLong("at"), it.getInt("temp"), it.getString("sky"), it.getBoolean("day"), it.getInt("chance")) }.filter { it.at + HOUR > now }
    fun alert(now: Long): String? = if (o.has("alert") && o.optLong("ends", Long.MAX_VALUE) > now) o.getString("alert") else null
    override fun toString() = o.toString()

    companion object {
        const val HOUR = 3_600_000L

        /** The last answer for this town, if it is under 6 hours old. */
        fun saved(c: Context, t: Town, now: Long) = store(c).getString("weather", null)?.let { runCatching { Weather(JSONObject(it)) }.getOrNull() }?.takeIf { it.spot == t.spot && now - it.made < 6 * HOUR }
        fun keep(c: Context, w: Weather) = store(c).edit().putString("weather", w.toString()).apply()

        fun fetch(t: Town): Weather {
            val links = get("https://api.weather.gov/points/${t.spot}").getJSONObject("properties")
            return read(t.spot, get(links.getString("forecastHourly")), get(links.getString("forecast")), get("https://api.weather.gov/alerts/active?point=${t.spot}"), System.currentTimeMillis())
        }

        fun read(spot: String, hourly: JSONObject, daily: JSONObject, alerts: JSONObject, now: Long): Weather {
            val o = JSONObject().put("made", now).put("spot", spot)
            o.put("hours", JSONArray(periods(hourly).take(36).map {
                JSONObject().put("at", time(it.getString("startTime"))).put("temp", it.getInt("temperature")).put("sky", it.getString("shortForecast"))
                    .put("day", it.getBoolean("isDaytime")).put("chance", it.optJSONObject("probabilityOfPrecipitation")?.optInt("value") ?: 0)
            }))
            val days = periods(daily)
            days.firstOrNull { it.getBoolean("isDaytime") }?.let { o.put("high", it.getInt("temperature")) }
            days.firstOrNull { !it.getBoolean("isDaytime") }?.let { o.put("low", it.getInt("temperature")) }
            alerts.getJSONArray("features").objects().map { it.getJSONObject("properties") }
                .filter { it.getString("status") == "Actual" && it.getString("messageType") != "Cancel" }
                .minByOrNull { rank(it.getString("event")) }?.let { a ->
                    o.put("alert", a.getString("event"))
                    listOf("ends", "expires").firstOrNull { !a.isNull(it) }?.let { o.put("ends", time(a.getString(it))) }
                }
            return Weather(o)
        }

        private fun periods(o: JSONObject) = o.getJSONObject("properties").getJSONArray("periods").objects()
        private fun JSONArray.objects() = (0 until length()).map { getJSONObject(it) }
        private fun time(s: String) = OffsetDateTime.parse(s).toInstant().toEpochMilli()
        private fun rank(event: String) = listOf("Warning", "Watch", "Advisory").indexOfFirst { it in event }.let { if (it < 0) 3 else it }

        /** weather.gov often fails once, then answers. */
        private fun get(url: String): JSONObject {
            var last = IOException("no answer")
            repeat(2) { attempt ->
                if (attempt > 0) Thread.sleep(1200)
                val link = URL(url).openConnection() as HttpURLConnection
                try {
                    link.connectTimeout = 12_000
                    link.readTimeout = 12_000
                    link.setRequestProperty("User-Agent", "CommunicateWeather Android app")
                    link.setRequestProperty("Accept", "application/geo+json")
                    if (link.responseCode == 200) return JSONObject(link.inputStream.bufferedReader().readText())
                    last = IOException("weather.gov said ${link.responseCode}")
                } catch (e: IOException) { last = e } finally { link.disconnect() }
            }
            throw last
        }
    }
}

/** The picture for a weather.gov sky description: the same choice as kind() in site/phone.js. */
fun kind(sky: String, day: Boolean): String {
    val t = sky.lowercase()
    fun has(p: String, s: String = t) = Regex(p).containsMatchIn(s)
    val snow = has("snow|flurr|blizzard")
    val rain = has("rain|drizzle|shower|thunder", t.replace(Regex("snow showers?"), ""))
    return when {
        has("sleet|freez|ice|wintry") && !has("^.*(patchy)? freezing fog$") || snow && rain -> "mix"
        snow -> "snow"
        rain -> "rain"
        has("partly|mostly (sunny|clear)") -> if (day) "part" else "night"
        has("sunny|clear|fair") -> if (day) "sun" else "moon"
        else -> "cloud"
    }
}
