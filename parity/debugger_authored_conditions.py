"""Verify native Kotlin continuation breakpoints through Godot's remote debugger."""

import argparse
import json
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

PROJECT = "config_version=5\n[debug]\nfile_logging/enable_file_logging=false\n"
STORE = "res://scripts/break_store.kt"
EXT = "addons/godot-kotlin/godot_kotlin.gdextension"
BINDING = "addons/godot-kotlin/bin/debug/libgodot_kotlin_binding.dylib"
GAME = """extends SceneTree

const STORE := "res://scripts/break_store.kt"

func _initialize() -> void:
    run_probe.call_deferred()

func run_probe() -> void:
    var fixture: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://fixture.json"))
    var anchors: Array = fixture.anchors
    EngineDebugger.send_message("authored_conditions_probe:ready", [])
    var deadline := Time.get_ticks_msec() + 10000
    while Time.get_ticks_msec() < deadline:
        if anchors.all(func(line): return EngineDebugger.is_breakpoint(int(line), STORE)):
            break
        await process_frame
    if not anchors.all(func(line): return EngineDebugger.is_breakpoint(int(line), STORE)):
        print("AUTHORED_CONDITIONS_NO_BREAKPOINTS")
        quit(1)
        return
    var store = load(STORE).new()
    var alternate_calls: Array = fixture.get("alternate_call_indices", [])
    alternate_calls = alternate_calls.map(func(index): return int(index))
    var alternate: Object = load(STORE).new() if not alternate_calls.is_empty() else null
    var translation: Translation
    if fixture.has("translation_messages"):
        translation = Translation.new()
        var messages: Dictionary = {}
        for row in fixture.translation_messages:
            messages[row[0]] = row[1]
        translation.messages = messages
    var values: Array = []
    for entry in fixture.calls:
        var invocation: Array = entry
        var arguments := invocation.slice(1)
        if fixture.get("integer_arguments", false):
            # JSON numbers arrive as floats. These fixture arguments are Kotlin Longs.
            for index in arguments.size():
                arguments[index] = int(arguments[index])
        if fixture.get("typed_integer_arguments", false) and str(values.size()) not in fixture.get("float_argument_calls", []):
            for index in arguments.size():
                if arguments[index] is float:
                    arguments[index] = int(arguments[index])
        for index in fixture.get("node_path_arguments", {}).get(str(values.size()), []):
            arguments[int(index)] = NodePath(arguments[int(index)])
        for index in fixture.get("variant_literal_arguments", {}).get(str(values.size()), []):
            arguments[int(index)] = str_to_var(arguments[int(index)])
        for index in fixture.get("vector2_arguments", {}).get(str(values.size()), []):
            var pair: Array = arguments[int(index)]
            arguments[int(index)] = Vector2(float(pair[0]), float(pair[1]))
        for index in fixture.get("string_name_arguments", {}).get(str(values.size()), []):
            arguments[int(index)] = StringName(arguments[int(index)])
        if translation != null:
            arguments.append(translation.get_instance_id())
        if fixture.get("engine_callbacks", {}).has(invocation[0]):
            arguments.append(Callable(store, fixture.engine_callbacks[invocation[0]]))
        if fixture.get("engine_list_callbacks", {}).has(invocation[0]):
            arguments.append([Callable(store, fixture.engine_list_callbacks[invocation[0]])])
        var receiver: Object = alternate if values.size() in alternate_calls else store
        if alternate != null:
            print("AUTHORED_CONDITIONS_RECEIVER ", values.size(), " ", receiver.get_instance_id())
        var original: Variant = null
        if fixture.get("verify_containers_unchanged", false):
            original = arguments.duplicate(true)
        values.append(receiver.callv(StringName(invocation[0]), arguments))
        if original != null and arguments != original:
            print("AUTHORED_CONDITIONS_INPUT_MUTATED ", invocation[0])
            quit(1)
            return
    store.free()
    if alternate != null:
        alternate.free()
    var state: String = KotlinScript.new().probe_state()
    var live := int(state.get_slice("instances_alive=", 1).get_slice(" ", 0))
    if fixture.get("verify_rest_borrow_cleanup", false):
        var borrowed := state.get_slice("cb_borrowed=", 1).get_slice(" ", 0)
        var borrow_count := state.get_slice("cb_borrow_live=", 1).get_slice("]", 0)
        print("AUTHORED_CONDITIONS_REST_BORROWS borrowed=", borrowed, " live=", borrow_count)
        if borrowed != "1" or borrow_count != "0":
            quit(1)
            return
    if fixture.get("verify_rest_element_cleanup", false):
        var copies := state.get_slice("cb_elem_copies=", 1).get_slice(" ", 0)
        var drops := state.get_slice("cb_elem_drops=", 1).get_slice(" ", 0)
        var active := state.get_slice("cb_elem_live=", 1).get_slice(" ", 0)
        print("AUTHORED_CONDITIONS_REST_ELEMENTS copies=", copies, " drops=", drops, " live=", active)
        if copies != "1" or drops != "1" or active != "0":
            quit(1)
            return
    EngineDebugger.send_message("authored_conditions_probe:done", [values, DisplayServer.get_name(), live])
    await create_timer(0.35).timeout
    var expected: Array = fixture.results
    if fixture.get("integer_results", false):
        for index in expected.size():
            if expected[index] is float:
                expected[index] = int(expected[index])
    for index in fixture.get("integer_result_indices", []):
        expected[int(index)] = int(expected[int(index)])
    var typed_results: Dictionary = fixture.get("variant_literal_results", {})
    for index in typed_results:
        expected[int(index)] = str_to_var(typed_results[index])
    if values != expected:
        print("AUTHORED_CONDITIONS_GAME_RESULT_MISMATCH ", var_to_str(values), " expected ", var_to_str(expected))
    quit(0 if values == expected and live == 0 else 1)
"""
RECEIVER = """extends SceneTree

const STORE := "res://scripts/break_store.kt"
var packet := PacketPeerStream.new()
var thread := 0
var frame := []
var remaining := 0
var locals := {}
var step_after: Array[int] = []
var out_after: Array[int] = []
var unique_locals: Array = []
var variant_values: Dictionary = {}
var variant_frame_prefix := "set "
var seen_locals := {}
var record_full_stack := false
var evaluation_queries := {}
var pending_queries: Array = []

func _initialize() -> void:
    receive.call_deferred()

func send(name: String, values: Array) -> void:
    if packet.put_var([name, thread, values], false) != OK:
        print("AUTHORED_CONDITIONS_REMOTE_SEND_FAILED ", name)
        quit(1)

func resume_at_line() -> void:
    var line := int(frame[1])
    var action := "step" if step_after.has(line) else ("out" if out_after.has(line) else "continue")
    send(action, [])

func receive() -> void:
    var server := TCPServer.new()
    if server.listen(0, "127.0.0.1") != OK:
        quit(1)
        return
    var file := FileAccess.open("res://port", FileAccess.WRITE)
    file.store_string(str(server.get_local_port()))
    file.close()
    var deadline := Time.get_ticks_msec() + 20000
    while not server.is_connection_available() and Time.get_ticks_msec() < deadline:
        await process_frame
    if not server.is_connection_available():
        quit(1)
        return
    packet.stream_peer = server.take_connection()
    while Time.get_ticks_msec() < deadline:
        if packet.get_available_packet_count() == 0:
            await process_frame
            continue
        var msg: Array = packet.get_var(false)
        if msg.size() != 3:
            print("AUTHORED_CONDITIONS_REMOTE_MALFORMED ", msg)
            quit(1)
            return
        var name: String = msg[0]
        var data: Array = msg[2]
        match name:
            "authored_conditions_probe:ready":
                thread = int(msg[1])
                var fixture: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://fixture.json"))
                unique_locals = fixture.get("unique_locals", [])
                variant_values = fixture.get("variant_values", {})
                variant_frame_prefix = fixture.get("variant_frame_prefix", "set ")
                record_full_stack = fixture.get("record_full_stack", false)
                evaluation_queries = fixture.get("evaluation_queries", {})
                for line in fixture.get("step_after", []):
                    step_after.append(int(line))
                for line in fixture.get("out_after", []):
                    out_after.append(int(line))
                for line in fixture.anchors:
                    send("breakpoint", [STORE, int(line), true])
            "debug_enter":
                thread = int(msg[1])
                send("get_stack_dump", [])
            "stack_dump":
                frame = data.slice(1, 4)
                if record_full_stack:
                    print("AUTHORED_CONDITIONS_REMOTE_STACK ", JSON.stringify(data))
                send("get_stack_frame_vars", [0])
            "stack_frame_vars":
                remaining = int(data[0])
                locals.clear()
                seen_locals.clear()
                if remaining <= 0:
                    print("AUTHORED_CONDITIONS_REMOTE_EMPTY ", frame)
                    quit(1)
                    return
            "stack_frame_var":
                if data.size() == 5 and int(data[1]) == 0 and data[0] in unique_locals:
                    if seen_locals.has(data[0]):
                        print("AUTHORED_CONDITIONS_REMOTE_DUPLICATE_LOCAL ", data[0], " ", frame)
                        quit(1)
                        return
                    seen_locals[data[0]] = true
                if data.size() == 5 and int(data[1]) == 0 and data[0] in variant_values and str(frame[2]).begins_with(variant_frame_prefix):
                    var pending: Array = variant_values[data[0]]
                    var literal: Variant = pending.pop_front() if not pending.is_empty() else null
                    var value: Variant = data[3]
                    var expected: Variant = str_to_var(literal) if literal is String and literal not in ["<allocated-rid>", "<borrowed-object>", "<live-signal>", "<empty-signal>"] else null
                    var matches: bool = literal is String and typeof(value) == typeof(expected) and value == expected
                    if literal == "<allocated-rid>":
                        matches = typeof(value) == TYPE_RID and value.is_valid()
                    var type_name := type_string(typeof(value))
                    var value_text: String
                    if literal == "<borrowed-object>":
                        matches = value is Object and value.get_class() == "EncodedObjectAsID"
                        value_text = str(value.get_object_id()) if matches else ""
                        matches = matches and not value_text.is_empty() and value_text != "0"
                        type_name = "EncodedObjectAsID" if matches else type_name
                    elif literal in ["<live-signal>", "<empty-signal>"]:
                        matches = typeof(value) == TYPE_SIGNAL
                        if matches:
                            var id: int = value.get_object_id()
                            var signal_name: StringName = value.get_name()
                            matches = (id != 0 and signal_name == &"changed") if literal == "<live-signal>" else (id == 0 and signal_name == &"")
                            value_text = str(id)
                        else:
                            value_text = ""
                    else:
                        value_text = var_to_str(value)
                    print("AUTHORED_CONDITIONS_REMOTE_VARIANT ", JSON.stringify(
                        [frame[1], data[0], type_name, value_text, matches]))
                if data.size() == 5 and (int(data[1]) == 0 or (int(data[1]) == 1 and not locals.has(data[0]))):
                    locals[data[0]] = data[3]
                remaining -= 1
                if remaining == 0:
                    print("AUTHORED_CONDITIONS_REMOTE_STOP ", JSON.stringify([frame, locals]))
                    var query: Variant = evaluation_queries.get(str(int(frame[1])), [])
                    pending_queries = query.duplicate() if query is Array else [query]
                    if pending_queries.is_empty():
                        resume_at_line()
                    else:
                        send("evaluate", [pending_queries.front(), 0])
            "evaluation_return":
                if pending_queries.is_empty() or data.size() != 5 or data[0] != pending_queries.front():
                    print("AUTHORED_CONDITIONS_REMOTE_EVALUATION_MALFORMED ", data)
                    quit(1)
                    return
                print("AUTHORED_CONDITIONS_REMOTE_EVALUATED ", JSON.stringify([frame[1], data[0], data[3]]))
                pending_queries.pop_front()
                if pending_queries.is_empty():
                    resume_at_line()
                else:
                    send("evaluate", [pending_queries.front(), 0])
            "authored_conditions_probe:done":
                print("AUTHORED_CONDITIONS_REMOTE_DONE ", JSON.stringify(data))
                quit(0)
                return
    print("AUTHORED_CONDITIONS_REMOTE_TIMEOUT ", frame)
    quit(1)
"""


def method_lines(source, function):
    scope = next(i for i, line in enumerate(source) if f"fun {function}(" in line)
    end = next(i for i, line in enumerate(source[scope + 1:], scope + 1) if line == "    }")
    return list(enumerate(source[scope:end + 1], scope + 1))


def authored_conditions(source):
    function = "kotlin_multiline_boolean_calls"
    body = method_lines(source, function)
    markers = [f'continuationBoolean("{tag}",' for tag in "iab"]
    first_if, first_when, second_when = [next(i for i, line in body if mark in line) for mark in markers]
    synthetic = next(i for i, line in body if line.strip() == "else -> 8L")
    ordered = [first_if, first_when, first_if, first_when, second_when, first_if, first_when, second_when]
    traces = ["", "i", "", "i", "ia", "", "i", "ia"]
    totals = [0, 1, 0, 0, 0, 0, 0, 0]
    fixture = {
        "anchors": [first_if, first_when, second_when, synthetic],
        "calls": [[function, True, True], [function, False, True], [function, False, False]],
        "results": ["1:2:ia", "0:4:iab", "0:8:iab"],
    }
    expected = [([STORE, line, function], {"continuationTrace": trace, "total": total})
                for line, trace, total in zip(ordered, traces, totals)]
    return fixture, expected


def split_type_operands(source, *, grouped=False):
    function = "kotlin_grouped_type_operands" if grouped else "kotlin_split_type_operands"
    body = method_lines(source, function)
    prefix = "grouped " if grouped else ""
    markers = tuple(prefix + label for label in
                    ("safe cast type", "positive test type", "negative test type", "checked cast type", "optional test type"))
    anchors = [next(i for i, text in body if marker in text) for marker in markers]
    fixture = {"anchors": anchors, "calls": [[function, False], [function, True]],
               "results": ["null:false:true:caught:false:9:sinhe", "ok:true:false:ok:true:11:sinht"]}
    snapshots = [("s", 3), ("si", 5), ("sin", 7), ("sinh", 9), ("sinht", 11)]
    expected = [([STORE, line, function], {"continuationTrace": trace, "observed": observed})
                for length in (4, 5) for line, (trace, observed) in zip(anchors[:length], snapshots[:length], strict=True)]
    return fixture, expected


def closing_type_operands(source):
    function = "kotlin_closing_type_operands"
    body = method_lines(source, function)
    markers = ("closing safe cast type", "closing positive test type", "closing negative test type",
               "closing checked cast type", "ordinary inline type control")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    next_line = next(i for i, line in body if line.strip() == 'continuationTrace += "q"')
    fixture = {"anchors": anchors, "calls": [[function, False], [function, True]],
               "step_after": [anchors[0]], "results": ["null:false:true:caught:false:11:sqinheo",
                                                       "ok:true:false:ok:true:11:sqinho"]}
    fixtures = [
        [(anchors[0], "s", 3), (next_line, "s", 3), (anchors[1], "sqi", 5),
         (anchors[2], "sqin", 7), (anchors[3], "sqinh", 9), (anchors[4], "sqinhe", 9)],
        [(anchors[0], "s", 3), (next_line, "s", 3), (anchors[1], "sqi", 5),
         (anchors[2], "sqin", 7), (anchors[3], "sqinh", 9), (anchors[4], "sqinh", 9)],
    ]
    expected = [([STORE, line, function], {"continuationTrace": trace, "observed": observed})
                for case in fixtures for line, trace, observed in case]
    return fixture, expected


def grouped_type_operands(source):
    return split_type_operands(source, grouped=True)


def split_bound_references(source):
    function = "kotlin_split_bound_references"
    body = method_lines(source, function)
    anchors = [next(i for i, line in body if f"split bound {kind} name" in line)
               for kind in ("method", "property")]
    fixture = {"anchors": anchors, "calls": [[function, False], [function, True]],
               "results": ["disabled:", "9:17:17:abfg"]}
    expected = [([STORE, line, function], {"continuationTrace": trace, "observed": observed})
                for line, trace, observed in zip(anchors, ("a", "ab"), (3, 5), strict=True)]
    return fixture, expected


def split_class_references(source):
    function = "kotlin_split_class_references"
    body = method_lines(source, function)
    markers = ("split dynamic class name", "split second dynamic class name", "split static class control")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    fixture = {"anchors": anchors, "calls": [[function, False], [function, True]],
               "results": ["disabled:", "true:true:5:ab"]}
    expected = [([STORE, line, function], {"continuationTrace": trace, "observed": observed})
                for line, trace, observed in zip(anchors, ("a", "ab", "ab"), (3, 5, 5), strict=True)]
    return fixture, expected


def split_unbound_references(source):
    function = "kotlin_split_unbound_references"
    body = method_lines(source, function)
    markers = ("split top-level function name", "split unbound method name", "split unbound property name",
               "split constructor reference name", "split unbound class name", "ordinary reference control")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    fixture = {"anchors": anchors, "calls": [[function, False], [function, True]],
               "results": ["disabled:1", "18:tmp:true:8"]}
    expected = [([STORE, line, function], {"continuationTrace": trace, "observed": observed})
                for line, trace, observed in zip(anchors, ("", "t", "tm", "tm", "tmp", "tmp"),
                                                  (1, 7, 13, 13, 18, 18), strict=True)]
    return fixture, expected


def closing_reference_receivers(source):
    function = "kotlin_closing_reference_receivers"
    body = method_lines(source, function)
    markers = ("closing receiver method", "closing receiver property", "closing receiver class",
               "single line receiver control")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    next_line = next(i for i, line in body if line.strip() == "observed += method(5L)")
    fixture = {"anchors": anchors, "calls": [[function, False], [function, True]], "step_after": [anchors[0]],
               "results": ["disabled:1", "30:mpcs:true:13:30"]}
    expected = [([STORE, line, function], {"continuationTrace": trace, "observed": observed})
                for line, trace, observed in zip(anchors, ("m", "mp", "mpc", "mpc"),
                                                  (3, 13, 28, 28), strict=True)]
    expected.insert(1, ([STORE, next_line, function], {"continuationTrace": "m", "observed": 3}))
    return fixture, expected


def leading_reference_operators(source):
    function = "kotlin_leading_reference_operators"
    body = method_lines(source, function)
    markers = ("leading bound method operator", "leading unbound property operator",
               "leading dynamic class operator", "leading static class operator",
               "trailing bound operator control", "same-line operator control")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    next_line = next(i for i, line in body if line.strip() == "observed += method(5L)")
    fixture = {"anchors": anchors, "calls": [[function, False], [function, True]], "step_after": [anchors[0]],
               "results": ["disabled:1", "19:audt:true:19:6"]}
    expected = [([STORE, line, function], {"continuationTrace": trace, "observed": observed})
                for line, trace, observed in zip(anchors, ("a", "a", "aud", "aud", "audt", "audt"),
                                                  (3, 11, 17, 17, 19, 19), strict=True)]
    expected.insert(1, ([STORE, next_line, function], {"continuationTrace": "a", "observed": 3}))
    return fixture, expected


def split_parameterized_references(source):
    function = "kotlin_split_parameterized_references"
    body = method_lines(source, function)
    markers = ("split parameterized method name", "split projected property name",
               "split functional type argument name", "ordinary parameterized reference control")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    fixture = {"anchors": anchors, "calls": [[function, False], [function, True]],
               "results": ["disabled:1", "11:npf:1"]}
    expected = [([STORE, line, function], {"continuationTrace": trace, "observed": observed})
                for line, trace, observed in zip(anchors, ("", "n", "np", "npf"), (1, 3, 5, 11), strict=True)]
    return fixture, expected


def lowest_bit_divisors(source):
    function = "kotlin_lowest_bit_divisor_continuations"
    body = method_lines(source, function)
    markers = ("int lowest bit", "long lowest bit", "different bit control", "after lowest bit calls")
    anchors = [next(i for i, line in body if line.rstrip().endswith(f"// {marker}")) for marker in markers]
    fixture = {"anchors": anchors, "calls": [[function, mode] for mode in range(3)], "integer_arguments": True,
               "results": ["42:43:44:3:ilc", "32:33:18:3:ilc", "8:9:10:3:ilc"]}
    expected = []
    for selected, control in ((17, 17), (12, 4), (0, 0)):
        rows = (("i", 1, 7, selected), ("il", 2, 7, selected), ("ilc", 2, 2, control), ("ilc", 3, None, None))
        expected.extend(([STORE, line, function], {
            "continuationTrace": trace, "calls": calls, "delta": delta, "selected": value,
        }) for line, (trace, calls, delta, value) in zip(anchors, rows, strict=True))
    return fixture, expected


def offset_xor_divisors(source):
    function = "kotlin_offset_xor_divisor_continuations"
    body = method_lines(source, function)
    markers = ("int offset xor", "long offset xor", "different xor control", "after offset xor calls")
    anchors = [next(i for i, line in body if line.rstrip().endswith(f"// {marker}")) for marker in markers]
    fixture = {"anchors": anchors, "calls": [[function, mode] for mode in range(3)], "integer_arguments": True,
               "results": ["-40:57:58:3:ilc", "24:57:16:3:ilc", "-40:-39:10:3:ilc"]}
    expected = []
    for narrow, wide, control in ((-24, 24, 24), (8, 24, 3), (-24, -24, 0)):
        rows = (("i", 1, 7, narrow), ("il", 2, 7, wide), ("ilc", 2, 2, control), ("ilc", 3, None, None))
        expected.extend(([STORE, line, function], {
            "continuationTrace": trace, "calls": calls, "delta": delta, "selected": value,
        }) for line, (trace, calls, delta, value) in zip(anchors, rows, strict=True))
    return fixture, expected


def grouped_membership(source):
    function = "kotlin_grouped_membership"
    body = method_lines(source, function)
    markers = ("membership opener", "negated membership right", "conditional membership right",
               'bucket("r", 5L, "c")', "explicit contains argument")
    inside, outside, conditional, interior, explicit = [
        next(i for i, text in body if marker in text) for marker in markers
    ]
    fixture = {
        "anchors": [inside, outside, conditional, interior, explicit],
        "calls": [[function, False], [function, True]],
        "results": ["true:true:false:true:43:rlcRLCxyz", "true:true:true:true:57:rlcRLCtsuxyz"],
    }
    snapshots = [(inside, "", 1), (outside, "rlc", 15),
                 (inside, "", 1), (outside, "rlc", 15), (conditional, "rlcRLC", 29)]
    expected = [([STORE, line, function], {"continuationTrace": trace, "observed": observed})
                for line, trace, observed in snapshots]
    return fixture, expected


def script_value_contains_declaration(source):
    lines = list(enumerate(source, 1))
    owner = next(line for line, text in lines if "private class ContinuationMembershipBucket(" in text)
    return next(line for line, text in lines if line > owner and "operator fun contains(value: Long): Boolean" in text)


def script_value_contains_frames(source, step=False):
    function = "kotlin_script_value_contains_frames"
    body = method_lines(source, function)
    declaration = script_value_contains_declaration(source)
    statement = declaration + 1

    def locate(marker):
        return next(line for line, text in body if marker in text)

    include = locate("value membership actual receiver")
    exclude = locate("value negated membership actual receiver")
    caught = locate("check(failure.message ==")
    excluded = locate("val excluded =")
    explicit = locate("val explicit =")
    returned = locate('return "$included:')
    stacks, expected = [], []

    def operator(caller, value, trace):
        for line in ((declaration, statement) if step else (statement,)):
            stacks.append([6, STORE, line, "contains", STORE, caller, function])
            expected.append(([STORE, line, "contains"],
                             {"mode": None, "observed": None, "value": value, "continuationTrace": trace}))

    def resumed(line, mode, observed, trace):
        stacks.append([3, STORE, line, function])
        expected.append(([STORE, line, function],
                         {"mode": mode, "observed": observed, "value": None, "continuationTrace": trace}))

    for mode, prefix, observed in ((1, "rlc", 29), (2, "r!", 22), (3, "rlc!", 29)):
        if mode != 2:
            operator(include, 2, "rl")
            resumed(caught if mode == 3 else excluded, mode, observed, "rlc")
        operator(exclude, 9, prefix + "RL")
        resumed(explicit, mode, observed + 9, prefix + "RLc")
        operator(explicit, 2, prefix + "RLceX")
        resumed(returned, mode, observed + 18, prefix + "RLceXc")
    return {
        "anchors": [declaration] if step else [statement],
        "step_after": [declaration] if step else [], "out_after": [statement],
        "calls": [[function, mode] for mode in (1, 2, 3)], "integer_arguments": True,
        "record_full_stack": True, "expected_full_stacks": stacks,
        "unique_locals": ["mode", "observed", "value"],
        "results": ["true:true:true:false:47:rlcRLceXc", "false:true:true:false:40:r!RLceXc",
                    "false:true:true:false:47:rlc!RLceXc"],
    }, expected


def script_value_contains_reused(source):
    function = "kotlin_grouped_membership"
    body = method_lines(source, function)
    operator = script_value_contains_declaration(source) + 1
    stacks, expected = [], []
    base = [("membership opener", 3, "rl"), ("negated membership right", 9, "rlcRL")]
    optional = ("conditional membership right", 2, "rlcRLCts")
    for enabled in (False, True):
        rows = [*base, optional] if enabled else base
        rows = [*rows, ("val explicit =", 0, "rlcRLCtsuxy" if enabled else "rlcRLCxy")]
        for marker, value, trace in rows:
            caller = next(line for line, text in body if marker in text)
            stacks.append([6, STORE, operator, "contains", STORE, caller, function])
            expected.append(([STORE, operator, "contains"],
                             {"value": value, "observed": None, "continuationTrace": trace}))
    return {
        "anchors": [operator], "calls": [[function, False], [function, True]], "record_full_stack": True,
        "expected_full_stacks": stacks,
        "results": ["true:true:false:true:43:rlcRLCxyz", "true:true:true:true:57:rlcRLCtsuxyz"],
    }, expected


def custom_range(source):
    function = "kotlin_custom_range_continuations"
    explicit = "kotlin_explicit_range_call"
    body = method_lines(source, function)
    closed, opened = [next(i for i, line in body if f'continuationRangeEnd("{tag}",' in line) for tag in ("r", "R")]
    negative = next(i for i, line in method_lines(source, explicit) if 'continuationRangeEnd("y",' in line)
    fixture = {
        "anchors": [closed, opened, negative],
        "calls": [[function, False], [function, True], [explicit]],
        "results": ["disabled:", "true:false:lricLReC", "true:xyic"],
    }
    expected = [([STORE, closed, function], {"continuationTrace": "l"}),
                ([STORE, opened, function], {"continuationTrace": "lricL"})]
    return fixture, expected


def grouped_index_operands(source):
    function = "kotlin_grouped_index_operands"
    body = method_lines(source, function)
    markers = ("read row opener", "read column opener", "update row opener", "update column opener",
               'run { index("r", 1)', 'run { index("R", 1)', "explicit row group", "explicit column group")
    anchors = [next(i for i, text in body if marker in text) for marker in markers]
    fixture = {"anchors": anchors, "calls": [[function, False], [function, True]],
               "results": ["disabled:", "22:39:27:33:trcgTRCgvsxyzg"]}
    expected = [([STORE, line, function], {"continuationTrace": trace, "observed": number})
                for line, trace, number in zip(anchors[:4], ("t", "tr", "trcgT", "trcgTR"), (5, 7, 13, 15), strict=True)]
    return fixture, expected


def grouped_index_assignments(source):
    function = "kotlin_grouped_index_assignments"
    body = method_lines(source, function)
    markers = ("setter row opener", "setter column opener", "assigned value group",
               'run { index("r", 1)', "explicit setter row", "explicit setter column", "explicit setter value")
    anchors = [next(i for i, text in body if marker in text) for marker in markers]
    fixture = {"anchors": anchors, "calls": [[function, False], [function, True]],
               "results": ["disabled:", "17:37:33:arcvsxyzws"]}
    expected = [([STORE, line, function], {"continuationTrace": trace, "observed": number})
                for line, trace, number in zip(anchors[:3], ("a", "ar", "arc"), (5, 7, 9), strict=True)]
    return fixture, expected


def grouped_index_compound(source):
    function = "kotlin_grouped_index_compound"
    body = method_lines(source, function)
    markers = ("plus group", "minus group", "times group", "division group", "remainder group",
               "in-place group", 'operand("v", 5L)', "explicit plus group")
    anchors = [next(i for i, text in body if marker in text) for marker in markers]
    fixture = {"anchors": anchors, "calls": [[function, False], [function, True]],
               "results": ["disabled:", "27:35:94:53:0:13:19:109:arcgvsbrcgvscrcgvsdrcgvsercgvsirchvpxgw"]}
    traces = ("arcg", "arcgvsbrcg", "arcgvsbrcgvscrcg", "arcgvsbrcgvscrcgvsdrcg",
              "arcgvsbrcgvscrcgvsdrcgvsercg", "arcgvsbrcgvscrcgvsdrcgvsercgvsirch")
    expected = [([STORE, line, function], {"continuationTrace": trace, "observed": number})
                for line, trace, number in zip(anchors[:6], traces, (9, 25, 41, 57, 73, 89), strict=True)]
    return fixture, expected


def grouped_property_compound(source):
    function = "kotlin_grouped_property_compound"
    body = method_lines(source, function)
    markers = (
        "plus property group", "minus property group", "times property group",
        "division property group", "remainder property group", "safe property group",
        "in-place property group", 'operand("v", 5L)', "explicit property call",
    )
    anchors = [next(index for index, text in body if marker in text) for marker in markers]
    fixture = {
        "anchors": anchors,
        "calls": [[function, mode] for mode in range(3)],
        "integer_arguments": True,
        "results": [
            "disabled:",
            "10:13:19:127:agvsbgvscgvsdgvsegvsngqsihvpxgw",
            "3:13:12:115:agvsbgvscgvsdgvsegvsnihvpxgw",
        ],
    }
    traces = ("ag", "agvsbg", "agvsbgvscg", "agvsbgvscgvsdg", "agvsbgvscgvsdgvseg")
    basic = [([STORE, line, function], {"continuationTrace": trace, "observed": value})
             for line, trace, value in zip(anchors[:5], traces, (7, 23, 39, 55, 71), strict=True)]
    safe = ([STORE, anchors[5], function], {"continuationTrace": "agvsbgvscgvsdgvsegvsng", "observed": 87})
    in_place = [
        ([STORE, anchors[6], function], {"continuationTrace": trace, "observed": value})
        for trace, value in (("agvsbgvscgvsdgvsegvsngqsih", 103), ("agvsbgvscgvsdgvsegvsnih", 91))
    ]
    return fixture, [*basic, safe, in_place[0], *basic, in_place[1]]


def named_local_capture_case(source, grouped, group_index, first_write_is_scalar):
    fixture, stops = grouped(source)
    first = fixture["anchors"][group_index]
    function = stops[0][0][2]
    body = method_lines(source, function)
    declaration = next(i for i, text in body if "fun operand(mark:" in text)
    entry = declaration + 1
    restored = next(i for i, text in body if "val explicit =" in text)
    fixture["anchors"].append(restored)
    fixture["step_after"] = [first, entry]
    fixture["absent_locals"] = {first: ("mark", "value"), restored: ("mark", "value")}
    updated = []
    for frame, variables in stops:
        updated.append((frame, dict(variables, mark=None, value=None)))
        if frame[1] == first:
            entered = dict(variables, mark="v", value=3)
            updated.append(([STORE, entry, function], entered))
            refreshed = (dict(entered, observed=entered["observed"] + 8) if first_write_is_scalar else
                         dict(entered, continuationTrace=entered["continuationTrace"] + "v"))
            updated.append(([STORE, entry + 1, function], refreshed))
            updated.append(([STORE, restored, function], {
                "continuationTrace": entered["continuationTrace"] + "vp",
                "observed": entered["observed"] + (8 if first_write_is_scalar else 10),
                "mark": None, "value": None,
            }))
    return fixture, updated


def named_local_capture(source):
    return named_local_capture_case(source, grouped_property_compound, 6, False)


def named_local_capture_index(source):
    return named_local_capture_case(source, grouped_index_compound, 5, True)


def named_local_capture_shadow(source):
    function = "kotlin_named_local_capture_shadow"
    body = method_lines(source, function)
    anchors = [next(line for line, text in body if marker in text) for marker in (
        "named local argument", "captured counter", "restored engine argument")]
    fixture = {"anchors": anchors, "calls": [[function, 1], [function, 2]],
               "integer_arguments": True, "results": ["1:10:10:i", "2:16:16:i"],
               "present_locals": {line: ("observed", "count") for line in anchors}}
    snapshots = (("", None, 7), ("i", None, 7), ("i", 1, 10),
                 ("", 9, 7), ("i", 9, 7), ("i", 2, 16))
    expected = [([STORE, line, function], {"continuationTrace": trace, "observed": observed, "count": count})
                for line, (trace, observed, count) in zip(anchors * 2, snapshots, strict=True)]
    return fixture, expected


def grouped_elvis(source):
    function = "kotlin_grouped_elvis"
    body = method_lines(source, function)
    markers = ("outer fallback group", "fallback after same-line opener", "conditional fallback group",
               "nested fallback group", "inner fallback group")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    interior = next(i for i, line in body if 'fallback("b", "first")' in line)
    fixture = {
        "anchors": [*anchors, interior],
        "calls": [[function, mode] for mode in range(3)],
        "integer_arguments": True,
        "results": [
            "present-a:present-c:present-e:present-h:9:aceh",
            "first:second:third:fourth:27:abcdefhij",
            "first:second:alternate:nested:23:abcdeghi",
        ],
    }
    expected = []
    for traces, counts in (
        (("a", "abc", "abcde", "abcdefh", "abcdefhi"), (3, 9, 15, 21, 23)),
        (("a", "abc", "abcde", "abcdegh"), (3, 9, 15, 21)),
    ):
        expected.extend(([STORE, line, function], {"continuationTrace": trace, "observed": count})
                        for line, trace, count in zip(anchors[:len(traces)], traces, counts, strict=True))
    return fixture, expected


def grouped_transfers(source):
    function = "kotlin_grouped_transfer"
    body = method_lines(source, function)
    markers = ("direct return group", "labeled return group", "throw operand group")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    trace = "kotlin_grouped_transfer_trace"
    fixture = {
        "anchors": anchors,
        "calls": [call for mode in range(4) for call in ([function, mode], [trace])],
        "integer_arguments": True,
        "results": ["default", "ez", "return", "az", "label", "bcez", "error", "dfz"],
    }
    expected = [
        ([STORE, line, function], {"continuationTrace": "", "observed": count})
        for line, count in zip(anchors, (11, 12, 13), strict=True)
    ]
    return fixture, expected


def grouped_try_transfers(source):
    function = "kotlin_grouped_try_transfer"
    body = method_lines(source, function)
    markers = ("grouped direct return try", "grouped labeled return try",
               "grouped throw try", "ordinary try operand control")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    trace = "kotlin_grouped_try_transfer_trace"
    fixture = {
        "anchors": anchors,
        "calls": [call for mode in range(5) for call in ([function, mode], [trace])],
        "integer_arguments": True,
        "results": ["default", "xz", "direct", "abcz", "label", "dexz", "error", "fgyz", "plain", "hiz"],
    }
    expected = [
        ([STORE, line, function], {"continuationTrace": "", "observed": count})
        for line, count in zip(anchors, (21, 22, 23, 24), strict=True)
    ]
    return fixture, expected


def conditional_assignments(source):
    function = "kotlin_conditional_assignment"
    body = method_lines(source, function)
    markers = ("conditional initializer if", "conditional initializer when",
               "conditional assignment if", "conditional assignment try",
               "conditional assignment control")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    trace = "kotlin_conditional_assignment_trace"
    fixture = {
        "anchors": anchors,
        "calls": [call for mode in range(6) for call in ([function, mode], [trace])],
        "integer_arguments": True,
        "results": ["prior", "z", "first", "az", "second", "bz", "third", "cz",
                    "fourth", "defz", "control", "gz"],
    }
    expected = [
        ([STORE, line, function], {"continuationTrace": "", "observed": count})
        for line, count in zip(anchors, range(31, 36), strict=True)
    ]
    return fixture, expected


def conditional_arguments(source):
    function = "kotlin_conditional_arguments"
    body = method_lines(source, function)
    markers = ("positional conditional argument", "named conditional argument",
               "vararg conditional argument", "ordinary argument control")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    trace = "kotlin_conditional_arguments_trace"
    fixture = {
        "anchors": anchors,
        "calls": [call for mode in range(5) for call in ([function, mode], [trace])],
        "integer_arguments": True,
        "results": ["untaken", "z", "head:first", "abo", "head:second", "cdo",
                    "head:third", "efm", "head:control", "gho"],
    }
    expected = [
        ([STORE, line, function], {"continuationTrace": prefix, "observed": count})
        for line, prefix, count in zip(anchors, "aceg", range(51, 55), strict=True)
    ]
    return fixture, expected


def reordered_conditionals(source):
    function = "kotlin_reordered_conditionals"
    body = method_lines(source, function)
    markers = ("reordered conditional if", "reordered conditional when",
               "reordered conditional try", "reordered ordinary control")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    trace = "kotlin_reordered_conditionals_trace"
    output = "first:second:third"
    fixture = {
        "anchors": anchors,
        "calls": [call for mode in range(5) for call in ([function, mode], [trace])],
        "integer_arguments": True,
        "results": ["untaken", "z", output, "abco", output, "defo",
                    output, "ghijo", output, "klmo"],
    }
    expected = [
        ([STORE, line, function], {"continuationTrace": prefix, "observed": count})
        for line, prefix, count in zip(anchors, "adgk", range(61, 65), strict=True)
    ]
    return fixture, expected


def conditional_loops(source):
    function = "kotlin_conditional_loops"
    body = method_lines(source, function)
    markers = ("while conditional body", "for conditional body", "do conditional body",
               "grouped ordinary loop body control", "skipped conditional body", "shadowed conditional body",
               "destructured conditional body", "loop locals restored", "opaque shadowed loop binding")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    trace = "kotlin_conditional_loops_trace"
    fixture = {
        "anchors": anchors,
        "calls": [call for mode in range(9) for call in ([function, mode], [trace])],
        "integer_arguments": True,
        "integer_results": True,
        "results": [70, "", 72, "ab", 75, "cd", 72, "ef", 72, "gg", 70, "", 11, "ij", 85, "klm", 72, "o"],
    }
    def stop(anchor, prefix, observed, mode, index=None, untouched=None, label="breakstore"):
        return ([STORE, anchors[anchor], function],
                {"continuationTrace": prefix, "observed": observed, "mode": mode,
                 "index": index, "untouched": untouched, "label": label})

    expected = [
        stop(0, "", 70, 1), stop(0, "a", 71, 1),
        stop(1, "", 70, 2, index=1), stop(1, "c", 72, 2, index=2),
        stop(2, "", 70, 3), stop(2, "e", 71, 3),
        stop(3, "", 70, 4), stop(3, "g", 71, 4),
        stop(5, "", 1, 6, untouched=8), stop(5, "i", 2, 6, untouched=9),
        stop(6, "", 70, 3, label="first"), stop(6, "k", 73, 5, label=None),
        stop(7, "kl", 78, 7), stop(8, "", None, 8),
    ]
    return fixture, expected


def conditional_arms(source):
    function = "kotlin_conditional_arms"
    body = method_lines(source, function)
    markers = ("selected grouped when arm", "selected grouped if case",
               "selected grouped else when", "plain nested if control", "untaken grouped when check")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    trace = "kotlin_conditional_arms_trace"
    fixture = {
        "anchors": anchors,
        "calls": [call for mode in range(6) for call in ([function, mode], [trace])],
        "integer_arguments": True,
        "results": ["none", "z", "first", "ab", "second", "cde", "third", "fgh", "control", "ijk", "skipped", "lm"],
    }
    expected = [
        ([STORE, line, function], {"continuationTrace": prefix, "observed": count})
        for line, prefix, count in zip(anchors[:4], "acfi", range(81, 85), strict=True)
    ]
    return fixture, expected


def conditional_subjects(source):
    function = "kotlin_conditional_subjects"
    body = method_lines(source, function)
    markers = ("when grouped if subject", "when grouped when subject", "when grouped boolean subject",
               "when ordinary subject control", "when untaken conditional subject")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    trace = "kotlin_conditional_subjects_trace"
    fixture = {
        "anchors": anchors,
        "calls": [call for mode in range(6) for call in ([function, mode], [trace])],
        "integer_arguments": True,
        "results": ["none", "z", "first", "abc", "second", "def", "short", "gh", "fourth", "ij", "none", "kz"],
    }
    expected = [
        ([STORE, line, function], {"continuationTrace": "", "observed": count})
        for line, count in zip(anchors[:4], range(91, 95), strict=True)
    ]
    return fixture, expected


def conditional_headers(source):
    function = "kotlin_conditional_headers"
    body = method_lines(source, function)
    markers = ("nested if header condition", "nested when label condition",
               "nested while header condition", "ordinary header control", "skipped nested header condition")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    trace = "kotlin_conditional_headers_trace"
    fixture = {
        "anchors": anchors,
        "calls": [call for mode in range(6) for call in ([function, mode], [trace])],
        "integer_arguments": True,
        "results": ["none", "z", "first", "abc", "second", "def", "third", "gigihj", "fourth", "kl", "skipped", "mo"],
    }
    expected = [
        ([STORE, anchors[index], function], {"continuationTrace": prefix, "observed": count})
        for index, prefix, count in ((0, "", 101), (1, "", 102), (2, "", 100),
                                     (2, "gi", 101), (2, "gigi", 102), (3, "", 104))
    ]
    return fixture, expected


def conditional_do_tails(source):
    function = "kotlin_conditional_do_tails"
    body = method_lines(source, function)
    markers = ("grouped tail after if body", "grouped tail after when body",
               "grouped tail with local control", "skipped tail after break")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    trace = "kotlin_conditional_do_tails_trace"
    fixture = {
        "anchors": anchors,
        "calls": [call for mode in range(5) for call in ([function, mode], [trace])],
        "integer_arguments": True,
        "results": ["110", "", "112", "acbd", "114", "egfh", "112", "ijik", "111", "l"],
    }
    expected = [
        ([STORE, anchors[index], function], {"continuationTrace": prefix, "observed": count, "gate": gate})
        for index, prefix, count, gate in ((0, "a", 111, None), (0, "acb", 112, None),
                                           (1, "e", 112, None), (1, "egf", 114, None),
                                           (2, "i", 111, 113), (2, "iji", 112, 114))
    ]
    return fixture, expected


def conditional_for_sources(source):
    function = "kotlin_conditional_for_sources"
    body = method_lines(source, function)
    markers = ("grouped if iterable source", "grouped when iterable source",
               "ordinary iterable source control", "untaken grouped iterable source")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    trace = "kotlin_conditional_for_sources_trace"
    fixture = {
        "anchors": anchors,
        "calls": [call for mode in range(5) for call in ([function, mode], [trace])],
        "integer_arguments": True,
        "results": ["120", "", "123", "aihnb", "129", "cde", "122", "fg", "120", "k"],
    }
    expected = [([STORE, line, function], {"continuationTrace": "", "observed": 120})
                for line in anchors[:3]]
    return fixture, expected


def boolean_return_groups(source):
    function = "kotlin_boolean_return_groups"
    body = method_lines(source, function)
    markers = ("direct grouped and skipped", "direct grouped and evaluated",
               "labeled grouped or skipped", "labeled grouped or evaluated",
               "ordinary return control", "unopened grouped return check")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    trace = "kotlin_boolean_return_groups_trace"
    fixture = {
        "anchors": anchors,
        "calls": [call for mode in range(7) for call in ([function, mode], [trace])],
        "integer_arguments": True,
        "results": [False, "z", False, "a", True, "bc", True, "de", True, "fgh", True, "i", False, "jz"],
    }
    expected = [([STORE, line, function], {"continuationTrace": "", "observed": count})
                for line, count in zip(anchors[:5], range(131, 136), strict=True)]
    return fixture, expected


def elvis_transfer_groups(source):
    function = "kotlin_elvis_transfer_groups"
    body = method_lines(source, function)
    markers = ("grouped return left present", "grouped return fallback", "grouped throw fallback",
               "grouped labeled null choice", "ordinary throw control", "unvisited grouped null choice")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    trace = "kotlin_elvis_transfer_groups_trace"
    fixture = {
        "anchors": anchors,
        "calls": [call for mode in range(7) for call in ([function, mode], [trace])],
        "integer_arguments": True,
        "results": ["none", "zg", "left", "ag", "right", "bcg", "error", "defg",
                    "label", "hig", "control", "jfg", "none", "kzg"],
    }
    expected = [([STORE, line, function], {"continuationTrace": "", "observed": count})
                for line, count in zip(anchors[:5], range(141, 146), strict=True)]
    return fixture, expected


def safe_transfer_groups(source):
    function = "kotlin_safe_transfer_groups"
    body = method_lines(source, function)
    markers = ("grouped safe direct present", "grouped safe direct null", "grouped safe chain present",
               "grouped safe labeled null", "ordinary safe transfer control", "unopened safe transfer check")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    trace = "kotlin_safe_transfer_groups_trace"
    fixture = {
        "anchors": anchors,
        "calls": [call for mode in range(7) for call in ([function, mode], [trace])],
        "integer_arguments": True,
        "results": ["none", "z", "ok", "ab", None, "c", "ok", "def",
                    "fallback", "ghi", "control", "j", "none", "kz"],
    }
    expected = [([STORE, line, function], {"continuationTrace": "", "observed": count})
                for line, count in zip(anchors[:5], range(151, 156), strict=True)]
    return fixture, expected


def safe_values(source):
    function = "kotlin_safe_values"
    body = method_lines(source, function)
    markers = ("safe value initializer", "safe value assignment", "safe value positional",
               "safe value reordered", "safe value original control", "safe value skipped")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    trace = "kotlin_safe_values_trace"
    fixture = {
        "anchors": anchors,
        "calls": [call for mode in range(7) for call in ([function, mode], [trace])],
        "integer_arguments": True,
        "results": ["original", "", "present", "abc", None, "d", "present", "efgh!",
                    "firstlast", "ijkl!", "control", "m", "original", "o"],
    }
    expected = [([STORE, line, function], {"continuationTrace": progress, "observed": count})
                for line, count, progress in zip(anchors[:5], range(161, 166), ("", "", "e", "i", ""), strict=True)]
    return fixture, expected


def elvis_argument_groups(source):
    function = "kotlin_elvis_argument_groups"
    body = method_lines(source, function)
    markers = ("grouped Elvis positional argument", "grouped Elvis reordered argument",
               "grouped Elvis variadic argument", "grouped Elvis local initializer",
               "ordinary argument continuation control", "unopened Elvis variadic argument")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    trace = "kotlin_elvis_argument_groups_trace"
    fixture = {
        "anchors": anchors,
        "calls": [call for mode in range(7) for call in ([function, mode], [trace])],
        "integer_arguments": True,
        "results": ["none", "z", "head:ok", "abo", "head:fallback", "cdeo", "head:tail", "fghm",
                    "saved", "ij", "head:control", "klo", "none", "qz"],
    }
    expected = [([STORE, line, function], {"continuationTrace": prefix, "observed": count})
                for line, prefix, count in zip(anchors[:5], ("a", "", "f", "", "k"), range(161, 166), strict=True)]
    return fixture, expected


def null_control_operands(source):
    function = "kotlin_null_control_operands"
    body = method_lines(source, function)
    markers = ("grouped Elvis safe subject", "grouped Elvis fallback subject",
               "grouped Elvis iterable operand", "grouped safe null subject",
               "ordinary operand control", "unopened grouped control operand")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    trace = "kotlin_null_control_operands_trace"
    fixture = {
        "anchors": anchors,
        "calls": [call for mode in range(7) for call in ([function, mode], [trace])],
        "integer_arguments": True,
        "results": ["none", "z", "first", "abc", "second", "def", "183", "ghij",
                    "fourth", "kl", "fifth", "mo", "none", "qz"],
    }
    expected = [([STORE, line, function], {"continuationTrace": "", "observed": count})
                for line, count in zip(anchors[:5], range(171, 176), strict=True)]
    return fixture, expected


def null_boolean_headers(source):
    function = "kotlin_null_boolean_headers"
    body = method_lines(source, function)
    markers = ("null choice if header", "null choice when guard", "null choice while header",
               "ordinary null header control", "unopened null choice guard")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    trace = "kotlin_null_boolean_headers_trace"
    fixture = {
        "anchors": anchors,
        "calls": [call for mode in range(6) for call in ([function, mode], [trace])],
        "integer_arguments": True,
        "results": ["none", "z", "first", "abc", "second", "def", "182", "ghighigj", "control", "kl", "skipped", "mo"],
    }
    expected = [
        ([STORE, anchors[index], function], {"continuationTrace": prefix, "observed": count})
        for index, prefix, count in ((0, "", 181), (1, "", 182), (2, "", 180),
                                     (2, "ghi", 181), (2, "ghighi", 182), (3, "", 184))
    ]
    return fixture, expected


def raw_short_template_operands(source):
    function = "kotlin_raw_short_template_operands"
    body = method_lines(source, function)
    markers = ("|short-first=", "|short-second=", "compact short interpolation control")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    fixture = {"anchors": anchors, "calls": [[function, False], [function, True]],
               "results": ["disabled", "short-first=alpha|short-second=37:suffix:same:suffix"]}
    expected = [([STORE, line, function], {"first": "alpha", "second": 37, "suffix": "suffix"})
                for line in anchors]
    return fixture, expected


def raw_line_template_operands(source):
    function = "kotlin_raw_line_template_operands"
    body = method_lines(source, function)
    markers = ("raw first line interpolation", "raw grouped line interpolation",
               "raw structured line interpolation", "ordinary compact interpolation control")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    fixture = {
        "anchors": anchors,
        "calls": [[function, False], [function, True]],
        "results": ["disabled", "first=alpha|second=beta|branch=chosen:same:control:11:abcde"],
    }
    expected = [([STORE, line, function], {"continuationTrace": trace, "observed": observed})
                for line, trace, observed in zip(anchors, ("", "a", "ab", "abcd"), (1, 3, 5, 9), strict=True)]
    return fixture, expected


def structured_template_operands(source):
    function = "kotlin_structured_template_operands"
    body = method_lines(source, function)
    markers = ("grouped conditional interpolation", "grouped Elvis interpolation",
               "first raw safe interpolation", "second raw conditional interpolation",
               "ordinary interpolation control", "unopened interpolation", "trivia interpolation operand",
               "grouped ordinary interpolation operand", "raw interpolation after entry trivia",
               "local interpolation operand", "authored static class interpolation",
               "authored dynamic class interpolation", "unopened class interpolation",
               "authored singleton interpolation", "authored qualified Unit interpolation", "authored enum interpolation",
               "unopened enum interpolation")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    trace = "kotlin_structured_template_operands_trace"
    fixture = {
        "anchors": anchors,
        "calls": [call for mode in range(15) for call in ([function, mode], [trace])],
        "integer_arguments": True,
        "results": ["none", "z", "first:value", "ab", "second:fallback", "cd",
                    "raw:chosen:second", "efgh", "ordinary:control", "i", "none", "jz",
                    "comment:value", "k", "raw:group:next", "lm", "scalar:188", "", "class:static", "s", "class:dynamic", "tu", "none", "vz",
                    "values:startone:kotlin.Unit", "w", "enum:READY: end", "x", "none", "yz"],
    }
    positions = (0, 1, 2, 3, 4, 6, 7, 8, 9, 10, 11, 13, 14, 15)
    prefixes = ("", "", "", "ef", "", "", "", "l", "", "", "", "w", "w", "")
    observed = (181, 182, 183, 184, 184, 186, 187, 187, 188, 189, 190, 192, 192, 193)
    expected = [([STORE, anchors[index], function], {"continuationTrace": prefix, "observed": value})
                for index, prefix, value in zip(positions, prefixes, observed, strict=True)]
    return fixture, expected


def mixed_template_concat(source):
    function = "kotlin_mixed_template_concat"
    body = method_lines(source, function)
    markers = ("mixed concat after template", "mixed concat before template",
               "mixed concat template control", "mixed concat ordinary control", "mixed concat trailing literal",
               "mixed concat leading literal", "mixed concat grouped left", "mixed concat grouped right",
               "mixed concat grouped chain")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    trace = "kotlin_mixed_template_concat_trace"
    fixture = {
        "anchors": anchors,
        "calls": [call for mode in range(1, 10) for call in ([function, mode], [trace])],
        "integer_arguments": True,
        "results": ["lhs:left:right", "ab", "lhs:left:right", "cd",
                    "lhs:left:right", "ef", "ordinary:control", "gh",
                    "lhs:left:right", "i", "lhs:left:right", "j",
                    "lhs:left:right", "kl", "lhs:left:right", "mn", "lhs:left:middle:right", "opq"],
    }
    prefixes = ("a", "c", "e", "", "i", "", "k", "m", "op")
    expected = [([STORE, line, function], {"continuationTrace": prefix, "observed": 208 + index})
                for index, (line, prefix) in enumerate(zip(anchors, prefixes, strict=True))]
    return fixture, expected


def structured_index_operands(source):
    function = "kotlin_structured_index_operands"
    body = method_lines(source, function)
    markers = ("read structured row opener", "read structured column opener",
               "write structured row opener", "write structured column opener",
               "update structured row opener", "update structured column opener",
               "explicit structured call inner", "read structured row inner", "read structured column inner",
               "write structured row inner", "write structured column inner",
               "update structured row inner", "update structured column inner",
               "explicit structured call opener", "untaken structured index opener")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    trace = "kotlin_structured_index_operands_trace"
    fixture = {
        "anchors": anchors,
        "calls": [call for mode in range(6) for call in ([function, mode], [trace])],
        "integer_arguments": True,
        "results": ["10", "", "33", "abcdg", "34", "efhis", "39", "jklgms", "21", "opqg", "10", "r"],
    }
    expected = [([STORE, line, function], {"continuationTrace": prefix, "observed": count})
                for line, prefix, count in zip(anchors[:7], ("a", "ab", "e", "ef", "j", "jk", "o"),
                                               (190, 191, 190, 191, 190, 191, 190), strict=True)]
    return fixture, expected


def structured_index_updates(source):
    function = "kotlin_structured_index_updates"
    body = method_lines(source, function)
    markers = ("structured compound plus opener", "structured compound minus opener",
               "structured in-place opener", "structured throwing RHS opener",
               "explicit structured arithmetic opener", "structured compound plus inner",
               "structured compound minus inner", "structured in-place inner",
               "structured throwing RHS inner", "explicit structured arithmetic inner")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    trace = "kotlin_structured_index_updates_trace"
    fixture = {
        "anchors": anchors,
        "calls": [call for mode in range(6) for call in ([function, mode], [trace])],
        "integer_arguments": True,
        "results": ["10", "", "17", "abcgdes", "7", "fhigjs", "15", "klmgnp", "10", "qrtgv", "17", "wyzgu"],
    }
    expected = [([STORE, line, function], {"continuationTrace": prefix, "observed": 202})
                for line, prefix in zip(anchors[:5], ("abcg", "fhig", "klmg", "qrtg", "wyzg"), strict=True)]
    return fixture, expected


def structured_operator_operands(source):
    function = "kotlin_structured_operator_operands"
    body = method_lines(source, function)
    markers = ("structured numeric comparison opener", "structured custom comparison opener",
               "structured custom range opener", "structured membership opener",
               "explicit structured comparison inner", "structured numeric comparison inner",
               "structured custom comparison inner", "structured custom range inner",
               "structured membership inner", "skipped structured membership opener",
               "explicit structured comparison opener")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    trace = "kotlin_structured_operator_operands_trace"
    fixture = {
        "anchors": anchors,
        "calls": [call for mode in range(7) for call in ([function, mode], [trace])],
        "integer_arguments": True,
        "results": ["210", "", "true", "ab", "true", "dec", "5", "fghr", "false", "jim", "false", "", "1", "klc"],
    }
    expected = [([STORE, line, function], {"continuationTrace": prefix, "observed": observed})
                for line, prefix, observed in zip(anchors[:5], ("a", "d", "f", "", "k"),
                                                   (211, 211, 211, 210, 211), strict=True)]
    return fixture, expected


def structured_spreads(source):
    function = "kotlin_structured_spreads"
    body = method_lines(source, function)
    markers = ("split array spread star", "split array spread group", "direct spread control",
               "conditional spread inner", "Elvis spread inner", "skipped spread star")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    trace = "kotlin_structured_spreads_trace"
    fixture = {
        "anchors": anchors,
        "calls": [call for mode in range(5) for call in ([function, mode], [trace])],
        "integer_arguments": True,
        "results": ["220", "", "334", "abcdt", "234", "efght", "378", "ijkt", "false", ""],
    }
    expected = [([STORE, line, function], {"continuationTrace": prefix, "observed": observed})
                for line, prefix, observed in zip(anchors[:3], ("ab", "e", "i"), (222, 221, 221), strict=True)]
    return fixture, expected


def catch_scope(source):
    function = "kotlin_catch_scope"
    body = method_lines(source, function)
    markers = ("catch masks parameter", "catch masks outer scalar", "catch rebound scalar",
               "catch masks restored", "finally sees enclosing scope", "following statement sees enclosing scope")
    anchors = [next(i for i, line in body if line.rstrip().endswith(f"// {marker}")) for marker in markers]
    trace = "kotlin_catch_scope_trace"
    fixture = {
        "anchors": anchors,
        "calls": [call for mode in range(3) for call in ([function, mode], [trace])],
        "integer_arguments": True,
        "unique_locals": ["mode", "observed"],
        "results": ["230:17", "nef", "230:18", "aef", "230:40", "bcdef"],
    }

    def stop(anchor, prefix, mode, observed, stable):
        return ([STORE, anchors[anchor], function],
                {"continuationTrace": prefix, "mode": mode, "observed": observed, "stable": stable})

    expected = [
        stop(4, "n", 0, 230, 6), stop(5, "ne", 0, 230, 11),
        stop(0, "", "ScopeFailure", 230, 5), stop(4, "a", 1, 230, 7), stop(5, "ae", 1, 230, 12),
        stop(1, "", 2, "IllegalArgumentException", 5), stop(2, "b", 2, 17, 8),
        stop(3, "bc", 2, "IllegalArgumentException", 25), stop(4, "bcd", 2, 230, 29),
        stop(5, "bcde", 2, 230, 34),
    ]
    return fixture, expected


def structured_writes(source):
    function = "kotlin_structured_writes"
    body = method_lines(source, function)
    markers = ("/* grouped property write */", "/* grouped indexed write */", "/* grouped safe write */",
               "/* grouped throwing write */", "// grouped explicit set inner", "// grouped property write inner",
               "// grouped indexed write inner", "// grouped safe write inner", "// grouped throwing write inner",
               "/* grouped explicit set opener */")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    trace = "kotlin_structured_writes_trace"
    fixture = {
        "anchors": anchors,
        "calls": [call for mode in range(7) for call in ([function, mode], [trace])],
        "integer_arguments": True,
        "results": ["10", "", "3", "abs", "7", "cdefhw", "6", "ijks", "10", "i", "10", "lmno", "11", "pqrtw"],
    }
    expected = [([STORE, line, function], {"continuationTrace": prefix, "observed": observed})
                for line, prefix, observed in zip(anchors[:5], ("a", "cde", "i", "lmn", "pqr"),
                                                   (240, 242, 240, 242, 242), strict=True)]
    return fixture, expected


def structured_when_labels(source):
    function = "kotlin_structured_when_labels"
    body = method_lines(source, function)
    markers = ("/* structured conditional when label */", "/* structured Elvis when label */",
               "// structured Elvis when inner", "/* structured try when label */",
               "/* ordinary dynamic when label */", "// structured conditional when inner",
               "// structured try when inner")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    trace = "kotlin_structured_when_labels_trace"
    fixture = {
        "anchors": anchors,
        "calls": [call for mode in range(6) for call in ([function, mode], [trace])],
        "integer_arguments": True,
        "results": ["250", "", "selected", "ab", "selected", "acde", "try", "acdefg",
                    "plain", "acdefgh", "absent", "acdefgh"],
    }
    expected = [([STORE, line, function], {"continuationTrace": prefix, "observed": observed})
                for count in (1, 3, 4, 5, 5)
                for line, prefix, observed in zip(anchors[:count], ("a", "ac", "ac", "acde", "acdefg")[:count],
                                                   (251, 252, 252, 254, 256)[:count], strict=True)]
    return fixture, expected


def structured_prefix(source):
    function = "kotlin_structured_prefix"
    body = method_lines(source, function)
    markers = ("/* conditional unary minus opener */", "/* Elvis unary plus opener */",
               "/* try unary not opener */", "// conditional unary minus inner",
               "// Elvis unary plus inner", "// try unary not inner",
               "/* explicit unary minus opener */", "// explicit unary minus inner")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    trace = "kotlin_structured_prefix_trace"
    fixture = {
        "anchors": anchors,
        "calls": [call for mode in range(6) for call in ([function, mode], [trace])],
        "integer_arguments": True,
        "results": ["260", "", "-3", "am", "14", "bcp", "true", "den", "false", "", "-6", "fm"],
    }
    expected = [([STORE, line, function], {"continuationTrace": "", "observed": 260}) for line in anchors[:3]]
    return fixture, expected


def structured_infix(source):
    function = "kotlin_structured_infix"
    body = method_lines(source, function)
    markers = ("/* conditional infix member opener */", "/* Elvis infix extension opener */",
               "/* try infix member opener */", "// explicit member group inner",
               "// conditional infix member inner", "// Elvis infix extension inner",
               "// try infix member inner", "/* explicit member group opener */")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    trace = "kotlin_structured_infix_trace"
    fixture = {
        "anchors": anchors,
        "calls": [call for mode in range(6) for call in ([function, mode], [trace])],
        "integer_arguments": True,
        "results": ["270", "", "5", "abm", "19", "cden", "true", "fghm", "false", "", "17", "ijm"],
    }
    expected = [([STORE, line, function], {"continuationTrace": prefix, "observed": 271})
                for line, prefix in zip(anchors[:4], ("a", "c", "f", "i"), strict=True)]
    return fixture, expected


def structured_short_circuit(source):
    function = "kotlin_structured_short_circuit"
    body = method_lines(source, function)
    markers = ("/* structured and opener */", "/* structured or opener */", "/* structured Boolean try opener */",
               "// explicit Boolean argument inner", "// structured and inner", "// structured or inner",
               "// structured Boolean try inner", "/* explicit Boolean argument opener */")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    trace = "kotlin_structured_short_circuit_trace"
    fixture = {
        "anchors": anchors,
        "calls": [call for mode in range(7) for call in ([function, mode], [trace])],
        "integer_arguments": True,
        "results": ["280", "", "true", "ab", "false", "a", "true", "cde",
                    "true", "c", "false", "fgh", "false", "ij"],
    }
    expected = [([STORE, line, function], {"continuationTrace": prefix, "observed": 281})
                for line, prefix in zip(anchors[:4], ("a", "c", "f", "i"), strict=True)]
    return fixture, expected


def signed_bound_divisor_continuations(source):
    function = "kotlin_signed_bound_divisor_continuations"
    body = method_lines(source, function)
    markers = ("signed positive bound stop", "signed reversed bound stop",
               "signed equality bound stop", "signed zero-permitting control")
    anchors = [next(i for i, line in body if line.rstrip().endswith(f"// {marker}")) for marker in markers]
    trace = function + "_trace"
    fixture = {
        "anchors": anchors,
        "calls": [call for mode in range(4) for call in ([function, mode], [trace])],
        "integer_arguments": True,
        "results": [result for summary in ("14:31:44:57:4", "18:31:44:57:4",
                                           "14:23:44:49:4", "14:31:36:49:4") for result in (summary, "qreu")],
    }
    rows = (("q", 1, 7), ("qr", 2, 7), ("qre", 3, 7), ("qreu", 3, 2))
    expected = [([STORE, line, function], {"continuationTrace": prefix, "calls": calls, "delta": delta})
                for _ in range(4) for line, (prefix, calls, delta) in zip(anchors, rows, strict=True)]
    return fixture, expected


def structured_arithmetic(source):
    function = "kotlin_structured_arithmetic"
    body = method_lines(source, function)
    markers = ("/* grouped arithmetic operator */", "/* grouped arithmetic local update */",
               "/* grouped arithmetic native division */", "// explicit arithmetic call inner",
               "// grouped arithmetic operator inner", "// grouped arithmetic local update inner",
               "// grouped arithmetic native division inner", "/* explicit arithmetic call group */")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    trace = function + "_trace"
    fixture = {
        "anchors": anchors,
        "calls": [call for mode in range(6) for call in ([function, mode], [trace])],
        "integer_arguments": True,
        "results": ["290", "", "5", "abp", "12", "cd", "6", "efg", "11", "efgh", "13", "ijp"],
    }
    rows = ((0, "a", 291, None), (1, "", 290, 7), (2, "e", 291, 11),
            (2, "e", 291, 11), (3, "i", 291, None))
    expected = [([STORE, anchors[index], function],
                 {"continuationTrace": prefix, "observed": observed, "local": local})
                for index, prefix, observed, local in rows]
    return fixture, expected


def member_extension_compounds(source):
    function = "kotlin_member_extension_compounds"
    body = method_lines(source, function)
    markers = ("member extension direct group", "member extension local group",
               "member extension property group", "member extension in-place group",
               "member extension explicit group", "member extension indexed group")
    anchors = [next(line for line, text in body if marker in text) for marker in markers]
    fixture = {
        "anchors": anchors,
        "calls": [[function, mode] for mode in range(7)],
        "integer_arguments": True,
        "absent_locals": {anchors[2]: ["mark"], anchors[5]: ["mark"]},
        "results": ["disabled", "15:202:abp", "15:202:cdp", "25:206:ogxps", "13:201:ym", "11:202:uvp", "25:206:rgzps"],
    }
    expected = [([STORE, line, function], {"continuationTrace": trace, "observed": count})
                for line, trace, count in zip([*anchors[:4], anchors[5]], ("a", "c", "og", "", "rg"),
                                               (201, 201, 203, 200, 203), strict=True)]
    return fixture, expected


def private_member_value_plus_frames(source, step=False):
    function = "kotlin_private_member_value_plus_frames"
    body = method_lines(source, function)
    declaration = next(i for i, text in enumerate(source, 1)
                       if "fun ContinuationMemberAmount.plus(value: Long)" in text)
    statement = declaration + 1
    group = next(i for i, text in body if "private value addition grouped" in text)
    caught = next(i for i, text in body if "check(failure.message ==" in text)
    explicit = next(i for i, text in body if "private explicit value addition" in text)
    returned = next(i for i, text in body if 'return "${result.number}:' in text)
    stacks, expected = [], []

    def operator(caller, argument, trace):
        for line in ((declaration, statement) if step else (statement,)):
            stacks.append([6, STORE, line, "plus", STORE, caller, function])
            expected.append(([STORE, line, "plus"],
                             {"mode": None, "value": argument, "observed": None, "continuationTrace": trace}))

    def resumed(line, mode, observed, trace):
        stacks.append([3, STORE, line, function])
        expected.append(([STORE, line, function],
                         {"mode": mode, "value": None, "observed": observed, "continuationTrace": trace}))

    for mode, prefix in ((1, "lrp"), (2, "lr!"), (3, "lrp!")):
        if mode != 2:
            operator(group, -99 if mode == 3 else 5, "lr")
            resumed(caught if mode == 3 else explicit, mode, 22, "lrp")
        operator(explicit, 2, prefix + "x")
        resumed(returned, mode, 23, prefix + "xp")
    return {
        "anchors": [declaration] if step else [statement],
        "step_after": [declaration] if step else [], "out_after": [statement],
        "calls": [[function, mode] for mode in (1, 2, 3)], "integer_arguments": True,
        "record_full_stack": True, "expected_full_stacks": stacks,
        "unique_locals": ["mode", "value", "observed"],
        "results": ["13:15:23:lrpxp", "8:10:23:lr!xp", "8:10:23:lrp!xp"],
    }, expected


def private_member_value_writebacks(source, name="plus", scalar="Long", suffix="", results=(15, 25),
                                    indexed=("rgz", 206, "row: Int")):
    trace, final, indices = indexed
    function = "kotlin_member_extension_compounds" + suffix
    body = method_lines(source, function)
    operator = next(i + 1 for i, text in enumerate(source, 1)
                    if f"fun ContinuationMemberAmount.{name}(value: {scalar})" in text)
    rows = (
        (2, "local", 'return "${value.number}:', 3, "cd", 202, "cdp"),
        (3, "property", 'return "${holder.stored.number}:', 5, "ogx", 206, "ogxps"),
        (6, "indexed", 'return "${board.stored.number}:', 5, trace, final, trace + "ps"),
    )
    property_effect = next(i + 1 for i, text in body if "ContinuationMemberHolder { mark ->" in text)
    indexed_setter = next(i + 1 for i, text in enumerate(source, 1)
                          if f"operator fun set({indices}, value: ContinuationMemberAmount)" in text)
    writeback_lines = {
        "property": (property_effect, {"mark": "s", "observed": 204}),
        "indexed": (indexed_setter, {"observed": final - 2}),
    }
    anchors, stacks, expected = [operator], [], []

    def stop(line, locals_):
        stacks.append([3, STORE, line, function])
        expected.append(([STORE, line, function], locals_))

    for mode, kind, return_marker, argument, before, observed, after in rows:
        group = next(i for i, text in body if f"member extension {kind} group" in text)
        resumed = next(i for i, text in body if return_marker in text)
        stacks.append([6, STORE, operator, name, STORE, group, function])
        expected.append(([STORE, operator, name],
                         {"mode": None, "value": argument, "observed": None, "continuationTrace": before}))
        if kind in writeback_lines:
            # Both actual setter paths run before the caller's next statement.
            writeback, locals_ = writeback_lines[kind]
            stop(writeback, {"mode": mode, "value": None, "continuationTrace": before + "p", **locals_})
        anchors.append(resumed)
        stop(resumed, {"mode": mode, "observed": observed, "continuationTrace": after})
    return {
        "anchors": anchors, "out_after": [operator],
        "calls": [[function, mode] for mode, *_ in rows], "integer_arguments": True,
        "record_full_stack": True, "expected_full_stacks": stacks, "per_stop_locals": True,
        "results": [f"{results[0]}:202:cdp", f"{results[1]}:206:ogxps", f"{results[1]}:{final}:{trace}ps"],
    }, expected


def private_member_value_plus_negative(source):
    function = "kotlin_private_member_value_plus_negative"
    lines = list(enumerate(source, 1))
    declaration = next(i for i, text in lines if "fun ContinuationMemberAmount.plus(value: Long)" in text)
    inlined = next(i for i, text in lines if "inline value addition body" in text)
    resumed = next(i for i, text in lines if "value addition negative resume" in text)
    return inline_member_operator_frame(source, function, [declaration, declaration + 1, inlined - 1, inlined, resumed],
                                        "plus", "12:8:i:p", formals=(("value", 5),), after="i")


# Token, first and final values, values after an exception, foreign/inline receiver result.
MEMBER_ASSIGNMENTS = {
    "plusAssign": ("+=", "13:15", "8:10", "12:8:i:m"),
    "minusAssign": ("-=", "3:1", "8:6", "4:-2:i:m"),
    "timesAssign": ("*=", "40:80", "8:16", "32:15:i:m"),
    "divAssign": ("/=", "1:0", "8:4", "2:0:i:m"),
    "remAssign": ("%=", "3:1", "8:0", "0:3:i:m"),
}


def private_member_assignment_frames(source, name, step=False):
    _, normal, failed, _ = MEMBER_ASSIGNMENTS[name]
    function = f"kotlin_private_member_{name.lower()}_frames"
    body = method_lines(source, function)
    declaration = next(i for i, text in enumerate(source, 1)
                       if f"fun ContinuationMemberCell.{name}(value: Long)" in text)
    statement = declaration + 1
    group = next(i for i, text in body if "private assignment right" in text)
    caught = next(i for i, text in body if "check(failure.message ==" in text)
    after = next(i for i, text in body if "val after = cell.number" in text)
    explicit = next(i for i, text in body if "private explicit assignment" in text)
    returned = next(i for i, text in body if 'return "$after:' in text)
    stacks, expected = [], []

    def operator(caller, argument, trace):
        for line in ((declaration, statement) if step else (statement,)):
            stacks.append([6, STORE, line, name, STORE, caller, function])
            expected.append(([STORE, line, name],
                             {"mode": None, "value": argument, "observed": None, "continuationTrace": trace}))

    def resumed(line, mode, observed, trace):
        stacks.append([3, STORE, line, function])
        expected.append(([STORE, line, function],
                         {"mode": mode, "value": None, "observed": observed, "continuationTrace": trace}))

    for mode, prefix in ((1, "rm"), (2, "r!"), (3, "rm!")):
        if mode != 2:
            operator(group, -99 if mode == 3 else 5, "r")
            resumed(caught if mode == 3 else after, mode, 21, "rm")
        operator(explicit, 2, prefix + "x")
        resumed(returned, mode, 22, prefix + "xm")
    return {
        "anchors": [declaration] if step else [statement],
        "step_after": [declaration] if step else [], "out_after": [statement],
        "calls": [[function, mode] for mode in (1, 2, 3)], "integer_arguments": True,
        "record_full_stack": True, "expected_full_stacks": stacks,
        "unique_locals": ["mode", "value", "observed"],
        "results": [f"{normal}:22:rmxm", f"{failed}:22:r!xm", f"{failed}:22:rm!xm"],
    }, expected


def private_member_assignment_negative(source, name):
    token, _, _, result = MEMBER_ASSIGNMENTS[name]
    function = f"kotlin_private_member_{name.lower()}_negative"
    lines = list(enumerate(source, 1))
    declaration = next(i for i, text in lines if f"fun ContinuationMemberCell.{name}(value: Long)" in text)
    inlined = next(i for i, text in lines if f"fun InlineContinuationMemberCell.{name}(value: Long)" in text) + 1
    resumed = next(i for i, text in method_lines(source, function) if "assignment negative resume" in text)
    return inline_member_operator_frame(source, function, [declaration, declaration + 1, inlined - 1, inlined, resumed],
                                        name, result, formals=(("value", 5),),
                                        invocation_marker=f"inlined {token} 5L", after="i")


def stored_lambda_snapshot(source):
    function = "kotlin_stored_lambda_snapshot"
    body = method_lines(source, function)
    inner = next(line for line, text in body if "stored lambda inner" in text)
    resumed = next(line for line, text in body if "stored lambda return group" in text)
    fixture = {
        "anchors": [inner, resumed],
        "calls": [[function, mode] for mode in (1, 2)],
        "integer_arguments": True,
        "present_locals": {inner: ["privateMarker"]},
        "absent_locals": {resumed: ["privateMarker"]},
        "results": ["14:306:lvp", "24:306:lvp"],
    }
    expected = [([STORE, line, function], {"continuationTrace": "l", "observed": observed, "privateMarker": marker})
                for _ in (1, 2) for line, observed, marker in ((inner, 300, "l"), (resumed, 305, None))]
    return fixture, expected


def foreign_stored_lambda_snapshot(source):
    store = "kotlin_foreign_lambda_store"
    invoke = "kotlin_foreign_lambda_invoke"
    nested = "kotlin_foreign_lambda_nested"
    unrelated = next(line for line, text in method_lines(source, store) if "unrelated lambda statement" in text)
    caller = method_lines(source, invoke)
    holder = next(index for index, text in enumerate(source) if "private class ContinuationStoredLambda(" in text)
    getter = next(line for line, text in enumerate(source[holder:], holder + 1) if 'effect("l")' in text)
    # A direct Kotlin property getter has no engine frame. Stop only in the nested
    # registered method, and leave its caller positioned at the accessor invocation.
    before_callback = next(line for line, text in caller if 'val result = holder.recoveringValue +' in text)
    resumed = next(line for line, text in caller if "foreign lambda caller resumed group" in text)
    nested_stop = next(line for line, text in method_lines(source, nested) if "actual nested engine frame" in text)
    fixture = {
        "anchors": [getter, unrelated, nested_stop, resumed],
        "calls": [[fn, mode] for mode in (1, 2) for fn in (store, invoke)],
        "engine_callbacks": {invoke: nested},
        "record_full_stack": True,
        "expected_full_stacks": [[6, STORE, nested_stop, nested, STORE, before_callback, invoke],
                                 [3, STORE, resumed, invoke]] * 2,
        "integer_arguments": True,
        "present_locals": {nested_stop: ["value"], resumed: ["invokerLocal"]},
        "absent_locals": {nested_stop: ["foreignMarker", "captured", "invokerLocal"],
                          resumed: ["foreignMarker", "captured", "value"]},
        "results": ["stored", "14:501:lnvp", "stored", "24:502:lnvp"],
    }
    expected = [([STORE, nested_stop, nested], {"continuationTrace": "l", "value": 400, "invokerLocal": None}),
                ([STORE, resumed, invoke], {"continuationTrace": "ln", "value": None, "invokerLocal": 500})] * 2
    return fixture, expected


def property_accessor_independent_frame(source):
    function = "kotlin_debug_property_frame"
    getter = next(i for i, text in enumerate(source, 1) if "// accessor getter statement" in text)
    setter = next(i for i, text in enumerate(source, 1) if "// accessor setter statement" in text)
    body = method_lines(source, function)
    set_call, get_call, resume = [
        next(i for i, text in body if marker in text) for marker in
        ("// accessor setter invocation", "// accessor getter invocation", "// accessor caller resumes")
    ]
    set_name = "set debugPropertyFixture"
    get_name = "get debugPropertyFixture"
    fixture = {
        "anchors": [setter, getter, resume],
        "calls": [[function, False], [function, True]],
        "record_full_stack": True,
        "expected_full_stacks": [
            [6, STORE, setter, set_name, STORE, set_call, function],
            [6, STORE, getter, get_name, STORE, get_call, function],
            [3, STORE, resume, function],
        ] * 2,
        "present_locals": {setter: ["setterLocal"], getter: ["getterLocal"], resume: ["callerLocal"]},
        "absent_locals": {setter: ["callerLocal", "getterLocal"], getter: ["callerLocal", "setterLocal"],
                          resume: ["getterLocal", "setterLocal"]},
        "results": ["27:7:sr", "-1:7:sr"],
    }
    expected = [
        ([STORE, setter, set_name], {"continuationTrace": "", "setterLocal": 22, "getterLocal": None, "callerLocal": None}),
        ([STORE, getter, get_name], {"continuationTrace": "s", "setterLocal": None, "getterLocal": 27, "callerLocal": None}),
        ([STORE, resume, function], {"continuationTrace": "s", "setterLocal": None, "getterLocal": None, "callerLocal": 7}),
    ] * 2
    return fixture, expected


def property_public_accessor_independent_frame(source):
    function = "kotlin_debug_public_property_frame"
    getter = next(i for i, text in enumerate(source, 1) if "// public accessor getter" in text)
    setter = next(i for i, text in enumerate(source, 1) if "// public accessor setter" in text)
    setter_next = setter + 1
    assert source[setter_next - 1].strip() == "publicAccessorRaw = setterLocal"
    body = method_lines(source, function)
    set_call, get_call, resume = [
        next(i for i, text in body if marker in text) for marker in
        ("// public accessor caller set", "// public accessor caller get", "// public accessor caller resumes")
    ]
    set_name = "set debugPublicPropertyFixture"
    get_name = "get debugPublicPropertyFixture"
    fixture = {
        "anchors": [setter, getter, resume],
        "calls": [[function, False], [function, True]],
        "step_after": [setter],
        "record_full_stack": True,
        "expected_full_stacks": [
            [6, STORE, setter, set_name, STORE, set_call, function],
            [6, STORE, setter_next, set_name, STORE, set_call, function],
            [6, STORE, getter, get_name, STORE, get_call, function],
            [3, STORE, resume, function],
        ] * 2,
        "present_locals": {setter: ["setterLocal"], setter_next: ["setterLocal"], getter: ["getterLocal"], resume: ["callerLocal", "elsewhere", "other"]},
        "absent_locals": {setter: ["callerLocal", "getterLocal", "elsewhere"],
                          setter_next: ["callerLocal", "getterLocal", "elsewhere"],
                          getter: ["callerLocal", "setterLocal", "elsewhere"],
                          resume: ["getterLocal", "setterLocal"]},
        "results": ["27:7:47:sr", "-1:7:47:sr"],
    }
    expected = [
        ([STORE, setter, set_name], {"publicAccessorTrace": "", "setterLocal": 22, "getterLocal": None,
                                    "callerLocal": None, "elsewhere": None, "other": None}),
        ([STORE, setter_next, set_name], {"publicAccessorTrace": "s", "setterLocal": 22, "getterLocal": None,
                                         "callerLocal": None, "elsewhere": None, "other": None}),
        ([STORE, getter, get_name], {"publicAccessorTrace": "s", "setterLocal": None, "getterLocal": 27,
                                    "callerLocal": None, "elsewhere": None, "other": None}),
        ([STORE, resume, function], {"publicAccessorTrace": "s", "setterLocal": None, "getterLocal": None,
                                     "callerLocal": 7, "elsewhere": 47, "other": None}),
    ] * 2
    return fixture, expected


def property_accessor_transfer_continuations(source):
    function = "kotlin_debug_accessor_transfers"
    getter_name = "get transferAccessor"
    entry, returned, thrown, invocation, resumed = [
        next(line for line, text in enumerate(source, 1) if marker in text)
        for marker in ("// accessor transfer entry", "/* accessor return operand */",
                       "/* accessor throw operand */", "// accessor transfer invocation",
                       "// accessor transfer caller resumes")
    ]
    fixture = {
        "anchors": [entry, returned, thrown, resumed],
        "calls": [[function, False], [function, True]],
        "record_full_stack": True,
        "expected_full_stacks": [
            [6, STORE, anchor, getter_name, STORE, invocation, function]
            if anchor != resumed else [3, STORE, resumed, function]
            for anchor in (entry, returned, resumed, entry, thrown, resumed)
        ],
        "present_locals": {entry: ["getterLocal"], returned: ["getterLocal"],
                           thrown: ["getterLocal"], resumed: ["callerLocal"]},
        # Only the authored read may execute the getter, even on the throwing path.
        "results": ["33:7:33:agr", "-1:7:33:atr"],
    }
    expected = [
        ([STORE, line, function if line == resumed else getter_name],
         {"transferAccessorTrace": trace, "transferAccessor": "<computed property>",
          "getterLocal": None if line == resumed else 31, "callerLocal": 7 if line == resumed else None})
        for line, trace in ((entry, ""), (returned, "a"), (resumed, "ag"),
                            (entry, ""), (thrown, "a"), (resumed, "at"))
    ]
    return fixture, expected


def property_accessor_inline_continuations(source):
    function = "kotlin_debug_accessor_inline"
    getter_name = "get inlineAccessorFixture"
    nested, outer, getter, invocation, caller = [
        next(line for line, text in enumerate(source, 1) if marker in text)
        for marker in ("/* accessor inline continuation */", "// accessor inline outer resumes",
                       "// accessor inline getter resumes", "// accessor inline invocation",
                       "// accessor inline caller resumes")
    ]
    locals_by_line = {
        nested: {"getterLocal": 30, "outer": 30, "prepared": 31, "inner": 31, "nestedLocal": 33},
        outer: {"getterLocal": 30, "outer": 30, "prepared": 31, "nested": 34},
        getter: {"getterLocal": 30, "total": 64},
        caller: {"callerLocal": 7, "foreign": 64, "result": 64},
    }
    names = set().union(*(locals_.keys() for locals_ in locals_by_line.values()))
    fixture = {
        "anchors": [nested, outer, getter, caller],
        "calls": [[function]],
        "record_full_stack": True,
        "expected_full_stacks": [
            [6, STORE, line, getter_name, STORE, invocation, function]
            if line != caller else [3, STORE, caller, function]
            for line in locals_by_line
        ],
        "present_locals": {line: sorted(locals_) for line, locals_ in locals_by_line.items()},
        "absent_locals": {line: sorted(names - locals_.keys()) for line, locals_ in locals_by_line.items()},
        "results": ["64:7:64"],
    }
    expected = [
        ([STORE, line, function if line == caller else getter_name], {name: locals_.get(name) for name in names})
        for line, locals_ in locals_by_line.items()
    ]
    return fixture, expected


def property_expression_getter(source):
    function = "kotlin_debug_expression_getter"
    getter, inline, invocation, inline_invocation, caller = [
        next(line for line, text in enumerate(source, 1) if marker in text)
        for marker in ("// expression getter operand", "// expression getter inline operand",
                       "// expression getter invocation", "// expression getter inline invocation",
                       "// expression getter caller resumes")
    ]
    frames = [(getter, "get expressionGetterFixture", invocation),
              (inline, "get expressionGetterInlineFixture", inline_invocation)]
    caller_locals = {"callerLocal": 7, "foreign": 21, "result": 29, "inlineResult": 16}
    fixture = {
        "anchors": [getter, inline, caller],
        "calls": [[function]],
        "record_full_stack": True,
        "expected_full_stacks": [
            *([6, STORE, line, name, STORE, called, function] for line, name, called in frames),
            [3, STORE, caller, function],
        ],
        "absent_locals": {line: list(caller_locals) for line, _, _ in frames},
        "present_locals": {caller: list(caller_locals)},
        "results": ["29:16:7:21"],
    }
    hidden_callers = dict.fromkeys(caller_locals)
    expected = [([STORE, line, name], hidden_callers) for line, name, _ in frames]
    expected.append(([STORE, caller, function], caller_locals))
    return fixture, expected


def property_expression_setter(source):
    function = "kotlin_debug_expression_setter"
    operand, inline, invoke, inline_invoke, caller = [
        next(line for line, text in enumerate(source, 1) if marker in text)
        for marker in ("// expression setter operand", "// expression setter inline operand",
                       "// expression setter invocation", "// expression setter inline invocation",
                       "// expression setter caller resumes")
    ]
    setter = "set expressionSetterFixture"
    same_line_setter = "set expressionSetterInlineFixture"
    fixture = {
        "anchors": [operand, inline, caller],
        "calls": [[function]],
        "record_full_stack": True,
        "expected_full_stacks": [
            [6, STORE, operand, setter, STORE, invoke, function],
            [6, STORE, inline, same_line_setter, STORE, inline_invoke, function],
            [3, STORE, caller, function],
        ],
        "absent_locals": {operand: ["callerLocal"], inline: ["callerLocal"]},
        "present_locals": {caller: ["callerLocal", "foreignResult"]},
        "results": ["23:7:4"],
    }
    hidden_callers = dict.fromkeys(("callerLocal", "foreignResult"))
    return fixture, [
        ([STORE, operand, setter], hidden_callers),
        ([STORE, inline, same_line_setter], hidden_callers),
        ([STORE, caller, function], {"callerLocal": 7, "foreignResult": 4}),
    ]


def property_setter_arguments(source):
    function = "kotlin_debug_setter_arguments"
    (expression, block_entry, block_body, unsupported, expression_invoke, null_invoke,
     nullable_invoke, unsupported_invoke, caller) = [
        next(line for line, text in enumerate(source, 1) if text.rstrip().endswith("// setter argument " + marker))
        for marker in ("expression", "block entry", "block body", "unsupported", "expression invoke",
                       "null invoke", "nullable invoke", "unsupported invoke", "caller resumes")
    ]
    nullable = "set nullableSetterArgument"
    frames = [
        (expression, "set expressionSetterArgument", expression_invoke, {"assignedValue": 7}),
        (block_entry, nullable, null_invoke, {"newAmount": None}),
        (block_body, nullable, null_invoke, {"newAmount": None, "digit": 9}),
        (block_entry, nullable, nullable_invoke, {"newAmount": 6}),
        (block_body, nullable, nullable_invoke, {"newAmount": 6, "digit": 6}),
        (unsupported, "set unsupportedSetterArgument", unsupported_invoke, {"nonScalar": [1, 2]}),
        (caller, function, None, {"newAmount": 80, "foreignResult": 45}),
    ]
    names = {"assignedValue", "newAmount", "digit", "nonScalar", "foreignResult"}
    fixture = {
        "anchors": [expression, block_entry, block_body, unsupported, caller],
        "calls": [[function]],
        "record_full_stack": True,
        "expected_full_stacks": [
            [6, STORE, line, name, STORE, invoked, function]
            if invoked is not None else [3, STORE, line, function]
            for line, name, invoked, _ in frames
        ],
        "unique_locals": sorted(names),
        "present_locals": {line: sorted(values) for line, _, _, values in frames},
        "absent_locals": {line: sorted(names - values.keys()) for line, _, _, values in frames},
        "variant_frame_prefix": "set unsupportedSetterArgument",
        "variant_values": {"nonScalar": ["[1, 2]"]},
        "expected_variants": [[unsupported, "nonScalar", "Array"]],
        "results": ["7962:80:45"],
    }
    return fixture, [
        ([STORE, line, name], {key: values.get(key) for key in sorted(names)})
        for line, name, _, values in frames
    ]


def property_math_setter_arguments(source):
    function = "kotlin_debug_math_setter_arguments"

    def marked(label):
        return next(line for line, text in enumerate(source, 1) if text.rstrip().endswith("// math setter " + label))

    cases = [
        ("Vector2", "vector2Input", "Vector2", "Vector2(1.25, -2.5)"),
        ("Vector2i", "vector2iInput", "Vector2i", "Vector2i(-21, 22)"),
        ("Vector3", "vector3Input", "Vector3", "Vector3(3.25, 4.5, 5.75)"),
        ("Vector3i", "vector3iInput", "Vector3i", "Vector3i(32, -33, 34)"),
        ("Vector4", "vector4Input", "Vector4", "Vector4(4.5, 5.75, 6.25, 7.5)"),
        ("Vector4i", "vector4iInput", "Vector4i", "Vector4i(44, 45, -46, 47)"),
        ("Rect2", "rect2Input", "Rect2", "Rect2(1.0, 2.0, 5.0, 6.0)"),
        ("Rect2i", "rect2iInput", "Rect2i", "Rect2i(-1, 3, 2, 4)"),
        ("Color", "colorInput", "Nil", "null"),
        ("Color", "colorInput", "Color", "Color(0.25, 0.5, 0.75, 1.0)"),
        ("Quaternion", "quaternionInput", "Quaternion", "Quaternion(1.0, 2.0, 3.0, 4.0)"),
        ("Plane", "planeInput", "Plane", "Plane(0.0, 1.0, 0.0, 3.0)"),
        ("AABB", "aabbInput", "AABB", "AABB(1.0, 2.0, 3.0, 4.0, 5.0, 6.0)"),
        ("Transform2D", "transform2dInput", "Transform2D", "Transform2D(1.0, 2.0, 3.0, 4.0, 5.0, 6.0)"),
        ("Basis", "basisInput", "Basis", "Basis(1.0, 2.0, 3.0, 2.0, 5.0, 6.0, 3.0, 6.0, 9.0)"),
        ("Transform3D", "transform3dInput", "Transform3D", "Transform3D(1.0, 2.0, 3.0, 2.0, 5.0, 6.0, 3.0, 6.0, 9.0, 10.0, 11.0, 12.0)"),
        ("Projection", "projectionInput", "Projection", "Projection(1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0)"),
    ]
    caller = marked("caller resumes")
    names = {name for _, name, _, _ in cases}
    variant_values = {}
    expected_variants = []
    expected = []
    expected_full_stacks = []
    present = {}
    absent = {}
    anchors = []
    for kind, name, variant, literal in cases:
        line = marked("stop " + kind)
        called = marked("call " + ("nil" if variant == "Nil" else kind))
        setter = "set mathSetter" + kind
        anchors.append(line)
        variant_values.setdefault(name, []).append(literal)
        expected_variants.append([line, name, variant])
        expected_full_stacks.append([6, STORE, line, setter, STORE, called, function])
        expected.append(([STORE, line, setter], {"foreignTotal": None}))
        present[line] = [name]
        absent[line] = sorted((names - {name}) | {"foreignTotal"})
    # The remote Variant check owns the vector value assertion. Keep the
    # ordinary locals matcher focused on the scalar at the resumed caller.
    expected.append(([STORE, caller, function], {"foreignTotal": 21}))
    return {
        "anchors": list(dict.fromkeys(anchors + [caller])),
        "calls": [[function]],
        "record_full_stack": True,
        "unique_locals": sorted(names),
        "expected_full_stacks": expected_full_stacks + [[3, STORE, caller, function]],
        "present_locals": {**present, caller: ["vector2Input", "foreignTotal"]},
        "absent_locals": {**absent, caller: sorted(names - {"vector2Input"})},
        "variant_values": variant_values,
        "expected_variants": expected_variants,
        "results": ["17:-3:80:21"],
    }, expected


def property_handle_setter_arguments(source):
    function = "kotlin_debug_handle_setter_arguments"

    def marked(label):
        return next(line for line, text in enumerate(source, 1) if text.rstrip().endswith("// handle setter " + label))

    caller = marked("caller resumes")
    name, path, rid = [marked(f"{kind} stop") for kind in ("name", "path", "rid")]
    frames = [
        (name, "set namedSetterInput", marked("call name"), "nameInput", "StringName"),
        (path, "set pathSetterInput", marked("call nil"), "pathInput", "Nil"),
        (path, "set pathSetterInput", marked("call path"), "pathInput", "NodePath"),
        (rid, "set ridSetterInput", marked("call live"), "ridInput", "RID"),
        (rid, "set ridSetterInput", marked("call invalid"), "ridInput", "RID"),
    ]
    names = {"nameInput", "pathInput", "ridInput"}
    return {
        "anchors": [name, path, rid, caller],
        "calls": [[function]],
        "record_full_stack": True,
        "unique_locals": sorted(names),
        "expected_full_stacks": [
            *([6, STORE, line, setter, STORE, invoked, function] for line, setter, invoked, _, _ in frames),
            [3, STORE, caller, function],
        ],
        "present_locals": {
            **{line: [parameter] for line, _, _, parameter, _ in frames},
            caller: ["nameInput", "foreignName", "radius", "changed"],
        },
        "absent_locals": {
            **{line: sorted((names - {parameter}) | {"foreignName"}) for line, _, _, parameter, _ in frames},
            caller: ["pathInput", "ridInput"],
        },
        "variant_values": {
            "nameInput": ['&"层级/read_only"'],
            "pathInput": ["null", 'NodePath("/root/World:transform:origin")'],
            "ridInput": ["<allocated-rid>", "RID()"],
        },
        "expected_variants": [[line, parameter, variant] for line, _, _, parameter, variant in frames],
        "verify_rid_lifetime": True,
        "results": ["层级/read_only:nil:/root/World:transform:origin:true:false:11:13:caller:foreign"],
    }, [
        *[([STORE, line, setter], {"foreignName": None, "radius": None, "changed": None})
          for line, setter, _, _, _ in frames],
        ([STORE, caller, function], {"foreignName": "foreign", "radius": 11, "changed": 13}),
    ]


def property_node_setter_arguments(source):
    function = "kotlin_debug_node_setter_arguments"

    def marked(label):
        return next(line for line, text in enumerate(source, 1) if text.rstrip().endswith("// node setter " + label))

    caller = marked("caller")
    before, after, second, generic, ref, loop = [marked(label) for label in ("before", "after", "2d", "object", "ref", "loop")]
    frames = [
        (before, "set borrowedNodeSetter", marked("call node"), "nodeInput", "EncodedObjectAsID"),
        (after, "set borrowedNodeSetter", marked("call node"), "nodeInput", "Nil"),
        (before, "set borrowedNodeSetter", marked("call nil"), "nodeInput", "Nil"),
        (after, "set borrowedNodeSetter", marked("call nil"), "nodeInput", "Nil"),
        (second, "set borrowedNode2DSetter", marked("call 2d"), "node2DInput", "EncodedObjectAsID"),
        (generic, "set borrowedObjectSetter", marked("call object"), "objectInput", "EncodedObjectAsID"),
        (generic, "set borrowedObjectSetter", marked("call dead object"), "objectInput", "Nil"),
        (generic, "set borrowedObjectSetter", marked("call nil object"), "objectInput", "Nil"),
        (ref, "set concreteReferenceSetter", marked("call ref"), "referenceInput", "EncodedObjectAsID"),
        (ref, "set concreteReferenceSetter", marked("call dead ref"), "referenceInput", "Nil"),
        (ref, "set concreteReferenceSetter", marked("call nil ref"), "referenceInput", "Nil"),
        (loop, "set engineMainLoopSetter", marked("call loop"), "loopInput", "EncodedObjectAsID"),
    ]
    names = {"nodeInput", "node2DInput", "objectInput", "referenceInput", "loopInput"}
    return {
        "anchors": [before, after, second, generic, ref, loop, caller],
        "calls": [[function]],
        "record_full_stack": True,
        "unique_locals": sorted(names),
        "expected_full_stacks": [
            *([6, STORE, line, setter, STORE, invoked, function] for line, setter, invoked, _, _ in frames),
            [3, STORE, caller, function],
        ],
        "present_locals": {
            **{line: [parameter] for line, _, _, parameter, _ in frames if parameter is not None},
            caller: ["nodeInput", "nameAfterStop", "allReleased"],
        },
        "absent_locals": {
            **{line: sorted((names - {parameter}) | {"allReleased"}) for line, _, _, parameter, _ in frames},
            caller: sorted(names - {"nodeInput"}),
        },
        "variant_values": {
            "nodeInput": ["<borrowed-object>", "null", "null", "null"],
            "node2DInput": ["<borrowed-object>"],
            "objectInput": ["<borrowed-object>", "null", "null"],
            "referenceInput": ["<borrowed-object>", "null", "null"],
            "loopInput": ["<borrowed-object>"],
        },
        "expected_variants": [[line, parameter, variant] for line, _, _, parameter, variant in frames if parameter],
        "verify_borrowed_nodes": True,
        "results": [":before=true:after=false:before=false:after=false:setter-child:owner-still-live:true:false:false:true:true:73:true:false:false"],
    }, [
        *[([STORE, line, setter], {"nameAfterStop": None, "allReleased": None}) for line, setter, _, _, _ in frames],
        ([STORE, caller, function], {"nameAfterStop": "owner-still-live", "allReleased": True}),
    ]


def ordinary_debugger_collection_inspection(source):
    function = "kotlin_debug_collection_inspection"
    line = next(i for i, text in enumerate(source, 1)
                if text.rstrip().endswith("// ordinary collection debugger stop"))
    denied = '"<collection unavailable>"'
    values = [
        ("liveList", "[7, null]", "Array"),
        ("liveMap", '{"plain": 13, "optional": null}', "Dictionary"),
        ("customList", denied, "String"),
        ("customMap", denied, "String"),
        ("mixedList", '[8, "<collection unavailable>", "<collection unavailable>"]', "Array"),
        ("mixedMap", '{"inner": "<collection unavailable>", "n": 9}', "Dictionary"),
    ]
    return {
        "anchors": [line],
        "calls": [[function]],
        "record_full_stack": True,
        "unique_locals": [name for name, _, _ in values],
        "expected_full_stacks": [[3, STORE, line, function]],
        "present_locals": {line: [name for name, _, _ in values]},
        "variant_frame_prefix": function,
        "variant_values": {name: [literal] for name, literal, _ in values},
        "expected_variants": [[line, name, variant] for name, _, variant in values],
        "results": ["0"],
    }, [([STORE, line, function], {})]


def property_scalar_collection_setter_arguments(source):
    function = "kotlin_debug_scalar_collection_setter_arguments"

    def marked(label):
        return next(line for line, text in enumerate(source, 1)
                    if text.rstrip().endswith("// collection setter " + label))

    too_large = '"<collection exceeds debug limit>"'
    unavailable = '"<collection unavailable>"'
    inputs = [
        ("list", "live", "[7, null]", "Array"),
        ("map", "live", '{"first": "初", "optional": null}', "Dictionary"),
        ("list", "empty", "[]", "Array"),
        ("list", "nil", "null", "Nil"),
        ("list", "many", too_large, "String"),
        ("list", "custom", unavailable, "String"),
        ("map", "empty", "{}", "Dictionary"),
        ("map", "long", too_large, "String"),
        ("map", "custom", unavailable, "String"),
    ]
    frames = [(marked(f"{kind} {point}"), marked(f"call {kind} {label}"),
               f"set scalar{kind.title()}Fixture", kind + "Input", literal, variant)
              for kind, label, literal, variant in inputs for point in ("before", "after")]
    nested = (marked("nested"), marked("call nested"), "set nestedListFixture")
    values = {}
    for _, _, _, name, literal, _ in frames:
        values.setdefault(name, []).append(literal)
    return {
        "anchors": sorted({nested[0], *(line for line, *_ in frames)}),
        "calls": [[function]],
        "record_full_stack": True,
        "unique_locals": [*values, "nestedInput"],
        "expected_full_stacks": [
            *([6, STORE, line, setter, STORE, invoked, function] for line, invoked, setter, *_ in frames),
            [6, STORE, nested[0], nested[2], STORE, nested[1], function],
        ],
        "present_locals": {**{line: [name] for line, _, _, name, _, _ in frames}, nested[0]: ["nestedInput"]},
        "variant_values": {**values, "nestedInput": ["[[5]]"]},
        "expected_variants": [
            *([line, name, variant] for line, _, _, name, _, variant in frames),
            [nested[0], "nestedInput", "Array"],
        ],
        "results": ["19:0"],
    }, [
        *[([STORE, line, setter], {}) for line, _, setter, *_ in frames],
        ([STORE, nested[0], nested[2]], {}),
    ]


def property_mixed_nested_setter_arguments(source):
    function = "kotlin_debug_mixed_setter_snapshots"

    def marked(label):
        return next(line for line, text in enumerate(source, 1)
                    if text.rstrip().endswith("// mixed debug " + label))

    opening, closing, typed = [marked(label) for label in ("setter open", "setter close", "typed setter")]
    denied = '"<collection unavailable>"'
    limit = '"<collection exceeds debug limit>"'
    cases = (
        ("live", '[{"n": 7, "flags": [true, null]}]', "Array"),
        ("null", "null", "Nil"),
        ("empty", "[]", "Array"),
        ("custom", denied, "String"),
        ("cycle", limit, "String"),
        ("budget", limit, "String"),
        ("text", limit, "String"),
        ("unknown", denied, "String"),
    )
    frames = [(line, "set mixedSnapshotFixture", marked(f"{label} call"), "records", literal, kind)
              for label, literal, kind in cases for line in (opening, closing)]
    frames.insert(2, (typed, "set typedSnapshotFixture", marked("typed call"), "grouped", '{"cells": [5, null]}', "Dictionary"))
    values = {}
    for _, _, _, name, literal, _ in frames:
        values.setdefault(name, []).append(literal)
    return {
        "anchors": [opening, closing, typed],
        "calls": [[function]],
        "record_full_stack": True,
        "unique_locals": list(values),
        "expected_full_stacks": [
            *([6, STORE, line, accessor, STORE, invoke, function] for line, accessor, invoke, _, _, _ in frames),
        ],
        "present_locals": {opening: ["records"], closing: ["records"], typed: ["grouped"]},
        "variant_values": values,
        "expected_variants": [[line, name, kind] for line, _, _, name, _, kind in frames],
        "results": ["16:0"],
    }, [([STORE, line, accessor], {}) for line, accessor, _, _, _, _ in frames]


def property_packed_setter_arguments(source):
    function = "kotlin_debug_packed_setter_arguments"

    def marked(label):
        return next(line for line, text in enumerate(source, 1) if text.rstrip().endswith("// packed setter " + label))

    cases = [
        ('byte', 'byte', 'Byte', 'PackedByteArray(1, 255)', 'PackedByteArray'),
        ('int32', 'int32', 'Int32', 'PackedInt32Array(-2147483647, 2147483647)', 'PackedInt32Array'),
        ('int64', 'int64', 'Int64', 'PackedInt64Array(-4294967297, 4294967297)', 'PackedInt64Array'),
        ('float32', 'float32', 'Float32', 'PackedFloat32Array(1.25, -2.5)', 'PackedFloat32Array'),
        ('float64', 'float64', 'Float64', 'PackedFloat64Array(1.25, -2.5)', 'PackedFloat64Array'),
        ('string', 'string', 'String', 'PackedStringArray("编辑", "quote")', 'PackedStringArray'),
        ('vector2', 'vector2', 'Vector2', 'PackedVector2Array(1, 2, 3, 4)', 'PackedVector2Array'),
        ('vector3', 'vector3', 'Vector3', 'PackedVector3Array(1, 2, 3, 4, 5, 6)', 'PackedVector3Array'),
        ('vector4', 'vector4', 'Vector4', 'PackedVector4Array(1, 2, 3, 4, 5, 6, 7, 8)', 'PackedVector4Array'),
        ('color', 'color', 'Color', 'PackedColorArray(0.25, 0.5, 0.75, 1, 1, 0.75, 0.5, 0.25)', 'PackedColorArray'),
        ("text bound", "string", "String", '"<packed array exceeds debug limit>"', "String"),
        ("size bound", "int64", "Int64", '"<packed array exceeds debug limit>"', "String"),
        ("empty", "int64", "Int64", "PackedInt64Array()", "PackedInt64Array"),
        ("nil", "int64", "Int64", "null", "Nil"),
    ]
    caller = marked("caller")
    frames = [(marked(label), marked("call " + call), "set packed" + typename + "Fixture",
               label + "Input", literal, variant)
              for call, label, typename, literal, variant in cases]
    values = {}
    for _, _, _, name, literal, _ in frames:
        values.setdefault(name, []).append(literal)
    return {
        "anchors": sorted({caller, *(line for line, *_ in frames)}),
        "calls": [[function]],
        "record_full_stack": True,
        "unique_locals": sorted(values),
        "expected_full_stacks": [
            *([6, STORE, line, setter, STORE, invoked, function] for line, invoked, setter, *_ in frames),
            [3, STORE, caller, function],
        ],
        "present_locals": {line: [name] for line, _, _, name, _, _ in frames},
        "variant_values": values,
        "expected_variants": [[line, name, variant] for line, _, _, name, _, variant in frames],
        "results": [86],
        "integer_results": True,
    }, [
        *[([STORE, line, setter], {}) for line, _, setter, *_ in frames],
        ([STORE, caller, function], {}),
    ]


def property_callable_setter_arguments(source):
    function = "kotlin_debug_callable_setter_arguments"
    setter = "set callableSetterFixture"

    def marked(label):
        return next(line for line, text in enumerate(source, 1) if text.rstrip().endswith("// callable setter " + label))

    before, after, caller = [marked(label) for label in ("before", "after", "caller")]
    cases = [
        ("nil", "null", "Nil"),
        ("borrowed", '"Callable(borrowed)"', "String"),
        ("retained", '"Callable(retained)"', "String"),
        ("stale", '"Callable(retained, unavailable)"', "String"),
        ("handout", '"Callable(handout)"', "String"),
    ]
    frames = [(line, marked("call " + label), literal, variant)
              for label, literal, variant in cases for line in (before, after)]
    return {
        "anchors": [before, after, caller],
        "calls": [[function]],
        "engine_callbacks": {function: "kotlin_debug_callable_probe_target"},
        "record_full_stack": True,
        "unique_locals": ["callableInput"],
        "expected_full_stacks": [
            *([6, STORE, line, setter, STORE, invoke, function] for line, invoke, _, _ in frames),
            [3, STORE, caller, function],
        ],
        "present_locals": {before: ["callableInput"], after: ["callableInput"], caller: ["callableInput"]},
        "variant_values": {"callableInput": [literal for _, _, literal, _ in frames]},
        "expected_variants": [[line, "callableInput", variant] for line, _, _, variant in frames],
        "results": [":false:false:true:true:true:false:false:false:true:false:89:0"],
    }, [
        *[([STORE, line, setter], {}) for line, _, _, _ in frames],
        ([STORE, caller, function], {}),
    ]


def property_signal_setter_arguments(source):
    function = "kotlin_debug_signal_setter_arguments"
    setter = "set signalSetterFixture"

    def marked(label):
        return next(line for line, text in enumerate(source, 1) if text.rstrip().endswith("// signal setter " + label))

    before, after, nil_call, owner_call, caller = [marked(label) for label in
                                                ("before", "after", "call nil", "call owner", "caller")]
    frames = [(before, nil_call, "Nil"), (after, nil_call, "Nil"),
              (before, owner_call, "Signal"), (after, owner_call, "Signal")]
    return {
        "anchors": [before, after, caller],
        "calls": [[function]],
        "record_full_stack": True,
        "unique_locals": ["signalInput"],
        "expected_full_stacks": [
            *([6, STORE, line, setter, STORE, invoke, function] for line, invoke, _ in frames),
            [3, STORE, caller, function],
        ],
        "present_locals": {before: ["signalInput"], after: ["signalInput"], caller: ["signalInput", "released"]},
        "absent_locals": {before: ["released"], after: ["released"]},
        "variant_values": {"signalInput": ["null", "null", "<live-signal>", "<empty-signal>"]},
        "expected_variants": [[line, "signalInput", variant] for line, _, variant in frames],
        "verify_signal_lifetime": True,
        "results": [":before=false:after=false:before=true:after=false:true:97"],
    }, [
        *[([STORE, line, setter], {"released": None}) for line, _, _ in frames],
        ([STORE, caller, function], {"released": True}),
    ]


def property_resource_setter_arguments(source):
    function = "kotlin_debug_resource_setter_arguments"

    def marked(label):
        return next(line for line, text in enumerate(source, 1) if text.rstrip().endswith("// ref setter " + label))

    caller, before, after, retained, resumed = [
        marked(label) for label in ("caller", "sole before", "sole after", "retained before", "retained after")
    ]
    fixtures = [
        (before, "set soleReferenceSetter", marked("call nil"), "refInput", "Nil"),
        (after, "set soleReferenceSetter", marked("call nil"), "refInput", "Nil"),
        (before, "set soleReferenceSetter", marked("call sole"), "refInput", "EncodedObjectAsID"),
        (after, "set soleReferenceSetter", marked("call sole"), "refInput", "Nil"),
        (retained, "set retainedResourceSetter", marked("call retained"), "resourceInput", "EncodedObjectAsID"),
        (resumed, "set retainedResourceSetter", marked("call retained"), "resourceInput", "EncodedObjectAsID"),
    ]
    return {
        "anchors": [before, after, retained, resumed, caller],
        "calls": [[function]],
        "record_full_stack": True,
        "unique_locals": ["refInput", "resourceInput"],
        "expected_full_stacks": [
            *([6, STORE, line, setter, STORE, invoked, function] for line, setter, invoked, _, _ in fixtures),
            [3, STORE, caller, function],
        ],
        "present_locals": {
            **{line: [argument] for line, _, _, argument, _ in fixtures},
            caller: ["refInput", "ownerWasReleased", "released"],
        },
        "absent_locals": {
            **{line: ["ownerWasReleased", "released", "refInput" if argument == "resourceInput" else "resourceInput"]
               for line, _, _, argument, _ in fixtures},
            caller: ["resourceInput"],
        },
        "variant_values": {
            "refInput": ["null", "null", "<borrowed-object>", "null"],
            "resourceInput": ["<borrowed-object>", "<borrowed-object>"],
        },
        "expected_variants": [[line, argument, variant] for line, _, _, argument, variant in fixtures],
        "verify_borrowed_resource": True,
        "results": ["true:survived-the-original-owner:true:true:83"],
    }, [
        *[([STORE, line, setter], {"ownerWasReleased": None, "released": None})
          for line, setter, _, _, _ in fixtures],
        ([STORE, caller, function], {"ownerWasReleased": True, "released": True}),
    ]


def property_top_level_extension_accessors(source):
    function = "kotlin_debug_top_level_extension_accessors"

    def marked(label):
        return next(line for line, text in enumerate(source, 1)
                    if text.rstrip().endswith("// top-level extension " + label))

    setter, getter, nullable_getter, nullable_setter, caller_final = [
        marked(label) for label in ("setter", "getter", "nullable getter", "nullable setter", "caller")
    ]
    assert source[caller_final - 2].lstrip().startswith('return "$result:')
    caller = caller_final - 1
    accessors = [
        (setter, "set topLevelExtensionFixture", marked("call setter")),
        (getter, "get topLevelExtensionFixture", marked("call getter")),
        (nullable_getter, "get nullableTopLevelExtensionFixture", marked("call nullable getter")),
        (nullable_setter, "set nullableTopLevelExtensionFixture", marked("call nullable setter")),
    ]
    locals_on_stop = {
        setter: ["newValue"],
        nullable_setter: ["nullableValue"],
        caller: ["callerLocal"],
        caller_final: ["callerLocal"],
    }
    observed = ["newValue", "nullableValue", "callerLocal"]
    anchors = [setter, getter, nullable_getter, nullable_setter, caller, caller_final, marked("forbidden scalar")]
    return {
        "anchors": sorted(anchors),
        "calls": [[function]],
        "record_full_stack": True,
        "unique_locals": observed,
        "expected_full_stacks": [
            *([6, STORE, line, accessor, STORE, invoked, function]
              for line, accessor, invoked in accessors),
            [3, STORE, caller, function],
            [3, STORE, caller_final, function],
        ],
        "present_locals": locals_on_stop,
        "absent_locals": {line: [name for name in observed if name not in locals_on_stop.get(line, [])]
                          for line in (setter, getter, nullable_getter, nullable_setter, caller, caller_final)},
        "variant_values": {"newValue": ["7"], "nullableValue": ["8"]},
        "expected_variants": [[setter, "newValue", "int"], [nullable_setter, "nullableValue", "int"]],
        "results": ["70:20:70:80:20:60:19:3:12:71"],
    }, [
        *[([STORE, line, accessor], {"callerLocal": None}) for line, accessor, _ in accessors],
        ([STORE, caller, function], {"callerLocal": 71}),
        ([STORE, caller_final, function], {"callerLocal": 71}),
    ]


def property_inline_top_level_extension_accessors(source):
    function = "kotlin_debug_inline_top_level_extension_accessors"

    def marked(label):
        return next(line for line, text in enumerate(source, 1)
                    if text.rstrip().endswith("// inline top-level " + label))

    setter, getter, forbidden, caller = [marked(label) for label in ("setter", "getter", "forbidden object", "caller")]
    names = ("value", "scaled", "callerLocal")
    return {
        "anchors": [setter, getter, forbidden, caller],
        "calls": [[function]],
        "record_full_stack": True,
        "expected_full_stacks": [
            [6, STORE, setter, "set inlineTopLevelFixture", STORE, marked("call setter"), function],
            [6, STORE, getter, "get inlineTopLevelFixture", STORE, marked("call getter"), function],
            [3, STORE, caller, function],
        ],
        "unique_locals": names,
        "present_locals": {setter: ["value", "scaled"], caller: ["callerLocal"]},
        "absent_locals": {setter: ["callerLocal"], getter: list(names), caller: ["value", "scaled"]},
        "variant_values": {"value": ["7"], "scaled": ["14"]},
        "expected_variants": [[setter, "value", "int"], [setter, "scaled", "int"]],
        "results": ["140:40:19:16:true:73"],
    }, [
        ([STORE, setter, "set inlineTopLevelFixture"], {"value": 7, "scaled": 14, "callerLocal": None}),
        ([STORE, getter, "get inlineTopLevelFixture"], {"value": None, "scaled": None, "callerLocal": None}),
        ([STORE, caller, function], {"value": None, "scaled": None, "callerLocal": 73}),
    ]


def property_member_extension_accessors(source):
    function = "kotlin_debug_member_extension_accessors"

    def marked(label):
        return next(line for line, text in enumerate(source, 1) if text.rstrip().endswith("// member extension " + label))

    setter, getter, nullable, object_receiver, caller = [
        marked(label) for label in ("setter", "getter", "nullable", "forbidden object", "caller")
    ]
    frames = [
        (setter, "set memberExtensionFixture", marked("set invoke"), {"newValue": 7}),
        (getter, "get memberExtensionFixture", marked("get invoke"), {}),
        (nullable, "get memberExtensionNullable", marked("null invoke"), {}),
        (nullable, "get memberExtensionNullable", marked("text invoke"), {}),
    ]
    caller_values = {"callerLocal": 81, "foreignResult": 57, "result": 60,
                     "nullResult": 11, "textResult": 4, "objectResult": 10}
    names = {"newValue", *caller_values}
    return {
        "anchors": [setter, getter, nullable, object_receiver, caller],
        "calls": [[function]],
        "record_full_stack": True,
        "unique_locals": sorted(names),
        "expected_full_stacks": [
            *([6, STORE, line, accessor, STORE, invoked, function] for line, accessor, invoked, _ in frames),
            [3, STORE, caller, function],
        ],
        "present_locals": {setter: ["newValue"], caller: sorted(caller_values)},
        "absent_locals": {
            **{line: sorted(names - values.keys()) for line, _, _, values in frames},
            caller: ["newValue"],
        },
        "results": ["60:11:4:57:10:81"],
    }, [
        *[([STORE, line, accessor], {name: values.get(name) for name in sorted(names)})
          for line, accessor, _, values in frames],
        ([STORE, caller, function], {"newValue": None, **caller_values}),
    ]


def property_value_member_extensions(source):
    function = "kotlin_debug_value_member_extensions"

    def marked(label):
        return next(line for line, text in enumerate(source, 1) if text.rstrip().endswith("// value extension " + label))

    setter, getter, step, nullable, caller = [
        marked(label) for label in ("setter", "getter", "getter step", "nullable", "caller")
    ]
    frames = [
        (setter, "set vectorExtensionOffset", marked("set invoke"), {"entered": 8}),
        (getter, "get vectorExtensionOffset", marked("get invoke"), {}),
        (step, "get vectorExtensionOffset", marked("get invoke"), {"xPart": 30}),
        (nullable, "get colorExtensionAlpha", marked("null invoke"), {}),
        (nullable, "get colorExtensionAlpha", marked("tint invoke"), {}),
    ]
    caller_values = {"result": 415, "foreignResult": 411, "absent": -1, "present": 50}
    names = {"entered", "xPart", "this", *caller_values}
    expected = [
        *[([STORE, line, accessor], {name: values.get(name) for name in sorted(names - {"this"})})
          for line, accessor, _, values in frames],
        ([STORE, caller, function], {"entered": None, "xPart": None, **caller_values}),
    ]
    return {
        "anchors": [setter, getter, nullable, caller],
        "step_after": [getter],
        "calls": [[function]],
        "record_full_stack": True,
        "unique_locals": sorted(names),
        "expected_full_stacks": [
            *([6, STORE, line, accessor, STORE, invoked, function] for line, accessor, invoked, _ in frames),
            [3, STORE, caller, function],
        ],
        "present_locals": {**{line: ["this", *values] for line, _, _, values in frames},
                           caller: sorted(caller_values)},
        "absent_locals": {**{line: sorted(names - values.keys() - {"this"}) for line, _, _, values in frames},
                          caller: ["this", "entered", "xPart"]},
        "variant_frame_prefix": "",
        "variant_values": {"this": ["Vector2i(3, 7)", "Vector2i(3, 7)", "Vector2i(3, 7)", "null", "Color(0.25, 0.5, 0.75, 0.5)"]},
        "expected_variants": [[line, "this", kind] for line, kind in
                              ((setter, "Vector2i"), (getter, "Vector2i"), (step, "Vector2i"),
                               (nullable, "Nil"), (nullable, "Color"))],
        "results": ["415:411:-1:50:378"],
    }, expected


def property_backing_field_writes(source):
    function = "kotlin_debug_backing_field_writes"
    setter = "set backingWriteFixture"

    def marked(label):
        return next(line for line, text in enumerate(source, 1) if text.rstrip().endswith("// backing write " + label))

    simple, owner, conditional, tried, invoked, caller = [
        marked(label) for label in ("simple", "conditional owner", "conditional", "try", "invoke", "caller")
    ]
    setter_lines = (simple, owner, conditional, tried)
    stacks = [[6, STORE, line, setter, STORE, invoked, function] for line in setter_lines]
    stacks.append([3, STORE, caller, function])
    expected = []
    for replaced, caught, branch_field, branch, final_field, trace in (
            (3, False, 10, "AB", 11, "ABDFE"), (-3, True, -2, "AC", -2, "ACF")):
        already_written = [("", 2), ("A", 2 + replaced), ("A", 2 + replaced), (branch, branch_field)]
        expected.extend(([STORE, line, setter],
                         {"prior": 2, "replaced": replaced, "foreignValue": None, "caught": None,
                          "backingWriteTrace": prefix, "backingWriteFixture": stored})
                        for line, (prefix, stored) in zip(setter_lines, already_written, strict=True))
        expected.append(([STORE, caller, function],
                         {"prior": None, "replaced": None, "foreignValue": 7, "caught": caught,
                          "backingWriteTrace": trace, "backingWriteFixture": final_field}))
    return {
        "anchors": [simple, owner, tried, caller],
        "step_after": [owner],
        "calls": [[function, False], [function, True]],
        "record_full_stack": True,
        "unique_locals": ["prior", "replaced", "foreignValue", "caught"],
        "expected_full_stacks": stacks * 2,
        "present_locals": {**{line: ["prior", "replaced"] for line in setter_lines},
                           caller: ["foreignValue", "caught"]},
        "absent_locals": {**{line: ["foreignValue", "caught"] for line in setter_lines},
                          caller: ["prior", "replaced"]},
        "results": ["ABDFE:11:7:false", "ACF:-2:7:true"],
    }, expected


def property_backing_field_compounds(source):
    function = "kotlin_debug_backing_field_compounds"

    def marked(label):
        return next(line for line, text in enumerate(source, 1) if text.rstrip().endswith("// compound backing " + label))

    setter, inplace = "set compoundWriteValue", "set compoundWriteCounter"
    plus, minus, times, owner, divide, remainder, custom, invoked, invoke_inplace, caller = [
        marked(label) for label in ("plus", "minus", "times", "divide owner", "divide", "remainder",
                                    "in place", "invoke", "invoke in place", "caller")
    ]
    expected, stacks = [], []
    for amount, caught, first in ((5, False, "A"), (-5, True, "a")):
        prefix = first + "BFC"
        numeric = [(plus, "", 2), (minus, first, 7), (times, first + "BF", 5),
                   (owner, prefix, 15), (divide, prefix, 15)]
        if not caught:
            numeric.append((remainder, prefix + "D", 7))
        completed = prefix if caught else prefix + "DE"
        result = 15 if caught else 2
        for line, signature, call_line, trace, field in [
                *((line, setter, invoked, trace, field) for line, trace, field in numeric),
                (custom, inplace, invoke_inplace, completed, result),
                (caller, function, None, completed + "UA", result)]:
            stacks.append([3, STORE, line, function] if call_line is None else
                          [6, STORE, line, signature, STORE, call_line, function])
            expected.append(([STORE, line, signature],
                             {"replaced": amount if signature == setter else None,
                              "foreignValue": 1 if call_line is None else None,
                              "caught": caught if call_line is None else None,
                              "compoundWriteTrace": trace, "compoundWriteValue": field}))
    numeric = (plus, minus, times, owner, divide, remainder)
    return {
        "anchors": [plus, minus, times, owner, remainder, custom, caller],
        "step_after": [owner],
        "calls": [[function, False], [function, True]],
        "record_full_stack": True,
        "unique_locals": ["replaced", "foreignValue", "caught"],
        "expected_full_stacks": stacks,
        "present_locals": {**{line: ["replaced"] for line in numeric}, caller: ["foreignValue", "caught"]},
        "absent_locals": {**{line: ["foreignValue", "caught"] for line in numeric},
                          custom: ["replaced", "foreignValue", "caught"], caller: ["replaced"]},
        "results": ["ABFCDEUA:2:1:24:false", "aBFCUA:15:1:24:true"],
    }, expected


def property_backing_field_updates(source):
    function = "kotlin_debug_backing_field_updates"
    setter = "set updateWriteValue"

    def marked(label):
        return next(line for line, text in enumerate(source, 1) if text.rstrip().endswith("// backing update " + label))

    owner, plus, minus, result, invoked, caller = [
        marked(label) for label in ("prefix increment owner", "prefix increment", "prefix decrement",
                                    "result", "invoke", "caller")
    ]
    values = dict.fromkeys(("grown", "prior", "reduced", "old", "replaced", "foreignValue"))
    values["updateWriteValue"] = 10
    before = dict(values, replaced=10)
    rows = [(owner, before), (plus, before),
            (minus, dict(before, grown=11, prior=11)),
            (result, dict(before, grown=11, prior=11, reduced=9, old=9))]
    expected = [([STORE, line, setter], snapshot) for line, snapshot in rows]
    expected.append(([STORE, caller, function], dict(values, foreignValue=20)))
    return {
        "anchors": [owner, minus, result, caller],
        "step_after": [owner],
        "calls": [[function]],
        "record_full_stack": True,
        "unique_locals": ["grown", "prior", "foreignValue"],
        "expected_full_stacks": [[6, STORE, line, setter, STORE, invoked, function] for line, _ in rows]
        + [[3, STORE, caller, function]],
        "present_locals": {minus: ["grown", "prior"], result: ["grown", "prior"], caller: ["foreignValue"]},
        "absent_locals": {owner: ["grown", "prior", "foreignValue"],
                          plus: ["grown", "prior", "foreignValue"], minus: ["foreignValue"],
                          caller: ["grown", "prior"]},
        "results": ["11:11:9:9:10:20"],
    }, expected


def property_declared_inline_math_accessors(source):
    function = "kotlin_debug_inline_math_accessors"

    def marked(label):
        return next(line for line, text in enumerate(source, 1) if text.rstrip().endswith("// inline math " + label))

    setter, getter, step, tint, caller = [
        marked(label) for label in ("setter", "getter", "step", "tint", "caller")
    ]
    frame_targets = [
        (setter, "set inlineCameraOffset", marked("write")),
        (getter, "get inlineCameraOffset", marked("read")),
        (step, "get inlineCameraOffset", marked("read")),
        (tint, "get inlineMaterialTint", marked("read tint")),
    ]
    stacks = [[6, STORE, line, accessor, STORE, invoked, function]
              for line, accessor, invoked in frame_targets]
    stacks.append([3, STORE, caller, function])
    values = [{"previous": 1}, {}, {"xPosition": 5}, {}, {"caught": False}]
    alternate_values = [{"previous": 1}, {}, {"xPosition": 2}, {}, {"caught": True}]
    names = ["offset", "previous", "xPosition", "caught"]
    expected = [
        (stack[1:4], {name: row.get(name) for name in names if name != "offset"})
        for stack, row in zip(stacks * 2, [*values, *alternate_values], strict=True)
    ]
    return {
        "anchors": [setter, getter, tint, caller],
        "step_after": [getter],
        "calls": [[function, False], [function, True]],
        "record_full_stack": True,
        "unique_locals": names,
        "expected_full_stacks": stacks * 2,
        "present_locals": {setter: ["previous", "offset"], step: ["xPosition"], caller: ["caught", "point", "tint"]},
        "absent_locals": {setter: ["xPosition", "caught"], getter: names, step: ["offset", "previous", "caught"],
                          tint: names, caller: ["offset", "previous", "xPosition"]},
        "variant_values": {"offset": ["Vector2i(3, 7)"] * 2},
        "expected_variants": [[setter, "offset", "Vector2i"]] * 2,
        "results": ["5:9:12:22:0.5:false", "2:2:12:22:-1.0:true"],
    }, expected


def property_declared_inline_getter(source):
    function = "kotlin_debug_declared_inline_getter"
    getter = "get declaredInlineGetterFixture"

    def marked(label):
        return next(line for line, text in enumerate(source, 1)
                    if text.rstrip().endswith("// declared inline getter " + label))

    operand, invoked, caller = [marked(label) for label in ("operand", "invoke", "caller")]
    frames = ([6, STORE, operand, getter, STORE, invoked, function],
              [3, STORE, caller, function])
    names = {"result", "foreignResult", "callerLocal"}
    caller_locals = {"result": 23, "foreignResult": 19, "callerLocal": 81}
    expected = [
        ([STORE, operand, getter], dict.fromkeys(sorted(names))),
        ([STORE, caller, function], caller_locals),
        ([STORE, operand, getter], dict.fromkeys(sorted(names))),
        ([STORE, caller, function], {**caller_locals, "result": -1}),
    ]
    return {
        "anchors": [operand, caller],
        "calls": [[function, False], [function, True]],
        "record_full_stack": True,
        "expected_full_stacks": [*frames, *frames],
        "unique_locals": sorted(names),
        "present_locals": {caller: sorted(names)},
        "absent_locals": {operand: sorted(names)},
        "results": ["23:19:81", "-1:19:81"],
    }, expected


def property_declared_inline_setter(source):
    function = "kotlin_debug_declared_inline_setter"
    setter = "set declaredInlineSetterFixture"
    node_setter = "set unsupportedInlineSetterFixture"

    def marked(label):
        return next(line for line, text in enumerate(source, 1)
                    if text.rstrip().endswith("// declared inline setter " + label))

    operand, invoked, caller, node_operand = [
        marked(label) for label in ("operand", "invoke", "caller", "forbidden object")
    ]
    node_invoked = next(line for line, text in enumerate(source, 1)
                        if text.strip() == "unsupportedInlineSetterFixture = objectReceiver")
    frames = ([6, STORE, operand, setter, STORE, invoked, function],
              [6, STORE, node_operand, node_setter, STORE, node_invoked, function],
              [3, STORE, caller, function])
    caller_only = {"foreignResult", "caught", "objectControl", "objectReceiver"}
    caller_locals = {"foreignResult": 19, "caught": False, "objectControl": True,
                     "objectReceiver": None, "assigned": 81}
    setter_locals = {**dict.fromkeys(sorted(caller_only)), "assigned": 31}
    node_setter_locals = dict.fromkeys(caller_locals)
    expected = []
    for throwing in (False, True):
        expected.extend([
            ([STORE, operand, setter], setter_locals),
            ([STORE, node_operand, node_setter], node_setter_locals),
            ([STORE, caller, function], {**caller_locals, "caught": throwing}),
        ])
    return {
        "anchors": [operand, caller, node_operand],
        "calls": [[function, False], [function, True]],
        "record_full_stack": True,
        "expected_full_stacks": [*frames, *frames],
        "unique_locals": sorted({*caller_locals, "node"}),
        "present_locals": {caller: sorted(caller_locals), operand: ["assigned"], node_operand: ["node"]},
        "absent_locals": {
            operand: sorted(caller_only | {"node"}),
            node_operand: sorted(caller_locals),
            caller: ["node"],
        },
        "variant_values": {"node": ["<borrowed-object>", "<borrowed-object>"]},
        "expected_variants": [[node_operand, "node", "EncodedObjectAsID"]] * 2,
        "results": ["31:19:false:true:81", "7:19:true:true:81"],
    }, expected


def property_declared_inline_block(source):
    function = "kotlin_debug_declared_inline_block"

    def marked(label):
        return next(line for line, text in enumerate(source, 1)
                    if text.rstrip().endswith("// declared inline block " + label))

    setter, getter, assign, read, caller = [
        marked(label) for label in ("setter", "getter", "assign", "read", "caller")
    ]
    frames = [
        [6, STORE, setter, "set declaredInlineBlockFixture", STORE, assign, function],
        [6, STORE, getter, "get declaredInlineBlockFixture", STORE, read, function],
        [3, STORE, caller, function],
    ]
    names = {"assigned", "setterLocal", "getterLocal", "result", "foreignResult"}
    expected = []
    for throwing in (False, True):
        for frame, values in zip(frames, (
            {"assigned": 31, "setterLocal": 33},
            {"getterLocal": 6 if throwing else 34},
            {"assigned": 81, "result": -1 if throwing else 34, "foreignResult": 20},
        )):
            expected.append((frame[1:4], {name: values.get(name) for name in sorted(names)}))
    return {
        "anchors": [setter, getter, caller],
        "calls": [[function, False], [function, True]],
        "record_full_stack": True,
        "expected_full_stacks": [*frames, *frames],
        "unique_locals": sorted(names),
        "present_locals": {
            setter: ["assigned", "setterLocal"], getter: ["getterLocal"],
            caller: ["assigned", "foreignResult", "result"],
        },
        "absent_locals": {
            setter: ["getterLocal", "foreignResult", "result"],
            getter: ["assigned", "setterLocal", "foreignResult", "result"],
            caller: ["setterLocal", "getterLocal"],
        },
        "results": ["34:20:33:81", "-1:20:5:81"],
    }, expected


def property_inline_member_extension_accessors(source):
    function = "kotlin_debug_inline_member_extension_accessors"

    def marked(label):
        return next(line for line, text in enumerate(source, 1)
                    if text.rstrip().endswith("// inline member extension " + label))

    setter, getter, nullable, object_receiver, caller = [
        marked(label) for label in ("setter", "getter", "nullable", "forbidden object", "caller")
    ]
    frames = [
        (setter, "set inlineMemberExtensionFixture", marked("set invoke"), {"assigned": 31, "shifted": 50}),
        (getter, "get inlineMemberExtensionFixture", marked("get invoke"), {}),
        (nullable, "get inlineMemberExtensionNullable", marked("null invoke"), {}),
        (nullable, "get inlineMemberExtensionNullable", marked("text invoke"), {}),
    ]
    caller_values = {"assigned": 93, "foreignResult": 70, "result": 84,
                     "nullResult": 13, "textResult": 6, "objectResult": 10}
    names = {"shifted", *caller_values}
    return {
        "anchors": [setter, getter, nullable, object_receiver, caller],
        "calls": [[function]],
        "record_full_stack": True,
        "unique_locals": sorted(names),
        "expected_full_stacks": [
            *([6, STORE, line, accessor, STORE, invoked, function] for line, accessor, invoked, _ in frames),
            [3, STORE, caller, function],
        ],
        "present_locals": {setter: ["assigned", "shifted"], caller: sorted(caller_values)},
        "absent_locals": {
            **{line: sorted(names - values.keys()) for line, _, _, values in frames},
            caller: ["shifted"],
        },
        "results": ["84:13:6:70:10:93"],
    }, [
        *[([STORE, line, accessor], {name: values.get(name) for name in sorted(names)})
          for line, accessor, _, values in frames],
        ([STORE, caller, function], {"shifted": None, **caller_values}),
    ]


def property_inline_value_member_extensions(source):
    function = "kotlin_debug_inline_value_member_extensions"

    def marked(label):
        return next(line for line, text in enumerate(source, 1)
                    if text.rstrip().endswith("// inline value extension " + label))

    setter, getter, nullable, caller = [marked(label) for label in ("setter", "getter", "nullable", "caller")]
    frames = [
        (setter, "set inlineVectorExtensionFixture", marked("set invoke"), {"delta": -1}),
        (getter, "get inlineVectorExtensionFixture", marked("get invoke"), {"base": 10}),
        (nullable, "get inlineColorExtensionFixture", marked("null invoke"), {}),
        (nullable, "get inlineColorExtensionFixture", marked("tint invoke"), {}),
    ]
    caller_values = {"assigned": 97, "absent": -1, "present": 50}
    scalars = {"delta", "base", *caller_values}
    names = {"entered", "this", *scalars}
    return {
        "anchors": [setter, getter, nullable, caller],
        "calls": [[function]],
        "record_full_stack": True,
        "unique_locals": sorted(names),
        "expected_full_stacks": [
            *([6, STORE, line, accessor, STORE, invoke, function] for line, accessor, invoke, _ in frames),
            [3, STORE, caller, function],
        ],
        "present_locals": {setter: ["this", "entered", "delta"], getter: ["this", "base"], nullable: ["this"],
                           caller: sorted(caller_values)},
        "absent_locals": {setter: sorted(scalars - {"delta"}), getter: sorted(names - {"this", "base"}),
                          nullable: sorted(names - {"this"}), caller: ["entered", "this", "delta", "base"]},
        "variant_frame_prefix": "",
        "variant_values": {"this": ["Vector2i(3, 7)", "Vector2i(3, 7)", "null", "Color(0.25, 0.5, 0.75, 0.5)"],
                           "entered": ["Vector2i(2, 9)"]},
        "expected_variants": [
            [setter, "this", "Vector2i"], [setter, "entered", "Vector2i"], [getter, "this", "Vector2i"],
            [nullable, "this", "Nil"], [nullable, "this", "Color"],
        ],
        "results": ["2:23:5:15:-1:50:97"],
    }, [
        *[([STORE, line, accessor], {name: values.get(name) for name in sorted(scalars)})
          for line, accessor, _, values in frames],
        ([STORE, caller, function], {"delta": None, "base": None, **caller_values}),
    ]


def property_object_member_extensions(source):
    function = "kotlin_debug_object_member_extensions"

    def marked(label):
        return next(line for line, text in enumerate(source, 1)
                    if text.rstrip().endswith("// object extension " + label))

    setter, released, getter, reference, caller = [marked(label) for label in
        ("setter", "released", "getter", "reference", "caller")]
    frames = [
        (setter, "set objectExtensionFixture", "set invoke", "EncodedObjectAsID", {"entered": 31, "live": True}),
        (released, "set objectExtensionFixture", "set invoke", "Nil", {"entered": 31, "live": True}),
        (getter, "get objectExtensionFixture", "get invoke", "EncodedObjectAsID", {}),
        (reference, "get inlineReferenceExtensionFixture", "live invoke", "EncodedObjectAsID", {}),
        (reference, "get inlineReferenceExtensionFixture", "dead invoke", "Nil", {}),
        (reference, "get inlineReferenceExtensionFixture", "nil invoke", "Nil", {}),
    ]
    return {
        "anchors": [setter, released, getter, reference, caller],
        "calls": [[function]],
        "record_full_stack": True,
        "unique_locals": ["this", "entered", "live"],
        "expected_full_stacks": [
            *([6, STORE, line, name, STORE, marked(invoke), function] for line, name, invoke, _, _ in frames),
            [3, STORE, caller, function],
        ],
        "present_locals": {setter: ["this", "entered", "live"], released: ["this", "entered", "live"],
                           getter: ["this"], reference: ["this"], caller: ["observed", "live", "dead", "absent"]},
        "absent_locals": {getter: ["entered", "live"], reference: ["entered", "live"], caller: ["this", "entered"]},
        "variant_frame_prefix": "",
        "variant_values": {"this": ["<borrowed-object>", "null", "<borrowed-object>", "<borrowed-object>", "null", "null"]},
        "expected_variants": [[line, "this", variant] for line, _, _, variant, _ in frames],
        "results": ["31:17:-1:-1:17"],
    }, [
        *[([STORE, line, name], {"entered": values.get("entered"), "live": values.get("live")})
          for line, name, _, _, values in frames],
        ([STORE, caller, function], {"entered": None, "live": 17}),
    ]


def property_visible_inline_accessors(source):
    function = "kotlin_debug_visible_inline_accessors"

    def marked(label):
        return next(line for line, text in enumerate(source, 1)
                    if text.rstrip().endswith("// visible inline " + label))

    setter, getter, vector_setter, vector_getter, caller = [marked(label) for label in
        ("public setter", "public getter", "internal setter", "internal getter", "caller")]
    frames = [
        (setter, "set visibleInlinePublic", "public set invoke", {"newValue": 21, "doubled": 42}),
        (getter, "get visibleInlinePublic", "public get invoke", {"published": 44}),
        (vector_setter, "set visibleInlineVector", "internal set invoke", {"delta": -1}),
        (vector_getter, "get visibleInlineVector", "internal get invoke", {"base": 10}),
        (getter, "get visibleInlinePublic", "throws invoke", {"published": -3}),
    ]
    accessors = {"newValue", "doubled", "published", "delta", "base"}
    caller_values = {"observed": 44, "foreignValue": 16, "caught": True}
    names = accessors | caller_values.keys()
    return {
        "anchors": [setter, getter, vector_setter, vector_getter, caller],
        "calls": [[function]],
        "record_full_stack": True,
        "unique_locals": sorted(names),
        "expected_full_stacks": [
            *([6, STORE, line, label, STORE, marked(invoke), function] for line, label, invoke, _ in frames),
            [3, STORE, caller, function],
        ],
        "present_locals": {**{line: sorted(values) for line, _, _, values in frames},
                           caller: sorted(caller_values)},
        "absent_locals": {**{line: sorted(names - values.keys()) for line, _, _, values in frames},
                          caller: sorted(accessors)},
        "variant_frame_prefix": "set visibleInlineVector",
        "variant_values": {"this": ["Vector2i(3, 7)"], "entered": ["Vector2i(2, 9)"]},
        "expected_variants": [[vector_setter, "this", "Vector2i"], [vector_setter, "entered", "Vector2i"]],
        "results": ["44:16:2:23:true:42"],
    }, [
        *[([STORE, line, label], {name: values.get(name) for name in sorted(names)})
          for line, label, _, values in frames],
        ([STORE, caller, function], {name: caller_values.get(name) for name in sorted(names)}),
    ]


def inline_structured_accessors(source):
    function = "kotlin_debug_inline_structured_accessors"

    def marked(label):
        return next(line for line, text in enumerate(source, 1)
                    if text.rstrip().endswith("// inline structured " + label))

    node_before, node_after, node_get, before, after, getter, caller = [
        marked(label) for label in ("node before", "node after", "node get", "collection before",
                                    "collection after", "collection get", "caller")
    ]
    node_call, node_read, call, read = [marked(label) for label in (
        "call node", "read node", "call collection", "read collection"
    )]
    variants = []
    frames = []
    expected = []
    values = {"nodeInput": [], "values": []}
    for concrete, live in ((True, "EncodedObjectAsID"), (False, "Nil")):
        for stop in (node_before, node_after):
            accessor = "set protectedInlineNode"
            frames.append([6, STORE, stop, accessor, STORE, node_call, function])
            kind = live if stop == node_before else "Nil"
            values["nodeInput"].append("<borrowed-object>" if kind != "Nil" else "null")
            variants.append([stop, "nodeInput", kind])
            expected.append(([STORE, stop, accessor], {"wasAlive": concrete, "count": None}))
        frames.append([6, STORE, node_get, "get protectedInlineNode", STORE, node_read, function])
        expected.append(([STORE, node_get, "get protectedInlineNode"], {"wasAlive": None, "count": None}))
        for stop in (before, after):
            accessor = "set publicInlineValues"
            frames.append([6, STORE, stop, accessor, STORE, call, function])
            values["values"].append('[{"count": 7, "flags": [true, null]}]' if concrete else "null")
            variants.append([stop, "values", "Array" if concrete else "Nil"])
            expected.append(([STORE, stop, accessor], {"wasAlive": None, "count": int(concrete)}))
        frames.append([6, STORE, getter, "get publicInlineValues", STORE, read, function])
        expected.append(([STORE, getter, "get publicInlineValues"], {"wasAlive": None, "count": None}))
        frames.append([3, STORE, caller, function])
        expected.append(([STORE, caller, function], {"wasAlive": None, "count": None}))
    return {
        "anchors": [node_before, node_after, node_get, before, after, getter, caller],
        "calls": [[function, True], [function, False]],
        "record_full_stack": True,
        "unique_locals": ["nodeInput", "values", "wasAlive", "count"],
        "expected_full_stacks": frames,
        "variant_frame_prefix": "set ",
        "variant_values": values,
        "expected_variants": variants,
        "present_locals": {node_before: ["nodeInput"], node_after: ["nodeInput"],
                           before: ["values"], after: ["values"]},
        "absent_locals": {caller: ["nodeInput", "values", "wasAlive", "count"]},
        "results": ["true:true:0:5", "true:true:-1:4"],
    }, expected


def property_container_accessor_receivers(source):
    function = "kotlin_debug_container_accessor_receivers"

    def marked(label):
        return next(line for line, text in enumerate(source, 1)
                    if text.rstrip().endswith("// collection receiver " + label))

    getter, before, after, packed, caller = [marked(x) for x in ("get", "before", "after", "packed", "caller")]
    read, write, read_packed = [marked(x) for x in ("read", "write", "read packed")]
    cases = (
        ("live", 1, "Array", '[{"number": 3, "values": [5, null]}]'),
        ("null", -1, "Nil", "null"),
        ("custom", 1, "String", '"<collection unavailable>"'),
        ("budget", 1, "String", '"<collection exceeds debug limit>"'),
    )
    stacks, variants, expected = [], [], []
    values = {"this": [], "limit": []}
    for _, rows, kind, content in cases:
        for stop, accessor, invocation, locals_ in (
            (getter, "get inlineContainerReceiver", read, {"rows": rows, "before": None}),
            (before, "set inlineContainerReceiver", write, {"rows": None, "before": rows}),
            (after, "set inlineContainerReceiver", write, {"rows": None, "before": rows}),
            (packed, "get packedReceiverCount", read_packed, {"rows": None, "before": None}),
        ):
            stacks.append([6, STORE, stop, accessor, STORE, invocation, function])
            expected.append(([STORE, stop, accessor], locals_))
            values["this"].append(content if stop != packed else "PackedInt32Array(-27, 0, 19)")
            variants.append([stop, "this", kind if stop != packed else "PackedInt32Array"])
            if stop in (before, after):
                values["limit"].append("7")
                variants.append([stop, "limit", "int"])
        stacks.append([3, STORE, caller, function])
        expected.append(([STORE, caller, function], {"rows": [] if rows == 1 else None, "before": None}))
    return {
        "anchors": [getter, before, after, packed, caller],
        "calls": [[function, mode] for mode, *_ in cases],
        "record_full_stack": True,
        "expected_full_stacks": stacks,
        "unique_locals": ["this", "limit", "rows", "before"],
        "variant_frame_prefix": "",
        "variant_values": values,
        "expected_variants": variants,
        "present_locals": {getter: ["this", "rows"], before: ["this", "limit", "before"],
                           after: ["this", "limit", "before"], packed: ["this"]},
        "absent_locals": {caller: ["this", "limit", "before"]},
        "results": ["1:0:3:0", "-1:-1:3:0", "1:0:3:0", "1:0:3:0"],
    }, expected



def property_authored_collection_budget(source):
    function = "kotlin_debug_container_accessor_receivers"

    def marked(label):
        return next(line for line, text in enumerate(source, 1)
                    if text.rstrip().endswith("// collection receiver " + label))

    read, caller = [marked(label) for label in ("read", "caller")]
    cases = [
        ("live", [{"number": 3, "values": [5, None]}], [], "1:0:3:0"),
        ("null", None, None, "-1:-1:3:0"),
        ("custom", [{"values": "<collection unavailable>"}], [], "1:0:3:0"),
        ("budget", "<collection exceeds debug limit>", [], "1:0:3:0"),
    ]
    expected = [
        ([STORE, line, function], {"rows": value, "suspectReads": 0})
        for _, original, returned, _ in cases
        for line, value in ((read, original), (caller, returned))
    ]
    expression = "typeof(rows)"
    return {
        "anchors": [read, caller], "calls": [[function, mode] for mode, *_ in cases],
        "results": [result for *_, result in cases],
        "record_full_stack": True, "expected_full_stacks": [[3, *frame] for frame, _ in expected],
        "evaluation_queries": {read: expression, caller: expression},
        "expected_evaluations": [
            [frame[1], expression, 0 if value is None else 4 if isinstance(value, str) else 28]
            for frame, values in expected for value in (values["rows"],)
        ],
        "unique_locals": ["rows", "suspectReads"],
        "per_stop_locals": True,
    }, expected


def complex_lambda_headers(source):
    function = "kotlin_debug_complex_lambda_headers"

    def marked(label):
        return next(line for line, text in enumerate(source, 1)
                    if text.rstrip().endswith("// complex lambda header " + label))

    evaluate = marked("function argument")
    destructuring = marked("destructuring")
    caller = marked("caller")
    return {
        "anchors": [evaluate, destructuring, caller],
        "calls": [[function]],
        "unique_locals": ["total", "computed", "destructured"],
        "results": ["15:30"],
    }, [
        ([STORE, evaluate, function], {"total": 8, "computed": None, "destructured": None}),
        ([STORE, destructuring, function], {"total": 7, "computed": 15, "destructured": None}),
        ([STORE, destructuring, function], {"total": 8, "computed": 15, "destructured": None}),
        ([STORE, caller, function], {"total": None, "computed": 15, "destructured": 30}),
    ]


def detached_tuple_callback_frames(source):
    store = "kotlin_debug_store_tuple_callback"
    invoke = "kotlin_debug_invoke_tuple_callback"
    clear = "kotlin_debug_clear_tuple_callback"

    def marked(label):
        return next(line for line, value in enumerate(source, 1)
                    if value.rstrip().endswith("// tuple callback " + label))

    stop, call, caller = map(marked, ("stop", "call", "caller"))
    label = "lambda in " + store
    snapshots = (
        ("live", 9, "[3, \"live\"]", "Array", "[6, null, 0.25]", "9:live:null:0.25"),
        ("nil", 0, "[null, \"nil\"]", "Nil", "null", "0:nil:null:null"),
        ("throw", 9, "[3, \"throw\"]", "Array", "[6, null, 0.25]", "recovered"),
    )
    frames, expected, variants = [], [], []
    values = {"pair": [], "triple": []}
    for _, amount, pair, kind, triple, reply in snapshots:
        frames.extend(([6, STORE, stop, label, STORE, call, invoke], [3, STORE, caller, invoke]))
        expected.extend((([STORE, stop, label], {"amount": amount, "reply": None}),
                         ([STORE, caller, invoke], {"amount": None, "reply": reply})))
        variants.extend(([stop, "pair", "Array"], [stop, "triple", kind]))
        values["pair"].append(pair)
        values["triple"].append(triple)
    return {
        "anchors": [stop, caller], "calls": [[store], *[[invoke, mode] for mode, *_ in snapshots], [clear]],
        "record_full_stack": True, "expected_full_stacks": frames,
        "unique_locals": ["pair", "triple", "amount", "reply"],
        "variant_frame_prefix": "lambda in ", "variant_values": values, "expected_variants": variants,
        "present_locals": {stop: ["pair", "triple", "amount"], caller: ["reply"]},
        "absent_locals": {caller: ["pair", "triple", "amount"], stop: ["reply"]},
        "results": ["stored", *(reply for *_, reply in snapshots), "cleared"],
    }, expected


def detached_math_tuple_callback_frames(source):
    store = "kotlin_debug_store_math_tuple_callback"
    invoke = "kotlin_debug_invoke_math_tuple_callback"
    clear = "kotlin_debug_clear_math_tuple_callback"

    def marked(label):
        return next(line for line, value in enumerate(source, 1)
                    if value.rstrip().endswith("// math tuple callback " + label))

    stop, call, caller = map(marked, ("stop", "call", "caller"))
    label = "lambda in " + store
    sample = '[Vector2i(3, 5), [Vector2i(7, 11), "caption"], [4, Color(0.25, 0.5, 0.75, 0.5)]]'
    snapshots = (("live", 19, "Array", sample, "live:19"),
                 ("nil", 0, "Nil", "null", "nil:0"),
                 ("budget", 19, "String", '"<tuple exceeds debug limit>"', "budget:19"),
                 ("throw", 19, "Array", sample, "recovered"))
    frames, expected, variants = [], [], []
    for _, total, kind, _, reply in snapshots:
        frames.extend(([6, STORE, stop, label, STORE, call, invoke], [3, STORE, caller, invoke]))
        expected.extend((([STORE, stop, label], {"total": total, "reply": None}),
                         ([STORE, caller, invoke], {"total": None, "reply": reply})))
        variants.append([stop, "sample", kind])
    return {
        "anchors": [stop, caller], "calls": [[store], *[[invoke, mode] for mode, *_ in snapshots], [clear]],
        "record_full_stack": True, "expected_full_stacks": frames,
        "unique_locals": ["sample", "total", "mode", "reply"],
        "variant_frame_prefix": "lambda in ", "variant_values": {"sample": [v[3] for v in snapshots]},
        "expected_variants": variants,
        "present_locals": {stop: ["sample", "total", "mode"], caller: ["sample", "reply"]},
        "absent_locals": {caller: ["total"], stop: ["reply"]},
        "results": ["stored", *(reply for *_, reply in snapshots), "cleared"],
    }, expected


def detached_general_object_callback_frames(source):
    store = "kotlin_debug_store_general_object_callback"
    invoke = "kotlin_debug_invoke_general_object_callback"
    clear = "kotlin_debug_clear_general_object_callback"

    def marked(label):
        return next(line for line, value in enumerate(source, 1)
                    if value.rstrip().endswith("// general object callback " + label))

    before, after, call, caller = map(marked, ("before", "after", "call", "caller"))
    label = "lambda in " + store
    cases = (("plain", True, 1), ("nil", False, 0), ("unattached", False, 0), ("throw", True, -1))
    frames, expected, variants = [], [], []
    values = {"source": [], "alias": []}
    for _, alive, reply in cases:
        for stop in (before, after):
            frames.append([6, STORE, stop, label, STORE, call, invoke])
            expected.append(([STORE, stop, label], {"before": alive, "reply": None}))
            for name in values:
                live = stop == before and alive
                variants.append([stop, name, "EncodedObjectAsID" if live else "Nil"])
                values[name].append("<borrowed-object>" if live else "null")
        frames.append([3, STORE, caller, invoke])
        expected.append(([STORE, caller, invoke], {"before": None, "reply": reply}))
    return {
        "anchors": [before, after, caller], "calls": [[store], *[[invoke, mode] for mode, *_ in cases], [clear]],
        "record_full_stack": True, "expected_full_stacks": frames,
        "unique_locals": ["source", "alias", "before", "reply"],
        "variant_frame_prefix": "lambda in ", "variant_values": values, "expected_variants": variants,
        "verify_general_callback_objects": True,
        "present_locals": {before: ["source", "alias"], after: ["source", "alias"], caller: ["reply"]},
        "absent_locals": {caller: ["source", "alias", "before"]},
        "results": ["stored", *[f"{reply}:true" for _, _, reply in cases], "cleared"],
    }, expected


def detached_mixed_snapshot_callbacks(source):
    store = "kotlin_debug_store_mixed_snapshots"
    invoke = "kotlin_debug_invoke_mixed_snapshots"
    clear = "kotlin_debug_clear_mixed_snapshots"

    def marked(label):
        return next(i for i, value in enumerate(source, 1)
                    if value.rstrip().endswith("// mixed snapshot callback " + label))

    before, after, call, caller = map(marked, ("before", "after", "call", "caller"))
    display = "lambda in " + store
    live = '[[Vector2i(3, 5), Vector2i(7, 9)], {"tint": Color(0.25, 0.5, 0.75, 0.5), "optional": null}]'
    tags = '[[7, Vector2i(1, 2)], [9, null]]'
    cases = (
        ("live", 2, 4, "Array", live),
        ("nil", 0, 2, "Nil", "null"),
        ("custom", 2, 4, "String", '"<tuple unavailable>"'),
        ("budget", 40, 42, "String", '"<tuple exceeds debug limit>"'),
        ("throw", 2, -1, "Array", live),
    )
    stacks, expected, variants = [], [], []
    values = {"pack": [], "tags": []}
    for mode, count, reply, kind, literal in cases:
        for stop in (before, after):
            stacks.append([6, STORE, stop, display, STORE, call, invoke])
            expected.append(([STORE, stop, display], {"count": count, "reply": None}))
            values["pack"].append(literal)
            values["tags"].append(tags)
            variants.extend(([stop, "pack", kind], [stop, "tags", "Array"]))
        stacks.append([3, STORE, caller, invoke])
        expected.append(([STORE, caller, invoke], {"count": None, "reply": reply}))
    locals = ["pack", "tags", "count"]
    return {
        "anchors": [before, after, caller],
        "calls": [[store], *[[invoke, case[0]] for case in cases], [clear]],
        "record_full_stack": True, "expected_full_stacks": stacks,
        "unique_locals": [*locals, "reply"],
        "variant_frame_prefix": "lambda in ", "variant_values": values, "expected_variants": variants,
        "present_locals": {before: locals, after: locals, caller: ["reply"]},
        "absent_locals": {before: ["reply"], after: ["reply"], caller: ["count"]},
        "results": ["stored", "4:0:0", "2:-1:0", "4:0:0", "42:0:0", "-1:0:0", "cleared"],
    }, expected


def property_native_value_receivers(source):
    invoke = "kotlin_debug_native_value_accessors"

    def loc(name):
        return next(i for i, line in enumerate(source, 1)
                    if line.endswith("// native value accessor " + name))

    path, label, shape, read_path, read_name, live, invalid, caller = map(
        loc, ("path", "label", "shape", "read path", "read name", "set live", "set invalid", "caller"))
    label_for = {path: "get nativeDebugSocket", label: "get nativeDebugPath", shape: "set nativeDebugOwner"}
    cases = (
        (path, read_path, "NodePath", {"pathLength": 11}),
        (label, read_name, "StringName", {"nameLength": 18}),
        (shape, live, "RID", {"description": "live"}),
        (shape, invalid, "RID", {"description": "invalid"}),
    )
    stack = [[6, STORE, stop, label_for[stop], STORE, called, invoke] for stop, called, *_ in cases]
    variants = []
    for stop, _, kind, _ in cases:
        variants.append([stop, "this", kind])
        if stop == shape:
            variants.append([stop, "value", "NodePath"])
    return {
        "anchors": [path, label, shape, caller],
        "calls": [[invoke]],
        "record_full_stack": True,
        "expected_full_stacks": [*stack, [3, STORE, caller, invoke]],
        "unique_locals": ["this", "value", "pathLength", "nameLength", "description"],
        "variant_frame_prefix": "",
        "variant_values": {
            "this": ['NodePath("root/socket")', '&"socket:root/socket"', "<allocated-rid>", "RID()"],
            "value": ['NodePath("route/socket:root/socket")', 'NodePath("fallback")'],
        },
        "expected_variants": variants,
        "present_locals": {path: ["this", "pathLength"], label: ["this", "nameLength"],
                           shape: ["this", "value", "description"]},
        "absent_locals": {caller: ["this", "value", "description"]},
        "verify_rid_lifetime": True,
        "results": ["live:route/socket:root/socket;invalid:fallback;"],
    }, [([STORE, stop, label_for[stop]], dict.fromkeys(("pathLength", "nameLength", "description")) | values)
        for stop, _, _, values in cases] + [
        ([STORE, caller, invoke], dict.fromkeys(("pathLength", "nameLength", "description")))
    ]


def detached_native_value_callbacks(source):
    store = "kotlin_debug_store_native_values"
    invoke = "kotlin_debug_invoke_native_values"
    clear = "kotlin_debug_clear_native_values"

    def loc(label):
        return next(i for i, line in enumerate(source, 1)
                    if line.endswith("// native value callback " + label))

    stop, live, invalid, caller = map(loc, ("stop", "live", "invalid", "caller"))
    function = "lambda in " + store
    return {
        "anchors": [stop, caller],
        "calls": [[store], [invoke], [clear]],
        "record_full_stack": True,
        "expected_full_stacks": [[6, STORE, stop, function, STORE, live, invoke],
                                 [6, STORE, stop, function, STORE, invalid, invoke],
                                 [3, STORE, caller, invoke]],
        "unique_locals": ["this", "name", "token", "route", "score", "initialized", "invalid"],
        "variant_frame_prefix": "lambda in ",
        "variant_values": {
            "this": ['NodePath("/root/World:transform:origin")'] * 2,
            "name": ['&"层级/ready"', "null"],
            "token": ["<allocated-rid>", "RID()"],
            "route": ['[&"socket/next", NodePath("route/branch:socket")]', '[&"socket/next", null]'],
        },
        "expected_variants": [[stop, name, kind] for name, kind in
                              (("this", "NodePath"), ("name", "StringName"), ("token", "RID"), ("route", "Array"),
                               ("this", "NodePath"), ("name", "Nil"), ("token", "RID"), ("route", "Array"))],
        "present_locals": {stop: ["this", "name", "token", "route", "score"], caller: ["initialized", "invalid"]},
        "absent_locals": {stop: ["initialized", "invalid"], caller: ["this", "score"]},
        "verify_rid_lifetime": True,
        "results": ["stored", "15:1", "cleared"],
    }, [([STORE, stop, function], {"score": 15, "initialized": None, "invalid": None}),
        ([STORE, stop, function], {"score": 1, "initialized": None, "invalid": None}),
        ([STORE, caller, invoke], {"score": None, "initialized": 15, "invalid": 1})]


def detached_fixed_array_callbacks(source):
    store = "kotlin_debug_store_fixed_arrays"
    invoke = "kotlin_debug_invoke_fixed_arrays"
    clear = "kotlin_debug_clear_fixed_arrays"

    def locate(label):
        return next(i for i, line in enumerate(source, 1)
                    if line.endswith("// fixed array callback " + label))

    before, after, call, caller = map(locate, ("before", "after", "call", "caller"))
    function = "lambda in " + store
    results = ["stored", "26:20:99:false", "26:20:99:false", "cleared"]
    # The synthetic extension receiver holds its entry snapshot. Named locals
    # reported by statement hooks carry their current values after mutation.
    snapshots = {
        "this": ["[2, 5]"] * 4,
        "rows": ['[[Vector2i(3, 9), null], [Vector2i(4, 9), null]]',
                 '[[Vector2i(99, 99), "changed"], [Vector2i(4, 9), null]]',
                 '"<collection exceeds debug limit>"', '"<collection exceeds debug limit>"'],
        "flags": ["[true, false]", "[false, false]"] * 2,
    }
    return {
        "anchors": [before, after, caller],
        "calls": [[store], [invoke, "live"], [invoke, "budget"], [clear]],
        "record_full_stack": True,
        "expected_full_stacks": [[6, STORE, before, function, STORE, call, invoke],
                                 [6, STORE, after, function, STORE, call, invoke],
                                 [3, STORE, caller, invoke]] * 2,
        "unique_locals": ["this", "rows", "flags", "amount", "result"],
        "variant_frame_prefix": "lambda in ", "variant_values": snapshots,
        "expected_variants": [[stop, name, "String" if index and name == "rows" else "Array"]
                              for index in range(2) for stop in (before, after) for name in snapshots],
        "present_locals": {before: ["this", "rows", "flags", "amount"], after: ["this", "rows", "flags", "amount"],
                           caller: ["result"]},
        "absent_locals": {before: ["result"], after: ["result"], caller: ["amount", "this"]},
        "results": results,
    }, [([STORE, before, function], {"amount": 6, "result": None}),
        ([STORE, after, function], {"amount": 6, "result": None}),
        ([STORE, caller, invoke], {"amount": None, "result": 26})] * 2


def detached_unsigned_array_callbacks(source):
    store = "kotlin_debug_store_unsigned_arrays"
    invoke = "kotlin_debug_invoke_unsigned_arrays"
    clear = "kotlin_debug_clear_unsigned_arrays"

    def locate(label):
        return next(i for i, line in enumerate(source, 1)
                    if line.endswith("// unsigned array callback " + label))

    before, after, call, caller = map(locate, ("before", "after", "call", "caller"))
    function = "lambda in " + store
    initial = 4294967295 + 65535 + 255
    final = initial + 11
    snapshots = {
        "this": ["[4294967295, 5]"] * 4,
        "shorts": ["[65535, 65535]", "[17, 65535]"] + ['"<collection exceeds debug limit>"'] * 2,
        "bytes": ["[255, 0]", "[23, 0]"] * 2,
    }
    return {
        "anchors": [before, after, caller],
        "calls": [[store], [invoke, "live"], [invoke, "budget"], [clear]],
        "record_full_stack": True,
        "expected_full_stacks": [[6, STORE, before, function, STORE, call, invoke],
                                 [6, STORE, after, function, STORE, call, invoke],
                                 [3, STORE, caller, invoke]] * 2,
        "unique_locals": ["this", "shorts", "bytes", "amount", "result"],
        "variant_frame_prefix": "lambda in ", "variant_values": snapshots,
        "expected_variants": [[stop, name, "String" if index and name == "shorts" else "Array"]
                              for index in range(2) for stop in (before, after) for name in snapshots],
        "present_locals": {before: ["this", "shorts", "bytes", "amount"], after: ["this", "shorts", "bytes", "amount"],
                           caller: ["result"]},
        "absent_locals": {before: ["result"], after: ["result"], caller: ["amount", "this"]},
        "results": ["stored", f"{final}:11:17:23", f"{final}:11:17:23", "cleared"],
    }, [([STORE, before, function], {"amount": initial, "result": None}),
        ([STORE, after, function], {"amount": initial, "result": None}),
        ([STORE, caller, invoke], {"amount": None, "result": final})] * 2


def detached_unsigned_long_array_callbacks(source):
    store = "kotlin_debug_store_unsigned_longs"
    invoke = "kotlin_debug_invoke_unsigned_longs"
    clear = "kotlin_debug_clear_unsigned_longs"

    def locate(label):
        return next(i for i, line in enumerate(source, 1)
                    if line.endswith("// unsigned long array callback " + label))

    before, after, call, caller = map(locate, ("before", "after", "call", "caller"))
    function = "lambda in " + store
    snapshots = {
        "this": ['["18446744073709551615", "9223372036854775808", "9223372036854775807"]'] * 4,
        "values": ['["0", "9223372036854775807", "18446744073709551615"]',
                   '["9223372036854775808", "9223372036854775807", "18446744073709551615"]',
                   '"<collection exceeds debug limit>"', '"<collection exceeds debug limit>"'],
    }
    expected = []
    for index in (0, 2):
        expected.extend([
            ([STORE, before, function], {"amount": 7, "result": None,
                                         "values": json.loads(snapshots["values"][index])}),
            ([STORE, after, function], {"amount": 7, "result": None,
                                        "values": json.loads(snapshots["values"][index + 1])}),
            ([STORE, caller, invoke], {"amount": None, "result": 8,
                                       "values": json.loads(snapshots["values"][index + 1])}),
        ])
    return {
        "anchors": [before, after, caller],
        "calls": [[store], [invoke, "live"], [invoke, "budget"], [clear]],
        "record_full_stack": True,
        "expected_full_stacks": [[6, STORE, before, function, STORE, call, invoke],
                                 [6, STORE, after, function, STORE, call, invoke],
                                 [3, STORE, caller, invoke]] * 2,
        "unique_locals": ["this", "values", "amount", "result"],
        "variant_frame_prefix": "lambda in ", "variant_values": snapshots,
        "expected_variants": [[stop, name, "String" if index and name == "values" else "Array"]
                              for index in range(2) for stop in (before, after) for name in snapshots],
        "present_locals": {before: ["this", "values", "amount"], after: ["this", "values", "amount"],
                           caller: ["result", "values"]},
        "absent_locals": {before: ["result"], after: ["result"], caller: ["amount", "this"]},
        "results": ["stored", "8:13:9223372036854775808", "8:13:9223372036854775808", "cleared"],
    }, expected


def detached_packed_receiver_callbacks(source):
    store = "kotlin_debug_store_packed_receiver"
    invoke = "kotlin_debug_invoke_packed_receiver"
    clear = "kotlin_debug_clear_packed_receiver"

    def marked(label):
        return next(i for i, line in enumerate(source, 1)
                    if line.endswith("// packed receiver callback " + label))

    before, after, call, caller = map(marked, ("before", "after", "call", "caller"))
    function = "lambda in " + store
    snapshots = {
        "this": ["PackedInt64Array(-9223372036854775808, 9007199254740993, 9223372036854775807)"] * 2
                + ['"<packed array exceeds debug limit>"'] * 2,
        "points": ["PackedVector2Array(3, 9, 5, 4)"] * 4,
    }
    return {
        "anchors": [before, after, caller],
        "calls": [[store], [invoke, "live"], [invoke, "budget"], [clear]],
        "record_full_stack": True,
        "expected_full_stacks": [[6, STORE, before, function, STORE, call, invoke],
                                 [6, STORE, after, function, STORE, call, invoke],
                                 [3, STORE, caller, invoke]] * 2,
        "unique_locals": ["this", "points", "amount", "result"],
        "variant_frame_prefix": "lambda in ",
        "variant_values": snapshots,
        "expected_variants": [
            variant for oversized in (False, True) for stop in (before, after)
            for variant in ([stop, "this", "String" if oversized else "PackedInt64Array"],
                            [stop, "points", "PackedVector2Array"])
        ],
        "present_locals": {before: ["this", "points", "amount"], after: ["this", "points", "amount"],
                           caller: ["result"]},
        "absent_locals": {before: ["result"], after: ["result"], caller: ["this", "amount"]},
        "results": ["stored", "8:3:2", "8:65:2", "cleared"],
    }, [([STORE, before, function], {"amount": 7, "result": None}),
        ([STORE, after, function], {"amount": 7, "result": None}),
        ([STORE, caller, invoke], {"amount": None, "result": 8})] * 2


def detached_psi_signature_callbacks(source):
    store = "kotlin_debug_store_psi_callback"
    invoke = "kotlin_debug_invoke_psi_callback"
    clear = "kotlin_debug_clear_psi_callback"

    def marked(label):
        return next(i for i, value in enumerate(source, 1) if value.rstrip().endswith("// PSI callback " + label))

    escaped, implicit, call, caller = map(marked, ("explicit escaped", "inline implicit", "call", "caller"))
    display = "lambda in " + store
    inside_escaped = [6, STORE, escaped, display, STORE, call, invoke]
    inside_implicit = [6, STORE, implicit, display, STORE, call, invoke]
    outside = [3, STORE, caller, invoke]
    return {
        "anchors": [escaped, implicit, caller],
        "calls": [[store, "escaped"], [invoke, "8"], [store, "implicit"], [invoke, "8"], [clear]],
        "record_full_stack": True, "expected_full_stacks": [inside_escaped, outside, inside_implicit, outside],
        "unique_locals": ["phase-key", "it", "changed", "reply"],
        "present_locals": {escaped: ["phase-key","changed"], implicit: ["it","changed"], caller: ["reply"]},
        "absent_locals": {escaped: ["it","reply"], implicit: ["phase-key","reply"], caller: ["phase-key","it","changed"]},
        "results": ["stored", "9", "stored", "24", "cleared"],
    }, [
        (inside_escaped[1:4], {"phase-key": 8, "it": None, "changed": 9, "reply": None}),
        (outside[1:4], {"phase-key": None, "it": None, "changed": None, "reply": 9}),
        (inside_implicit[1:4], {"phase-key": None, "it": 8, "changed": 24, "reply": None}),
        (outside[1:4], {"phase-key": None, "it": None, "changed": None, "reply": 24}),
    ]


def detached_object_receiver_callbacks(source):
    store = "kotlin_debug_store_object_receiver_callback"
    invoke = "kotlin_debug_invoke_object_receiver_callback"
    clear = "kotlin_debug_clear_object_receiver_callback"

    def marked(label):
        return next(i for i, value in enumerate(source, 1) if value.rstrip().endswith("// stored object receiver " + label))

    before, after, call, caller = map(marked, ("before", "after", "call", "caller"))
    display = "lambda in " + store
    frames, expected = [], []
    for flag, reply in ((False, 9), (True, -1)):
        for stop in (before, after):
            frames.append([6, STORE, stop, display, STORE, call, invoke])
            expected.append(([STORE, stop, display], {"valid": True, "fail": flag, "reply": None}))
        frames.append([3, STORE, caller, invoke])
        expected.append(([STORE, caller, invoke], {"valid": None, "fail": flag, "reply": reply}))
    return {
        "anchors": [before, after, caller], "calls": [[store], [invoke, False], [invoke, True], [clear]],
        "record_full_stack": True, "expected_full_stacks": frames,
        "unique_locals": ["this", "valid", "fail", "reply"],
        "variant_frame_prefix": "lambda in ", "variant_values": {"this":["<borrowed-object>","null"] * 2},
        "expected_variants": [[before, "this", "EncodedObjectAsID"], [after, "this", "Nil"]] * 2,
        "present_locals": {before: ["this", "valid", "fail"], after: ["this", "valid", "fail"], caller: ["reply","fail"]},
        "absent_locals": {before: ["reply"], after: ["reply"], caller: ["this","valid"]},
        "results": ["stored","9:true","-1:true","cleared"],
    }, expected


def detached_math_receiver_callback(source):
    store = "kotlin_debug_store_math_receiver_callback"
    invoke = "kotlin_debug_invoke_math_receiver_callback"
    clear = "kotlin_debug_clear_math_receiver_callback"

    def marked(label):
        return next(i for i, value in enumerate(source, 1) if value.rstrip().endswith("// stored math receiver " + label))

    stop, call, caller = map(marked, ("stop", "call", "caller"))
    display = "lambda in " + store
    inner = [6, STORE, stop, display, STORE, call, invoke]
    outer = [3, STORE, caller, invoke]
    return {
        "anchors": [stop, caller], "calls": [[store], [invoke], [clear]],
        "record_full_stack": True, "expected_full_stacks": [inner, outer],
        "unique_locals": ["this", "sum", "reply"],
        "variant_frame_prefix": "lambda in ", "variant_values": {"this": ["Color(0.25, 0.5, 0.75, 0.5)"]},
        "expected_variants": [[stop, "this", "Color"]],
        "present_locals": {stop: ["this", "sum"], caller: ["reply"]},
        "absent_locals": {stop: ["reply"], caller: ["this","sum"]},
        "results": ["stored","0.75","cleared"],
    }, [(inner[1:4], {"sum": 0.75, "reply": None}), (outer[1:4], {"sum": None, "reply": 0.75})]


def detached_stored_lambda_frame(source):
    store = "kotlin_debug_store_detached_callback"
    invoke = "kotlin_debug_invoke_detached_callback"
    clear = "kotlin_debug_clear_detached_callback"

    def marked(label):
        return next(line for line, text in enumerate(source, 1)
                    if text.rstrip().endswith("// detached callback " + label))

    body, call, resumed = [marked(label) for label in ("body", "invoke", "resumes")]
    callback = "lambda in " + store
    inner = [6, STORE, body, callback, STORE, call, invoke]
    outer = [3, STORE, resumed, invoke]
    names = ["value", "callbackLocal", "callerLocal", "result"]
    callback_locals = {"value": 7, "callbackLocal": 50, "callerLocal": None, "result": None}
    caller_locals = {"value": None, "callbackLocal": None, "callerLocal": 73, "result": 50}
    return {
        "anchors": [body, resumed],
        "calls": [[store, False], [invoke], [invoke], [store, True], [invoke], [clear]],
        "alternate_call_indices": [2],
        "record_full_stack": True,
        "expected_full_stacks": [inner, outer, outer, inner, outer],
        "unique_locals": names,
        "present_locals": {body: ["value", "callbackLocal"], resumed: ["callerLocal", "result"]},
        "absent_locals": {body: ["callerLocal", "result"], resumed: ["value", "callbackLocal"]},
        "results": ["stored", "50:73", "50:73", "stored", "-1:73", "cleared"],
    }, [
        (inner[1:4], callback_locals), (outer[1:4], caller_locals),
        (outer[1:4], caller_locals), (inner[1:4], callback_locals),
        (outer[1:4], {**caller_locals, "result": -1}),
    ]


def detached_typed_math_callback_frame(source):
    store = "kotlin_debug_store_typed_math_callback"
    invoke = "kotlin_debug_invoke_typed_math_callback"
    clear = "kotlin_debug_clear_typed_math_callback"

    def marked(label):
        return next(line for line, text in enumerate(source, 1)
                    if text.rstrip().endswith("// typed callback " + label))

    before, after, caller, called = [marked(label) for label in ("before", "after", "caller", "invoke")]
    callback = "lambda in " + store
    frames, expected, variants = [], [], []
    values = {name: [] for name in ("point", "tint", "node", "tintAlias")}
    for concrete, amount, result in ((True, 87, 87), (False, 41, 41), (True, 87, -1)):
        for stop in (before, after):
            frames.append([6, STORE, stop, callback, STORE, called, invoke])
            expected.append(([STORE, stop, callback], {"amount": amount, "callerLocal": None, "result": None}))
            color = ("Color", "Color(0.25, 0.5, 0.75, 0.5)") if concrete else ("Nil", "null")
            obj = ("EncodedObjectAsID", "<borrowed-object>") if concrete and stop == before else ("Nil", "null")
            types = {"point": ("Vector2i", "Vector2i(3, 7)"), "tint": color, "node": obj, "tintAlias": color}
            for name, (kind, value) in types.items():
                values[name].append(value)
                variants.append([stop, name, kind])
        frames.append([3, STORE, caller, invoke])
        expected.append(([STORE, caller, invoke], {"amount": None, "callerLocal": 91, "result": result}))
    return {
        "anchors": [before, after, caller],
        "calls": [[store, False], [invoke, True], [invoke, False], [store, True], [invoke, True], [clear]],
        "record_full_stack": True,
        "unique_locals": ["point", "tint", "tintAlias", "amount", "callerLocal", "result"],
        "expected_full_stacks": frames,
        "variant_frame_prefix": "lambda in ",
        "variant_values": values,
        "expected_variants": variants,
        "present_locals": {before: ["point", "tint", "node", "tintAlias", "amount"],
                           after: ["point", "tint", "node", "tintAlias", "amount"], caller: ["callerLocal", "result"]},
        "absent_locals": {before: ["callerLocal", "result"], after: ["callerLocal", "result"],
                          caller: ["point", "tint", "tintAlias", "amount"]},
        "results": ["stored-math", "87:91:true", "41:91:true", "stored-math", "-1:91:true", "cleared-math"],
    }, expected


def detached_destructured_callback_frames(source):
    store = "kotlin_debug_store_destructured_callback"
    invoke = "kotlin_debug_invoke_destructured_callback"
    clear = "kotlin_debug_clear_destructured_callback"

    def marked(label):
        return next(line for line, value in enumerate(source, 1)
                    if value.rstrip().endswith("// stored destructured callback " + label))

    stop, call, caller = map(marked, ("before", "call", "caller"))
    function = "lambda in " + store
    inside = [6, STORE, stop, function, STORE, call, invoke]
    outside = [3, STORE, caller, invoke]
    locals = ("left", "right", "total", "fail", "reply")
    expected = []
    for fail, reply in ((False, 69), (True, -1)):
        expected.append((inside[1:4], dict(zip(locals, (6, 9, 69, fail, None)))))
        expected.append((outside[1:4], dict(zip(locals, (None, None, None, fail, reply)))))
    return {
        "anchors": [stop, caller], "calls": [[store], [invoke, False], [invoke, True], [clear]],
        "record_full_stack": True, "expected_full_stacks": [inside, outside, inside, outside],
        "unique_locals": list(locals),
        "present_locals": {stop: ["left", "right", "total", "fail"], caller: ["reply", "fail"]},
        "absent_locals": {stop: ["reply"], caller: ["left", "right", "total"]},
        "results": ["stored", "69", "-1", "cleared"],
    }, expected


def detached_colored_tuple_callback_frames(source):
    store = "kotlin_debug_store_colored_tuple"
    invoke = "kotlin_debug_invoke_colored_tuple"
    clear = "kotlin_debug_clear_colored_tuple"

    def marked(label):
        return next(line for line, value in enumerate(source, 1) if value.rstrip().endswith("// colored tuple " + label))

    stop, call, caller = map(marked, ("stop", "call", "caller"))
    function = "lambda in " + store
    inside = [6, STORE, stop, function, STORE, call, invoke]
    outside = [3, STORE, caller, invoke]
    expected = []
    for alpha, result in ((0.5, 6.5), (0.0, 6.0)):
        expected.append((inside[1:4], {"index": 6, "alpha": alpha, "reply": None}))
        expected.append((outside[1:4], {"index": None, "alpha": None, "reply": result}))
    return {
        "anchors": [stop, caller], "calls": [[store], [invoke, True], [invoke, False], [clear]],
        "record_full_stack": True, "expected_full_stacks": [inside, outside, inside, outside],
        "unique_locals": ["index", "alpha", "tint", "reply", "_"],
        "variant_frame_prefix": "lambda in ", "variant_values": {"tint": ["Color(0.25, 0.5, 0.75, 0.5)", "null"]},
        "expected_variants": [[stop, "tint", "Color"], [stop, "tint", "Nil"]],
        "present_locals": {stop: ["index", "alpha", "tint"], caller: ["reply"]},
        "absent_locals": {stop: ["reply", "_"], caller: ["index", "alpha", "_"]},
        "results": ["stored", "6.5", "6.0", "cleared"],
    }, expected


def detached_math_rows_callback_frames(source):
    store = "kotlin_debug_store_math_rows"
    invoke = "kotlin_debug_invoke_math_rows"
    clear = "kotlin_debug_clear_math_rows"

    def marked(label):
        return next(line for line, value in enumerate(source, 1)
                    if value.rstrip().endswith("// math rows " + label))

    before, after, call, caller = map(marked, ("before", "after", "call", "caller"))
    label = "lambda in " + store
    rows = '[{"axis": Vector2i(3, 5), "optional": null}]'
    cases = (("live", 1, 1, "Array", rows),
             ("nil", 0, 0, "Nil", "null"),
             ("custom", 1, 1, "String", '"<collection unavailable>"'),
             ("budget", 65, 65, "String", '"<collection exceeds debug limit>"'),
             ("throw", 1, -1, "Array", rows))
    frames, expected, values, variants = [], [], [], []
    for _, count, reply, kind, literal in cases:
        for stop in (before, after):
            frames.append([6, STORE, stop, label, STORE, call, invoke])
            expected.append(([STORE, stop, label], {"rowCount": count, "reply": None}))
            values.append(literal)
            variants.append([stop, "rows", kind])
        frames.append([3, STORE, caller, invoke])
        expected.append(([STORE, caller, invoke], {"rowCount": None, "reply": reply}))
    return {
        "anchors": [before, after, caller],
        "calls": [[store], *[[invoke, mode] for mode, *_ in cases], [clear]],
        "record_full_stack": True, "expected_full_stacks": frames,
        "unique_locals": ["rows", "rowCount", "reply"],
        "variant_frame_prefix": "lambda in ", "variant_values": {"rows": values},
        "expected_variants": variants,
        "present_locals": {before: ["rows", "rowCount"], after: ["rows", "rowCount"], caller: ["reply"]},
        "absent_locals": {before: ["reply"], after: ["reply"], caller: ["rowCount"]},
        "results": ["stored", "1:0:0", "0:-1:0", "1:0:0", "65:0:0", "-1:0:0", "cleared"],
    }, expected


def detached_zero_argument_callbacks(source):
    store = "kotlin_debug_store_zero_arguments"
    invoke = "kotlin_debug_invoke_zero_arguments"
    clear = "kotlin_debug_clear_zero_arguments"

    def line(label):
        return next(i for i, value in enumerate(source, 1) if value.rstrip().endswith("// zero callback " + label))

    explicit, bare, call, caller = map(line, ("explicit", "bare", "call", "caller"))
    display = "lambda in " + store
    frames, expected = [], []
    for stop, stamp, reply in ((explicit, 7, 7), (bare, 11, -1)):
        frames.extend(([6, STORE, stop, display, STORE, call, invoke], [3, STORE, caller, invoke]))
        expected.extend((([STORE, stop, display], {"stamp": stamp, "reply": None}),
                         ([STORE, caller, invoke], {"stamp": None, "reply": reply})))
    return {
        "anchors": [explicit, bare, caller],
        "calls": [[store, True], [invoke], [store, False], [invoke], [clear]],
        "record_full_stack": True, "expected_full_stacks": frames,
        "unique_locals": ["stamp", "reply"],
        "present_locals": {explicit: ["stamp"], bare: ["stamp"], caller: ["reply"]},
        "absent_locals": {explicit: ["reply"], bare: ["reply"], caller: ["stamp"]},
        "results": ["stored", "7", "stored", "-1", "cleared"],
    }, expected


def detached_implicit_argument_callback(source):
    store = "kotlin_debug_store_implicit_argument"
    invoke = "kotlin_debug_invoke_implicit_argument"
    clear = "kotlin_debug_clear_implicit_argument"

    def line(label):
        return next(i for i, value in enumerate(source, 1) if value.rstrip().endswith("// implicit callback " + label))

    stop, call, caller = map(line, ("stop", "call", "caller"))
    display = "lambda in " + store
    frames, expected = [], []
    for value, score, reply in ((7, 28, 28), (0, 0, 0), (-2, -8, -1)):
        frames.extend(([6, STORE, stop, display, STORE, call, invoke], [3, STORE, caller, invoke]))
        expected.extend((([STORE, stop, display], {"it": value, "score": score, "reply": None}),
                         ([STORE, caller, invoke], {"it": None, "score": None, "reply": reply})))
    return {
        "anchors": [stop, caller], "calls": [[store], [invoke, 7], [invoke, 0], [invoke, -2], [clear]],
        "integer_arguments": True, "record_full_stack": True, "expected_full_stacks": frames,
        "unique_locals": ["it", "score", "reply"],
        "present_locals": {stop: ["it", "score"], caller: ["reply"]},
        "absent_locals": {stop: ["reply"], caller: ["it", "score"]},
        "results": ["stored", "28", "0", "-1", "cleared"],
    }, expected


def detached_container_callback_frame(source):
    store = "kotlin_debug_store_container_callback"
    invoke = "kotlin_debug_invoke_container_callback"
    clear = "kotlin_debug_clear_container_callback"

    def marked(label):
        return next(line for line, text in enumerate(source, 1)
                    if text.rstrip().endswith("// container callback " + label))

    before, after, caller, called = [marked(label) for label in ("before", "after", "caller", "invoke")]
    callback = "lambda in " + store
    variants = []
    frames = []
    expected = []
    formals = ("payload", "groups", "metrics")
    values = {name: [] for name in formals}
    live = ("Array", '[{"n": 7, "flags": [true, null]}]')
    limit = ("String", '"<collection exceeds debug limit>"')
    cases = (
        ("live", 1, 4, live),
        ("null", 0, 3, ("Nil", "null")),
        ("custom", 1, 4, ("String", '"<collection unavailable>"')),
        ("cycle", 1, 4, limit),
        ("budget", 1, 4, limit),
        ("throw", 1, -1, live),
    )
    for _, count, result, payload in cases:
        for stop in (before, after):
            frames.append([6, STORE, stop, callback, STORE, called, invoke])
            expected.append(([STORE, stop, callback], {"n": count, "result": None, "payload": json.loads(payload[1])}))
            for name, (kind, value) in zip(formals, (
                payload, ("Dictionary", '{"cells": [5, null]}'), ("PackedInt32Array", "PackedInt32Array(-2, 9)"),
            )):
                values[name].append(value)
                variants.append([stop, name, kind])
        frames.append([3, STORE, caller, invoke])
        expected.append(([STORE, caller, invoke], {"n": None, "result": result, "payload": [] if count else None}))
    return {
        "anchors": [before, after, caller],
        "calls": [[store, False], *[[invoke, case[0]] for case in cases[:-1]], [store, True], [invoke, "throw"], [clear]],
        "record_full_stack": True,
        "unique_locals": ["n", "result"],
        "expected_full_stacks": frames,
        "variant_frame_prefix": "lambda in ",
        "variant_values": values,
        "expected_variants": variants,
        "present_locals": {before: [*formals, "n"], after: [*formals, "n"], caller: [*formals, "result"]},
        "absent_locals": {before: ["result"], after: ["result"], caller: ["n"]},
        "results": ["stored-containers", "4:0:0", "3:-1:0", "4:0:0", "4:0:0", "4:0:0",
                    "stored-containers", "-1:0:0", "cleared-containers"],
    }, expected


def detached_multi_scalar_callback_frame(source):
    store = "kotlin_debug_store_multi_callback"
    invoke = "kotlin_debug_invoke_multi_callback"
    clear = "kotlin_debug_clear_multi_callback"

    def marked(label):
        return next(line for line, text in enumerate(source, 1)
                    if text.rstrip().endswith("// detached multi " + label))

    body, call, resumed = [marked(label) for label in ("body", "invoke", "resumes")]
    inner = [6, STORE, body, "lambda in " + store, STORE, call, invoke]
    outer = [3, STORE, resumed, invoke]
    names = ["number", "text", "enabled", "callbackTotal", "answer"]
    with_text = {"number": 7, "text": "beta", "enabled": True, "callbackTotal": 52, "answer": None}
    without_text = {"number": 7, "text": None, "enabled": False, "callbackTotal": 58, "answer": None}
    caller = {"number": 81, "text": "caller", "enabled": None, "callbackTotal": None}
    return {
        "anchors": [body, resumed],
        "calls": [[store, False], [invoke, True], [invoke, False], [invoke, True],
                  [store, True], [invoke, False], [clear]],
        "alternate_call_indices": [3],
        "record_full_stack": True,
        "expected_full_stacks": [inner, outer, inner, outer, outer, inner, outer],
        "unique_locals": names,
        "present_locals": {body: ["number", "text", "enabled", "callbackTotal"],
                           resumed: ["number", "text", "answer"]},
        "absent_locals": {body: ["answer"], resumed: ["enabled", "callbackTotal"]},
        "results": ["stored-multi", "52:81:caller", "58:81:caller", "52:81:caller",
                    "stored-multi", "-1:81:caller", "cleared-multi"],
    }, [
        (inner[1:4], with_text), (outer[1:4], {**caller, "answer": 52}),
        (inner[1:4], without_text), (outer[1:4], {**caller, "answer": 58}),
        (outer[1:4], {**caller, "answer": 52}),
        (inner[1:4], without_text), (outer[1:4], {**caller, "answer": -1}),
    ]


def detached_object_callback_frame(source, kind="object"):
    store = f"kotlin_debug_store_{kind}_callback"
    invoke = f"kotlin_debug_invoke_{kind}_callback"
    clear = f"kotlin_debug_clear_{kind}_callback"

    def marked(label):
        return next(line for line, text in enumerate(source, 1)
                    if text.rstrip().endswith(f"// detached {kind} {label}"))

    before, after, call, resumed = [marked(label) for label in ("before", "after", "invoke", "resumes")]
    declaration = next(line for line, text in method_lines(source, store)
                       if "detached" + kind.title() + "Callback = {" in text)
    callback = "lambda in " + store
    entry_stack = [6, STORE, declaration, callback, STORE, call, invoke]
    before_stack = [6, STORE, before, callback, STORE, call, invoke]
    after_stack = [6, STORE, after, callback, STORE, call, invoke]
    outer = [3, STORE, resumed, invoke]
    storing = [3, STORE, declaration, store]
    formals = ["node", "resource"]
    aliases = ["nodeAlias", "resourceAlias", "unsafeAlias"]
    object_locals = [*formals, *aliases]
    names = ["value", "callbackLocal", "callerLocal", "result", *object_locals]
    callback_locals = {"value": 7, "callerLocal": None, "result": None}
    caller = {"value": None, "callbackLocal": None, "callerLocal": 73}
    unstored = {name: None for name in ("value", "callbackLocal", "callerLocal", "result")}
    stacks = [storing]
    expected = [(storing[1:4], unstored)]
    variant_values = {name: [] for name in object_locals}
    expected_variants = []
    for result, has_objects, foreign in ((12, True, False), (7, False, False),
                                         (12, True, True), (-1, True, False)):
        if result == -1:
            stacks.append(storing)
            expected.append((storing[1:4], unstored))
        if not foreign:
            current = {**callback_locals, "callbackLocal": 12 if has_objects else 7}
            for stack, live, locals_at_stop in (
                    (entry_stack, has_objects, formals), (before_stack, has_objects, object_locals),
                    (after_stack, False, object_locals)):
                stacks.append(stack)
                expected.append((stack[1:4], {**current, "callbackLocal": None}
                                 if stack is entry_stack else current))
                for name in locals_at_stop:
                    borrowed = live and name != "unsafeAlias"
                    variant_values[name].append("<borrowed-object>" if borrowed else "null")
                    expected_variants.append([stack[2], name, "EncodedObjectAsID" if borrowed else "Nil"])
        stacks.append(outer)
        expected.append((outer[1:4], {**caller, "result": result}))
    return {
        "anchors": [declaration, before, after, resumed],
        "calls": [[store, False], [invoke, True], [invoke, False], [invoke, True],
                  [store, True], [invoke, True], [clear]],
        "alternate_call_indices": [3],
        "record_full_stack": True,
        "expected_full_stacks": stacks,
        "unique_locals": names,
        "present_locals": {before: ["value", "callbackLocal", *object_locals],
                           after: ["value", "callbackLocal", *object_locals],
                           resumed: ["callerLocal", "result"]},
        "absent_locals": {declaration: ["callerLocal", "result", "callbackLocal", *aliases],
                          before: ["callerLocal", "result"], after: ["callerLocal", "result"],
                          resumed: ["value", "callbackLocal", *aliases]},
        "variant_frame_prefix": callback,
        "variant_values": variant_values,
        "expected_variants": expected_variants,
        "verify_borrowed_callback_objects": True,
        "results": [f"stored-{kind}s", "12:73", "7:73", "12:73",
                    f"stored-{kind}s", "-1:73", f"cleared-{kind}s"],
    }, expected


def property_accessor_invocation(source):
    function = "kotlin_custom_property_updates"
    body = method_lines(source, function)
    compound, delta, prefix, postfix = (
        next(line for line, text in body if text.strip() == marker)
        for marker in ("observed +=", "continuationPropertyDelta()", "observed", "observed--")
    )
    holder = next(index for index, text in enumerate(source)
                  if "private class ContinuationPropertyHolder(" in text)
    getter, setter = (next(line for line, text in enumerate(source[holder:], holder + 1)
                           if text.strip() == 'effect("' + marker + '")')
                      for marker in ("g", "s"))
    fixture = {
        "anchors": [getter, setter, compound, delta, prefix, postfix],
        "calls": [[function, False], [function, True]],
        "results": ["11:11:10:abgisgcgds", "15:15:14:agrpsbgisgcgds"],
    }
    lines = (prefix, postfix, compound, delta, prefix, postfix)
    traces = ("ab", "abgisgc", "a", "ag", "agrpsb", "agrpsbgisgc")
    return fixture, [([STORE, line, function], {"continuationTrace": trace})
                     for line, trace in zip(lines, traces, strict=True)]


def foreign_returning_lambda_snapshot(source):
    store = "kotlin_returning_lambda_store"
    invoke = "kotlin_returning_lambda_invoke"
    nested = "kotlin_foreign_lambda_nested"
    unrelated = next(line for line, text in method_lines(source, store) if "unrelated value lambda statement" in text)
    caller = method_lines(source, invoke)
    before_callback = next(line for line, text in caller if 'action("q", nested) ?: -8L' in text)
    resumed = next(line for line, text in caller if "returning lambda caller resumed group" in text)
    nested_stop = next(line for line, text in method_lines(source, nested) if "actual nested engine frame" in text)
    fixture = {
        "anchors": [unrelated, nested_stop, resumed],
        "calls": [[fn, mode] for mode in (1, 2, 3) for fn in (store, invoke)],
        "engine_callbacks": {invoke: nested},
        "record_full_stack": True,
        "expected_full_stacks": [[6, STORE, nested_stop, nested, STORE, before_callback, invoke],
                                 [3, STORE, resumed, invoke]] * 3,
        "integer_arguments": True,
        "present_locals": {nested_stop: ["value"], resumed: ["invokerLocal"]},
        "absent_locals": {nested_stop: ["foreignMarker", "captured", "invokerLocal"],
                          resumed: ["foreignMarker", "captured", "value"]},
        "results": ["stored-returning", "49:501:qnvp", "stored-returning", "-3:502:qnvp",
                    "stored-returning", "-4:503:qnvp"],
    }
    expected = [([STORE, nested_stop, nested], {"continuationTrace": "q", "value": 40, "invokerLocal": None}),
                ([STORE, resumed, invoke], {"continuationTrace": "qn", "value": None, "invokerLocal": 500})] * 3
    return fixture, expected


def structured_elvis_when(source):
    function = "kotlin_structured_elvis_when"
    body = method_lines(source, function)
    markers = ("/* grouped bound Elvis when opener */", "/* grouped subjectless Elvis when opener */",
               "/* grouped nested Elvis outer opener */", "/* grouped nested Elvis when opener */",
               "/* grouped control Elvis if opener */", "// grouped bound Elvis when inner",
               "// grouped subjectless Elvis when inner", "// grouped nested Elvis when inner",
               "// grouped control Elvis if inner", "// literal hook spelling on fallback",
               "// raw hook spelling on fallback")
    anchors = [next(i for i, line in body if marker in line) for marker in markers]
    trace = function + "_trace"
    fixture = {
        "anchors": anchors,
        "calls": [call for mode in range(10) for call in ([function, mode], [trace])],
        "integer_arguments": True,
        "results": ["300", "", "8", "abc", "6", "a", "9", "defg", "12", "hijk", "11", "hi", "13", "lm",
                    "14", "ngodot.binding.ScriptBreaks.line(", "15", "n", "16", "ogodot.binding.ScriptBreaks.line("],
    }
    rows = ((0, "a", 301), (1, "d", 301), (2, "h", 301), (3, "hi", 302), (2, "h", 301), (4, "l", 301),
            (9, "n", 301), (10, "o", 301))
    expected = [([STORE, anchors[index], function], {"continuationTrace": prefix, "observed": observed})
                for index, prefix, observed in rows]
    return fixture, expected


def grouped_custom_ranges(source):
    function = "kotlin_grouped_custom_ranges"
    body = method_lines(source, function)
    markers = ("closed upper group", "half-open upper group",
               'continuationRangeEnd("R", 5L)', "explicit range call group")
    anchors = [next(i for i, text in body if marker in text) for marker in markers]
    fixture = {"anchors": anchors, "calls": [[function, False], [function, True]],
               "results": ["disabled:", "true:false:true:13:lricLReCxyic"]}
    expected = [([STORE, line, function], {"continuationTrace": trace, "observed": observed})
                for line, trace, observed in zip(anchors[:2], ("l", "lricL"), (7, 9), strict=True)]
    return fixture, expected


def member_extension_ranges(source):
    function = "kotlin_member_extension_ranges"
    body = method_lines(source, function)
    markers = ("closed declaration", "member closed group", "member half-open group", "explicit member range control")
    entry, closed, opened, explicit = [next(line for line, text in body if marker in text) for marker in markers]
    lower = [next(line for line, text in body if text.strip() == statement) for statement in
             ("continuationTrace += tag", "observed += 2L", "return ContinuationMemberRangeStart(2L)")]
    fixture = {
        "anchors": [entry, opened, explicit],
        "step_after": [entry, *lower],
        "calls": [[function, mode] for mode in range(3)],
        "integer_arguments": True,
        "results": ["disabled:", "true:false:true:25:lrcLRoxyc", "true:false:true:25:lrcLR!xyc"],
    }
    expected = [([STORE, line, function], {"continuationTrace": trace, "observed": observed})
                for _ in range(2) for line, trace, observed in
                ((entry, "", 7), (lower[0], "", 7), (lower[1], "l", 7), (lower[2], "l", 9),
                 (closed, "l", 9), (opened, "lrcL", 15))]
    return fixture, expected


def private_member_long_range_frames(source, step=False):
    function = "kotlin_member_extension_ranges"
    lines = list(enumerate(source, 1))
    body = method_lines(source, function)
    closed_declaration = next(i for i, text in lines if "ContinuationMemberRangeStart.rangeTo(upper: Long)" in text)
    open_declaration = next(i for i, text in lines if "ContinuationMemberRangeStart.rangeUntil(upper: Long)" in text)
    closed, opened = closed_declaration + 1, open_declaration + 1
    closed_operand = next(i for i, text in body if "member closed group" in text)
    open_operand = next(i for i, text in body if "member half-open group" in text)
    open_caller = next(i for i, text in body if "val open = try" in text)
    explicit = next(i for i, text in body if "val explicit =" in text)
    returned = next(i for i, text in body if 'return "$closed:$open:' in text)
    stacks, expected = [], []

    def operator(declaration, line, name, caller, trace):
        for at in ((declaration, line) if step else (line,)):
            stacks.append([6, STORE, at, name, STORE, caller, function])
            expected.append(([STORE, at, name],
                             {"mode": None, "upper": 5, "observed": None, "continuationTrace": trace}))

    def resumed(line, mode, observed, trace):
        stacks.append([3, STORE, line, function])
        expected.append(([STORE, line, function],
                         {"mode": mode, "upper": None, "observed": observed, "continuationTrace": trace}))

    for mode in (1, 2):
        operator(closed_declaration, closed, "rangeTo", closed_operand, "lr")
        resumed(open_caller, mode, 13, "lrc")
        if mode == 1:
            operator(open_declaration, opened, "rangeUntil", open_operand, "lrcLR")
            resumed(explicit, mode, 19, "lrcLRo")
        operator(closed_declaration, closed, "rangeTo", explicit, "lrcLRoxy" if mode == 1 else "lrcLR!xy")
        resumed(returned, mode, 25, "lrcLRoxyc" if mode == 1 else "lrcLR!xyc")
    return {
        "anchors": [closed_declaration, open_declaration] if step else [closed, opened],
        "step_after": [closed_declaration, open_declaration] if step else [],
        "out_after": [closed, opened], "calls": [[function, 1], [function, 2]],
        "integer_arguments": True, "record_full_stack": True, "expected_full_stacks": stacks,
        "unique_locals": ["upper", "mode", "observed"],
        "results": ["true:false:true:25:lrcLRoxyc", "true:false:true:25:lrcLR!xyc"],
    }, expected


def private_member_long_range_negative(source):
    function = "kotlin_private_member_long_range_negative"
    lines = list(enumerate(source, 1))
    closed = next(i for i, text in lines if "ContinuationMemberRangeStart.rangeTo(upper: Long)" in text)
    opened = next(i for i, text in lines if "ContinuationMemberRangeStart.rangeUntil(upper: Long)" in text)
    inlined = next(i for i, text in lines if "// member range inline body" in text)
    resumed = next(i for i, text in lines if "// member range negatives" in text)
    return inline_member_operator_frame(source, function, [closed, closed + 1, opened, opened + 1,
                                                          inlined - 1, inlined, resumed],
                                        "rangeTo", "4:3:4:I:co", formals=(("upper", 4),))


def member_extension_when_membership(source):
    function = "kotlin_member_extension_when_membership"
    body = method_lines(source, function)
    markers = ("member when in", "member when not in", "explicit member contains control")
    first, second, explicit = [next(line for line, text in body if marker in text) for marker in markers]
    fixture = {
        "anchors": [first, second, explicit],
        "calls": [[function, mode] for mode in (2, 8, 5)],
        "integer_arguments": True,
        "results": ["1:true:20:sazAxz", "2:true:23:sazbzBxz", "3:true:23:sazbzCxz"],
    }
    expected = [([STORE, line, function], {"continuationTrace": trace, "observed": observed, "selected": selected})
                for selected in (2, 8, 5)
                for line, trace, observed in ([(first, "s", 12)] if selected == 2
                                               else [(first, "s", 12), (second, "saz", 15)])]
    return fixture, expected


def grouped_boolean(source):
    function = "kotlin_grouped_boolean_continuations"
    eager = "kotlin_explicit_boolean_call"
    body = method_lines(source, function)
    second, fourth = [next(i for i, line in body if f'continuationBoolean("{tag}",' in line)
                      for tag in "bd"]
    group = next(i for i, line in body if line.rstrip().endswith("*/ ("))
    negative = next(i for i, line in method_lines(source, eager) if 'continuationBoolean("y",' in line)
    fixture = {
        "anchors": [second, group, fourth, negative],
        "calls": [[function, True, True, False, False], [function, True, False, True, False],
                  [function, False, False, False, True], [eager]],
        "results": ["true:ab", "false:abcd", "false:ac", "false:xy"],
    }
    expected = [([STORE, line, function], {"continuationTrace": trace})
                for line, trace in [(second, "a"), (second, "a"), (group, "ab"), (fourth, "abc"), (group, "a")]]
    return fixture, expected


def local_updates(source):
    function = "kotlin_authored_local_updates"
    body = method_lines(source, function)
    anchors = [next(i for i, line in body if f'continuationAssignmentRhs("{tag}",' in line) for tag in "abrmute"]
    fixture = {"anchors": anchors, "calls": [[function]], "results": ["24:29:1:5:6:31:ablrmMuAstTe"]}
    traces = ["", "a", "abl", "ablr", "ablrmM", "ablrmMuAs"]
    numbers = [10, 12, 24, 24, 24, 24]
    expected = [([STORE, line, function], {"continuationTrace": trace, "n": number})
                for line, trace, number in zip(anchors, traces, numbers)]
    return fixture, expected


def split_local_updates(source):
    function = "kotlin_split_local_updates"
    body = method_lines(source, function)
    labels = ("owner", "scalar increment", "scalar decrement", "custom increment", "custom decrement", "result")
    owner, plus, minus, custom_plus, custom_minus, result = (
        next(line for line, text in body if text.rstrip().endswith("// split local update " + label))
        for label in labels
    )
    fixture = {
        "anchors": [owner, minus, custom_plus, custom_minus, result],
        "step_after": [owner],
        "calls": [[function]],
        "results": ["10:11:10:20:21:20:21:idi"],
    }
    data = ((owner, 10, "", None, None), (plus, 10, "", None, None), (minus, 11, "", 11, None),
            (custom_plus, 10, "", 11, 10), (custom_minus, 10, "i", 11, 10), (result, 10, "idi", 11, 10))
    expected = [([STORE, line, function], {"number": number, "continuationTrace": trace, "grown": grown, "reduced": reduced})
                for line, number, trace, grown, reduced in data]
    return fixture, expected


def odd_divisors(source):
    function = "kotlin_odd_divisor_continuations"
    body = method_lines(source, function)
    markers = ("OddIntDivision", "OddLongRemainder", "OpaqueOddDivisor", "UnprovenOddDivisor")
    anchors = [next(i for i, line in body if f"continuation{kind}Scalar(selected +" in line) for kind in markers]
    results = [
        "30:47:56:85:4:1",
        "30:43:56:73:4:1",
        "30:47:56:73:4:1",
        "34:47:68:85:4:1",
        "30:47:68:85:4:0",
    ]
    fixture = {"anchors": anchors, "calls": [[function, str(i)] for i in range(len(results))], "results": results}
    # Only the two pure, provably nonzero selectors permit live caller refresh.
    expected = [([STORE, line, function], {"calls": calls, "delta": delta})
                for _ in results for line, calls, delta in zip(anchors, (1, 2, 2, 3), (7, 7, 2, 2))]
    return fixture, expected


def parity_divisors(source):
    function = "kotlin_parity_divisor_continuations"
    body = method_lines(source, function)
    anchors = [next(line for line, text in body if f"continuationParity{operation}Scalar(" in text)
               for operation in ("Quotient", "Remainder", "Product", "Opaque")]
    results = [
        "18:23:36:57:4:1:qrpo",
        "18:31:44:57:4:1:qrpo",
        "14:31:44:57:4:1:qrpo",
        "18:31:36:57:4:0:qrpo",
    ]
    fixture = {"anchors": anchors, "calls": [[function, str(mode)] for mode in range(len(results))], "results": results}
    # The effectful selector preserves normal execution and the earlier source snapshot,
    # even though the expression's bit pattern could otherwise prove a nonzero divisor.
    states = ((1, 7), (2, 7), (3, 7), (3, 2))
    expected = [([STORE, line, function], {"calls": calls, "delta": delta})
                for _ in results for line, (calls, delta) in zip(anchors, states, strict=True)]
    return fixture, expected


def forced_bit_divisors(source):
    function = "kotlin_forced_bit_divisor_continuations"
    body = method_lines(source, function)
    anchors = [next(line for line, text in body if f"continuationForcedBit{operation}Scalar(" in text)
               for operation in ("Quotient", "Remainder", "Widened", "Unproven", "Opaque")]
    results = [
        "18:23:36:57:74:5:0:qrwuo",
        "14:23:44:57:70:5:1:qrwuo",
        "18:23:36:57:74:5:1:qrwuo",
    ]
    fixture = {"anchors": anchors, "calls": [[function, str(mode)] for mode in range(len(results))], "results": results}
    # Outer values refresh for the three pure selectors with forced bits. A
    # masked shift may still permit zero and an opaque supplier may run user code.
    rows = (("q", 1, 7), ("qr", 2, 7), ("qrw", 3, 7), ("qrwu", 3, 2), ("qrwuo", 4, 2))
    expected = [([STORE, line, function], {"continuationTrace": trace, "calls": calls, "delta": delta})
                for _ in results for line, (trace, calls, delta) in zip(anchors, rows, strict=True)]
    return fixture, expected


def earlier_inline_callbacks(source):
    function = "kotlin_earlier_inline_callbacks"
    body = method_lines(source, function)
    forms = ("Direct", "Default", "Receiver", "Bridge", "Repeated", "Duplicate")
    anchors = [next(i for i, line in body if f"continuationEarlier{kind}Scalar(" in line) for kind in forms]
    direct, default, receiver, bridge, repeated, duplicate = anchors
    fixture = {
        "anchors": anchors,
        "calls": [[function]],
        "results": ["30:35:58:49:117:72:7:vadrwebttu"],
    }
    stops = (direct, default, receiver, bridge, repeated, repeated, duplicate)
    expected = [([STORE, line, function], {"delta": delta})
                for line, delta in zip(stops, (7, 7, 7, 7, 2, 2, 2))]
    return fixture, expected


def standard_inline_callbacks(source):
    function = "kotlin_standard_inline_callbacks"
    body = method_lines(source, function)
    forms = ("TakeIf", "TakeUnless", "Catching", "ReceiverCatching", "Repeat")
    anchors = [next(i for i, line in body if f"continuationStandard{kind}Scalar(" in line) for kind in forms]
    fixture = {
        "anchors": anchors,
        "calls": [[function]],
        "results": ["11:null:48:failure-45:27:6:rasbcxdtt"],
    }
    expected = [([STORE, line, function], {"delta": 7}) for line in [*anchors, anchors[-1]]]
    return fixture, expected


def custom_infix(source):
    function = "kotlin_custom_infix_continuations"
    explicit = "kotlin_explicit_infix_calls"
    positives = method_lines(source, function)
    negatives = method_lines(source, explicit)
    anchors = [next(i for i, line in lines if f'continuationRangeEnd("{tag}",' in line)
               for lines, tag in ((positives, "r"), (positives, "R"), (negatives, "y"), (negatives, "Y"))]
    fixture = {
        "anchors": anchors,
        "calls": [[function, False], [function, True], [explicit]],
        "results": ["disabled:", "13:-1:lrmLRn", "11:-1:xymXYn"],
    }
    expected = [([STORE, line, function], {"continuationTrace": trace, "observed": observed})
                for line, trace, observed in zip(anchors[:2], ("l", "lrmL"), (7, 13))]
    return fixture, expected


def grouped_infix(source):
    function = "kotlin_grouped_infix_continuations"
    body = method_lines(source, function)
    member = next(i for i, text in body if "member right" in text)
    opener = next(i for i, text in body if "extension opener" in text)
    interior = next(i for i, text in body if 'continuationRangeEnd("R", observed)' in text)
    explicit = next(i for i, text in body if "explicit grouped argument" in text)
    fixture = {"anchors": [member, opener, interior, explicit],
               "calls": [[function, False], [function, True]],
               "results": ["disabled:", "19:17:15:13:srmSRnxym"]}
    expected = [([STORE, member, function], {"continuationTrace": "s", "observed": 7}),
                ([STORE, opener, function], {"continuationTrace": "srmS", "observed": 9})]
    return fixture, expected


def member_when_contains_caller_frames(source, step=False):
    function = "kotlin_member_extension_when_membership"
    body = method_lines(source, function)
    declaration = next(i for i, text in enumerate(source, 1)
                       if "ContinuationExtensionMembership.contains(value: Int)" in text)
    included = next(i for i, text in body if "member when in" in text)
    excluded = next(i for i, text in body if "member when not in" in text)
    explicit = next(i for i, text in body if "val explicit =" in text)
    returned = next(i for i, text in body if 'return "$match:' in text)
    stacks, expected = [], []

    def stopped(caller, argument, trace):
        for line in ((declaration, declaration + 1) if step else (declaration + 1,)):
            stacks.append([6, STORE, line, "contains", STORE, caller, function])
            expected.append(([STORE, line, "contains"],
                             {"value": argument, "mode": None, "observed": None, "continuationTrace": trace}))

    for mode, branch, count in ((2, "A", 20), (8, "B", 23), (5, "C", 23)):
        stopped(included, mode, "sa")
        if mode != 2:
            stopped(excluded, mode, "sazb")
        prefix = ("saz" if mode == 2 else "sazbz") + branch + "x"
        stopped(explicit, 2, prefix)
        stacks.append([3, STORE, returned, function])
        expected.append(([STORE, returned, function],
                         {"value": None, "mode": mode, "observed": count, "continuationTrace": prefix + "z"}))
    return {
        "anchors": [declaration if step else declaration + 1, returned],
        "step_after": [declaration] if step else [],
        "calls": [[function, mode] for mode in (2, 8, 5)], "integer_arguments": True,
        "record_full_stack": True, "expected_full_stacks": stacks,
        "unique_locals": ["value", "mode", "observed"],
        "results": ["1:true:20:sazAxz", "2:true:23:sazbzBxz", "3:true:23:sazbzCxz"],
    }, expected


def member_extension_infix(source):
    function = "kotlin_member_extension_infix"
    body = method_lines(source, function)
    markers = ("member extension plain", "member extension opener", "member extension nested",
               "member extension dot control")
    anchors = [next(i for i, text in body if f"/* {marker} */" in text) for marker in markers]
    interior = next(i for i, text in body if 'continuationRangeEnd("R", 5L)' in text)
    fixture = {
        "anchors": [*anchors, interior],
        "calls": [[function, False], [function, True]],
        "results": ["disabled:", "13:15:44:16:14:alrmLRnstmxym"],
    }
    expected = [([STORE, line, function], {"continuationTrace": trace, "observed": observed})
                for line, trace, observed in zip(anchors[:3], ("al", "alrmL", "alrmLRns"), (7, 7, 11), strict=True)]
    return fixture, expected


def private_member_infix_frames(source, step=False):
    function = "kotlin_private_member_infix_frames"
    body = method_lines(source, function)
    lines = list(enumerate(source, 1))
    merge = next(i for i, text in lines if "ContinuationInfixValue.mergeMember(right: Long)" in text)
    shift = next(i for i, text in lines if "ContinuationInfixValue.`shift member`(right: Long)" in text)
    group = next(i for i, text in body if "private infix grouped" in text)
    caught = next(i for i, text in body if "check(failure.message ==" in text)
    explicit = next(i for i, text in body if "val explicit =" in text)
    returned = next(i for i, text in body if 'return "$first:' in text)
    stacks, expected = [], []

    def operator(declaration, name, caller, argument, trace):
        for line in ((declaration, declaration + 1) if step else (declaration + 1,)):
            stacks.append([6, STORE, line, name, STORE, caller, function])
            expected.append(([STORE, line, name],
                             {"mode": None, "right": argument, "observed": None, "continuationTrace": trace}))

    def resumed(line, mode, observed, trace):
        stacks.append([3, STORE, line, function])
        expected.append(([STORE, line, function],
                         {"mode": mode, "right": None, "observed": observed, "continuationTrace": trace}))

    for mode, prefix in ((1, "lrm"), (2, "lr!"), (3, "lrm!")):
        if mode != 2:
            operator(merge, "mergeMember", group, -99 if mode == 3 else 5, "lr")
            resumed(caught if mode == 3 else explicit, mode, 22, "lrm")
        operator(shift, "shift member", explicit, 2, prefix + "xy")
        resumed(returned, mode, 23, prefix + "xyn")
    return {
        "anchors": [merge, shift] if step else [merge + 1, shift + 1],
        "step_after": [merge, shift] if step else [], "out_after": [merge + 1, shift + 1],
        "calls": [[function, mode] for mode in (1, 2, 3)], "integer_arguments": True,
        "record_full_stack": True, "expected_full_stacks": stacks,
        "unique_locals": ["mode", "right", "observed"],
        "results": ["15:13:23:lrmxyn", "8:6:23:lr!xyn", "8:6:23:lrm!xyn"],
    }, expected


def private_member_infix_reused(source):
    function = "kotlin_member_extension_infix"
    body = method_lines(source, function)
    lines = list(enumerate(source, 1))
    merge = next(i + 1 for i, text in lines if "ContinuationInfixValue.mergeMember(right: Long)" in text)
    shift = next(i + 1 for i, text in lines if "ContinuationInfixValue.`shift member`(right: Long)" in text)
    rows = ((merge, "mergeMember", "member extension plain", 3, "alr"),
            (shift, "shift member", "member extension opener", 5, "alrmLR"),
            (merge, "mergeMember", "member extension nested", 14, "alrmLRnst"),
            (merge, "mergeMember", "val explicit =", 14, "alrmLRnstmxy"))
    stacks, expected = [], []
    for line, name, marker, argument, trace in rows:
        caller = next(i for i, text in body if marker in text)
        stacks.append([6, STORE, line, name, STORE, caller, function])
        expected.append(([STORE, line, name], {"right": argument, "observed": None, "continuationTrace": trace}))
    return {
        "anchors": [merge, shift], "calls": [[function, True]], "record_full_stack": True,
        "expected_full_stacks": stacks, "results": ["13:15:44:16:14:alrmLRnstmxym"],
    }, expected


def private_member_infix_negative(source):
    function = "kotlin_private_member_infix_negative"
    lines = list(enumerate(source, 1))
    merge = next(i for i, text in lines if "ContinuationInfixValue.mergeMember(right: Long)" in text)
    inlined = next(i for i, text in lines if "inline infix body" in text)
    resumed = next(i for i, text in lines if "private infix negative return" in text)
    return inline_member_operator_frame(source, function, [merge, merge + 1, inlined - 1, inlined, resumed],
                                        "inlineMerge", "12:8:fhi:m", "sum", 12, formals=(("right", 5),),
                                        before="fh", after="fhi")


def grouped_operator_receivers(source):
    function = "kotlin_grouped_operator_receivers"
    body = method_lines(source, function)
    markers = ("grouped receiver member", "grouped receiver extension", "grouped receiver get",
               "grouped receiver set", "explicit grouped receiver dot call")
    anchors = [next(i for i, line in body if f"/* {marker} */" in line) for marker in markers]
    interior = [next(i for i, line in body if f"run {{ observed += {delta}L;" in line) for delta in (4, 16)]
    fixture = {
        "anchors": [*anchors, *interior],
        "calls": [[function, False], [function, True]],
        "results": ["disabled:", "19:17:22:52:55:37:abmABnoigpjsuvg"],
    }
    expected = [([STORE, line, function], {"continuationTrace": trace, "observed": observed})
                for line, trace, observed in zip(anchors[:4], ("a", "abmA", "abmABno", "abmABnoigp"),
                                                 (7, 9, 13, 21), strict=True)]
    return fixture, expected


def assignment_setters(source):
    function = "kotlin_setter_continuations"
    explicit = "kotlin_explicit_indexed_set_call"
    stores = method_lines(source, function)
    controls = method_lines(source, explicit)
    anchors = [next(i for i, line in lines if f'continuationRangeEnd("{tag}",' in line)
               for lines, tag in ((stores, "v"), (stores, "V"), (stores, "q"), (controls, "Y"))]
    fixture = {
        "anchors": anchors,
        "calls": [[function, False], [function, True], [explicit]],
        "results": ["11:234:11:rvpRxyVsn", "17:234:11:rvpRxyVsnqp", "789:XYs"],
    }
    observed = (("r", 7), ("rvpRxy", 11))
    normal = [([STORE, line, function], {"continuationTrace": trace, "observed": value})
              for line, (trace, value) in zip(anchors, observed)]
    optional = ([STORE, anchors[2], function], {"continuationTrace": "rvpRxyVsn", "observed": 11})
    return fixture, [*normal, *normal, optional]


def commented_destructuring(source):
    function = "kotlin_commented_destructuring"
    explicit = "kotlin_explicit_destructuring_component"
    body = method_lines(source, function)
    source_line = next(i for i, line in body if 'continuationDestructuredSource("s")' in line)
    first = next(i for i, line in body if line.rstrip().endswith("*/ first,"))
    third = next(i for i, line in body if line.rstrip().endswith("*/ third,"))
    skipped = next(i for i, line in body if line.strip().startswith("_,"))
    control = next(i for i, line in method_lines(source, explicit) if "source.component2()" in line)
    fixture = {
        "anchors": [source_line, first, third, skipped, control],
        "calls": [[function, False], [function, True], [explicit]],
        "results": ["disabled:", "11:13:52:sac", "19:tx"],
    }
    expected = [([STORE, line, function], {"continuationTrace": trace, "observed": 41})
                for line, trace in ((source_line, ""), (first, "s"), (third, "sa"))]
    return fixture, expected


def composite_control_conditions(source):
    function = "kotlin_composite_control_conditions"
    explicit = "kotlin_explicit_boolean_operator_call"
    shadowed = "kotlin_shadowed_tail_control"
    body = method_lines(source, function)
    anchors = {tag: next(i for i, line in body if f'continuationBoolean("{tag}",' in line) for tag in "ijabwvde"}
    eager = next(i for i, line in method_lines(source, explicit) if 'continuationBoolean("y",' in line)
    tail = next(i for i, line in method_lines(source, shadowed) if "continuationTailInput(count)" in line)
    fixture = {
        "anchors": [*anchors.values(), eager, tail],
        "calls": [[function, False, True], [function, True, False], [function, True, True], [explicit], [shadowed]],
        "results": ["disabled:", "13:19:1:iawvDde", "11:17:2:ijIabwvWwDd", "false:xy", "91:S5"],
    }
    false_gate = [("i", "", 0), ("a", "i", 0), ("w", "ia", 0), ("v", "iaw", 0),
                  ("d", "iawvD", 1), ("e", "iawvDd", 1)]
    true_gate = [("i", "", 0), ("j", "i", 0), ("a", "ijI", 0), ("b", "ijIa", 0),
                 ("w", "ijIab", 0), ("v", "ijIabw", 0), ("w", "ijIabwvW", 1), ("d", "ijIabwvWwD", 2)]
    expected = [([STORE, anchors[tag], function], {"continuationTrace": trace, "count": count})
                for tag, trace, count in [*false_gate, *true_gate]]
    expected.append(([STORE, tail, shadowed], {"continuationTrace": "S", "count": 5}))
    return fixture, expected


def scoped_loop_tail(source):
    function = "kotlin_scoped_tail_locals"
    control = "kotlin_continue_tail_control"
    body = method_lines(source, function)
    tail = next(i for i, line in body if "continuationScopedTail(count, expected, total)" in line)
    outside = next(i for i, line in body if line.strip() == 'return "$count:$total:$continuationTrace"')
    skipped = next(i for i, line in method_lines(source, control) if "continuationScopedTail(total, 0L, total)" in line)
    fixture = {
        "anchors": [tail, outside, skipped],
        "calls": [[function, False], [function, True], [control]],
        "results": ["disabled:", "91:2:S11/7/1;S13/9/2;", "2:1/0/1;W9;2/0/2;"],
    }
    snapshots = [
        (tail, "S", 11, 7, 1),
        (tail, "S11/7/1;S", 13, 9, 2),
        (outside, "S11/7/1;S13/9/2;", 91, None, 2),
    ]
    expected = [([STORE, line, function], {"continuationTrace": trace, "count": count,
                                          "expected": bound, "total": total})
                for line, trace, count, bound, total in snapshots]
    return fixture, expected


def initialized_continue_tail(source):
    function = "kotlin_initialized_continue_tail"
    body = method_lines(source, function)
    tail = next(line for line, text in body if "continuationScopedTail(count, expected, total)" in text)
    outside = next(line for line, text in body if text.strip() == 'return "$count:$total:$continuationTrace"')
    fixture = {
        "anchors": [tail, outside],
        "calls": [[function, False], [function, True]],
        "results": ["disabled:", "91:2:C12/7/1;N13/9/2;"],
    }
    snapshots = (
        (tail, "C", 12, 7, 1),
        (tail, "C12/7/1;N", 13, 9, 2),
        (outside, "C12/7/1;N13/9/2;", 91, None, 2),
    )
    expected = [([STORE, line, function], {"continuationTrace": trace, "count": count,
                                          "expected": bound, "total": total})
                for line, trace, count, bound, total in snapshots]
    return fixture, expected


def late_initialized_tail(source):
    branch = "kotlin_late_initialized_tail"
    cleanup = "kotlin_finally_initialized_tail"
    unsafe = "kotlin_late_tail_continue_control"

    def locations(function):
        body = method_lines(source, function)
        tail = next(line for line, text in body if "continuationScopedTail(count, expected, total)" in text)
        outside = next(line for line, text in body if text.strip() == 'return "$count:$total:$continuationTrace"')
        return tail, outside

    branch_tail, branch_outside = locations(branch)
    cleanup_tail, cleanup_outside = locations(cleanup)
    skipped = next(line for line, text in method_lines(source, unsafe) if "continue can skip the late value" in text)
    fixture = {
        "anchors": [branch_tail, branch_outside, cleanup_tail, cleanup_outside, skipped],
        "calls": [[branch, False], [branch, True], [cleanup, False], [cleanup, True], [unsafe]],
        "results": ["disabled:", "91:2:C12/7/1;N14/9/2;", "disabled:", "93:2:KF16/5/1;TFN19/6/2;", "2:1/0/1;W9;2/0/2;"],
    }
    snapshots = (
        (branch, branch_tail, "C", 12, 7, 1),
        (branch, branch_tail, "C12/7/1;N", 14, 9, 2),
        (branch, branch_outside, "C12/7/1;N14/9/2;", 91, None, 2),
        (cleanup, cleanup_tail, "KF", 16, 5, 1),
        (cleanup, cleanup_tail, "KF16/5/1;TFN", 19, 6, 2),
        (cleanup, cleanup_outside, "KF16/5/1;TFN19/6/2;", 93, None, 2),
    )
    expected = [([STORE, line, function], {"continuationTrace": trace, "count": count,
                 "expected": value, "total": total, "waiting": None})
                for function, line, trace, count, value, total in snapshots]
    return fixture, expected


def when_subject_entry(source):
    function = "kotlin_when_subject_entry"
    body = method_lines(source, function)
    first, second, declared = [
        next(line for line, text in body if f'continuationWhenSubject("{tag}",' in text)
        for tag in "STU"
    ]
    outside = next(line for line, text in body if text.strip().startswith('return "$first:'))
    first_arm, rejected_label, declared_arm, same_line_arm = [
        line for line, text in body if text.lstrip().startswith(("2L ->", "5L ->"))
    ]
    fixture = {
        "anchors": [first, first_arm, second, rejected_label, declared, declared_arm, same_line_arm, outside],
        "calls": [[function, False], [function, True]],
        "results": ["disabled:", "10:20:30:40:5:SATBUV"],
    }
    snapshots = (
        (first, "", 2, None), (first_arm, "S", 2, None),
        (second, "SA", 5, None), (rejected_label, "SAT", 5, None),
        (declared, "SATB", 5, None), (declared_arm, "SATBU", 5, 5),
        (same_line_arm, "SATBUV", 5, None), (outside, "SATBUV", 5, None),
    )
    expected = [([STORE, line, function], {"continuationTrace": trace, "count": count, "measured": measured})
                for line, trace, count, measured in snapshots]
    return fixture, expected


def when_dynamic_labels(source):
    function = "kotlin_when_dynamic_labels"
    ieee = "kotlin_when_ieee_labels"
    body = method_lines(source, function)
    ieee_body = method_lines(source, ieee)
    markers = ("first value", "second value", "range", "negated range", "simple value", "temporary range")
    anchors = {tag: next(line for line, text in body if f"/* {name} label */" in text)
               for tag, name in zip("abrncd", markers, strict=True)}
    points = {tag: next(line for line, text in ieee_body if f"/* {name} label */" in text)
              for tag, name in (("z", "zero"), ("n", "nan"))}
    fixture = {
        "anchors": [*anchors.values(), *points.values()],
        "calls": [[function, mode] for mode in (1, 2, 3, 5, 8)] + [[ieee, 1], [ieee, 2]],
        "integer_arguments": True,
        "results": [
            "listed:other:13:satcd",
            "listed:two:11:sabtc",
            "range:inside:19:sabrtcd",
            "fallback:inside:23:sabrntcd",
            "outside:other:23:sabrntcd",
            "zero:5:sz", "other:7:szn",
        ],
    }
    expected = []
    labels = (
        (1, "satcd", "acd"),
        (2, "sabtc", "abc"),
        (3, "sabrtcd", "abrcd"),
        (5, "sabrntcd", "abrncd"),
        (8, "sabrntcd", "abrncd"),
    )
    for selected, effects, evaluated in labels:
        for tag in evaluated:
            trace = effects[:effects.index(tag)]
            observed = 1 + sum(4 if effect in "rnd" else 2 for effect in trace)
            expected.append(([STORE, anchors[tag], function], {
                "continuationTrace": trace, "observed": observed, "selected": selected if tag in "abrn" else None,
            }))
    for labels in ("z", "zn"):
        for index, tag in enumerate(labels):
            expected.append(([STORE, points[tag], ieee], {
                "continuationTrace": "s" + labels[:index], "observed": 3 + 2 * index, "selected": None,
            }))
    return fixture, expected


def when_grouped_subject(source):
    function = "kotlin_when_grouped_subject"
    body = method_lines(source, function)
    first, second, inline = [
        next(line for line, text in body if f'continuationWhenSubject("{tag}",' in text)
        for tag in "STU"
    ]
    outside = next(line for line, text in body if text.strip().startswith('return "$first:'))
    first_arm, rejected_label, inline_arm = [
        line for line, text in body if text.lstrip().startswith(("2L ->", "5L ->"))
    ]
    open_group = next(line for line, text in body if text.strip() == "(")
    close_group = next(line for line, text in body if text.strip() == ")")
    fixture = {
        "anchors": [first, first_arm, open_group, second, close_group, rejected_label, inline, inline_arm, outside],
        "calls": [[function, False], [function, True]],
        "results": ["disabled:", "10:20:30:5:SATBU"],
    }
    snapshots = (
        (first, "", 2), (first_arm, "S", 2), (second, "SA", 5),
        (rejected_label, "SAT", 5), (inline, "SATB", 5), (inline_arm, "SATBU", 5), (outside, "SATBU", 5),
    )
    expected = [([STORE, line, function], {"continuationTrace": trace, "count": count})
                for line, trace, count in snapshots]
    return fixture, expected


def when_bound_continuation(source, *, typed=False):
    function = "kotlin_when_typed_continuation" if typed else "kotlin_when_bound_continuation"
    body = method_lines(source, function)
    first, second, selected = [
        next(line for line, text in body if f'continuationWhenSubject("{tag}",' in text)
        for tag in "STB"
    ]
    first_label, second_label = [line for line, text in body if text.lstrip().startswith("5L ->")]
    binding_text = "val measured:" if typed else "val measured = ("
    binding_header = next(line for line, text in body if text.strip() == binding_text)
    type_lines = [line for line, text in body if typed and text.strip() == "kotlin.Long = ("]
    group_close = next(line for line, text in body if text.strip() == ")")
    outside = next(line for line, text in body if text.strip().startswith('return "$first:'))
    fixture = {
        "anchors": [first, first_label, binding_header, *type_lines, second, group_close, second_label, selected, outside],
        "calls": [[function, False], [function, True]],
        "results": ["disabled:", "10:20:3:SATB"],
    }
    snapshots = (
        (first, "", 2), (first_label, "S", 5), (second, "SA", 3),
        (second_label, "SAT", 7), (selected, "SAT", 7), (outside, "SATB", 3),
    )
    expected = [([STORE, line, function], {"continuationTrace": trace, "measured": measured})
                for line, trace, measured in snapshots]
    return fixture, expected


def when_typed_continuation(source):
    return when_bound_continuation(source, typed=True)


def when_parameterized_continuation(source):
    function = "kotlin_when_parameterized_continuation"
    body = method_lines(source, function)
    first = next(line for line, text in body if 'continuationWhenSubject("S",' in text)
    second = next(line for line, text in body if 'continuationNestedWhenSubject("T",' in text)
    selected = next(line for line, text in body if 'continuationWhenSubject("B",' in text)
    first_label = next(line for line, text in body if text.lstrip().startswith("5L ->"))
    second_label = next(line for line, text in body if text.lstrip().startswith("null ->"))
    outside = next(line for line, text in body if text.strip().startswith('return "$first:'))
    non_expressions = [line for line, text in body if text.strip() in {
        "val measured:", "Long? = (", "kotlin.collections.List<", "List<Long?>?", ">? = (", ")",
    }]
    fixture = {
        "anchors": sorted([first, first_label, second, second_label, selected, outside, *non_expressions]),
        "calls": [[function, False], [function, True]],
        "results": ["disabled:", "10:20:3:SATB"],
    }
    snapshots = (
        (first, "", 2), (first_label, "S", 5), (second, "SA", 3),
        (selected, "SAT", [[7]]), (outside, "SATB", 3),
    )
    expected = [([STORE, line, function], {"continuationTrace": trace, "measured": measured})
                for line, trace, measured in snapshots]
    return fixture, expected


def when_callable_projected_continuation(source):
    function = "kotlin_when_callable_projected_continuation"
    body = method_lines(source, function)
    first, second, third, returned = [
        next(line for line, text in body if marker in text)
        for marker in ("Callable subject", "Projected subject", "Star-projected subject", 'return "$first:')
    ]
    non_expressions = [line for line, text in body if text.strip() in {
        "val number:", "val projected:", "((text: String) -> Long)? = (",
        "MutableList<out Number> = (", "MutableList<*> = (", ")",
    }]
    fixture = {
        "anchors": sorted([first, second, third, returned, *non_expressions]),
        "calls": [[function, False], [function, True]],
        "results": ["disabled:", "7:10:1:2:ABC"],
    }
    snapshots = ((first, ""), (second, "A"), (third, "AB"), (returned, "ABC"))
    expected = [([STORE, line, function], {"continuationTrace": trace, "number": 2})
                for line, trace in snapshots]
    return fixture, expected


def commented_inline_entries(source):
    function = "kotlin_commented_inline_entries"
    body = method_lines(source, function)
    anchors = [next(i for i, line in body if marker in line)
               for marker in ("earlier argument has already run", "named lambda still begins",
                              "parameter shadows the caller", "helper can invoke this more than once")]
    fixture = {
        "anchors": anchors,
        "calls": [[function, False], [function, True]],
        "results": ["disabled:", "18:44:101:291:129:abcdsteff"],
    }
    expected = [([STORE, line, function], {"continuationTrace": trace, "count": count})
                for line, trace, count in zip(anchors, ("a", "abc"), (3, 15))]
    return fixture, expected


def nullable_inline_scope(source):
    function = "kotlin_nullable_inline_continuations"
    control = "kotlin_nullable_inline_shadow_control"
    body = method_lines(source, function)
    entry = next(i for i, line in body if "receiver effects precede" in line)
    scalar = next(i for i, line in body if "continuationNullableInlineValue(value + count + delta)" in line)
    fallback = next(i for i, line in body if "null fallback sees" in line)
    shadow = next(i for i, line in method_lines(source, control) if "parameter shadows the caller" in line)
    fixture = {
        "anchors": [entry, scalar, fallback, shadow],
        "calls": [[function, False], [function, True], [control]],
        "results": ["103:3:rf", "34:7:rb", "23:7:st"],
    }
    snapshots = [(fallback, "r", 3, None), (entry, "r", 3, None), (scalar, "rb", 7, 5)]
    expected = [([STORE, line, function], {"continuationTrace": trace, "count": count, "delta": delta})
                for line, trace, count, delta in snapshots]
    return fixture, expected


def reordered_inline_scope(source):
    function = "kotlin_reordered_inline_locals"
    control = "kotlin_reordered_inline_shadow_control"
    body = method_lines(source, function)
    entry = next(i for i, line in body if "Authored named callback" in line)
    declaration = next(i for i, line in body if "var delta = 2L" in line)
    list_call = next(i for i, line in body if line.strip() == "listOf(")
    scalar = next(i for i, line in body if "continuationReorderedScalar(count + delta + selected)" in line)
    shadow = next(i for i, line in method_lines(source, control) if "parameter binds the caller scalar" in line)
    fixture = {
        "anchors": [entry, scalar, shadow],
        "step_after": [entry, declaration],
        "calls": [[function], [control]],
        "results": ["27:15:lfb", "71:16:mns"],
    }
    snapshots = [(entry, "lf", 7, None, None), (declaration, "lf", 7, None, 3),
                 (list_call, "lf", 7, 2, 3), (scalar, "lfb", 15, 6, 3)]
    expected = [([STORE, line, function],
                 {"continuationTrace": trace, "count": count, "delta": delta, "selected": selected})
                for line, trace, count, delta, selected in snapshots]
    return fixture, expected


def when_inline_scope(source):
    temporary = "kotlin_when_inline_subject"
    authored = "kotlin_when_inline_bound_subject"
    shadowed = "kotlin_when_inline_shadowed_subject"

    def operands(function):
        return [i for i, line in method_lines(source, function) if "continuationWhenScalar(" in line]

    zero, other = operands(temporary)
    bound_zero, bound_other = operands(authored)
    shadow, outside = operands(shadowed)
    fixture = {
        "anchors": [zero, other, bound_zero, bound_other, shadow, outside],
        "calls": [[temporary, 0], [temporary, 1], [authored, 0], [authored, 4], [shadowed]],
        "integer_arguments": True,
        "results": ["7:7:sz", "11:11:se", "5:5:sa", "9:5:sb", "0:72:sx"],
    }
    snapshots = [
        (temporary, zero, "sz", 7, None),
        (temporary, other, "se", 11, None),
        (authored, bound_zero, "sa", None, 0),
        (authored, bound_other, "sb", None, 4),
        (shadowed, shadow, "sx", 0, None),
        (shadowed, outside, "sx", 72, None),
    ]
    expected = [([STORE, line, function], {"continuationTrace": trace, "count": count, "chosen": chosen})
                for function, line, trace, count, chosen in snapshots]
    return fixture, expected


def cross_width_divisors(source):
    function = "kotlin_cross_width_divisor_continuations"
    body = method_lines(source, function)
    anchors = [next(i for i, line in body if f"continuationWide{kind}Scalar(" in line)
               for kind in ("Quotient", "Remainder", "Narrowing")]
    results = ["18:23:36:3:qrn", "14:31:44:3:qrn", "14:23:36:3:qrn", "18:31:44:3:qrn"]
    fixture = {"anchors": anchors, "calls": [[function, str(i)] for i in range(len(results))], "results": results}
    # Narrowing can produce zero, so the third stop keeps the prior statement snapshot.
    snapshots = (("q", 1, 7), ("qr", 2, 7), ("qrn", 2, 2))
    expected = [([STORE, line, function], {"continuationTrace": trace, "calls": calls, "delta": delta})
                for _ in results for line, (trace, calls, delta) in zip(anchors, snapshots)]
    return fixture, expected


def bounded_arithmetic_divisors(source):
    function = "kotlin_bounded_arithmetic_divisor_continuations"
    body = method_lines(source, function)
    markers = ("bounded sum stop", "bounded difference stop", "wrapping sum control")
    anchors = [next(i for i, line in body if line.rstrip().endswith(f"// {marker}")) for marker in markers]
    fixture = {
        "anchors": anchors,
        "calls": [[function, bits] for bits in (0, 6, -1)],
        "integer_arguments": True,
        "results": ["48:69:130:3:sdc", "28:89:130:3:sdc", "28:89:130:3:sdc"],
    }
    snapshots = (("s", 1, 7), ("sd", 2, 7), ("sdc", 2, 2))
    expected = [([STORE, line, function], {"continuationTrace": trace, "calls": calls, "delta": delta})
                for _ in fixture["calls"] for line, (trace, calls, delta) in zip(anchors, snapshots)]
    return fixture, expected


def rotated_divisors(source):
    function = "kotlin_rotated_divisor_continuations"
    body = method_lines(source, function)
    markers = ("quotient stop", "remainder stop", "zero control", "opaque control")
    anchors = [next(i for i, line in body if line.rstrip().endswith(f"// rotation {marker}")) for marker in markers]
    modes = ((0, 0, "48:69:130:171:0:4:qrco"),
             (2, 1, "48:89:110:171:1:4:qrcpo"),
             (-1, -1, "28:69:130:171:1:4:qrcpo"),
             (0, 95, "28:89:130:171:0:4:qrco"),
             (1, 64, "48:69:110:151:1:4:qrcpo"))
    fixture = {
        "anchors": anchors,
        "calls": [[function, bits, distance] for bits, distance, _ in modes],
        "integer_arguments": True,
        "results": [result for _, _, result in modes],
    }
    expected = []
    for bits, _, _ in modes:
        trace = "qrcpo" if bits else "qrco"
        snapshots = (("q", 1, 7), ("qr", 2, 7), ("qrc", 2, 2), (trace, 3, 2))
        expected.extend(
            ([STORE, line, function], {"continuationTrace": side_effects, "calls": calls, "delta": delta})
            for line, (side_effects, calls, delta) in zip(anchors, snapshots))
    return fixture, expected


def wrap_and_product_divisors(source):
    function = "kotlin_wrap_and_product_divisor_continuations"
    body = method_lines(source, function)
    markers = ("certain wrap stop", "bounded product stop", "wrapping product control")
    anchors = [next(i for i, line in body if line.rstrip().endswith(f"// {marker}")) for marker in markers]
    fixture = {
        "anchors": anchors,
        "calls": [[function, bits] for bits in (0, 1, 6, -1)],
        "integer_arguments": True,
        "results": ["48:69:130:3:spc", "48:89:130:3:spc", "28:69:130:3:spc", "28:89:110:3:spc"],
    }
    snapshots = (("s", 1, 7), ("sp", 2, 7), ("spc", 2, 2))
    expected = [([STORE, line, function], {"continuationTrace": trace, "calls": calls, "delta": delta})
                for _ in fixture["calls"] for line, (trace, calls, delta) in zip(anchors, snapshots)]
    return fixture, expected


def inline_fallback_locals(source):
    function = "kotlin_inline_fallback_locals"
    body = method_lines(source, function)
    shadow = "kotlin_inline_fallback_shadow"
    shadow_body = method_lines(source, shadow)
    shadow_anchors = [next(i for i, text in shadow_body if text.rstrip().endswith(f"// {marker}"))
                      for marker in ("shadowed fallback local", "restored fallback local")]
    markers = ("list empty fallback", "array empty fallback", "blank text fallback", "map empty fallback",
               "map read fallback", "map update fallback", "list index fallback", "array index fallback",
               "text index fallback", "after inline fallbacks")
    anchors = [next(i for i, line in body if line.rstrip().endswith(f"// {marker}")) for marker in markers]
    fixture = {
        "anchors": anchors + shadow_anchors,
        "calls": [[function, mode] for mode in range(3)] + [[shadow, 1]],
        "integer_arguments": True,
        "results": [
            "5:7:9:11:13:15:15:16:18:L:9:labmrpijt",
            "11:12:X:null:9:11:11:11:12:X:2:rp",
            "11:12:X:13:13:13:13:11:12:X:0:",
            "7:100:s",
        ],
    }
    expected = []
    for tags in ("labmrpijt", "rp", ""):
        for calls, tag in enumerate(tags, 1):
            index = "labmrpijt".index(tag)
            expected.append(([STORE, anchors[index], function], {
                "continuationTrace": tags[:calls], "calls": calls, "delta": 3,
                "at": -1 if index >= 6 else None,
            }))
        expected.append(([STORE, anchors[-1], function], {
            "continuationTrace": tags, "calls": len(tags), "delta": None, "at": None,
        }))
    expected.extend(([STORE, line, shadow], {
        "continuationTrace": "s", "calls": None, "delta": delta, "at": None,
    }) for line, delta in zip(shadow_anchors, (3, 100)))
    return fixture, expected


def inline_extrema_locals(source):
    function = "kotlin_inline_extrema_locals"
    body = method_lines(source, function)
    markers = ("iterable extremum selector", "array extremum selector", "sequence extremum selector",
               "map extremum selector", "after extrema selectors")
    anchors = [next(i for i, line in body if line.rstrip().endswith(f"// {marker}")) for marker in markers]
    fixture = {
        "anchors": anchors, "calls": [[function, mode] for mode in range(3)], "integer_arguments": True,
        "results": [],
    }
    expected = []
    for numbers in ((3, 1, 3), (2,), ()):
        trace = ""
        calls = 0
        for index, marker in enumerate("lasm"):
            if len(numbers) < 2 and marker in "ls":
                continue
            for position, item in enumerate(numbers):
                calls += 1
                key = f"k{position}" if marker == "m" else None
                trace += f"{marker}{key}={item};" if key is not None else f"{marker}{item};"
                expected.append(([STORE, anchors[index], function], {
                    "continuationTrace": trace, "calls": calls, "delta": index + 3, "item": item, "key": key,
                }))
        expected.append(([STORE, anchors[-1], function], {
            "continuationTrace": trace, "calls": calls, "delta": None, "item": None, "key": None,
        }))
        low, high = (min(numbers), max(numbers)) if numbers else ("null", "null")
        fixture["results"].append(f"{high}:{low}:{low}:{high}:{calls}:{trace}")
    return fixture, expected


def inline_computed_callback_locals(source):
    function = "kotlin_inline_computed_callback_locals"
    body = method_lines(source, function)
    markers = tuple(f"computed callback {kind}" for kind in ("direct", "relay", "binding", "choice", "opaque"))
    markers += ("after computed callbacks",)
    anchors = [next(i for i, line in body if line.rstrip().endswith(f"// {marker}")) for marker in markers]
    fixture = {
        "anchors": anchors, "calls": [[function, mode] for mode in range(2)], "integer_arguments": True,
        "results": ["74:71:18:15:46:5:drbcso", "10:71:26:25:46:5:drbcso"],
    }
    expected = []
    for _ in fixture["calls"]:
        snapshots = (("d", 1, 7), ("dr", 2, 7), ("drb", 3, 7), ("drbc", 4, 7),
                     ("drbcso", 4, 2), ("drbcso", 5, None))
        expected.extend(([STORE, line, function], {"continuationTrace": trace, "calls": calls, "delta": delta})
                        for line, (trace, calls, delta) in zip(anchors, snapshots))
    return fixture, expected


def crossinline_callback_locals(source):
    function = "kotlin_crossinline_callback_locals"
    body = method_lines(source, function)
    markers = tuple(f"crossinline {kind} callback" for kind in ("direct", "relay", "deferred", "repeated"))
    markers += ("after crossinline callbacks",)
    anchors = [next(i for i, line in body if line.rstrip().endswith(f"// {marker}")) for marker in markers]
    fixture = {"anchors": anchors, "calls": [[function]], "results": ["26:31:36:91:5:dr:drlee"]}
    snapshot = (("d", 1, 7), ("dr", 2, 7), ("drl", 2, 2), ("drle", 3, 2),
                ("drlee", 4, 2), ("drlee", 5, None))
    lines = anchors[:4] + anchors[3:]
    expected = [([STORE, line, function], {"continuationTrace": trace, "calls": calls, "delta": delta})
                for line, (trace, calls, delta) in zip(lines, snapshot)]
    return fixture, expected


def inline_derived_binding_locals(source):
    function = "kotlin_inline_derived_binding_locals"
    body = method_lines(source, function)
    markers = ("derived binding quotient", "derived binding branch", "derived binding mutable", "after derived bindings")
    anchors = [next(i for i, line in body if line.rstrip().endswith(f"// {marker}")) for marker in markers]
    fixture = {
        "anchors": anchors, "calls": [[function, bits] for bits in (0, 2, 5)], "integer_arguments": True,
        "results": ["26:33:34:3:qbm", "24:29:18:3:qbm", "36:43:22:3:qbm"],
    }
    snapshots = (("q", 1, 7), ("qb", 2, 7), ("qbm", 2, 2), ("qbm", 3, None))
    expected = [([STORE, line, function], {"continuationTrace": trace, "calls": calls, "delta": delta})
                for _ in fixture["calls"] for line, (trace, calls, delta) in zip(anchors, snapshots)]
    return fixture, expected


def inline_try_callback_locals(source):
    function = "kotlin_inline_try_callback_locals"
    body = method_lines(source, function)
    markers = ("try inline direct", "try inline relay", "try inline retry control", "after try inline callbacks")
    anchors = [next(i for i, line in body if line.rstrip().endswith(f"// {marker}")) for marker in markers]
    fixture = {
        "anchors": anchors, "calls": [[function, mode] for mode in range(3)], "integer_arguments": True,
        "results": ["36:39:24:3:drn7;", "19:23:27:4:drn7;n8;", "36:29:24:3:drn7;"],
    }
    expected = []
    for mode in range(3):
        rows = [(0, "d", 1, 7), (1, "dr", 2, 7), (2, "drn7;", 2, 2)]
        if mode == 1:
            rows += [(2, "drn7;n8;", 3, 2), (3, "drn7;n8;", 4, None)]
        else:
            rows.append((3, "drn7;", 3, None))
        expected += [([STORE, anchors[index], function], {"continuationTrace": trace, "calls": calls, "delta": delta})
                     for index, trace, calls, delta in rows]
    return fixture, expected


def inline_nullable_callback_locals(source):
    function = "kotlin_inline_nullable_callback_locals"
    body = method_lines(source, function)
    markers = ("nullable inline direct", "nullable inline relay", "nullable inline supplier control",
               "after nullable inline callbacks")
    anchors = [next(i for i, line in body if line.rstrip().endswith(f"// {marker}")) for marker in markers]
    fixture = {
        "anchors": anchors, "calls": [[function, mode] for mode in range(2)], "integer_arguments": True,
        "results": ["18:17:20:3:abc", "26:35:44:3:absc"],
    }
    expected = []
    for trace, values in (("abc", (5, 4, 5)), ("absc", (9, 13, 17))):
        rows = (("a", 1, 7), ("ab", 2, 7), (trace, 2, 2), (trace, 3, None))
        expected += [([STORE, line, function], {"continuationTrace": prefix, "calls": calls, "delta": delta,
                                              "selected": values[index] if index < len(values) else None})
                     for index, (line, (prefix, calls, delta)) in enumerate(zip(anchors, rows))]
    return fixture, expected


def inline_typed_scalar_locals(source):
    function = "kotlin_inline_typed_scalar_locals"
    body = method_lines(source, function)
    markers = ("directly refreshed scalar locals", "inline refreshed scalar locals", "after typed scalar locals")
    anchors = [next(i for i, line in body if line.rstrip().endswith(f"// {marker}")) for marker in markers]
    fixture = {
        "anchors": anchors, "calls": [[function, mode] for mode in range(2)], "integer_arguments": True,
        "results": ["13:7null:null:Ω:null:2.5:雪:-4:-300:dm", "13:73.5:β:Ω:雪:2.5:雪:-4:-300:dm"],
        "present_locals": {anchors[0]: ["text"], anchors[1]: ["text", "sample", "inner", "suffix"]},
    }
    expected = []
    for text, sample, suffix in ((None, None, None), ("雪", 3.5, "β")):
        common = {"text": text, "weight": 2.5, "glyph": "雪", "narrow": -4, "near": -300}
        for index, trace in enumerate(("d", "dm", "dm")):
            values = {"sample": sample, "inner": sample, "suffix": suffix, "symbol": "Ω"} if index == 1 else {
                "sample": None, "inner": None, "suffix": None, "symbol": None,
            }
            expected.append(([STORE, anchors[index], function], {"continuationTrace": trace, **common, **values}))
    return fixture, expected


def immutable_callback_step(source):
    function = "kotlin_immutable_callback_step"
    body = method_lines(source, function)
    inner = next(i for i, line in body if line.rstrip().endswith("// immutable grouped operand"))
    outer = next(i for i, line in body if line.rstrip().endswith("// step out of immutable callback"))
    fixture = {
        "anchors": [inner], "step_after": [inner],
        "calls": [[function, mode] for mode in (0, 2)], "integer_arguments": True,
        "results": ["32:31:v", "40:33:v"],
        "present_locals": {inner: ["argument", "token", "prefix", "offset"], outer: ["prefix"]},
    }
    expected = []
    for mode in (0, 2):
        token = mode + 7
        expected.extend((
            ([STORE, inner, function], {
                "continuationTrace": "v", "argument": mode, "token": token, "prefix": token * 2, "offset": token + 3,
            }),
            ([STORE, outer, function], {
                "continuationTrace": "v", "argument": None, "token": None, "prefix": 31, "offset": None,
            }),
        ))
    return fixture, expected


def selected_authored_callback_locals(source):
    function = "kotlin_inline_selected_authored_callbacks"
    body = method_lines(source, function)
    markers = ("authored selected left", "authored selected right", "authored both left", "authored both right",
               "after authored selected callbacks")
    anchors = [next(i for i, line in body if line.rstrip().endswith(f"// {marker}")) for marker in markers]
    fixture = {
        "anchors": anchors, "calls": [[function, mode] for mode in range(2)], "integer_arguments": True,
        "results": ["32:91:3:axy", "24:91:3:bxy"],
    }
    expected = []
    for chosen, trace, value in ((0, "a", 12), (1, "b", 8)):
        rows = ((chosen, trace, 1, 7, value), (2, trace + "x", 1, 2, 17),
                (3, trace + "xy", 2, 2, 19), (4, trace + "xy", 3, None, None))
        expected.extend(([STORE, anchors[i], function], {
            "continuationTrace": path, "calls": calls, "delta": delta, "selected": selected,
        }) for i, path, calls, delta, selected in rows)
    return fixture, expected


def nested_authored_callback_locals(source):
    function = "kotlin_inline_nested_authored_callbacks"
    body = method_lines(source, function)
    markers = ("nested authored left", "nested authored right", "nested authored control left",
               "nested authored control right", "after nested authored callbacks")
    anchors = [next(i for i, line in body if line.rstrip().endswith(f"// {marker}")) for marker in markers]
    fixture = {
        "anchors": anchors, "calls": [[function, mode] for mode in (-1, 0, 1)], "integer_arguments": True,
        "results": ["38:31:2:ax", "64:65:3:bxy", "52:65:3:axy"],
    }
    expected = []
    for mode, chosen, trace, value in ((-1, 0, "a", 15), (0, 1, "b", 28), (1, 0, "a", 22)):
        rows = [(chosen, trace, 1, 7, value), (2, trace + "x", 1, 2, 11)]
        if mode >= 0:
            rows.extend(((3, trace + "xy", 2, 2, 12), (4, trace + "xy", 3, None, None)))
        else:
            rows.append((4, trace + "x", 2, None, None))
        expected.extend(([STORE, anchors[i], function], {
            "continuationTrace": path, "calls": calls, "delta": delta, "selected": selected,
        }) for i, path, calls, delta, selected in rows)
    return fixture, expected


def subject_selected_callback_locals(source):
    function = "kotlin_inline_subject_selected_callbacks"
    body = method_lines(source, function)
    markers = ("subject selection left", "subject selection right", "impure subject selection left",
               "impure subject selection right", "after subject selection")
    anchors = [next(i for i, line in body if line.rstrip().endswith(f"// {marker}")) for marker in markers]
    fixture = {
        "anchors": anchors, "calls": [[function, mode] for mode in (-2, -1, 1, 4)], "integer_arguments": True,
        "results": ["20:31:2:1:ax", "22:31:2:1:ax", "46:33:2:1:by", "94:31:2:1:ax"],
    }
    expected = []
    for chosen, trace, argument in ((0, "a", 6), (0, "a", 7), (1, "b", 19), (0, "a", 43)):
        control = (2, "x", 11) if chosen == 0 else (3, "y", 12)
        rows = (
            (chosen, trace, 1, 7, argument),
            (control[0], trace + control[1], 1, 2, control[2]),
            (4, trace + control[1], 2, None, None),
        )
        expected.extend(([STORE, anchors[i], function], {
            "continuationTrace": path, "calls": calls, "delta": delta, "selected": selected,
        }) for i, path, calls, delta, selected in rows)
    return fixture, expected


def ordered_guard_argument_locals(source):
    function = "kotlin_inline_ordered_guard_argument"
    body = method_lines(source, function)
    markers = ("ordered guard live argument", "ordered guard fallback argument", "after ordered guard arguments")
    anchors = [next(i for i, line in body if line.rstrip().endswith(f"// {marker}")) for marker in markers]
    fixture = {
        "anchors": anchors, "calls": [[function, mode] for mode in range(3)], "integer_arguments": True,
        "results": ["26:27:2:pc", "20:21:2:pc", "24:-7:2:pc"],
    }
    expected = []
    for proven, control in ((9, 9), (6, 6), (8, -8)):
        rows = ((0, "p", 1, 7, proven), (1, "pc", 1, 2, control), (2, "pc", 2, None, None))
        expected.extend(([STORE, anchors[i], function], {
            "continuationTrace": path, "calls": calls, "delta": delta, "selected": selected,
        }) for i, path, calls, delta, selected in rows)
    return fixture, expected


def branch_guard_divisors(source):
    function = "kotlin_inline_branch_guard_divisor"
    body = method_lines(source, function)
    markers = ("branch guard live argument", "branch guard fallback argument", "after branch guard arguments")
    anchors = [next(i for i, line in body if line.rstrip().endswith(f"// {marker}")) for marker in markers]
    fixture = {
        "anchors": anchors, "calls": [[function, mode] for mode in range(3)], "integer_arguments": True,
        "results": ["26:27:2:pc", "20:21:2:pc", "24:21:2:pc"],
    }
    expected = []
    for proven, control in ((9, 9), (6, 6), (8, 6)):
        rows = ((0, "p", 1, 7, proven), (1, "pc", 1, 2, control), (2, "pc", 2, None, None))
        expected.extend(([STORE, anchors[i], function], {
            "continuationTrace": path, "calls": calls, "delta": delta, "selected": selected,
        }) for i, path, calls, delta, selected in rows)
    return fixture, expected


def relay_guard_divisors(source):
    function = "kotlin_inline_relay_guard_divisor"
    body = method_lines(source, function)
    markers = ("relay guard live argument", "relay guard fallback argument", "after relay guard arguments")
    anchors = [next(i for i, line in body if line.rstrip().endswith(f"// {marker}")) for marker in markers]
    fixture = {
        "anchors": anchors, "calls": [[function, mode] for mode in range(3)], "integer_arguments": True,
        "results": ["26:27:2:pc", "20:21:2:pc", "24:21:2:pc"],
    }
    expected = []
    for proven, control in ((9, 9), (6, 6), (8, 6)):
        rows = ((0, "p", 1, 7, proven), (1, "pc", 1, 2, control), (2, "pc", 2, None, None))
        expected.extend(([STORE, anchors[i], function], {
            "continuationTrace": path, "calls": calls, "delta": delta, "selected": selected,
        }) for i, path, calls, delta, selected in rows)
    return fixture, expected


def alias_guard_divisors(source):
    function = "kotlin_inline_alias_guard_divisor"
    body = method_lines(source, function)
    markers = ("alias guard live argument", "alias guard fallback argument", "after alias guard arguments")
    anchors = [next(i for i, line in body if line.rstrip().endswith(f"// {marker}")) for marker in markers]
    fixture = {
        "anchors": anchors, "calls": [[function, mode] for mode in range(3)], "integer_arguments": True,
        "results": ["26:27:2:pc", "20:21:2:pc", "24:21:2:pc"],
    }
    expected = []
    for proven, control in ((9, 9), (6, 6), (8, 6)):
        rows = ((0, "p", 1, 7, proven), (1, "pc", 1, 2, control), (2, "pc", 2, None, None))
        expected.extend(([STORE, anchors[i], function], {
            "continuationTrace": path, "calls": calls, "delta": delta, "selected": selected,
        }) for i, path, calls, delta, selected in rows)
    return fixture, expected


def subject_guard_divisors(source):
    function = "kotlin_inline_subject_guard_divisor"
    body = method_lines(source, function)
    markers = ("subject guard live argument", "subject guard fallback argument", "after subject guard arguments")
    anchors = [next(i for i, line in body if line.rstrip().endswith(f"// {marker}")) for marker in markers]
    fixture = {
        "anchors": anchors, "calls": [[function, mode] for mode in range(3)], "integer_arguments": True,
        "results": ["26:27:2:pc", "20:21:2:pc", "24:21:2:pc"],
    }
    expected = []
    for proven, control in ((9, 9), (6, 6), (8, 6)):
        rows = ((0, "p", 1, 7, proven), (1, "pc", 1, 2, control), (2, "pc", 2, None, None))
        expected.extend(([STORE, anchors[i], function], {
            "continuationTrace": path, "calls": calls, "delta": delta, "selected": selected,
        }) for i, path, calls, delta, selected in rows)
    return fixture, expected


def range_guard_divisors(source):
    function = "kotlin_inline_range_guard_divisor"
    body = method_lines(source, function)
    markers = ("range guard live argument", "range guard fallback argument", "after range guard arguments")
    anchors = [next(i for i, line in body if line.rstrip().endswith(f"// {marker}")) for marker in markers]
    fixture = {
        "anchors": anchors, "calls": [[function, mode] for mode in range(3)], "integer_arguments": True,
        "results": ["26:27:2:pc", "20:21:2:pc", "24:21:2:pc"],
    }
    expected = []
    for proven, control in ((9, 9), (6, 6), (8, 6)):
        rows = ((0, "p", 1, 7, proven), (1, "pc", 1, 2, control), (2, "pc", 2, None, None))
        expected.extend(([STORE, anchors[i], function], {
            "continuationTrace": path, "calls": calls, "delta": delta, "selected": selected,
        }) for i, path, calls, delta, selected in rows)
    return fixture, expected


def split_comparisons(source):
    primitive = "kotlin_split_comparisons"
    custom = "kotlin_split_custom_comparisons"
    primitive_source = method_lines(source, primitive)
    custom_source = method_lines(source, custom)
    primitive_anchors = [next(i for i, text in primitive_source if f'continuationTrace += "{tag}"' in text)
                         for tag in "rtv"]
    custom_anchors = [next(i for i, text in custom_source if f'probe("{tag}"' in text) for tag in "bd"]
    custom_anchors.append(next(i for i, text in custom_source if 'continuationTrace += "i"' in text))
    modes = (-1, 0, 8)
    results = (["true:false:true:127:lrstuv", "true:true:true:127:lrstuv",
                "false:false:true:127:lrstuv"] +
               ["false:true:true:31:abci", "false:true:true:31:abclei", "true:true:true:31:abcldei"])
    return_after_step = next(i for i, text in primitive_source if 'return "$ordered:' in text)
    expected = []
    for _ in modes:
        expected.extend(([STORE, line, primitive], {"continuationTrace": trace, "count": count})
                        for line, trace, count in zip([*primitive_anchors, return_after_step],
                                                      ("l", "lrs", "lrstu", "lrstuv"), (3, 15, 63, 127)))
    for before_equal, before_identity in (("abc", "abc"), ("abcl", "abcle"), ("abcl", "abclde")):
        expected.extend(([STORE, line, custom], {"continuationTrace": trace, "count": count})
                        for line, trace, count in zip(custom_anchors, ("a", before_equal, before_identity), (3, 7, 15)))
    fixture = {"anchors": primitive_anchors + custom_anchors,
               "step_after": primitive_anchors[-1:],
               "calls": [[name, mode] for name in (primitive, custom) for mode in modes],
               "integer_arguments": True, "results": results}
    return fixture, expected


def member_extension_ordering(source):
    function = "kotlin_member_extension_ordering"
    body = method_lines(source, function)
    markers = ("member less", "member at most", "member greater", "member at least", "member ordering dot control")
    anchors = [next(i for i, text in body if f"/* {marker} */" in text) for marker in markers]
    interior = next(i for i, text in body if 'operand("h", 8L, 128L)' in text)
    fixture = {
        "anchors": [*anchors, interior],
        "calls": [[function, False], [function, True]],
        "results": ["disabled:", "true:true:true:false:1:1023:abmcdmefmghmxym"],
    }
    traces = ("a", "abmc", "abmcdme", "abmcdmefmg")
    expected = [([STORE, line, function], {"continuationTrace": trace, "count": count})
                for line, trace, count in zip(anchors[:4], traces, (1, 7, 31, 127), strict=True)]
    return fixture, expected


def private_member_object_comparison_frames(source, step=False):
    function = "kotlin_private_member_object_comparison"
    caller = method_lines(source, function)
    lines = list(enumerate(source, 1))
    declaration = next(i for i, text in lines if "MemberOrdering.compareTo(other: MemberOrdering)" in text)
    read = next(i for i, text in lines if "author reads the value" in text)
    statement = next(i for i, text in lines if "object comparison body" in text)
    group = next(i for i, text in caller if "private comparison grouped" in text)
    caught = next(i for i, text in caller if "check(failure.message ==" in text)
    explicit = next(i for i, text in caller if "val explicit =" in text)
    returned = next(i for i, text in caller if 'return "$ordered:' in text)
    stacks, expected = [], []

    def operator(caller_line, argument, trace):
        for line in ((declaration, read, statement) if step else (statement,)):
            stacks.append([6, STORE, line, "compareTo", STORE, caller_line, function])
            expected.append(([STORE, line, "compareTo"],
                             {"other": "<not available>", "inspected": argument if line == statement else None,
                              "mode": None, "observed": None, "continuationTrace": trace}))

    def resumed(line, mode, observed, trace):
        stacks.append([3, STORE, line, function])
        expected.append(([STORE, line, function],
                         {"other": None, "inspected": None, "mode": mode,
                          "observed": observed, "continuationTrace": trace}))

    for mode, prefix in ((1, "lrm"), (2, "lr!"), (3, "lrm!")):
        if mode != 2:
            operator(group, -99 if mode == 3 else 5, "lr")
            resumed(caught if mode == 3 else explicit, mode, 22, "lrm")
        operator(explicit, 8, prefix + "xy")
        resumed(returned, mode, 24, prefix + "xym")
    return {
        "anchors": [declaration] if step else [statement],
        "step_after": [declaration, read] if step else [], "out_after": [statement],
        "calls": [[function, mode] for mode in (1, 2, 3)], "integer_arguments": True,
        "record_full_stack": True, "expected_full_stacks": stacks,
        "unique_locals": ["mode", "other", "inspected", "observed"],
        "results": ["true:1:24:lrmxym", "false:1:24:lr!xym", "false:1:24:lrm!xym"],
    }, expected


def private_member_object_comparison_reused(source):
    function = "kotlin_member_extension_ordering"
    body = method_lines(source, function)
    declaration = next(i for i, text in enumerate(source, 1)
                       if "MemberOrdering.compareTo(other: MemberOrdering)" in text)
    statement = next((i for i, text in enumerate(source, 1) if "object comparison body" in text), declaration + 1)
    rows = (("member less", 3, "ab"), ("member at most", 4, "abmcd"),
            ("member greater", 3, "abmcdmef"), ("member at least", 8, "abmcdmefmgh"),
            ("val explicit =", 8, "abmcdmefmghmxy"))
    stacks, expected = [], []
    for marker, inspected, trace in rows:
        caller = next(i for i, text in body if marker in text)
        stacks.append([6, STORE, statement, "compareTo", STORE, caller, function])
        expected.append(([STORE, statement, "compareTo"],
                         {"other": "<not available>", "inspected": inspected,
                          "count": None, "continuationTrace": trace}))
    return {
        "anchors": [statement], "calls": [[function, True]], "record_full_stack": True,
        "expected_full_stacks": stacks, "results": ["true:true:true:false:1:1023:abmcdmefmghmxym"],
    }, expected


def private_member_object_comparison_negative(source):
    function = "kotlin_private_member_object_comparison_negative"
    lines = list(enumerate(source, 1))
    declaration = next(i for i, text in lines if "MemberOrdering.compareTo(other: MemberOrdering)" in text)
    inlined = next(i for i, text in lines if "inline object comparison" in text)
    resumed = next(i for i, text in lines if "private object comparison negative return" in text)
    anchors = [declaration, declaration + 1, declaration + 2, inlined - 1, inlined, resumed]
    return inline_member_operator_frame(source, function, anchors, "compareTo", "true:true:i:m",
                                        "ordered", True, formals=(("other", "<not available>"),), after="i")


def split_literal_null(source):
    function = "kotlin_split_literal_null"
    body = method_lines(source, function)
    anchors = [next(i for i, text in body if 'literal null comparison' in text),
               next(i for i, text in body if text.strip() == '(null)')]
    fixture = {"anchors": anchors, "calls": [[function, 0], [function, 1]],
               "integer_arguments": True, "results": ["true:false:7:lr", "false:true:7:lr"]}
    expected = [([STORE, line, function], {"continuationTrace": trace, "count": count})
                for _ in fixture["calls"] for line, trace, count in zip(anchors, ("l", "lr"), (3, 7))]
    return fixture, expected


def split_floating_comparisons(source):
    function = "kotlin_split_floating_comparisons"
    body = method_lines(source, function)
    rhs_lines = {tag: next(i for i, text in body if f'continuationTrace += "{tag}"' in text) for tag in "bdf"}
    opener = next(i for i, text in body if text.strip() == "(")
    anchors = [rhs_lines["b"], rhs_lines["d"], opener]
    fixture = {"anchors": [*anchors, rhs_lines["f"]], "calls": [[function, 0], [function, 1]],
               "integer_arguments": True,
               "results": ["false:false:false:127:abcdef", "true:false:true:127:abcdef"]}
    expected = [([STORE, line, function], {"continuationTrace": trace, "count": count})
                for _ in fixture["calls"] for line, trace, count in zip(anchors, ("a", "abc", "abcde"), (3, 15, 63))]
    return fixture, expected


def split_comparison_inline_guard(source):
    function = "kotlin_split_comparison_inline_guard"
    body = method_lines(source, function)
    anchor = next(i for i, text in body if "continuationSnapshotValue(" in text)
    after = next(i for i, text in body if 'return "$result:' in text)
    fixture = {"anchors": [anchor, after], "calls": [[function, 0], [function, -1]],
               "integer_arguments": True, "results": ["11:5:m", "13:5:m"]}
    expected = []
    for value in (3, 5):
        expected.extend([
            ([STORE, anchor, function], {"continuationTrace": "m", "count": 5, "delta": 3, "delivered": value}),
            ([STORE, after, function], {"continuationTrace": "m", "count": 5, "delta": None, "delivered": None}),
        ])
    return fixture, expected


def split_prefix_operands(source):
    function = "kotlin_split_prefix_operands"
    body = method_lines(source, function)
    markers = ("minus group", "plus right", "Boolean not right", "custom not right",
               "constant right", "native number right")
    negative, positive, conditional, custom_not, literal, builtin = [
        next(i for i, text in body if marker in text) for marker in markers
    ]
    interior = next(i for i, text in body if 'continuationTrace += "m"' in text)
    returned = next(i for i, text in body if 'return "' in text)
    fixture = {
        "anchors": [negative, positive, conditional, custom_not, literal, builtin, interior],
        "step_after": [builtin],
        "calls": [[function, False], [function, True]],
        "results": ["-3:14:false:true:-12:-55:55:mMpPcNn", "-3:14:true:true:-12:-63:63:mMpPbcNn"],
    }
    snapshots = [
        (negative, "", 1), (positive, "mM", 3), (custom_not, "mMpP", 7),
        (literal, "mMpPcN", 23), (builtin, "mMpPcN", 23), (returned, "mMpPcNn", 55),
        (negative, "", 1), (positive, "mM", 3), (conditional, "mMpP", 7),
        (custom_not, "mMpPb", 15), (literal, "mMpPbcN", 31),
        (builtin, "mMpPbcN", 31), (returned, "mMpPbcNn", 63),
    ]
    expected = [([STORE, line, function], {"continuationTrace": trace, "count": count})
                for line, trace, count in snapshots]
    return fixture, expected


def member_extension_prefix(source):
    function = "kotlin_member_extension_prefix"
    body = method_lines(source, function)
    markers = ("val negative = -", "member minus operand", "member plus operand",
               "member gated operand", "member not operand", "member prefix returned")
    owner, negative, positive, gated, not_value, returned = [
        next(i for i, text in body if marker in text) for marker in markers
    ]
    fixture = {
        "anchors": [owner, positive, gated, not_value, returned],
        "step_after": [owner],
        "calls": [[function, False], [function, True]],
        "results": ["-3:14:false:true:-5:23:mMpPnNM", "-3:14:true:true:-5:31:mMpPcNnNM"],
    }
    snapshots = [
        (owner, "", 1), (negative, "", 1), (positive, "mM", 3), (not_value, "mMpP", 7),
        (returned, "mMpPnNM", 23),
        (owner, "", 1), (negative, "", 1), (positive, "mM", 3), (gated, "mMpP", 7),
        (not_value, "mMpPcN", 15), (returned, "mMpPcNnNM", 31),
    ]
    expected = [([STORE, line, function], {"continuationTrace": trace, "count": count})
                for line, trace, count in snapshots]
    return fixture, expected


def script_value_sign_declarations(source):
    owner = next(i for i, text in enumerate(source, 1) if "private class ContinuationPrefixOperand(" in text)
    return {name: next(i for i, text in enumerate(source, 1)
                       if i > owner and f"operator fun {name}(): ContinuationPrefixOperand" in text)
            for name in ("unaryMinus", "unaryPlus")}


def script_value_sign_frames(source, step=False):
    function = "kotlin_script_value_sign_frames"
    source_body = method_lines(source, function)
    declarations = script_value_sign_declarations(source)

    def locate(marker):
        return next(i for i, text in source_body if marker in text)

    negative, positive = locate("value negative actual operand"), locate("value positive actual operand")
    plus_line = locate("val plus =")
    caught = locate("check(failure.message ==")
    explicit_minus, explicit_plus = locate("val explicitMinus ="), locate("val explicitPlus =")
    returned = locate('return "$minus:')
    stacks, expected = [], []

    def operator(name, caller, trace):
        declaration = declarations[name]
        for line in ((declaration, declaration + 1) if step else (declaration + 1,)):
            stacks.append([6, STORE, line, name, STORE, caller, function])
            expected.append(([STORE, line, name],
                             {"mode": None, "observed": None, "continuationTrace": trace}))

    def resumed(line, mode, observed, trace):
        stacks.append([3, STORE, line, function])
        expected.append(([STORE, line, function],
                         {"mode": mode, "observed": observed, "continuationTrace": trace}))

    for mode, prefix in ((1, "rM"), (2, "r!"), (3, "rM!")):
        if mode != 2:
            operator("unaryMinus", negative, "r")
            resumed(caught if mode == 3 else plus_line, mode, 22, "rM")
        operator("unaryPlus", positive, prefix + "p")
        resumed(explicit_minus, mode, 24, prefix + "pP")
        operator("unaryMinus", explicit_minus, prefix + "pPx")
        resumed(explicit_plus, mode, 26, prefix + "pPxM")
        operator("unaryPlus", explicit_plus, prefix + "pPxMy")
        resumed(returned, mode, 28, prefix + "pPxMyP")
    lines = list(declarations.values())
    return {
        "anchors": lines if step else [line + 1 for line in lines],
        "step_after": lines if step else [], "out_after": [line + 1 for line in lines],
        "calls": [[function, mode] for mode in (1, 2, 3)], "integer_arguments": True,
        "record_full_stack": True, "expected_full_stacks": stacks,
        "unique_locals": ["mode", "observed"],
        "results": ["-4:13:-2:11:28:rMpPxMyP", "8:13:-2:11:28:r!pPxMyP", "8:13:-2:11:28:rM!pPxMyP"],
    }, expected


def script_value_sign_reused(source):
    function = "kotlin_split_prefix_operands"
    body = method_lines(source, function)
    declarations = script_value_sign_declarations(source)
    rows = (("unaryMinus", "minus group", "m"), ("unaryPlus", "plus right", "mMp"))
    stacks, expected = [], []
    for _ in (False, True):
        for name, marker, trace in rows:
            operator = declarations[name] + 1
            caller = next(i for i, text in body if marker in text)
            stacks.append([6, STORE, operator, name, STORE, caller, function])
            expected.append(([STORE, operator, name], {"count": None, "continuationTrace": trace}))
    return {
        "anchors": [line + 1 for line in declarations.values()],
        "calls": [[function, False], [function, True]], "record_full_stack": True,
        "expected_full_stacks": stacks,
        "results": ["-3:14:false:true:-12:-55:55:mMpPcNn", "-3:14:true:true:-12:-63:63:mMpPbcNn"],
    }, expected


def script_value_not_declaration(source):
    owner = next(i for i, text in enumerate(source, 1) if "private class ContinuationPrefixOperand(" in text)
    return next(i for i, text in enumerate(source, 1) if i > owner and "operator fun not(): Boolean" in text)


def script_value_not_frames(source, step=False):
    function = "kotlin_script_value_not_frames"
    body = method_lines(source, function)
    declaration = script_value_not_declaration(source)
    statement = declaration + 1
    group = next(i for i, text in body if "value not actual operand" in text)
    caught = next(i for i, text in body if "check(failure.message ==" in text)
    explicit = next(i for i, text in body if "val explicit =" in text)
    returned = next(i for i, text in body if 'return "$prefix:' in text)
    stacks, expected = [], []

    def operator(caller, trace):
        for line in ((declaration, statement) if step else (statement,)):
            stacks.append([6, STORE, line, "not", STORE, caller, function])
            expected.append(([STORE, line, "not"],
                             {"mode": None, "observed": None, "continuationTrace": trace}))

    def resumed(line, mode, observed, trace):
        stacks.append([3, STORE, line, function])
        expected.append(([STORE, line, function],
                         {"mode": mode, "observed": observed, "continuationTrace": trace}))

    for mode, prefix in ((1, "rN"), (2, "r!"), (3, "rN!")):
        if mode != 2:
            operator(group, "r")
            resumed(caught if mode == 3 else explicit, mode, 22, "rN")
        operator(explicit, prefix + "x")
        resumed(returned, mode, 24, prefix + "xN")
    return {
        "anchors": [declaration] if step else [statement],
        "step_after": [declaration] if step else [], "out_after": [statement],
        "calls": [[function, mode] for mode in (1, 2, 3)], "integer_arguments": True,
        "record_full_stack": True, "expected_full_stacks": stacks,
        "unique_locals": ["mode", "observed"],
        "results": ["true:false:false:24:rNxN", "false:false:false:24:r!xN", "false:false:false:24:rN!xN"],
    }, expected


def script_value_not_reused(source):
    function = "kotlin_split_prefix_operands"
    group = next(i for i, text in method_lines(source, function) if "custom not right" in text)
    statement = script_value_not_declaration(source) + 1
    return {
        "anchors": [statement], "calls": [[function, False], [function, True]], "record_full_stack": True,
        "expected_full_stacks": [[6, STORE, statement, "not", STORE, group, function]] * 2,
        "results": ["-3:14:false:true:-12:-55:55:mMpPcNn", "-3:14:true:true:-12:-63:63:mMpPbcNn"],
    }, [([STORE, statement, "not"], {"count": None, "continuationTrace": trace})
        for trace in ("mMpPc", "mMpPbc")]


def private_member_prefix_frame(source, throwing=False):
    labels = ("declaration", "local", "snapshot", "throwing call", "caught") if throwing else (
        "declaration", "local", "snapshot", "call", "after")
    lines = [next(i for i, text in enumerate(source, 1) if text.rstrip().endswith("// prefix frame " + label))
             for label in labels]
    declaration, local, snapshot, invocation, resumed = lines
    function = "kotlin_private_member_prefix_exception" if throwing else "kotlin_private_member_prefix_frame"
    caller_code = -1 if throwing else 5
    rows = [
        (invocation, function, caller_code, None, ""),
        (declaration, "not", None, None, ""),
        (local, "not", None, None, ""),
        (snapshot, "not", None, caller_code, ""),
        (resumed, function, caller_code, None, "N"),
    ]
    return {
        "anchors": [invocation],
        "step_after": [invocation, declaration, local],
        "out_after": [snapshot],
        "record_full_stack": True,
        "expected_full_stacks": [[3, STORE, line, name] if name == function else
                                 [6, STORE, line, name, STORE, invocation, function]
                                 for line, name, _, _, _ in rows],
        "calls": [[function]],
        "unique_locals": ["callerCode", "prefixCode"],
        "results": ["true:-1:N" if throwing else "false:5:N"],
    }, [([STORE, line, name], {"callerCode": caller, "prefixCode": code, "continuationTrace": trace})
        for line, name, caller, code, trace in rows]


def inline_member_operator_frame(source, function, anchors, operator, result, caller_local=None, caller_value=None,
                                 *, formals=(), invocation_marker="val inlined =", before="", after="I"):
    declaration, body, resumed = anchors[-3:]
    invocation = next(i for i, text in method_lines(source, function) if invocation_marker in text)
    rows = (
        (declaration, operator, before, None),
        (body, operator, before, None),
        (resumed, function, after, caller_value),
    )
    variables = [{"continuationTrace": trace} for _, _, trace, _ in rows]
    if caller_local is not None:
        for local, (_, _, _, value) in zip(variables, rows, strict=True):
            local[caller_local] = value
    for index, local in enumerate(variables):
        local.update((name, actual if index < 2 else None) for name, actual in formals)
    return {
        "anchors": anchors[:-2],
        "step_after": [declaration],
        "out_after": [body],
        "calls": [[function]],
        "results": [result],
        "record_full_stack": True,
        "expected_full_stacks": [
            [6, STORE, declaration, operator, STORE, invocation, function],
            [6, STORE, body, operator, STORE, invocation, function],
            [3, STORE, resumed, function],
        ],
        "unique_locals": ([caller_local] if caller_local is not None else []) + [name for name, _ in formals],
    }, [([STORE, line, name], local) for (line, name, _, _), local in zip(rows, variables, strict=True)]


def private_member_prefix_negative(source):
    function = "kotlin_private_member_prefix_negative"
    labels = ("declaration", "local", "snapshot", "result", "inline declaration", "inline body", "negatives")
    anchors = [next(i for i, text in enumerate(source, 1) if text.rstrip().endswith("// prefix frame " + label))
               for label in labels]
    return inline_member_operator_frame(source, function, anchors, "unaryPlus", "true:14:I:N", "different", True)


def private_member_binary_frame(source, shape="wide"):
    operand_type = "narrow" if shape == "narrow" else "wide"
    labels = [operand_type + " " + name for name in ("declaration", "local", "snapshot")]
    labels += ["throwing call", "caught"] if shape == "exception" else [shape + " " + name for name in ("call", "after")]
    declaration, local, snapshot, invocation, resumed = [
        next(i for i, text in enumerate(source, 1) if text.rstrip().endswith("// binary frame " + label))
        for label in labels
    ]
    function = "kotlin_private_member_binary_" + shape
    actual, subtotal, operand_effect, body_effect, result = {
        "wide": (6, 11, "R", "L", "11:5:RL"),
        "narrow": (3, 35, "r", "i", "35:5:ri"),
        "exception": (-1, 4, "R", "L", "true:5:RL"),
    }[shape]
    formal = "delta" if shape == "narrow" else "delta value"
    rows = [
        (invocation, function, 5, None, None, ""),
        (declaration, "plus", None, actual, None, operand_effect),
        (local, "plus", None, actual, None, operand_effect),
        (snapshot, "plus", None, actual, subtotal, operand_effect),
        (resumed, function, 5, None, None, operand_effect + body_effect),
    ]
    return {
        "anchors": [invocation], "step_after": [invocation, declaration, local], "out_after": [snapshot],
        "record_full_stack": True,
        "expected_full_stacks": [[3, STORE, line, name] if name == function else
                                 [6, STORE, line, name, STORE, invocation, function]
                                 for line, name, _, _, _, _ in rows],
        "calls": [[function]], "unique_locals": ["callerCode", formal, "subtotal"], "results": [result],
    }, [([STORE, line, name], {"callerCode": caller, formal: argument, "subtotal": value, "continuationTrace": trace})
        for line, name, caller, argument, value, trace in rows]


def private_member_binary_negative(source):
    function = "kotlin_private_member_binary_negative"
    labels = ("wide declaration", "wide local", "wide snapshot", "wide result",
              "inline declaration", "inline body", "negatives")
    anchors = [next(i for i, text in enumerate(source, 1) if text.rstrip().endswith("// binary frame " + label))
               for label in labels]
    return inline_member_operator_frame(source, function, anchors, "plus", "7:5:I:L", "different", 7, formals=(("delta", 3),))


def private_member_arithmetic_frames(source):
    function = "kotlin_private_member_arithmetic_frames"
    marked = {text.split("// arithmetic frame ", 1)[1]: line for line, text in enumerate(source, 1)
              if "// arithmetic frame " in text}
    operators = ("minus", "times", "div", "rem")
    formals = ("gap count", "factor", "denominator", "modulus")
    snapshots, stacks = [], []
    for throwing in (False, True):
        division_tail = "e" if throwing else "c"
        descriptions = (
            ("minus", "gap count", 4, 21, "", "m", "M", "resume"),
            ("times", "factor", 3, 75, "mMa", "t", "T", "resume"),
            ("div", "denominator", 0 if throwing else 5, 25, "mMatTb", "d", "D", "caught" if throwing else "resume"),
            ("rem", "modulus", 4, 25, "mMatTbdD" + division_tail, "q", "Q", "resume"),
        )
        for operator, formal, argument, prepared, before, rhs, effect, finish in descriptions:
            invoked = marked[f"{operator} call"]
            for stage, author, trace, result in (
                    ("call", function, before, None),
                    ("declaration", operator, before + rhs, None),
                    ("local", operator, before + rhs, None),
                    ("snapshot", operator, before + rhs, prepared),
                    (finish, function, before + rhs + effect, None)):
                line = marked[f"{operator} {stage}"]
                own = author == operator
                stack = [6, STORE, line, author, STORE, invoked, function] if own else [3, STORE, line, author]
                values = dict.fromkeys(formals)
                if own:
                    values[formal] = argument
                divided = None
                if not own and operator in ("div", "rem"):
                    divided = 0 if throwing or (operator == "div" and stage == "call") else 5
                values.update(callerCode=None if own else 25, prepared=result,
                              divided=divided, continuationTrace=trace)
                stacks.append(stack)
                snapshots.append(([STORE, line, author], values))
    return {
        "anchors": [marked[f"{operator} call"] for operator in operators],
        "step_after": [marked[f"{operator} {stage}"] for operator in operators
                       for stage in ("call", "declaration", "local")],
        "out_after": [marked[f"{operator} snapshot"] for operator in operators],
        "calls": [[function, False], [function, True]],
        "record_full_stack": True, "expected_full_stacks": stacks,
        "unique_locals": [*formals, "callerCode", "prepared"],
        "results": ["21:75:5:1:false:mMatTbdDcqQ", "21:75:0:1:true:mMatTbdDeqQ"],
    }, snapshots


def private_member_arithmetic_negative(source):
    function = "kotlin_private_member_arithmetic_negative"
    marked = {text.split("// arithmetic frame ", 1)[1]: line for line, text in enumerate(source, 1)
              if "// arithmetic frame " in text}
    resumed = marked["negatives"]
    anchors = [marked[f"{operator} {stage}"] for operator in ("minus", "times", "div", "rem")
               for stage in ("declaration", "local", "snapshot", "result")]
    anchors.extend((marked["inline declaration"], marked["inline body"], resumed))
    return inline_member_operator_frame(source, function, anchors, "rem", "21:75:5:1:2:I:MTDQ", "reduced", 21, formals=(("modulus", 4),))


def private_member_ordering_frames(source):
    function = "kotlin_private_member_ordering_frames"
    marked = {text.split("// comparison frame ", 1)[1]: line for line, text in enumerate(source, 1)
              if "// comparison frame " in text}
    comparisons = ("less", "at least", "at most", "greater")
    snapshots, stacks = [], []
    for throwing in (False, True):
        exception_trace = "e" if throwing else "c"
        descriptions = (
            ("less", "wide", "limit value", 29, "", "l", "W", "resume"),
            ("at least", "narrow", "limit", 25, "lWa", "g", "I", "resume"),
            ("at most", "wide", "limit value", -1 if throwing else 25, "lWagIb", "m", "W",
             "caught" if throwing else "resume"),
            ("greater", "narrow", "limit", 26, "lWagIbmW" + exception_trace, "r", "I", "resume"),
        )
        for comparison, overload, formal, argument, before, rhs, effect, finish in descriptions:
            called = marked[f"{comparison} call"]
            operand = marked.get(f"{comparison} operand")
            rows = [(called, False, None, before)]
            if operand is not None:
                rows.append((operand, False, None, before))
            rows.extend([
                (marked[f"{overload} declaration"], True, None, before + rhs),
                (marked[f"{overload} local"], True, None, before + rhs),
                (marked[f"{overload} snapshot"], True, 25, before + rhs),
                (marked[f"{comparison} {finish}"], False, None, before + rhs + effect),
            ])
            for line, own, rank, trace in rows:
                author = "compareTo" if own else function
                stack = [6, STORE, line, author, STORE, operand or called, function] if own else [3, STORE, line, author]
                values = dict.fromkeys(("limit value", "limit"))
                if own:
                    values[formal] = argument
                at_most = None
                if not own and comparison in ("at most", "greater"):
                    at_most = not throwing and (comparison == "greater" or line == marked["at most resume"])
                values.update(callerRank=None if own else 25, rank=rank, atMost=at_most, continuationTrace=trace)
                stacks.append(stack)
                snapshots.append(([STORE, line, author], values))
    return {
        "anchors": [marked[f"{comparison} call"] for comparison in comparisons],
        "step_after": [marked[f"{comparison} call"] for comparison in comparisons]
                      + [marked[f"{comparison} operand"] for comparison in ("less", "at least")]
                      + [marked[f"{shape} {stage}"] for shape in ("wide", "narrow") for stage in ("declaration", "local")],
        "out_after": [marked[f"{shape} snapshot"] for shape in ("wide", "narrow")],
        "calls": [[function, False], [function, True]],
        "record_full_stack": True, "expected_full_stacks": stacks,
        "unique_locals": ["limit value", "limit", "callerRank", "rank", "atMost"],
        "results": ["true:true:true:false:false:lWagIbmWcrI", "true:true:false:false:true:lWagIbmWerI"],
    }, snapshots


def private_member_ordering_negative(source):
    function = "kotlin_private_member_ordering_negative"
    marked = {text.split("// comparison frame ", 1)[1]: line for line, text in enumerate(source, 1)
              if "// comparison frame " in text}
    resumed = marked["negatives"]
    anchors = [marked[f"{shape} {stage}"] for shape in ("wide", "narrow")
               for stage in ("declaration", "local", "snapshot", "result")]
    anchors.extend((marked["inline declaration"], marked["inline body"], resumed))
    return inline_member_operator_frame(source, function, anchors, "compareTo", "true:true:true:N:WI",
                                        "lower", True, formals=(("limit", 20),), after="N")


def private_member_lookup_frames(source):
    function = "kotlin_private_member_lookup_frames"
    marked = {text.split("// lookup frame ", 1)[1]: line for line, text in enumerate(source, 1)
              if "// lookup frame " in text}
    names = ("in", "not in", "get")
    snapshots, stacks = [], []
    for throwing in (False, True):
        descriptions = (
            ("in", "contains", "element key", 2, "", "", "rl", "C", "resume"),
            ("not in", "contains", "value", 9, "rlCa", "rlCa", "yx", "W", "resume"),
            ("get", "get", "grid index", -1 if throwing else 4, "rlCayxWb", "rlCayxWbt", "ti", "G",
             "caught" if throwing else "resume"),
        )
        for kind, author, formal, argument, before, operand_trace, effects, body_effect, finish in descriptions:
            called = marked[f"{kind} call"]
            operand = marked[f"{kind} operand"]
            rows = (
                (called, False, None, before),
                (operand, False, None, operand_trace),
                (marked[f"{kind} declaration"], True, None, before + effects),
                (marked[f"{kind} local"], True, None, before + effects),
                (marked[f"{kind} snapshot"], True, 5, before + effects),
                (marked[f"{kind} {finish}"], False, None, before + effects + body_effect),
            )
            for line, own, bound, trace in rows:
                frame = author if own else function
                stack = [6, STORE, line, frame, STORE, operand, function] if own else [3, STORE, line, frame]
                values = dict.fromkeys(("element key", "value", "grid index"))
                if own:
                    values[formal] = argument
                indexed = None
                if not own and kind == "get":
                    indexed = 54 if not throwing and line == marked["get resume"] else -1
                values.update(callerLimit=None if own else 5, bound=bound, indexed=indexed, continuationTrace=trace)
                stacks.append(stack)
                snapshots.append(([STORE, line, frame], values))
    return {
        "anchors": [marked[f"{kind} call"] for kind in names],
        "step_after": [marked[f"{kind} {stage}"] for kind in names
                       for stage in ("call", "operand", "declaration", "local")],
        "out_after": [marked[f"{kind} snapshot"] for kind in names],
        "calls": [[function, False], [function, True]],
        "record_full_stack": True, "expected_full_stacks": stacks,
        "unique_locals": ["element key", "value", "grid index", "callerLimit", "bound", "indexed"],
        "results": ["true:true:54:false:rlCayxWbtiGc", "true:true:-1:true:rlCayxWbtiGe"],
    }, snapshots


def private_member_lookup_negative(source):
    function = "kotlin_private_member_lookup_negative"
    marked = {text.split("// lookup frame ", 1)[1]: line for line, text in enumerate(source, 1)
              if "// lookup frame " in text}
    resumed = marked["negatives"]
    anchors = [marked[f"{kind} {stage}"] for kind in ("in", "not in", "get")
               for stage in ("declaration", "local", "snapshot", "result")]
    contains, indexed = (marked[f"inline {operation}"] - 1 for operation in ("in", "get"))
    # Both operators run in one template. The first stop is the caller, then each
    # declaration steps into its author body without exposing the caller's locals.
    rows = [(resumed, function, "", None, None, 54)]
    for declaration, author, trace, key, index in (
            (contains, "contains", "", 1, None), (indexed, "get", "I", None, 3)):
        rows.extend((line, author, trace, key, index, None) for line in (declaration, declaration + 1))
    return {
        "anchors": [*anchors, resumed, contains, indexed],
        "step_after": [contains, indexed],
        "calls": [[function]], "results": ["true:true:54:true:8:IJ:CWG"],
        "record_full_stack": True,
        "expected_full_stacks": [[3, STORE, line, author] if author == function else
                                 [6, STORE, line, author, STORE, resumed, function]
                                 for line, author, *_ in rows],
        "unique_locals": ["key", "index", "indexed"],
    }, [([STORE, line, author], {"continuationTrace": trace, "key": key, "index": index, "indexed": caller})
        for line, author, trace, key, index, caller in rows]


def private_member_index_set(source):
    function = "kotlin_private_member_index_set"
    marked = {text.split("// indexed set frame ", 1)[1]: line for line, text in enumerate(source, 1)
              if "// indexed set frame " in text}
    called, index, operand, declaration, local, snapshot = [
        marked[stage] for stage in ("call", "index", "operand", "declaration", "local", "snapshot")
    ]
    snapshots, stacks = [], []
    for throwing in (False, True):
        rows = (
            (called, False, "", None),
            (index, False, "r", None),
            (operand, False, "ri", None),
            (declaration, True, "riv", None),
            (local, True, "riv", None),
            (snapshot, True, "riv", 30),
            (marked["caught" if throwing else "resume"], False, "rivS" if throwing else "rivSW", None),
        )
        for line, own, trace, previous in rows:
            frame = "set" if own else function
            stack = [6, STORE, line, frame, STORE, operand, function] if own else [3, STORE, line, frame]
            values = {"callerBase": None if own else 30, "slot key": (-1 if throwing else 2) if own else None,
                      "assigned value": 7 if own else None, "previous": previous, "continuationTrace": trace}
            stacks.append(stack)
            snapshots.append(([STORE, line, frame], values))
    return {
        "anchors": [called], "step_after": [called, index, operand, declaration, local], "out_after": [snapshot],
        "record_full_stack": True, "expected_full_stacks": stacks,
        "calls": [[function, False], [function, True]],
        "unique_locals": ["slot key", "assigned value", "previous", "callerBase"],
        "results": ["40:false:rivSWcG", "31:true:rivSeG"],
    }, snapshots


def private_member_index_set_negative(source):
    function = "kotlin_private_member_index_set_negative"
    marked = {text.split("// indexed set frame ", 1)[1]: line for line, text in enumerate(source, 1)
              if "// indexed set frame " in text}
    resumed = marked["negatives"]
    anchors = [marked[stage] for stage in ("declaration", "local", "snapshot", "store")]
    anchors.extend((marked["inline"] - 1, marked["inline"], resumed))
    return inline_member_operator_frame(source, function, anchors, "set", "37:35:I:SW",
                                        formals=(("slot", 2), ("value", 3)),
                                        invocation_marker="inlineBoard[2] = 3L")


def selector_chain_locals(source):
    direct = "kotlin_selector_chain_direct"
    nullable = "kotlin_selector_chain_nullable"

    def selectors(function, prefix):
        return [line for line, text in method_lines(source, function)
                if text.lstrip().startswith((prefix + "plus(", prefix + "minus("))]

    first, second = selectors(direct, ".")
    safe_first, safe_second = selectors(nullable, "?.")
    fixture = {
        "anchors": [first, safe_first],
        "step_after": [first, safe_first],
        "calls": [[direct], [nullable, False], [nullable, True]],
        "results": ["16:15:rab", "null:3:s", "36:15:snm"],
    }
    snapshots = [(direct, first, "r", 3), (direct, second, "ra", 7),
                 (nullable, safe_first, "s", 3), (nullable, safe_second, "sn", 7)]
    expected = [([STORE, line, function], {"continuationTrace": trace, "count": count})
                for function, line, trace, count in snapshots]
    return fixture, expected


def inline_scope_snapshot(source):
    normal = "kotlin_inline_scope_returns"
    thrown = "kotlin_inline_scope_throws"
    nonlocal_return = "kotlin_inline_scope_nonlocal_return"

    def anchors(function):
        body = method_lines(source, function)
        inside = next(i for i, line in body if "continuationTrace += scopeLabel.first()" in line)
        outside = next(i for i, line in body if "continuationSnapshotValue(count)" in line)
        return inside, outside

    normal_inside, normal_outside = anchors(normal)
    thrown_inside, thrown_outside = anchors(thrown)
    fixture = {
        "anchors": [normal_inside, normal_outside, thrown_inside, thrown_outside],
        "calls": [[normal], [thrown], [nonlocal_return]],
        "results": ["98:5:outer:i", "5:3:outer:t", "5:return:r"],
    }
    snapshots = [
        (normal, normal_inside, "", 5, "inner", 93),
        (normal, normal_outside, "i", 5, "outer", None),
        (thrown, thrown_inside, "", 3, "throw", 13),
        (thrown, thrown_outside, "t", 3, "outer", None),
    ]
    expected = [([STORE, line, function],
                 {"continuationTrace": trace, "count": count, "scopeLabel": label, "retired": retired})
                for function, line, trace, count, label, retired in snapshots]
    return fixture, expected


def finally_definite_assignment(source):
    function = "kotlin_finally_definite_assignment"
    body = method_lines(source, function)
    before = next(i for i, line in body if "continuationFinallyValue(count + 5L)" in line)
    after = next(i for i, line in body if "continuationFinallyValue(released + count)" in line)
    fixture = {
        "anchors": [before, after],
        "calls": [[function, 0], [function, 1]],
        "integer_arguments": True,
        "results": ["11:3:8:tf", "19:7:12:tcf"],
    }
    snapshots = [(before, "t", 3, None), (after, "tf", 3, 8),
                 (before, "tc", 7, None), (after, "tcf", 7, 12)]
    expected = [([STORE, line, function],
                 {"continuationTrace": trace, "count": count, "released": released, "pending": None})
                for line, trace, count, released in snapshots]
    return fixture, expected


def do_while_definite_assignment(source):
    function = "kotlin_do_while_definite_assignment"
    body = method_lines(source, function)
    before, after = (next(i for i, line in body if line.rstrip().endswith(f"// {phase} do while assignment"))
                     for phase in ("before", "after"))
    fixture = {
        "anchors": [before, after],
        "calls": [[function, mode] for mode in range(3)],
        "integer_arguments": True,
        "results": ["13:3:daw", "14:3:dcw", "15:3:dab"],
    }
    expected = []
    for mode, trace in enumerate(("daw", "dcw", "dab")):
        expected.extend((([STORE, before, function], {
            "continuationTrace": "d", "count": 3, "established": None, "pending": None,
        }), ([STORE, after, function], {
            "continuationTrace": trace, "count": 3, "established": mode + 10, "pending": None,
        })))
    return fixture, expected


def nonreturning_definite_assignment(source):
    function = "kotlin_nonreturning_definite_assignment"
    body = method_lines(source, function)
    before, after = (next(i for i, line in body if line.rstrip().endswith(f"// {phase} nonreturning assignment"))
                     for phase in ("before", "after"))
    fixture = {
        "anchors": [before, after],
        "calls": [[function, mode] for mode in range(3)],
        "integer_arguments": True,
        "results": ["14:1:3:tn", "15:1:3:t", "20:1:7:tcn"],
    }
    expected = []
    for trace, count, resolved in (("tn", 3, 11), ("t", 3, 12), ("tcn", 7, 13)):
        expected.extend((([STORE, before, function], {
            "continuationTrace": "", "count": 1, "resolved": None, "pending": None,
        }), ([STORE, after, function], {
            "continuationTrace": trace, "count": count, "resolved": resolved, "pending": None,
        })))
    return fixture, expected


def labeled_loop_definite_assignment(source):
    function = "kotlin_labeled_loop_definite_assignment"
    body = method_lines(source, function)
    before, after = (next(i for i, line in body if line.rstrip().endswith(f"// {phase} labeled loop assignment"))
                     for phase in ("before", "after"))
    fixture = {
        "anchors": [before, after],
        "calls": [[function, mode] for mode in range(3)],
        "integer_arguments": True,
        "results": ["14:3:iiswnp", "15:3:iibwnp", "16:3:iiswcx"],
    }
    expected = []
    for first, trace, measured in (("iis", "iiswnp", 11), ("iib", "iibwnp", 12), ("iis", "iiswcx", 13)):
        expected.extend((([STORE, before, function], {
            "continuationTrace": first, "observed": 3, "measured": None, "optional": None,
        }), ([STORE, after, function], {
            "continuationTrace": trace, "observed": 3, "measured": measured, "optional": None,
        })))
    return fixture, expected


def branch_loop_definite_assignment(source):
    function = "kotlin_branch_loop_definite_assignment"
    body = method_lines(source, function)
    markers = ("before branch break assignment", "before branch continue assignment", "after branch loop assignment")
    before_break, before_continue, after = (
        next(i for i, line in body if line.rstrip().endswith(f"// {marker}")) for marker in markers
    )
    fixture = {
        "anchors": [before_break, before_continue, after],
        "calls": [[function, mode] for mode in range(3)],
        "integer_arguments": True,
        "results": ["14:3:abp", "16:3:cdp", "17:3:cdx"],
    }
    expected = []
    for anchor, first, trace, committed in ((before_break, "a", "abp", 11),
                                             (before_continue, "c", "cdp", 13),
                                             (before_continue, "c", "cdx", 14)):
        expected.extend((([STORE, anchor, function], {
            "continuationTrace": first, "observed": 3, "committed": None, "pending": None,
        }), ([STORE, after, function], {
            "continuationTrace": trace, "observed": 3, "committed": committed, "pending": None,
        })))
    return fixture, expected


def finally_loop_definite_assignment(source):
    function = "kotlin_finally_loop_definite_assignment"
    body = method_lines(source, function)
    before, after = (next(i for i, line in body if line.rstrip().endswith(f"// {phase} finally loop assignment"))
                     for phase in ("before", "after"))
    fixture = {
        "anchors": [before, after],
        "calls": [[function, mode] for mode in range(3)],
        "integer_arguments": True,
        "results": ["23:3:tbfan", "24:3:tcfan", "25:3:tefxn"],
    }
    expected = []
    for first, trace, settled in (("tbf", "tbfan", 20), ("tcf", "tcfan", 21), ("tef", "tefxn", 22)):
        expected.extend((([STORE, before, function], {
            "continuationTrace": first, "observed": 3, "settled": None, "pending": None,
        }), ([STORE, after, function], {
            "continuationTrace": trace, "observed": 3, "settled": settled, "pending": None,
        })))
    return fixture, expected


def constant_while_definite_assignment(source):
    function = "kotlin_constant_while_definite_assignment"
    body = method_lines(source, function)
    before, after = (next(i for i, line in body if line.rstrip().endswith(f"// {phase} constant while assignment"))
                     for phase in ("before", "after"))
    fixture = {
        "anchors": [before, after],
        "calls": [[function, mode] for mode in range(3)],
        "integer_arguments": True,
        "results": ["33:3:cwbpq", "34:3:cwbpq", "35:3:cwbx"],
    }
    expected = []
    for mode, trace in enumerate(("cwbpq", "cwbpq", "cwbx")):
        expected.extend((([STORE, before, function], {
            "continuationTrace": "cw", "observed": 3, "established": None, "pending": None, "conditional": None,
        }), ([STORE, after, function], {
            "continuationTrace": trace, "observed": 3, "established": mode + 30, "pending": None, "conditional": None,
        })))
    return fixture, expected


def indexed_update_locals(source):
    setter = "kotlin_indexed_live_setter"
    in_place = "kotlin_indexed_live_in_place"

    def anchors(function):
        body = method_lines(source, function)
        index = next(i for i, line in body if "run { count += 4L" in line)
        rhs = next(i for i, line in body if "continuationIndexedLiveInput(count)" in line)
        return index, rhs

    setter_index, setter_rhs = anchors(setter)
    in_place_index, in_place_rhs = anchors(in_place)
    fixture = {
        "anchors": [setter_index, setter_rhs, in_place_index, in_place_rhs],
        "calls": [[setter, False], [setter, True], [in_place]],
        "results": ["20:1:", "35:31:oigrs", "55:31:oigra"],
    }
    snapshots = [(setter, setter_index, "o", 3), (setter, setter_rhs, "oig", 15),
                 (in_place, in_place_index, "o", 3), (in_place, in_place_rhs, "oig", 15)]
    expected = [([STORE, line, function], {"continuationTrace": trace, "count": count})
                for function, line, trace, count in snapshots]
    return fixture, expected


def repeat_inline_locals(source):
    function = "kotlin_repeat_inline_scope"
    body = method_lines(source, function)
    inner = next(i for i, line in body if "continuationRepeatValue(count + delta + scopeLabel.length)" in line)
    outer = next(i for i, line in body if "continuationRepeatValue(count + scopeLabel.length)" in line)
    fixture = {
        "anchors": [inner, outer],
        "calls": [[function, 0], [function, 2], [function, -1]],
        "integer_arguments": True,
        "results": ["7:1:outer:", "19:7:outer:01", "7:1:outer:"],
    }
    snapshots = [
        (outer, "", 1, "outer", None, None),
        (inner, "0", 4, "turn", 0, 7),
        (inner, "01", 7, "turn", 1, 7),
        (outer, "01", 7, "outer", None, None),
        (outer, "", 1, "outer", None, None),
    ]
    expected = [([STORE, line, function],
                 {"continuationTrace": trace, "count": count, "scopeLabel": label, "turn": turn, "delta": delta})
                for line, trace, count, label, turn, delta in snapshots]
    return fixture, expected


def result_inline_branches(source):
    function = "kotlin_result_inline_branches"
    body = method_lines(source, function)
    success = next(i for i, line in body if "continuationResultValue(value + delta" in line)
    failed = next(i for i, line in body if "continuationResultValue(count + delta" in line)
    caller = next(i for i, line in body if "continuationResultValue(count + scopeLabel.length)" in line)
    fixture = {
        "anchors": [success, failed, caller],
        "calls": [[function, True], [function, False]],
        "results": ["28:4:outer:s", "13:9:outer:f"],
    }
    snapshots = [(success, "s", 4, 7, "success"), (caller, "s", 4, None, "outer"),
                 (failed, "f", 9, 8, "failure"), (caller, "f", 9, None, "outer")]
    expected = [([STORE, line, function],
                 {"continuationTrace": trace, "count": count, "delta": delta, "scopeLabel": label})
                for line, trace, count, delta, label in snapshots]
    return fixture, expected


def result_selected_callbacks(source):
    function = "kotlin_result_selected_callbacks"
    body = method_lines(source, function)
    anchors = {tag: next(i for i, line in body if f'continuationResultSelected("{tag}",' in line)
               for tag in "SFMCRYG"}
    outer = next(i for i, line in body if "val outcome =" in line)
    fixture = {
        "anchors": [*anchors.values(), outer],
        "calls": [[function, mode] for mode in range(4)],
        "integer_arguments": True,
        "results": [
            "12:16:24:10:10:10:14:SMC",
            "23:original:original:49:91:165:115:FRYG",
            "12:16:derived:10:10:10:14:SMC",
            "23:original:original:49:derived:165:115:FRYG",
        ],
    }
    expected = []
    for mode in range(4):
        success = mode % 2 == 0
        trace = "SMC" if success else "FRYG"
        counts = (2, 6, 14) if success else (3, 19, 51, 115)
        for i, (tag, count) in enumerate(zip(trace, counts, strict=True)):
            expected.append(([STORE, anchors[tag], function], {
                "continuationTrace": trace[:i], "count": count, "value": 10 if success else None,
            }))
        expected.append(([STORE, outer, function], {
            "continuationTrace": trace, "count": counts[-1], "value": None,
        }))
    return fixture, expected


def iterable_inline_locals(source):
    function = "kotlin_iterable_inline_scope"
    body = method_lines(source, function)
    inner = next(i for i, line in body if "continuationIterableValue(count + delta + scopeLabel.length)" in line)
    outer = next(i for i, line in body if "continuationIterableValue(count + scopeLabel.length)" in line)
    fixture = {
        "anchors": [inner, outer],
        "calls": [[function, True], [function, False]],
        "results": ["21:8:outer:34", "7:1:outer:"],
    }
    snapshots = [
        (inner, "3", 4, "item", 3, 7),
        (inner, "34", 8, "item", 4, 7),
        (outer, "34", 8, "outer", None, None),
        (outer, "", 1, "outer", None, None),
    ]
    expected = [([STORE, line, function],
                 {"continuationTrace": trace, "count": count, "scopeLabel": label, "item": item, "delta": delta})
                for line, trace, count, label, item, delta in snapshots]
    return fixture, expected


def fold_inline_locals(source):
    function = "kotlin_fold_inline_scope"
    body = method_lines(source, function)
    inner = next(i for i, line in body if "continuationFoldValue(accumulator + item +" in line)
    step = next(i for i, line in body if "val returned = next" in line)
    outer = next(i for i, line in body if "continuationFoldValue(count + scopeLabel.length)" in line)
    fixture = {
        "anchors": [inner, outer],
        "step_after": [inner],
        "calls": [[function, True], [function, False]],
        "results": ["64:51:8:outer:I34", "16:10:1:outer:I"],
    }
    snapshots = [
        (inner, "I3", 4, "fold", 10, 3, 7, None),
        (step, "I3", 4, "fold", 10, 3, 7, 28),
        (inner, "I34", 8, "fold", 28, 4, 7, None),
        (step, "I34", 8, "fold", 28, 4, 7, 51),
        (outer, "I34", 8, "outer", None, None, None, None),
        (outer, "I", 1, "outer", None, None, None, None),
    ]
    expected = [([STORE, line, function], {
        "continuationTrace": trace, "count": count, "scopeLabel": label,
        "accumulator": acc, "item": item, "delta": delta, "next": next_value,
    }) for line, trace, count, label, acc, item, delta, next_value in snapshots]
    return fixture, expected


def iterable_map_expression(source):
    function = "kotlin_iterable_map_expression"
    body = method_lines(source, function)
    inner = next(i for i, line in body if "continuationMapValue(key, number + count)" in line)
    foreign = next(i for i, line in body if '(key + "~")' in line)
    lazy = next(i for i, line in body if "Lazy map invoked" in line)
    outer = next(i for i, line in body if 'val result = "$foreign:' in line)
    fixture = {
        "anchors": [inner, foreign, lazy, outer],
        "calls": [[function, True], [function, False]],
        "results": ["[foreign~9]:[a=7, b=12]:8:ab", "[foreign~9]:[]:1:"],
    }
    snapshots = [(inner, "", 4, "a", 3), (inner, "a", 8, "b", 4),
                 (outer, "ab", 8, None, None), (outer, "", 1, None, None)]
    expected = [([STORE, line, function], {
        "continuationTrace": trace, "count": count, "key": key, "number": number,
    }) for line, trace, count, key, number in snapshots]
    return fixture, expected


def iterable_map_indexed(source):
    function = "kotlin_iterable_map_indexed"
    body = method_lines(source, function)
    inner = next(i for i, line in body if "continuationMapValue(key, position + number + count)" in line)
    foreign = next(i for i, line in body if '(key + "~")' in line)
    lazy = next(i for i, line in body if "Lazy indexed map invoked" in line)
    outer = next(i for i, line in body if 'val result = "$foreign:' in line)
    fixture = {
        "anchors": [inner, foreign, lazy, outer],
        "calls": [[function, True], [function, False]],
        "results": ["[custom~42]:[a=7, b=13]:8:ab", "[custom~42]:[]:1:"],
    }
    snapshots = [(inner, "", 4, 0, "a", 3), (inner, "a", 8, 1, "b", 4),
                 (outer, "ab", 8, None, None, None), (outer, "", 1, None, None, None)]
    expected = [([STORE, line, function], {
        "continuationTrace": trace, "count": count, "position": position, "key": key, "number": number,
    }) for line, trace, count, position, key, number in snapshots]
    return fixture, expected


def iterable_filter_results(source):
    function = "kotlin_iterable_filter_results"
    body = method_lines(source, function)
    predicate = next(i for i, line in body if 'continuationFilterValue(key, value, "b")' in line)
    indexed = next(i for i, line in body if 'continuationFilterValue(key, value, "a")' in line)
    custom = next(i for i, line in body if 'key == "custom"' in line)
    lazy = next(i for i, line in body if '(key == "a") && value > 0L' in line)
    outer = next(i for i, line in body if 'val result = "$foreign:' in line)
    fixture = {
        "anchors": [predicate, indexed, custom, lazy, outer],
        "calls": [[function, True], [function, False]],
        "results": ["[9]:[(a, 3)]:[(b, 4)]:[(a, 3)]:aba", "[9]:[]:[]:[]:"],
    }
    snapshots = [
        (predicate, "", None, "a", 3), (predicate, "a", None, "b", 4),
        (indexed, "ab", 0, "a", 3), (indexed, "aba", 1, "b", 4),
        (outer, "aba", None, None, None), (outer, "", None, None, None),
    ]
    expected = [([STORE, line, function], {
        "continuationTrace": trace, "position": position, "key": key, "value": value,
    }) for line, trace, position, key, value in snapshots]
    return fixture, expected


def collection_prefix_predicates(source):
    function = "kotlin_collection_prefix_predicates"
    body = method_lines(source, function)
    custom = next(i for i, line in body if 'key == "custom"' in line)
    lazy = next(i for i, line in body if '(key == "a") && value > 0L' in line)
    negative = next(i for i, line in body if '(continuationFilterValue(key, value, "b"))' == line.strip())
    take = next(i for i, line in body if '(value > 0L) && continuationFilterValue' in line)
    drop = next(i for i, line in body if '(key != "c") && continuationFilterValue' in line)
    map_keep = next(i for i, line in body if '&& value < 99L' in line)
    map_reject = next(i for i, line in body if '|| value < 0L' in line)
    outer = next(i for i, line in body if 'val result = "$custom:' in line)
    fixture = {
        "anchors": [custom, lazy, negative, take, drop, map_keep, map_reject, outer],
        "calls": [[function, True], [function, False]],
        "results": [
            "[9]:[(b, 4), (c, 5)]:[(a, 3), (c, 5)]:[(a, 3)]:[(b, 4), (c, 5)]:{b=4}:{a=3, c=5}:abcabababcabc",
            "[]:[]:[]:[]:[]:{}:{}:",
        ],
    }
    snapshots = [
        (negative, "", "a", 3), (negative, "a", "b", 4), (negative, "ab", "c", 5),
        (take, "abc", "a", 3), (take, "abca", "b", 4),
        (drop, "abcab", "a", 3), (drop, "abcaba", "b", 4),
        (map_keep, "abcabab", "a", 3), (map_keep, "abcababa", "b", 4), (map_keep, "abcababab", "c", 5),
        (map_reject, "abcabababc", "a", 3), (map_reject, "abcabababca", "b", 4), (map_reject, "abcabababcab", "c", 5),
        (outer, "abcabababcabc", None, None), (outer, "", None, None),
    ]
    expected = [([STORE, line, function], {
        "continuationTrace": trace, "key": key, "value": value,
    }) for line, trace, key, value in snapshots]
    return fixture, expected


def collection_quantified_predicates(source):
    function = "kotlin_collection_quantified_predicates"
    body = method_lines(source, function)
    custom = next(i for i, line in body if 'key == "custom"' in line)
    lazy = next(i for i, line in body if '(key != "b") && value > 0L' in line)
    names = ("any", "all", "none", "mapAny", "mapAll", "mapNone")
    predicates = [next(i for i, line in body if f"val {name} =" in line) + 1 for name in names]
    outer = next(i for i, line in body if 'val result = "$custom:' in line)
    fixture = {
        "anchors": [custom, lazy, *predicates, outer],
        "calls": [[function, True], [function, False]],
        "results": [
            "true:false:true:false:false:true:false:false:abababababab",
            "false:true:false:true:true:false:true:true:",
        ],
    }
    snapshots = [(lazy, "", "a", 3), (lazy, "", "b", 4)]
    for index, line in enumerate(predicates):
        trace = "ab" * index
        snapshots.extend(((line, trace, "a", 3), (line, trace + "a", "b", 4)))
    snapshots.extend(((outer, "ab" * len(predicates), None, None), (outer, "", None, None)))
    expected = [([STORE, line, function], {
        "continuationTrace": trace, "key": key, "value": value,
    }) for line, trace, key, value in snapshots]
    return fixture, expected


def collection_selection_predicates(source):
    function = "kotlin_collection_selection_predicates"
    body = method_lines(source, function)
    scans = {
        "first": "ab", "found": "ab", "iterableLast": "abc",
        "listLast": "cb", "foundLast": "cb", "single": "abc", "multiple": "ab",
    }
    predicates = {
        name: next(i for i, line in body if f"val {name} =" in line) + 1
        for name in scans
    }
    lazy = next(i for i, line in body if '(key == "a") && value > 0L' in line)
    outer = next(i for i, line in body if 'val result =' in line)
    trace = ""
    snapshots = []
    for name, keys in scans.items():
        for key in keys:
            snapshots.append((predicates[name], trace, key, {"a": 3, "b": 4, "c": 5}[key]))
            trace += key
    snapshots.append((lazy, trace, "a", 3))
    snapshots.extend(((outer, trace, None, None), (outer, "", None, None)))
    fixture = {
        "anchors": [*predicates.values(), lazy, outer],
        "calls": [[function, True], [function, False]],
        "results": [
            "b:b:b:b:b:b:null:a:abababccbcbabcab",
            "null:null:null:null:null:null:null:null:",
        ],
    }
    expected = [([STORE, line, function], {
        "continuationTrace": seen, "key": key, "value": value,
    }) for line, seen, key, value in snapshots]
    return fixture, expected


def collection_required_selection(source):
    function = "kotlin_collection_required_selection"
    body = method_lines(source, function)
    scans = (
        ("required first callback", "ab"), ("required iterable last callback", "abc"),
        ("required list last callback", "cb"), ("required array single callback", "abc"),
        ("required duplicate callback", "ab"), ("required missing callback", "abc"),
    )
    predicates = [(next(i for i, line in body if line.endswith(f"// {marker}")), keys) for marker, keys in scans]
    lazy = next(i for i, line in body if line.endswith("// deferred control callback"))
    outer = next(i for i, line in body if line.endswith("// after required selection"))
    trace = ""
    snapshots = []
    values = {"a": 3, "b": 4, "c": 5}
    for line, keys in predicates:
        for key in keys:
            snapshots.append((line, trace, key, values[key]))
            trace += key
    snapshots.extend(((outer, trace + "a", None, None), (outer, "", None, None)))
    fixture = {
        "anchors": [*(line for line, _ in predicates), lazy, outer],
        "calls": [[function, True], [function, False]],
        "results": [
            f"b:b:b:b:multiple:missing:a:{trace}a",
            "missing:missing:missing:missing:missing:missing:null:",
        ],
    }
    expected = [([STORE, line, function], {
        "continuationTrace": seen, "key": key, "value": value,
    }) for line, seen, key, value in snapshots]
    return fixture, expected


def collection_lookup_counts(source):
    function = "kotlin_collection_lookup_counts"
    body = method_lines(source, function)
    scans = (
        ("index first callback", "ab"), ("index last callback", "cb"),
        ("index missing array callback", "abc"), ("count iterable callback", "abc"),
        ("count map callback", "abc"), ("count primitive array callback", "abc"),
    )
    predicates = [(next(i for i, line in body if line.endswith(f"// {marker}")), keys) for marker, keys in scans]
    outer = next(i for i, line in body if line.endswith("// after lookup counts"))
    trace = ""
    snapshots = []
    values = {"a": 3, "b": 4, "c": 5}
    for lane, (line, keys) in enumerate(predicates):
        for key in keys:
            snapshots.append((line, trace, None if lane == 5 else key, values[key]))
            trace += "x" if lane == 5 else key
    snapshots.extend(((outer, trace, None, None), (outer, "", None, None)))
    fixture = {
        "anchors": [*(line for line, _ in predicates), outer],
        "calls": [[function, True], [function, False]],
        "results": [f"1:1:-1:2:2:2:3:{trace}", "-1:-1:-1:0:0:0:0:"],
    }
    expected = [([STORE, line, function], {
        "continuationTrace": seen, "key": key, "value": value,
    }) for line, seen, key, value in snapshots]
    return fixture, expected


def sequence_terminal_predicates(source):
    function = "kotlin_sequence_terminal_predicates"
    body = method_lines(source, function)
    scans = (("first", "ab"), ("last", "abc"), ("single", "ab"), ("index", "ab"),
             ("any", "ab"), ("all", "ab"), ("none", "ab"), ("count", "abc"))
    predicates = [(next(i for i, line in body if line.endswith(f"// sequence {name} callback")), keys)
                  for name, keys in scans]
    deferred = next(i for i, line in body if line.endswith("// deferred sequence callback"))
    outer = next(i for i, line in body if line.endswith("// after sequence terminals"))
    trace = ""
    snapshots = []
    values = {"a": 3, "b": 4, "c": 5}
    for line, keys in predicates:
        for key in keys:
            snapshots.append((line, trace, key, values[key]))
            trace += key
    snapshots.extend(((outer, trace + "a", None, None), (outer, "", None, None)))
    fixture = {
        "anchors": [*(line for line, _ in predicates), deferred, outer],
        "calls": [[function, True], [function, False]],
        "results": [f"b:b:null:1:true:false:false:2:a:{trace}a", "null:missing:null:-1:false:true:true:0:null:"],
    }
    expected = [([STORE, line, function], {
        "continuationTrace": seen, "key": key, "value": value,
    }) for line, seen, key, value in snapshots]
    return fixture, expected


def collection_nullable_transforms(source):
    function = "kotlin_collection_nullable_transforms"
    body = method_lines(source, function)
    scans = (
        ("val mapped =", "abc"), ("val indexed =", "abc"), ("val mapMapped =", "abc"),
        ("val first =", "ab"), ("val firstMap =", "abc"),
        ("items.firstNotNullOf {", "abc"), ("entries.firstNotNullOf {", "ab"),
    )
    predicates = [(next(i for i, line in body if marker in line) + 1, keys) for marker, keys in scans]
    lazy = next(i for i, line in body if "asSequence().mapNotNull" in line) + 1
    outer = next(i for i, line in body if 'val result =' in line)
    trace = ""
    snapshots = []
    for lane, (line, keys) in enumerate(predicates):
        for index, key in enumerate(keys):
            snapshots.append((line, trace, index if lane == 1 else None, key, {"a": 3, "b": 4, "c": 5}[key]))
            trace += key
    snapshots.extend(((outer, trace + "a", None, None, None), (outer, "", None, None, None)))
    fixture = {
        "anchors": [*(line for line, _ in predicates), lazy, outer],
        "calls": [[function, True], [function, False]],
        "results": [
            "[b=4]:[c=7]:[a=3]:b=4:c=5:missing:b=4:a=3:abcabcabcababcabcaba",
            "[]:[]:[]:null:null:missing:missing:null:",
        ],
    }
    expected = [([STORE, line, function], {
        "continuationTrace": seen, "index": index, "key": key, "value": value,
    }) for line, seen, index, key, value in snapshots]
    return fixture, expected


def collection_labeled_results(source):
    function = "kotlin_collection_labeled_results"
    body = method_lines(source, function)
    first, second, implicit = [
        next(i for i, line in body if f'continuationFilterValue(key, value, "{choice}")' in line)
        for choice in ("a", "b", "skip")
    ]
    outer = next(i for i, line in body if 'val result =' in line)
    callback_step = next(i for i, line in method_lines(source, "continuationFilterValue")
                         if line.strip() == "continuationTrace += key")
    fixture = {
        "anchors": [first, second, implicit, outer],
        "step_after": [first],
        "calls": [[function, True], [function, False]],
        "results": ["[(a, 3), (b, 4)]:abc", "[]:"],
    }
    snapshots = [
        (first, "", 0, "a", 3), (callback_step, "", 0, "a", 3),
        (second, "a", 1, "b", 31), (implicit, "ab", 2, "c", 5),
        (outer, "abc", None, None, None), (outer, "", None, None, None),
    ]
    expected = [([STORE, line, function], {
        "continuationTrace": seen, "position": position, "key": key, "value": value,
    }) for line, seen, position, key, value in snapshots]
    return fixture, expected


def fold_accumulation_results(source):
    function = "kotlin_fold_accumulation_results"
    body = method_lines(source, function)
    modes = (
        ("fold", "F", "abc", False), ("forward", "I", "abc", True),
        ("reverse", "R", "cba", False), ("reverseIndexed", "Q", "cba", True),
        ("running", "S", "abc", False), ("runningIndexed", "U", "abc", True),
        ("scan", "X", "abc", False), ("scanIndexed", "Y", "abc", True),
    )
    lines = {name: next(i for i, line in body if f"val {name} =" in line) + 1 for name, *_ in modes}
    callback_step = next(i for i, line in method_lines(source, "continuationFoldElement")
                         if line.strip() == "continuationTrace += key")
    lazy = next(i for i, line in body if "val lazy =" in line) + 1
    outer = next(i for i, line in body if "val result =" in line)
    fixture = {
        "anchors": [*lines.values(), lazy, outer],
        "step_after": [lines["reverseIndexed"]],
        "calls": [[function, True], [function, False]],
        "results": [
            "33:37:39:49:[1, 5, 14, 33]:[1, 5, 15, 37]:[1, 5, 14, 33]:[1, 5, 15, 37]:[1, 5]:FabcIabcRcbaQcbaSabcUabcXabcYabcLa",
            "1:1:1:1:[1]:[1]:[1]:[1]:[1]:FIRQSUXYL",
        ],
    }
    trace = ""
    snapshots = []
    for name, tag, keys, indexed in modes:
        accumulator = 1
        trace += tag
        for key in keys:
            position = "abc".index(key) if indexed else None
            value = {"a": 3, "b": 4, "c": 5}[key]
            state = (trace, position, accumulator, key, value)
            snapshots.append((lines[name], *state))
            if name == "reverseIndexed":
                # The ordinary helper's source stop is outside the inline callback's locals.
                snapshots.append((callback_step, trace, None, None, None, None))
            trace += key
            accumulator = accumulator * 2 + value + (position or 0)
    snapshots.extend(((outer, trace + "La", None, None, None, None),
                      (outer, "FIRQSUXYL", None, None, None, None)))
    expected = [([STORE, line, function], {
        "continuationTrace": seen, "position": position, "accumulator": accumulator, "key": key, "value": value,
    }) for line, seen, position, accumulator, key, value in snapshots]
    return fixture, expected


def reduction_results(source):
    function = "kotlin_reduction_results"
    body = method_lines(source, function)
    modes = (
        ("F", False, False), ("I", True, False), ("R", False, True), ("Q", True, True),
        ("N", False, False), ("O", True, False), ("P", False, True), ("Z", True, True),
        ("A", False, False), ("B", True, False),
    )
    lines = {tag: next(i for i, line in body if f'continuationReduceElement("{tag}",' in line) for tag, *_ in modes}
    step = next(i for i, line in method_lines(source, "continuationReduceElement") if 'continuationTrace += "$tag$item"' in line)
    lazy = next(i for i, line in body if 'continuationReduceElement("L",' in line)
    outer = next(i for i, line in body if "val result =" in line)
    fixture = {
        "anchors": [*lines.values(), lazy, outer],
        "step_after": [lines["B"]],
        "calls": [[function, 2], [function, 1], [function, 0]],
        "integer_arguments": True,
        "results": [
            "25:29:31:33:25:29:31:33:[3, 10, 25]:[3, 11, 29]:[3, 11]:F4F5I4I5R4R3Q4Q3N4N5O4O5P4P3Z4Z3A4A5B4B5L4",
            "3:3:3:3:3:3:3:3:[3]:[3]:[3]:",
            "empty:empty:empty:empty:null:null:null:null:[]:[]:[]:",
        ],
    }
    trace = ""
    snapshots = []
    items = [3, 4, 5]
    for tag, indexed, reverse in modes:
        accumulator = items[-1] if reverse else items[0]
        for i in (range(1, -1, -1) if reverse else range(1, len(items))):
            item = items[i]
            snapshots.append((lines[tag], trace, i if indexed else None, accumulator, item))
            if tag == "B":
                snapshots.append((step, trace, None, None, None))
            trace += f"{tag}{item}"
            accumulator = accumulator * 2 + item + (i if indexed else 0)
    snapshots.extend(((outer, trace + "L4", None, None, None),
                      (outer, "", None, None, None), (outer, "", None, None, None)))
    expected = [([STORE, line, function], {
        "continuationTrace": seen, "position": position, "accumulator": accumulator, "item": item,
    }) for line, seen, position, accumulator, item in snapshots]
    return fixture, expected


def sequence_terminal_accumulation(source):
    function = "kotlin_sequence_terminal_accumulation"
    body = method_lines(source, function)
    lanes = (("F", True, False), ("I", True, True), ("R", False, False),
             ("Q", False, True), ("N", False, False), ("O", False, True))
    lines = {tag: next(i for i, line in body if f'continuationReduceElement("{tag}",' in line)
             for tag, *_ in lanes}
    deferred = [next(i for i, line in body if f'continuationReduceElement("{tag}",' in line)
                for tag in ("S", "A")]
    helper = next(i for i, line in method_lines(source, "continuationReduceElement")
                  if 'continuationTrace += "$tag$item"' in line)
    outer = next(i for i, line in body if line.endswith("// after terminal accumulation"))
    fixture = {
        "anchors": [*lines.values(), *deferred, outer], "step_after": [lines["I"]],
        "calls": [[function, 2], [function, 1], [function, 0]], "integer_arguments": True,
        "results": [
            "33:37:25:29:25:29:[1, 5]:[3, 11]:F3F4F5I3I4I5R4R5Q4Q5N4N5O4O5S3A4",
            "5:5:3:3:3:3:[1, 5]:[3]:F3I3S3",
            "1:1:empty:empty:null:null:[1]:[]:",
        ],
    }
    snapshots = []
    for items, tail in (([3, 4, 5], "S3A4"), ([3], "S3"), ([], "")):
        trace = ""
        for tag, seeded, indexed in lanes:
            if not items:
                continue
            accumulator = 1 if seeded else items[0]
            for index in range(0 if seeded else 1, len(items)):
                item = items[index]
                snapshots.append((lines[tag], trace, index if indexed else None, accumulator, item))
                if tag == "I":
                    snapshots.append((helper, trace, None, None, None))
                trace += f"{tag}{item}"
                accumulator = accumulator * 2 + item + (index if indexed else 0)
        snapshots.append((outer, trace + tail, None, None, None))
    expected = [([STORE, line, function], {
        "continuationTrace": seen, "position": position, "accumulator": accumulator, "item": item,
    }) for line, seen, position, accumulator, item in snapshots]
    return fixture, expected


def association_results(source):
    function = "kotlin_association_results"
    body = method_lines(source, function)
    tags = "ABCDKV"
    lines = {tag: next(i for i, line in body if f'("{tag}",' in line) for tag in tags}
    helper = method_lines(source, "continuationAssociationEntry")
    step = next(i for i, line in helper if 'continuationTrace += "$tag$key$value"' in line)
    sequence = next(i for i, line in body if '("S",' in line)
    outer = next(i for i, line in body if "val result =" in line)
    fixture = {
        "anchors": [*lines.values(), sequence, outer],
        "step_after": [lines["V"]],
        "calls": [[function, True], [function, False]],
        "results": [
            "{1=50, 0=40}:{1=5, 0=4}:{3=30, 4=40, 5=50}:{1=[3, 5], 0=[4]}:"
            "{0=5, 1=4}:{a=4, bb=6, ccc=8}:{3=30}:A3A4A5B3B4B5C3C4C5D3D4D5Ka3Kbb4Kccc5Va3Vbb4Vccc5S3",
            "{}:{}:{}:{}:{}:{}:{}:",
        ],
    }
    trace = ""
    expected = []

    def stop(line, item=None, key=None, value=None):
        expected.append(([STORE, line, function], {
            "continuationTrace": trace, "item": item, "key": key, "value": value,
        }))

    for tag in "ABCD":
        for item in (3, 4, 5):
            stop(lines[tag], item=item)
            trace += f"{tag}{item}"
    for tag in "KV":
        for key, value in (("a", 3), ("bb", 4), ("ccc", 5)):
            stop(lines[tag], key=key, value=value)
            if tag == "V":
                stop(step)
            trace += f"{tag}{key}{value}"
    stop(sequence, item=3)
    trace += "S3"
    stop(outer)
    trace = ""
    stop(outer)
    return fixture, expected


def paired_collection_results(source):
    function = "kotlin_paired_collection_results"
    body = method_lines(source, function)
    lines = {tag: next(i for i, line in body if f'("{tag}",' in line) for tag in "AVGLM"}
    lines["W"] = next(i for i, line in body if "(continuationGroupedValue(valueItem))" in line)
    step = next(i for i, line in method_lines(source, "continuationGroupedValue") if 'continuationTrace += "W$item"' in line)
    outer = next(i for i, line in body if "val result =" in line)
    fixture = {
        "anchors": [*lines.values(), outer],
        "step_after": [lines["W"]],
        "calls": [[function, 2], [function, 1], [function, 0]],
        "integer_arguments": True,
        "results": [
            "{1=50, 0=40}:{1=[300, null], 0=[400]}:{30=30}:A3V3A4V4A5V5G3W3G4W4G5W5L3M3",
            "halt:A3V3A4",
            "{}:{}:{}:",
        ],
    }
    trace = ""
    expected = []

    def stop(line, key=None, value=None):
        expected.append(([STORE, line, function], {
            "continuationTrace": trace, "keyItem": key, "valueItem": value,
        }))

    for key_tag, value_tag in (("A", "V"), ("G", "W")):
        for item in (3, 4, 5):
            stop(lines[key_tag], key=item)
            trace += f"{key_tag}{item}"
            stop(lines[value_tag], value=item)
            if value_tag == "W":
                stop(step)
            trace += f"{value_tag}{item}"
    stop(lines["L"], key=3)
    trace += "L3"
    stop(lines["M"], value=3)
    trace += "M3"
    stop(outer)
    trace = ""
    stop(lines["A"], key=3)
    trace += "A3"
    stop(lines["V"], value=3)
    trace += "V3"
    stop(lines["A"], key=4)
    trace = ""
    stop(outer)
    return fixture, expected


def sequence_materializing_callbacks(source):
    function = "kotlin_sequence_materializing_callbacks"
    body = method_lines(source, function)
    lines = {tag: next(i for i, line in body if f'("{tag}",' in line)
             for tag in "AVKTGL"}
    lines["W"] = next(i for i, line in body if "(continuationGroupedValue(valueItem))" in line)
    outer = next(i for i, line in body if line.endswith("// after sequence materialization"))
    fixture = {
        "anchors": [*lines.values(), outer],
        "calls": [[function, 2], [function, 1], [function, 0]], "integer_arguments": True,
        "results": [
            "{1=50, 0=40}:{3=30, 4=40, 5=50}:{1=50, 0=40}:{1=[300, null], 0=[400]}:[3]:"
            "A3A4A5V3V4V5K3T3K4T4K5T5G3W3G4W4G5W5L3",
            "halt:A3A4A5V3V4V5K3T3K4",
            "{}:{}:{}:{}:[]:",
        ],
    }
    expected = []
    for mode in (2, 1, 0):
        trace = ""

        def stop(line, item=None, key=None, value=None):
            expected.append(([STORE, line, function], {
                "continuationTrace": trace, "item": item, "keyItem": key, "valueItem": value,
            }))

        if mode:
            for tag in "AV":
                for item in (3, 4, 5):
                    stop(lines[tag], item=item)
                    trace += f"{tag}{item}"
            for item in ((3, 4, 5) if mode == 2 else (3, 4)):
                stop(lines["K"], key=item)
                trace += f"K{item}"
                if mode == 1 and item == 4:
                    break
                stop(lines["T"], value=item)
                trace += f"T{item}"
        if mode == 1:
            continue

        if mode == 2:
            for item in (3, 4, 5):
                stop(lines["G"], key=item)
                trace += f"G{item}"
                stop(lines["W"], value=item)
                trace += f"W{item}"
            trace += "L3"
        stop(outer)
    return fixture, expected


def sequence_destination_transforms(source):
    function = "kotlin_sequence_destination_transforms"
    body = method_lines(source, function)
    lanes = (("sequence destination map", "abc"), ("sequence destination optional", "abc"),
             ("sequence destination filter", "abc"), ("sequence first mapped", "ab"),
             ("sequence missing mapped", "abc"))
    lines = [(next(i for i, line in body if line.endswith(f"// {marker}")), keys) for marker, keys in lanes]
    deferred = next(i for i, line in body if line.endswith("// sequence deferred transform"))
    outer = next(i for i, line in body if line.endswith("// after sequence destination"))
    fixture = {
        "anchors": [*(line for line, _ in lines), deferred, outer],
        "calls": [[function, True], [function, False]],
        "results": [
            "[seed, a=3, b=5, c=7]:[base, b=4]:[(seed, 0), (a, 3), (c, 5)]:b=4:missing:a=3:true:abcabcabcababca",
            "[seed]:[base]:[(seed, 0)]:null:missing:null:true:",
        ],
    }
    trace = ""
    snapshots = []
    values = {"a": 3, "b": 4, "c": 5}
    for lane, (line, keys) in enumerate(lines):
        for index, key in enumerate(keys):
            snapshots.append((line, trace, index if lane == 0 else None, key, values[key]))
            trace += key
    snapshots.extend(((outer, trace + "a", None, None, None), (outer, "", None, None, None)))
    expected = [([STORE, line, function], {
        "continuationTrace": seen, "position": position, "key": key, "value": value,
    }) for line, seen, position, key, value in snapshots]
    return fixture, expected


def sequence_map_destinations(source):
    function = "kotlin_sequence_map_destinations"
    body = method_lines(source, function)
    lines = {tag: next(i for i, line in body if f'("{tag}",' in line) for tag in "AKTGL"}
    lines["W"] = next(i for i, line in body if "(continuationGroupedValue(valueItem))" in line)
    helper = next(i for i, line in method_lines(source, "continuationGroupedValue")
                  if 'continuationTrace += "W$item"' in line)
    outer = next(i for i, line in body if line.endswith("// after map destinations"))
    fixture = {
        "anchors": [*lines.values(), outer], "step_after": [lines["W"]],
        "calls": [[function, 2], [function, 1], [function, 0]], "integer_arguments": True,
        "results": [
            "{9=90, 1=50, 0=40}:{9=90, 1=50, 0=40}:{1=[99, 300, null], 0=[400]}:[3]:true:"
            "A3A4A5K3T3K4T4K5T5G3W3G4W4G5W5L3",
            "halt:{9=90, 1=50, 0=40}:{9=90, 1=30}:A3A4A5K3T3K4",
            "{9=90}:{9=90}:{1=[99]}:[]:true:",
        ],
    }
    expected = []
    for mode in (2, 1, 0):
        trace = ""

        def stop(line, item=None, key=None, value=None):
            expected.append(([STORE, line, function], {
                "continuationTrace": trace, "item": item, "keyItem": key, "valueItem": value,
            }))

        if mode:
            for item in (3, 4, 5):
                stop(lines["A"], item=item)
                trace += f"A{item}"
            for item in ((3, 4, 5) if mode == 2 else (3, 4)):
                stop(lines["K"], key=item)
                trace += f"K{item}"
                if mode == 1 and item == 4:
                    break
                stop(lines["T"], value=item)
                trace += f"T{item}"
        if mode == 1:
            continue
        if mode == 2:
            for item in (3, 4, 5):
                stop(lines["G"], key=item)
                trace += f"G{item}"
                stop(lines["W"], value=item)
                stop(helper)
                trace += f"W{item}"
            trace += "L3"
        stop(outer)
    return fixture, expected



def indexed_map_watch(source):
    sequence, text = "kotlin_sequence_map_destinations", "kotlin_text_associations"
    seq_line = next(line for line, code in method_lines(source, sequence) if code.endswith("// after map destinations"))
    text_line = next(line for line, code in method_lines(source, text) if code.endswith("// after text associations"))
    expected = [
        ([STORE, seq_line, sequence], {"associated": {"9": 90, "1": 50, "0": 40},
                                     "grouped": {"1": [99, 300, None], "0": [400]}}),
        ([STORE, seq_line, sequence], {"associated": {"9": 90}, "grouped": {"1": [99]}}),
        ([STORE, text_line, text], {"indexed": {"0": "a", "1": "中"},
                                  "grouped": {"0": ["seed", "a", None, "a"], "1": ["中"]}}),
        ([STORE, text_line, text], {"indexed": {}, "grouped": {"0": ["seed"]}}),
    ]
    seq_query = "associated[9] + grouped[1][0]"
    text_query = 'str(grouped[0][0]) + ":" + str(typeof(indexed))'
    return {
        "anchors": [seq_line, text_line],
        "calls": [[sequence, 2], [sequence, 0], [text, 2], [text, 0]], "integer_arguments": True,
        "results": [
            "{9=90, 1=50, 0=40}:{9=90, 1=50, 0=40}:{1=[99, 300, null], 0=[400]}:[3]:true:"
            "A3A4A5K3T3K4T4K5T5G3W3G4W4G5W5L3",
            "{9=90}:{9=90}:{1=[99]}:[]:true:",
            "{a=0=a, 中=0=中, b=0=b}:{0=a, 1=中}:{0=[seed, a, null, a], 1=[中]}:9=a:true:"
            "a中baKaK中KbKaGaVaG中V中GbVbGaVaa",
            "{}:{}:{0=[seed]}:null:true:",
        ],
        "record_full_stack": True, "expected_full_stacks": [[3, *frame] for frame, _ in expected],
        "evaluation_queries": {seq_line: seq_query, text_line: text_query},
        "expected_evaluations": [[seq_line, seq_query, 189], [seq_line, seq_query, 189],
                                 [text_line, text_query, "seed:27"], [text_line, text_query, "seed:27"]],
        "per_stop_locals": True, "unique_locals": ["associated", "indexed", "grouped"],
    }, expected



def integer_map_watch_boundaries(source):
    function = "kotlin_debug_integer_dictionary"
    line = next(line for line, text in method_lines(source, function)
                if text.endswith("// inspect native integer dictionary"))
    frame = [STORE, line, function]
    unavailable = "<collection unavailable>"
    values = [
        {"-9223372036854775808": "low", "9223372036854775807": "high", "text": "mixed"},
        unavailable, unavailable, "<collection exceeds debug limit>",
    ]
    expression = "typeof(rows)"
    return {
        "anchors": [line], "calls": [[function, mode] for mode in ("wide", "collision", "custom", "budget")],
        "results": ["3:0", "2:0", "1:0", "65:0"],
        "record_full_stack": True, "expected_full_stacks": [[3, *frame]] * 4,
        "evaluation_queries": {line: expression},
        "expected_evaluations": [[line, expression, kind] for kind in (27, 4, 4, 4)],
        "per_stop_locals": True, "unique_locals": ["rows"],
    }, [(frame, {"rows": rows}) for rows in values]


def text_predicates(source):
    function = "kotlin_text_predicates"
    body = method_lines(source, function)
    lanes = (("reverse index", "ab中"), ("count", "a中ba"), ("indexed filter", "a中ba"),
             ("partition", "a中ba"), ("missing first", "a中ba"))
    lines = [(next(i for i, line in body if line.endswith(f"// text {marker}")), letters)
             for marker, letters in lanes]
    outer = next(i for i, line in body if line.endswith("// after text predicates"))
    fixture = {
        "anchors": [*(line for line, _ in lines), outer],
        "calls": [[function, True], [function, False]],
        "results": ["1:2:a中a:(中, aba):missing:ab中a中baa中baa中baa中ba", "-1:0::(, ):missing:"],
    }
    trace = ""
    snapshots = []
    for lane, (line, letters) in enumerate(lines):
        for index, letter in enumerate(letters):
            snapshots.append((line, trace, letter, index if lane == 2 else None))
            trace += letter
    snapshots.extend(((outer, trace, None, None), (outer, "", None, None)))
    expected = [([STORE, line, function], {
        "continuationTrace": seen, "letter": letter, "position": position,
    }) for line, seen, letter, position in snapshots]
    return fixture, expected


def text_transforms(source):
    function = "kotlin_text_transforms"
    body = method_lines(source, function)
    markers = ("map transform", "indexed transform", "optional destination", "optional indexed")
    lines = [next(i for i, line in body if line.endswith(f"// text {marker}")) for marker in markers]
    deferred = next(i for i, line in body if line.endswith("// text deferred map"))
    helper = next(i for i, line in method_lines(source, "continuationTextRender") if "continuationTrace += letter" in line)
    outer = next(i for i, line in body if line.endswith("// after text transforms"))
    fixture = {
        "anchors": [*lines, deferred, outer], "step_after": [lines[1]],
        "calls": [[function, True], [function, False]],
        "results": [
            "[0=a, 0=中, 0=b, 0=a]:[0=a, 1=中, 2=b, 3=a]:[seed, 0=a, 0=中, 0=a]:[0=a, 1=中, 3=a]:"
            "9=a:true:a中baa中baa中baa中baa",
            "[]:[]:[seed]:[]:null:true:",
        ],
    }
    trace = ""
    snapshots = []
    for lane, line in enumerate(lines):
        for index, letter in enumerate("a中ba"):
            snapshots.append((line, trace, letter, index if lane in {1, 3} else None))
            if lane == 1:
                snapshots.append((helper, trace, None, None))
            trace += letter
    snapshots.extend(((outer, trace + "a", None, None), (outer, "", None, None)))
    expected = [([STORE, line, function], {
        "continuationTrace": seen, "letter": letter, "position": position,
    }) for line, seen, letter, position in snapshots]
    return fixture, expected


def text_accumulation(source):
    function = "kotlin_text_accumulation"
    body = method_lines(source, function)
    lanes = (("F", True, False), ("R", True, True), ("N", False, True),
             ("Q", False, False), ("S", True, False))
    lines = {tag: next(i for i, line in body if f'("{tag}",' in line) for tag, *_ in lanes}
    deferred = next(i for i, line in body if 'continuationTextAccumulate("L",' in line)
    helper = next(i for i, line in method_lines(source, "continuationTextAccumulate")
                  if 'continuationTrace += "$tag$letter"' in line)
    outer = next(i for i, line in body if line.endswith("// after text accumulation"))
    fixture = {
        "anchors": [*lines.values(), deferred, outer], "step_after": [lines["R"]],
        "calls": [[function, 2], [function, 1], [function, 0]], "integer_arguments": True,
        "results": [
            "seed0a1中2b:seed2b1中0a:中:中:[seed, seed0a, seed0a1中, seed0a1中2b]:[seed, seed0a]:"
            "FaF中FbRbR中RaN1b中N0中aQ1a中Q2中bSaS中SbLa",
            "seed0a:seed0a:a:a:[seed, seed0a]:[seed, seed0a]:FaRaSaLa",
            "seed:seed:null:missing:[seed]:[seed]:",
        ],
    }
    snapshots = []
    for characters in ("a中b", "a", ""):
        trace = ""
        for tag, seeded, reverse in lanes:
            if not characters:
                continue
            positions = list(range(len(characters)))
            if reverse:
                positions.reverse()
            accumulated = "seed" if seeded else characters[positions.pop(0)]
            for position in positions:
                letter = characters[position]
                snapshots.append((lines[tag], trace, position, letter, accumulated))
                if tag == "R":
                    snapshots.append((helper, trace, None, None, None))
                if seeded:
                    trace += f"{tag}{letter}"
                    accumulated += f"{position}{letter}"
                else:
                    trace += f"{tag}{position}{accumulated}{letter}"
                    accumulated = max(accumulated, letter)
        snapshots.append((outer, trace + ("La" if characters else ""), None, None, None))
    expected = [([STORE, line, function], {
        "continuationTrace": seen, "position": position, "letter": letter, "accumulator": accumulated,
    }) for line, seen, position, letter, accumulated in snapshots]
    return fixture, expected


def text_associations(source):
    function = "kotlin_text_associations"
    body = method_lines(source, function)
    lines = {
        "pair": next(i for i, line in body if "letter to continuationTextRender(letter, 0)" in line),
        "key": next(i for i, line in body if 'continuationTextKey("K", letter)' in line),
        "group_key": next(i for i, line in body if 'continuationTextKey("G", keyLetter)' in line),
        "group_value": next(i for i, line in body if "continuationTextGroup(valueLetter)" in line),
    }
    deferred = next(i for i, line in body if line.endswith("// deferred text association control"))
    outer = next(i for i, line in body if line.endswith("// after text associations"))
    fixture = {
        "anchors": [*lines.values(), deferred, outer],
        "calls": [[function, 2], [function, 1], [function, 0]], "integer_arguments": True,
        "results": [
            "{a=0=a, 中=0=中, b=0=b}:{0=a, 1=中}:{0=[seed, a, null, a], 1=[中]}:9=a:true:"
            "a中baKaK中KbKaGaVaG中V中GbVbGaVaa",
            "halt:{0=[seed, a], 1=[中]}:a中baKaK中KbKaGaVaG中V中Gb",
            "{}:{}:{0=[seed]}:null:true:",
        ],
    }
    snapshots = []
    for mode in (2, 1, 0):
        trace = ""
        if mode:
            for letter in "a中ba":
                snapshots.append((lines["pair"], trace, letter, None, None))
                trace += letter
            for letter in "a中ba":
                snapshots.append((lines["key"], trace, letter, None, None))
                trace += f"K{letter}"
            for letter in "a中ba":
                snapshots.append((lines["group_key"], trace, None, letter, None))
                trace += f"G{letter}"
                if mode == 1 and letter == "b":
                    break
                snapshots.append((lines["group_value"], trace, None, None, letter))
                trace += f"V{letter}"
        if mode != 1:
            snapshots.append((outer, trace + ("a" if mode else ""), None, None, None))
    expected = [([STORE, line, function], {
        "continuationTrace": seen, "letter": letter, "keyLetter": key, "valueLetter": value,
    }) for line, seen, letter, key, value in snapshots]
    return fixture, expected


def text_extrema(source):
    function = "kotlin_text_extrema"
    body = method_lines(source, function)
    lines = {tag: next(i for i, line in body if f'continuationTextScore("{tag}",' in line) for tag in "BMOL"}
    helper = next(i for i, line in method_lines(source, "continuationTextScore")
                  if 'continuationTrace += "$tag$letter"' in line)
    outer = next(i for i, line in body if line.endswith("// after text extrema"))
    fixture = {
        "anchors": [*lines.values(), outer], "step_after": [lines["O"]],
        "calls": [[function, 2], [function, 1], [function, 0]], "integer_arguments": True,
        "results": [
            "b:8.0:-1:2:BaB中BbBaMaM中MbMaOaO中ObOaLa",
            "中:8.0:8:8:M中O中L中",
            "null:empty:null:null:",
        ],
    }
    expected = []
    for characters in ("a中ba", "中", ""):
        trace = ""
        for tag in ("BMO" if len(characters) > 1 else "MO"):
            for letter in characters:
                expected.append(([STORE, lines[tag], function], {"continuationTrace": trace, "letter": letter}))
                if tag == "O":
                    expected.append(([STORE, helper, function], {"continuationTrace": trace, "letter": None}))
                trace += f"{tag}{letter}"
        trace += f"L{characters[0]}" if characters else ""
        expected.append(([STORE, outer, function], {"continuationTrace": trace, "letter": None}))
    return fixture, expected


def text_actions(source):
    function = "kotlin_text_actions"
    body = method_lines(source, function)
    lines = {tag: next(i for i, line in body if f'continuationTextScore("{tag}",' in line) for tag in "FIOPL"}
    outer = next(i for i, line in body if line.endswith("// after text actions"))
    fixture = {
        "anchors": [*(lines[tag] for tag in "FIOP"), outer],
        "calls": [[function, 2], [function, 1], [function, 0]], "integer_arguments": True,
        "results": [
            "true:true:a:FaF中FbIaI中IbOaO中ObPaP中PbLa",
            "halt:FaF中FbIaI中IbOaO中ObPa",
            "true:true:null:",
        ],
    }
    expected = []
    for mode in (2, 1, 0):
        trace = ""
        if mode:
            for tag in "FIOP":
                for position, letter in enumerate("a中b" if mode == 2 or tag != "P" else "a"):
                    expected.append(([STORE, lines[tag], function], {
                        "continuationTrace": trace, "letter": letter,
                        "position": position if tag in "IP" else None,
                    }))
                    trace += f"{tag}{letter}"
        if mode != 1:
            expected.append(([STORE, outer, function], {
                "continuationTrace": trace + ("La" if mode else ""), "letter": None, "position": None,
            }))
    return fixture, expected


def sequence_actions(source):
    function = "kotlin_sequence_actions"
    body = method_lines(source, function)
    lines = {tag: next(i for i, line in body if f'continuationReduceElement("{tag}",' in line) for tag in "FIL"}
    outer = next(i for i, line in body if line.endswith("// after sequence actions"))
    fixture = {
        "anchors": [*lines.values(), outer],
        "calls": [[function, 2], [function, 1], [function, 0]], "integer_arguments": True,
        "results": ["30:3:F3F5F7I3I5I7L3", "halt:18:F3F5F7I3", "0:null:"],
    }
    expected = []
    for mode in (2, 1, 0):
        trace = ""
        total = 0
        if mode:
            for tag in "FI":
                for position, item in enumerate((3, 5, 7) if mode == 2 or tag == "F" else (3,)):
                    expected.append(([STORE, lines[tag], function], {
                        "continuationTrace": trace, "item": item,
                        "position": position if tag == "I" else None, "total": total,
                    }))
                    trace += f"{tag}{item}"
                    total += item
        if mode != 1:
            expected.append(([STORE, outer, function], {
                "continuationTrace": trace + ("L3" if mode else ""), "item": None, "position": None, "total": total,
            }))
    return fixture, expected


def collection_unit_actions(source):
    function = "kotlin_collection_unit_actions"
    body = method_lines(source, function)
    map_line = next(i for i, line in body if line.endswith("// map action argument"))
    array_line = next(i for i, line in body if line.endswith("// primitive array action argument"))
    outer = next(i for i, line in body if line.endswith("// after collection Unit actions"))
    fixture = {
        "anchors": [map_line, array_line, outer],
        "calls": [[function, 2], [function, 1], [function, 0]], "integer_arguments": True,
        "results": ["30:a3;中8;b15;I3I5I7", "halt:18:a3;中8;b15;I3", "0:"],
    }
    expected = []
    for mode in (2, 1, 0):
        trace = ""
        total = 0
        if mode:
            for key, item in (("a", 3), ("中", 5), ("b", 7)):
                expected.append(([STORE, map_line, function], {
                    "continuationTrace": trace, "key": key, "item": item, "position": None, "total": total,
                }))
                trace += f"{key}{item + total};"
                total += item
            for position, item in enumerate((3, 5, 7) if mode == 2 else (3,)):
                expected.append(([STORE, array_line, function], {
                    "continuationTrace": trace, "key": None, "item": item, "position": position, "total": total,
                }))
                trace += f"I{item}"
                total += item
        if mode != 1:
            expected.append(([STORE, outer, function], {
                "continuationTrace": trace, "key": None, "item": None, "position": None, "total": total,
            }))
    return fixture, expected


def callback_transfers(source):
    function = "kotlin_callback_transfer_locals"
    body = method_lines(source, function)
    markers = ("local callback return operand", "nonlocal callback return operand",
               "callback throw operand", "after callback transfers", "callback transfer catch")
    anchors = [next(i for i, line in body if line.endswith(f"// {marker}")) for marker in markers]
    fixture = {
        "anchors": anchors,
        "calls": [call for mode in (3, 2, 1, 0) for call in
                  ([function, mode], ["kotlin_conditional_assignment_trace"])],
        "integer_arguments": True,
        "results": ["[l:0:3, p:1:5]:lp", "lpf", "e:1:5:le", "lef", "n:1:5", "lnf", "[]:", "f"],
    }
    normal, early_return, thrown, after, caught = anchors
    expected = [([STORE, line, function], {
        "continuationTrace": trace, "position": position, "item": item,
    }) for line, trace, position, item in (
        (normal, "", 0, 3), (after, "lp", None, None),
        (normal, "", 0, 3), (thrown, "l", 1, 5), (caught, "le", None, None),
        (normal, "", 0, 3), (early_return, "l", 1, 5),
        (after, "", None, None),
    )]
    return fixture, expected


def callback_branch_locals(source):
    function = "kotlin_callback_branch_locals"
    body = method_lines(source, function)
    markers = ("callback initializer operand", "callback shadowed branch operand",
               "callback final result", "after callback branch")
    anchors = [next(i for i, line in body if line.endswith(f"// {marker}")) for marker in markers]
    initial, shadowed, final, outer = anchors
    fixture = {
        "anchors": anchors,
        "calls": [[function, 2], [function, 1], [function, 0]], "integer_arguments": True,
        "results": [
            "[3, 6]:11:a0=3;c0=3;a1=5;c1=5;",
            "[3, 6]:33:a0=3;b0=13;c0=3;a1=5;b1=15;c1=5;",
            "[]:0:",
        ],
    }
    expected = []
    for mode in (2, 1, 0):
        trace = ""
        total = 0

        def stop(line, position=None, item=None):
            expected.append(([STORE, line, function], {
                "continuationTrace": trace, "position": position, "item": item, "total": total,
            }))

        if mode:
            for position, item in enumerate((3, 5)):
                stop(initial, position, item)
                trace += f"a{position}={item};"
                if mode == 1:
                    stop(shadowed, position, item + 10)
                    trace += f"b{position}={item + 10};"
                    total += 2 + item + 10 + position
                else:
                    total += 1 + item + position
                stop(final, position, item)
                trace += f"c{position}={item};"
        stop(outer)
    return fixture, expected


def callback_operands(source):
    function = "kotlin_callback_operand_locals"
    body = method_lines(source, function)
    markers = ("callback safe selector after receiver", "callback split comparison after left",
               "callback split type after operand", "after callback operands")
    anchors = [next(i for i, line in body if line.endswith(f"// {marker}")) for marker in markers]
    safe, comparison, type_operand, outer = anchors
    fixture = {
        "anchors": anchors,
        "calls": [[function, 2], [function, 1], [function, 0]], "integer_arguments": True,
        "results": ["[3:true:3, 5:false:5]:slraslra", "[3:true:3, null:false:null]:slraslra", "[]:"],
    }
    expected = []
    for mode in (2, 1, 0):
        trace = ""

        def stop(line, position=None, item=None):
            expected.append(([STORE, line, function], {
                "continuationTrace": trace, "position": position, "item": item,
            }))

        if mode:
            for position, item in enumerate((3, 5)):
                trace += "s"
                if mode == 2 or position == 0:
                    stop(safe, position, item)
                trace += "l"
                stop(comparison, position, item)
                trace += "ra"
                stop(type_operand, position, item)
        stop(outer)
    return fixture, expected


def nested_callback_bindings(source):
    function = "kotlin_nested_callback_bindings"
    body = method_lines(source, function)
    markers = ("nested callback shadow", "nested callback restored capture",
               "deferred nested callback control", "after nested callback bindings")
    anchors = [next(i for i, line in body if line.endswith(f"// {marker}")) for marker in markers]
    shadow, restored, _, outer = anchors
    fixture = {
        "anchors": anchors,
        "calls": [[function, 1], [function, 0]], "integer_arguments": True,
        "results": ["[22, 34]:n0=13;r0=3;d0=3;f0=3;n1=15;r1=5;d1=5;f1=5;", "[]:"],
    }
    expected = [([STORE, line, function], {
        "continuationTrace": trace, "position": position, "item": item,
    }) for line, trace, position, item in (
        (shadow, "", 0, 13), (restored, "n0=13;", 0, 3),
        (shadow, "n0=13;r0=3;d0=3;f0=3;", 1, 15),
        (restored, "n0=13;r0=3;d0=3;f0=3;n1=15;", 1, 5),
        (outer, "n0=13;r0=3;d0=3;f0=3;n1=15;r1=5;d1=5;f1=5;", None, None),
        (outer, "", None, None),
    )]
    return fixture, expected


def inline_parameter_shadow(source):
    function = "kotlin_inline_parameter_shadow"
    body = method_lines(source, function)
    markers = ("inline formal shadow operand", "original formal restored", "after inline formal scope")
    anchors = [next(i for i, line in body if line.endswith(f"// {marker}")) for marker in markers]
    inner, restored, outer = anchors
    fixture = {
        "anchors": anchors, "present_locals": {inner: ["position", "item"]},
        "calls": [[function, 2], [function, 1], [function, 0]], "integer_arguments": True,
        "results": ["[16, 6]:i0=13;o0=3;i1=-1;o1=5;", "[16, 22]:i0=13;o0=3;i1=15;o1=5;", "[]:"],
    }
    expected = []
    for shifted in ((13, None), (13, 15), ()):
        trace = ""
        for position, (original, replacement) in enumerate(zip((3, 5), shifted)):
            expected.append(([STORE, inner, function], {
                "continuationTrace": trace, "position": position, "item": replacement,
            }))
            trace += f"i{position}={replacement if replacement is not None else -1};"
            expected.append(([STORE, restored, function], {
                "continuationTrace": trace, "position": position, "item": original,
            }))
            trace += f"o{position}={original};"
        expected.append(([STORE, outer, function], {
            "continuationTrace": trace, "position": None, "item": None,
        }))
    return fixture, expected


def standalone_inline_formals(source):
    function = "kotlin_standalone_inline_formals"
    body = method_lines(source, function)
    markers = ("standalone nested formals", "standalone parent formal",
               "standalone caller local", "after standalone inline formals")
    anchors = [next(i for i, line in body if line.endswith(f"// {marker}")) for marker in markers]
    inner, parent, caller, after = anchors
    fixture = {
        "anchors": anchors, "present_locals": {inner: ["item", "selected"]},
        "calls": [[function, 2], [function, 1], [function, 0]], "integer_arguments": True,
        "results": ["28:i0=12;o0=13;r0=3;", "44:i0=28;o0=13;r0=3;", "skip"],
    }
    expected = []
    for selected in (None, 15):
        subtotal = 13 + (selected if selected is not None else -1)
        for line, item, visible, trace in (
            (inner, 13, selected, ""), (parent, 13, None, f"i0={subtotal};"),
            (caller, 3, None, f"i0={subtotal};o0=13;"),
            (after, 3, None, f"i0={subtotal};o0=13;r0=3;"),
        ):
            expected.append(([STORE, line, function], {
                "continuationTrace": trace, "item": item, "selected": visible,
            }))
    return fixture, expected


def standalone_destructured_formals(source):
    function = "kotlin_standalone_destructured_formals"
    body = method_lines(source, function)
    markers = ("destructured inline formals", "callback formal restored after destructuring",
               "caller local restored after destructuring", "after destructured inline formals")
    anchors = [next(i for i, line in body if line.endswith(f"// {marker}")) for marker in markers]
    inner, parent, caller, after = anchors
    fixture = {
        "anchors": anchors, "present_locals": {inner: ["item", "third"]},
        "calls": [[function, 2], [function, 1], [function, 0]], "integer_arguments": True,
        "results": ["35:i0=19;o0=13;r0=3;", "51:i0=35;o0=13;r0=3;", "skip"],
    }
    expected = []
    for item in (None, 15):
        subtotal = (item if item is not None else -1) + 20
        for line, visible_item, third, trace in (
            (inner, item, 20, ""), (parent, 13, None, f"i0={subtotal};"),
            (caller, 3, None, f"i0={subtotal};o0=13;"), (after, 3, None, f"i0={subtotal};o0=13;r0=3;"),
        ):
            expected.append(([STORE, line, function], {
                "continuationTrace": trace, "item": visible_item, "third": third,
            }))
    return fixture, expected


def unsupported_inline_shadows(source):
    function = "kotlin_unsupported_inline_shadows"
    body = method_lines(source, function)
    markers = ("unsupported regular formal shadow", "unsupported destructured formal shadow",
               "supported caller binding restored", "after unsupported inline shadows")
    anchors = [next(i for i, line in body if line.endswith(f"// {marker}")) for marker in markers]
    regular, destructured, restored, after = anchors
    fixture = {
        "anchors": anchors, "present_locals": {destructured: ["addend"], restored: ["item"], after: ["item"]},
        "calls": [[function, 1], [function, 0]], "integer_arguments": True,
        "results": ["48:p0=19;d0=26;r0=3;", "skip"],
    }
    expected = [
        ([STORE, line, function], {"continuationTrace": trace, "item": item, "addend": addend})
        for line, trace, item, addend in (
            (regular, "", None, None),
            (destructured, "p0=19;", None, 7),
            (restored, "p0=19;d0=26;", 3, None),
            (after, "p0=19;d0=26;r0=3;", 3, None),
        )
    ]
    return fixture, expected


def inline_local_shadows(source):
    function = "kotlin_inline_local_shadows"
    markers = ("unsupported inline local shadow", "delegated inline local shadow",
               "caller after the local shadows", "after inline local shadows")
    body = method_lines(source, function)
    anchors = [next(i for i, line in body if line.endswith(f"// {marker}")) for marker in markers]
    ordinary, delegated, restored, after = anchors
    fixture = {
        "anchors": anchors, "present_locals": {restored: ["item"], after: ["item"]},
        "calls": [[function, 1], [function, 0]], "integer_arguments": True,
        "results": ["48:v0=19;l0=26;d0=26;r0=3;", "skip"],
    }
    expected = [
        ([STORE, line, function], {"continuationTrace": trace, "item": item})
        for line, trace, item in (
            (ordinary, "", None), (delegated, "v0=19;", None),
            (restored, "v0=19;l0=26;d0=26;", 3), (after, "v0=19;l0=26;d0=26;r0=3;", 3),
        )
    ]
    return fixture, expected


def inline_initialized_values(source):
    function = "kotlin_inline_initialized_values"
    markers = ("initialized inline scalar locals", "caller after initialized inline scalar locals",
               "after initialized inline values")
    body = method_lines(source, function)
    anchors = [next(i for i, line in body if line.endswith(f"// {marker}")) for marker in markers]
    inner, restored, after = anchors
    fixture = {
        "anchors": anchors, "present_locals": {inner: ["item", "fresh"], restored: ["item"], after: ["item"]},
        "calls": [[function, 2], [function, 1], [function, 0]], "integer_arguments": True,
        "results": ["28:i0=25;r0=3;", "48:i0=45;r0=3;", "skip"],
    }
    expected = []
    for item, subtotal in ((None, 25), (19, 45)):
        for line, trace, visible_item, fresh in (
            (inner, "", item, 26), (restored, f"i0={subtotal};", 3, None),
            (after, f"i0={subtotal};r0=3;", 3, None),
        ):
            expected.append(([STORE, line, function], {
                "continuationTrace": trace, "item": visible_item, "fresh": fresh,
            }))
    return fixture, expected


def inline_assignment_visibility(source):
    function = "kotlin_inline_assignment_visibility"
    markers = ("inline assignment before the write", "inline assignment after the write",
               "outer value after inline assignment", "after inline assignment visibility")
    body = method_lines(source, function)
    anchors = [next(i for i, line in body if line.endswith(f"// {marker}")) for marker in markers]
    before, inner, restored, after = anchors
    fixture = {
        "anchors": anchors, "present_locals": {line: ["item"] for line in anchors[1:]},
        "calls": [[function, 2], [function, 1], [function, 0]], "integer_arguments": True,
        "results": ["2:a0=19;i0=-1;r0=3;", "22:a0=19;i0=19;r0=3;", "skip"],
    }
    expected = []
    for item, subtotal in ((None, -1), (19, 19)):
        for line, trace, visible_item in (
            (before, "", None), (inner, "a0=19;", item),
            (restored, f"a0=19;i0={subtotal};", 3), (after, f"a0=19;i0={subtotal};r0=3;", 3),
        ):
            expected.append(([STORE, line, function], {"continuationTrace": trace, "item": visible_item}))
    return fixture, expected


def array_callback_results(source):
    function = "kotlin_array_callback_results"
    body = method_lines(source, function)
    markers = {
        "M": 'continuationArrayText("M",', "N": "(continuationArrayNullable(",
        "I": "(continuationArrayFilter(", "L": "(continuationArrayLong(",
        "B": "(continuationArrayBoolean(", "D": "(continuationArrayDouble(",
        "S": 'continuationArrayText("S",',
    }
    lines = {tag: next(i for i, line in body if marker in line) for tag, marker in markers.items()}
    step = next(i for i, line in method_lines(source, "continuationArrayFilter") if 'continuationTrace +=' in line)
    outer = next(i for i, line in body if "val result =" in line)
    fixture = {
        "anchors": [*lines.values(), outer],
        "step_after": [lines["I"]],
        "calls": [[function, True], [function, False]],
        "results": [
            "[2, 2, 5]:[2, 3]:[4, 5]:6:false:[2.5, 4.5]:[2]:"
            "Mab;Mx;Mcde;Nab;Nx;Ncde;I0=3;I1=4;I2=5;L7;L6;Btrue;Bfalse;D1.25;D2.25;Sab;",
            "[]:[]:[]:null:true:[]:[]:",
        ],
    }
    trace = ""
    expected = []

    def stop(line, **locals_):
        values = dict.fromkeys(("position", "text", "number", "flag", "decimal"))
        values.update(locals_)
        expected.append(([STORE, line, function], {"continuationTrace": trace, **values}))

    for tag in "MN":
        for position, word in enumerate(("ab", "x", "cde")):
            stop(lines[tag], position=position if tag == "M" else None, text=word)
            trace += f"{tag}{word};"
    for position, number in enumerate((3, 4, 5)):
        stop(lines["I"], position=position, number=number)
        stop(step)
        trace += f"I{position}={number};"
    for number in (7, 6):
        stop(lines["L"], number=number)
        trace += f"L{number};"
    for flag, spelling in ((True, "true"), (False, "false")):
        stop(lines["B"], flag=flag)
        trace += f"B{spelling};"
    for value in (1.25, 2.25):
        stop(lines["D"], decimal=value)
        trace += f"D{value};"
    trace += "Sab;"
    stop(outer)
    trace = ""
    stop(outer)
    return fixture, expected


def iteration_callbacks(source):
    function = "kotlin_iteration_callbacks"
    body = method_lines(source, function)
    lines = {tag: next(i for i, line in body if f'continuationIterationValue("{tag}",' in line) for tag in "LAPMS"}
    outer = next(i for i, line in body if "val result =" in line)
    fixture = {
        "anchors": [*lines.values(), outer],
        "calls": [[function, True], [function, False]],
        "results": ["28:L3;L5;A13;A14;P6;P9;M4;M6;S23;", "0:"],
    }
    trace = ""
    total = 0
    expected = []

    def stop(line, index=None, item=None, key=None, pending=None):
        expected.append(([STORE, line, function], {
            "continuationTrace": trace, "total": total, "index": index, "item": item, "key": key, "pending": pending,
        }))

    for index, item in enumerate((3, 4)):
        total += item
        stop(lines["L"], index=index, item=item, pending=item)
        trace += f"L{item + index};"
    for item in (3, 4):
        total += item
        stop(lines["A"], item=item, pending=item)
        trace += f"A{item + 10};"
    for index, item in enumerate((3, 4)):
        total += item
        stop(lines["P"], index=index, item=item, pending=item)
        trace += f"P{item * 2 + index};"
    for key, item in (("a", 3), ("bb", 4)):
        total += item
        stop(lines["M"], item=item, key=key, pending=item)
        trace += f"M{item + len(key)};"
    stop(lines["S"], item=3)
    trace += "S23;"
    stop(outer)
    trace, total = "", 0
    stop(outer)
    return fixture, expected


def eager_iteration_actions(source):
    function = "kotlin_eager_iteration_actions"
    body = method_lines(source, function)
    lines = {tag: next(line for line, text in body if f'continuationIterationValue("{tag}",' in text) for tag in "LAPMS"}
    outer = next(line for line, text in body if text.endswith("// after eager actions"))
    fixture = {
        "anchors": [*lines.values(), outer], "calls": [[function, 2], [function, 1], [function, 0]],
        "integer_arguments": True,
        "results": [
            "true:true:true:true:28:L3;L5;A13;A14;P6;P9;M4;M6;:3:31:L3;L5;A13;A14;P6;P9;M4;M6;S3;",
            "halt:17:L3;L5;A13;A14;P6;",
            "true:true:true:true:0::0:0:",
        ],
        "absent_locals": {outer: ["index", "item", "key", "pending"]},
    }
    expected = []
    for mode in (2, 1, 0):
        trace = ""
        total = 0
        if mode:
            for tag in "LAPM":
                for index, item in enumerate((3, 4)):
                    if mode == 1 and (tag == "M" or (tag == "P" and index == 1)):
                        break
                    key = ("a", "bb")[index] if tag == "M" else None
                    value = {"L": item + index, "A": item + 10, "P": item * 2 + index, "M": item + len(key or "")}[tag]
                    total += item
                    expected.append(([STORE, lines[tag], function], {
                        "continuationTrace": trace, "total": total, "index": index if tag in "LP" else None,
                        "item": item, "key": key, "pending": item,
                    }))
                    trace += f"{tag}{value};"
        if mode != 1:
            expected.append(([STORE, outer, function], {
                "continuationTrace": trace + ("S3;" if mode else ""), "total": total + (3 if mode else 0),
                "index": None, "item": None, "key": None, "pending": None,
            }))
    return fixture, expected


def array_accumulation_results(source):
    function = "kotlin_array_accumulation"
    body = method_lines(source, function)
    markers = {
        "F": 'continuationArrayAccumulate("F",', "R": 'continuationArrayAccumulate("R",',
        "I": "(continuationIntReduce(", "L": 'continuationArrayAccumulate("L",',
        "D": "(continuationDoubleReduce(", "B": "(continuationBooleanScan(",
    }
    lines = {tag: next(i for i, line in body if marker in line) for tag, marker in markers.items()}
    step = next(i for i, line in method_lines(source, "continuationDoubleReduce") if "continuationTrace +=" in line)
    outer = next(i for i, line in body if "val result =" in line)
    fixture = {
        "anchors": [*lines.values(), outer],
        "step_after": [lines["D"]],
        "calls": [[function, 2], [function, 1], [function, 0]],
        "integer_arguments": True,
        "results": [
            "109:33:25:121:[1.5, 5.5, 14.5]:[10, 11, 12, 15]:"
            "F3;F4;F5;R4;R3;I4;I5;L5;L4;L3;D2.5;D3.5;Btrue;Bfalse;Btrue;",
            "23:3:3:23:[1.5]:[10, 11]:F3;L3;Btrue;",
            "10:null:empty:10:[]:[10]:",
        ],
    }
    events = (
        ("F", 0, 10, 3), ("F", 1, 23, 4), ("F", 2, 51, 5),
        ("R", 1, 5, 4), ("R", 0, 15, 3),
        ("I", None, 3, 4), ("I", None, 10, 5),
        ("L", 2, 10, 5), ("L", 1, 27, 4), ("L", 0, 59, 3),
        ("D", None, 1.5, 2.5), ("D", None, 5.5, 3.5),
        ("B", 0, 10, True), ("B", 1, 11, False), ("B", 2, 12, True),
    )
    expected = []
    for rows in (events, (("F", 0, 10, 3), ("L", 0, 10, 3), ("B", 0, 10, True)), ()):
        trace = ""
        for tag, position, accumulator, item in rows:
            expected.append(([STORE, lines[tag], function], {
                "continuationTrace": trace, "position": position, "accumulator": accumulator, "item": item,
            }))
            if tag == "D":
                expected.append(([STORE, step, function], {
                    "continuationTrace": trace, "position": None, "accumulator": None, "item": None,
                }))
            trace += f"{tag}{str(item).lower()};"
        expected.append(([STORE, outer, function], {
            "continuationTrace": trace, "position": None, "accumulator": None, "item": None,
        }))
    return fixture, expected


def collection_partition_results(source):
    function = "kotlin_collection_partition"
    body = method_lines(source, function)
    markers = {
        tag: next(i for i, line in body if f'continuationPartitionAccept("{tag}", item)' in line)
        for tag in "IAP"
    }
    step = next(i for i, line in method_lines(source, "continuationPartitionAccept") if "continuationTrace +=" in line)
    outer = next(i for i, line in body if "val result =" in line)
    fixture = {
        "anchors": [*markers.values(), outer],
        "step_after": [markers["A"]],
        "calls": [[function, 2], [function, 1], [function, 0]],
        "integer_arguments": True,
        "results": [
            "[2, 4]/[3, null]:([2, 4], [3, null]):([2, 4], [3]):I2;I3;I4;Inull;A2;A3;A4;Anull;P2;P3;P4;",
            "[]/[3]:([], [3]):([], [3]):I3;A3;P3;",
            "[]/[]:([], []):([], []):",
        ],
    }
    expected = []
    for items in ((2, 3, 4, None), (3,), ()):
        trace = ""
        for tag, values in (("I", items), ("A", items), ("P", tuple(item for item in items if item is not None))):
            for item in values:
                expected.append(([STORE, markers[tag], function], {"continuationTrace": trace, "item": item, "tag": None}))
                if tag == "A":
                    expected.append(([STORE, step, function], {"continuationTrace": trace, "item": None, "tag": None}))
                trace += f"{tag}{'null' if item is None else item};"
        expected.append(([STORE, outer, function], {"continuationTrace": trace, "item": None, "tag": None}))
    return fixture, expected


def collection_zip_results(source):
    function = "kotlin_collection_zip"
    body = method_lines(source, function)
    anchors = {
        tag: next(i for i, line in body if f'continuationZipPair("{tag}", left, right)' in line)
        for tag in "IAPBNS"
    }
    outer = next(i for i, line in body if "val result =" in line)
    fixture = {
        "anchors": [*anchors.values(), outer],
        "calls": [[function, 2], [function, 1], [function, 0]],
        "integer_arguments": True,
        "results": [
            "[2/aa, 3/b]:[2/aa, null/b]:[2/10, 3/20]:[true/aa, false/b]:[2/3, 3/4]:[2/3, 3/4]:"
            "I2/aa;I3/b;A2/aa;Anull/b;P2/10;P3/20;Btrue/aa;Bfalse/b;N2/3;N3/4;S2/3;S3/4;",
            "[3/aa]:[3/aa]:[3/10]:[false/aa]:[]:[]:I3/aa;A3/aa;P3/10;Bfalse/aa;",
            "[]:[]:[]:[]:[]:[]:",
        ],
    }
    rows = (
        (("I", 2, "aa"), ("I", 3, "b"), ("A", 2, "aa"), ("A", None, "b"), ("P", 2, 10), ("P", 3, 20),
         ("B", True, "aa"), ("B", False, "b"), ("N", 2, 3), ("N", 3, 4), ("S", 2, 3), ("S", 3, 4)),
        (("I", 3, "aa"), ("A", 3, "aa"), ("P", 3, 10), ("B", False, "aa")),
        (),
    )

    def kotlin_text(value):
        return "null" if value is None else str(value).lower()

    expected = []
    for events in rows:
        trace = ""
        for tag, left, right in events:
            if tag != "S":
                expected.append(([STORE, anchors[tag], function], {"continuationTrace": trace, "left": left, "right": right}))
            trace += f"{tag}{kotlin_text(left)}/{kotlin_text(right)};"
        expected.append(([STORE, outer, function], {"continuationTrace": trace, "left": None, "right": None}))
    return fixture, expected


def destination_collection_results(source):
    function = "kotlin_collection_destination"
    body = method_lines(source, function)
    anchors = {tag: next(line for line, text in body if f"(continuationDestination{name}(" in text)
               for tag, name in zip("MNFR", ("Map", "Nullable", "Filter", "Reject"), strict=True)}
    outer = next(line for line, text in body if "val result =" in text)
    fixture = {
        "anchors": [*anchors.values(), outer],
        "calls": [[function, 2], [function, 1], [function, 0]],
        "integer_arguments": True,
        "results": [
            "true:[100, 2, 4, 6, 20, 40, 2, 4, 3]:M0/2/1;M1/3/2;M2/4/3;N2/4;Nnull/5;N4/5;"
            "F0/2/6;F1/3/7;F2/4/7;R2/8;R3/8;R4/9;",
            "true:[100, 3, 30, 3, 3]:M0/3/1;N3/2;F0/3/3;R3/4;",
            "true:[100]:",
        ],
    }
    rows = (
        (("M", 0, 2, 1), ("M", 1, 3, 2), ("M", 2, 4, 3),
         ("N", None, 2, 4), ("N", None, None, 5), ("N", None, 4, 5),
         ("F", 0, 2, 6), ("F", 1, 3, 7), ("F", 2, 4, 7),
         ("R", None, 2, 8), ("R", None, 3, 8), ("R", None, 4, 9)),
        (("M", 0, 3, 1), ("N", None, 3, 2), ("F", 0, 3, 3), ("R", None, 3, 4)),
        (),
    )
    expected = []
    for events in rows:
        trace = ""
        for tag, position, item, size in events:
            expected.append(([STORE, anchors[tag], function], {"continuationTrace": trace, "position": position, "item": item}))
            position_text = "" if position is None else f"{position}/"
            item_text = "null" if item is None else str(item)
            trace += f"{tag}{position_text}{item_text}/{size};"
        expected.append(([STORE, outer, function], {"continuationTrace": trace, "position": None, "item": None}))
    return fixture, expected


def collection_flattening(source):
    function = "kotlin_collection_flattening"
    body = method_lines(source, function)
    anchors = {tag: next(i for i, line in body if f'continuationFlattenValues("{tag}",' in line)
               for tag in "IMPL"}
    anchors["A"] = next(i for i, line in body if "continuationFlattenSequence(position, item)" in line)
    anchors["S"] = next(i for i, line in body if "continuationFlattenDestination(position, item)" in line)
    outer = next(i for i, line in body if "val result =" in line)
    fixture = {
        "anchors": [*anchors.values(), outer],
        "calls": [[function, 2], [function, 1], [function, 0]],
        "integer_arguments": True,
        "results": [
            "[2, 12, 3]:[2]:[2, 12, 3]:true:[100, 2, 12, 3, 2, 12, 3]:[2, 12, 3]:10/12:"
            "I-=2;I-=3;A0=2;D0=2;A1=null;D1=null;Mk0=2;Mk1=3;P-=2;P-=3;S0=2;S1=3;L-=2;L-=3;",
            "[3]:[3]:[3]:true:[100, 3, 3]:[3]:5/6:I-=3;A0=3;D0=3;Mk0=3;P-=3;S0=3;L-=3;",
            "[]:[]:[]:true:[100]:[]:0/0:",
        ],
    }
    expected = []
    for values, boxed in (((2, 3), (2, None)), ((3,), (3,)), ((), ())):
        trace = ""
        calls = 0
        for tag in "IAMPSL":
            for index, item in enumerate(boxed if tag == "A" else values):
                calls += 1
                position = index if tag in "AS" else None
                key = f"k{index}" if tag == "M" else None
                value = item if tag == "M" else None
                if tag != "L":
                    expected.append(([STORE, anchors[tag], function], {
                        "continuationTrace": trace, "calls": calls, "position": position,
                        "item": item if tag != "M" else None, "key": key, "value": value,
                    }))
                item_text = "null" if item is None else str(item)
                label = key if key is not None else str(position) if position is not None else "-"
                trace += f"{tag}{label}={item_text};"
                if tag == "A":
                    trace += f"D{position}={item_text};"
        expected.append(([STORE, outer, function], {
            "continuationTrace": trace, "calls": calls, "position": None, "item": None, "key": None, "value": None,
        }))
    return fixture, expected


def collection_grouping(source):
    function = "kotlin_collection_grouping"
    body = method_lines(source, function)
    anchors = {tag: next(i for i, line in body if f'("{tag}",' in line) for tag in "ATFUSPBORV"}
    deferred_key = next(i for i, line in body if "(continuationGroupingKey(item))" in line)
    outer = next(i for i, line in body if "val result =" in line)
    fixture = {
        "anchors": [*anchors.values(), deferred_key, outer],
        "calls": [[function, 2], [function, 1], [function, 0]],
        "integer_arguments": True,
        "results": [],
    }
    expected = []

    def show(value):
        if value is None:
            return "null"
        if isinstance(value, bool):
            return str(value).lower()
        return str(value)

    for values in ((1, 2, 3), (3,), ()):
        trace = ""
        results = []

        def stop(tag, item, team, accumulator=None, first=None):
            expected.append(([STORE, anchors[tag], function], {
                "continuationTrace": trace, "item": item, "team": team, "accumulator": accumulator, "first": first,
            }))

        for tag, starting, selector in (
            ("A", {}, None), ("T", {"o": None}, None),
            ("F", {}, None), ("U", {"o": 20}, None),
            ("P", {}, "S"), ("O", {"o": 20}, "B"),
            ("R", {}, None), ("V", {"o": 20}, None),
        ):
            groups = starting.copy()
            for item in values:
                team = "e" if item % 2 == 0 else "o"
                trace += f"K{item};"
                first = team not in groups
                accumulator = groups.get(team)
                if tag in "AT":
                    stop(tag, item, team, accumulator, first)
                    trace += f"{tag}{team}/{show(accumulator)}/{item}/{show(first)};"
                    groups[team] = None if tag == "A" and first and item == 1 else (accumulator or 0) + item
                    continue
                if first:
                    if tag in "RV":
                        groups[team] = item
                        continue
                    if selector is not None:
                        stop(selector, item, team)
                        trace += f"{selector}{team}/{item};"
                        accumulator = item * 10
                    else:
                        accumulator = 10
                local_team = None if tag in "FU" else team
                stop(tag, item, local_team, accumulator)
                trace += f"{tag}{local_team or '-'}/{accumulator}/{item};"
                groups[team] = accumulator + item
            results.append("{" + ", ".join(f"{team}={show(value)}" for team, value in groups.items()) + "}")
        expected.append(([STORE, outer, function], {
            "continuationTrace": trace, "item": None, "team": None, "accumulator": None, "first": None,
        }))
        fixture["results"].append("true/true:" + ":".join(results) + ":" + trace)
    return fixture, expected


def iterable_map_translation(source):
    function = "kotlin_map_translation"
    body = method_lines(source, function)
    inner = next(i for i, line in body if '(key as List<*>).joinToString' in line)
    outer = next(i for i, line in body if 'val result = rows.sorted().joinToString' in line)
    messages = [[["ctx1", "shared"], ["first"]], [["ctx2", "shared"], ["second"]]]
    fixture = {
        "anchors": [inner, outer],
        "calls": [[function]],
        "translation_messages": messages,
        "results": ["ctx1|shared=>first;ctx2|shared=>second"],
    }
    expected = [([STORE, inner, function], {"key": key, "value": value}) for key, value in messages]
    expected.append(([STORE, outer, function], {"key": None, "value": None}))
    return fixture, expected


ARITY_STORE = "res://scripts/arity_store.kt"


def direct_method_entry(source, step=False):
    caller = next(line for line, text in enumerate(source, 1) if "fun kotlin_state(" in text)
    callee = next(line for line, text in enumerate(source, 1) if "fun arity_plain(" in text)
    stacks = [[3, ARITY_STORE, caller, "kotlin_state"],
              [6, ARITY_STORE, callee, "arity_plain", ARITY_STORE, caller, "kotlin_state"]]
    calls = [["kotlin_state"]]
    results = ["script=ArityStore marks=0 plain=6"]
    if not step:
        stacks.append([3, ARITY_STORE, callee, "arity_plain"])
        calls.append(["arity_plain", 3])
        results.append(6)
    return {
        "anchors": [caller] if step else [caller, callee],
        "step_after": [caller] if step else [],
        "calls": calls, "integer_arguments": True, "integer_results": True,
        "record_full_stack": True, "expected_full_stacks": stacks, "results": results,
    }, [(stack[1:4], {"x": None if stack[3] == "kotlin_state" else 3}) for stack in stacks]


def direct_method_nested(source):
    function = "arity_debug_direct"
    named, nested, throwing, omitted = [
        next(line for line, text in enumerate(source, 1) if f"fun {name}(" in text)
        for name in ("arity_debug_named", "arity_debug_nested", "arity_debug_throwing", "arity_default_sum")
    ]
    default_line = next(line for line, text in enumerate(source, 1) if "val defaulted = arity_default_sum(" in text)
    order_line = next(line for line, text in enumerate(source, 1) if "val ordered = arity_debug_named(" in text)
    markers = ("nested call", "throwing call", "last call", "resumes")
    nested_call, throw_call, last_call, caller = [
        next(line for line, text in enumerate(source, 1) if text.rstrip().endswith("// direct debug " + part))
        for part in markers
    ]
    frames = [
        [6, ARITY_STORE, omitted, "arity_default_sum", ARITY_STORE, default_line, function],
        [6, ARITY_STORE, named, "arity_debug_named", ARITY_STORE, order_line, function],
        [6, ARITY_STORE, nested, "arity_debug_nested", ARITY_STORE, nested_call, function],
        [9, ARITY_STORE, named, "arity_debug_named", ARITY_STORE, nested, "arity_debug_nested",
         ARITY_STORE, nested_call, function],
        [6, ARITY_STORE, throwing, "arity_debug_throwing", ARITY_STORE, throw_call, function],
        [6, ARITY_STORE, named, "arity_debug_named", ARITY_STORE, last_call, function],
        [3, ARITY_STORE, caller, function],
    ]
    snapshots = [
        {"a": 3, "b": 5}, {"first": 1, "second": 2}, {"first": 5}, {"first": 5, "second": 4},
        {"value": -1}, {"first": 8, "second": 7},
        {"ordered": 12, "nested": 54, "elsewhere": 98, "defaulted": 8, "caught": True, "final": 87},
    ]
    for values in snapshots:
        values["directTrace"] = "ba"
    snapshots[0]["directTrace"] = ""
    variables = sorted({name for values in snapshots for name in values})
    return {
        "anchors": [named, nested, throwing, omitted, caller],
        "calls": [[function]], "record_full_stack": True, "expected_full_stacks": frames,
        "unique_locals": ["first", "second", "value", "ordered"],
        "absent_locals": {named: ["ordered", "value"], nested: ["second", "ordered", "value"],
                          throwing: ["first", "second", "ordered"], caller: ["first", "second", "value"]},
        "results": ["12:54:98:8:true:87:ba"],
    }, [(frame[1:4], {name: values.get(name) for name in variables})
        for frame, values in zip(frames, snapshots, strict=True)]


def direct_method_literal_defaults(source):
    function = "arity_debug_literal_defaults"
    lines = list(enumerate(source, 1))
    body = method_lines(source, function)

    def declaration(name):
        return next(line for line, text in lines if f"fun {name}(" in text)

    def authored(marker):
        return next(line for line, text in body if marker in text)

    names = ("arity_let_sum", "arity_mixed", "arity_greet", "arity_debug_default_guard")
    positions = dict((name, declaration(name)) for name in names)
    returned = authored("direct debug default resumed")
    after_sum = authored("val mixed =")
    stacks, expected = [], []

    def paused(line, name, values, invoke=None):
        stack = [3, ARITY_STORE, line, name] if invoke is None else [
            6, ARITY_STORE, line, name, ARITY_STORE, invoke, function,
        ]
        stacks.append(stack)
        expected.append(([ARITY_STORE, line, name], {**values, "directTrace": "ca"}))

    paused(positions[names[0]], names[0], {"a": 1, "b": 5, "c": 6}, authored("val sum ="))
    paused(after_sum, function, {"sum": 12, "a": None, "b": None, "c": None})
    paused(positions[names[1]], names[1], {"scale": 1.5, "label": "x", "flag": True}, after_sum)
    paused(positions[names[2]], names[2], {"prefix": "hi", "suffix": "?"}, authored("val greet ="))
    paused(positions[names[3]], names[3], {"value": 1}, authored("arity_debug_default_guard()"))
    paused(returned, function, {"sum": 12, "foreign": 6, "caught": True, "value": None, "flag": None})
    return {
        "anchors": [*positions.values(), declaration("arity_default_sum"), returned],
        "out_after": [positions[names[0]]],
        "calls": [[function]], "record_full_stack": True, "expected_full_stacks": stacks,
        "per_stop_locals": True,
        "unique_locals": ["a", "b", "c", "scale", "label", "flag", "prefix", "suffix", "value"],
        "results": ["12:scale=1.5 label=x flag=true:hi?:6:true:ca"],
    }, expected


def engine_call_formals(source):
    calls = [
        (["arity_default_sum", 3], 8, {"a": 3, "b": 5}),
        (["arity_default_sum", 3, 0], 3, {"a": 3, "b": 0}),
        (["arity_greet"], "hi!", {"prefix": "hi", "suffix": "!"}),
        (["arity_negative"], "step=-2 marker=- on=false", {"step": -2, "marker": "-", "on": False}),
        (["arity_only_vararg"], 0, {"values": []}),
        (["arity_only_vararg", 5, 8], 13, {"values": [5, 8]}),
        (["arity_required_then_vararg", "a", "b", "Ω"], "a:b,Ω", {"label": "a", "words": ["b", "Ω"]}),
        (["arity_vararg_flags", False, True], "false,true", {"on": [False, True]}),
        (["arity_vararg_scale", 2, 3], 5, {"xs": [2.0, 3.0]}),
        (["arity_rest"], "rest/none", {"rest": None}),
        (["arity_rest", 4], "rest/4/9/", {"a": 4, "b": 9, "rest": []}),
        (["arity_rest", 4, 0, 12], "rest/4/0/12", {"a": 4, "b": 0, "rest": [12]}),
        (["arity_plain", 9], 18, {"x": 9}),
    ]
    declarations = [(line, text) for line, text in enumerate(source, 1) if text.startswith("    fun arity_")]
    frames = []
    expected = []
    for invocation, _, values in calls:
        name = invocation[0]
        prefix = f"fun {name}("
        matches = [line for line, text in declarations if prefix in text]
        line = matches[-1] if name == "arity_rest" and len(invocation) > 1 else matches[0]
        frame = [ARITY_STORE, line, name]
        frames.append([3, *frame])
        expected.append((frame, values))
    return {
        "anchors": sorted({frame[2] for frame in frames}),
        "calls": [invocation for invocation, _, _ in calls],
        "results": [result for _, result, _ in calls],
        "typed_integer_arguments": True, "integer_result_indices": [0, 1, 4, 5, 12],
        "record_full_stack": True, "expected_full_stacks": frames, "per_stop_locals": True,
        "unique_locals": sorted({name for _, _, values in calls for name in values}),
    }, expected


def engine_call_rest_body(source):
    name = "arity_debug_rest_mutate"
    body = method_lines(source, name)
    declaration = body[0][0]
    before = next(line for line, text in body if text.endswith("// engine rest before write"))
    after = next(line for line, text in body if text.strip() == 'return "$before/$after"')
    calls = [
        ([name], "0/0", [(declaration, {"step": 10, "live": []}), (before, {"step": 10, "live": []}),
                         (after, {"step": 10, "live": [], "before": 0})]),
        ([name, 10, 2, 5], "7/17",
         [(declaration, {"step": 10, "live": [2, 5]}), (before, {"step": 10, "live": [2, 5]}),
          (after, {"step": 10, "live": [12, 5], "before": 7})]),
    ]
    expected = [([ARITY_STORE, line, name], values) for _, _, stops in calls for line, values in stops]
    return {
        "anchors": [declaration, before, after], "step_after": [declaration],
        "calls": [args for args, _, _ in calls], "results": [result for _, result, _ in calls],
        "integer_arguments": True,
        "record_full_stack": True, "expected_full_stacks": [[3, *frame] for frame, _ in expected],
        "per_stop_locals": True, "unique_locals": ["step", "live", "before"],
        "evaluation_queries": {declaration: "step + live.size()", before: "live.is_empty()", after: "live"},
        "expected_evaluations": [[declaration, "step + live.size()", 10], [before, "live.is_empty()", True],
                                 [after, "live", []], [declaration, "step + live.size()", 12],
                                 [before, "live.is_empty()", False], [after, "live", [12, 5]]],
    }, expected


def engine_call_rest_limits(source):
    cases = [
        (["arity_debug_rest_widths", -32768, 32767], "-32768/32767", {"xs": [-32768, 32767]}),
        (["arity_debug_rest_float", 1, 2], "1.0/2.0", {"xs": [1.0, 2.0]}),
        (["arity_debug_rest_int", -2147483648, 2147483647], "-2147483648/2147483647",
         {"xs": [-2147483648, 2147483647]}),
        (["arity_debug_rest_byte", -128, 127], "-128/127", {"xs": [-128, 127]}),
        (["arity_only_vararg", *([1] * 64)], 64, {"values": [1] * 64}),
        (["arity_only_vararg", *([1] * 65)], 65, {"values": "<collection exceeds debug limit>"}),
        (["arity_required_then_vararg", "a", "x" * 4097], "a:" + "x" * 4097,
         {"words": "<collection exceeds debug limit>"}),
        (["arity_debug_rest_unsupported"], 0, {"xs": None}),
        (["arity_debug_zero_defaults"], "0/false/", {"number": 0, "flag": False, "text": ""}),
        (["arity_debug_nullable_default"], True, {"node": None}),
        (["arity_debug_nullable_default", None], True, {"node": None}),
    ]
    expected = []
    for invocation, _, values in cases:
        name = invocation[0]
        declaration = next(line for line, text in enumerate(source, 1) if f"fun {name}(" in text)
        expected.append(([ARITY_STORE, declaration, name], values))
    return {
        "anchors": sorted({frame[1] for frame, _ in expected}), "calls": [args for args, _, _ in cases],
        "results": [result for _, result, _ in cases], "typed_integer_arguments": True,
        "integer_result_indices": [4, 5, 7], "per_stop_locals": True,
        "record_full_stack": True, "expected_full_stacks": [[3, *frame] for frame, _ in expected],
        "unique_locals": ["xs", "values", "words", "number", "flag", "text", "node"],
        "absent_locals": {expected[7][0][1]: ["xs"]},
        "present_locals": {expected[9][0][1]: ["node"]},
    }, expected


def engine_call_rest_invalid(source):
    fixed = "arity_default_sum"
    spread = "arity_only_vararg"
    fixed_line, rest_line = (next(line for line, text in enumerate(source, 1) if f"fun {name}(" in text)
                             for name in (fixed, spread))
    expected = [
        ([ARITY_STORE, fixed_line, fixed], {"a": 3, "b": None}),
        ([ARITY_STORE, rest_line, spread], {"values": "<collection unavailable>"}),
    ]
    return {
        "anchors": [fixed_line, rest_line], "calls": [[fixed, 3, None], [spread, 5, "wrong", 8]],
        "results": [None, None], "typed_integer_arguments": True, "per_stop_locals": True,
        "record_full_stack": True, "expected_full_stacks": [[3, *frame] for frame, _ in expected],
        "present_locals": {fixed_line: ["b"]},
        "expected_call_errors": [fixed, spread],
    }, expected


def engine_call_default_vector(source):
    name = "kotlin_offset"
    declaration = next(line for line, text in enumerate(source, 1) if f"fun {name}(" in text)
    frame = ["res://scripts/loadout.kt", declaration, name]
    expression = "by.x + by.y * 10.0"
    return {
        "anchors": [declaration], "calls": [[name], [name, [-3.0, 4.25]]],
        "results": ["1.5,-2.0", "-3.0,4.25"], "vector2_arguments": {"1": [0]},
        "record_full_stack": True, "expected_full_stacks": [[3, *frame], [3, *frame]],
        "variant_frame_prefix": name, "variant_values": {"by": ["Vector2(1.5, -2)", "Vector2(-3, 4.25)"]},
        "expected_variants": [[declaration, "by", "Vector2"], [declaration, "by", "Vector2"]],
        "evaluation_queries": {declaration: expression},
        "expected_evaluations": [[declaration, expression, -18.5], [declaration, expression, 39.5]],
        "unique_locals": ["by"], "present_locals": {declaration: ["by"]},
    }, [(frame, {}), (frame, {})]


def engine_call_fixed_mixed(source):
    name = "arity_mixed"
    declaration = next(line for line, text in enumerate(source, 1) if f"fun {name}(" in text)
    frame = [ARITY_STORE, declaration, name]
    expression = "typeof(scale) * 100 + typeof(label)"
    return {
        "anchors": [declaration], "calls": [[name, 7, "Ω", False], [name, 8, "regular", True]],
        "results": ["scale=7.0 label=Ω flag=false", "scale=8.0 label=regular flag=true"],
        "typed_integer_arguments": True, "string_name_arguments": {"0": [1]},
        "record_full_stack": True, "expected_full_stacks": [[3, *frame], [3, *frame]],
        "variant_frame_prefix": name,
        "variant_values": {"scale": ["7.0", "8.0"], "label": ['"Ω"', '"regular"']},
        "expected_variants": [[declaration, "scale", "float"], [declaration, "label", "String"]] * 2,
        "evaluation_queries": {declaration: expression},
        "expected_evaluations": [[declaration, expression, 304], [declaration, expression, 304]],
        "unique_locals": ["scale", "label", "flag"],
    }, [(frame, {"scale": 7.0, "label": "Ω", "flag": False}),
        (frame, {"scale": 8.0, "label": "regular", "flag": True})]


def engine_call_fixed_float(source):
    name = "kotlin_float_half"
    declaration = next(line for line, text in enumerate(source, 1) if f"fun {name}(" in text)
    frame = ["res://scripts/loadout.kt", declaration, name]
    expression = "x - 16777216"
    return {
        "anchors": [declaration], "calls": [[name, 16777217], [name, 16777219], [name, 16777217.5]],
        "results": [8388608.0, 8388610.0, 8388609.0], "typed_integer_arguments": True,
        "float_argument_calls": ["2"],
        "record_full_stack": True, "expected_full_stacks": [[3, *frame]] * 3,
        "variant_frame_prefix": name, "variant_values": {"x": ["16777216.0", "16777220.0", "16777218.0"]},
        "expected_variants": [[declaration, "x", "float"]] * 3,
        "evaluation_queries": {declaration: expression},
        "expected_evaluations": [[declaration, expression, 0], [declaration, expression, 4],
                                 [declaration, expression, 2]],
        "unique_locals": ["x"],
    }, [(frame, {"x": expected}) for expected in (16777216.0, 16777220.0, 16777218.0)]


def engine_call_fixed_step(source):
    function = "arity_debug_fixed_live"
    name_function = "arity_debug_fixed_name"
    body = method_lines(source, function)
    entry, before, returned = (next(line for line, text in body if mark in text) for mark in
                               (f"fun {function}(", "// engine fixed stabilized", "// engine fixed returns"))
    named = next(line for line, text in enumerate(source, 1) if f"fun {name_function}(" in text)
    locations = [(entry, function), (before, function), (returned, function), (named, name_function), (named, name_function)]
    expected = [([ARITY_STORE, line, name], values) for (line, name), values in zip(locations, [
        {"weight": 16777216.0, "label": "Ω", "amount": None},
        {"weight": 16777216.0, "label": "Ω", "amount": None},
        {"weight": 16777216.0, "label": "Ω", "amount": 16777216},
        {}, {},
    ], strict=True)]
    expression = "typeof(weight) * 100 + typeof(label)"
    name_expression = "typeof(name)"
    return {
        "anchors": [entry, before, returned, named], "step_after": [entry],
        "calls": [[function, 16777217, "Ω"], [name_function, "text"], [name_function, "interned"]],
        "results": ["16777216:Ω", "text", "interned"],
        "typed_integer_arguments": True, "string_name_arguments": {"0": [1], "2": [0]},
        "record_full_stack": True, "expected_full_stacks": [[3, *frame] for frame, _ in expected],
        "per_stop_locals": True, "unique_locals": ["weight", "label", "amount", "name"],
        "variant_frame_prefix": "arity_debug_fixed_", "variant_values": {"name": ['&"text"', '&"interned"']},
        "expected_variants": [[named, "name", "StringName"]] * 2,
        "evaluation_queries": {entry: expression, before: expression, returned: expression, named: name_expression},
        "expected_evaluations": [[line, expression, 304] for line in (entry, before, returned)]
        + [[named, name_expression, 21]] * 2,
    }, expected


def engine_call_fixed_controls(source):
    names = ("kotlin_short_sum", "kotlin_byte_negate", "kotlin_ubyte_next", "kotlin_uint_add",
             "kotlin_variant_kind", "kotlin_maybe_float", "kotlin_maybe_name")
    declarations = {name: next(line for line, text in enumerate(source, 1) if f"fun {name}(" in text) for name in names}
    cases = [
        ([names[0], -32768, 0], -32768, {"a": -32768, "b": 0}),
        ([names[0], 32768, 0], None, {"a": None, "b": 0}),
        ([names[1], 128], None, {"b": None}),
        ([names[2], -1], None, {"b": None}),
        ([names[3], -1, 0], None, {"a": None, "b": 0}),
        ([names[4], "keep"], "StringName:keep", {}),
        ([names[4], 7], "Long:7", {}),
        ([names[4], None], "null", {}),
        ([names[5]], "none", {"x": None}),
        ([names[5], None], "none", {"x": None}),
        ([names[5], 0.1], "0.1", {}),
        ([names[6], None], "anonymous", {"name": None}),
        ([names[6], "nullable"], "nullable", {"name": "nullable"}),
    ]
    expected = [(["res://scripts/loadout.kt", declarations[args[0]], args[0]], values)
                for args, _, values in cases]
    dynamic, maybe_float, maybe_name = (declarations[name] for name in names[4:])
    expression = "typeof(value)"
    return {
        "anchors": list(declarations.values()), "calls": [args for args, _, _ in cases],
        "results": [result for _, result, _ in cases], "integer_result_indices": [0],
        "typed_integer_arguments": True, "string_name_arguments": {"5": [0], "12": [0]},
        "float_argument_calls": ["10"],
        "record_full_stack": True, "expected_full_stacks": [[3, *frame] for frame, _ in expected],
        "per_stop_locals": True, "unique_locals": ["a", "b", "value", "x", "name"],
        "expected_call_errors": list(names[:4]),
        "variant_frame_prefix": "kotlin_",
        "variant_values": {"value": ['&"keep"', "7", "null"], "x": ["null", "null", "0.10000000149011612"],
                           "name": ["null", '"nullable"']},
        "expected_variants": [[dynamic, "value", value_type] for value_type in ("StringName", "int", "Nil")]
        + [[maybe_float, "x", value_type] for value_type in ("Nil", "Nil", "float")]
        + [[maybe_name, "name", value_type] for value_type in ("Nil", "String")],
        "evaluation_queries": {dynamic: expression, maybe_float: "typeof(x)", maybe_name: "typeof(name)"},
        "expected_evaluations": [[dynamic, expression, variant_type] for variant_type in (21, 2, 0)]
        + [[maybe_float, "typeof(x)", value_type] for value_type in (0, 0, 3)]
        + [[maybe_name, "typeof(name)", value_type] for value_type in (0, 4)],
    }, expected


def engine_call_value_rest_paths(source):
    name = "arity_debug_rest_paths"
    if not any(f"fun {name}(" in text for text in source):
        name = "arity_debug_rest_unsupported"
    declaration = next(line for line, text in enumerate(source, 1) if f"fun {name}(" in text)
    frame = [ARITY_STORE, declaration, name]
    expression = "xs.size()"
    return {
        "anchors": [declaration], "calls": [[name, "Hero/Body:position", "Ω/%Trail"]],
        "results": [2], "node_path_arguments": {"0": [0, 1]}, "integer_result_indices": [0],
        "record_full_stack": True, "expected_full_stacks": [[3, *frame]],
        "variant_frame_prefix": name, "variant_values": {"xs": ['[NodePath("Hero/Body:position"), NodePath("Ω/%Trail")]']},
        "expected_variants": [[declaration, "xs", "Array"]],
        "evaluation_queries": {declaration: expression},
        "expected_evaluations": [[declaration, expression, 2]], "unique_locals": ["xs"],
        "present_locals": {declaration: ["xs"]},
    }, [(frame, {})]


def engine_call_value_rest_shapes(source):
    literals = [
        ("Vector2", "Vector2(1.5, -2)"), ("Vector2i", "Vector2i(2, -3)"),
        ("Rect2", "Rect2(1, 2, 3, 4)"), ("Rect2i", "Rect2i(3, 4, 5, 6)"),
        ("Vector3", "Vector3(1, -2, 3)"), ("Vector3i", "Vector3i(-1, 2, -3)"),
        ("Transform2D", "Transform2D(1, 0, 0, 1, 2, 3)"),
        ("Vector4", "Vector4(1, 2, 3, 4)"), ("Vector4i", "Vector4i(4, 3, 2, 1)"),
        ("Plane", "Plane(0, 1, 0, 4)"), ("Quaternion", "Quaternion(0, 0, 0, 1)"),
        ("AABB", "AABB(1, 2, 3, 4, 5, 6)"), ("Basis", "Basis(1, 0, 0, 0, 1, 0, 0, 0, 1)"),
        ("Transform3D", "Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 1, 2, 3)"),
        ("Projection", "Projection(1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1)"),
        ("Color", "Color(0.25, 0.5, 0.75, 1)"),
    ]
    calls = [[f"arity_debug_rest_{name.lower()}", literal] for name, literal in literals]
    calls.append(["arity_debug_rest_names", "ordinary", "Ω"])
    expected = []
    for name, *_ in calls:
        declaration = next(line for line, text in enumerate(source, 1) if f"fun {name}(" in text)
        expected.append((([ARITY_STORE, declaration, name]), {}))
    lines = [frame[1] for frame, _ in expected]
    expression = "typeof(xs[0])"
    return {
        "anchors": lines, "calls": calls, "results": [1] * len(literals) + [2],
        "integer_results": True, "string_name_arguments": {str(len(literals)): [1]},
        "variant_literal_arguments": {str(index): [0] for index in range(len(literals))},
        "record_full_stack": True, "expected_full_stacks": [[3, *frame] for frame, _ in expected],
        "variant_frame_prefix": "arity_debug_rest_",
        "variant_values": {"xs": [f"[{literal}]" for _, literal in literals] + ['[&"ordinary", &"Ω"]']},
        "expected_variants": [[line, "xs", "Array"] for line in lines],
        "evaluation_queries": dict.fromkeys(lines, expression),
        "expected_evaluations": [[line, expression, kind] for line, kind in zip(lines, range(5, 22), strict=True)],
        "unique_locals": ["xs"],
    }, expected


def engine_call_value_rest_body(source):
    name = "arity_debug_rest_vector_body"
    body = method_lines(source, name)
    entry, before, after = [next(line for line, text in body if marker in text)
                             for marker in (f"fun {name}(", "authored before", "authored after")]
    lines = [entry, before, after]
    expected = [([ARITY_STORE, line, name], {"first": value}) for line, value in zip(lines, [None, None, 2.0])]
    expression = "xs[0].x"
    return {
        "anchors": lines, "step_after": [entry], "calls": [[name, "Vector2(2, 4)"]], "results": ["2.0:12.0"],
        "variant_literal_arguments": {"0": [0]},
        "record_full_stack": True, "expected_full_stacks": [[3, *frame] for frame, _ in expected],
        "variant_frame_prefix": name, "variant_values": {"xs": ["[Vector2(2, 4)]", "[Vector2(2, 4)]", "[Vector2(12, 4)]"]},
        "expected_variants": [[line, "xs", "Array"] for line in lines],
        "evaluation_queries": dict.fromkeys(lines, expression),
        "expected_evaluations": [[line, expression, x] for line, x in zip(lines, [2, 2, 12])],
        "unique_locals": ["xs", "first"],
    }, expected


def engine_call_value_rest_refusals(source):
    vector, path, borrowed = "arity_debug_rest_vector2", "arity_debug_rest_paths", "arity_debug_rest_unsupported"
    cases = [
        ([vector], 0, {"xs": []}),
        ([vector, *(["Vector2(1, 2)"] * 65)], 65, {"xs": "<collection exceeds debug limit>"}),
        ([path, "x" * 4097], 1, {"xs": "<collection exceeds debug limit>"}),
        ([vector, "Vector2(1, 2)", False], None, {"xs": "<collection unavailable>"}),
        ([borrowed], 1, {"xs": None}),
    ]
    expected = []
    for (name, *_), _, values in cases:
        line = next(line for line, text in enumerate(source, 1) if f"fun {name}(" in text)
        expected.append(([ARITY_STORE, line, name], values))
    return {
        "anchors": sorted({frame[1] for frame, _ in expected}), "calls": [args for args, _, _ in cases],
        "results": [result for _, result, _ in cases], "integer_result_indices": [0, 1, 2, 4],
        "variant_literal_arguments": {"1": list(range(65)), "3": [0]}, "node_path_arguments": {"2": [0]},
        "engine_callbacks": {borrowed: "arity_plain"}, "expected_call_errors": [vector],
        "verify_rest_borrow_cleanup": True,
        "record_full_stack": True, "expected_full_stacks": [[3, *frame] for frame, _ in expected],
        "present_locals": {expected[0][0][1]: ["xs"]},
        "absent_locals": {expected[-1][0][1]: ["xs"]}, "unique_locals": ["xs"],
    }, expected


def engine_call_collection_rest_lists(source):
    name = "kotlin_list_sums"
    script = "res://scripts/callable_store.kt"
    declaration = next(line for line, text in enumerate(source, 1) if f"fun {name}(" in text)
    frame = [script, declaration, name]
    expression = "lists[1][0]"
    return {
        "anchors": [declaration], "calls": [[name, "[1, 2, 3]", "[7, 9]"]],
        "results": ["6,16"], "variant_literal_arguments": {"0": [0, 1]},
        "record_full_stack": True, "expected_full_stacks": [[3, *frame]],
        "variant_frame_prefix": name, "variant_values": {"lists": ["[[1, 2, 3], [7, 9]]"]},
        "expected_variants": [[declaration, "lists", "Array"]],
        "evaluation_queries": {declaration: expression}, "expected_evaluations": [[declaration, expression, 7]],
        "present_locals": {declaration: ["lists"]},
    }, [(frame, {})]


def engine_call_collection_rest_shapes(source):
    cases = [
        ("longs", "PackedInt64Array(7, 9)", "[[7, 9]]", 16, "xs[0][1]", 9),
        ("maps", '{"a": 3, "b": null}', '[{"a": 3, "b": null}]', 2, 'xs[0]["a"]', 3),
        ("vectors", "[Vector2(2, 4)]", "[[Vector2(2, 4)]]", 1, "xs[0][0].y", 4),
        ("colors", '{"tint": Color(0.25, 0.5, 0.75, 1)}',
         '[{"tint": Color(0.25, 0.5, 0.75, 1)}]', 1, 'xs[0]["tint"].g', 0.5),
        ("names", '["ordinary", &"Ω"]', '[[&"ordinary", &"Ω"]]', 2, "typeof(xs[0][0])", 21),
    ]
    names = [f"arity_debug_rest_collection_{suffix}" for suffix, *_ in cases]
    lines = [next(line for line, text in enumerate(source, 1) if f"fun {name}(" in text) for name in names]
    frames = [[ARITY_STORE, line, name] for line, name in zip(lines, names, strict=True)]
    return {
        "anchors": lines, "calls": [[name, case[1]] for name, case in zip(names, cases, strict=True)],
        "results": [case[3] for case in cases], "integer_results": True,
        "variant_literal_arguments": {str(index): [0] for index in range(len(cases))},
        "record_full_stack": True, "expected_full_stacks": [[3, *frame] for frame in frames],
        "variant_frame_prefix": "arity_debug_rest_collection_", "variant_values": {"xs": [case[2] for case in cases]},
        "expected_variants": [[line, "xs", "Array"] for line in lines],
        "evaluation_queries": {line: case[4] for line, case in zip(lines, cases, strict=True)},
        "expected_evaluations": [[line, case[4], case[5]] for line, case in zip(lines, cases, strict=True)],
        "unique_locals": ["xs"],
    }, [(frame, {}) for frame in frames]


def engine_call_collection_rest_body(source):
    ordinary, custom = "arity_debug_rest_collection_body", "arity_debug_rest_collection_custom"
    body = method_lines(source, ordinary)
    entry, before, after = [next(line for line, text in body if marker in text)
                             for marker in (f"fun {ordinary}(", "rest nested before", "rest nested after")]
    custom_return = next(line for line, text in enumerate(source, 1) if "rest custom storage" in text)
    lines = (entry, before, after, custom_return)
    frames = [[ARITY_STORE, line, ordinary] for line in lines[:-1]] + [[ARITY_STORE, custom_return, custom]]
    expression = "groups[0][0]"
    return {
        "anchors": list(lines), "step_after": [entry],
        "calls": [[ordinary, "[2, 5]"], [custom, "[2, 5]"]], "results": ["7:36", 0],
        "integer_result_indices": [1], "variant_literal_arguments": {"0": [0], "1": [0]},
        "record_full_stack": True, "expected_full_stacks": [[3, *frame] for frame in frames],
        "variant_frame_prefix": "arity_debug_rest_collection_",
        "variant_values": {"groups": ["[[2, 5]]", "[[2, 5]]", "[[17, 19]]", '"<collection unavailable>"']},
        "expected_variants": [[line, "groups", "Array" if line != custom_return else "String"] for line in lines],
        "evaluation_queries": dict.fromkeys(lines[:-1], expression),
        "expected_evaluations": [[line, expression, value] for line, value in zip(lines[:-1], (2, 2, 17), strict=True)],
        "per_stop_locals": True, "unique_locals": ["groups", "before", "touches"],
    }, list(zip(frames, [{"before": None}, {"before": None}, {"before": 7}, {"touches": 0}], strict=True))


def engine_call_collection_rest_limits(source):
    longs, maps, borrow = (f"arity_debug_rest_collection_{name}" for name in ("longs", "maps", "borrows"))
    row = "[" + ", ".join(["1"] * 31) + "]"
    larger = "[1, " + row[1:]
    cases = [
        ([longs, row, row], 62, {"xs": [[1] * 31, [1] * 31]}),
        ([longs, larger, row], 63, {"xs": "<collection exceeds debug limit>"}),
        ([maps, json.dumps({"x" * 4097: 1})], 1, {"xs": "<collection exceeds debug limit>"}),
        ([longs, "[1, true]"], None, {"xs": "<collection unavailable>"}),
        ([maps, False], None, {"xs": "<collection unavailable>"}),
        ([borrow], 1, {"xs": None}),
    ]
    frames = [[ARITY_STORE, next(line for line, text in enumerate(source, 1) if f"fun {args[0]}(" in text), args[0]]
              for args, _, _ in cases]
    return {
        "anchors": sorted({frame[1] for frame in frames}), "calls": [args for args, _, _ in cases],
        "results": [result for _, result, _ in cases], "integer_result_indices": [0, 1, 2, 5],
        "variant_literal_arguments": {"0": [0, 1], "1": [0, 1], "2": [0], "3": [0]},
        "engine_list_callbacks": {borrow: "arity_plain"}, "expected_call_errors": [longs, maps],
        "verify_rest_element_cleanup": True,
        "record_full_stack": True, "expected_full_stacks": [[3, *frame] for frame in frames],
        "present_locals": {frames[0][1]: ["xs"]}, "absent_locals": {frames[-1][1]: ["xs"]},
        "per_stop_locals": True, "unique_locals": ["xs"],
    }, [(frame, case[2]) for frame, case in zip(frames, cases, strict=True)]


def engine_call_opaque_preview(source):
    name = "arity_debug_inspect_opaque"
    body = method_lines(source, name)
    entry, first, before, after = [
        next(line for line, text in body if part in text)
        for part in (f"fun {name}(", "var formatCalls", "before explicit author formatting", "after explicit author formatting")
    ]
    frames = [[ARITY_STORE, line, name] for line in (entry, first, before, after)]
    preview = {
        "label": "<DebugOpaqueLabel>", "throwing": "<DebugThrowingOpaque>", "choice": "READY",
        "anonymous": "<Kotlin value>", "tuple": [7, "typed"], "callback": "<Kotlin function>",
    }
    snapshots = [{"formatCalls": None}, {"formatCalls": None},
                 {**preview, "formatCalls": 0, "rendered": None},
                 {**preview, "formatCalls": 1, "rendered": "explicit label"}]
    watched = {before: "label", after: "throwing"}
    names = ["formatCalls", "rendered", *preview]
    return {
        "anchors": [entry, before, after], "step_after": [entry],
        "calls": [[name]], "results": ["1:explicit label:7:1"], "unique_locals": names,
        "record_full_stack": True, "expected_full_stacks": [[3, *frame] for frame in frames],
        "evaluation_queries": watched,
        "expected_evaluations": [[before, "label", preview["label"]], [after, "throwing", preview["throwing"]]],
        "absent_locals": {entry: names, first: names},
        "per_stop_locals": True,
    }, list(zip(frames, snapshots, strict=True))


def engine_call_fixed_list_values(source):
    name = "kotlin_maybe_rows"
    path = "res://scripts/loadout.kt"
    declaration = next(line for line, text in enumerate(source, 1) if f"fun {name}(" in text)
    frame = [path, declaration, name]
    expression = "typeof(rows)"
    values = [[2, 7], [2, 7], None]
    return {
        "anchors": [declaration], "calls": [[name, "PackedInt64Array(2, 7)"], [name, "[2, 7]"], [name, None]],
        "results": [9, 9, -1], "integer_results": True, "variant_literal_arguments": {"0": [0], "1": [0]},
        "record_full_stack": True, "expected_full_stacks": [[3, *frame]] * len(values),
        "variant_frame_prefix": name, "variant_values": {"rows": ["[2, 7]", "[2, 7]", "null"]},
        "expected_variants": [[declaration, "rows", kind] for kind in ("Array", "Array", "Nil")],
        "evaluation_queries": {declaration: expression},
        "expected_evaluations": [[declaration, expression, kind] for kind in (28, 28, 0)],
        "unique_locals": ["rows"],
    }, [(frame, {"rows": value}) for value in values]


def engine_call_fixed_container_body(source):
    name_list, name_map, name_text = (f"arity_debug_fixed_{name}" for name in ("list_body", "map_body", "name_list"))
    list_body, map_body = method_lines(source, name_list), method_lines(source, name_map)
    def positions(body, kind):
        return [body[0][0], *(next(line for line, text in body if f"{when} {kind} update" in text)
                              for when in ("before", "after"))]
    list_lines, map_lines = positions(list_body, "list"), positions(map_body, "map")
    text_line = next(line for line, text in enumerate(source, 1) if f"fun {name_text}(" in text)
    lines = list_lines + map_lines + [text_line]
    frames = [[ARITY_STORE, line, name] for line, name in zip(lines, [name_list] * 3 + [name_map] * 3 + [name_text], strict=True)]
    watches = (["rows[0]"] * 3) + (['rows["a"]', 'typeof(rows["b"])', 'rows["b"]']) + ["typeof(rows[0])"]
    snapshots = ["[2, 5]", "[2, 5]", "[17, 5]", '{"a": 2, "b": null}', '{"a": 2, "b": null}',
                 '{"a": 2, "b": 12}', '[&"ordinary", &"Ω"]']
    return {
        "anchors": [list_lines[0], list_lines[-1], map_lines[0], map_lines[-1], text_line],
        "step_after": [list_lines[0], map_lines[0]],
        "calls": [[name_list, "[2, 5]"], [name_map, '{"a": 2, "b": null}'], [name_text, '["ordinary", &"Ω"]']],
        "results": ["7:22", "2:12", "ordinary/Ω"], "variant_literal_arguments": {str(i): [0] for i in range(3)},
        "record_full_stack": True, "expected_full_stacks": [[3, *frame] for frame in frames],
        "verify_containers_unchanged": True, "variant_frame_prefix": "arity_debug_fixed_",
        "variant_values": {"rows": snapshots},
        "expected_variants": [[line, "rows", kind] for line, kind in zip(
            lines, ["Array"] * 3 + ["Dictionary"] * 3 + ["Array"], strict=True)],
        "evaluation_queries": dict(zip(lines, watches, strict=True)),
        "expected_evaluations": [[line, query, seen] for line, query, seen in zip(
            lines, watches, [2, 2, 17, 2, 0, 12, 21], strict=True)],
        "per_stop_locals": True, "unique_locals": ["rows", "before"],
    }, list(zip(frames, [{"before": None}, {"before": None}, {"before": 7},
                         {"before": None}, {"before": None}, {"before": 2}, {}], strict=True))



def engine_call_fixed_container_limits(source):
    name = "kotlin_maybe_rows"
    dynamic = "kotlin_variant_kind"
    lines = [next(line for line, text in enumerate(source, 1) if f"fun {method}(" in text)
             for method in (name, dynamic)]
    variants = [
        ([name, "[" + ", ".join(["1"] * 64) + "]"], 64, {"rows": [1] * 64}),
        ([name, "[" + ", ".join(["1"] * 65) + "]"], 65, {"rows": "<collection exceeds debug limit>"}),
        ([name, "[1, true]"], None, {"rows": "<collection unavailable>"}),
        ([dynamic, "[1, 2]"], "List:2", {"value": [1, 2]}),
    ]
    frames = [["res://scripts/loadout.kt", lines[0] if invocation[0] == name else lines[1], invocation[0]]
              for invocation, _, _ in variants]
    return {
        "anchors": lines, "calls": [args for args, _, _ in variants], "results": [result for _, result, _ in variants],
        "integer_result_indices": [0, 1], "variant_literal_arguments": {str(i): [0] for i in range(len(variants))},
        "expected_call_errors": [name], "per_stop_locals": True, "unique_locals": ["rows", "value"],
        "record_full_stack": True, "expected_full_stacks": [[3, *frame] for frame in frames],
    }, [(frame, values) for frame, (_, _, values) in zip(frames, variants, strict=True)]



def engine_call_fixed_unsigned_collections(source):
    list_method, map_method = "kotlin_ubyte_list_next", "kotlin_ulong_map_half"
    declarations = {
        name: next(line for line, text in enumerate(source, 1) if f"fun {name}(" in text)
        for name in (list_method, map_method)
    }
    too_large, invalid = "<collection exceeds debug limit>", "<collection unavailable>"
    cases = [
        (list_method, "PackedInt64Array(0, 254)", [1, 255], [0, 254], 28),
        (list_method, json.dumps([4] * 64), [5] * 64, [4] * 64, 28),
        (list_method, json.dumps([4] * 65), [5] * 65, too_large, 4),
        (list_method, "[0, -1, 256]", None, invalid, 4),
        (map_method, '{"edge": 9223372036854775807, "zero": 0}', {"edge": 4611686018427387903, "zero": 0},
         {"edge": 9223372036854775807, "zero": 0}, 27),
        (map_method, '{"edge": -1}', None, invalid, 4),
    ]
    frames = [["res://scripts/loadout.kt", declarations[method], method] for method, *_ in cases]
    expression = "typeof(xs)"
    return {
        "anchors": list(declarations.values()),
        "calls": [[method, arg] for method, arg, *_ in cases],
        "results": [result for _, _, result, _, _ in cases],
        "variant_literal_results": {str(index): json.dumps(case[2]) for index, case in enumerate(cases)
                                    if isinstance(case[2], (list, dict))},
        "variant_literal_arguments": {str(index): [0] for index in range(len(cases))},
        "verify_containers_unchanged": True,
        "expected_call_errors": [list_method, map_method],
        "record_full_stack": True,
        "expected_full_stacks": [[3, *frame] for frame in frames],
        "evaluation_queries": dict.fromkeys(declarations.values(), expression),
        "expected_evaluations": [[frame[1], expression, case[-1]] for frame, case in zip(frames, cases, strict=True)],
        "unique_locals": ["xs"],
        "per_stop_locals": True,
    }, [(frame, {"xs": case[3]}) for frame, case in zip(frames, cases, strict=True)]


def remote_string_watches(source, *, sums=False, mixed=False):
    function = "kotlin_condition_sites"
    body = method_lines(source, function)
    live = next(i for i, line in body if line.strip() == "total += text.length")
    done = next(i for i, line in body if line.strip() == "return total + rounds")
    queries = [
        'text.substr(0, n)', 'text.substr(6, n).to_upper()', 'text.substr(6).length()',
        'text.find("note", 1)', 'text.begins_with("local")', 'text.ends_with("missing")',
        'text.find("?.")', 'text.find(",)")', 'text.find("\\"")',
        'text.left(n).right(2)', "text.substr(0, 1).find('l')", 'text.contains("cal-")',
        'text.rfind("o")', 'text.findn("LO", 0)', 'text.rfindn("O", 5)',
        'text.find("note", n)', 'text.substr(n, 2).to_upper()', 'text.substr(0, -1)',
        'text.substr(0, 1)' + '.to_lower()' * 63,
        'text.substr(0, n + 1)', 'text.substr((n - 1) * 2, n)', 'text.substr(n + 2 * 2, 8 / n)',
        'text.left(13 % n + 2)', 'text.right(n - 5 / 2)', 'text.substr(2 * (n - 1), n).to_upper()',
        "text.find('o', n - -1)", 'text.substr(0, -n / 2 + 5)',
    ]
    samples = [
        ("local-note", 121, ["loca", "NOTE", 4, 6, True, False, -1, -1, -1, "ca", 0,
                             True, 7, 0, 1, 6, "L-", "local-note", "l",
                             "local", "note", "te", "loc", "te", "NOTE", 7, "loc"]),
        (None, 111, []),
        ("甲乙丙丁戊己庚辛壬癸", 121, ["甲乙丙丁", "庚辛壬癸", 4, -1, False, False, -1, -1, -1,
                                   "丙丁", -1, False, -1, -1, -1, -1, "戊己", "甲乙丙丁戊己庚辛壬癸", "甲",
                                   "甲乙丙丁戊", "庚辛壬癸", "壬癸", "甲乙丙", "壬癸", "庚辛壬癸", -1, "甲乙丙"]),
    ]
    if mixed:
        from debugger_string_watches import MIXED
        queries.extend(q.removeprefix("p ").replace("?.", ".").replace("$2", "n")
                       .replace("times", "n").replace("note.", "text.", 1) for q, _ in MIXED)
        samples[0][2].extend(["loc", "te", "note", "loc", "te", "loc", 7, "loca"])
        samples[2][2].extend(["甲乙丙", "壬癸", "庚辛壬癸", "甲乙丙", "壬癸", "甲乙丙", -1, "甲乙丙丁"])
    if sums:
        from debugger_string_watches import STRING_SUMS
        queries.extend(q.removeprefix("p ").replace("?.", ".", 1).replace("$1", "text")
                       .replace("times", "n").replace("note.", "text.", 1).replace("+ note", "+ text")
                       .replace("(note +", "(text +") for q, _ in STRING_SUMS)
        samples[0][2].extend([0, 6, -1, 0, 6, True, True, False, -1, 2, -1, -1])
        samples[2][2].extend([-1, -1, -1, -1, -1, True, True, False, -1, -1, -1, 0])
    evaluations, stops = [], []
    for text, result, answers in samples:
        if text is not None:
            stops.append(([STORE, live, function], {"text": text, "n": 4}))
            evaluations.extend([live, q, v] for q, v in zip(queries, answers, strict=True))
        stops.append(([STORE, done, function], {"text": text, "n": 4}))
        evaluations.extend([[done, "text == null", text is None], [done, "total + rounds", result]])
    return {
        "anchors": [live, done], "calls": [[function, 4, t] for t, _, _ in samples],
        "typed_integer_arguments": True, "integer_results": True, "results": [v for _, v, _ in samples],
        "present_locals": {live: ["text", "n"], done: ["text", "n"]},
        "evaluation_queries": {live: queries, done: ["text == null", "total + rounds"]},
        "expected_evaluations": evaluations, "strict_evaluation_types": True,
    }, stops


DIRECT_METHOD_CASES = {
    "engine-call-fixed-list-values": engine_call_fixed_list_values,
    "engine-call-fixed-container-body": engine_call_fixed_container_body,
    "engine-call-fixed-container-limits": engine_call_fixed_container_limits,
    "engine-call-fixed-unsigned-collections": engine_call_fixed_unsigned_collections,
    "engine-call-opaque-preview": engine_call_opaque_preview,
    "engine-call-collection-rest-lists": engine_call_collection_rest_lists,
    "engine-call-collection-rest-shapes": engine_call_collection_rest_shapes,
    "engine-call-collection-rest-body": engine_call_collection_rest_body,
    "engine-call-collection-rest-limits": engine_call_collection_rest_limits,
    "engine-call-value-rest-paths": engine_call_value_rest_paths,
    "engine-call-value-rest-shapes": engine_call_value_rest_shapes,
    "engine-call-value-rest-body": engine_call_value_rest_body,
    "engine-call-value-rest-refusals": engine_call_value_rest_refusals,
    "engine-call-fixed-mixed": engine_call_fixed_mixed,
    "engine-call-fixed-float": engine_call_fixed_float,
    "engine-call-fixed-step": engine_call_fixed_step,
    "engine-call-fixed-controls": engine_call_fixed_controls,
    "engine-call-formals": engine_call_formals,
    "engine-call-rest-body": engine_call_rest_body,
    "engine-call-rest-limits": engine_call_rest_limits,
    "engine-call-rest-invalid": engine_call_rest_invalid,
    "engine-call-default-vector": engine_call_default_vector,
    "direct-method-entry": direct_method_entry,
    "direct-method-step": lambda source: direct_method_entry(source, step=True),
    "direct-method-nested": direct_method_nested,
    "direct-method-literal-defaults": direct_method_literal_defaults,
}


CASES = {
    "remote-string-watches": remote_string_watches,
    "remote-string-mixed": lambda source: remote_string_watches(source, mixed=True),
    "remote-string-sums": lambda source: remote_string_watches(source, sums=True),
    **DIRECT_METHOD_CASES,
    "authored-conditions": authored_conditions,
    "custom-range": custom_range,
    "grouped-custom-ranges": grouped_custom_ranges,
    "member-extension-ranges": member_extension_ranges,
    "private-member-long-range-frames": private_member_long_range_frames,
    "private-member-long-range-step": lambda source: private_member_long_range_frames(source, step=True),
    "private-member-long-range-negative": private_member_long_range_negative,
    "member-extension-when-membership": member_extension_when_membership,
    "member-when-contains-caller-frames": member_when_contains_caller_frames,
    "member-when-contains-caller-step": lambda source: member_when_contains_caller_frames(source, step=True),
    "grouped-index-operands": grouped_index_operands,
    "grouped-index-assignments": grouped_index_assignments,
    "grouped-index-compound": grouped_index_compound,
    "grouped-property-compound": grouped_property_compound,
    "named-local-capture": named_local_capture,
    "named-local-capture-index": named_local_capture_index,
    "named-local-capture-shadow": named_local_capture_shadow,
    "grouped-elvis": grouped_elvis,
    "grouped-transfers": grouped_transfers,
    "grouped-try-transfers": grouped_try_transfers,
    "conditional-assignments": conditional_assignments,
    "conditional-arguments": conditional_arguments,
    "reordered-conditionals": reordered_conditionals,
    "conditional-loops": conditional_loops,
    "conditional-arms": conditional_arms,
    "conditional-subjects": conditional_subjects,
    "conditional-headers": conditional_headers,
    "conditional-do-tails": conditional_do_tails,
    "conditional-for-sources": conditional_for_sources,
    "boolean-return-groups": boolean_return_groups,
    "elvis-transfer-groups": elvis_transfer_groups,
    "safe-transfer-groups": safe_transfer_groups,
    "elvis-argument-groups": elvis_argument_groups,
    "null-control-operands": null_control_operands,
    "null-boolean-headers": null_boolean_headers,
    "structured-template-operands": structured_template_operands,
    "raw-line-template-operands": raw_line_template_operands,
    "raw-short-template-operands": raw_short_template_operands,
    "mixed-template-concat": mixed_template_concat,
    "structured-index-operands": structured_index_operands,
    "structured-index-updates": structured_index_updates,
    "structured-operator-operands": structured_operator_operands,
    "structured-spreads": structured_spreads,
    "catch-scope": catch_scope,
    "structured-writes": structured_writes,
    "structured-when-labels": structured_when_labels,
    "structured-prefix": structured_prefix,
    "structured-infix": structured_infix,
    "structured-short-circuit": structured_short_circuit,
    "signed-bound-divisors": signed_bound_divisor_continuations,
    "structured-arithmetic": structured_arithmetic,
    "member-extension-compounds": member_extension_compounds,
    "private-member-value-plus-frames": private_member_value_plus_frames,
    "private-member-value-plus-step": lambda source: private_member_value_plus_frames(source, step=True),
    "private-member-value-plus-negative": private_member_value_plus_negative,
    "private-member-value-plus-writebacks": private_member_value_writebacks,
    **{f"private-member-{name.lower()}-{mode}": (
        lambda source, name=name, mode=mode: private_member_assignment_negative(source, name)
        if mode == "negative" else private_member_assignment_frames(source, name, step=mode == "step"))
        for name in MEMBER_ASSIGNMENTS for mode in ("frames", "step", "negative")},
    "stored-lambda-snapshot": stored_lambda_snapshot,
    "foreign-stored-lambda-snapshot": foreign_stored_lambda_snapshot,
    "property-accessor-invocation": property_accessor_invocation,
    "property-accessor-independent-frame": property_accessor_independent_frame,
    "property-public-accessor-independent-frame": property_public_accessor_independent_frame,
    "property-accessor-transfer-continuations": property_accessor_transfer_continuations,
    "property-accessor-inline-continuations": property_accessor_inline_continuations,
    "property-expression-getter": property_expression_getter,
    "property-expression-setter": property_expression_setter,
    "property-setter-arguments": property_setter_arguments,
    "property-math-setter-arguments": property_math_setter_arguments,
    "property-handle-setter-arguments": property_handle_setter_arguments,
    "property-node-setter-arguments": property_node_setter_arguments,
    "property-resource-setter-arguments": property_resource_setter_arguments,
    "property-signal-setter-arguments": property_signal_setter_arguments,
    "property-callable-setter-arguments": property_callable_setter_arguments,
    "property-packed-setter-arguments": property_packed_setter_arguments,
    "ordinary-debugger-collection-inspection": ordinary_debugger_collection_inspection,
    "property-scalar-collection-setter-arguments": property_scalar_collection_setter_arguments,
    "property-mixed-nested-setter-arguments": property_mixed_nested_setter_arguments,
    "property-member-extension-accessors": property_member_extension_accessors,
    "property-value-member-extensions": property_value_member_extensions,
    "property-top-level-extension-accessors": property_top_level_extension_accessors,
    "property-inline-top-level-extension-accessors": property_inline_top_level_extension_accessors,
    "property-declared-inline-getter": property_declared_inline_getter,
    "property-declared-inline-math-accessors": property_declared_inline_math_accessors,
    "property-backing-field-writes": property_backing_field_writes,
    "property-backing-field-compounds": property_backing_field_compounds,
    "property-backing-field-updates": property_backing_field_updates,
    "property-declared-inline-setter": property_declared_inline_setter,
    "property-declared-inline-block": property_declared_inline_block,
    "property-inline-member-extension-accessors": property_inline_member_extension_accessors,
    "property-inline-value-member-extensions": property_inline_value_member_extensions,
    "property-object-member-extensions": property_object_member_extensions,
    "property-visible-inline-accessors": property_visible_inline_accessors,
    "detached-stored-lambda-frame": detached_stored_lambda_frame,
    "detached-object-receiver-callbacks": detached_object_receiver_callbacks,
    "detached-psi-signature-callbacks": detached_psi_signature_callbacks,
    "property-native-value-receivers": property_native_value_receivers,
    "detached-native-value-callbacks": detached_native_value_callbacks,
    "detached-fixed-array-callbacks": detached_fixed_array_callbacks,
    "detached-unsigned-array-callbacks": detached_unsigned_array_callbacks,
    "detached-unsigned-long-array-callbacks": detached_unsigned_long_array_callbacks,
    "detached-packed-receiver-callbacks": detached_packed_receiver_callbacks,
    "detached-mixed-snapshot-callbacks": detached_mixed_snapshot_callbacks,
    "detached-math-receiver-callback": detached_math_receiver_callback,
    "detached-multi-scalar-callback-frame": detached_multi_scalar_callback_frame,
    "detached-typed-math-callback-frame": detached_typed_math_callback_frame,
    "inline-structured-accessors": inline_structured_accessors,
    "property-container-accessor-receivers": property_container_accessor_receivers,
    "property-authored-collection-budget": property_authored_collection_budget,
    "complex-lambda-headers": complex_lambda_headers,
    "detached-tuple-callback-frames": detached_tuple_callback_frames,
    "detached-math-tuple-callback-frames": detached_math_tuple_callback_frames,
    "detached-general-object-callback-frames": detached_general_object_callback_frames,
    "detached-container-callback-frame": detached_container_callback_frame,
    "detached-zero-argument-callbacks": detached_zero_argument_callbacks,
    "detached-implicit-argument-callback": detached_implicit_argument_callback,
    "detached-math-rows-callback-frames": detached_math_rows_callback_frames,
    "detached-destructured-callback-frames": detached_destructured_callback_frames,
    "detached-colored-tuple-callback-frames": detached_colored_tuple_callback_frames,
    "detached-object-callback-frame": detached_object_callback_frame,
    "detached-wrapper-callback-frame": lambda source: detached_object_callback_frame(source, "wrapper"),
    "foreign-returning-lambda-snapshot": foreign_returning_lambda_snapshot,
    "structured-elvis-when": structured_elvis_when,
    "safe-values": safe_values,
    "grouped-membership": grouped_membership,
    "script-value-contains-frames": script_value_contains_frames,
    "script-value-contains-step": lambda source: script_value_contains_frames(source, step=True),
    "script-value-contains-reused": script_value_contains_reused,
    "split-type-operands": split_type_operands,
    "grouped-type-operands": grouped_type_operands,
    "closing-type-operands": closing_type_operands,
    "split-bound-references": split_bound_references,
    "split-unbound-references": split_unbound_references,
    "split-parameterized-references": split_parameterized_references,
    "leading-reference-operators": leading_reference_operators,
    "closing-reference-receivers": closing_reference_receivers,
    "split-class-references": split_class_references,
    "grouped-boolean": grouped_boolean,
    "local-updates": local_updates,
    "split-local-updates": split_local_updates,
    "odd-divisors": odd_divisors,
    "parity-divisors": parity_divisors,
    "forced-bit-divisors": forced_bit_divisors,
    "cross-width-divisors": cross_width_divisors,
    "bounded-arithmetic-divisors": bounded_arithmetic_divisors,
    "rotated-divisors": rotated_divisors,
    "wrap-and-product-divisors": wrap_and_product_divisors,
    "lowest-bit-divisors": lowest_bit_divisors,
    "offset-xor-divisors": offset_xor_divisors,
    "inline-fallback-locals": inline_fallback_locals,
    "inline-extrema-locals": inline_extrema_locals,
    "inline-computed-callback-locals": inline_computed_callback_locals,
    "crossinline-callback-locals": crossinline_callback_locals,
    "inline-derived-binding-locals": inline_derived_binding_locals,
    "inline-try-callback-locals": inline_try_callback_locals,
    "inline-nullable-callback-locals": inline_nullable_callback_locals,
    "inline-typed-scalar-locals": inline_typed_scalar_locals,
    "immutable-callback-step": immutable_callback_step,
    "selected-authored-callback-locals": selected_authored_callback_locals,
    "nested-authored-callback-locals": nested_authored_callback_locals,
    "subject-selected-callback-locals": subject_selected_callback_locals,
    "ordered-guard-argument-locals": ordered_guard_argument_locals,
    "branch-guard-divisors": branch_guard_divisors,
    "relay-guard-divisors": relay_guard_divisors,
    "alias-guard-divisors": alias_guard_divisors,
    "subject-guard-divisors": subject_guard_divisors,
    "range-guard-divisors": range_guard_divisors,
    "earlier-inline": earlier_inline_callbacks,
    "standard-inline": standard_inline_callbacks,
    "repeat-inline-locals": repeat_inline_locals,
    "result-inline-branches": result_inline_branches,
    "result-selected-callbacks": result_selected_callbacks,
    "iterable-inline-locals": iterable_inline_locals,
    "fold-inline-locals": fold_inline_locals,
    "iterable-map-expression": iterable_map_expression,
    "iterable-map-indexed": iterable_map_indexed,
    "iterable-filter-results": iterable_filter_results,
    "collection-prefix-predicates": collection_prefix_predicates,
    "collection-quantified-predicates": collection_quantified_predicates,
    "collection-selection-predicates": collection_selection_predicates,
    "collection-required-selection": collection_required_selection,
    "collection-lookup-counts": collection_lookup_counts,
    "sequence-terminal-predicates": sequence_terminal_predicates,
    "sequence-terminal-accumulation": sequence_terminal_accumulation,
    "sequence-materializing-callbacks": sequence_materializing_callbacks,
    "sequence-destination-transforms": sequence_destination_transforms,
    "sequence-map-destinations": sequence_map_destinations,
    "indexed-map-watch": indexed_map_watch,
    "integer-map-watch-boundaries": integer_map_watch_boundaries,
    "text-predicates": text_predicates,
    "text-transforms": text_transforms,
    "text-accumulation": text_accumulation,
    "text-associations": text_associations,
    "text-extrema": text_extrema,
    "text-actions": text_actions,
    "sequence-actions": sequence_actions,
    "collection-unit-actions": collection_unit_actions,
    "callback-transfers": callback_transfers,
    "callback-branch-locals": callback_branch_locals,
    "callback-operands": callback_operands,
    "nested-callback-bindings": nested_callback_bindings,
    "inline-parameter-shadow": inline_parameter_shadow,
    "standalone-inline-formals": standalone_inline_formals,
    "standalone-destructured-formals": standalone_destructured_formals,
    "unsupported-inline-shadows": unsupported_inline_shadows,
    "inline-local-shadows": inline_local_shadows,
    "inline-initialized-values": inline_initialized_values,
    "inline-assignment-visibility": inline_assignment_visibility,
    "collection-nullable-transforms": collection_nullable_transforms,
    "collection-labeled-results": collection_labeled_results,
    "fold-accumulation-results": fold_accumulation_results,
    "reduction-results": reduction_results,
    "association-results": association_results,
    "paired-collection-results": paired_collection_results,
    "array-callback-results": array_callback_results,
    "iteration-callbacks": iteration_callbacks,
    "eager-iteration-actions": eager_iteration_actions,
    "array-accumulation-results": array_accumulation_results,
    "collection-partition-results": collection_partition_results,
    "collection-zip-results": collection_zip_results,
    "collection-flattening-results": collection_flattening,
    "collection-grouping-results": collection_grouping,
    "destination-collection-results": destination_collection_results,
    "iterable-map-translation": iterable_map_translation,
    "custom-infix": custom_infix,
    "grouped-infix": grouped_infix,
    "member-extension-infix": member_extension_infix,
    "private-member-infix-frames": private_member_infix_frames,
    "private-member-infix-step": lambda source: private_member_infix_frames(source, step=True),
    "private-member-infix-reused": private_member_infix_reused,
    "private-member-infix-negative": private_member_infix_negative,
    "grouped-operator-receivers": grouped_operator_receivers,
    "assignment-setters": assignment_setters,
    "commented-destructuring": commented_destructuring,
    "composite-control": composite_control_conditions,
    "scoped-loop-tail": scoped_loop_tail,
    "initialized-continue-tail": initialized_continue_tail,
    "late-initialized-tail": late_initialized_tail,
    "when-subject-entry": when_subject_entry,
    "when-dynamic-labels": when_dynamic_labels,
    "when-grouped-subject": when_grouped_subject,
    "when-bound-continuation": when_bound_continuation,
    "when-typed-continuation": when_typed_continuation,
    "when-parameterized-continuation": when_parameterized_continuation,
    "when-callable-projected-continuation": when_callable_projected_continuation,
    "commented-inline-entry": commented_inline_entries,
    "nullable-inline-scope": nullable_inline_scope,
    "reordered-inline-scope": reordered_inline_scope,
    "when-inline-scope": when_inline_scope,
    "split-comparisons": split_comparisons,
    "member-extension-ordering": member_extension_ordering,
    "private-member-object-comparison-frames": private_member_object_comparison_frames,
    "private-member-object-comparison-step": lambda source: private_member_object_comparison_frames(source, step=True),
    "private-member-object-comparison-reused": private_member_object_comparison_reused,
    "private-member-object-comparison-negative": private_member_object_comparison_negative,
    "split-literal-null": split_literal_null,
    "split-floating-comparisons": split_floating_comparisons,
    "split-comparison-inline-guard": split_comparison_inline_guard,
    "split-prefix-operands": split_prefix_operands,
    "member-extension-prefix": member_extension_prefix,
    "script-value-sign-frames": script_value_sign_frames,
    "script-value-sign-step": lambda source: script_value_sign_frames(source, step=True),
    "script-value-sign-reused": script_value_sign_reused,
    "script-value-not-frames": script_value_not_frames,
    "script-value-not-step": lambda source: script_value_not_frames(source, step=True),
    "script-value-not-reused": script_value_not_reused,
    "private-member-prefix-frame": private_member_prefix_frame,
    "private-member-prefix-exception": lambda source: private_member_prefix_frame(source, throwing=True),
    "private-member-prefix-negative": private_member_prefix_negative,
    "private-member-binary-wide": private_member_binary_frame,
    "private-member-binary-narrow": lambda source: private_member_binary_frame(source, shape="narrow"),
    "private-member-binary-exception": lambda source: private_member_binary_frame(source, shape="exception"),
    "private-member-binary-negative": private_member_binary_negative,
    "private-member-arithmetic-frames": private_member_arithmetic_frames,
    "private-member-arithmetic-negative": private_member_arithmetic_negative,
    "private-member-ordering-frames": private_member_ordering_frames,
    "private-member-ordering-negative": private_member_ordering_negative,
    "private-member-lookup-frames": private_member_lookup_frames,
    "private-member-lookup-negative": private_member_lookup_negative,
    "private-member-index-set": private_member_index_set,
    "private-member-index-set-negative": private_member_index_set_negative,
    "selector-chain-locals": selector_chain_locals,
    "inline-scope-snapshot": inline_scope_snapshot,
    "finally-definite-assignment": finally_definite_assignment,
    "do-while-definite-assignment": do_while_definite_assignment,
    "nonreturning-definite-assignment": nonreturning_definite_assignment,
    "labeled-loop-definite-assignment": labeled_loop_definite_assignment,
    "branch-loop-definite-assignment": branch_loop_definite_assignment,
    "finally-loop-definite-assignment": finally_loop_definite_assignment,
    "constant-while-definite-assignment": constant_while_definite_assignment,
    "indexed-update-locals": indexed_update_locals,
}


def verify(root, engine, log, case, *, extra_scripts=()):
    if case in {"engine-call-default-vector", "engine-call-fixed-float", "engine-call-fixed-controls",
                "engine-call-fixed-list-values", "engine-call-fixed-container-limits", "engine-call-fixed-unsigned-collections"}:
        file_name = "loadout.kt"
    elif case == "engine-call-collection-rest-lists":
        file_name = "callable_store.kt"
    else:
        file_name = "arity_store.kt" if case in DIRECT_METHOD_CASES else "break_store.kt"
    file_path = "scripts/" + file_name
    source = (root / "test-project" / file_path).read_text().splitlines()
    fixture, expected = CASES[case](source)
    toolchain = json.loads((root / "tools.lock.json").read_text())
    release = toolchain["godot_release"].replace("-", ".")
    engine_marker = f"v{release}.official.{toolchain['engine_commit'][:9]}"
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-authored-conditions-") as directory:
        tmp = Path(directory)
        receiver = tmp / "receiver"
        game = tmp / "game"
        receiver.mkdir()
        for name in (EXT, BINDING, file_path, "scripts/closure_store.kt", *extra_scripts):
            (game / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(root / "test-project" / name, game / name)
        (game / ".godot").mkdir()
        (game / ".godot/extension_list.cfg").write_text(f"res://{EXT}\n")
        target = "res://" + file_path
        (game / "game.gd").write_text(GAME.replace(STORE, target))
        (receiver / "receiver.gd").write_text(RECEIVER.replace(STORE, target))
        for project in (receiver, game):
            (project / "project.godot").write_text(PROJECT)
            (project / "fixture.json").write_text(json.dumps(fixture))
        receiver_output = tmp / "receiver.log"
        # The receiver can report more than a pipe buffer while the game waits
        # for its next debugger command. Write its output directly to a file.
        with receiver_output.open("w") as stream:
            host = subprocess.Popen([str(engine), "--headless", "--disable-crash-handler", "--path", str(receiver),
                                     "--script", "res://receiver.gd"], stdout=stream, stderr=subprocess.STDOUT)
        try:
            port = receiver / "port"
            for _ in range(200):
                if port.exists() and (address := port.read_text().strip()):
                    break
                if host.poll() is not None:
                    raise RuntimeError(receiver_output.read_text())
                time.sleep(0.05)
            else:
                raise RuntimeError("headless debugger receiver never listened")
            result = subprocess.run([str(engine), "--headless", "--disable-crash-handler", "--path", str(game),
                                     "--remote-debug", f"tcp://127.0.0.1:{address}", "--script", "res://game.gd"],
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=25)
            try:
                host.wait(timeout=8)
            except subprocess.TimeoutExpired:
                log.write_text(f"game_exit={result.returncode}\n{result.stdout}\n"
                               f"receiver_exit=timeout\n{receiver_output.read_text()}")
                raise
            output = receiver_output.read_text()
            log.write_text(f"game_exit={result.returncode}\n{result.stdout}\n"
                           f"receiver_exit={host.returncode}\n{output}")
        finally:
            if host.poll() is None:
                host.kill()
                host.wait()
    combined = output + result.stdout
    errors = [line for line in combined.splitlines() if "ERROR:" in line]
    expected_errors = fixture.get("expected_call_errors", [])
    if expected_errors:
        for method in expected_errors:
            matching = [line for line in errors if "Error calling method from 'callv'" in line and f"::{method}" in line]
            if len(matching) != 1:
                raise RuntimeError(f"Expected one Godot callv refusal for {method}, see {log}")
            errors.remove(matching[0])
    if result.returncode or host.returncode or engine_marker not in combined or errors:
        raise RuntimeError(f"Engine or remote receiver failed, see {log}")
    if fixture.get("alternate_call_indices"):
        routed = [(int(index), object_id) for index, object_id in
                  re.findall(r"^AUTHORED_CONDITIONS_RECEIVER (\d+) (-?\d+)$", result.stdout, re.M)]
        alternate = set(fixture["alternate_call_indices"])
        primary_ids = {object_id for index, object_id in routed if index not in alternate}
        alternate_ids = {object_id for index, object_id in routed if index in alternate}
        if ([index for index, _ in routed] != list(range(len(fixture["calls"])))
                or len(primary_ids) != 1 or len(alternate_ids) != 1 or primary_ids == alternate_ids):
            raise RuntimeError(f"Expected two real script receivers: {routed}, see {log}")
    done = [json.loads(line.partition("AUTHORED_CONDITIONS_REMOTE_DONE ")[2]) for line in output.splitlines()
            if line.startswith("AUTHORED_CONDITIONS_REMOTE_DONE ")]
    if done != [[fixture["results"], "headless", 0]]:
        raise RuntimeError(f"Wrong callback sequence, display server or ownership state: {done}, see {log}")
    stops = [json.loads(line.partition("AUTHORED_CONDITIONS_REMOTE_STOP ")[2]) for line in output.splitlines()
             if line.startswith("AUTHORED_CONDITIONS_REMOTE_STOP ")]
    if fixture.get("record_full_stack"):
        key = "AUTHORED_CONDITIONS_REMOTE_STACK "
        full_stacks = [json.loads(line.removeprefix(key)) for line in output.splitlines() if line.startswith(key)]
        if full_stacks != fixture["expected_full_stacks"]:
            raise RuntimeError(f"Wrong callback stack ownership or caller position: {full_stacks}, see {log}")
    if "expected_evaluations" in fixture:
        key = "AUTHORED_CONDITIONS_REMOTE_EVALUATED "
        evaluations = [json.loads(line.removeprefix(key)) for line in output.splitlines() if line.startswith(key)]
        if evaluations != fixture["expected_evaluations"] or (fixture.get("strict_evaluation_types") and any(
                type(actual[2]) is not type(wanted[2])
                for actual, wanted in zip(evaluations, fixture["expected_evaluations"]))):
            raise RuntimeError(f"Wrong official debugger expression values: {evaluations}, see {log}")
    if "expected_variants" in fixture:
        key = "AUTHORED_CONDITIONS_REMOTE_VARIANT "
        actual_variants = [json.loads(line.removeprefix(key)) for line in output.splitlines() if line.startswith(key)]
        if ([row[:3] for row in actual_variants] != fixture["expected_variants"]
                or any(row[4] is not True for row in actual_variants)):
            raise RuntimeError(f"Wrong typed debugger variables: {actual_variants}, see {log}")
    if fixture.get("verify_signal_lifetime"):
        owned = re.findall(r"^AUTHORED_CONDITIONS_SIGNAL_OWNER (-?\d+)$", result.stdout, re.M)
        freed = re.findall(r"^AUTHORED_CONDITIONS_SIGNAL_OWNER_FREED (-?\d+)$", result.stdout, re.M)
        observed = [row[3] for row in actual_variants if row[2] == "Signal"]
        if len(owned) != 1 or freed != owned or observed != [*owned, "0"]:
            raise RuntimeError(f"Borrowed Signal identity or cleanup changed: {owned}, {freed}, {observed}, see {log}")
    if fixture.get("verify_rid_lifetime"):
        allocated = re.findall(r"^AUTHORED_CONDITIONS_RID_ALLOCATED (\d+)$", result.stdout, re.M)
        released = re.findall(r"^AUTHORED_CONDITIONS_RID_RELEASED (\d+)$", result.stdout, re.M)
        observed = [row[3] for row in actual_variants if row[2] == "RID"]
        if (len(allocated) != 1 or released != allocated or observed != [f"RID({allocated[0]})", "RID()"]
                or "RID allocations" in result.stdout):
            raise RuntimeError(f"Borrowed RID identity or ownership changed: {allocated}, {released}, {observed}, see {log}")
    if fixture.get("verify_borrowed_nodes"):
        borrowed = re.findall(r"^AUTHORED_CONDITIONS_BORROWED_NODE (\d+)$", result.stdout, re.M)
        freed = re.findall(r"^AUTHORED_CONDITIONS_FREED_NODE (\d+)$", result.stdout, re.M)
        observed = [row[3] for row in actual_variants if row[2] == "EncodedObjectAsID"]
        concrete_ref = re.findall(r"^AUTHORED_CONDITIONS_CONCRETE_REFERENCE (-?\d+)$", result.stdout, re.M)
        freed_ref = re.findall(r"^AUTHORED_CONDITIONS_CONCRETE_REFERENCE_FREED (-?\d+)$", result.stdout, re.M)
        concrete_loop = re.findall(r"^AUTHORED_CONDITIONS_CONCRETE_LOOP (-?\d+)$", result.stdout, re.M)
        if (len(borrowed) != 2 or borrowed[0] == borrowed[1] or freed != borrowed or
                len(concrete_ref) != 1 or freed_ref != concrete_ref or len(concrete_loop) != 1 or
                observed != [borrowed[0], borrowed[1], borrowed[1], concrete_ref[0], concrete_loop[0]]):
            raise RuntimeError(f"Borrowed accessor identity or ownership changed: {observed}, see {log}")
    if fixture.get("verify_borrowed_resource"):
        def ids(label):
            return re.findall(rf"^AUTHORED_CONDITIONS_REFERENCE_{label} (-?\d+)$", result.stdout, re.M)

        sole, retained = ids("SOLE"), ids("RETAINED")
        observed = [row[3] for row in actual_variants if row[2] == "EncodedObjectAsID"]
        if (len(sole) != 1 or len(retained) != 1 or sole == retained or ids("SOLE_DEAD") != sole
                or ids("RETAINED_DEAD") != retained or observed != sole + retained * 2):
            raise RuntimeError(f"Borrowed reference identity or cleanup changed: {sole}, {retained}, {observed}, see {log}")
    if fixture.get("verify_general_callback_objects"):
        observed = [(row[1], row[3]) for row in actual_variants if row[2] == "EncodedObjectAsID"]
        if (len(observed) != 4 or [name for name, _ in observed] != ["source", "alias"] * 2
                or observed[0][1] != observed[1][1] or observed[2][1] != observed[3][1]
                or observed[0][1] == observed[2][1] or any(int(object_id) <= 0 for _, object_id in observed)):
            raise RuntimeError(f"Distinct callback instances or alias identity changed: {observed}, see {log}")
    if fixture.get("verify_borrowed_callback_objects"):
        for kind, argument in (("NODE", "node"), ("RESOURCE", "resource")):
            ids = re.findall(rf"^AUTHORED_CONDITIONS_CALLBACK_{kind} (-?\d+)$", result.stdout, re.M)
            observed = [row[3] for row in actual_variants if row[2] == "EncodedObjectAsID"
                        and row[1] in {argument, argument + "Alias"}]
            if (len(ids) != 4 or ids[1] != "0" or len(set(ids)) != 4
                    or any((int(ids[i]) < 0) != (kind == "RESOURCE") for i in (0, 2, 3))
                    or observed != [ids[0]] * 3 + [ids[3]] * 3):
                raise RuntimeError(f"Callback object identity changed for {kind}: {ids}, {observed}, see {log}")
    required_locals = fixture.get("present_locals", {})
    excluded_locals = fixture.get("absent_locals", {})
    for frame, variables in stops:
        missing = set(required_locals.get(frame[1], ())) - variables.keys()
        if missing:
            raise RuntimeError(f"Missing named locals {sorted(missing)} at {frame}, see {log}")
        leaked = set(excluded_locals.get(frame[1], ())) & variables.keys()
        if leaked:
            raise RuntimeError(f"Unexpected named locals {sorted(leaked)} at {frame}, see {log}")
    if fixture.get("per_stop_locals"):
        if len(stops) != len(expected):
            raise RuntimeError(f"Expected {len(expected)} snapshots, got {len(stops)}, see {log}")
        actual = [(frame, {name: variables.get(name) for name in local_names})
                  for (frame, variables), (_, local_names) in zip(stops, expected, strict=True)]
    else:
        observed_variables = expected[0][1]
        actual = [(frame, {name: variables.get(name) for name in observed_variables}) for frame, variables in stops]
    if case in {"collection-required-selection", "collection-lookup-counts", "sequence-terminal-predicates"}:
        outer_line = fixture["anchors"][-1]
        if any({"key", "value"} & variables.keys() for frame, variables in stops if frame[1] == outer_line):
            raise RuntimeError(f"Selection predicate locals escaped their callback, see {log}")
    if case == "sequence-terminal-accumulation":
        outer_line = fixture["anchors"][-1]
        if any({"position", "accumulator", "item"} & variables.keys()
               for frame, variables in stops if frame[1] == outer_line):
            raise RuntimeError(f"Sequence accumulator locals escaped their callback, see {log}")
    if case in {"sequence-materializing-callbacks", "sequence-map-destinations"}:
        outer_line = fixture["anchors"][-1]
        if any({"item", "keyItem", "valueItem"} & variables.keys()
               for frame, variables in stops if frame[1] == outer_line):
            raise RuntimeError(f"Sequence selector locals escaped their callback, see {log}")
    if case == "sequence-destination-transforms":
        outer_line = fixture["anchors"][-1]
        if any({"position", "key", "value"} & variables.keys()
               for frame, variables in stops if frame[1] == outer_line):
            raise RuntimeError(f"Sequence transform locals escaped their callback, see {log}")
    if case in {"text-predicates", "text-transforms", "text-extrema", "text-actions"}:
        outer_line = fixture["anchors"][-1]
        if any({"position", "letter"} & variables.keys() for frame, variables in stops if frame[1] == outer_line):
            raise RuntimeError(f"Text predicate variables escaped their callback, see {log}")
    if case == "text-accumulation":
        outer_line = fixture["anchors"][-1]
        if any({"position", "letter", "accumulator"} & variables.keys()
               for frame, variables in stops if frame[1] == outer_line):
            raise RuntimeError(f"Text accumulation variables escaped their callback, see {log}")
    if case == "text-associations":
        outer_line = fixture["anchors"][-1]
        if any({"letter", "keyLetter", "valueLetter"} & variables.keys()
               for frame, variables in stops if frame[1] == outer_line):
            raise RuntimeError(f"Text selector variables escaped their callback, see {log}")
    if case == "sequence-actions":
        outer_line = fixture["anchors"][-1]
        if any({"item", "position"} & variables.keys() for frame, variables in stops if frame[1] == outer_line):
            raise RuntimeError(f"Sequence action locals escaped their callback, see {log}")
    if case == "collection-unit-actions":
        outer_line = fixture["anchors"][-1]
        if any({"key", "item", "position"} & variables.keys() for frame, variables in stops if frame[1] == outer_line):
            raise RuntimeError(f"Collection action locals escaped their callback, see {log}")
    if case == "callback-transfers":
        ended = set(fixture["anchors"][-2:])
        if any({"position", "item"} & variables.keys() for frame, variables in stops if frame[1] in ended):
            raise RuntimeError(f"Transfer operand locals escaped their callback, see {log}")
    if case in {"callback-branch-locals", "callback-operands", "nested-callback-bindings", "inline-parameter-shadow"}:
        outer_line = fixture["anchors"][-1]
        if any({"position", "item"} & variables.keys() for frame, variables in stops if frame[1] == outer_line):
            raise RuntimeError(f"Branch callback locals escaped their callback, see {log}")
    if case == "standalone-inline-formals":
        inner = fixture["anchors"][0]
        if any(("selected" in variables) != (frame[1] == inner) for frame, variables in stops):
            raise RuntimeError(f"Standalone nested callback binding escaped its scope, see {log}")
    if case == "standalone-destructured-formals":
        inner = fixture["anchors"][0]
        if any("_" in variables or ("third" in variables) != (frame[1] == inner) for frame, variables in stops):
            raise RuntimeError(f"Wrong lifetime for destructured formals, see {log}")
    if case == "unsupported-inline-shadows":
        regular, destructured = fixture["anchors"][:2]
        if any(("item" in variables) == (frame[1] in {regular, destructured}) or
               ("addend" in variables) != (frame[1] == destructured) for frame, variables in stops):
            raise RuntimeError(f"Unsupported callback binding exposed a stale local or survived its scope, see {log}")
    if case == "inline-local-shadows":
        hidden = set(fixture["anchors"][:2])
        if any(("item" in variables) == (frame[1] in hidden) for frame, variables in stops):
            raise RuntimeError(f"An unsupported inline local exposed the caller's value, see {log}")
    if case == "inline-initialized-values":
        inner = fixture["anchors"][0]
        if any("item" not in variables or ("fresh" in variables) != (frame[1] == inner)
               for frame, variables in stops):
            raise RuntimeError(f"An initialized inline local was missing or escaped its callback, see {log}")
    if case == "inline-assignment-visibility":
        before = fixture["anchors"][0]
        if any(("item" in variables) == (frame[1] == before) for frame, variables in stops):
            raise RuntimeError(f"An unwritten inline local exposed a stale caller value, see {log}")
    if case == "destination-collection-results":
        callback_lines = set(fixture["anchors"][:-1])
        if any(("item" in locals_) != (frame[1] in callback_lines) for frame, locals_ in stops):
            raise RuntimeError(f"Wrong lifetime for destination callback argument, see {log}")
    if case == "collection-partition-results":
        callback_lines = set(fixture["anchors"][:-1])
        if any(("item" in locals_) != (frame[1] in callback_lines) for frame, locals_ in stops):
            raise RuntimeError(f"Wrong lifetime for nullable partition argument, see {log}")
    if case == "collection-zip-results":
        callback_lines = set(fixture["anchors"][:-1])
        if any(any((name in locals_) != (frame[1] in callback_lines) for name in ("left", "right"))
               for frame, locals_ in stops):
            raise RuntimeError(f"Wrong lifetime for zip callback arguments, see {log}")
    if case == "iterable-map-translation":
        # Godot Dictionary may enumerate in either order. Both distinct entries must
        # stop on the author line before the sole post-map stop.
        actual = sorted(actual[:-1], key=json.dumps) + actual[-1:]
        expected = sorted(expected[:-1], key=json.dumps) + expected[-1:]
    if actual != expected:
        raise RuntimeError(f"Expected remote stops {expected}, got {actual}, see {log}")
    ordered = [frame[1] for frame, _ in expected]
    print(f"AUTHORED_CONDITIONS_REMOTE_CONTRACT game_exit=0 receiver_exit=0 stops={ordered} log={log} case={case}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--engine", type=Path)
    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("--case", choices=CASES, default="authored-conditions")
    args = parser.parse_args()
    root = args.workspace.resolve()
    engine = (args.engine or root / "tools/Godot.app/Contents/MacOS/Godot").resolve(strict=True)
    log = args.log.resolve()
    log.parent.mkdir(parents=True, exist_ok=True)
    verify(root, engine, log, args.case)
    if args.case == "iterable-map-expression":
        verify(root, engine, log.with_name(log.stem + "-translation" + log.suffix), "iterable-map-translation")


if __name__ == "__main__":
    main()
