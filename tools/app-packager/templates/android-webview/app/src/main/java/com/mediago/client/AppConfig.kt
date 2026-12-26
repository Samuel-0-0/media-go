package {{APP_ID}}

object AppConfig {
    const val APP_NAME: String = "{{APP_NAME_JSON}}"
    const val DEFAULT_SERVER_URL: String = "{{SERVER_URL_JSON}}"
    const val DEFAULT_SERVER_HOST: String = "{{SERVER_HOST}}"
    const val ALLOW_INSECURE_TLS: Boolean = {{ALLOW_INSECURE_TLS_BOOL}}
    const val ALLOW_RUNTIME_URL_SWITCH: Boolean = {{ALLOW_RUNTIME_URL_SWITCH_BOOL}}
    const val KEEP_AUDIO_ALIVE: Boolean = {{ANDROID_KEEP_AUDIO_ALIVE_BOOL}}
    const val FULLSCREEN_VIDEO: Boolean = {{ANDROID_FULLSCREEN_VIDEO_BOOL}}
}
