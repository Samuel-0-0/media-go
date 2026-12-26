import SwiftUI
import WebKit

private let savedURLKey = "mediago_custom_server_url"

final class ServerStore: ObservableObject {
    @Published var currentURL: String
    @Published var loadError: String? = nil
    @Published var reloadToken: UUID = UUID()

    init() {
        if AppConfig.allowRuntimeURLSwitch,
           let saved = UserDefaults.standard.string(forKey: savedURLKey),
           !saved.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
            self.currentURL = saved
        } else {
            self.currentURL = AppConfig.defaultServerURL
        }
    }

    var activeHost: String {
        URL(string: currentURL)?.host?.lowercased() ?? AppConfig.defaultServerHost.lowercased()
    }

    func updateURL(_ raw: String) {
        var cleaned = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        if cleaned.isEmpty {
            cleaned = AppConfig.defaultServerURL
        } else if !cleaned.hasPrefix("http://") && !cleaned.hasPrefix("https://") {
            cleaned = "https://" + cleaned
        }
        while cleaned.hasSuffix("/") {
            cleaned.removeLast()
        }
        currentURL = cleaned
        if AppConfig.allowRuntimeURLSwitch {
            UserDefaults.standard.set(cleaned, forKey: savedURLKey)
        }
        loadError = nil
        reloadToken = UUID()
    }

    func resetToDefault() {
        UserDefaults.standard.removeObject(forKey: savedURLKey)
        currentURL = AppConfig.defaultServerURL
        loadError = nil
        reloadToken = UUID()
    }
}

struct MediaGoWebView: UIViewRepresentable {
    @ObservedObject var store: ServerStore

    func makeCoordinator() -> Coordinator {
        Coordinator(store: store)
    }

    func makeUIView(context: Context) -> WKWebView {
        let config = WKWebViewConfiguration()
        config.allowsInlineMediaPlayback = AppConfig.allowsInlineMedia
        config.mediaTypesRequiringUserActionForPlayback = []
        config.allowsAirPlayForMediaPlayback = true
        config.allowsPictureInPictureMediaPlayback = true

        let webView = WKWebView(frame: .zero, configuration: config)
        webView.navigationDelegate = context.coordinator
        webView.allowsBackForwardNavigationGestures = true
        webView.isOpaque = false
        webView.backgroundColor = UIColor(red: 0.043, green: 0.051, blue: 0.071, alpha: 1.0)
        webView.scrollView.backgroundColor = webView.backgroundColor

        context.coordinator.load(urlString: store.currentURL, in: webView)
        return webView
    }

    func updateUIView(_ webView: WKWebView, context: Context) {
        if context.coordinator.lastToken != store.reloadToken {
            context.coordinator.lastToken = store.reloadToken
            context.coordinator.load(urlString: store.currentURL, in: webView)
        }
    }

    final class Coordinator: NSObject, WKNavigationDelegate {
        let store: ServerStore
        var lastToken: UUID = UUID()

        init(store: ServerStore) {
            self.store = store
            self.lastToken = store.reloadToken
        }

        func load(urlString: String, in webView: WKWebView) {
            guard let url = URL(string: urlString) else {
                DispatchQueue.main.async {
                    self.store.loadError = "无效的服务端地址: \(urlString)"
                }
                return
            }
            webView.load(URLRequest(url: url))
        }

        func webView(
            _ webView: WKWebView,
            didReceive challenge: URLAuthenticationChallenge,
            completionHandler: @escaping (URLSession.AuthChallengeDisposition, URLCredential?) -> Void
        ) {
            if AppConfig.allowInsecureTLS,
               challenge.protectionSpace.authenticationMethod == NSURLAuthenticationMethodServerTrust,
               let serverTrust = challenge.protectionSpace.serverTrust,
               challenge.protectionSpace.host.lowercased() == store.activeHost {
                completionHandler(.useCredential, URLCredential(trust: serverTrust))
                return
            }
            completionHandler(.performDefaultHandling, nil)
        }

        func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
            DispatchQueue.main.async {
                self.store.loadError = nil
            }
        }

        func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
            let nsErr = error as NSError
            if nsErr.code == NSURLErrorCancelled { return }
            DispatchQueue.main.async {
                self.store.loadError = error.localizedDescription
            }
        }
    }
}

struct ContentView: View {
    @StateObject private var store = ServerStore()
    @State private var showSettings = false
    @State private var draftURL = ""

    var body: some View {
        ZStack {
            Color(red: 0.043, green: 0.051, blue: 0.071)
                .ignoresSafeArea()

            MediaGoWebView(store: store)
                .ignoresSafeArea(edges: .bottom)

            if let errorMessage = store.loadError {
                VStack(spacing: 16) {
                    Text("\(AppConfig.appName) 连接失败")
                        .font(.title3.bold())
                        .foregroundColor(.white)
                    Text("地址: \(store.currentURL)\n\(errorMessage)")
                        .font(.footnote)
                        .foregroundColor(.gray)
                        .multilineTextAlignment(.center)
                        .padding(.horizontal, 24)
                    HStack(spacing: 12) {
                        Button("重新连接") {
                            store.loadError = nil
                            store.reloadToken = UUID()
                        }
                        .buttonStyle(.borderedProminent)

                        if AppConfig.allowRuntimeURLSwitch {
                            Button("修改地址") {
                                draftURL = store.currentURL
                                showSettings = true
                            }
                            .buttonStyle(.bordered)
                        }
                    }
                }
                .padding(24)
                .background(Color(red: 0.082, green: 0.098, blue: 0.137))
                .cornerRadius(16)
                .padding(24)
            }
        }
        .sheet(isPresented: $showSettings) {
            NavigationView {
                Form {
                    Section(header: Text("服务端地址")) {
                        TextField("https://192.168.88.27", text: $draftURL)
                            .keyboardType(.URL)
                            .autocapitalization(.none)
                            .disableAutocorrection(true)
                    }
                    Section {
                        Button("保存并连接") {
                            store.updateURL(draftURL)
                            showSettings = false
                        }
                        Button("恢复默认地址", role: .destructive) {
                            store.resetToDefault()
                            showSettings = false
                        }
                    }
                }
                .navigationTitle("切换服务端地址")
                .toolbar {
                    ToolbarItem(placement: .cancellationAction) {
                        Button("取消") { showSettings = false }
                    }
                }
            }
        }
    }
}
