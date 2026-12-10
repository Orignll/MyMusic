package com.mymusic.app.engine

import android.content.ContentValues
import android.content.Context
import android.media.MediaScannerConnection
import android.os.Build
import android.os.Environment
import android.provider.MediaStore
import com.mymusic.app.model.AudioFormat
import java.io.File

class MediaStoreSaver(private val context: Context) {

    fun existsInMusicLibrary(folderName: String, filename: String): Boolean {
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            val relativePath = "${Environment.DIRECTORY_MUSIC}/MyMusic/$folderName/"
            val selection =
                "${MediaStore.Audio.Media.RELATIVE_PATH}=? AND ${MediaStore.Audio.Media.DISPLAY_NAME}=?"
            val args = arrayOf(relativePath, filename)
            context.contentResolver.query(
                MediaStore.Audio.Media.EXTERNAL_CONTENT_URI,
                arrayOf(MediaStore.Audio.Media._ID, MediaStore.Audio.Media.SIZE),
                selection,
                args,
                null,
            )?.use { cursor ->
                if (cursor.moveToFirst()) {
                    val sizeCol = cursor.getColumnIndexOrThrow(MediaStore.Audio.Media.SIZE)
                    cursor.getLong(sizeCol) > 0L
                } else {
                    false
                }
            } ?: false
        } else {
            val dir = legacyDir(folderName)
            val target = File(dir, filename)
            target.exists() && target.length() > 0L
        }
    }

    fun saveToMusicLibrary(
        sourceFile: File,
        folderName: String,
        filename: String,
        format: AudioFormat,
    ): String {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            val relativePath = "${Environment.DIRECTORY_MUSIC}/MyMusic/$folderName/"
            val values = ContentValues().apply {
                put(MediaStore.Audio.Media.DISPLAY_NAME, filename)
                put(MediaStore.Audio.Media.MIME_TYPE, mimeTypeFor(format))
                put(MediaStore.Audio.Media.RELATIVE_PATH, relativePath)
                put(MediaStore.Audio.Media.IS_MUSIC, 1)
                put(MediaStore.Audio.Media.IS_PENDING, 1)
            }

            val resolver = context.contentResolver
            val uri = resolver.insert(MediaStore.Audio.Media.EXTERNAL_CONTENT_URI, values)
                ?: throw IllegalStateException("Gagal membuat entri MediaStore untuk $filename")

            try {
                resolver.openOutputStream(uri)?.use { out ->
                    sourceFile.inputStream().use { input -> input.copyTo(out) }
                } ?: throw IllegalStateException("Gagal membuka stream output untuk $filename")

                val publish = ContentValues().apply {
                    put(MediaStore.Audio.Media.IS_PENDING, 0)
                }
                resolver.update(uri, publish, null, null)
                return "$relativePath$filename"
            } catch (ex: Exception) {
                resolver.delete(uri, null, null)
                throw ex
            }
        } else {
            val dir = legacyDir(folderName)
            if (!dir.exists()) dir.mkdirs()
            val target = File(dir, filename)
            sourceFile.copyTo(target, overwrite = true)
            MediaScannerConnection.scanFile(
                context,
                arrayOf(target.absolutePath),
                arrayOf(mimeTypeFor(format)),
                null,
            )
            return target.absolutePath
        }
    }

    private fun legacyDir(folderName: String): File {
        val musicRoot = Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_MUSIC)
        return File(File(musicRoot, "MyMusic"), folderName)
    }

    companion object {
        fun mimeTypeFor(format: AudioFormat): String = when (format) {
            AudioFormat.MP3 -> "audio/mpeg"
            AudioFormat.M4A -> "audio/mp4"
            AudioFormat.OPUS -> "audio/opus"
            AudioFormat.FLAC -> "audio/flac"
            AudioFormat.WAV -> "audio/wav"
        }
    }
}
