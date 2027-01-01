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
    val latitude = o.getDouble("la")
    val longitude = o.getDouble("lo")
    val site: String = o.optString("s")   // in Canada: the city page its forecast is on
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

/** What the widget shows, straight from the National Weather Service, or Environment and Climate Change Canada. The last good answer is kept for when the service doesn't reply. */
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
            if (t.site.isNotEmpty()) {
                val root = "https://api.weather.gc.ca/collections"
                val box = "${t.longitude},${t.latitude},${t.longitude + 0.001},${t.latitude + 0.001}"
                return readCanada(t.spot, get("$root/citypageweather-realtime/items/${t.site}?f=json"), get("$root/weather-alerts/items?f=json&limit=100&skipGeometry=true&bbox=$box"), System.currentTimeMillis())
            }
            val links = get("https://api.weather.gov/points/${t.spot}").getJSONObject("properties")
            return read(t.spot, get(links.getString("forecastHourly")), get(links.getString("forecast")), get("https://api.weather.gov/alerts/active?point=${t.spot}"), System.currentTimeMillis())
        }

        /** Cancelled or replaced by another alert, but still on the list for a while. */
        private fun over(a: JSONObject) = a.optJSONObject("parameters")?.optJSONArray("VTEC")?.optString(0).orEmpty().let { it.startsWith("/O.CAN.") || it.startsWith("/O.UPG.") }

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
                .filter { it.getString("status") == "Actual" && it.getString("messageType") != "Cancel" && !over(it) }
                .minByOrNull { rank(it.getString("event")) }?.let { a ->
                    o.put("alert", a.getString("event"))
                    listOf("ends", "expires").firstOrNull { !a.isNull(it) }?.let { o.put("ends", time(a.getString(it))) }
                }
            return Weather(o)
        }

        /** The same reading of a city page as caRead in ios/canada.js. */
        fun readCanada(spot: String, page: JSONObject, alerts: JSONObject, now: Long): Weather {
            fun JSONObject.en(key: String) = optJSONObject(key)?.opt("en")
            fun number(o: JSONObject?): Double? = o?.en("value")?.toString()?.toDoubleOrNull()
            fun fahrenheit(c: Double) = Math.round(c * 1.8 + 32).toInt()
            val p = page.getJSONObject("properties")
            val hours = p.getJSONObject("hourlyForecastGroup").getJSONArray("hourlyForecasts").objects().mapNotNull { h ->
                number(h.optJSONObject("temperature"))?.let {
                    JSONObject().put("at", time(h.getString("timestamp"))).put("temp", fahrenheit(it)).put("sky", h.en("condition")?.toString() ?: "")
                        .put("day", h.optJSONObject("iconCode")?.optInt("value") !in 30..39).put("chance", number(h.optJSONObject("lop"))?.toInt() ?: 0)
                }
            }
            if (hours.isEmpty()) throw IOException("no hours")
            val o = JSONObject().put("made", now).put("spot", spot).put("hours", JSONArray(hours))
            val temps = p.getJSONObject("forecastGroup").getJSONArray("forecasts").objects().mapNotNull { it.optJSONObject("temperatures")?.optJSONArray("temperature")?.optJSONObject(0) }
            for (k in listOf("high", "low")) temps.firstOrNull { it.en("class") == k }?.let { number(it) }?.let { o.put(k, fahrenheit(it)) }
            alerts.getJSONArray("features").objects().map { it.getJSONObject("properties") }.filter { it.optString("status_en") != "ended" && !it.isNull("alert_name_en") }
                .map { a -> a.getString("alert_name_en").split(" ").joinToString(" ") { w -> w.replaceFirstChar(Char::uppercase) } to listOf("event_end_datetime", "expiration_datetime").filter { !a.isNull(it) }.maxOfOrNull { time(a.getString(it)) } }
                .filter { (_, ends) -> ends == null || ends > now }.minByOrNull { (name, _) -> rank(name) }?.let { (name, ends) ->
                    o.put("alert", name)
                    ends?.let { o.put("ends", it) }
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
                    last = IOException("the weather service said ${link.responseCode}")
                } catch (e: IOException) { last = e } finally { link.disconnect() }
            }
            throw last
        }
    }
}

/** The picture for a sky description: the same choice as kind() in site/phone.js and ios/canada.js. */
fun kind(sky: String, day: Boolean): String {
    val t = sky.lowercase()
    fun has(p: String, s: String = t) = Regex(p).containsMatchIn(s)
    val snow = has("snow|flurr|blizzard")
    val rain = has("rain|drizzle|shower|thunder", t.replace(Regex("snow showers?"), ""))
    return when {
        has("^(ice |freezing )?(fog|mist)") -> "cloud"
        has("^ice crystals") -> "snow"
        has("sleet|freez|ice|wintry") && !has("^.*(patchy)? freezing fog$") || snow && rain -> "mix"
        snow -> "snow"
        rain -> "rain"
        has("partly|mostly (sunny|clear)|mainly (sunny|clear)|sun and cloud|few clouds|cloudy periods|clearing") -> if (day) "part" else "night"
        has("sunny|clear|fair") -> if (day) "sun" else "moon"
        else -> "cloud"
    }
}
