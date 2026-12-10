package com.mymusic.app

import android.app.Application
import com.mymusic.app.engine.DownloadForegroundService

class MyMusicApplication : Application() {
    override fun onCreate() {
        super.onCreate()
        DownloadForegroundService.ensureChannel(this)
    }
}
