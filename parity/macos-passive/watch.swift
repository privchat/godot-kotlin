import AppKit
import CoreGraphics
import Foundation

guard CommandLine.arguments.count >= 4, let timeout = Double(CommandLine.arguments[1]), timeout > 0 else {
    exit(64)
}
let launchPath = URL(fileURLWithPath: CommandLine.arguments[2]).resolvingSymlinksInPath()
let bundleLaunch = launchPath.pathExtension == "app"
let task = Process()
let launchArguments = Array(CommandLine.arguments.dropFirst(3))
if bundleLaunch {
    guard let separator = launchArguments.firstIndex(of: "--args") else {
        exit(64)
    }
    task.executableURL = URL(fileURLWithPath: "/usr/bin/open")
    task.arguments = ["-g", "-n", "-W"] + Array(launchArguments[..<separator]) + [launchPath.path]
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
let workspace = NSWorkspace.shared
// Wait out desktop activity before a background interaction run. Never synthesize OS input.
let monitorDesktop = ProcessInfo.processInfo.environment["GODOT_KOTLIN_WAIT_QUIET"] == "1"
if monitorDesktop {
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
let initialPointer = CGEvent(source: nil)?.location
let initialFront = workspace.frontmostApplication?.processIdentifier
var pointerChanged = false
var frontChanged = false
var testActivated = false
var bundleRegistered = false
var bundleWindow = false
@Sendable func matchesBundle(_ app: NSRunningApplication) -> Bool {
    app.bundleURL?.resolvingSymlinksInPath().path == launchPath.path
}
func observeBundleWindow(_ app: NSRunningApplication) {
    bundleRegistered = true
    if bundleWindow { return }
    let windows = CGWindowListCopyWindowInfo(.optionAll, kCGNullWindowID) as? [[String: Any]] ?? []
    bundleWindow = windows.contains { window in
        (window[kCGWindowOwnerPID as String] as? NSNumber)?.int32Value == app.processIdentifier
            && (window[kCGWindowLayer as String] as? NSNumber)?.intValue == 0
    }
}
func observe(_ app: NSRunningApplication?) {
    guard let app else { return }
    let match = bundleLaunch ? matchesBundle(app) : (
        (task.isRunning && app.processIdentifier == task.processIdentifier)
            || app.executableURL?.resolvingSymlinksInPath() == launchPath
    )
    if match {
        testActivated = true
    }
}
let center = workspace.notificationCenter
let observer = center.addObserver(forName: NSWorkspace.didActivateApplicationNotification,
                                  object: nil, queue: .main) { note in
    observe(note.userInfo?[NSWorkspace.applicationUserInfoKey] as? NSRunningApplication)
}
do {
    try task.run()
} catch {
    print("PASSIVE_LAUNCH_ERROR \(error)")
    exit(1)
}
let deadline = Date().addingTimeInterval(timeout)
while task.isRunning && !testActivated && Date() < deadline {
    observe(workspace.frontmostApplication)
    if monitorDesktop {
        pointerChanged = pointerChanged || CGEvent(source: nil)?.location != initialPointer
        frontChanged = frontChanged || workspace.frontmostApplication?.processIdentifier != initialFront
    }
    if bundleLaunch, let app = workspace.runningApplications.first(where: matchesBundle) {
        observeBundleWindow(app)
    }
    RunLoop.current.run(until: Date().addingTimeInterval(0.025))
}
let timedOut = task.isRunning && !testActivated
if bundleLaunch && (testActivated || timedOut) {
    let apps = workspace.runningApplications.filter(matchesBundle)
    for app in apps { app.terminate() }
    let grace = Date().addingTimeInterval(2)
    while apps.contains(where: { !$0.isTerminated }) && Date() < grace {
        RunLoop.current.run(until: Date().addingTimeInterval(0.025))
    }
    for app in apps where !app.isTerminated { app.forceTerminate() }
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
RunLoop.current.run(until: Date().addingTimeInterval(0.05))
observe(workspace.frontmostApplication)
center.removeObserver(observer)
let finalPointer = CGEvent(source: nil)?.location
let pointerUnchanged = !pointerChanged && initialPointer != nil && initialPointer == finalPointer
let frontUnchanged = !frontChanged && initialFront != nil && initialFront == workspace.frontmostApplication?.processIdentifier
print("PASSIVE_OBSERVED activated=\(testActivated) front_unchanged=\(frontUnchanged) pointer_unchanged=\(pointerUnchanged) timeout=\(timedOut) child_exit=\(task.terminationStatus)")
if bundleLaunch {
    print("PASSIVE_LAUNCHSERVICES registered=\(bundleRegistered) window=\(bundleWindow)")
}
exit(testActivated || timedOut ? 1 : task.terminationStatus)
