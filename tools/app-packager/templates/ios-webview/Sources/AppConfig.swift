import Foundation

enum AppConfig {
    static let appName = "{{APP_NAME_JSON}}"
    static let defaultServerURL = "{{SERVER_URL_JSON}}"
    static let defaultServerHost = "{{SERVER_HOST}}"
    static let allowInsecureTLS = {{ALLOW_INSECURE_TLS_BOOL}}
    static let allowRuntimeURLSwitch = {{ALLOW_RUNTIME_URL_SWITCH_BOOL}}
    static let allowsInlineMedia = {{IOS_ALLOWS_INLINE_MEDIA_BOOL}}
    static let backgroundAudio = {{IOS_BACKGROUND_AUDIO_BOOL}}
}
