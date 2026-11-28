import SwiftUI

@main
struct NexusMobileApp: App {
    var body: some Scene {
        WindowGroup {
            ContentView()
        }
    }
}

struct ContentView: View {
    @State private var serverURL: String = "http://100.95.21.26:8765"
    @State private var taskText: String = ""
    @State private var statusText: String = "Sẵn sàng kết nối PROJECT NEXUS."

    var body: some View {
        NavigationView {
            VStack(spacing: 14) {
                TextField("Server URL (Tailscale/LAN)", text: $serverURL)
                    .textFieldStyle(.roundedBorder)
                    .autocapitalization(.none)

                TextEditor(text: $taskText)
                    .frame(height: 140)
                    .overlay(RoundedRectangle(cornerRadius: 8).stroke(Color.purple.opacity(0.6)))

                HStack(spacing: 12) {
                    Button("Gửi Nhiệm Vụ") { sendTask() }
                        .buttonStyle(.borderedProminent)
                        .tint(.purple)
                    Button("Kiểm Tra Máy") { checkHealth() }
                        .buttonStyle(.bordered)
                }

                ScrollView {
                    Text(statusText)
                        .font(.system(.footnote, design: .monospaced))
                        .frame(maxWidth: .infinity, alignment: .leading)
                }
                .padding(8)
                .background(Color.black.opacity(0.08))
                .cornerRadius(8)
            }
            .padding()
            .navigationTitle("PROJECT NEXUS")
        }
    }

    private func sendTask() {
        guard let url = URL(string: "\(serverURL)/nexus/tasks") else { return }
        var req = URLRequest(url: url)
        req.httpMethod = "POST"
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        let body = ["task": taskText]
        req.httpBody = try? JSONSerialization.data(withJSONObject: body)
        URLSession.shared.dataTask(with: req) { data, _, err in
            DispatchQueue.main.async {
                if let err = err { statusText = "Lỗi: \(err.localizedDescription)"; return }
                statusText = String(data: data ?? Data(), encoding: .utf8) ?? "OK"
            }
        }.resume()
    }

    private func checkHealth() {
        guard let url = URL(string: "\(serverURL)/health") else { return }
        URLSession.shared.dataTask(with: url) { data, _, err in
            DispatchQueue.main.async {
                if let err = err { statusText = "Lỗi: \(err.localizedDescription)"; return }
                statusText = String(data: data ?? Data(), encoding: .utf-8) ?? "OK"
            }
        }.resume()
    }
}
