import AppKit
import CoreGraphics
import Foundation

guard CommandLine.arguments.count >= 4, let timeout = Double(CommandLine.arguments[1]), timeout > 0 else {
    exit(64)
}
let launchPath = URL(fileURLWithPath: CommandLine.arguments[2]).resolvingSymlinksInPath()
let task = Process()
task.executableURL = launchPath
task.arguments = Array(CommandLine.arguments.dropFirst(3))
let workspace = NSWorkspace.shared
let initialPointer = CGEvent(source: nil)?.location
let initialFront = workspace.frontmostApplication?.processIdentifier
var testActivated = false
func observe(_ app: NSRunningApplication?) {
    if let app, (task.isRunning && app.processIdentifier == task.processIdentifier)
        || app.executableURL?.resolvingSymlinksInPath() == launchPath {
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
    RunLoop.current.run(until: Date().addingTimeInterval(0.025))
}
let timedOut = task.isRunning && !testActivated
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
let pointerUnchanged = initialPointer != nil && initialPointer == finalPointer
let frontUnchanged = initialFront != nil && initialFront == workspace.frontmostApplication?.processIdentifier
print("PASSIVE_OBSERVED activated=\(testActivated) front_unchanged=\(frontUnchanged) pointer_unchanged=\(pointerUnchanged) timeout=\(timedOut) child_exit=\(task.terminationStatus)")
exit(testActivated || timedOut ? 1 : task.terminationStatus)
