package com.communicateweather.app

import android.app.PendingIntent
import android.app.job.JobInfo
import android.app.job.JobParameters
import android.app.job.JobScheduler
import android.app.job.JobService
import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProvider
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.os.Build
import android.os.Bundle
import android.text.format.DateFormat
import android.util.Log
import android.util.SizeF
import android.view.View
import android.widget.RemoteViews
import java.util.Date
import kotlin.concurrent.thread

/** The home screen widget. Android wakes it every 30 minutes, and the app does when the town changes. */
class TownWidget : AppWidgetProvider() {
    override fun onUpdate(c: Context, all: AppWidgetManager, ids: IntArray) {
        draw(c)   // the next hour from what is saved, then the newest forecast
        WidgetJob.run(c)
    }

    override fun onAppWidgetOptionsChanged(c: Context, all: AppWidgetManager, id: Int, o: Bundle) = draw(c)

    companion object {
        private val HOURS = listOf(
            intArrayOf(R.id.row1, R.id.hour1, R.id.pic1, R.id.chance1, R.id.temp1), intArrayOf(R.id.row2, R.id.hour2, R.id.pic2, R.id.chance2, R.id.temp2),
            intArrayOf(R.id.row3, R.id.hour3, R.id.pic3, R.id.chance3, R.id.temp3), intArrayOf(R.id.row4, R.id.hour4, R.id.pic4, R.id.chance4, R.id.temp4))
        private val PICS = mapOf("sun" to R.drawable.wx_sun, "moon" to R.drawable.wx_moon, "part" to R.drawable.wx_part, "night" to R.drawable.wx_night,
            "cloud" to R.drawable.wx_cloud, "rain" to R.drawable.wx_rain, "snow" to R.drawable.wx_snow, "mix" to R.drawable.wx_mix)

        fun any(c: Context) = AppWidgetManager.getInstance(c).getAppWidgetIds(ComponentName(c, TownWidget::class.java)).isNotEmpty()

        fun draw(c: Context) {
            val all = AppWidgetManager.getInstance(c)
            for (id in all.getAppWidgetIds(ComponentName(c, TownWidget::class.java))) {
                all.updateAppWidget(id, if (Build.VERSION.SDK_INT >= 31) RemoteViews(mapOf(SizeF(100f, 80f) to views(c, false), SizeF(230f, 80f) to views(c, true)))
                    else views(c, all.getAppWidgetOptions(id).getInt(AppWidgetManager.OPTION_APPWIDGET_MIN_WIDTH) >= 230))
            }
        }

        private fun views(c: Context, wide: Boolean): RemoteViews {
            val now = System.currentTimeMillis()
            val town = Town.saved(c)
            val w = town?.let { Weather.saved(c, it, now) }
            val hours = w?.hours(now).orEmpty()
            val v = if (town == null || w == null || hours.isEmpty()) RemoteViews(c.packageName, R.layout.widget_empty).apply {
                setTextViewText(R.id.note, if (town == null) "Open the app to pick your town" else "Loading the weather for ${town.name}")
            } else RemoteViews(c.packageName, if (wide) R.layout.widget_wide else R.layout.widget_small).apply {
                val first = hours[0]
                val alert = w.alert(now)
                setTextViewText(R.id.town, town.name)
                setImageViewResource(R.id.pic, PICS.getValue(kind(first.sky, first.day)))
                setTextViewText(R.id.temp, town.degrees(first.temp))
                setTextViewText(R.id.sky, first.sky)
                setTextViewText(R.id.flag, alert.orEmpty())
                setViewVisibility(R.id.flag, if (alert == null) View.GONE else View.VISIBLE)
                setViewVisibility(R.id.sky, if (alert == null) View.VISIBLE else View.GONE)
                setTextViewText(R.id.highlow, listOfNotNull(w.high?.let { "H ${town.degrees(it)}" }, w.low?.let { "L ${town.degrees(it)}" }).joinToString("  "))
                if (wide) HOURS.forEachIndexed { i, (row, hour, pic, chance, temp) ->
                    val h = hours.getOrNull(i + 1)
                    setViewVisibility(row, if (h == null) View.INVISIBLE else View.VISIBLE)
                    if (h == null) return@forEachIndexed
                    setTextViewText(hour, DateFormat.format(if (DateFormat.is24HourFormat(c)) "HH:mm" else "h a", Date(h.at)))
                    setImageViewResource(pic, PICS.getValue(kind(h.sky, h.day)))
                    setTextViewText(chance, "${h.chance}%")
                    setTextViewText(temp, town.degrees(h.temp))
                }
            }
            v.setOnClickPendingIntent(android.R.id.background, PendingIntent.getActivity(c, 0, Intent(c, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE))
            return v
        }
    }
}

/** Gets the forecast for the widget as soon as there is a connection. */
class WidgetJob : JobService() {
    override fun onStartJob(p: JobParameters): Boolean {
        thread {
            val good = runCatching { Town.saved(this)?.let { Weather.keep(this, Weather.fetch(it)) } }.onFailure { Log.w("widget", "no forecast: $it") }.isSuccess
            TownWidget.draw(this)
            jobFinished(p, !good)
        }
        return true
    }

    override fun onStopJob(p: JobParameters) = true

    companion object {
        fun run(c: Context) {
            if (TownWidget.any(c)) c.getSystemService(JobScheduler::class.java)
                .schedule(JobInfo.Builder(1, ComponentName(c, WidgetJob::class.java)).setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY).build())
        }
    }
}
