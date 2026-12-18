import AppKit
import CoreGraphics
import Foundation

guard CommandLine.arguments.count >= 4, let timeout = Double(CommandLine.arguments[1]), timeout > 0 else {
    exit(64)
}
let launchPath = URL(fileURLWithPath: CommandLine.arguments[2]).resolvingSymlinksInPath()
let bundleLaunch = launchPath.pathExtension == "app"
let task = Process()
let receiptURL = FileManager.default.temporaryDirectory.appendingPathComponent("godot-window-" + UUID().uuidString)
let receiptKey = "GODOT_KOTLIN_LAUNCH_RECEIPT"
let launchArguments = Array(CommandLine.arguments.dropFirst(3))
if bundleLaunch {
    guard let separator = launchArguments.firstIndex(of: "--args") else {
        exit(64)
    }
    task.executableURL = URL(fileURLWithPath: "/usr/bin/open")
    let options = Array(launchArguments[..<separator])
    guard !options.contains(where: { $0.hasPrefix(receiptKey + "=") }) else { exit(64) }
    task.arguments = ["-g", "-n", "-W", "--env", receiptKey + "=" + receiptURL.path] + options + [launchPath.path]
        + Array(launchArguments[separator...])
} else {
    task.executableURL = launchPath
    task.arguments = launchArguments
}
// Refuse legacy binaries before invoking AppKit or LaunchServices. Older
// builds only suppressed focus in show_window, after application registration.
let passiveKey = "GODOT_KOTLIN_PASSIVE_WINDOW"
let executable: URL
let enabled: Bool
if bundleLaunch {
    guard let binary = Bundle(url: launchPath)?.executableURL else { exit(64) }
    executable = binary
    let options = launchArguments.prefix { $0 != "--args" }
    let assignments = zip(options, options.dropFirst()).compactMap { flag, value in
        flag == "--env" && value.hasPrefix(passiveKey + "=") ? value : nil
    }
    enabled = assignments == [passiveKey + "=1"]
} else {
    executable = launchPath
    enabled = ProcessInfo.processInfo.environment[passiveKey] == "1"
}
let requiredMarkers = [
    "GODOT_KOTLIN_PASSIVE_STARTUP_V1 accessory inactive",
    "GODOT_KOTLIN_PASSIVE_PRESENT_V2 refused",
    "GODOT_KOTLIN_PASSIVE_ALERT_V2",
    "GODOT_KOTLIN_PASSIVE_KEY_V2 refused",
]
guard enabled, let binary = try? Data(contentsOf: executable, options: .mappedIfSafe),
      requiredMarkers.allSatisfy({ binary.range(of: Data($0.utf8)) != nil }) else {
    print("PASSIVE_REFUSED startup_guard_missing_or_disabled child_started=false")
    exit(78)
}
if ProcessInfo.processInfo.environment["GODOT_KOTLIN_PREFLIGHT_ONLY"] == "1" {
    print("PASSIVE_PREFLIGHT child_started=false")
    exit(0)
}
// Preflight never opens a window. All real launches require the operator's
// dedicated-session declaration, including callers that predate this guard.
guard ProcessInfo.processInfo.environment["GODOT_KOTLIN_DEDICATED_DESKTOP"] == "1" else {
    print("PASSIVE_REFUSED dedicated_desktop_required child_started=false")
    exit(78)
}
let workspace = NSWorkspace.shared
// Wait out desktop activity before a background interaction run. Never synthesize OS input.
let waitForQuiet = ProcessInfo.processInfo.environment["GODOT_KOTLIN_WAIT_QUIET"] == "1"
if waitForQuiet {
    // Longer opt-in wait for passive tests while someone is using this Mac.
    // The observation interval after launch is unchanged.
    let extended = ProcessInfo.processInfo.environment["GODOT_KOTLIN_LONG_QUIET"] == "1"
    let quietSeconds: TimeInterval = extended ? 5 : 1
    let end = Date().addingTimeInterval(extended ? 180 : 30)
    if extended { print("PASSIVE_WAIT quiet_seconds=5 limit=180") }
    var since = Date()
    var point = CGEvent(source: nil)?.location
    var front = workspace.frontmostApplication?.processIdentifier
    while Date().timeIntervalSince(since) < quietSeconds {
        RunLoop.current.run(until: Date().addingTimeInterval(0.05))
        let current = CGEvent(source: nil)?.location
        let app = workspace.frontmostApplication?.processIdentifier
        if current != point || app != front {
            point = current
            front = app
            since = Date()
        }
        if Date() >= end {
            print("PASSIVE_BUSY child_started=false")
            exit(75)
        }
    }
}
struct DesktopTrace {
    let pointer: CGPoint
    let front: pid_t
    private(set) var pointerChanged = false
    private(set) var frontChanged = false

    var unchanged: Bool { !pointerChanged && !frontChanged }

    init?(pointer: CGPoint?, front: pid_t?) {
        guard let pointer, pointer.x.isFinite, pointer.y.isFinite, let front, front > 0 else { return nil }
        self.pointer = pointer
        self.front = front
    }

    mutating func sample(pointer: CGPoint?, front: pid_t?) {
        pointerChanged = pointerChanged || pointer != self.pointer
        frontChanged = frontChanged || front != self.front
    }
}

struct BundleTrace {
    private(set) var pid: pid_t?
    private(set) var ambiguous = false

    private(set) var reported: pid_t?
    var confirmed: Bool { !ambiguous && pid != nil && pid == reported }

    mutating func readReceipt(_ value: String) {
        // A partial write must never authorize a process whose PID is a prefix.
        guard value.hasSuffix("\n") else { return }
        guard let candidate = pid_t(value.dropLast()), candidate > 0, value == "\(candidate)\n",
              reported == nil || reported == candidate else {
            ambiguous = true
            return
        }
        reported = candidate
        if let pid, pid != candidate { ambiguous = true }
    }

    mutating func sample(_ matches: [pid_t]) {
        if matches.count > 1 { ambiguous = true }
        guard let candidate = matches.first else { return }
        if let pid, pid != candidate { ambiguous = true }
        if let reported, reported != candidate { ambiguous = true }
        if !ambiguous { pid = candidate }
    }
}

guard let initialTrace = DesktopTrace(pointer: CGEvent(source: nil)?.location,
                               front: workspace.frontmostApplication?.processIdentifier) else {
    print("PASSIVE_REFUSED desktop_unobservable child_started=false")
    exit(78)
}
var trace = initialTrace
var bundleTrace = BundleTrace()
var launchedBundle: NSRunningApplication?
var testActivated = false
var bundleRegistered = false
var bundleWindow = false
@Sendable func matchesBundle(_ app: NSRunningApplication) -> Bool {
    app.bundleURL?.resolvingSymlinksInPath().path == launchPath.path
}
@MainActor func observeBundleWindow(_ app: NSRunningApplication) {
    bundleRegistered = true
    if bundleWindow { return }
    let windows = CGWindowListCopyWindowInfo(.optionAll, kCGNullWindowID) as? [[String: Any]] ?? []
    bundleWindow = windows.contains { window in
        (window[kCGWindowOwnerPID as String] as? NSNumber)?.int32Value == app.processIdentifier
            && (window[kCGWindowLayer as String] as? NSNumber)?.intValue == 0
    }
}
@MainActor enum Activation {
    static func record(_ app: NSRunningApplication?) {
        trace.sample(pointer: CGEvent(source: nil)?.location, front: app?.processIdentifier)
        guard let app else { return }
        let match = bundleLaunch ? matchesBundle(app) : (
            (task.isRunning && app.processIdentifier == task.processIdentifier)
                || app.executableURL?.resolvingSymlinksInPath() == launchPath
        )
        if match {
            testActivated = true
        }
    }
}
@MainActor func observeBundles() {
    guard bundleLaunch else { return }
    if let receipt = try? String(contentsOf: receiptURL, encoding: .utf8) {
        bundleTrace.readReceipt(receipt)
    }
    let matches = workspace.runningApplications.filter(matchesBundle)
    bundleTrace.sample(matches.map { $0.processIdentifier })
    guard !bundleTrace.ambiguous, let app = matches.first else { return }
    if launchedBundle == nil { launchedBundle = app }
    observeBundleWindow(app)
}
if bundleLaunch && workspace.runningApplications.contains(where: matchesBundle) {
    print("PASSIVE_REFUSED bundle_already_running child_started=false")
    exit(78)
}
let center = workspace.notificationCenter
let observer = center.addObserver(forName: NSWorkspace.didActivateApplicationNotification,
                                  object: nil, queue: .main) { note in
    let active = note.userInfo?[NSWorkspace.applicationUserInfoKey] as? NSRunningApplication
    MainActor.assumeIsolated {
        Activation.record(active)
    }
}
MainActor.assumeIsolated { Activation.record(workspace.frontmostApplication) }
guard trace.unchanged && !testActivated else {
    print("PASSIVE_REFUSED desktop_changed child_started=false")
    exit(78)
}
do {
    try task.run()
} catch {
    print("PASSIVE_LAUNCH_ERROR \(error)")
    exit(1)
}
let deadline = Date().addingTimeInterval(timeout)
while task.isRunning && !testActivated && trace.unchanged && Date() < deadline {
    MainActor.assumeIsolated { Activation.record(workspace.frontmostApplication); observeBundles() }
    if bundleTrace.ambiguous { break }
    RunLoop.current.run(until: Date().addingTimeInterval(0.025))
}
MainActor.assumeIsolated { Activation.record(workspace.frontmostApplication); observeBundles() }
let timedOut = task.isRunning && Date() >= deadline
let interrupted = testActivated || timedOut || !trace.unchanged
if bundleLaunch && interrupted {
    // A desktop change can precede registration. Keep open -W alive briefly
    // while waiting for both the launch receipt and the registered instance.
    let registrationDeadline = Date().addingTimeInterval(2)
    while !bundleTrace.confirmed && !bundleTrace.ambiguous && Date() < registrationDeadline {
        RunLoop.current.run(until: Date().addingTimeInterval(0.025))
        MainActor.assumeIsolated { observeBundles() }
    }
}
var cleanupFailed = false
if interrupted && bundleTrace.confirmed, let app = launchedBundle,
   !app.isTerminated, app.processIdentifier == bundleTrace.pid {
    app.terminate()
    let grace = Date().addingTimeInterval(2)
    while !app.isTerminated && Date() < grace {
        RunLoop.current.run(until: Date().addingTimeInterval(0.025))
        MainActor.assumeIsolated { observeBundles() }
    }
    if !app.isTerminated && bundleTrace.confirmed {
        app.forceTerminate()
        let finalGrace = Date().addingTimeInterval(1)
        while !app.isTerminated && Date() < finalGrace {
            RunLoop.current.run(until: Date().addingTimeInterval(0.025))
        }
    }
    cleanupFailed = !app.isTerminated
}
if task.isRunning {
    task.terminate()
    let grace = Date().addingTimeInterval(2)
    while task.isRunning && Date() < grace {
        RunLoop.current.run(until: Date().addingTimeInterval(0.025))
    }
    if task.isRunning {
        kill(task.processIdentifier, SIGKILL)
    }
}
task.waitUntilExit()
// open -W and NSWorkspace notifications can arrive in either order. Keep the
// activation observer installed while waiting for the retained app to settle.
let settle = Date().addingTimeInterval(1)
repeat {
    RunLoop.current.run(until: Date().addingTimeInterval(0.05))
    MainActor.assumeIsolated { Activation.record(workspace.frontmostApplication); observeBundles() }
} while bundleLaunch && !bundleTrace.ambiguous && Date() < settle
    && (!bundleTrace.confirmed || launchedBundle?.isTerminated != true)
MainActor.assumeIsolated { Activation.record(workspace.frontmostApplication) }
center.removeObserver(observer)
MainActor.assumeIsolated { observeBundles() }
if bundleLaunch {
    try? FileManager.default.removeItem(at: receiptURL)
    print("PASSIVE_OWNERSHIP confirmed=\(bundleTrace.confirmed) registered_pid=\(bundleTrace.pid ?? 0) reported_pid=\(bundleTrace.reported ?? 0)")
}
if bundleTrace.ambiguous {
    print("PASSIVE_REFUSED ambiguous_bundle_registration child_started=true")
    exit(1)
}
if bundleLaunch && (!bundleTrace.confirmed || cleanupFailed || launchedBundle?.isTerminated != true) {
    print("PASSIVE_REFUSED bundle_exit_unconfirmed child_started=true")
    exit(1)
}
let pointerUnchanged = !trace.pointerChanged
let frontUnchanged = !trace.frontChanged
print("PASSIVE_OBSERVED activated=\(testActivated) front_unchanged=\(frontUnchanged) pointer_unchanged=\(pointerUnchanged) timeout=\(timedOut) child_exit=\(task.terminationStatus)")
if bundleLaunch {
    print("PASSIVE_LAUNCHSERVICES registered=\(bundleRegistered) window=\(bundleWindow)")
}
exit(testActivated || timedOut || !trace.unchanged ? 1 : task.terminationStatus)
