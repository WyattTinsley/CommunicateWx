package com.communicateweather.app

import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class WeatherTest {
    private fun periods(vararg p: String) = JSONObject("""{"properties":{"periods":[${p.joinToString(",")}]}}""")
    private fun hour(at: String, temp: Int, chance: String) = """{"startTime":"$at","isDaytime":true,"temperature":$temp,"probabilityOfPrecipitation":{"value":$chance},"shortForecast":"Snow"}"""

    @Test fun picksTheSamePictureAsTheApp() {
        assertEquals("mix", kind("Chance Rain And Snow Showers", true))
        assertEquals("snow", kind("Snow Showers Likely", true))
        assertEquals("night", kind("Mostly Clear", false))
        assertEquals("cloud", kind("Patchy Freezing Fog", true))
    }

    @Test fun readsTheForecast() {
        val now = 1_798_329_600_000L   // 2026-12-27 00:00 UTC
        val w = Weather.read("42.8,-78.8", periods(hour("2026-12-26T18:00:00-05:00", 31, "null"), hour("2026-12-26T19:00:00-05:00", 30, "80")),
            periods("""{"isDaytime":false,"temperature":22}""", """{"isDaytime":true,"temperature":35}"""),
            JSONObject("""{"features":[{"properties":{"event":"Wind Advisory","status":"Actual","messageType":"Alert","ends":null,"expires":null}},
                {"properties":{"event":"Winter Storm Warning","status":"Actual","messageType":"Alert","ends":"2026-12-26T20:00:00-05:00","expires":null}}]}"""), now)
        assertEquals(listOf(30), w.hours(now).map { it.temp })   // the hour that is over is gone
        assertEquals(80, w.hours(now)[0].chance)
        assertEquals(35, w.high)
        assertEquals("Winter Storm Warning", w.alert(now))
        assertNull(w.alert(now + 2 * Weather.HOUR))
    }
}
