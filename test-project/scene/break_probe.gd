extends Node

# P5-25 — run by `dev.py verify-debugger-break` under `-d --breakpoints res://scripts/break_store.kt:<line>`: one
# engine→Kotlin call whose body calls back into GDScript, which calls a second Kotlin method. The debugger session
# (driven over stdin) decides where this stops; the scene only checks that the calls completed with their results.

var failures := 0

func _ready() -> void:
	var store = load("res://scripts/break_store.kt").new()
	store.set("label", "under-debugger")
	var hook := func(value): return store.call("kotlin_inner", value)
	var answer: String = store.call("kotlin_outer", "probe", 3, hook)
	print("BREAK_ANSWER ", answer, " state=", store.call("kotlin_state"))
	if answer != "outer:probe:3:true":
		failures += 1
		print("BREAK_FAIL the calls answered %s" % answer)
	# P5-119 — a body with a destructuring declaration, a loop variable and a lambda parameter, for the locals view.
	var tally = store.call("kotlin_tally", 3)
	print("BREAK_TALLY ", tally)
	if tally != 15:
		failures += 1
		print("BREAK_FAIL kotlin_tally answered %s" % str(tally))
	# P5-140 — locals declared without an initializer, listed once definitely assigned.
	var deferred = store.call("kotlin_deferred", 4)
	print("BREAK_DEFERRED ", deferred)
	if deferred != 41:
		failures += 1
		print("BREAK_FAIL kotlin_deferred answered %s" % str(deferred))
	# P5-147 — a brace-less body spanning two lines.
	var wrapped = store.call("kotlin_wrapped", 4)
	print("BREAK_WRAPPED ", wrapped)
	if wrapped != 12:
		failures += 1
		print("BREAK_FAIL kotlin_wrapped answered %s" % str(wrapped))
	# P5-148 — locals assigned in every branch of an if/else chain.
	var branch_assigned = store.call("kotlin_branch_assigned", 7)
	print("BREAK_BRANCH_ASSIGNED ", branch_assigned)
	if branch_assigned != 1007:
		failures += 1
		print("BREAK_FAIL kotlin_branch_assigned answered %s" % str(branch_assigned))
	# P5-152 — locals assigned in every branch of a `when` with `else`.
	var when_assigned = store.call("kotlin_when_assigned", 7)
	print("BREAK_WHEN_ASSIGNED ", when_assigned)
	if when_assigned != 101:
		failures += 1
		print("BREAK_FAIL kotlin_when_assigned answered %s" % str(when_assigned))
	# P5-161 — loops as brace-less bodies.
	var compound = store.call("kotlin_compound", 4)
	print("BREAK_COMPOUND ", compound)
	if compound != 160:
		failures += 1
		print("BREAK_FAIL kotlin_compound answered %s" % str(compound))
	var structured = [store.call("kotlin_structured_body", 4), store.call("kotlin_structured_body", 2), store.call("kotlin_structured_body", -1)]
	print("BREAK_STRUCTURED ", structured)
	if structured != [1050, 1157, 999]:
		failures += 1
		print("BREAK_FAIL kotlin_structured_body answered %s" % str(structured))
	var conditions = [store.call("kotlin_condition_sites", 4, "abcd"),
		store.call("kotlin_condition_sites", 5, null), store.call("kotlin_condition_sites", -1, "abcd")]
	print("BREAK_CONDITIONS ", conditions)
	if conditions != [115, 120, 999]:
		failures += 1
		print("BREAK_FAIL kotlin_condition_sites answered %s" % str(conditions))
	var continuations = [store.call("kotlin_continuation_sites", "abc"), store.call("kotlin_continuation_sites", null)]
	print("BREAK_CONTINUATIONS ", continuations)
	if continuations != ["5:72:14:BC:psfr", "5:72:14:fallback:psfre"]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_sites answered %s" % str(continuations))
	var inline_continuations := []
	for mode in 3:
		inline_continuations.append(store.call("kotlin_inline_continuation", mode))
	print("BREAK_INLINE_CONTINUATIONS ", inline_continuations)
	if inline_continuations != ["0:false:true:5:a", "early:in", "4:true:true:5:ilboa"]:
		failures += 1
		print("BREAK_FAIL kotlin_inline_continuation answered %s" % str(inline_continuations))
	var callable_continuations := []
	for mode in 2:
		callable_continuations.append(store.call("kotlin_callable_continuations", mode))
	print("BREAK_CALLABLE_CONTINUATIONS ", callable_continuations)
	if callable_continuations != ["length:5:4:6:false:true:brsr", "length:5:4:6:true:true:brslsr"]:
		failures += 1
		print("BREAK_FAIL kotlin_callable_continuations answered %s" % str(callable_continuations))
	var type_continuations := [store.call("kotlin_type_continuations", false), store.call("kotlin_type_continuations", true)]
	print("BREAK_TYPE_CONTINUATIONS ", type_continuations)
	if type_continuations != ["null:false:true:-1:cin", "abc:true:false:3:cins"]:
		failures += 1
		print("BREAK_FAIL kotlin_type_continuations answered %s" % str(type_continuations))
	var synthetic_continuations = [store.call("kotlin_synthetic_continuations", false), store.call("kotlin_synthetic_continuations", true)]
	print("BREAK_SYNTHETIC_CONTINUATIONS ", synthetic_continuations)
	if synthetic_continuations != ["skipped", "interpolated:2/3:plri"]:
		failures += 1
		print("BREAK_FAIL kotlin_synthetic_continuations answered %s" % str(synthetic_continuations))
	var indexed_continuations = [store.call("kotlin_indexed_continuations", false), store.call("kotlin_indexed_continuations", true)]
	print("BREAK_INDEXED_CONTINUATIONS ", indexed_continuations)
	if indexed_continuations != ["4:", "6:xv"]:
		failures += 1
		print("BREAK_FAIL kotlin_indexed_continuations answered %s" % str(indexed_continuations))
	var indexed_updates = [store.call("kotlin_indexed_updates", false), store.call("kotlin_indexed_updates", true)]
	print("BREAK_INDEXED_UPDATES ", indexed_updates)
	if indexed_updates != ["20:-1:-1:-1:-1:", "2:3:3:1:1:abcdefghijkl"]:
		failures += 1
		print("BREAK_FAIL kotlin_indexed_updates answered %s" % str(indexed_updates))
	var split_elvis = [store.call("kotlin_split_elvis", false), store.call("kotlin_split_elvis", true)]
	print("BREAK_SPLIT_ELVIS ", split_elvis)
	if split_elvis != ["present:s", "replacement:sf"]:
		failures += 1
		print("BREAK_FAIL kotlin_split_elvis answered %s" % str(split_elvis))
	var split_operators = [store.call("kotlin_split_operators", false), store.call("kotlin_split_operators", true)]
	print("BREAK_SPLIT_OPERATORS ", split_operators)
	if split_operators != ["false:true:null:8:acr", "true:true:EXT:3:abcdr"]:
		failures += 1
		print("BREAK_FAIL kotlin_split_operators answered %s" % str(split_operators))
	var operator_trivia = [store.call("kotlin_operator_trivia", false), store.call("kotlin_operator_trivia", true)]
	print("BREAK_OPERATOR_TRIVIA ", operator_trivia)
	if operator_trivia != ["replacement:11:rfr", "ext:3:rr"]:
		failures += 1
		print("BREAK_FAIL kotlin_operator_trivia answered %s" % str(operator_trivia))
	var trailing_operators = [store.call("kotlin_trailing_operators", false), store.call("kotlin_trailing_operators", true)]
	print("BREAK_TRAILING_OPERATORS ", trailing_operators)
	if trailing_operators != ["replacement:11:rfr", "ext:3:rr"]:
		failures += 1
		print("BREAK_FAIL kotlin_trailing_operators answered %s" % str(trailing_operators))
	var membership_answers = [store.call("kotlin_membership_continuations", false),
		store.call("kotlin_membership_continuations", true)]
	print("BREAK_MEMBERSHIP_CONTINUATIONS ", membership_answers)
	if membership_answers != ["false:true:11:yxzsdc", "true:false:11:bacsdc"]:
		failures += 1
		print("BREAK_FAIL kotlin_membership_continuations answered %s" % str(membership_answers))
	var custom_range = [store.call("kotlin_custom_range_continuations", false),
		store.call("kotlin_custom_range_continuations", true), store.call("kotlin_explicit_range_call")]
	print("BREAK_CUSTOM_RANGE_CONTINUATIONS ", custom_range)
	if custom_range != ["disabled:", "true:false:lricLReC", "true:xyic"]:
		failures += 1
		print("BREAK_FAIL custom range continuations answered %s" % str(custom_range))

	var property_updates = [store.call("kotlin_custom_property_updates", false),
		store.call("kotlin_custom_property_updates", true)]
	print("BREAK_CUSTOM_PROPERTY_UPDATES ", property_updates)
	if property_updates != ["11:11:10:abgisgcgds", "15:15:14:agrpsbgisgcgds"]:
		failures += 1
		print("BREAK_FAIL kotlin_custom_property_updates answered %s" % str(property_updates))

	var custom_indexed_updates = [store.call("kotlin_custom_indexed_updates", false),
		store.call("kotlin_custom_indexed_updates", true)]
	print("BREAK_CUSTOM_INDEXED_UPDATES ", custom_indexed_updates)
	if custom_indexed_updates != ["10:10:10:bmngdscvwgisg", "14:14:14:axygrpsbmngdscvwgisg"]:
		failures += 1
		print("BREAK_FAIL kotlin_custom_indexed_updates answered %s" % str(custom_indexed_updates))

	var unbraced_negations = [store.call("kotlin_unbraced_negation", false, false),
		store.call("kotlin_unbraced_negation", true, false), store.call("kotlin_unbraced_negation", true, true)]
	print("BREAK_UNBRACED_NEGATION ", unbraced_negations)
	if unbraced_negations != ["true:oc!wd!wt!q", "false:oib!wd!wt!q", "true:oia!wd!wt!q"]:
		failures += 1
		print("BREAK_FAIL kotlin_unbraced_negation answered %s" % str(unbraced_negations))
	var multiline_boolean_calls = [store.call("kotlin_multiline_boolean_calls", true, true),
		store.call("kotlin_multiline_boolean_calls", false, true),
		store.call("kotlin_multiline_boolean_calls", false, false)]
	print("BREAK_MULTILINE_BOOLEAN_CALLS ", multiline_boolean_calls)
	if multiline_boolean_calls != ["1:2:ia", "0:4:iab", "0:8:iab"]:
		failures += 1
		print("BREAK_FAIL kotlin_multiline_boolean_calls answered %s" % str(multiline_boolean_calls))

	var unbraced_operators = [store.call("kotlin_unbraced_operators", false), store.call("kotlin_unbraced_operators", true)]
	print("BREAK_UNBRACED_OPERATORS ", unbraced_operators)
	if unbraced_operators != ["3:5:bd", "-2:4:ac"]:
		failures += 1
		print("BREAK_FAIL kotlin_unbraced_operators answered %s" % str(unbraced_operators))
	var unbraced_loops = [store.call("kotlin_unbraced_loops", 0), store.call("kotlin_unbraced_loops", 2)]
	print("BREAK_UNBRACED_LOOPS ", unbraced_loops)
	if unbraced_loops != ["1:1:wbd", "3:2:wawawbdbdcc"]:
		failures += 1
		print("BREAK_FAIL kotlin_unbraced_loops answered %s" % str(unbraced_loops))
	var loop_header_and_destructuring = [store.call("kotlin_loop_header_and_destructuring", 0), store.call("kotlin_loop_header_and_destructuring", 2)]
	print("BREAK_LOOP_HEADER_AND_DESTRUCTURING ", loop_header_and_destructuring)
	if loop_header_and_destructuring != ["1:1:xby", "3:2:xaxaxbybylrzlrz"]:
		failures += 1
		print("BREAK_FAIL kotlin_loop_header_and_destructuring answered %s" % str(loop_header_and_destructuring))

	var for_sources = [store.call("kotlin_for_sources", 0), store.call("kotlin_for_sources", 2)]
	print("BREAK_FOR_SOURCES ", for_sources)
	if for_sources != ["0:rvih", "6:rvihnhnh"]:
		failures += 1
		print("BREAK_FAIL kotlin_for_sources answered %s" % str(for_sources))

	var throw_sources = [store.call("kotlin_throw_sources", 0), store.call("kotlin_throw_sources", 1), store.call("kotlin_throw_sources", 2)]
	print("BREAK_THROW_SOURCES ", throw_sources)
	if throw_sources != ["snf", "sacf", "sbcf"]:
		failures += 1
		print("BREAK_FAIL kotlin_throw_sources answered %s" % str(throw_sources))

	var return_sources: Array[String] = []
	for mode in range(3):
		var pair: Vector2i = store.call("kotlin_return_sources", mode)
		return_sources.append("%d:%d:%s" % [pair.x, pair.y, store.get("continuationTrace")])
	print("BREAK_RETURN_SOURCES ", return_sources)
	if return_sources != ["0:0:snlf", "1:2:sabf", "3:4:scdlf"]:
		failures += 1
		print("BREAK_FAIL kotlin_return_sources answered %s" % str(return_sources))

	var live_locals = store.call("kotlin_continuation_live_locals", 3)
	print("BREAK_CONTINUATION_LIVE_LOCALS ", live_locals)
	if live_locals != 24:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_live_locals answered %s" % str(live_locals))

	var scoped_locals = store.call("kotlin_continuation_scoped_locals", 3)
	print("BREAK_CONTINUATION_SCOPED_LOCALS ", scoped_locals)
	if scoped_locals != 73:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_scoped_locals answered %s" % str(scoped_locals))

	var delayed_locals: Array = []
	for n in [3, 0, -3]:
		delayed_locals.append(store.call("kotlin_continuation_delayed_locals", n))
	print("BREAK_CONTINUATION_DELAYED_LOCALS ", delayed_locals)
	if delayed_locals != [48, 50, -10]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_delayed_locals answered %s" % str(delayed_locals))

	var captured_locals = store.call("kotlin_continuation_captured_locals", 3)
	print("BREAK_CONTINUATION_CAPTURED_LOCALS ", captured_locals)
	if captured_locals != 41:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_captured_locals answered %s" % str(captured_locals))

	var scope_function_locals = store.call("kotlin_continuation_scope_function_locals", 3)
	print("BREAK_CONTINUATION_SCOPE_FUNCTION_LOCALS ", scope_function_locals)
	if scope_function_locals != 396:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_scope_function_locals answered %s" % str(scope_function_locals))

	var custom_inline_locals = store.call("kotlin_continuation_custom_inline_locals", 3)
	print("BREAK_CONTINUATION_CUSTOM_INLINE_LOCALS ", custom_inline_locals)
	if custom_inline_locals != 79:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_custom_inline_locals answered %s" % str(custom_inline_locals))

	var cross_file_locals = store.call("kotlin_continuation_cross_file_locals", 3)
	print("BREAK_CONTINUATION_CROSS_FILE_LOCALS ", cross_file_locals)
	if cross_file_locals != 98:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_cross_file_locals answered %s" % str(cross_file_locals))

	var branch_inline_locals = [store.call("kotlin_continuation_branch_inline_locals", 3),
		store.call("kotlin_continuation_branch_inline_locals", -3)]
	print("BREAK_CONTINUATION_BRANCH_INLINE_LOCALS ", branch_inline_locals)
	if branch_inline_locals != [34, 32]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_branch_inline_locals answered %s" % str(branch_inline_locals))

	var nested_branch_inline_locals = [store.call("kotlin_continuation_nested_branch_inline_locals", 3),
		store.call("kotlin_continuation_nested_branch_inline_locals", 0),
		store.call("kotlin_continuation_nested_branch_inline_locals", -3)]
	print("BREAK_CONTINUATION_NESTED_BRANCH_INLINE_LOCALS ", nested_branch_inline_locals)
	if nested_branch_inline_locals != [34, 35, 40]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_nested_branch_inline_locals answered %s" % str(nested_branch_inline_locals))

	var computed_guard_locals = [store.call("kotlin_continuation_computed_guard_locals", 1),
		store.call("kotlin_continuation_computed_guard_locals", 0),
		store.call("kotlin_continuation_computed_guard_locals", -1),
		store.call("kotlin_continuation_computed_guard_locals", -2)]
	print("BREAK_CONTINUATION_COMPUTED_GUARD_LOCALS ", computed_guard_locals)
	if computed_guard_locals != [36, 31, 30, 33]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_computed_guard_locals answered %s" % str(computed_guard_locals))

	var subject_guard_locals = [store.call("kotlin_continuation_subject_guard_locals", 1),
		store.call("kotlin_continuation_subject_guard_locals", 2),
		store.call("kotlin_continuation_subject_guard_locals", -2)]
	print("BREAK_CONTINUATION_SUBJECT_GUARD_LOCALS ", subject_guard_locals)
	if subject_guard_locals != [32, 37, 41]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_subject_guard_locals answered %s" % str(subject_guard_locals))

	var grouped_subject_locals = [store.call("kotlin_continuation_grouped_subject_locals", 0),
		store.call("kotlin_continuation_grouped_subject_locals", 1),
		store.call("kotlin_continuation_grouped_subject_locals", 3)]
	print("BREAK_CONTINUATION_GROUPED_SUBJECT_LOCALS ", grouped_subject_locals)
	if grouped_subject_locals != [79, 76, 82]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_grouped_subject_locals answered %s" % str(grouped_subject_locals))

	var range_subject_locals = [store.call("kotlin_continuation_range_subject_locals", 1),
		store.call("kotlin_continuation_range_subject_locals", 3),
		store.call("kotlin_continuation_range_subject_locals", 4),
		store.call("kotlin_continuation_range_subject_locals", 5),
		store.call("kotlin_continuation_range_subject_locals", 8)]
	print("BREAK_CONTINUATION_RANGE_SUBJECT_LOCALS ", range_subject_locals)
	if range_subject_locals != [32, 34, 39, 48, 51]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_range_subject_locals answered %s" % str(range_subject_locals))

	var builtin_range_locals = [store.call("kotlin_continuation_builtin_range_locals", 0),
		store.call("kotlin_continuation_builtin_range_locals", 1),
		store.call("kotlin_continuation_builtin_range_locals", 3),
		store.call("kotlin_continuation_builtin_range_locals", 4)]
	print("BREAK_CONTINUATION_BUILTIN_RANGE_LOCALS ", builtin_range_locals)
	if builtin_range_locals != [136, 145, 151, 144]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_builtin_range_locals answered %s" % str(builtin_range_locals))

	var parameter_range_locals = [store.call("kotlin_continuation_parameter_range_locals", 1),
		store.call("kotlin_continuation_parameter_range_locals", 3),
		store.call("kotlin_continuation_parameter_range_locals", 4),
		store.call("kotlin_continuation_parameter_range_locals", 5),
		store.call("kotlin_continuation_parameter_range_locals", 8)]
	print("BREAK_CONTINUATION_PARAMETER_RANGE_LOCALS ", parameter_range_locals)
	if parameter_range_locals != [155, 157, 170, 171, 166]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_parameter_range_locals answered %s" % str(parameter_range_locals))

	var type_subject_locals = [store.call("kotlin_continuation_type_subject_locals", 1),
		store.call("kotlin_continuation_type_subject_locals", 2),
		store.call("kotlin_continuation_type_subject_locals", 3),
		store.call("kotlin_continuation_type_subject_locals", 4)]
	print("BREAK_CONTINUATION_TYPE_SUBJECT_LOCALS ", type_subject_locals)
	if type_subject_locals != [32, 45, 38, 47]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_type_subject_locals answered %s" % str(type_subject_locals))

	var computed_range_locals = [store.call("kotlin_continuation_computed_range_locals", 1),
		store.call("kotlin_continuation_computed_range_locals", 3),
		store.call("kotlin_continuation_computed_range_locals", 4),
		store.call("kotlin_continuation_computed_range_locals", 5),
		store.call("kotlin_continuation_computed_range_locals", 8),
		store.call("kotlin_continuation_computed_range_locals", 9)]
	print("BREAK_CONTINUATION_COMPUTED_RANGE_LOCALS ", computed_range_locals)
	if computed_range_locals != [32, 34, 39, 48, 51, 44]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_computed_range_locals answered %s" % str(computed_range_locals))

	var reified_subject_locals = [store.call("kotlin_continuation_reified_subject_locals", 1),
		store.call("kotlin_continuation_reified_subject_locals", 2),
		store.call("kotlin_continuation_reified_subject_locals", 3),
		store.call("kotlin_continuation_reified_subject_locals", 4)]
	print("BREAK_CONTINUATION_REIFIED_SUBJECT_LOCALS ", reified_subject_locals)
	if reified_subject_locals != [32, 45, 38, 35]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_reified_subject_locals answered %s" % str(reified_subject_locals))

	var product_range_locals = [store.call("kotlin_continuation_product_range_locals", -3),
		store.call("kotlin_continuation_product_range_locals", -2),
		store.call("kotlin_continuation_product_range_locals", 0),
		store.call("kotlin_continuation_product_range_locals", 1),
		store.call("kotlin_continuation_product_range_locals", 2)]
	print("BREAK_CONTINUATION_PRODUCT_RANGE_LOCALS ", product_range_locals)
	if product_range_locals != [80, 73, 75, 80, 85]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_product_range_locals answered %s" % str(product_range_locals))

	var division_range_locals = [store.call("kotlin_continuation_division_range_locals", -3),
		store.call("kotlin_continuation_division_range_locals", -2),
		store.call("kotlin_continuation_division_range_locals", -1)]
	print("BREAK_CONTINUATION_DIVISION_RANGE_LOCALS ", division_range_locals)
	if division_range_locals != [129, 134, 139]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_division_range_locals answered %s" % str(division_range_locals))

	var bitwise_range_locals = [store.call("kotlin_continuation_bitwise_range_locals", -3),
		store.call("kotlin_continuation_bitwise_range_locals", -2),
		store.call("kotlin_continuation_bitwise_range_locals", 2),
		store.call("kotlin_continuation_bitwise_range_locals", 4),
		store.call("kotlin_continuation_bitwise_range_locals", 5),
		store.call("kotlin_continuation_bitwise_range_locals", 6)]
	print("BREAK_CONTINUATION_BITWISE_RANGE_LOCALS ", bitwise_range_locals)
	if bitwise_range_locals != [80, 77, 77, 79, 84, 89]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_bitwise_range_locals answered %s" % str(bitwise_range_locals))

	var shift_range_locals = [store.call("kotlin_continuation_shift_range_locals", -5),
		store.call("kotlin_continuation_shift_range_locals", -4),
		store.call("kotlin_continuation_shift_range_locals", -2),
		store.call("kotlin_continuation_shift_range_locals", 0),
		store.call("kotlin_continuation_shift_range_locals", 1),
		store.call("kotlin_continuation_shift_range_locals", 4),
		store.call("kotlin_continuation_shift_range_locals", 5)]
	print("BREAK_CONTINUATION_SHIFT_RANGE_LOCALS ", shift_range_locals)
	if shift_range_locals != [136, 133, 131, 133, 138, 141, 146]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_shift_range_locals answered %s" % str(shift_range_locals))

	var conversion_range_locals = [store.call("kotlin_continuation_conversion_range_locals", -6),
		store.call("kotlin_continuation_conversion_range_locals", -5),
		store.call("kotlin_continuation_conversion_range_locals", -3),
		store.call("kotlin_continuation_conversion_range_locals", 1),
		store.call("kotlin_continuation_conversion_range_locals", 2),
		store.call("kotlin_continuation_conversion_range_locals", 4),
		store.call("kotlin_continuation_conversion_range_locals", 5)]
	print("BREAK_CONTINUATION_CONVERSION_RANGE_LOCALS ", conversion_range_locals)
	if conversion_range_locals != [135, 132, 130, 134, 139, 141, 146]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_conversion_range_locals answered %s" % str(conversion_range_locals))

	var relation_guard_locals = [store.call("kotlin_continuation_relation_guard_locals", -5),
		store.call("kotlin_continuation_relation_guard_locals", -4),
		store.call("kotlin_continuation_relation_guard_locals", -2),
		store.call("kotlin_continuation_relation_guard_locals", 1),
		store.call("kotlin_continuation_relation_guard_locals", 2),
		store.call("kotlin_continuation_relation_guard_locals", 4),
		store.call("kotlin_continuation_relation_guard_locals", 5)]
	print("BREAK_CONTINUATION_RELATION_GUARD_LOCALS ", relation_guard_locals)
	if relation_guard_locals != [136, 133, 131, 134, 139, 141, 157]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_relation_guard_locals answered %s" % str(relation_guard_locals))

	var equality_guard_locals = [store.call("kotlin_continuation_equality_guard_locals", -5),
		store.call("kotlin_continuation_equality_guard_locals", -4),
		store.call("kotlin_continuation_equality_guard_locals", -2),
		store.call("kotlin_continuation_equality_guard_locals", 1),
		store.call("kotlin_continuation_equality_guard_locals", 2),
		store.call("kotlin_continuation_equality_guard_locals", 4),
		store.call("kotlin_continuation_equality_guard_locals", 5)]
	print("BREAK_CONTINUATION_EQUALITY_GUARD_LOCALS ", equality_guard_locals)
	if equality_guard_locals != [136, 133, 131, 138, 135, 145, 153]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_equality_guard_locals answered %s" % str(equality_guard_locals))

	var boolean_char_guard_locals = [store.call("kotlin_continuation_boolean_char_guard_locals", -2),
		store.call("kotlin_continuation_boolean_char_guard_locals", -1),
		store.call("kotlin_continuation_boolean_char_guard_locals", 0),
		store.call("kotlin_continuation_boolean_char_guard_locals", 1),
		store.call("kotlin_continuation_boolean_char_guard_locals", 2),
		store.call("kotlin_continuation_boolean_char_guard_locals", 3),
		store.call("kotlin_continuation_boolean_char_guard_locals", 4)]
	print("BREAK_CONTINUATION_BOOLEAN_CHAR_GUARD_LOCALS ", boolean_char_guard_locals)
	if boolean_char_guard_locals != [135, 136, 137, 138, 143, 144, 152]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_boolean_char_guard_locals answered %s" % str(boolean_char_guard_locals))

	var primitive_null_guard_locals: Array = []
	for n in range(7):
		primitive_null_guard_locals.append(store.call("kotlin_continuation_primitive_null_guard_locals", n))
	print("BREAK_CONTINUATION_PRIMITIVE_NULL_GUARD_LOCALS ", primitive_null_guard_locals)
	if primitive_null_guard_locals != [137, 138, 139, 140, 141, 142, 154]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_primitive_null_guard_locals answered %s" % str(primitive_null_guard_locals))

	var computed_subject_locals: Array = []
	for n in range(-3, 4):
		computed_subject_locals.append(store.call("kotlin_continuation_computed_subject_locals", n))
	print("BREAK_CONTINUATION_COMPUTED_SUBJECT_LOCALS ", computed_subject_locals)
	if computed_subject_locals != [138, 131, 136, 137, 134, 139, 155]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_computed_subject_locals answered %s" % str(computed_subject_locals))

	var computed_label_locals: Array = []
	for n in range(-3, 4):
		computed_label_locals.append(store.call("kotlin_continuation_computed_label_locals", n))
	print("BREAK_CONTINUATION_COMPUTED_LABEL_LOCALS ", computed_label_locals)
	if computed_label_locals != [150, 147, 148, 141, 158, 151, 143]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_computed_label_locals answered %s" % str(computed_label_locals))

	var parameterized_reified_locals: Array = []
	for n in range(-3, 4):
		parameterized_reified_locals.append(store.call("kotlin_continuation_parameterized_reified_locals", n))
	print("BREAK_CONTINUATION_PARAMETERIZED_REIFIED_LOCALS ", parameterized_reified_locals)
	if parameterized_reified_locals != [182, 183, 176, 185, 178, 203, 199]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_parameterized_reified_locals answered %s" % str(parameterized_reified_locals))

	var mixed_integer_range_locals: Array = []
	for n in range(-3, 4):
		mixed_integer_range_locals.append(store.call("kotlin_continuation_mixed_integer_range_locals", n))
	print("BREAK_CONTINUATION_MIXED_INTEGER_RANGE_LOCALS ", mixed_integer_range_locals)
	if mixed_integer_range_locals != [134, 131, 132, 133, 134, 139, 151]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_mixed_integer_range_locals answered %s" % str(mixed_integer_range_locals))

	var mixed_quotient_range_locals: Array = []
	for n in range(-3, 4):
		mixed_quotient_range_locals.append(store.call("kotlin_continuation_mixed_quotient_range_locals", n))
	print("BREAK_CONTINUATION_MIXED_QUOTIENT_RANGE_LOCALS ", mixed_quotient_range_locals)
	if mixed_quotient_range_locals != [130, 131, 136, 137, 138, 143, 155]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_mixed_quotient_range_locals answered %s" % str(mixed_quotient_range_locals))

	var computed_char_range_locals: Array = []
	for n in range(7):
		computed_char_range_locals.append(store.call("kotlin_continuation_computed_char_range_locals", n))
	print("BREAK_CONTINUATION_COMPUTED_CHAR_RANGE_LOCALS ", computed_char_range_locals)
	if computed_char_range_locals != [149, 138, 139, 140, 145, 158, 158]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_computed_char_range_locals answered %s" % str(computed_char_range_locals))

	var computed_char_cases_locals: Array = []
	for n in range(7):
		computed_char_cases_locals.append(store.call("kotlin_continuation_computed_char_cases_locals", n))
	print("BREAK_CONTINUATION_COMPUTED_CHAR_CASES_LOCALS ", computed_char_cases_locals)
	if computed_char_cases_locals != [149, 154, 139, 160, 157, 158, 142]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_computed_char_cases_locals answered %s" % str(computed_char_cases_locals))

	var computed_boolean_cases_locals: Array = []
	for n in range(7):
		computed_boolean_cases_locals.append(store.call("kotlin_continuation_computed_boolean_cases_locals", n))
	print("BREAK_CONTINUATION_COMPUTED_BOOLEAN_CASES_LOCALS ", computed_boolean_cases_locals)
	if computed_boolean_cases_locals != [136, 142, 134, 156, 140, 142, 142]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_computed_boolean_cases_locals answered %s" % str(computed_boolean_cases_locals))

	var subjectless_type_guard_locals: Array = []
	for n in range(7):
		subjectless_type_guard_locals.append(store.call("kotlin_continuation_subjectless_type_guard_locals", n))
	print("BREAK_CONTINUATION_SUBJECTLESS_TYPE_GUARD_LOCALS ", subjectless_type_guard_locals)
	if subjectless_type_guard_locals != [133, 150, 143, 156, 141, 154, 150]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_subjectless_type_guard_locals answered %s" % str(subjectless_type_guard_locals))

	var star_type_locals: Array = []
	for n in range(6):
		star_type_locals.append(store.call("kotlin_continuation_star_type_locals", n))
	print("BREAK_CONTINUATION_STAR_TYPE_LOCALS ", star_type_locals)
	if star_type_locals != [145, 138, 155, 156, 157, 153]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_star_type_locals answered %s" % str(star_type_locals))

	var eager_boolean_guard_locals: Array = []
	for n in range(7):
		eager_boolean_guard_locals.append(store.call("kotlin_continuation_eager_boolean_guard_locals", n))
	print("BREAK_CONTINUATION_EAGER_BOOLEAN_GUARD_LOCALS ", eager_boolean_guard_locals)
	if eager_boolean_guard_locals != [148, 165, 162, 159, 148, 165, 166]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_eager_boolean_guard_locals answered %s" % str(eager_boolean_guard_locals))

	var char_relation_guard_locals: Array = []
	for n in range(7):
		char_relation_guard_locals.append(store.call("kotlin_continuation_char_relation_guard_locals", n))
	print("BREAK_CONTINUATION_CHAR_RELATION_GUARD_LOCALS ", char_relation_guard_locals)
	if char_relation_guard_locals != [137, 142, 139, 148, 153, 154, 154]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_char_relation_guard_locals answered %s" % str(char_relation_guard_locals))

	var char_conversion_locals: Array = []
	for n in range(7):
		char_conversion_locals.append(store.call("kotlin_continuation_char_conversion_locals", n))
	print("BREAK_CONTINUATION_CHAR_CONVERSION_LOCALS ", char_conversion_locals)
	if char_conversion_locals != [137, 138, 135, 148, 153, 158, 158]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_char_conversion_locals answered %s" % str(char_conversion_locals))

	var floating_guard_locals: Array = []
	for n in range(7):
		floating_guard_locals.append(store.call("kotlin_continuation_floating_guard_locals", n))
	print("BREAK_CONTINUATION_FLOATING_GUARD_LOCALS ", floating_guard_locals)
	if floating_guard_locals != [141, 138, 135, 136, 153, 154, 154]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_floating_guard_locals answered %s" % str(floating_guard_locals))

	var floating_subject_locals: Array = []
	for n in range(7):
		floating_subject_locals.append(store.call("kotlin_continuation_floating_subject_locals", n))
	print("BREAK_CONTINUATION_FLOATING_SUBJECT_LOCALS ", floating_subject_locals)
	if floating_subject_locals != [153, 150, 134, 135, 161, 142, 159]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_floating_subject_locals answered %s" % str(floating_subject_locals))

	var floating_arithmetic_locals: Array = []
	for n in range(7):
		floating_arithmetic_locals.append(store.call("kotlin_continuation_floating_arithmetic_locals", n))
	print("BREAK_CONTINUATION_FLOATING_ARITHMETIC_LOCALS ", floating_arithmetic_locals)
	if floating_arithmetic_locals != [137, 138, 139, 136, 157, 154, 158]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_floating_arithmetic_locals answered %s" % str(floating_arithmetic_locals))

	var floating_conversion_locals: Array = []
	for n in range(7):
		floating_conversion_locals.append(store.call("kotlin_continuation_floating_conversion_locals", n))
	print("BREAK_CONTINUATION_FLOATING_CONVERSION_LOCALS ", floating_conversion_locals)
	if floating_conversion_locals != [153, 150, 135, 136, 153, 158, 158]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_floating_conversion_locals answered %s" % str(floating_conversion_locals))

	var floating_integer_locals: Array = []
	for n in range(7):
		floating_integer_locals.append(store.call("kotlin_continuation_floating_integer_locals", n))
	print("BREAK_CONTINUATION_FLOATING_INTEGER_LOCALS ", floating_integer_locals)
	if floating_integer_locals != [145, 150, 159, 148, 161, 150, 162]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_floating_integer_locals answered %s" % str(floating_integer_locals))

	var integer_floating_locals: Array = []
	for n in range(7):
		integer_floating_locals.append(store.call("kotlin_continuation_integer_floating_locals", n))
	print("BREAK_CONTINUATION_INTEGER_FLOATING_LOCALS ", integer_floating_locals)
	if integer_floating_locals != [153, 150, 151, 148, 157, 150, 158]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_integer_floating_locals answered %s" % str(integer_floating_locals))

	var narrow_integer_locals: Array = []
	for n in range(7):
		narrow_integer_locals.append(store.call("kotlin_continuation_narrow_integer_locals", n))
	print("BREAK_CONTINUATION_NARROW_INTEGER_LOCALS ", narrow_integer_locals)
	if narrow_integer_locals != [141, 154, 155, 156, 157, 154, 154]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_narrow_integer_locals answered %s" % str(narrow_integer_locals))

	var small_floating_locals: Array = []
	for n in range(7):
		small_floating_locals.append(store.call("kotlin_continuation_small_floating_locals", n))
	print("BREAK_CONTINUATION_SMALL_FLOATING_LOCALS ", small_floating_locals)
	if small_floating_locals != [133, 154, 139, 156, 141, 150, 150]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_small_floating_locals answered %s" % str(small_floating_locals))

	var masked_divisor_locals: Array = []
	for n in range(7):
		masked_divisor_locals.append(store.call("kotlin_continuation_masked_divisor_locals", n))
	print("BREAK_CONTINUATION_MASKED_DIVISOR_LOCALS ", masked_divisor_locals)
	if masked_divisor_locals != [207, 220, 237, 238, 223, 244, 240]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_masked_divisor_locals answered %s" % str(masked_divisor_locals))

	var guarded_divisor_locals: Array = []
	for n in range(5):
		guarded_divisor_locals.append(store.call("kotlin_continuation_guarded_divisor_locals", n))
	print("BREAK_CONTINUATION_GUARDED_DIVISOR_LOCALS ", guarded_divisor_locals)
	if guarded_divisor_locals != [210, 224, 232, 233, 230]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_guarded_divisor_locals answered %s" % str(guarded_divisor_locals))

	var compound_divisor_locals: Array = []
	for n in range(6):
		compound_divisor_locals.append(store.call("kotlin_continuation_compound_divisor_locals", n))
	print("BREAK_CONTINUATION_COMPOUND_DIVISOR_LOCALS ", compound_divisor_locals)
	if compound_divisor_locals != [211, 228, 229, 234, 230, 240]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_compound_divisor_locals answered %s" % str(compound_divisor_locals))

	var shift_divisor_locals: Array = []
	for n in range(7):
		shift_divisor_locals.append(store.call("kotlin_continuation_shift_divisor_locals", n))
	print("BREAK_CONTINUATION_SHIFT_DIVISOR_LOCALS ", shift_divisor_locals)
	if shift_divisor_locals != [231, 236, 209, 210, 227, 244, 228]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_shift_divisor_locals answered %s" % str(shift_divisor_locals))

	var and_divisor_locals: Array = []
	for n in range(7):
		and_divisor_locals.append(store.call("kotlin_continuation_and_divisor_locals", n))
	print("BREAK_CONTINUATION_AND_DIVISOR_LOCALS ", and_divisor_locals)
	if and_divisor_locals != [223, 236, 229, 230, 231, 240, 236]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_and_divisor_locals answered %s" % str(and_divisor_locals))

	var conditional_value_locals: Array = []
	for n in range(7):
		conditional_value_locals.append(store.call("kotlin_continuation_conditional_value_locals", n))
	print("BREAK_CONTINUATION_CONDITIONAL_VALUE_LOCALS ", conditional_value_locals)
	if conditional_value_locals != [240, 240, 210, 238, 240, 240, 245]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_conditional_value_locals answered %s" % str(conditional_value_locals))

	var short_circuit_value_locals: Array = []
	for n in range(7):
		short_circuit_value_locals.append(store.call("kotlin_continuation_short_circuit_value_locals", n))
	print("BREAK_CONTINUATION_SHORT_CIRCUIT_VALUE_LOCALS ", short_circuit_value_locals)
	if short_circuit_value_locals != [240, 239, 210, 238, 236, 239, 242]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_short_circuit_value_locals answered %s" % str(short_circuit_value_locals))

	var subjectless_value_locals: Array = []
	for n in range(7):
		subjectless_value_locals.append(store.call("kotlin_continuation_subjectless_value_locals", n))
	print("BREAK_CONTINUATION_SUBJECTLESS_VALUE_LOCALS ", subjectless_value_locals)
	if subjectless_value_locals != [238, 240, 208, 235, 238, 225, 244]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_subjectless_value_locals answered %s" % str(subjectless_value_locals))

	var comparison_value_locals: Array = []
	for n in range(7):
		comparison_value_locals.append(store.call("kotlin_continuation_comparison_value_locals", n))
	print("BREAK_CONTINUATION_COMPARISON_VALUE_LOCALS ", comparison_value_locals)
	if comparison_value_locals != [239, 240, 229, 239, 224, 229, 241]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_comparison_value_locals answered %s" % str(comparison_value_locals))

	var boolean_value_locals: Array = []
	for n in range(7):
		boolean_value_locals.append(store.call("kotlin_continuation_boolean_value_locals", n))
	print("BREAK_CONTINUATION_BOOLEAN_VALUE_LOCALS ", boolean_value_locals)
	if boolean_value_locals != ["149:LR", "149:R", "133:LR", "141:R", "133:LR", "149:R", "149:LR"]:
		failures += 1
		print("BREAK_FAIL kotlin_continuation_boolean_value_locals answered %s" % str(boolean_value_locals))

	# P5-127 — brace-less bodies and when-branch bodies: the same answers with or without the line hooks.
	var branches = [store.call("kotlin_branches", 5), store.call("kotlin_branches", 1), store.call("kotlin_branches", -1)]
	print("BREAK_BRANCHES ", branches)
	if branches != ["big:4:33", "small:0:33", "negative"]:
		failures += 1
		print("BREAK_FAIL kotlin_branches answered %s" % str(branches))
	store.free()
	print("BREAK_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)
