package com.communicateweather.app

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.text.format.DateFormat
import org.json.JSONObject
import java.util.Date

/** The storm timer: a notification that counts down by itself, on the lock screen too. One at a time; Android removes it when the time is up. */
object Timers {
    private const val CHANNEL = "timer"

    fun start(c: Context, o: JSONObject): Boolean {
        val end = o.getLong("end")
        val left = end - System.currentTimeMillis()
        val notes = c.getSystemService(NotificationManager::class.java)
        if (left <= 0) return false
        notes.createNotificationChannel(NotificationChannel(CHANNEL, "Storm timer", NotificationManager.IMPORTANCE_DEFAULT).apply { setSound(null, null) })
        if (!notes.areNotificationsEnabled() || notes.getNotificationChannel(CHANNEL).importance == NotificationManager.IMPORTANCE_NONE) return false
        val open = PendingIntent.getActivity(c, 0, Intent(c, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE)
        notes.notify(o.getString("id"), 1, Notification.Builder(c, CHANNEL)
            .setSmallIcon(R.drawable.ic_warning).setColor(c.getColor(R.color.navy))
            .setContentTitle(o.getString("title")).setContentText("${o.getString("town")} · ${o.getString("label").removeSuffix(" in").lowercase()} about ${DateFormat.getTimeFormat(c).format(Date(end))}")
            .setWhen(end).setShowWhen(true).setUsesChronometer(true).setChronometerCountDown(true)
            .setOngoing(true).setVisibility(Notification.VISIBILITY_PUBLIC).setTimeoutAfter(left).setContentIntent(open).build())
        tidy(c, listOf(o.getString("id")))
        return true
    }

    /** Ends every timer that isn't in [keep], the ids the app still stands behind. */
    fun tidy(c: Context, keep: List<String>) {
        val notes = c.getSystemService(NotificationManager::class.java)
        notes.activeNotifications.filter { it.notification.channelId == CHANNEL && it.tag !in keep }.forEach { notes.cancel(it.tag, it.id) }
    }
}
