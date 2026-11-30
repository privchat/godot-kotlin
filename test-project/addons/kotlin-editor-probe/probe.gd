@tool
extends EditorPlugin

var failures := 0

func _enter_tree() -> void:
	if OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "1":
		call_deferred("_verify")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kresourceuid":
		call_deferred("_verify_resource_uid")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "koutlinearrayrows":
		_verify_outline_rows_editor.call_deferred()
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "knamed2dpaths":
		_verify_named_2d_paths_editor.call_deferred()
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "knamedmeshindices":
		_verify_named_mesh_indices_editor.call_deferred()
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "knamedtranslationrows":
		_verify_named_translation_rows_editor.call_deferred()
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "knamedanimationsamples":
		_verify_named_animation_samples_editor.call_deferred()
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "knamedastarroutes":
		_verify_named_astar_routes_editor.call_deferred()
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "knamedmeshtangents":
		_verify_named_mesh_tangents_editor.call_deferred()
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kpackedbyterows":
		_verify_packed_byte_rows_editor.call_deferred()
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "knullableulongrows":
		_verify_nullable_ulong_rows_inspector.call_deferred()
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kulongkeyrows":
		_verify_ulong_key_rows_inspector.call_deferred()
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kulongrows":
		_verify_ulong_rows_inspector.call_deferred()
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kint32arrayrows":
		_verify_int32_rows_inspector.call_deferred()
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kunsignedbooleanrows":
		_verify_unsigned_boolean_rows_inspector.call_deferred()
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kunsignedstringrows":
		_verify_unsigned_string_rows_inspector.call_deferred()
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kunsignedintegralrows":
		_verify_unsigned_integral_rows_inspector.call_deferred()
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kunsignednarrowrows":
		_verify_unsigned_narrow_rows_inspector.call_deferred()
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kunsignedenumrows":
		_verify_unsigned_enum_rows_inspector.call_deferred()
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kkeyedulongrows":
		_verify_keyed_ulong_rows_inspector.call_deferred()
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kdoublearrayrows":
		_verify_double_row_arrays_inspector.call_deferred()
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kfloat32rows":
		_verify_float32_rows_inspector.call_deferred()
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kdoublerows":
		_verify_double_row_maps_inspector.call_deferred()
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "knestedint64inspector":
		call_deferred("_verify_nested_int64_map_inspector")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kint32rowkeys":
		_verify_narrow_row_keys_inspector.call_deferred("int32")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kuint32rowkeys":
		_verify_narrow_row_keys_inspector.call_deferred("uint32")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kint8rowkeys":
		_verify_narrow_row_keys_inspector.call_deferred("int8")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kuint8rowkeys":
		_verify_narrow_row_keys_inspector.call_deferred("uint8")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kint16rowkeys":
		_verify_narrow_row_keys_inspector.call_deferred("int16")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kuint16rowkeys":
		_verify_narrow_row_keys_inspector.call_deferred("uint16")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "knarrow8rows":
		_verify_int8_row_map_inspector.call_deferred()
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "knarrow16rows":
		_verify_int16_row_map_inspector.call_deferred()
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kgeneratedboolrows":
		call_deferred("_verify_generated_boolean_rows_editor")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "tool":
		call_deferred("_verify_tool")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "workflow_a":
		call_deferred("_workflow_a")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "workflow_b":
		call_deferred("_workflow_b")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "loop":
		call_deferred("_loop_phase")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "newscript":
		call_deferred("_new_script")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "build":
		call_deferred("_build_loop")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "gui":
		call_deferred("_gui_phase")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "opener":
		call_deferred("_verify_opener")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kcompletion":
		call_deferred("_kotlin_completion")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "ksourceworkflow":
		call_deferred("_default_kotlin_source_workflow")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kconstructorreference":
		call_deferred("_constructor_reference_probe")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") in ["kbinaryaliaschain", "kbinaryparameterizedalias"]:
		call_deferred("_kotlin_binary_alias_chain")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kbinaryreferences":
		call_deferred("_kotlin_binary_references")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "knavigationpriority":
		call_deferred("_kotlin_navigation_priority")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kbinaryaliasrefusal":
		call_deferred("_kotlin_binary_alias_refusal")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kbareexpressioncompletion":
		call_deferred("_kotlin_bare_expression_completion")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kindexedconstructoraliases":
		call_deferred("_kotlin_indexed_constructor_aliases")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kindexednestedsingletons":
		call_deferred("_kotlin_indexed_nested_singletons")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kindexedbarepackages":
		call_deferred("_kotlin_indexed_bare_packages")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kqualifiedpackagecalls":
		call_deferred("_kotlin_qualified_package_calls")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kindexedhoverinvalidation":
		call_deferred("_kotlin_indexed_hover_invalidation")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kindexedcompletiondelivery":
		call_deferred("_kotlin_indexed_completion_delivery")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kindexedcompletionrefresh":
		call_deferred("_kotlin_indexed_completion_refresh")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kindexedcompletionscope":
		call_deferred("_kotlin_indexed_completion_scope")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "ktypeannotationlookup":
		call_deferred("_kotlin_type_annotation_lookup")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "ktypeparameterlookup":
		call_deferred("_kotlin_type_parameter_lookup")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kscopedbindinglookup":
		call_deferred("_kotlin_scoped_binding_lookup")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kbackingfieldlookup":
		call_deferred("_kotlin_backing_field_lookup")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kthisreceiverlookup":
		call_deferred("_kotlin_this_receiver_lookup")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kthislabellookup":
		call_deferred("_kotlin_this_label_lookup")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kextensionreceiverlookup":
		call_deferred("_kotlin_extension_receiver_lookup")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "ksuperreceiverlookup":
		call_deferred("_kotlin_super_receiver_lookup")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kreturnlabellookup":
		call_deferred("_kotlin_return_label_lookup")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "klooplabellookup":
		call_deferred("_kotlin_loop_label_lookup")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kannotationnamelookup":
		call_deferred("_kotlin_annotation_name_lookup")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kannotationcompletion":
		call_deferred("_kotlin_annotation_completion")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kconstructoraliasargumentlabels":
		call_deferred("_kotlin_constructor_alias_argument_labels")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kinheritedargumentlabels":
		call_deferred("_kotlin_inherited_argument_labels")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kdelegatedargumentlabels":
		call_deferred("_kotlin_delegated_argument_labels")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kannotationvararglabels":
		call_deferred("_kotlin_annotation_vararg_labels")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") in ["kquotedlabelmiddle", "kquotedlabelglyphs"]:
		call_deferred("_kotlin_quoted_label_middle")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kannotationargumentlabels":
		call_deferred("_kotlin_annotation_argument_labels")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "knamedargumentcompletion":
		await _kotlin_named_argument_completion()
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kannotationpackages":
		call_deferred("_kotlin_annotation_packages")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kimportlookup":
		call_deferred("_kotlin_import_lookup")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kattachedbarecompletion":
		call_deferred("_kotlin_attached_bare_completion")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") in ["kfunctionvaluelookup", "kanalysisfunctionvaluelookup"]:
		call_deferred("_kotlin_function_value_lookup")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") in ["kparameterlookup", "kanalysisnamedargumentlookup"]:
		call_deferred("_kotlin_parameter_lookup")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kcompilercompletion":
		if OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE_FOCUS") == "caretindexbudget":
			call_deferred("_p5295_caret_index_budget_focus")
		elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE_FOCUS") == "caretoverload":
			call_deferred("_p5295_overload_jump_focus")
		elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE_FOCUS") == "compiler_context":
			call_deferred("_kotlin_compiler_context")
		else:
			call_deferred("_kotlin_compiler_completion")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysisaritybounds":
		call_deferred("_analysis_arity_bounds")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kintersectioncompletion":
		call_deferred("_kotlin_intersection_completion")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kboundreceivercompletion":
		call_deferred("_kotlin_bound_receiver_completion")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kobjectextensioncompletion":
		call_deferred("_kotlin_object_extension_completion")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kmembervisibilitycompletion":
		call_deferred("_kotlin_member_visibility_completion")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kcontextmembercompletion":
		call_deferred("_kotlin_context_member_completion")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kcontextexactcompletion":
		call_deferred("_kotlin_context_exact_completion")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysislookup":
		call_deferred("_kotlin_analysis_lookup")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysisunboundmemberref":
		call_deferred("_kotlin_analysis_member_reference", "unbound")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysisboundmemberref":
		call_deferred("_kotlin_analysis_member_reference", "bound")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysisqualifiedmemberref":
		call_deferred("_kotlin_analysis_member_reference", "qualified")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysislexicalmember":
		call_deferred("_kotlin_analysis_lexical_member")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysisinnerconstructor":
		call_deferred("_kotlin_analysis_inner_constructor")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysisboundreceiverlookup":
		call_deferred("_kotlin_analysis_bound_receiver")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysisobjectextlookup":
		call_deferred("_kotlin_analysis_object_extension")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysiscallbackargument":
		call_deferred("_kotlin_analysis_callback_argument")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysisqualifiedargument":
		call_deferred("_kotlin_analysis_qualified_argument")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysismemberinvoke":
		call_deferred("_kotlin_analysis_member_invoke")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysisimplicitextensionproperty":
		call_deferred("_kotlin_analysis_implicit_extension_property")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysisimplicitextension":
		call_deferred("_kotlin_analysis_implicit_extension")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysissamebuffercall":
		call_deferred("_kotlin_analysis_same_buffer_call")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysissmartcastargument":
		call_deferred("_kotlin_analysis_smart_cast_argument")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysiscallreceiver":
		call_deferred("_kotlin_analysis_call_receiver")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysisbranchargument":
		call_deferred("_kotlin_analysis_branch_argument")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysiselvisargument":
		call_deferred("_kotlin_analysis_elvis_argument")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysisexplicitreadargument":
		call_deferred("_kotlin_analysis_explicit_read_argument")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysisstringtemplateargument":
		call_deferred("_kotlin_analysis_string_template_argument")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysisindexargument":
		call_deferred("_kotlin_analysis_index_argument")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysislocalreadargument":
		call_deferred("_kotlin_analysis_local_read_argument")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysisreadargument":
		call_deferred("_kotlin_analysis_read_argument")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysissafeargument":
		call_deferred("_kotlin_analysis_safe_argument")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysisconditionalcall":
		call_deferred("_kotlin_analysis_conditional_call")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysismemberlookup":
		call_deferred("_kotlin_analysis_member_lookup")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysisconstructorlookup":
		call_deferred("_kotlin_analysis_constructor_lookup")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysisextensionlookup":
		call_deferred("_kotlin_analysis_extension_lookup")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysiscontextlookup":
		call_deferred("_kotlin_analysis_context_lookup")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysiscontextcall":
		call_deferred("_kotlin_analysis_context_call")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysisexplicittypelookup":
		call_deferred("_kotlin_analysis_explicit_type_lookup")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysisextensionreference":
		call_deferred("_kotlin_analysis_extension_reference")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysiscallablereference":
		call_deferred("_kotlin_analysis_callable_reference")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysisextensionpropertylookup":
		call_deferred("_kotlin_analysis_extension_property_lookup")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysiscrosslookup":
		call_deferred("_kotlin_analysis_cross_lookup")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysisargumentlookup":
		call_deferred("_kotlin_analysis_cross_lookup", "literal")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysisnamedlookup":
		call_deferred("_kotlin_analysis_cross_lookup", "named")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysislocallookup":
		call_deferred("_kotlin_analysis_cross_lookup", "locals")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysisaliaslookup":
		call_deferred("_kotlin_analysis_cross_lookup", "alias")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kasyncnavigation":
		call_deferred("_async_navigation_gate")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "ksecondaryconstructors":
		call_deferred("_secondary_constructor_lookup")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kmodulevisibility":
		call_deferred("_module_visibility_lookup")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kbinarypluslookup":
		call_deferred("_binary_plus_lookup")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kbinaryhyphenlookup":
		call_deferred("_p5290_binary_hyphen_lookup")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysisvarargstringarraylookup":
		call_deferred("_kotlin_analysis_cross_lookup", "vararg_array", "String", "arrayOf(\"overlay\")")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysisvararglongarraylookup":
		call_deferred("_kotlin_analysis_cross_lookup", "vararg_array", "Long", "longArrayOf(7L, 8L)")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysisvarargarraylookup":
		call_deferred("_kotlin_analysis_cross_lookup", "vararg_array")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysisvararglookup":
		call_deferred("_kotlin_analysis_cross_lookup", "vararg")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysisvarargwidelookup":
		call_deferred("_kotlin_analysis_cross_lookup", "vararg_wide")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysisnullablelookup":
		call_deferred("_kotlin_analysis_cross_lookup", "nullable")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysismanylookup":
		call_deferred("_kotlin_analysis_cross_lookup", "ordinary_many")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysisvarargemptylookup":
		call_deferred("_kotlin_analysis_cross_lookup", "vararg_empty")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysisqualifiedlookup":
		call_deferred("_kotlin_analysis_cross_lookup", "qualified")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysisdefaultlookup":
		call_deferred("_kotlin_analysis_cross_lookup", "defaults")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysisintegrallookup":
		call_deferred("_kotlin_analysis_cross_lookup", "integral")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysischaracterlookup":
		call_deferred("_kotlin_analysis_cross_lookup", "character")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysissignedlookup":
		call_deferred("_kotlin_analysis_cross_lookup", "signed")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysisfloatinglookup":
		call_deferred("_kotlin_analysis_cross_lookup", "floating")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysisprimitivelookup":
		call_deferred("_kotlin_analysis_cross_lookup", "primitive")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "knativehighlight":
		call_deferred("_kotlin_native_highlighter")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kmixederrors":
		call_deferred("_kotlin_mixed_errors")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "debugpanel":
		call_deferred("_debug_panel_phase")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kgutterbreak":
		call_deferred("_kotlin_breakpoint_gutter")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "khighlight":
		call_deferred("_kotlin_syntax_highlighting_phase")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kscript":
		call_deferred("_kotlin_editor_script_phase")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kcontext":
		call_deferred("_kotlin_context_phase")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kpostscript":
		call_deferred("_kotlin_post_script_phase")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kpostimport":
		call_deferred("_kotlin_post_import_phase")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kconvert":
		call_deferred("_kotlin_convert_phase")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kscene":
		call_deferred("_kotlin_scene_phase")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kpresets":
		call_deferred("_kotlin_presets_phase")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "ktranslation":
		call_deferred("_kotlin_translation_phase")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kdebugger":
		call_deferred("_kotlin_debugger_phase")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kgizmo":
		call_deferred("_kotlin_gizmo_phase")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kpipeline":
		call_deferred("_kotlin_pipeline_phase")
	elif OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kplugin":
		call_deferred("_kotlin_plugin_phase")

# P3-1 — the editor workflow a developer performs, driven through the editor's own APIs (not the runtime ones):
# editor A builds a scene with two Kotlin scripts, edits scalar/object/resource/container exports through the editor
# UndoRedo (what the Inspector calls), undoes and redoes, connects a Kotlin signal to a Kotlin method the way the
# Connections dock does (CONNECT_PERSIST), saves through EditorInterface and screenshots itself; editor B (a fresh
# process) reopens the scene and reads it all back. `dev.py verify-editor-workflow` then runs the saved scene.
const WORKFLOW_SCENE := "res://scene/editor_workflow.tscn"

# P5-138 — the external-editor paths of normal use, in an editor run *without* the test opener: no command configured
# (a non-modal warning, once per file — never the system's default app), and a configured command that cannot start
# (a non-modal warning naming the setting). Nothing here can launch anything: the command is a path that does not exist.
func _verify_opener() -> void:
	await _frames(20)
	var script = load("res://scripts/break_store.kt")
	var setting := "godot_kotlin/editor/external_command"
	var previous = ProjectSettings.get_setting(setting, [])
	ProjectSettings.set_setting(setting, [])
	get_editor_interface().edit_script(script, 18, 1)
	await _frames(5)
	get_editor_interface().edit_script(script, 19, 1)
	await _frames(5)
	ProjectSettings.set_setting(setting, ["/nonexistent/godot-kotlin-editor", "{file}:{line}:{col}"])
	get_editor_interface().edit_script(script, 20, 1)
	await _frames(5)
	ProjectSettings.set_setting(setting, previous)
	print("EDITOR_OPENER_DONE")
	get_tree().quit(0)

func _frames(n: int) -> void:
	for i in n:
		await get_tree().process_frame

func _shot(name: String) -> void:
	var dir := OS.get_environment("GODOT_KOTLIN_SHOT_DIR")
	var tex = get_editor_interface().get_base_control().get_viewport().get_texture()
	var img = tex.get_image() if tex != null else null
	_check(img != null and img.get_width() > 0, "the editor viewport gave no image for %s" % name)
	if img != null and dir != "":
		_check(img.save_png(dir.path_join(name)) == OK, "could not save %s" % name)
		print("EDITOR_WORKFLOW_SHOT ", name, " ", img.get_width(), "x", img.get_height())

# A file written behind the editor's back is unknown to its filesystem until scanned; open only once it is known,
# then wait (bounded) for the scene tab to become the edited root.
func _open_workflow_scene():
	var fs := get_editor_interface().get_resource_filesystem()
	fs.update_file(WORKFLOW_SCENE)
	for i in 300:
		if fs.get_file_type(WORKFLOW_SCENE) != "" and not fs.is_scanning():
			break
		await get_tree().process_frame
	# P5-122 — on a fresh checkout's first editor start the filesystem scan is still running, and when it ends the
	# editor can bring another scene tab (the main scene) to the front: measured in the P5-121 clean-copy CI, where
	# workflow A then edited `KotlinPreview`. The scene is (re)opened until the scan is over and it is in front.
	for attempt in 4:
		get_editor_interface().open_scene_from_path(WORKFLOW_SCENE)
		for i in 300:
			var root = get_editor_interface().get_edited_scene_root()
			if root != null and root.scene_file_path == WORKFLOW_SCENE:
				break
			await get_tree().process_frame
		await _until(func(): return not fs.is_scanning(), 1200)
		await _frames(30)
		var front = get_editor_interface().get_edited_scene_root()
		if front != null and front.scene_file_path == WORKFLOW_SCENE:
			return front
		print("EDITOR_WORKFLOW another scene tab came to the front after the scan: ", front.scene_file_path if front else "none", "; reopening")
	return null

const WORKFLOW_ITEM := "res://scene/editor_workflow_item.tres"

func _picker_new_item():
	var picker := EditorResourcePicker.new()
	picker.base_type = "KotlinItem"
	picker.custom_minimum_size = Vector2(240, 32)
	picker.position = Vector2(400, 300)
	get_editor_interface().get_base_control().add_child(picker)
	await _frames(5)
	var edit_button: Button = null
	for child in picker.get_children():
		if child is Button and child.toggle_mode:
			edit_button = child
	_check(edit_button != null, "the picker has no edit button")
	if edit_button == null:
		picker.queue_free()
		return null
	var at_local := edit_button.get_global_rect().get_center()
	for pressed in [true, false]:
		var click := InputEventMouseButton.new()
		click.button_index = MOUSE_BUTTON_LEFT
		click.pressed = pressed
		click.position = at_local
		click.global_position = at_local
		edit_button.get_viewport().push_input(click, true)
		await _frames(2)
	var menu: PopupMenu = null
	for child in picker.get_children(true):
		if child is PopupMenu:
			menu = child
	_check(menu != null and menu.visible, "a real click on the picker's edit button did not open its menu")
	var id := -1
	var labels := []
	if menu != null:
		for i in menu.item_count:
			labels.append(menu.get_item_text(i))
			if menu.get_item_text(i).contains("KotlinItem"):
				id = menu.get_item_id(i)
	print("EDITOR_WORKFLOW_PICKER items=", labels)
	_check(id >= 0, "the picker menu does not offer KotlinItem: %s" % str(labels))
	if id >= 0:
		await _frames(5)
		_shot_window(menu, "editor-workflow-picker.png")
		menu.id_pressed.emit(id)
		menu.hide()
	await _frames(2)
	var made = picker.edited_resource
	picker.queue_free()
	return made

func _shot_window(window: Window, name: String) -> void:
	var dir := OS.get_environment("GODOT_KOTLIN_SHOT_DIR")
	var img = window.get_texture().get_image() if window.get_texture() != null else null
	_check(img != null and img.get_width() > 0, "the window gave no image for %s" % name)
	if img != null and dir != "":
		_check(img.save_png(dir.path_join(name)) == OK, "could not save %s" % name)
		print("EDITOR_WORKFLOW_SHOT ", name, " ", img.get_width(), "x", img.get_height())

func _workflow_a() -> void:
	await _frames(10)
	var root := Node2D.new()
	root.name = "EditorWorkflow"
	var player := Node2D.new()
	player.name = "Player"
	root.add_child(player)
	player.owner = root
	player.set_script(load("res://scripts/player.kt"))
	var holder := Node2D.new()
	holder.name = "Holder"
	root.add_child(holder)
	holder.owner = root
	holder.set_script(load("res://scripts/export_holder.kt"))
	var packed := PackedScene.new()
	_check(packed.pack(root) == OK, "packing the new scene failed")
	_check(ResourceSaver.save(packed, WORKFLOW_SCENE) == OK, "saving the new scene failed")
	root.free()
	var edited = await _open_workflow_scene()
	_check(edited != null and edited.name == "EditorWorkflow", "the new scene did not open in the editor")
	if edited == null:
		_workflow_done("A")
		return
	player = edited.get_node("Player")
	holder = edited.get_node("Holder")
	_check(player.get_script().resource_path == "res://scripts/player.kt" and holder.get_script().resource_path == "res://scripts/export_holder.kt",
		"the two Kotlin scripts are not mounted on the edited nodes")
	var style := Resource.new()
	style.resource_name = "workflow-style"
	var manager := get_undo_redo()
	manager.create_action("Kotlin workflow edits", 0, edited, false, false)
	manager.add_do_property(player, "speed", 7.5)
	manager.add_undo_property(player, "speed", player.get("speed"))
	manager.add_do_property(player, "title", "Hero")
	manager.add_undo_property(player, "title", player.get("title"))
	manager.add_do_property(player, "lives", 9)
	manager.add_undo_property(player, "lives", player.get("lives"))
	manager.add_do_property(holder, "target", player)
	manager.add_undo_property(holder, "target", holder.get("target"))
	manager.add_do_property(holder, "style", style)
	manager.add_undo_property(holder, "style", holder.get("style"))
	manager.add_do_property(holder, "queue", [1, 2, 3])
	manager.add_undo_property(holder, "queue", holder.get("queue"))
	manager.commit_action()
	_check(player.get("speed") == 7.5 and player.get("title") == "Hero" and holder.get("target") == player
			and holder.get("style") == style and holder.get("queue") == [1, 2, 3], "the edits did not land")
	var history := manager.get_history_undo_redo(manager.get_object_history_id(edited))
	history.undo()
	_check(player.get("speed") == 1.0 and player.get("title") == "Player" and holder.get("target") == null
			and holder.get("queue") == [], "undo did not restore the defaults")
	history.redo()
	_check(player.get("speed") == 7.5 and holder.get("target") == player and holder.get("queue") == [1, 2, 3],
		"redo did not re-apply the edits")
	_check(player.connect("kotlin_damaged", Callable(holder, "kotlin_hit"), CONNECT_PERSIST) == OK,
		"connecting kotlin_damaged → kotlin_hit failed")
	get_editor_interface().mark_scene_as_unsaved()
	_check(get_editor_interface().save_scene() == OK, "EditorInterface.save_scene failed")
	# Revert: in the editor a non-tool script is a placeholder, and the engine's PlaceHolderScriptInstance answers
	# property_can_revert=false for every language (core/object/script_language.h); the Inspector's revert arrow is
	# PropertyUtils::get_property_default_value, which asks Script::get_property_default_value. That is the answer
	# checked here, against the defaults declared in player.kt.
	var player_script = player.get_script()
	_check(player_script.get_property_default_value("speed") == 1.0 and player_script.get_property_default_value("lives") == 3
			and player_script.get_property_default_value("title") == "Player",
		"the revert baseline is %s / %s / %s" % [player_script.get_property_default_value("speed"),
			player_script.get_property_default_value("lives"), player_script.get_property_default_value("title")])
	# P3-2b — the editor's own resource picker, base type KotlinItem: its menu is opened with a real mouse click on the
	# picker's edit button, offers "New KotlinItem" from the global-class list, and creating through it builds a
	# Kotlin-scripted Resource the same way the Inspector does (EditorData.script_class_instance).
	var item = await _picker_new_item()
	_check(item != null and item.get_script() != null and item.get_script().get_global_name() == &"KotlinItem",
		"the resource picker did not create a KotlinItem: %s" % str(item))
	if item != null:
		item.set("title", "shield")
		item.set("power", 4)
		_check(ResourceSaver.save(item, WORKFLOW_ITEM) == OK, "saving the item as .tres failed")
		get_editor_interface().get_resource_filesystem().update_file(WORKFLOW_ITEM)
		var external = load(WORKFLOW_ITEM)
		manager.create_action("Kotlin workflow item", 0, edited, false, false)
		manager.add_do_property(holder, "style", external)
		manager.add_undo_property(holder, "style", holder.get("style"))
		manager.commit_action()
		_check(holder.get("style") == external, "the external item did not land on the holder")
		get_editor_interface().mark_scene_as_unsaved()
		_check(get_editor_interface().save_scene() == OK, "saving the scene with the external item failed")
		await _frames(10)
		var text := FileAccess.get_file_as_string(WORKFLOW_SCENE)
		_check(text.contains('path="%s"' % WORKFLOW_ITEM), "the scene does not reference the external .tres:\n%s" % text)
	# Show what was edited: the 2D screen and the holder in the Inspector (target / style / queue visible there).
	get_editor_interface().set_main_screen_editor("2D")
	get_editor_interface().edit_node(holder)
	await _frames(20)
	_shot("editor-workflow-a.png")
	_workflow_done("A")

func _workflow_b() -> void:
	await _frames(10)
	var edited = await _open_workflow_scene()
	_check(edited != null and edited.name == "EditorWorkflow", "the saved scene did not reopen")
	if edited == null:
		_workflow_done("B")
		return
	var player = edited.get_node("Player")
	var holder = edited.get_node("Holder")
	_check(player.get("speed") == 7.5 and player.get("title") == "Hero" and player.get("lives") == 9, "the scalar edits did not persist")
	_check(holder.get("target") == player, "the object export did not persist: %s" % str(holder.get("target")))
	var style = holder.get("style")
	_check(style is Resource, "the resource export did not persist: %s" % str(style))
	_check(holder.get("queue") == [1, 2, 3], "the container export did not persist: %s" % str(holder.get("queue")))
	var persisted := false
	for connection in player.get_signal_connection_list("kotlin_damaged"):
		if connection["callable"].get_object() == holder and connection["callable"].get_method() == &"kotlin_hit" \
				and int(connection["flags"]) & CONNECT_PERSIST:
			persisted = true
	_check(persisted, "the kotlin_damaged → kotlin_hit connection did not persist")
	_check(style is Resource and style.resource_path == WORKFLOW_ITEM and style.get("title") == "shield"
			and style.get("power") == 4, "the external KotlinItem did not come back: %s" % str(style))
	# In the editor KotlinItem is not @Tool, so it is a placeholder like a non-tool GDScript resource: its exported
	# values are there, its methods are not. The game phase calls kotlin_describe on the real instance.
	get_editor_interface().set_main_screen_editor("2D")
	get_editor_interface().edit_node(player)
	await _frames(20)
	_shot("editor-workflow-b.png")
	_workflow_done("B")

func _workflow_done(phase: String) -> void:
	print("EDITOR_WORKFLOW_", phase, "_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)

# ResourceLoader's UID API reaches a registered script only in the real editor.
func _verify_resource_uid() -> void:
	var filesystem := EditorInterface.get_resource_filesystem()
	var ready := await _until_ms(func():
		return EditorInterface.get_edited_scene_root() != null and not filesystem.is_scanning(), 15000)
	_check(ready, "editor did not finish scanning the preview scene")
	if ready:
		var script := load("res://scripts/kotlin_resource_loader.kt") as Script
		_check(script != null and script.is_tool(), "load editor-capable resource loader")
		if script != null:
			var loader := ResourceFormatLoader.new()
			loader.set_script(script)
			_check(loader.has_method(&"_get_resource_uid"), "resource UID override attached")
			var path := "res://p5306_editor_uid_fixture.kres"
			var weak := weakref(loader)
			var before := ResourceLoader.get_resource_uid(path)
			var start_count := _resource_uid_count(loader)
			ResourceLoader.add_resource_format_loader(loader, true)
			var accepted := ResourceLoader.get_resource_uid(path)
			var accept_count := _resource_uid_count(loader)
			loader.call("kotlin_set_accept", false)
			var declined := ResourceLoader.get_resource_uid(path)
			var decline_count := _resource_uid_count(loader)
			ResourceLoader.remove_resource_format_loader(loader)
			var after := ResourceLoader.get_resource_uid(path)
			var after_count := _resource_uid_count(loader)
			_verify_resource_script_class(filesystem, loader)
			loader = null
			print("EDITOR_RESOURCE_UID uid=", [before, accepted, declined, after],
				" dispatches=", [start_count, accept_count, decline_count, after_count])
			_check(before == -1 and accepted == 424242 and declined == -1 and after == -1, "resource UID dispatch")
			_check(start_count == 0 and accept_count == 1 and decline_count == 2 and after_count == decline_count,
				"UID callback count or removal")
			_check(weak.get_ref() == null, "unregistered resource loader was released")
	print("EDITOR_RESOURCE_UID_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)


func _verify_resource_script_class(filesystem: EditorFileSystem, loader: ResourceFormatLoader) -> void:
	var path := "res://kotlin_resource_script_class_probe.kres"
	var fixture := FileAccess.open(path, FileAccess.WRITE)
	_check(fixture != null, "could not create resource script class fixture")
	if fixture == null:
		return
	fixture.store_string("Kotlin resource script class probe")
	fixture.close()
	loader.call("kotlin_set_accept", true)
	var initial := int(loader.call("kotlin_resource_script_class_calls"))
	ResourceLoader.add_resource_format_loader(loader, true)
	filesystem.update_file(path)
	var accepted := int(loader.call("kotlin_resource_script_class_calls"))
	var recognized := filesystem.get_file_type(path) == "Resource"
	ResourceLoader.remove_resource_format_loader(loader)
	filesystem.update_file(path)
	var removed := int(loader.call("kotlin_resource_script_class_calls"))
	var cleaned := DirAccess.remove_absolute(ProjectSettings.globalize_path(path)) == OK
	filesystem.update_file(path)
	var ok := initial == 0 and accepted > initial and removed == accepted and recognized and cleaned
	print("EDITOR_RESOURCE_SCRIPT_CLASS recognized=", recognized, " dispatches=", [initial, accepted, removed],
		" cleaned=", cleaned, " ok=", ok)
	_check(ok, "filesystem resource script class dispatch and loader removal")


func _resource_uid_count(loader: ResourceFormatLoader) -> int:
	var state := str(loader.call("kotlin_state"))
	var count := state.get_slice("resource_uid=", 1).get_slice(" ", 0)
	return count.to_int() if count.is_valid_int() else -1


# P1-9: tool lifecycle, saved scene state and an Inspector-style write.
func _verify_tool() -> void:
	# P5-159 — wait for the scene the command line names to be open, not a fixed 10 frames: on the editor's first scan
	# after new files land the scene opens later (measured: the fixed wait failed with "no edited scene").
	await _frames(10)
	await _until(func(): return get_editor_interface().get_edited_scene_root() != null, 300)
	var root = get_editor_interface().get_edited_scene_root()
	_check(root != null, "no edited scene")
	if root != null:
		var node = root.get_node("Tool")
		var script = node.get_script()
		_check(script != null and script.is_tool(), "tool_store.kt does not answer is_tool()")
		_check(script != null and script.can_instantiate(), "a tool script cannot instantiate in the editor")
		var state := str(node.call("kotlin_state"))
		print("EDITOR_TOOL_STATE=", state)
		# P5-36 — the tool button: CALLABLE + PROPERTY_HINT_TOOL_BUTTON + EDITOR-only, a method Callable on the node.
		var button_info := {}
		for property in node.get_property_list():
			if property["name"] == "kotlin_bump":
				button_info = property
		_check(button_info.get("type") == TYPE_CALLABLE and button_info.get("hint") == PROPERTY_HINT_TOOL_BUTTON
				and button_info.get("hint_string") == "Bump,Add" and button_info.get("usage") == PROPERTY_USAGE_EDITOR,
			"the tool button metadata is %s" % str(button_info))
		var action = node.get("kotlin_bump")
		_check(action is Callable and action.is_valid() and action.get_method() == &"kotlin_bump" and action.get_object() == node,
			"the tool button value is %s" % str(action))
		if action is Callable and action.is_valid():
			action.call()
		_check(int(node.call("kotlin_bumped")) == 1, "calling the tool button's Callable did not run Kotlin")
		_check(state == "script=ToolStore enter=1 ready=1 label=from-scene", "the tool instance answered %s" % state)
		# P5-164 — the generated editor surface, called from the Kotlin tool instance inside this editor, compared with
		# the editor's own state read here (selection, filesystem, undo/redo) and left as it was found.
		var surface := str(node.call("kotlin_editor_surface"))
		var gd_dir := get_editor_interface().get_resource_filesystem().get_filesystem_path("res://scripts/")
		var gd_files := []
		if gd_dir != null:
			for i in gd_dir.get_file_count():
				gd_files.append(gd_dir.get_file(i))
		gd_files.sort()
		print("EDITOR_TOOL_SURFACE=", surface, " gdscript_files=", gd_files.size(), " selection_now=", get_editor_interface().get_selection().get_selected_nodes())
		_check(surface == "selected=true scripts_dir=res://scripts/ files=%d:%s config_dir=true done=kotlin-do undone=true restored=true" % [gd_files.size(), ",".join(gd_files)],
			"the Kotlin editor surface answered %s (the editor's own listing has %d files)" % [surface, gd_files.size()])
		var services := str(node.call("kotlin_editor_services"))
		var editor := get_editor_interface()
		var expected_services := "%d/%d" % [editor.get_inspector().get_instance_id(), editor.get_command_palette().get_instance_id()]
		print("EDITOR_TOOL_SERVICES=", services, " gdscript=", expected_services)
		_check(services == expected_services, "Kotlin Inspector and Command Palette wrappers answered %s" % services)
		var profile := EditorFeatureProfile.new()
		var slider := EditorSpinSlider.new()
		var profile_answer: Variant = node.call("kotlin_editor_profile", profile.get_instance_id(), slider.get_instance_id())
		var profile_ok := profile.is_class_disabled(&"Sprite2D") and slider.label == "Kotlin gain"
		print("EDITOR_TOOL_PROFILE kotlin=", profile_answer, " engine=", profile_ok)
		_check(profile_answer == true and profile_ok, "Kotlin profile, slider and static editor method bindings")
		slider.free()
		# P5-165 — the editor's filesystem lists the Kotlin sources (it skipped every `.kt` while the loader did not
		# answer `_get_recognized_extensions`).
		_check("tool_store.kt" in gd_files and "player.kt" in gd_files, "EditorFileSystem does not list the .kt sources: %s" % str(gd_files))
		_check(get_editor_interface().get_selection().get_selected_nodes().is_empty() and str(root.editor_description) != "kotlin-do",
			"the editor was not left as found: selection %s, description %s" % [str(get_editor_interface().get_selection().get_selected_nodes()), root.editor_description])
		await _verify_grid_map_editor(root, node)
		var processed_before := int(node.call("kotlin_processed"))
		for i in 10:
			await get_tree().process_frame
		var processed_after := int(node.call("kotlin_processed"))
		print("EDITOR_TOOL_PROCESS before=", processed_before, " after=", processed_after)
		_check(processed_after >= processed_before + 5, "the tool script's _process does not run in the editor: %d → %d" % [processed_before, processed_after])
		# P5-102 (matrix 1.15) — the scene tree dock asks `_get_configuration_warnings`; no warning row before the
		# edit, the Kotlin warning in the dock's button tooltip after `update_configuration_warnings()`.
		var dock_tree := _scene_dock_tree()
		_check(dock_tree != null, "the scene tree dock's Tree was not found")
		var before_tip := _warning_tooltip(dock_tree, node)
		_check(not before_tip.contains("Kotlin warning"), "a warning was shown before the edit: %s" % before_tip)
		node.set("label", "edited")
		var after := str(node.call("kotlin_state"))
		_check(after.ends_with("label=edited"), "an editor write did not reach the tool instance: %s" % after)
		node.update_configuration_warnings()
		var after_tip := ""
		# The dock refreshes a changed node from a timer, so the wait is in time, not frames (a headless editor can
		# run many frames in one timer period).
		var deadline := Time.get_ticks_msec() + 3000
		while Time.get_ticks_msec() < deadline:
			await get_tree().process_frame
			after_tip = _warning_tooltip(dock_tree, node)
			if after_tip.contains("Kotlin warning"):
				break
		print("EDITOR_TOOL_WARNING asks=", node.call("kotlin_warning_asks"), " tooltip=", after_tip.replace("\n", " | "))
		_check(after_tip.contains("Kotlin warning: label is edited") and int(node.call("kotlin_warning_asks")) >= 1,
			"the scene tree dock did not show the Kotlin configuration warning: %s" % after_tip)
		var probe = KotlinScript.new()
		var counters: String = probe.probe_state()
		print("EDITOR_TOOL_COUNTERS=", counters)
		_check(counters.contains("instance_create=1 ") and counters.contains("ready=1 "), "the editor did not build exactly one tool instance: %s" % counters)
		probe = null
	print("EDITOR_TOOL_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)

func _verify_grid_map_editor(root: Node, tool: Node) -> void:
	var editor := get_editor_interface()
	var children := editor.get_base_control().get_parent().get_children()
	var plugins := children.filter(func(child): return child.get_class() == "GridMapEditorPlugin")
	_check(plugins.size() == 1, "editor did not expose exactly one built-in GridMap plugin")
	if plugins.size() != 1:
		return
	var plugin: GridMapEditorPlugin = plugins[0]
	var grid := GridMap.new()
	var library := MeshLibrary.new()
	library.create_item(0)
	library.set_item_mesh(0, BoxMesh.new())
	grid.mesh_library = library
	grid.set_cell_item(Vector3i.ZERO, 0)
	grid.set_cell_item(Vector3i.RIGHT, 0)
	root.add_child(grid)
	editor.edit_node(grid)
	await _until(func(): return plugin.get_current_grid_map() == grid, 300)
	var before_palette := plugin.get_selected_palette_item()
	var response := str(tool.call("kotlin_grid_map_editor", grid.get_instance_id()))
	var expected := "id=%d active=true selection=true cells=true palette=true" % plugin.get_instance_id()
	var cleared := not plugin.has_selection() and plugin.get_selected_cells().is_empty() \
		and plugin.get_selected_palette_item() == before_palette
	# P5-343 — the custom replacement Godot has no registration entry for (see docs/SPEC.md), driven over the entries it
	# does bind: three cells hold item 0 and the last holds sparse item 7. Item 2 is registered but has no cells.
	library.create_item(7)
	library.set_item_mesh(7, BoxMesh.new())
	library.create_item(2)
	library.set_item_mesh(2, BoxMesh.new())
	grid.set_cell_item(Vector3i(2, 0, 0), 0)
	grid.set_cell_item(Vector3i(3, 0, 0), 7)
	var replace := str(tool.call("kotlin_grid_map_replace", grid.get_instance_id(), 0, 7, 2, 4))
	var replace_expected := "guards=no-selection/item-outside-library/no-matching-cells untouched=from=3,to=1,other=0 " \
		+ "written=3 skipped=1 named=true after=from=0,to=4,other=0 undone=true/from=3,to=1,other=0 " \
		+ "redone=true/from=0,to=4,other=0 reverted=true restored=from=3,to=1,other=0"
	print("EDITOR_GRID_MAP_REPLACE typed=", replace == replace_expected, " ", replace)
	_check(replace == replace_expected, "GridMap replacement over the supported entries failed: %s" % replace)
	editor.edit_node(tool)
	editor.get_selection().clear()
	grid.free()
	await _frames(2)
	var retained := is_instance_valid(plugin) and plugin.get_current_grid_map() == null
	print("EDITOR_GRID_MAP_PLUGIN factory_owned=", plugins.size() == 1, " typed=", response == expected,
		" cleared=", cleared, " retained=", retained)
	_check(response == expected and cleared and retained, "GridMap editor lookup or selection failed: %s" % response)

func _scene_dock_tree() -> Tree:
	var editor := _find_class(get_editor_interface().get_base_control(), "SceneTreeEditor")
	return _find_tree(editor) if editor != null else null

## The warning button's tooltip on [node]'s row of the scene tree dock, or "" when the row has none.
func _warning_tooltip(tree: Tree, node: Node) -> String:
	if tree == null:
		return ""
	# SceneTreeEditor keys each row by the path from the edited scene root (`_get_node_path`).
	var path := get_editor_interface().get_edited_scene_root().get_path_to(node)
	var item := _tree_find(tree, func(it: TreeItem): return it.get_metadata(0) == path)
	if item == null:
		return ""
	var tips := []
	for b in item.get_button_count(0):
		tips.append(item.get_button_tooltip_text(0, b))
	return "\n".join(tips)

func _verify_engine_enum_exports() -> void:
	var script := load("res://scripts/kotlin_resource_lifecycle.kt") as Script
	var resource := Resource.new()
	resource.set_script(script)
	var entries := {}
	for property in resource.get_property_list():
		if property.name in [&"loadError", &"imageFlags", &"loadErrors", &"imageFlagSets", &"importMasks", &"importFlags",
				&"indexedFlags", &"indexedErrors", &"nullableIndexedFlags", &"nullableIndexedErrors"]:
			entries[property.name] = property
	var kind: Dictionary = entries.get(&"loadError", {})
	var mask: Dictionary = entries.get(&"imageFlags", {})
	var kind_usage := int(kind.get("usage", 0))
	var mask_usage := int(mask.get("usage", 0))
	var enum_meta: bool = kind.get("type") == TYPE_INT and kind.get("class_name") == &"Error" \
		and kind.get("hint") == PROPERTY_HINT_ENUM and str(kind.get("hint_string")).contains("ERR_BUSY:%d" % ERR_BUSY) \
		and (kind_usage & (PROPERTY_USAGE_CLASS_IS_ENUM | PROPERTY_USAGE_EDITOR)) == (PROPERTY_USAGE_CLASS_IS_ENUM | PROPERTY_USAGE_EDITOR)
	var mask_meta: bool = mask.get("type") == TYPE_INT and mask.get("class_name") == &"ImageFormatLoader.LoaderFlags" \
		and (mask_usage & PROPERTY_USAGE_CLASS_IS_BITFIELD) != 0 and (mask_usage & PROPERTY_USAGE_STORAGE) != 0 \
		and (mask_usage & PROPERTY_USAGE_EDITOR) == 0
	var expected_mask := ImageFormatLoader.FLAG_CONVERT_COLORS | ImageFormatLoader.FLAG_FORCE_LINEAR
	var bitfield_default: bool = resource.get("imageFlags") == expected_mask \
		and script.get_property_default_value("imageFlags") == expected_mask
	var defaults: bool = resource.get("loadError") == ERR_BUSY and bitfield_default \
		and script.get_property_default_value("loadError") == ERR_BUSY
	get_editor_interface().edit_resource(resource)
	await _frames(2)
	var rows := _property_rows(get_editor_interface().get_inspector())
	var rows_ok := rows.has("loadError") and not rows.has("imageFlags")
	var list_meta: Dictionary = entries.get(&"loadErrors", {})
	var map_meta: Dictionary = entries.get(&"imageFlagSets", {})
	var collection_meta: bool = list_meta.get("type") == TYPE_ARRAY and list_meta.get("hint") == PROPERTY_HINT_TYPE_STRING \
		and str(list_meta.get("hint_string")).begins_with("2/2:") \
		and str(list_meta.get("hint_string")).contains("ERR_BUSY:%d" % ERR_BUSY) \
		and (int(list_meta.get("usage", 0)) & PROPERTY_USAGE_EDITOR) != 0 \
		and map_meta.get("type") == TYPE_DICTIONARY and map_meta.get("hint_string") == "4:;2:" \
		and (int(map_meta.get("usage", 0)) & PROPERTY_USAGE_EDITOR) == 0 \
		and (int(map_meta.get("usage", 0)) & PROPERTY_USAGE_STORAGE) != 0
	var collection_rows := rows.has("loadErrors") and not rows.has("imageFlagSets")
	var literal_errors: Array = script.get_property_default_value("preferredErrors")
	var literal_flags: Dictionary = script.get_property_default_value("importFlags")
	var literal_defaults: bool = literal_errors == [ERR_BUSY, ERR_UNAVAILABLE] and literal_errors.get_typed_builtin() == TYPE_INT \
		and literal_flags == {"disk": expected_mask, "editor": ImageFormatLoader.FLAG_CONVERT_COLORS} \
		and literal_flags.get_typed_key_builtin() == TYPE_STRING and literal_flags.get_typed_value_builtin() == TYPE_INT \
		and resource.get("preferredErrors") == literal_errors and resource.get("importFlags") == literal_flags
	var value := (1 << 59) | 7
	var errors: Array[int] = [ERR_BUSY, ERR_UNAVAILABLE]
	var flags: Dictionary[String, int] = {"wide": value, "other": -(1 << 50) | 1}
	var literal_masks: Array = script.get_property_default_value("importMasks")
	var masks_meta: Dictionary = entries.get(&"importMasks", {})
	var flags_meta: Dictionary = entries.get(&"importFlags", {})
	var combined_defaults: bool = literal_masks == [expected_mask, ImageFormatLoader.FLAG_FORCE_LINEAR] \
		and literal_masks.get_typed_builtin() == TYPE_INT and resource.get("importMasks") == literal_masks and literal_defaults
	var masks_storage := (int(masks_meta.get("usage", 0)) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE \
		and (int(flags_meta.get("usage", 0)) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE \
		and not rows.has("importMasks") and not rows.has("importFlags")
	var masks: Array[int] = [value, -(1 << 50) | 1]
	var indexed_flags: Dictionary = script.get_property_default_value("indexedFlags")
	var indexed_errors: Dictionary = script.get_property_default_value("indexedErrors")
	var indexed_defaults: bool = indexed_flags == {-7: expected_mask, 0: ImageFormatLoader.FLAG_CONVERT_COLORS} \
		and indexed_errors.is_empty() and resource.get("indexedFlags") == indexed_flags and resource.get("indexedErrors") == indexed_errors
	for item in [indexed_flags, indexed_errors]:
		indexed_defaults = indexed_defaults and item.get_typed_key_builtin() == TYPE_INT and item.get_typed_value_builtin() == TYPE_INT
	var indexed_storage := true
	for name in [&"indexedFlags", &"indexedErrors"]:
		var meta: Dictionary = entries.get(name, {})
		indexed_storage = indexed_storage and meta.get("type") == TYPE_DICTIONARY and meta.get("hint") == PROPERTY_HINT_TYPE_STRING \
			and str(meta.get("hint_string")).begins_with("2:;2") \
			and (int(meta.get("usage", 0)) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE \
			and not rows.has(str(name))
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var indexed_override: Dictionary[int, int] = {low: high, high: low}
	var nullable_flags: Dictionary = script.get_property_default_value("nullableIndexedFlags")
	var nullable_errors: Dictionary = script.get_property_default_value("nullableIndexedErrors")
	var nullable_defaults: bool = nullable_flags == {-7: null, 0: expected_mask} and nullable_flags.has(-7) \
		and nullable_errors.is_empty() and resource.get("nullableIndexedFlags") == nullable_flags \
		and resource.get("nullableIndexedErrors") == nullable_errors
	for item in [nullable_flags, nullable_errors]:
		nullable_defaults = nullable_defaults and item.get_typed_key_builtin() == TYPE_INT and not item.is_typed_value()
	var nullable_storage := true
	for name in [&"nullableIndexedFlags", &"nullableIndexedErrors"]:
		var meta: Dictionary = entries.get(name, {})
		nullable_storage = nullable_storage and meta.get("type") == TYPE_DICTIONARY \
			and meta.get("hint") == PROPERTY_HINT_DICTIONARY_TYPE and meta.get("hint_string") == "int;Variant" \
			and (int(meta.get("usage", 0)) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE \
			and not rows.has(str(name))
	var nullable_override: Dictionary[int, Variant] = {low: null, high: low, 0: high}
	resource.set("loadError", ERR_UNAVAILABLE)
	resource.set("imageFlags", value)
	resource.set("loadErrors", errors)
	resource.set("imageFlagSets", flags)
	resource.set("importMasks", masks)
	resource.set("importFlags", flags)
	resource.set("indexedFlags", indexed_override)
	resource.set("indexedErrors", indexed_override)
	resource.set("nullableIndexedFlags", nullable_override)
	resource.set("nullableIndexedErrors", nullable_override)
	var path := "user://p5-234-enum-editor-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = loaded != null and loaded.get("loadError") == ERR_UNAVAILABLE and loaded.get("imageFlags") == value
	var collection_persisted: bool = loaded != null and loaded.get("loadErrors") == errors and loaded.get("imageFlagSets") == flags
	var masks_persisted: bool = loaded != null and loaded.get("importMasks") == masks and loaded.get("importFlags") == flags
	var indexed_persisted: bool = loaded != null and loaded.get("indexedFlags") == indexed_override \
		and loaded.get("indexedErrors") == indexed_override
	var nullable_persisted: bool = loaded != null and loaded.get("nullableIndexedFlags") == nullable_override \
		and loaded.get("nullableIndexedErrors") == nullable_override
	var cleaned := DirAccess.remove_absolute(path) == OK
	print("EDITOR_BITFIELD_EXPORT_DEFAULT combined=", bitfield_default, " storage_only=", mask_meta and rows_ok)
	print("EDITOR_ENUM_EXPORTS enum=", enum_meta, " flags=", mask_meta, " rows=", rows_ok,
		" defaults=", defaults, " persisted=", persisted, " cleaned=", cleaned)
	_check(enum_meta and mask_meta and rows_ok and defaults and persisted and cleaned,
		"Godot editor enum/bitfield placeholder metadata or persistence differed")
	print("EDITOR_ENUM_COLLECTION_EXPORTS metadata=", collection_meta, " rows=", collection_rows, " persisted=", collection_persisted)
	_check(collection_meta and collection_rows and collection_persisted,
		"Godot editor typed enum collections lost their element hint, storage-only flags or persisted values")
	print("EDITOR_ENUM_COLLECTION_DEFAULTS typed=", literal_defaults)
	_check(literal_defaults, "editor placeholder did not publish typed nonempty enum collection defaults")
	print("EDITOR_BITFIELD_COLLECTION_DEFAULTS combined=", combined_defaults, " storage_only=", masks_storage,
		" persisted=", masks_persisted, " cleaned=", cleaned)
	_check(combined_defaults and masks_storage and masks_persisted and cleaned,
		"editor placeholder lost combined bitfield defaults, full-width storage or persisted overrides")
	print("EDITOR_INT_KEY_ENUM_EXPORT defaults=", indexed_defaults, " storage_only=", indexed_storage,
		" persisted=", indexed_persisted, " cleaned=", cleaned)
	_check(indexed_defaults and indexed_storage and indexed_persisted and cleaned,
		"editor lost integer-keyed enum defaults, storage-only metadata or full-width overrides")
	print("EDITOR_INT_KEY_NULLABLE_ENUM_EXPORT defaults=", nullable_defaults, " storage_only=", nullable_storage,
		" persisted=", nullable_persisted, " cleaned=", cleaned)
	_check(nullable_defaults and nullable_storage and nullable_persisted and cleaned,
		"editor lost NIL integer-keyed defaults, stock storage metadata or full-width overrides")
	_verify_string_key_nullable_enum_export(script, resource, rows, expected_mask)
	_verify_nullable_enum_list_export(script, resource, rows, expected_mask)
	_verify_nullable_integer_collections(script, resource, rows)
	_verify_nullable_double_collections(script, resource, rows)
	_verify_nullable_boolean_collections(script, resource, rows)
	_verify_nullable_string_collections(script, resource, rows)
	_verify_nullable_string_name_collections(script, resource, rows)
	_verify_nullable_node_path_collections(script, resource, rows)
	_verify_nullable_vector2_collections(script, resource, rows)
	_verify_nullable_vector2i_collections(script, resource, rows)
	_verify_bounded_long_row_storage(script, resource, rows)
	_verify_bounded_nullable_long_row_storage(script, resource, rows)
	_verify_bounded_nullable_string_row_storage(script, resource, rows)
	_verify_bounded_nullable_boolean_row_storage(script, resource, rows)
	_verify_bounded_named_long_row_storage(script, resource, rows)
	_verify_bounded_nullable_long_row_map_storage(script, resource, rows)
	_verify_bounded_int_key_nullable_long_row_map_storage(script, resource, rows)
	_verify_bounded_int_key_long_row_storage(script, resource, rows)
	_verify_nullable_narrow_int_collections(script, resource, rows)
	_verify_nullable_narrow_integer_collections(script, resource, rows, "Short", -32768, 32767)
	_verify_nullable_narrow_integer_collections(script, resource, rows, "Byte", -128, 127)
	_verify_nullable_narrow_integer_collections(script, resource, rows, "UByte", 0, 255)
	_verify_nullable_narrow_integer_collections(script, resource, rows, "UShort", 0, 65535)
	_verify_nullable_narrow_integer_collections(script, resource, rows, "UInt", 0, 4294967295)

func _verify_string_key_nullable_enum_export(script: Script, resource: Resource, rows: PackedStringArray, expected_mask: int) -> void:
	var flags: Dictionary = script.get_property_default_value("nullableNamedFlags")
	var errors: Dictionary = script.get_property_default_value("nullableNamedErrors")
	var defaults: bool = flags == {"unset": null, "ready": expected_mask} and flags.has("unset") \
		and errors.is_empty() and resource.get("nullableNamedFlags") == flags and resource.get("nullableNamedErrors") == errors
	for item in [flags, errors]:
		defaults = defaults and item.get_typed_key_builtin() == TYPE_STRING and not item.is_typed_value()
	var count := 0
	for meta in resource.get_property_list():
		if meta.name in [&"nullableNamedFlags", &"nullableNamedErrors"] and meta.type == TYPE_DICTIONARY \
				and meta.hint == PROPERTY_HINT_DICTIONARY_TYPE and meta.hint_string == "String;Variant" \
				and (int(meta.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE \
				and not rows.has(str(meta.name)):
			count += 1
	var storage := count == 2
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var override_values: Dictionary[String, Variant] = {"unset": null, "low": low, "high": high}
	resource.set("nullableNamedFlags", override_values)
	resource.set("nullableNamedErrors", override_values)
	var path := "user://p5-248-string-key-enum-editor-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = loaded != null and loaded.get("nullableNamedFlags") == override_values \
		and loaded.get("nullableNamedErrors") == override_values
	var cleaned := DirAccess.remove_absolute(path) == OK
	print("EDITOR_STRING_KEY_NULLABLE_ENUM_EXPORT defaults=", defaults, " storage_only=", storage,
		" persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and storage and persisted and cleaned,
		"editor lost NIL string-keyed defaults, stock storage metadata or full-width overrides")

func _verify_nullable_enum_list_export(script: Script, resource: Resource, rows: PackedStringArray, expected_mask: int) -> void:
	var flags: Array = script.get_property_default_value("nullableFlagList")
	var errors: Array = script.get_property_default_value("nullableErrorList")
	var defaults: bool = flags == [null, expected_mask, null] and errors.is_empty() \
		and not flags.is_typed() and not errors.is_typed() \
		and resource.get("nullableFlagList") == flags and resource.get("nullableErrorList") == errors
	var count := 0
	for meta in resource.get_property_list():
		if meta.name in [&"nullableFlagList", &"nullableErrorList"] and meta.type == TYPE_ARRAY \
				and meta.hint == PROPERTY_HINT_NONE and meta.hint_string.is_empty() \
				and (int(meta.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE \
				and not rows.has(str(meta.name)):
			count += 1
	var storage := count == 2
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var override_values: Array[Variant] = [null, low, high, null, 0]
	resource.set("nullableFlagList", override_values)
	resource.set("nullableErrorList", override_values)
	var path := "user://p5-249-nullable-enum-list-editor-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = loaded != null and loaded.get("nullableFlagList") == override_values \
		and loaded.get("nullableErrorList") == override_values
	var cleaned := DirAccess.remove_absolute(path) == OK
	print("EDITOR_NULLABLE_ENUM_LIST_EXPORT defaults=", defaults, " storage_only=", storage,
		" persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and storage and persisted and cleaned,
		"editor lost NIL list defaults, stock storage metadata or full-width overrides")

func _verify_nullable_integer_collections(script: Script, resource: Resource, rows: PackedStringArray) -> void:
	var initial_list: Array = script.get_property_default_value("optionalLongs")
	var initial_names: Dictionary = script.get_property_default_value("optionalNamedLongs")
	var initial_indices: Dictionary = script.get_property_default_value("optionalIndexedLongs")
	var defaults: bool = initial_list == [null, -13, 0] and not initial_list.is_typed() \
		and initial_names == {"missing": null, "value": -13} and initial_names.get_typed_key_builtin() == TYPE_STRING \
		and not initial_names.is_typed_value() and initial_indices.is_empty() \
		and initial_indices.get_typed_key_builtin() == TYPE_INT and not initial_indices.is_typed_value()
	var expected_hints := {
		"optionalLongs": [TYPE_ARRAY, PROPERTY_HINT_NONE, ""],
		"optionalNamedLongs": [TYPE_DICTIONARY, PROPERTY_HINT_DICTIONARY_TYPE, "String;Variant"],
		"optionalIndexedLongs": [TYPE_DICTIONARY, PROPERTY_HINT_DICTIONARY_TYPE, "int;Variant"],
	}
	var count := 0
	for meta in resource.get_property_list():
		if expected_hints.get(str(meta.name)) == [meta.type, meta.hint, meta.hint_string] \
				and (int(meta.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE \
				and not rows.has(str(meta.name)):
			count += 1
	var storage := count == expected_hints.size()
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var values: Array[Variant] = [null, low, high, null]
	var names: Dictionary[String, Variant] = {"missing": null, "min": low, "max": high}
	var indices: Dictionary[int, Variant] = {low: null, high: low, 0: high}
	resource.set("optionalLongs", values)
	resource.set("optionalNamedLongs", names)
	resource.set("optionalIndexedLongs", indices)
	var path := "user://p5-250-nullable-long-editor-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = loaded != null and loaded.get("optionalLongs") == values \
		and loaded.get("optionalNamedLongs") == names and loaded.get("optionalIndexedLongs") == indices
	var cleaned := DirAccess.remove_absolute(path) == OK
	print("EDITOR_NULLABLE_LONG_COLLECTIONS defaults=", defaults, " storage_only=", storage,
		" persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and storage and persisted and cleaned,
		"editor lost nullable Long defaults, stock storage metadata or full-width overrides")

func _verify_nullable_double_collections(script: Script, resource: Resource, rows: PackedStringArray) -> void:
	var initial_list: Array = script.get_property_default_value("optionalDoubles")
	var initial_names: Dictionary = script.get_property_default_value("optionalNamedDoubles")
	var initial_empty: Dictionary = script.get_property_default_value("optionalEmptyDoubles")
	var initial_indices: Dictionary = script.get_property_default_value("optionalIndexedDoubles")
	var empty_indices: Dictionary = script.get_property_default_value("optionalEmptyIndexedDoubles")
	var defaults: bool = initial_list == [null, -1.25, 2.5e-4] and not initial_list.is_typed() \
		and initial_names == {"unset": null, "half": 0.5} and initial_names.get_typed_key_builtin() == TYPE_STRING \
		and not initial_names.is_typed_value() and initial_empty.is_empty() \
		and initial_empty.get_typed_key_builtin() == TYPE_STRING and not initial_empty.is_typed_value()
	var indexed_defaults: bool = initial_indices == {-7: null, 0: 1.25e-3} and initial_indices.has(-7) \
		and initial_indices.get_typed_key_builtin() == TYPE_INT and not initial_indices.is_typed_value() \
		and empty_indices.is_empty() and empty_indices.get_typed_key_builtin() == TYPE_INT and not empty_indices.is_typed_value() \
		and resource.get("optionalIndexedDoubles") == initial_indices and resource.get("optionalEmptyIndexedDoubles") == empty_indices
	var expected_hints := {
		"optionalDoubles": [TYPE_ARRAY, PROPERTY_HINT_NONE, ""],
		"optionalNamedDoubles": [TYPE_DICTIONARY, PROPERTY_HINT_DICTIONARY_TYPE, "String;Variant"],
		"optionalEmptyDoubles": [TYPE_DICTIONARY, PROPERTY_HINT_DICTIONARY_TYPE, "String;Variant"],
		"optionalIndexedDoubles": [TYPE_DICTIONARY, PROPERTY_HINT_DICTIONARY_TYPE, "int;Variant"],
		"optionalEmptyIndexedDoubles": [TYPE_DICTIONARY, PROPERTY_HINT_DICTIONARY_TYPE, "int;Variant"],
	}
	var count := 0
	for meta in resource.get_property_list():
		if expected_hints.get(str(meta.name)) == [meta.type, meta.hint, meta.hint_string] \
				and (int(meta.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE \
				and not rows.has(str(meta.name)):
			count += 1
	var storage := count == expected_hints.size()
	var precise := 1.0000000000009095
	var fractional := -1.2345678901234567
	var values: Array[Variant] = [null, precise, fractional, null]
	var names: Dictionary[String, Variant] = {"unset": null, "precise": precise, "fractional": fractional}
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var indexed: Dictionary[int, Variant] = {low: null, high: precise, 0: fractional}
	resource.set("optionalDoubles", values)
	resource.set("optionalNamedDoubles", names)
	resource.set("optionalEmptyDoubles", names)
	resource.set("optionalIndexedDoubles", indexed)
	resource.set("optionalEmptyIndexedDoubles", indexed)
	var path := "user://p5-251-nullable-double-editor-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = loaded != null and loaded.get("optionalDoubles") == values \
		and loaded.get("optionalNamedDoubles") == names and loaded.get("optionalEmptyDoubles") == names
	var indexed_persisted: bool = loaded != null and loaded.get("optionalIndexedDoubles") == indexed \
		and loaded.get("optionalEmptyIndexedDoubles") == indexed
	var cleaned := DirAccess.remove_absolute(path) == OK
	print("EDITOR_NULLABLE_DOUBLE_COLLECTIONS defaults=", defaults, " storage_only=", storage,
		" persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and storage and persisted and cleaned,
		"editor lost nullable Double defaults, stock storage metadata or exact Float overrides")
	print("EDITOR_INT_KEY_NULLABLE_DOUBLE_MAP defaults=", indexed_defaults, " storage_only=", storage,
		" persisted=", indexed_persisted, " cleaned=", cleaned)
	_check(indexed_defaults and storage and indexed_persisted and cleaned,
		"editor lost nullable Double integer-keyed defaults, storage metadata or exact persisted values")

func _verify_nullable_boolean_collections(script: Script, resource: Resource, rows: PackedStringArray) -> void:
	var initial_list: Array = script.get_property_default_value("optionalBooleans")
	var initial_names: Dictionary = script.get_property_default_value("optionalNamedBooleans")
	var initial_indices: Dictionary = script.get_property_default_value("optionalIndexedBooleans")
	var defaults: bool = initial_list == [null, false, true] and not initial_list.is_typed() \
		and initial_names == {"unset": null, "off": false} and initial_names.has("unset") \
		and initial_names.get_typed_key_builtin() == TYPE_STRING and not initial_names.is_typed_value() \
		and initial_indices.is_empty() and initial_indices.get_typed_key_builtin() == TYPE_INT and not initial_indices.is_typed_value()
	var expected_hints := {
		"optionalBooleans": [TYPE_ARRAY, PROPERTY_HINT_NONE, ""],
		"optionalNamedBooleans": [TYPE_DICTIONARY, PROPERTY_HINT_DICTIONARY_TYPE, "String;Variant"],
		"optionalIndexedBooleans": [TYPE_DICTIONARY, PROPERTY_HINT_DICTIONARY_TYPE, "int;Variant"],
	}
	var count := 0
	for meta in resource.get_property_list():
		if expected_hints.get(str(meta.name)) == [meta.type, meta.hint, meta.hint_string] \
				and (int(meta.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE \
				and not rows.has(str(meta.name)):
			count += 1
	var storage := count == expected_hints.size()
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var values: Array[Variant] = [null, false, true, null]
	var names: Dictionary[String, Variant] = {"unset": null, "off": false, "on": true}
	var indices: Dictionary[int, Variant] = {low: null, high: false, 0: true}
	resource.set("optionalBooleans", values)
	resource.set("optionalNamedBooleans", names)
	resource.set("optionalIndexedBooleans", indices)
	var path := "user://p5-253-nullable-boolean-editor-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = loaded != null and loaded.get("optionalBooleans") == values \
		and loaded.get("optionalNamedBooleans") == names and loaded.get("optionalIndexedBooleans") == indices
	var cleaned := DirAccess.remove_absolute(path) == OK
	print("EDITOR_NULLABLE_BOOLEAN_COLLECTIONS defaults=", defaults, " storage_only=", storage,
		" persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and storage and persisted and cleaned,
		"editor lost nullable Boolean defaults, stock storage metadata or false/NIL values")

func _verify_nullable_string_collections(script: Script, resource: Resource, rows: PackedStringArray) -> void:
	var text := "猫\n🎮"
	var initial_list: Array = script.get_property_default_value("optionalStrings")
	var initial_names: Dictionary = script.get_property_default_value("optionalNamedStrings")
	var initial_indices: Dictionary = script.get_property_default_value("optionalIndexedStrings")
	var defaults: bool = initial_list == [null, "", text] and not initial_list.is_typed() \
		and initial_names == {"unset": null, "empty": ""} and initial_names.has("unset") and not initial_names.has("missing") \
		and initial_names.get_typed_key_builtin() == TYPE_STRING and not initial_names.is_typed_value() \
		and initial_indices.is_empty() and initial_indices.get_typed_key_builtin() == TYPE_INT and not initial_indices.is_typed_value()
	var expected_hints := {
		"optionalStrings": [TYPE_ARRAY, PROPERTY_HINT_NONE, ""],
		"optionalNamedStrings": [TYPE_DICTIONARY, PROPERTY_HINT_DICTIONARY_TYPE, "String;Variant"],
		"optionalIndexedStrings": [TYPE_DICTIONARY, PROPERTY_HINT_DICTIONARY_TYPE, "int;Variant"],
	}
	var count := 0
	for meta in resource.get_property_list():
		if expected_hints.get(str(meta.name)) == [meta.type, meta.hint, meta.hint_string] \
				and (int(meta.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE \
				and not rows.has(str(meta.name)):
			count += 1
	var storage := count == expected_hints.size()
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var values: Array[Variant] = [null, "", text, null]
	var names: Dictionary[String, Variant] = {"unset": null, "empty": "", "text": text}
	var indices: Dictionary[int, Variant] = {low: null, high: "", 0: text}
	resource.set("optionalStrings", values)
	resource.set("optionalNamedStrings", names)
	resource.set("optionalIndexedStrings", indices)
	var path := "user://p5-254-nullable-string-editor-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = loaded != null and loaded.get("optionalStrings") == values \
		and loaded.get("optionalNamedStrings") == names and loaded.get("optionalIndexedStrings") == indices
	var cleaned := DirAccess.remove_absolute(path) == OK
	print("EDITOR_NULLABLE_STRING_COLLECTIONS defaults=", defaults, " storage_only=", storage,
		" persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and storage and persisted and cleaned,
		"editor lost nullable String defaults, stock metadata or empty/Unicode/NIL values")

func _verify_nullable_string_name_collections(script: Script, resource: Resource, rows: PackedStringArray) -> void:
	var label := &"猫🎮"
	var initial_list: Array = script.get_property_default_value("optionalStringNames")
	var initial_names: Dictionary = script.get_property_default_value("optionalNamedStringNames")
	var initial_indices: Dictionary = script.get_property_default_value("optionalIndexedStringNames")
	var defaults: bool = initial_list == [null, &"", label] and not initial_list.is_typed() \
		and typeof(initial_list[1]) == TYPE_STRING_NAME and initial_names == {"unset": null, "empty": &""} \
		and initial_names.has("unset") and not initial_names.has("missing") and typeof(initial_names["empty"]) == TYPE_STRING_NAME \
		and initial_names.get_typed_key_builtin() == TYPE_STRING and not initial_names.is_typed_value() \
		and initial_indices.is_empty() and initial_indices.get_typed_key_builtin() == TYPE_INT and not initial_indices.is_typed_value()
	var expected_hints := {
		"optionalStringNames": [TYPE_ARRAY, PROPERTY_HINT_NONE, ""],
		"optionalNamedStringNames": [TYPE_DICTIONARY, PROPERTY_HINT_DICTIONARY_TYPE, "String;Variant"],
		"optionalIndexedStringNames": [TYPE_DICTIONARY, PROPERTY_HINT_DICTIONARY_TYPE, "int;Variant"],
	}
	var count := 0
	for meta in resource.get_property_list():
		if expected_hints.get(str(meta.name)) == [meta.type, meta.hint, meta.hint_string] \
				and (int(meta.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE \
				and not rows.has(str(meta.name)):
			count += 1
	var storage := count == expected_hints.size()
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var values: Array[Variant] = [null, &"", label, null]
	var names: Dictionary[String, Variant] = {"unset": null, "empty": &"", "name": label}
	var indices: Dictionary[int, Variant] = {low: null, high: &"", 0: label}
	resource.set("optionalStringNames", values)
	resource.set("optionalNamedStringNames", names)
	resource.set("optionalIndexedStringNames", indices)
	var path := "user://p5-255-nullable-string-name-editor-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = loaded != null and loaded.get("optionalStringNames") == values \
		and loaded.get("optionalNamedStringNames") == names and loaded.get("optionalIndexedStringNames") == indices \
		and typeof(loaded.get("optionalStringNames")[1]) == TYPE_STRING_NAME \
		and typeof(loaded.get("optionalNamedStringNames")["empty"]) == TYPE_STRING_NAME \
		and typeof(loaded.get("optionalIndexedStringNames")[high]) == TYPE_STRING_NAME
	var cleaned := DirAccess.remove_absolute(path) == OK
	print("EDITOR_NULLABLE_STRING_NAME_COLLECTIONS defaults=", defaults, " storage_only=", storage,
		" persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and storage and persisted and cleaned,
		"editor lost nullable StringName types, stock metadata or empty/Unicode/NIL values")

func _verify_nullable_node_path_collections(script: Script, resource: Resource, rows: PackedStringArray) -> void:
	var label := ^"/猫/🎮:属性"
	var initial_list: Array = script.get_property_default_value("optionalNodePaths")
	var initial_names: Dictionary = script.get_property_default_value("optionalNamedNodePaths")
	var initial_indices: Dictionary = script.get_property_default_value("optionalIndexedNodePaths")
	var defaults: bool = initial_list == [null, ^"", label] and not initial_list.is_typed() \
		and typeof(initial_list[1]) == TYPE_NODE_PATH and initial_names == {"unset": null, "empty": ^""} \
		and initial_names.has("unset") and not initial_names.has("missing") and typeof(initial_names["empty"]) == TYPE_NODE_PATH \
		and initial_names.get_typed_key_builtin() == TYPE_STRING and not initial_names.is_typed_value() \
		and initial_indices.is_empty() and initial_indices.get_typed_key_builtin() == TYPE_INT and not initial_indices.is_typed_value()
	var expected_hints := {
		"optionalNodePaths": [TYPE_ARRAY, PROPERTY_HINT_NONE, ""],
		"optionalNamedNodePaths": [TYPE_DICTIONARY, PROPERTY_HINT_DICTIONARY_TYPE, "String;Variant"],
		"optionalIndexedNodePaths": [TYPE_DICTIONARY, PROPERTY_HINT_DICTIONARY_TYPE, "int;Variant"],
	}
	var count := 0
	for meta in resource.get_property_list():
		if expected_hints.get(str(meta.name)) == [meta.type, meta.hint, meta.hint_string] \
				and (int(meta.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE \
				and not rows.has(str(meta.name)):
			count += 1
	var storage := count == expected_hints.size()
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var values: Array[Variant] = [null, ^"", label, ^"/"]
	var names: Dictionary[String, Variant] = {"unset": null, "empty": ^"", "name": label}
	var indices: Dictionary[int, Variant] = {low: null, high: ^"", 0: label}
	resource.set("optionalNodePaths", values)
	resource.set("optionalNamedNodePaths", names)
	resource.set("optionalIndexedNodePaths", indices)
	var path := "user://p5-259-nullable-node-path-editor-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = loaded != null and loaded.get("optionalNodePaths") == values \
		and loaded.get("optionalNamedNodePaths") == names and loaded.get("optionalIndexedNodePaths") == indices \
		and typeof(loaded.get("optionalNodePaths")[1]) == TYPE_NODE_PATH \
		and typeof(loaded.get("optionalNamedNodePaths")["empty"]) == TYPE_NODE_PATH \
		and typeof(loaded.get("optionalIndexedNodePaths")[high]) == TYPE_NODE_PATH
	var cleaned := DirAccess.remove_absolute(path) == OK
	print("EDITOR_NULLABLE_NODE_PATH_COLLECTIONS defaults=", defaults, " storage_only=", storage,
		" persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and storage and persisted and cleaned,
		"editor lost nullable NodePath types, stock metadata or empty/root/Unicode/subname/NIL values")

func _verify_nullable_vector2_collections(script: Script, resource: Resource, rows: PackedStringArray) -> void:
	var label := Vector2(-1.25, 2.5)
	var initial_list: Array = script.get_property_default_value("optionalVector2s")
	var initial_names: Dictionary = script.get_property_default_value("optionalNamedVector2s")
	var initial_indices: Dictionary = script.get_property_default_value("optionalIndexedVector2s")
	var defaults: bool = initial_list == [null, Vector2.ZERO, label] and not initial_list.is_typed() \
		and typeof(initial_list[1]) == TYPE_VECTOR2 and initial_names == {"unset": null, "empty": Vector2.ZERO} \
		and initial_names.has("unset") and not initial_names.has("missing") and typeof(initial_names["empty"]) == TYPE_VECTOR2 \
		and initial_names.get_typed_key_builtin() == TYPE_STRING and not initial_names.is_typed_value() \
		and initial_indices.is_empty() and initial_indices.get_typed_key_builtin() == TYPE_INT and not initial_indices.is_typed_value()
	var expected_hints := {
		"optionalVector2s": [TYPE_ARRAY, PROPERTY_HINT_NONE, ""],
		"optionalNamedVector2s": [TYPE_DICTIONARY, PROPERTY_HINT_DICTIONARY_TYPE, "String;Variant"],
		"optionalIndexedVector2s": [TYPE_DICTIONARY, PROPERTY_HINT_DICTIONARY_TYPE, "int;Variant"],
	}
	var count := 0
	for meta in resource.get_property_list():
		if expected_hints.get(str(meta.name)) == [meta.type, meta.hint, meta.hint_string] \
				and (int(meta.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE \
				and not rows.has(str(meta.name)):
			count += 1
	var storage := count == expected_hints.size()
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var values: Array[Variant] = [null, Vector2.ZERO, label, Vector2(8.5, -0.25)]
	var names: Dictionary[String, Variant] = {"unset": null, "empty": Vector2.ZERO, "name": label}
	var indices: Dictionary[int, Variant] = {low: null, high: Vector2.ZERO, 0: label}
	resource.set("optionalVector2s", values)
	resource.set("optionalNamedVector2s", names)
	resource.set("optionalIndexedVector2s", indices)
	var path := "user://p5-260-nullable-vector2-editor-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = loaded != null and loaded.get("optionalVector2s") == values \
		and loaded.get("optionalNamedVector2s") == names and loaded.get("optionalIndexedVector2s") == indices \
		and typeof(loaded.get("optionalVector2s")[1]) == TYPE_VECTOR2 \
		and typeof(loaded.get("optionalNamedVector2s")["empty"]) == TYPE_VECTOR2 \
		and typeof(loaded.get("optionalIndexedVector2s")[high]) == TYPE_VECTOR2
	var cleaned := DirAccess.remove_absolute(path) == OK
	print("EDITOR_NULLABLE_VECTOR2_COLLECTIONS defaults=", defaults, " storage_only=", storage,
		" persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and storage and persisted and cleaned,
		"editor lost nullable Vector2 types, stock metadata or zero/nonzero/NIL values")

func _verify_nullable_vector2i_collections(script: Script, resource: Resource, rows: PackedStringArray) -> void:
	var label := Vector2i(-2147483648, 2147483647)
	var initial_list: Array = script.get_property_default_value("optionalVector2is")
	var initial_names: Dictionary = script.get_property_default_value("optionalNamedVector2is")
	var initial_indices: Dictionary = script.get_property_default_value("optionalIndexedVector2is")
	var defaults: bool = initial_list == [null, Vector2i.ZERO, label] and not initial_list.is_typed() \
		and typeof(initial_list[1]) == TYPE_VECTOR2I and initial_names == {"unset": null, "empty": Vector2i.ZERO} \
		and initial_names.has("unset") and not initial_names.has("missing") and typeof(initial_names["empty"]) == TYPE_VECTOR2I \
		and initial_names.get_typed_key_builtin() == TYPE_STRING and not initial_names.is_typed_value() \
		and initial_indices.is_empty() and initial_indices.get_typed_key_builtin() == TYPE_INT and not initial_indices.is_typed_value()
	var expected_hints := {
		"optionalVector2is": [TYPE_ARRAY, PROPERTY_HINT_NONE, ""],
		"optionalNamedVector2is": [TYPE_DICTIONARY, PROPERTY_HINT_DICTIONARY_TYPE, "String;Variant"],
		"optionalIndexedVector2is": [TYPE_DICTIONARY, PROPERTY_HINT_DICTIONARY_TYPE, "int;Variant"],
	}
	var count := 0
	for meta in resource.get_property_list():
		if expected_hints.get(str(meta.name)) == [meta.type, meta.hint, meta.hint_string] \
				and (int(meta.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE \
				and not rows.has(str(meta.name)):
			count += 1
	var storage := count == expected_hints.size()
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var values: Array[Variant] = [null, Vector2i.ZERO, label, Vector2i(2147483647, -2147483648)]
	var names: Dictionary[String, Variant] = {"unset": null, "empty": Vector2i.ZERO, "name": label}
	var indices: Dictionary[int, Variant] = {low: null, high: Vector2i.ZERO, 0: label}
	resource.set("optionalVector2is", values)
	resource.set("optionalNamedVector2is", names)
	resource.set("optionalIndexedVector2is", indices)
	var path := "user://p5-261-nullable-vector2i-editor-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = loaded != null and loaded.get("optionalVector2is") == values \
		and loaded.get("optionalNamedVector2is") == names and loaded.get("optionalIndexedVector2is") == indices \
		and typeof(loaded.get("optionalVector2is")[1]) == TYPE_VECTOR2I \
		and typeof(loaded.get("optionalNamedVector2is")["empty"]) == TYPE_VECTOR2I \
		and typeof(loaded.get("optionalIndexedVector2is")[high]) == TYPE_VECTOR2I
	var cleaned := DirAccess.remove_absolute(path) == OK
	print("EDITOR_NULLABLE_VECTOR2I_COLLECTIONS defaults=", defaults, " storage_only=", storage,
		" persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and storage and persisted and cleaned,
		"editor lost nullable Vector2i types, stock metadata or zero/nonzero/NIL values")

func _verify_bounded_long_row_storage(script: Script, resource: Resource, rows: PackedStringArray) -> void:
	var first: Array = script.get_property_default_value("longRowStorage")
	var expected := [[-17, 9223372036854775807], []]
	var defaults: bool = (first == expected and first.get_typed_builtin() == TYPE_ARRAY
		and first[0].get_typed_builtin() == TYPE_INT and first[1].get_typed_builtin() == TYPE_INT)
	first[0][0] = 99
	defaults = defaults and script.get_property_default_value("longRowStorage") == expected
	var storage := false
	for meta in resource.get_property_list():
		if meta.name == &"longRowStorage":
			storage = (meta.type == TYPE_ARRAY and meta.hint == PROPERTY_HINT_NONE
				and (int(meta.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE
				and not rows.has("longRowStorage"))
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var row: Array[int] = [low, high]
	var empty_row: Array[int] = []
	var values: Array[Array] = [row, empty_row]
	resource.set("longRowStorage", values)
	var path := "user://p5-265-bounded-long-row-editor-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var from_disk: Variant = loaded.get("longRowStorage") if loaded != null else null
	var persisted: bool = (from_disk == values and from_disk.get_typed_builtin() == TYPE_ARRAY
		and from_disk[0].get_typed_builtin() == TYPE_INT and from_disk[1].get_typed_builtin() == TYPE_INT)
	var cleaned := DirAccess.remove_absolute(path) == OK
	print("EDITOR_BOUNDED_LONG_ROW_STORAGE defaults=", defaults, " storage_only=", storage,
		" persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and storage and persisted and cleaned, "editor lost Long row types or storage-only semantics")

func _verify_bounded_nullable_long_row_storage(script: Script, resource: Resource, rows: PackedStringArray) -> void:
	var name := &"nullableLongRowStorage"
	var first: Variant = script.get_property_default_value(name)
	var expected := [[-17, null, 9223372036854775807], []]
	var defaults: bool = (first is Array and first == expected and first.get_typed_builtin() == TYPE_ARRAY
		and first[0].get_typed_builtin() == TYPE_NIL and first[1].get_typed_builtin() == TYPE_NIL)
	if defaults:
		first[0][1] = 99
		defaults = script.get_property_default_value(name) == expected
	var storage := false
	for meta in resource.get_property_list():
		if meta.name == name:
			storage = (meta.type == TYPE_ARRAY and meta.hint == PROPERTY_HINT_NONE
				and (int(meta.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE
				and not rows.has(name))
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var values: Array[Array] = [[low, null, high], []]
	resource.set(name, values)
	var path := "user://p5-269-bounded-nullable-long-row-editor-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var from_disk: Variant = loaded.get(name) if loaded != null else null
	var persisted: bool = (from_disk is Array and from_disk == values and from_disk.get_typed_builtin() == TYPE_ARRAY
		and from_disk[0].get_typed_builtin() == TYPE_NIL and from_disk[1].get_typed_builtin() == TYPE_NIL
		and typeof(from_disk[0][0]) == TYPE_INT and typeof(from_disk[0][1]) == TYPE_NIL)
	var cleaned := saved and DirAccess.remove_absolute(path) == OK
	print("EDITOR_BOUNDED_NULLABLE_LONG_ROW_STORAGE defaults=", defaults, " storage_only=", storage,
		" persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and storage and persisted and cleaned, "editor lost nullable Long row types or storage-only semantics")

func _verify_bounded_nullable_string_row_storage(script: Script, resource: Resource, rows: PackedStringArray) -> void:
	var name := &"nullableStringRowStorage"
	var first: Variant = script.get_property_default_value(name)
	var expected := [["行🎮", null, ""], []]
	var defaults: bool = (first is Array and first == expected and first.get_typed_builtin() == TYPE_ARRAY
		and first[0].get_typed_builtin() == TYPE_NIL and first[1].get_typed_builtin() == TYPE_NIL)
	if defaults:
		first[0][1] = "changed"
		defaults = script.get_property_default_value(name) == expected
	var storage := false
	for meta in resource.get_property_list():
		if meta.name == name:
			storage = (meta.type == TYPE_ARRAY and meta.hint == PROPERTY_HINT_NONE
				and (int(meta.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE
				and not rows.has(name))
	var left := "行🎮\nfirst"
	var right := ""
	var values: Array[Array] = [[left, null, right], []]
	resource.set(name, values)
	var path := "user://p5-272-bounded-nullable-string-row-editor-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var from_disk: Variant = loaded.get(name) if loaded != null else null
	var persisted: bool = (from_disk is Array and from_disk == values and from_disk.get_typed_builtin() == TYPE_ARRAY
		and from_disk[0].get_typed_builtin() == TYPE_NIL and from_disk[1].get_typed_builtin() == TYPE_NIL
		and typeof(from_disk[0][0]) == TYPE_STRING and typeof(from_disk[0][1]) == TYPE_NIL)
	var cleaned := saved and DirAccess.remove_absolute(path) == OK
	print("EDITOR_BOUNDED_NULLABLE_STRING_ROW_STORAGE defaults=", defaults, " storage_only=", storage,
		" persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and storage and persisted and cleaned, "editor lost nullable Long row types or storage-only semantics")

func _verify_bounded_nullable_boolean_row_storage(script: Script, resource: Resource, rows: PackedStringArray) -> void:
	var name := &"nullableBooleanRowStorage"
	var first: Variant = script.get_property_default_value(name)
	var expected := [[true, null, false], []]
	var defaults: bool = (first is Array and first == expected and first.get_typed_builtin() == TYPE_ARRAY
		and first[0].get_typed_builtin() == TYPE_NIL and first[1].get_typed_builtin() == TYPE_NIL)
	if defaults:
		first[0][1] = false
		defaults = script.get_property_default_value(name) == expected
	var storage := false
	for meta in resource.get_property_list():
		if meta.name == name:
			storage = (meta.type == TYPE_ARRAY and meta.hint == PROPERTY_HINT_NONE
				and (int(meta.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE
				and not rows.has(name))
	var left := false
	var right := true
	var values: Array[Array] = [[left, null, right], []]
	resource.set(name, values)
	var path := "user://p5-273-bounded-nullable-boolean-row-editor-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var from_disk: Variant = loaded.get(name) if loaded != null else null
	var persisted: bool = (from_disk is Array and from_disk == values and from_disk.get_typed_builtin() == TYPE_ARRAY
		and from_disk[0].get_typed_builtin() == TYPE_NIL and from_disk[1].get_typed_builtin() == TYPE_NIL
		and typeof(from_disk[0][0]) == TYPE_BOOL and typeof(from_disk[0][1]) == TYPE_NIL)
	var cleaned := saved and DirAccess.remove_absolute(path) == OK
	print("EDITOR_BOUNDED_NULLABLE_BOOLEAN_ROW_STORAGE defaults=", defaults, " storage_only=", storage,
		" persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and storage and persisted and cleaned, "editor lost nullable Boolean row types or storage-only semantics")

func _verify_bounded_nullable_long_row_map_storage(script: Script, resource: Resource, rows: PackedStringArray) -> void:
	var name := &"namedNullableLongRowStorage"
	var first: Variant = script.get_property_default_value(name)
	var expected := {"行🎮": [-17, null, 9223372036854775807], "": []}
	var defaults: bool = (first is Dictionary and first == expected and first.get_typed_key_builtin() == TYPE_STRING
		and first.get_typed_value_builtin() == TYPE_ARRAY and first["行🎮"].get_typed_builtin() == TYPE_NIL)
	if defaults:
		first["行🎮"][1] = 99
		defaults = script.get_property_default_value(name) == expected
	var storage := false
	for meta in resource.get_property_list():
		if meta.name == name:
			storage = (meta.type == TYPE_DICTIONARY and meta.hint == PROPERTY_HINT_DICTIONARY_TYPE
				and meta.hint_string == "String;Array"
				and (int(meta.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE
				and not rows.has(name))
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var values: Dictionary[String, Array] = {"行🎮": [low, null, high], "": []}
	resource.set(name, values)
	var path := "user://p5-270-bounded-nullable-long-row-map-editor-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var from_disk: Variant = loaded.get(name) if loaded != null else null
	var persisted: bool = (from_disk is Dictionary and from_disk == values
		and from_disk.get_typed_key_builtin() == TYPE_STRING and from_disk.get_typed_value_builtin() == TYPE_ARRAY
		and from_disk["行🎮"].get_typed_builtin() == TYPE_NIL and from_disk[""].get_typed_builtin() == TYPE_NIL
		and typeof(from_disk["行🎮"][0]) == TYPE_INT and typeof(from_disk["行🎮"][1]) == TYPE_NIL)
	var cleaned := saved and DirAccess.remove_absolute(path) == OK
	print("EDITOR_BOUNDED_NULLABLE_LONG_ROW_MAP_STORAGE defaults=", defaults, " storage_only=", storage,
		" persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and storage and persisted and cleaned, "editor lost nullable Long row map types or storage-only semantics")

func _verify_bounded_int_key_nullable_long_row_map_storage(script: Script, resource: Resource, rows: PackedStringArray) -> void:
	var name := &"indexedNullableLongRowStorage"
	var first: Variant = script.get_property_default_value(name)
	var expected := {-17: [-17, null, 9223372036854775807], 0: []}
	var defaults: bool = (first is Dictionary and first == expected and first.get_typed_key_builtin() == TYPE_INT
		and first.get_typed_value_builtin() == TYPE_ARRAY and first[-17].get_typed_builtin() == TYPE_NIL)
	if defaults:
		first[-17][1] = 99
		defaults = script.get_property_default_value(name) == expected
	var storage := false
	for meta in resource.get_property_list():
		if meta.name == name:
			storage = (meta.type == TYPE_DICTIONARY and meta.hint == PROPERTY_HINT_DICTIONARY_TYPE
				and meta.hint_string == "int;Array"
				and (int(meta.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE
				and not rows.has(name))
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var values: Dictionary[int, Array] = {low: [low, null, high], high: [], 9007199254740992: [null], 9007199254740993: [0]}
	resource.set(name, values)
	var path := "user://p5-271-bounded-int-key-nullable-long-row-map-editor-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var from_disk: Variant = loaded.get(name) if loaded != null else null
	var persisted: bool = (from_disk is Dictionary and from_disk == values
		and from_disk.get_typed_key_builtin() == TYPE_INT and from_disk.get_typed_value_builtin() == TYPE_ARRAY
		and from_disk[low].get_typed_builtin() == TYPE_NIL and from_disk[high].get_typed_builtin() == TYPE_NIL
		and typeof(from_disk[low][0]) == TYPE_INT and typeof(from_disk[low][1]) == TYPE_NIL)
	var cleaned := saved and DirAccess.remove_absolute(path) == OK
	print("EDITOR_BOUNDED_INT_KEY_NULLABLE_LONG_ROW_MAP_STORAGE defaults=", defaults, " storage_only=", storage,
		" persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and storage and persisted and cleaned, "editor lost nullable Long row map types or storage-only semantics")

func _verify_bounded_named_long_row_storage(script: Script, resource: Resource, rows: PackedStringArray) -> void:
	var first: Dictionary = script.get_property_default_value("namedLongRowStorage")
	var expected := {"行🎮": [-17, 9223372036854775807], "": []}
	var defaults: bool = (first == expected and first.get_typed_key_builtin() == TYPE_STRING
		and first.get_typed_value_builtin() == TYPE_ARRAY and first["行🎮"].get_typed_builtin() == TYPE_INT
		and first[""].get_typed_builtin() == TYPE_INT)
	first["行🎮"][0] = 99
	defaults = defaults and script.get_property_default_value("namedLongRowStorage") == expected
	var storage := false
	for meta in resource.get_property_list():
		if meta.name == &"namedLongRowStorage":
			storage = (meta.type == TYPE_DICTIONARY and meta.hint == PROPERTY_HINT_DICTIONARY_TYPE
				and meta.hint_string == "String;Array"
				and (int(meta.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE
				and not rows.has("namedLongRowStorage"))
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var row: Array[int] = [low, high]
	var empty_row: Array[int] = []
	var values: Dictionary[String, Array] = {"行🎮": row, "": empty_row}
	resource.set("namedLongRowStorage", values)
	var path := "user://p5-266-bounded-named-long-row-editor-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var from_disk: Variant = loaded.get("namedLongRowStorage") if loaded != null else null
	var persisted: bool = (from_disk == values and from_disk.get_typed_key_builtin() == TYPE_STRING
		and from_disk.get_typed_value_builtin() == TYPE_ARRAY and from_disk["行🎮"].get_typed_builtin() == TYPE_INT
		and from_disk[""].get_typed_builtin() == TYPE_INT)
	var cleaned := DirAccess.remove_absolute(path) == OK
	print("EDITOR_BOUNDED_NAMED_LONG_ROW_STORAGE defaults=", defaults, " storage_only=", storage,
		" persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and storage and persisted and cleaned, "editor lost String-keyed row types or storage-only semantics")

func _verify_bounded_int_key_long_row_storage(script: Script, resource: Resource, rows: PackedStringArray) -> void:
	var first: Dictionary = script.get_property_default_value("indexedLongRowStorage")
	var expected := {-17: [-17, 9223372036854775807], 0: []}
	var defaults: bool = (first == expected and first.get_typed_key_builtin() == TYPE_INT
		and first.get_typed_value_builtin() == TYPE_ARRAY and first[-17].get_typed_builtin() == TYPE_INT
		and first[0].get_typed_builtin() == TYPE_INT)
	first[-17][0] = 99
	defaults = defaults and script.get_property_default_value("indexedLongRowStorage") == expected
	var storage := false
	for meta in resource.get_property_list():
		if meta.name == &"indexedLongRowStorage":
			storage = (meta.type == TYPE_DICTIONARY and meta.hint == PROPERTY_HINT_DICTIONARY_TYPE
				and meta.hint_string == "int;Array"
				and (int(meta.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE
				and not rows.has("indexedLongRowStorage"))
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var adjacent := 9007199254740992
	var row: Array[int] = [low, high]
	var empty_row: Array[int] = []
	var values: Dictionary[int, Array] = {low: empty_row, high: row, adjacent: row, adjacent + 1: empty_row}
	resource.set("indexedLongRowStorage", values)
	var path := "user://p5-267-bounded-int-key-long-row-editor-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var from_disk: Variant = loaded.get("indexedLongRowStorage") if loaded != null else null
	var persisted: bool = (from_disk == values and from_disk.get_typed_key_builtin() == TYPE_INT
		and from_disk.get_typed_value_builtin() == TYPE_ARRAY and from_disk[adjacent].get_typed_builtin() == TYPE_INT
		and from_disk[adjacent + 1].get_typed_builtin() == TYPE_INT)
	var cleaned := DirAccess.remove_absolute(path) == OK
	print("EDITOR_BOUNDED_INT_KEY_LONG_ROW_STORAGE defaults=", defaults, " storage_only=", storage,
		" persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and storage and persisted and cleaned, "editor lost Int64-keyed row types or storage-only semantics")

func _verify_nullable_narrow_int_collections(script: Script, resource: Resource, rows: PackedStringArray) -> void:
	var low := -2147483648
	var high := 2147483647
	var initial_list: Array = script.get_property_default_value("optionalInts")
	var initial_names: Dictionary = script.get_property_default_value("optionalNamedInts")
	var initial_indices: Dictionary = script.get_property_default_value("optionalIndexedInts")
	var defaults: bool = initial_list == [null, low, high] and not initial_list.is_typed() \
		and initial_names == {"unset": null, "max": high} and initial_names.has("unset") \
		and initial_names.get_typed_key_builtin() == TYPE_STRING and not initial_names.is_typed_value() \
		and initial_indices.is_empty() and initial_indices.get_typed_key_builtin() == TYPE_INT and not initial_indices.is_typed_value()
	var expected_hints := {
		"optionalInts": [TYPE_ARRAY, PROPERTY_HINT_NONE, ""],
		"optionalNamedInts": [TYPE_DICTIONARY, PROPERTY_HINT_DICTIONARY_TYPE, "String;Variant"],
		"optionalIndexedInts": [TYPE_DICTIONARY, PROPERTY_HINT_DICTIONARY_TYPE, "int;Variant"],
	}
	var count := 0
	for meta in resource.get_property_list():
		if expected_hints.get(str(meta.name)) == [meta.type, meta.hint, meta.hint_string] \
				and (int(meta.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE \
				and not rows.has(str(meta.name)):
			count += 1
	var storage := count == expected_hints.size()
	var min_key := -9223372036854775807 - 1
	var max_key := 9223372036854775807
	var values: Array[Variant] = [null, high, low, null]
	var names: Dictionary[String, Variant] = {"unset": null, "min": low, "max": high}
	var indices: Dictionary[int, Variant] = {min_key: null, max_key: low, 0: high}
	resource.set("optionalInts", values)
	resource.set("optionalNamedInts", names)
	resource.set("optionalIndexedInts", indices)
	var path := "user://p5-256-nullable-narrow-int-editor-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = loaded != null and loaded.get("optionalInts") == values \
		and loaded.get("optionalNamedInts") == names and loaded.get("optionalIndexedInts") == indices
	var cleaned := DirAccess.remove_absolute(path) == OK
	print("EDITOR_NULLABLE_NARROW_INT_COLLECTIONS defaults=", defaults, " storage_only=", storage,
		" persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and storage and persisted and cleaned,
		"editor lost nullable narrow Int defaults, storage metadata or exact signed bounds")

func _verify_nullable_narrow_integer_collections(script: Script, resource: Resource, rows: PackedStringArray, prefix: String, low: int, high: int) -> void:
	var kind := prefix.to_lower()
	var list_property := "optional%ss" % prefix
	var named_property := "optionalNamed%ss" % prefix
	var indexed_property := "optionalIndexed%ss" % prefix
	var initial_list: Array = script.get_property_default_value(list_property)
	var initial_names: Dictionary = script.get_property_default_value(named_property)
	var initial_indices: Dictionary = script.get_property_default_value(indexed_property)
	var defaults: bool = initial_list == [null, low, high] and not initial_list.is_typed() \
		and initial_names == {"unset": null, "max": high} and initial_names.has("unset") \
		and initial_names.get_typed_key_builtin() == TYPE_STRING and not initial_names.is_typed_value() \
		and initial_indices.is_empty() and initial_indices.get_typed_key_builtin() == TYPE_INT and not initial_indices.is_typed_value()
	var expected_hints := {
		list_property: [TYPE_ARRAY, PROPERTY_HINT_NONE, ""],
		named_property: [TYPE_DICTIONARY, PROPERTY_HINT_DICTIONARY_TYPE, "String;Variant"],
		indexed_property: [TYPE_DICTIONARY, PROPERTY_HINT_DICTIONARY_TYPE, "int;Variant"],
	}
	var count := 0
	for meta in resource.get_property_list():
		if expected_hints.get(str(meta.name)) == [meta.type, meta.hint, meta.hint_string] \
				and (int(meta.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE \
				and not rows.has(str(meta.name)):
			count += 1
	var storage := count == expected_hints.size()
	var min_key := -9223372036854775807 - 1
	var max_key := 9223372036854775807
	var values: Array[Variant] = [null, high, low, null]
	var names: Dictionary[String, Variant] = {"unset": null, "min": low, "max": high}
	var indices: Dictionary[int, Variant] = {min_key: null, max_key: low, 0: high}
	resource.set(list_property, values)
	resource.set(named_property, names)
	resource.set(indexed_property, indices)
	var path := "user://p5-258-nullable-%s-editor-%d.tres" % [kind, OS.get_process_id()]
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = loaded != null and loaded.get(list_property) == values \
		and loaded.get(named_property) == names and loaded.get(indexed_property) == indices
	var cleaned := DirAccess.remove_absolute(path) == OK
	var marker := "EDITOR_NULLABLE_UNSIGNED_COLLECTIONS" if low == 0 else "EDITOR_NULLABLE_SMALL_SIGNED_COLLECTIONS"
	print(marker, " kind=", kind, " defaults=", defaults, " storage_only=", storage,
		" persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and storage and persisted and cleaned,
		"editor lost nullable %s defaults, storage metadata or exact integer bounds" % kind)

func _verify_container_literal_defaults() -> void:
	var script := load("res://scripts/container_exports.kt")
	var preview := Node2D.new()
	preview.set_script(script)
	var ratios: Array = script.get_property_default_value("ratios")
	var anchors: Dictionary = script.get_property_default_value("anchorsAt")
	var typed: bool = ratios == [-0.25, 0.5] and ratios.get_typed_builtin() == TYPE_FLOAT \
		and anchors == {"start": Vector2(4, 0)} and anchors.get_typed_key_builtin() == TYPE_STRING \
		and anchors.get_typed_value_builtin() == TYPE_VECTOR2
	var seeded: bool = preview.get("ratios") == ratios and preview.get("anchorsAt") == anchors
	var names: Array = script.get_property_default_value("namedSlots")
	var limits: Dictionary = script.get_property_default_value("unsignedLimits")
	var extra_typed: bool = names == [&"dock", &""] and names.get_typed_builtin() == TYPE_STRING_NAME \
		and limits == {"engine": 9223372036854775807} and limits.get_typed_key_builtin() == TYPE_STRING \
		and limits.get_typed_value_builtin() == TYPE_INT
	var extra_seeded: bool = preview.get("namedSlots") == names and preview.get("unsignedLimits") == limits
	print("EDITOR_CONTAINER_UNSIGNED_NAME_DEFAULTS typed=", extra_typed, " seeded=", extra_seeded)
	_check(extra_typed and extra_seeded, "editor placeholder did not seed typed unsigned or StringName containers")
	preview.free()
	print("EDITOR_CONTAINER_LITERAL_DEFAULTS typed=", typed, " seeded=", seeded)
	_check(typed and seeded, "editor placeholder did not seed typed scalar and math containers")

func _verify_exact_int64_inspector() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var initial := [9007199254740992, null]
	var expected := [9007199254740993, -9223372036854775807 - 1, null, 9223372036854775807]
	var name := &"exactIntegerList"
	var inspector := EditorInterface.get_inspector()
	EditorInterface.inspect_object(resource)
	await _until(func(): return _inspector_property("exactIntegerList") != null)
	var property := _inspector_property("exactIntegerList")
	var field := property.find_child("KotlinExactInt64List", true, false) as LineEdit if property != null else null
	var mounted: bool = field != null and field.text == "9007199254740992, null" and resource.get(name) == initial
	if not mounted:
		_check(false, "exact Int64 Inspector field did not mount with its signed decimal values")
		return
	var field_id := field.get_instance_id()
	var stock_hidden := not _property_rows(inspector).has("optionalLongs")
	var refused := true
	var too_many := PackedStringArray()
	too_many.resize(257)
	too_many.fill("0")
	for invalid in ["9223372036854775808", "-9223372036854775809", "1e3", "0,,1", "1,", ",".join(too_many), "0".repeat(8193)]:
		field.text_submitted.emit(invalid)
		refused = refused and resource.get(name) == initial
	field.text_submitted.emit("9007199254740993, -9223372036854775808, null, 9223372036854775807")
	var exact: bool = resource.get(name) == expected
	var manager := get_undo_redo()
	var history := manager.get_history_undo_redo(manager.get_object_history_id(resource))
	var undo := false
	var redo := false
	if history != null and history.has_undo():
		history.undo()
		undo = resource.get(name) == initial
		history.redo()
		redo = resource.get(name) == expected
	var path := "user://p5-278-exact-int64-inspector-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = loaded != null and loaded.get(name) == expected
	var deleted := saved and DirAccess.remove_absolute(path) == OK
	EditorInterface.inspect_object(null)
	await _frames(4)
	var cleaned := deleted and not is_instance_id_valid(field_id)
	print("EDITOR_EXACT_INT64_LIST mounted=", mounted, " stock_hidden=", stock_hidden, " exact=", exact, " refused=", refused,
		" undo=", undo, " redo=", redo, " persisted=", persisted, " cleaned=", cleaned)
	_check(mounted and stock_hidden and exact and refused and undo and redo and persisted and cleaned,
		"exact Int64 Inspector edit, refusal, undo/redo, persistence or cleanup failed")

func _verify_exact_int64_map_inspector() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var initial := {"wide": 9007199254740992, "unset": null}
	var special := "行🎮:,\"\\\nsecond"
	var expected := {"wide": 9007199254740993, special: -9223372036854775807 - 1, "": null, "max": 9223372036854775807}
	var name := &"exactIntegerMap"
	var inspector := EditorInterface.get_inspector()
	EditorInterface.inspect_object(resource)
	await _until(func(): return _inspector_property("exactIntegerMap") != null)
	var property := _inspector_property("exactIntegerMap")
	var field := property.find_child("KotlinExactInt64StringMap", true, false) as TextEdit if property != null else null
	var apply := property.find_child("KotlinApplyExactInt64StringMap", true, false) as Button if property != null else null
	var mounted: bool = (field != null and apply != null and field.text == "\"wide\": 9007199254740992\n\"unset\": null"
		and resource.get(name) == initial)
	if not mounted:
		_check(false, "exact Int64 map Inspector field did not mount with its quoted keys and signed decimals")
		return
	var field_id := field.get_instance_id()
	var stock_hidden := not _property_rows(inspector).has("optionalNamedLongs")
	var too_many := PackedStringArray()
	for index in range(257):
		too_many.append('"%d": 0' % index)
	var refused := true
	for invalid in ['"wide": 9223372036854775808', '"wide": -9223372036854775809', '"wide": 1e3',
			'"wide": 1\n"\\u0077ide": 2', '"unterminated: 1', '"wide": 1\nmissing: null',
			'"invalid\\x": 1', '"zero\\u0000": 1', "\n".join(too_many), "x".repeat(8193)]:
		field.text = invalid
		apply.pressed.emit()
		refused = refused and resource.get(name) == initial
	var exact_text := '"wide": 9007199254740993\n%s: -9223372036854775808\n"": null\n"max": 9223372036854775807' % JSON.stringify(special)
	field.text = exact_text
	apply.pressed.emit()
	var edited: Variant = resource.get(name)
	var exact: bool = (edited is Dictionary and edited == expected and edited.get_typed_key_builtin() == TYPE_STRING
		and edited.get_typed_value_builtin() == TYPE_NIL and typeof(edited[special]) == TYPE_INT)
	var manager := get_undo_redo()
	var history := manager.get_history_undo_redo(manager.get_object_history_id(resource))
	var undo := false
	var redo := false
	if history != null and history.has_undo():
		history.undo()
		undo = resource.get(name) == initial
		history.redo()
		redo = resource.get(name) == expected
	var path := "user://p5-279-exact-int64-map-inspector-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = loaded != null and loaded.get(name) == expected
	var deleted := saved and DirAccess.remove_absolute(path) == OK
	EditorInterface.inspect_object(null)
	await _frames(4)
	var cleaned := deleted and not is_instance_id_valid(field_id)
	print("EDITOR_EXACT_INT64_STRING_MAP mounted=", mounted, " stock_hidden=", stock_hidden, " exact=", exact,
		" refused=", refused, " undo=", undo, " redo=", redo, " persisted=", persisted, " cleaned=", cleaned)
	_check(mounted and stock_hidden and exact and refused and undo and redo and persisted and cleaned,
		"exact Int64 map Inspector edit, refusal, undo/redo, persistence or cleanup failed")

func _verify_nested_int64_map_inspector() -> void:
	await _frames(15)
	var script := load("res://scripts/kotlin_resource_lifecycle.kt") as Script
	var resource := Resource.new()
	resource.set_script(script)
	var adjacent := 9007199254740993
	var minimum := -9223372036854775807 - 1
	var maximum := 9223372036854775807
	var cases := [
		[&"exactIntegerGroups", false, true],
		[&"exactNamedIntegerGroups", false, false],
		[&"exactIndexedNullableIntegerGroups", true, true],
		[&"exactIndexedIntegerGroups", true, false],
		[&"exactUnsignedGroups", false, false, true],
		[&"exactNullableUnsignedGroups", false, true, true],
		[&"exactIndexedUnsignedGroups", true, false, true],
		[&"exactIndexedNullableUnsignedGroups", true, true, true],
		[&"exactUnsignedKeyGroups", true, false, true, true],
		[&"exactNullableUnsignedKeyGroups", true, true, true, true],
	]
	EditorInterface.inspect_object(resource)
	await _until(func(): return (_inspector_property("exactIntegerGroups") != null
		and _inspector_property("exactIndexedIntegerGroups") != null))
	var defaults := true
	var storage := true
	var mounted := true
	var exact := true
	var detached := true
	var refused := true
	var undone := true
	var redone := true
	var cleared := true
	var controls: Array[int] = []
	var saved_values := {}
	var manager := get_undo_redo()
	for fixture in cases:
		var name: StringName = fixture[0]
		var integer_keys: bool = fixture[1]
		var nullable: bool = fixture[2]
		var unsigned: bool = fixture.size() > 3
		var unsigned_outer: bool = fixture.size() > 4
		var initial_key: Variant = -1 if unsigned_outer else (adjacent if integer_keys else "wide")
		var empty_key: Variant = 0 if integer_keys else "empty"
		var initial_cell: Variant = null if nullable else 0
		var initial: Variant = resource.get(name)
		var initial_group := {-1: minimum, 0: initial_cell} if unsigned else {adjacent: -maximum, -7: initial_cell}
		defaults = (defaults and initial == {initial_key: initial_group, empty_key: {}}
			and script.get_property_default_value(name) == initial)
		var metadata := false
		for info in resource.get_property_list():
			if info.name == name:
				metadata = (int(info.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE
		storage = storage and metadata
		var widget := _inspector_property(str(name))
		var kind := ("" if nullable else "NonNull") + ("KeyGroupMap" if integer_keys else "GroupMap")
		var field := widget.find_child("KotlinExactInt64" + kind, true, false) as TextEdit if widget else null
		var apply := widget.find_child("KotlinApplyExactInt64" + kind, true, false) as Button if widget else null
		mounted = mounted and field != null and apply != null and field.text.contains("18446744073709551615" if unsigned else "9007199254740993")
		if field == null or apply == null:
			continue
		var group: Variant = (minimum if unsigned else adjacent - 1) if integer_keys else "名字:🎮"
		var outer_type := TYPE_INT if integer_keys else TYPE_STRING
		var cell_type := TYPE_NIL if nullable else TYPE_INT
		var group_text := String.num_uint64(group) if unsigned_outer else (str(group) if integer_keys else JSON.stringify(group))
		var empty_text := str(empty_key) if integer_keys else JSON.stringify(empty_key)
		controls.append(field.get_instance_id())
		var broken_rows := [
			group_text + ": {1: 2, 1: 3}",
			group_text + (": {1: 18446744073709551616}" if unsigned else ": {9007199254740993: 9223372036854775808}"),
			group_text + ": {1: false}",
			group_text + ": {}\n" + group_text + ": {}",
		]
		if not nullable:
			broken_rows.append(group_text + ": {1: null}")
		if unsigned:
			broken_rows.append(group_text + ": {-1: 2}")
			broken_rows.append(group_text + ": {18446744073709551616: 2}")
		if unsigned_outer:
			broken_rows.append("18446744073709551616: {}")
			broken_rows.append("-1: {}")
		elif integer_keys:
			broken_rows.append("9223372036854775808: {}")
		for broken in broken_rows:
			field.text = broken
			apply.pressed.emit()
			refused = refused and resource.get(name) == initial
		var expected_group := {minimum: -1, -1: minimum, 9007199254740993: initial_cell} if unsigned else {adjacent - 1: minimum, adjacent: maximum, -1: initial_cell}
		var expected := {group: expected_group, empty_key: {}}
		field.text = group_text + ": {9007199254740992: -9223372036854775808, 9007199254740993: 9223372036854775807, -1: " 			+ ("null" if nullable else "0") + "}\n" + empty_text + ": {}"
		if unsigned:
			field.text = group_text + ": {9223372036854775808: 18446744073709551615, 18446744073709551615: 9223372036854775808, 9007199254740993: " \
				+ ("null" if nullable else "0") + "}\n" + empty_text + ": {}"
		apply.pressed.emit()
		var written: Variant = resource.get(name)
		exact = (exact and written == expected and written.get_typed_key_builtin() == outer_type
			and written.get_typed_value_builtin() == TYPE_DICTIONARY
			and written[group].get_typed_key_builtin() == TYPE_INT and written[group].get_typed_value_builtin() == cell_type)
		var undo_redo := manager.get_history_undo_redo(manager.get_object_history_id(resource))
		if undo_redo != null and undo_redo.has_undo():
			undo_redo.undo()
			undone = undone and resource.get(name) == initial
			undo_redo.redo()
			redone = redone and resource.get(name) == expected
		else:
			undone = false
			redone = false
		field.text = group_text + ": {1: 4}"
		detached = detached and resource.get(name) == expected
		field.text = ""
		apply.pressed.emit()
		var empty: Variant = resource.get(name)
		cleared = (cleared and empty is Dictionary and empty.is_empty() and empty.get_typed_key_builtin() == outer_type
			and empty.get_typed_value_builtin() == TYPE_DICTIONARY)
		resource.set(name, expected)
		saved_values[name] = expected
	var mixed_count := 0
	for entry in resource.get_property_list():
		var name := str(entry.name)
		if not name.begins_with("group_"):
			continue
		mixed_count += 1
		var parts := name.split("_")
		var nullable := parts[4] == "nullable"
		var outer_key: Variant = "wide" if parts[1] == "string" else -1
		var group_text := '"wide"' if parts[1] == "string" else ("18446744073709551615" if parts[1] == "ulong" else "-1")
		var key_text := "18446744073709551615" if parts[2] == "ulong" else "-1"
		var cell_text := "18446744073709551615" if parts[3] == "ulong" else "-1"
		var initial := {outer_key: {-1: minimum if parts[3] == "ulong" else -maximum}}
		defaults = defaults and resource.get(name) == initial and script.get_property_default_value(name) == initial
		storage = storage and (int(entry.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE
		var widget := _inspector_property(name)
		var kind := ("" if nullable else "NonNull") + ("GroupMap" if parts[1] == "string" else "KeyGroupMap")
		var field := widget.find_child("KotlinExactInt64" + kind, true, false) as TextEdit if widget else null
		var apply := widget.find_child("KotlinApplyExactInt64" + kind, true, false) as Button if widget else null
		if field == null or apply == null:
			mounted = false
			continue
		mounted = mounted and field.text.contains(key_text + ":")
		controls.append(field.get_instance_id())
		var bad_key := "-1" if parts[2] == "ulong" else "9223372036854775808"
		var bad_cell := "-1" if parts[3] == "ulong" else "9223372036854775808"
		for invalid in [group_text + ": {" + bad_key + ": 0}", group_text + ": {0: " + bad_cell + "}"]:
			field.text = invalid
			apply.pressed.emit()
			refused = refused and resource.get(name) == initial
		var expected := {outer_key: {-1: -1, 0: null if nullable else 0}}
		field.text = group_text + ": {" + key_text + ": " + cell_text + ", 0: " + ("null" if nullable else "0") + "}"
		apply.pressed.emit()
		exact = exact and resource.get(name) == expected
		var history := manager.get_history_undo_redo(manager.get_object_history_id(resource))
		if history == null or not history.has_undo():
			undone = false
		else:
			history.undo()
			undone = undone and resource.get(name) == initial
			history.redo()
			redone = redone and resource.get(name) == expected
		field.text = ""
		apply.pressed.emit()
		cleared = cleared and resource.get(name) == {}
		resource.set(name, expected)
		saved_values[name] = expected
	var file := "user://kotlin-nested-int64-map-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, file) == OK
	var loaded := ResourceLoader.load(file, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted := loaded != null and mixed_count == 14 and saved_values.size() == cases.size() + mixed_count
	for name in saved_values:
		persisted = persisted and loaded.get(name) == saved_values[name]
	var deleted := DirAccess.remove_absolute(file) == OK if saved else false
	EditorInterface.inspect_object(null)
	await _frames(8)
	var cleaned := deleted and controls.size() == cases.size() + mixed_count and controls.all(func(id): return not is_instance_id_valid(id))
	print("EDITOR_NESTED_MIXED_GROUPS cases=", mixed_count)
	print("EDITOR_NESTED_INT64_MAP defaults=", defaults, " storage=", storage, " mounted=", mounted,
		" exact=", exact, " detached=", detached, " refused=", refused, " undo=", undone, " redo=", redone,
		" persisted=", persisted, " cleared=", cleared, " cleaned=", cleaned)
	_check(defaults and storage and mounted and exact and detached and refused and undone and redone
		and persisted and cleared and cleaned, "nested Int64 Inspector lost precision, lifecycle or atomic writes")
	get_tree().quit(failures)

func _verify_exact_int64_key_map_inspector() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var adjacent := 9007199254740992
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var initial := {adjacent: adjacent + 1, 0: null}
	var expected := {adjacent: high, adjacent + 1: low, low: null, high: adjacent + 1}
	var name := &"exactIntegerKeyMap"
	var inspector := EditorInterface.get_inspector()
	EditorInterface.inspect_object(resource)
	await _until(func(): return _inspector_property("exactIntegerKeyMap") != null)
	var property := _inspector_property("exactIntegerKeyMap")
	var field := property.find_child("KotlinExactInt64KeyMap", true, false) as TextEdit if property != null else null
	var apply := property.find_child("KotlinApplyExactInt64KeyMap", true, false) as Button if property != null else null
	var mounted: bool = (field != null and apply != null and field.text == "9007199254740992: 9007199254740993\n0: null"
		and resource.get(name) == initial)
	if not mounted:
		_check(false, "exact Int64 map Inspector field did not mount with exact signed integer keys and values")
		return
	var field_id := field.get_instance_id()
	var stock_hidden := not _property_rows(inspector).has("optionalIndexedLongs")
	var too_many := PackedStringArray()
	for index in range(257):
		too_many.append('%d: 0' % index)
	var refused := true
	for invalid in ["9223372036854775808: null", "-9223372036854775809: 0", "1e3: 0", "null: 0",
			'"1": 0', "0: 1\n-0: 2", "01: null\n1: 0", "1: 9223372036854775808", "1: -9223372036854775809",
			"1: false", "1", "\n".join(too_many), "x".repeat(8193)]:
		field.text = invalid
		apply.pressed.emit()
		refused = refused and resource.get(name) == initial
	var exact_text := "9007199254740992: 9223372036854775807\n9007199254740993: -9223372036854775808\n"
	exact_text += "-9223372036854775808: null\n9223372036854775807: 9007199254740993"
	field.text = exact_text
	apply.pressed.emit()
	var edited: Variant = resource.get(name)
	var exact: bool = (edited is Dictionary and edited == expected and edited.get_typed_key_builtin() == TYPE_INT
		and edited.get_typed_value_builtin() == TYPE_NIL and typeof(edited[adjacent]) == TYPE_INT and edited.has(adjacent + 1) and edited.has(low))
	var manager := get_undo_redo()
	var history := manager.get_history_undo_redo(manager.get_object_history_id(resource))
	var undo := false
	var redo := false
	if history != null and history.has_undo():
		history.undo()
		undo = resource.get(name) == initial
		history.redo()
		redo = resource.get(name) == expected
	var path := "user://p5-280-exact-int64-key-map-inspector-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = loaded != null and loaded.get(name) == expected
	var deleted := saved and DirAccess.remove_absolute(path) == OK
	EditorInterface.inspect_object(null)
	await _frames(4)
	var cleaned := deleted and not is_instance_id_valid(field_id)
	print("EDITOR_EXACT_INT64_KEY_MAP mounted=", mounted, " stock_hidden=", stock_hidden, " exact=", exact,
		" refused=", refused, " undo=", undo, " redo=", redo, " persisted=", persisted, " cleaned=", cleaned)
	_check(mounted and stock_hidden and exact and refused and undo and redo and persisted and cleaned,
		"exact Int64 map Inspector edit, refusal, undo/redo, persistence or cleanup failed")

func _verify_exact_nonnull_int64_key_map_inspector() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var adjacent := 9007199254740992
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var values := {adjacent: high, adjacent + 1: low}
	var names := [&"exactNonnullIntegerKeyMap", &"exactNonnullEnumKeyMap", &"errorKeyedLongs", &"errorKeyedErrors"]
	var history := get_undo_redo()
	var control_ids: Array[int] = []
	EditorInterface.inspect_object(resource)
	for name in names:
		await _until(func(): return _inspector_property(str(name)) != null)
		var property := _inspector_property(str(name))
		var field := property.find_child("KotlinExactInt64NonNullKeyMap", true, false) as TextEdit if property else null
		var apply := property.find_child("KotlinApplyExactInt64NonNullKeyMap", true, false) as Button if property else null
		_check(field != null and apply != null, "strict integer map editor missing for " + str(name))
		if field == null or apply == null:
			continue
		control_ids.append(field.get_instance_id())
		var initial: Dictionary = resource.get(name)
		field.text = "0: 7\n1: null"
		apply.pressed.emit()
		var refused: bool = resource.get(name) == initial
		field.text = "9007199254740992: 9223372036854775807\n9007199254740993: -9223372036854775808"
		apply.pressed.emit()
		var edited: Dictionary = resource.get(name)
		var exact := edited == values and edited.get_typed_key_builtin() == TYPE_INT and edited.get_typed_value_builtin() == TYPE_INT
		var object_history := history.get_history_undo_redo(history.get_object_history_id(resource))
		var undone := false
		var redone := false
		if object_history != null and object_history.has_undo():
			object_history.undo()
			undone = resource.get(name) == initial
			object_history.redo()
			redone = resource.get(name) == values
		_check(refused and exact and undone and redone, "strict integer map edit or undo failed for " + str(name))
	var path := "user://exact-nonnull-int64-map-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = loaded != null and names.all(func(name): return loaded.get(name) == values)
	_check(saved and persisted and DirAccess.remove_absolute(path) == OK, "strict integer maps were not preserved on reload")
	EditorInterface.inspect_object(null)
	await _frames(4)
	var cleaned := control_ids.size() == names.size() and control_ids.all(func(id): return not is_instance_id_valid(id))
	_check(cleaned, "strict integer map Inspector survived object detach")
	print("EDITOR_EXACT_NONNULL_INT64_KEY_MAP properties=", names.size(), " persisted=", persisted, " cleaned=", cleaned)

func _verify_exact_nonnull_lists_and_string_maps() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var adjacent := 9007199254740993
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var list_values := [adjacent, low, high]
	var map_values := {"名字:🎮": adjacent, "": low, "high": high}
	var specifications := [
		[&"exactNonnullIntegerList", true, [adjacent - 1, adjacent]],
		[&"exactNonnullEnumList", true, [ERR_BUSY]],
		[&"exactNonnullIntegerStringMap", false, {}],
		[&"exactNonnullEnumStringMap", false, {"known": ERR_BUSY}],
	]
	var storage_only := true
	var persisted := false
	var field_ids := PackedInt64Array()
	EditorInterface.inspect_object(resource)
	var undo_manager := get_undo_redo()
	for specification in specifications:
		var name: StringName = specification[0]
		var is_list: bool = specification[1]
		var initial: Variant = resource.get(name)
		_check(initial == specification[2], "unexpected strict container default for " + str(name))
		if initial == null:
			continue
		var key_type: int = TYPE_NIL if is_list else initial.get_typed_key_builtin()
		var value_type: int = initial.get_typed_builtin() if is_list else initial.get_typed_value_builtin()
		_check(value_type == TYPE_INT and (is_list or key_type == TYPE_STRING), "strict default metadata " + str(name))
		for info in resource.get_property_list():
			if info.name == name:
				storage_only = storage_only and (int(info.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE
		await _until(func(): return _inspector_property(str(name)) != null)
		var property := _inspector_property(str(name))
		var field_name := "KotlinExactInt64NonNullList" if is_list else "KotlinExactInt64NonNullStringMap"
		var field := property.find_child(field_name, true, false) if property != null else null
		_check(field != null, "missing strict editor for " + str(name))
		if field == null:
			continue
		field_ids.append(field.get_instance_id())
		var button := property.find_child("KotlinApplyExactInt64NonNullStringMap", true, false) as Button
		_check(is_list or button != null, "missing map apply button")
		if not is_list and button == null:
			continue
		var submit := func(text: String) -> void:
			field.text = text
			if is_list:
				field.text_submitted.emit(text)
			else:
				button.pressed.emit()
		var invalid := ["1, null", "1, 9223372036854775808"] if is_list else ['"good": 1\n"bad": null', '"repeat": 1\n"repeat": 2']
		for text in invalid:
			submit.call(text)
			_check(resource.get(name) == initial, "editor accepted invalid text for " + str(name))
		var text := "%d, %d, %d" % [adjacent, low, high] if is_list else '"名字:🎮": %d\n"": %d\n"high": %d' % [adjacent, low, high]
		submit.call(text)
		var expected: Variant = list_values if is_list else map_values
		_check(resource.get(name) == expected, "strict value changed for " + str(name))
		var history := undo_manager.get_history_undo_redo(undo_manager.get_object_history_id(resource))
		_check(history != null and history.has_undo(), "strict undo entry missing for " + str(name))
		if history != null and history.has_undo():
			history.undo()
			_check(resource.get(name) == initial, "strict undo changed " + str(name))
			history.redo()
			_check(resource.get(name) == expected, "strict redo changed " + str(name))
		submit.call("")
		_check(resource.get(name).is_empty(), "strict clear failed for " + str(name))
		submit.call(text)
	var path := "user://exact-nonnull-containers-%d.tres" % OS.get_process_id()
	if ResourceSaver.save(resource, path) == OK:
		var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
		persisted = loaded != null and specifications.all(func(specification):
			return loaded.get(specification[0]) == (list_values if specification[1] else map_values))
		_check(DirAccess.remove_absolute(path) == OK, "strict container temporary file survived")
	EditorInterface.inspect_object(null)
	await _frames(4)
	var cleaned := field_ids.size() == specifications.size() and Array(field_ids).all(func(id): return not is_instance_id_valid(id))
	_check(storage_only and persisted and cleaned, "strict export storage or editor cleanup failed")
	print("EDITOR_EXACT_NONNULL_CONTAINERS properties=", field_ids.size(), " storage=", storage_only,
		" persisted=", persisted, " cleaned=", cleaned)

func _verify_exact_ulong_inspector() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_nullable_ulong_store.kt"))
	var large := 9007199254740993
	var maximum := 9223372036854775807
	var minimum_key := -9223372036854775807 - 1
	var cases := [
		[&"optionalValues", "List", "0, %d, null, %d" % [large, maximum],
			[0, large, null, maximum], ["0, -1", "0, 9223372036854775808"]],
		[&"namedValues", "StringMap", '"large": %d\n"maximum": %d\n"unset": null' % [large, maximum],
			{"large": large, "maximum": maximum, "unset": null}, ['"ok": 0\n"bad": -1', '"bad": 9223372036854775808']],
		[&"indexedValues", "KeyMap", "%d: %d\n%d: %d\n0: null" % [minimum_key, large, large, maximum],
			{minimum_key: large, large: maximum, 0: null}, ["-1: 0\n2: -1", "-1: 9223372036854775808"]],
	]
	EditorInterface.inspect_object(resource)
	await _until(func(): return _inspector_property("indexedValues") != null)
	var widgets := []
	for row in cases:
		var name: StringName = row[0]
		var property := _inspector_property(str(name))
		var field := property.find_child("KotlinExactInt64" + row[1], true, false) if property != null else null
		var submit := Callable()
		if field is LineEdit:
			submit = func(text: String): field.text_submitted.emit(text)
		elif field is TextEdit:
			var apply := property.find_child("KotlinApplyExactInt64" + row[1], true, false) as Button
			if apply != null:
				submit = func(text: String):
					field.text = text
					apply.pressed.emit()
		_check(submit.is_valid(), "exact ULong editor missing for " + name)
		if not submit.is_valid():
			continue
		widgets.append(field.get_instance_id())
		var initial: Variant = resource.get(name)
		var manager := get_undo_redo()
		var history := manager.get_history_undo_redo(manager.get_object_history_id(resource))
		var version := history.get_version() if history != null else -1
		var refused := true
		for invalid in row[4]:
			submit.call(invalid)
			refused = refused and resource.get(name) == initial and (history == null or history.get_version() == version)
		submit.call(row[2])
		var exact: bool = resource.get(name) == row[3]
		history = manager.get_history_undo_redo(manager.get_object_history_id(resource))
		var undo := false
		var redo := false
		if history != null and history.has_undo():
			history.undo()
			undo = resource.get(name) == initial
			history.redo()
			redo = resource.get(name) == row[3]
		print("EDITOR_EXACT_ULONG property=", name, " exact=", exact, " refused=", refused, " undo=", undo, " redo=", redo)
		_check(exact and refused and undo and redo, "exact ULong edit, refusal or undo/redo failed for " + name)
	var path := "user://exact-ulong-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted := loaded != null
	for row in cases:
		persisted = persisted and loaded.get(row[0]) == row[3]
	var deleted := saved and DirAccess.remove_absolute(path) == OK
	EditorInterface.inspect_object(null)
	await _frames(4)
	var cleaned := widgets.size() == 3 and widgets.all(func(id): return not is_instance_id_valid(id))
	print("EDITOR_EXACT_ULONG persisted=", persisted, " cleaned=", cleaned)
	_check(persisted and cleaned and deleted, "exact ULong persistence or cleanup failed")


func _verify_exact_int64_rows_inspector(nullable_cells: bool = true, enum_cells: bool = false) -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var adjacent := 9007199254740992
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var initial := [[adjacent, null], [], [null]] if nullable_cells else [[-17, high], []]
	var expected := [[adjacent, adjacent + 1], [], [null, low, high]] if nullable_cells else [[adjacent, adjacent + 1], [], [low, high]]
	var name := &"exactIntegerRows" if nullable_cells else &"editableLongRows"
	var kind := "Rows" if nullable_cells else "NonNullRows"
	var initial_text := "[9007199254740992, null]\n[]\n[null]" if nullable_cells else "[-17, 9223372036854775807]\n[]"
	if enum_cells:
		name = &"editableNonnullEnumRows"
		initial = [[ERR_BUSY], []]
		initial_text = "[%d]\n[]" % ERR_BUSY
	var inner_type := TYPE_NIL if nullable_cells else TYPE_INT
	var inspector := EditorInterface.get_inspector()
	EditorInterface.inspect_object(resource)
	await _until(func(): return _inspector_property(name) != null)
	var rows_property := _inspector_property(name)
	var field := rows_property.find_child("KotlinExactInt64" + kind, true, false) as TextEdit if rows_property != null else null
	var apply := rows_property.find_child("KotlinApplyExactInt64" + kind, true, false) as Button if rows_property != null else null
	var mounted: bool = (field != null and apply != null and field.text == initial_text
		and resource.get(name) == initial)
	if not mounted:
		_check(false, "exact Int64 rows Inspector field did not mount with its default rows")
		return
	var field_id := field.get_instance_id()
	var storage_name := "nullableLongRowStorage" if nullable_cells else "longRowStorage"
	if enum_cells:
		storage_name = "emptyNonnullEnumRows"
	var stock_hidden := not _property_rows(inspector).has(storage_name)
	var too_many_rows := PackedStringArray()
	too_many_rows.resize(257)
	too_many_rows.fill("[]")
	var too_many_cells := PackedStringArray()
	too_many_cells.resize(257)
	too_many_cells.fill("null" if nullable_cells else "0")
	var refused := true
	var invalid_inputs := ["[9223372036854775808]", "[-9223372036854775809]", "[1e3]", "[1]\nnull", "[[1]]",
			"[1,]", "[1]\n\n[0]", "\n".join(too_many_rows), "[" + ",".join(too_many_cells) + "]", "x".repeat(8193)]
	if not nullable_cells:
		invalid_inputs.append("[1]\n[null]")
	for invalid in invalid_inputs:
		field.text = invalid
		apply.pressed.emit()
		refused = refused and resource.get(name) == initial
	var exact_text := "[9007199254740992, 9007199254740993]\n[]\n[%s-9223372036854775808, 9223372036854775807]" % ("null, " if nullable_cells else "")
	field.text = exact_text
	apply.pressed.emit()
	var edited: Variant = resource.get(name)
	var exact: bool = (edited is Array and edited == expected and edited.get_typed_builtin() == TYPE_ARRAY
		and edited.all(func(row): return row.get_typed_builtin() == inner_type)
		and (not nullable_cells or typeof(edited[2][0]) == TYPE_NIL))
	var manager := get_undo_redo()
	var history := manager.get_history_undo_redo(manager.get_object_history_id(resource))
	var undo := false
	var redo := false
	if history != null and history.has_undo():
		history.undo()
		undo = resource.get(name) == initial
		history.redo()
		redo = resource.get(name) == expected
	var path := "user://p5-292-exact-int64-rows-inspector-%d-%s.tres" % [OS.get_process_id(), name]
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = (loaded != null and loaded.get(name) == expected
		and loaded.get(name).all(func(row): return row.get_typed_builtin() == inner_type))
	var deleted := saved and DirAccess.remove_absolute(path) == OK
	field.text = ""
	apply.pressed.emit()
	var empty: Variant = resource.get(name)
	var empty_exact: bool = empty is Array and empty.is_empty() and empty.get_typed_builtin() == TYPE_ARRAY
	var large := []
	large.resize(256)
	large.fill([low, high])
	resource.set(name, large)
	var property := _inspector_property(name)
	if property != null:
		property.update_property()
	field.text = "[1]"
	apply.pressed.emit()
	var bounded: bool = not field.editable and apply.disabled and resource.get(name) == large
	EditorInterface.inspect_object(null)
	await _frames(4)
	var cleaned := deleted and not is_instance_id_valid(field_id)
	var marker := "EDITOR_EXACT_INT64_ROWS" if nullable_cells else "EDITOR_EXACT_INT64_NONNULL_ROWS"
	if enum_cells:
		marker = "EDITOR_EXACT_INT64_NONNULL_ENUM_ROWS"
	print(marker, " mounted=", mounted, " stock_hidden=", stock_hidden, " exact=", exact, " refused=", refused,
		" undo=", undo, " redo=", redo, " persisted=", persisted, " empty=", empty_exact, " bounded=", bounded, " cleaned=", cleaned)
	_check(mounted and stock_hidden and exact and refused and undo and redo and persisted and empty_exact and bounded and cleaned,
		"exact Int64 rows Inspector edit, refusal, undo/redo, persistence or cleanup failed")

func _verify_exact_int64_enum_inspector() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var mask := ImageFormatLoader.FLAG_CONVERT_COLORS | ImageFormatLoader.FLAG_FORCE_LINEAR
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var initials := {"exactEnumList": [null, ERR_BUSY], "exactFlagList": [mask, null]}
	var values := {"exactEnumList": [ERR_UNAVAILABLE, null, high], "exactFlagList": [low, null, mask]}
	var inspector := EditorInterface.get_inspector()
	EditorInterface.inspect_object(resource)
	await _until(func(): return _inspector_property("exactEnumList") != null and _inspector_property("exactFlagList") != null)
	var rows := _property_rows(inspector)
	var stock_hidden := not rows.has("nullableErrorList") and not rows.has("nullableFlagList")
	var mounted := true
	var exact := true
	var refused := true
	var undo := true
	var redo := true
	var control_ids: Array[int] = []
	var manager := get_undo_redo()
	for name in initials:
		var property := _inspector_property(name)
		var field := property.find_child("KotlinExactInt64List", true, false) as LineEdit if property != null else null
		var initial_text := "null, %d" % ERR_BUSY if name == "exactEnumList" else "%d, null" % mask
		mounted = mounted and field != null and field.text == initial_text and resource.get(name) == initials[name]
		if field == null:
			continue
		control_ids.append(field.get_instance_id())
		for invalid in ["9223372036854775808", "-9223372036854775809", "1e3", "0,,1"]:
			field.text_submitted.emit(invalid)
			refused = refused and resource.get(name) == initials[name]
		var text := "%d, null, 9223372036854775807" % ERR_UNAVAILABLE if name == "exactEnumList" else "-9223372036854775808, null, %d" % mask
		field.text_submitted.emit(text)
		var edited: Variant = resource.get(name)
		exact = exact and edited is Array and edited == values[name] and not edited.is_typed() and typeof(edited[0]) == TYPE_INT
		var history := manager.get_history_undo_redo(manager.get_object_history_id(resource))
		if history != null and history.has_undo():
			history.undo()
			undo = undo and resource.get(name) == initials[name]
			history.redo()
			redo = redo and resource.get(name) == values[name]
		else:
			undo = false
			redo = false
	var path := "user://p5-282-exact-int64-enum-inspector-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = loaded != null and loaded.get("exactEnumList") == values["exactEnumList"] \
		and loaded.get("exactFlagList") == values["exactFlagList"]
	var deleted := saved and DirAccess.remove_absolute(path) == OK
	EditorInterface.inspect_object(null)
	await _frames(4)
	var cleaned := deleted and control_ids.size() == 2 and control_ids.all(func(id): return not is_instance_id_valid(id))
	print("EDITOR_EXACT_INT64_ENUM_LISTS mounted=", mounted, " stock_hidden=", stock_hidden, " exact=", exact, " refused=", refused,
		" undo=", undo, " redo=", redo, " persisted=", persisted, " cleaned=", cleaned)
	_check(mounted and stock_hidden and exact and refused and undo and redo and persisted and cleaned,
		"exact generated enum and bitfield list edit, refusal, undo/redo, persistence or cleanup failed")

func _verify_exact_int64_enum_map_inspector() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var mask := ImageFormatLoader.FLAG_CONVERT_COLORS | ImageFormatLoader.FLAG_FORCE_LINEAR
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var special := "行🎮:,\"\\\nsecond"
	var initials := {"exactEnumMap": {"known": ERR_BUSY, "unset": null}, "exactFlagMap": {"known": mask, "unset": null}}
	var values := {"exactEnumMap": {"known": ERR_UNAVAILABLE, special: high, "": null},
		"exactFlagMap": {"known": mask, special: low, "": null}}
	var inspector := EditorInterface.get_inspector()
	EditorInterface.inspect_object(resource)
	await _until(func(): return _inspector_property("exactEnumMap") != null and _inspector_property("exactFlagMap") != null)
	var rows := _property_rows(inspector)
	var stock_hidden := not rows.has("nullableNamedErrors") and not rows.has("nullableNamedFlags")
	var mounted := true
	var exact := true
	var refused := true
	var undo := true
	var redo := true
	var control_ids: Array[int] = []
	var manager := get_undo_redo()
	for name in initials:
		var property := _inspector_property(name)
		var field := property.find_child("KotlinExactInt64StringMap", true, false) as TextEdit if property != null else null
		var apply := property.find_child("KotlinApplyExactInt64StringMap", true, false) as Button if property != null else null
		var initial_text := '"known": %d\n"unset": null' % initials[name]["known"]
		mounted = mounted and field != null and apply != null and field.text == initial_text and resource.get(name) == initials[name]
		if field == null or apply == null:
			continue
		control_ids.append(field.get_instance_id())
		for invalid in ['"known": 9223372036854775808', '"known": -9223372036854775809', '"known": false',
				'"known": 1\n"\\u006bnown": 2', 'bad: null']:
			field.text = invalid
			apply.pressed.emit()
			refused = refused and resource.get(name) == initials[name]
		var expected: Dictionary = values[name]
		field.text = '"known": %d\n%s: %d\n"": null' % [expected["known"], JSON.stringify(special), expected[special]]
		apply.pressed.emit()
		var edited: Variant = resource.get(name)
		exact = (exact and edited is Dictionary and edited == expected and edited.get_typed_key_builtin() == TYPE_STRING
			and edited.get_typed_value_builtin() == TYPE_NIL and typeof(edited[special]) == TYPE_INT)
		var history := manager.get_history_undo_redo(manager.get_object_history_id(resource))
		if history != null and history.has_undo():
			history.undo()
			undo = undo and resource.get(name) == initials[name]
			history.redo()
			redo = redo and resource.get(name) == expected
		else:
			undo = false
			redo = false
	var path := "user://p5-283-exact-int64-enum-map-inspector-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = (loaded != null and loaded.get("exactEnumMap") == values["exactEnumMap"]
		and loaded.get("exactFlagMap") == values["exactFlagMap"])
	var deleted := saved and DirAccess.remove_absolute(path) == OK
	EditorInterface.inspect_object(null)
	await _frames(4)
	var cleaned := deleted and control_ids.size() == 2 and control_ids.all(func(id): return not is_instance_id_valid(id))
	print("EDITOR_EXACT_INT64_ENUM_MAPS mounted=", mounted, " stock_hidden=", stock_hidden, " exact=", exact, " refused=", refused,
		" undo=", undo, " redo=", redo, " persisted=", persisted, " cleaned=", cleaned)
	_check(mounted and stock_hidden and exact and refused and undo and redo and persisted and cleaned,
		"exact generated enum and bitfield map edit, refusal, undo/redo, persistence or cleanup failed")

func _verify_exact_int64_enum_key_map_inspector() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var mask := ImageFormatLoader.FLAG_CONVERT_COLORS | ImageFormatLoader.FLAG_FORCE_LINEAR
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var adjacent := 9007199254740992
	var initials := {"exactEnumKeyMap": {0: ERR_BUSY, adjacent: null}, "exactFlagKeyMap": {0: mask, adjacent: null},
		"errorKeyedOptionalLongs": {ERR_UNAVAILABLE: null, ERR_BUSY: -1},
		"errorKeyedFlags": {ERR_UNAVAILABLE: null, ERR_BUSY: ImageFormatLoader.FLAG_CONVERT_COLORS},
		"flagKeyedLongs": {mask: adjacent + 1}}
	var values := {"exactEnumKeyMap": {0: ERR_UNAVAILABLE, adjacent: high, adjacent + 1: low, low: null, high: adjacent + 1},
		"exactFlagKeyMap": {0: mask, adjacent: low, adjacent + 1: high, low: null, high: adjacent},
		"errorKeyedOptionalLongs": {0: 3, adjacent: low, adjacent + 1: high, low: null, high: adjacent},
		"errorKeyedFlags": {0: 5, adjacent: low, adjacent + 1: high, low: null, high: adjacent},
		"flagKeyedLongs": {0: 9, adjacent: high, adjacent + 1: low, low: null, high: adjacent + 1}}
	var inspector := EditorInterface.get_inspector()
	EditorInterface.inspect_object(resource)
	await _until(func(): return _inspector_property("exactEnumKeyMap") != null and _inspector_property("exactFlagKeyMap") != null)
	var rows := _property_rows(inspector)
	var stock_hidden := not rows.has("nullableIndexedErrors") and not rows.has("nullableIndexedFlags")
	var mounted := true
	var exact := true
	var refused := true
	var undo := true
	var redo := true
	var control_ids: Array[int] = []
	var manager := get_undo_redo()
	for name in initials:
		var property := _inspector_property(name)
		var field := property.find_child("KotlinExactInt64KeyMap", true, false) as TextEdit if property != null else null
		var apply := property.find_child("KotlinApplyExactInt64KeyMap", true, false) as Button if property != null else null
		var initial_text: String
		if name in ["errorKeyedOptionalLongs", "errorKeyedFlags"]:
			initial_text = "%d: null\n%d: %d" % [ERR_UNAVAILABLE, ERR_BUSY, initials[name][ERR_BUSY]]
		elif name == "flagKeyedLongs":
			initial_text = "%d: %d" % [mask, adjacent + 1]
		else:
			initial_text = "0: %d\n9007199254740992: null" % initials[name][0]
		mounted = mounted and field != null and apply != null and field.text == initial_text and resource.get(name) == initials[name]
		if field == null or apply == null:
			continue
		control_ids.append(field.get_instance_id())
		for invalid in ["9223372036854775808: null", "-9223372036854775809: 0", "0: 1\n-0: 2", '"0": null',
				"0: 9223372036854775808", "0: false", "1e3: 0"]:
			field.text = invalid
			apply.pressed.emit()
			refused = refused and resource.get(name) == initials[name]
		var expected: Dictionary = values[name]
		field.text = "0: %d\n9007199254740992: %d\n9007199254740993: %d\n-9223372036854775808: null\n9223372036854775807: %d" % [
			expected[0], expected[adjacent], expected[adjacent + 1], expected[high]]
		apply.pressed.emit()
		var edited: Variant = resource.get(name)
		exact = (exact and edited is Dictionary and edited == expected and edited.get_typed_key_builtin() == TYPE_INT
			and edited.get_typed_value_builtin() == TYPE_NIL and typeof(edited[adjacent]) == TYPE_INT and edited.has(adjacent + 1))
		var history := manager.get_history_undo_redo(manager.get_object_history_id(resource))
		if history != null and history.has_undo():
			history.undo()
			undo = undo and resource.get(name) == initials[name]
			history.redo()
			redo = redo and resource.get(name) == expected
		else:
			undo = false
			redo = false
	var path := "user://p5-284-exact-int64-enum-key-map-inspector-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = loaded != null and values.keys().all(func(name): return loaded.get(name) == values[name])
	var deleted := saved and DirAccess.remove_absolute(path) == OK
	EditorInterface.inspect_object(null)
	await _frames(4)
	var cleaned := deleted and control_ids.size() == initials.size() and control_ids.all(func(id): return not is_instance_id_valid(id))
	print("EDITOR_EXACT_INT64_ENUM_KEY_MAPS mounted=", mounted, " stock_hidden=", stock_hidden, " exact=", exact, " refused=", refused,
		" undo=", undo, " redo=", redo, " persisted=", persisted, " cleaned=", cleaned)
	_check(mounted and stock_hidden and exact and refused and undo and redo and persisted and cleaned,
		"exact generated enum and bitfield key map edit, refusal, undo/redo, persistence or cleanup failed")

func _verify_exact_int64_row_map_inspector(enum_cells: bool = false, nullable_cells: bool = true, generated_keys: bool = false) -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var adjacent := 9007199254740992
	var quoted_key := "a:\"行🎮\\\n"
	var named := "editableNamedErrorRowMap" if enum_cells else "editableNamedLongRowMap"
	var indexed := "editableIndexedFlagRowMap" if enum_cells else "editableIndexedLongRowMap"
	if not nullable_cells:
		named = "editableNamedNonnullErrorRowMap" if enum_cells else "editableNamedNonnullLongRowMap"
		indexed = "editableIndexedNonnullFlagRowMap" if enum_cells else "editableIndexedNonnullLongRowMap"
	var mask := ImageFormatLoader.FLAG_CONVERT_COLORS | ImageFormatLoader.FLAG_FORCE_LINEAR
	if generated_keys:
		indexed = "flagKeyedErrorRows" if enum_cells else "errorKeyedLongRows"
	var numeric_default := [-17, null, high] if nullable_cells else [-17, high]
	var named_default := numeric_default
	var indexed_default := numeric_default
	if enum_cells:
		named_default = [ERR_BUSY, null] if nullable_cells else [ERR_BUSY]
		indexed_default = [mask, null] if nullable_cells else [mask]
	var indexed_key := adjacent + 1 if enum_cells else -17
	var empty_key := 0
	if generated_keys:
		indexed_key = mask if enum_cells else ERR_BUSY
		empty_key = ImageFormatLoader.FLAG_CONVERT_COLORS if enum_cells else OK
		indexed_default = [ERR_BUSY, null] if enum_cells else numeric_default
	var initials := {named: {"行🎮": named_default, "": []}, indexed: {indexed_key: indexed_default, empty_key: []}}
	var named_value := ERR_UNAVAILABLE if enum_cells else low
	var named_cells := [named_value, null, high] if nullable_cells else [named_value, high]
	var indexed_cells := [low, null] if nullable_cells else [low]
	var expected := {
		named: {quoted_key: named_cells, "": []},
		indexed: {adjacent: indexed_cells, adjacent + 1: [high], low: [], high: [adjacent + 1]},
	}
	var inner_type := TYPE_NIL if nullable_cells else TYPE_INT
	var nil_suffix := ", null" if nullable_cells else ""
	EditorInterface.inspect_object(resource)
	await _until(func(): return _inspector_property(named) != null and _inspector_property(indexed) != null)
	var mounted := true
	if enum_cells:
		var rows := _property_rows(EditorInterface.get_inspector())
		mounted = not rows.has("namedErrorRows") and not rows.has("indexedFlagRows")
	elif not nullable_cells:
		var rows := _property_rows(EditorInterface.get_inspector())
		mounted = not rows.has("namedLongRowStorage") and not rows.has("indexedLongRowStorage")
	var exact := true
	var refused := true
	var undo := true
	var redo := true
	var cleared := true
	var bounded := true
	var control_ids: Array[int] = []
	var manager := get_undo_redo()
	for name in initials:
		var integer_keys: bool = name == indexed
		var key_type := TYPE_INT if integer_keys else TYPE_STRING
		var kind := "KeyRowMap" if integer_keys else "StringRowMap"
		if not nullable_cells:
			kind = "NonNull" + kind
		var property := _inspector_property(name)
		var field := property.find_child("KotlinExactInt64" + kind, true, false) as TextEdit if property != null else null
		var apply := property.find_child("KotlinApplyExactInt64" + kind, true, false) as Button if property != null else null
		var initial_text: String
		if integer_keys:
			initial_text = "%d: [%d%s]\n%d: []" % [indexed_key, indexed_default[0], nil_suffix, empty_key] if enum_cells \
				else "%d: [-17%s, %d]\n%d: []" % [indexed_key, nil_suffix, high, empty_key]
		else:
			initial_text = '"行🎮": [%d%s]\n"": []' % [ERR_BUSY, nil_suffix] if enum_cells else '"行🎮": [-17%s, %d]\n"": []' % [nil_suffix, high]
		mounted = mounted and field != null and apply != null and field.text == initial_text and resource.get(name) == initials[name]
		if field == null or apply == null:
			continue
		control_ids.append(field.get_instance_id())
		var key := "1" if integer_keys else '"row"'
		var cells := PackedStringArray()
		cells.resize(257)
		cells.fill("null" if nullable_cells else "0")
		var too_many_rows := PackedStringArray()
		for index in range(257):
			too_many_rows.append((str(index) if integer_keys else JSON.stringify(str(index))) + ": []")
		var invalid := [key + ": null", key + ": [[1]]", key + ": [1,]", key + ": [true]",
			key + ": [1e3]", key + ": [9223372036854775808]", key + ": [-9223372036854775809]",
			key + ": [" + ",".join(cells) + "]", "\n".join(too_many_rows), "x".repeat(8193)]
		if integer_keys:
			invalid.append_array(["9223372036854775808: []", "-9223372036854775809: []", "1.0: []", "0: []\n-0: []"])
		else:
			var slash := String.chr(92)
			invalid.append_array(['row: []', '"a": []\n"' + slash + 'u0061": []', '"' + slash + 'u0000": []', '"' + slash + 'uD800": []'])
		if not nullable_cells:
			invalid.append(key + ": [null]")
		for bad in invalid:
			field.text = bad
			apply.pressed.emit()
			refused = refused and resource.get(name) == initials[name]
		var text: String
		if integer_keys:
			text = "%d: [%d%s]\n%d: [%d]\n%d: []\n%d: [%d]" % [adjacent, low, nil_suffix, adjacent + 1, high, low, high, adjacent + 1]
		else:
			text = '%s: [%d%s, %d]\n"": []' % [JSON.stringify(quoted_key), named_value, nil_suffix, high]
		field.text = text
		apply.pressed.emit()
		var edited: Variant = resource.get(name)
		exact = (exact and edited is Dictionary and edited == expected[name]
			and edited.get_typed_key_builtin() == key_type and edited.get_typed_value_builtin() == TYPE_ARRAY
			and edited.values().all(func(row): return row.get_typed_builtin() == inner_type)
			and resource.get_script().get_property_default_value(name) == initials[name])
		var history := manager.get_history_undo_redo(manager.get_object_history_id(resource))
		if history != null and history.has_undo():
			history.undo()
			undo = undo and resource.get(name) == initials[name]
			history.redo()
			redo = redo and resource.get(name) == expected[name]
		else:
			undo = false
			redo = false
		field.text = ""
		apply.pressed.emit()
		var empty: Variant = resource.get(name)
		cleared = (cleared and empty is Dictionary and empty.is_empty()
			and empty.get_typed_key_builtin() == key_type and empty.get_typed_value_builtin() == TYPE_ARRAY)
		var int_rows: Dictionary[int, Array] = {}
		var string_rows: Dictionary[String, Array] = {}
		var large: Dictionary = int_rows if integer_keys else string_rows
		for index in range(256):
			large[index if integer_keys else str(index)] = [low, high]
		resource.set(name, large)
		property.update_property()
		bounded = bounded and not field.editable and apply.disabled
		resource.set(name, initials[name])
		property.update_property()
		field.text = text
		apply.pressed.emit()
	var path := "user://p5-291-int64-row-map-inspector-%d-%s.tres" % [OS.get_process_id(), named]
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = loaded != null
	for name in expected:
		if not persisted:
			break
		var stored: Variant = loaded.get(name)
		var key_type := TYPE_INT if name == indexed else TYPE_STRING
		persisted = (stored == expected[name] and stored.get_typed_key_builtin() == key_type
			and stored.get_typed_value_builtin() == TYPE_ARRAY
			and stored.values().all(func(row): return row.get_typed_builtin() == inner_type))
	var deleted := saved and DirAccess.remove_absolute(path) == OK
	EditorInterface.inspect_object(null)
	await _frames(4)
	var cleaned := deleted and control_ids.size() == 2 and control_ids.all(func(id): return not is_instance_id_valid(id))
	var marker := "EDITOR_EXACT_INT64_ENUM_ROW_MAPS" if enum_cells else "EDITOR_EXACT_INT64_ROW_MAPS"
	if not nullable_cells:
		marker = "EDITOR_EXACT_INT64_NONNULL_ENUM_ROW_MAPS" if enum_cells else "EDITOR_EXACT_INT64_NONNULL_ROW_MAPS"
	if generated_keys:
		marker = "EDITOR_GENERATED_FLAG_KEY_ROWS" if enum_cells else "EDITOR_GENERATED_ENUM_KEY_ROWS"
	print(marker, " mounted=", mounted, " exact=", exact, " refused=", refused,
		" undo=", undo, " redo=", redo, " cleared=", cleared, " bounded=", bounded, " persisted=", persisted, " cleaned=", cleaned)
	_check(mounted and exact and refused and undo and redo and cleared and bounded and persisted and cleaned,
		"Int64 row-map Inspector edit, refusal, bounds, undo/redo, persistence or cleanup failed")

func _verify_exact_int64_enum_rows_inspector() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var mask := ImageFormatLoader.FLAG_CONVERT_COLORS | ImageFormatLoader.FLAG_FORCE_LINEAR
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var adjacent := 9007199254740992
	var initials := {"exactEnumRows": [[ERR_BUSY, null], [], [null]], "exactFlagRows": [[mask, null], [], [null]]}
	var values := {"exactEnumRows": [[ERR_UNAVAILABLE, high], [], [null, low, adjacent + 1]],
		"exactFlagRows": [[mask, low], [], [null, high, adjacent]]}
	var inspector := EditorInterface.get_inspector()
	EditorInterface.inspect_object(resource)
	await _until(func(): return _inspector_property("exactEnumRows") != null and _inspector_property("exactFlagRows") != null)
	var rows := _property_rows(inspector)
	var stock_hidden := not rows.has("nullableIndexedErrors") and not rows.has("nullableIndexedFlags")
	var mounted := true
	var exact := true
	var refused := true
	var undo := true
	var redo := true
	var control_ids: Array[int] = []
	var manager := get_undo_redo()
	for name in initials:
		var property := _inspector_property(name)
		var field := property.find_child("KotlinExactInt64Rows", true, false) as TextEdit if property != null else null
		var apply := property.find_child("KotlinApplyExactInt64Rows", true, false) as Button if property != null else null
		var initial_text := "[%d, null]\n[]\n[null]" % initials[name][0][0]
		mounted = mounted and field != null and apply != null and field.text == initial_text and resource.get(name) == initials[name]
		if field == null or apply == null:
			continue
		control_ids.append(field.get_instance_id())
		for invalid in ["[9223372036854775808]", "[-9223372036854775809]", "[false]", "[1e3]", "[[0]]", "[0]\nnull", "[1,]"]:
			field.text = invalid
			apply.pressed.emit()
			refused = refused and resource.get(name) == initials[name]
		var expected: Array = values[name]
		field.text = "[%d, %d]\n[]\n[null, %d, %d]" % [expected[0][0], expected[0][1], expected[2][1], expected[2][2]]
		apply.pressed.emit()
		var edited: Variant = resource.get(name)
		exact = (exact and edited is Array and edited == expected and edited.get_typed_builtin() == TYPE_ARRAY
			and edited[0].get_typed_builtin() == TYPE_NIL and typeof(edited[0][0]) == TYPE_INT)
		var history := manager.get_history_undo_redo(manager.get_object_history_id(resource))
		if history != null and history.has_undo():
			history.undo()
			undo = undo and resource.get(name) == initials[name]
			history.redo()
			redo = redo and resource.get(name) == expected
		else:
			undo = false
			redo = false
	var path := "user://p5-285-exact-int64-enum-key-map-inspector-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = (loaded != null and loaded.get("exactEnumRows") == values["exactEnumRows"]
		and loaded.get("exactFlagRows") == values["exactFlagRows"])
	var deleted := saved and DirAccess.remove_absolute(path) == OK
	EditorInterface.inspect_object(null)
	await _frames(4)
	var cleaned := deleted and control_ids.size() == 2 and control_ids.all(func(id): return not is_instance_id_valid(id))
	print("EDITOR_EXACT_INT64_ENUM_ROWS mounted=", mounted, " stock_hidden=", stock_hidden, " exact=", exact, " refused=", refused,
		" undo=", undo, " redo=", redo, " persisted=", persisted, " cleaned=", cleaned)
	_check(mounted and stock_hidden and exact and refused and undo and redo and persisted and cleaned,
		"exact generated enum and bitfield key map edit, refusal, undo/redo, persistence or cleanup failed")

func _verify_value_rows_inspector(nullable_cells: bool) -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var initials := {"editableBooleanRows": [[true, null, false], []], "editableStringRows": [["行🎮", null, ""], []]}
	var values := {"editableBooleanRows": [[false, null, true], [], [null]],
		"editableStringRows": [["猫,🎮", "quote\"\nnext", null, ""], [], ["\\unicode", "\\u0000"]]}
	if not nullable_cells:
		var packed_default: Array[PackedStringArray] = [PackedStringArray(["行🎮", ""]), PackedStringArray()]
		var packed_edit: Array[PackedStringArray] = [PackedStringArray(["猫,🎮", "quote\"\nnext", ""]), PackedStringArray(), PackedStringArray(["\\unicode", "\\u0000"])]
		initials = {"booleanRowStorage": [[true, false], []], "packedStringRowStorage": packed_default}
		values = {"booleanRowStorage": [[false, true], [], [false]], "packedStringRowStorage": packed_edit}
	var boolean_name := "editableBooleanRows" if nullable_cells else "booleanRowStorage"
	var string_name := "editableStringRows" if nullable_cells else "packedStringRowStorage"
	EditorInterface.inspect_object(resource)
	await _until(func(): return _inspector_property(boolean_name) != null and _inspector_property(string_name) != null)
	var stock_hidden := not _property_rows(EditorInterface.get_inspector()).has("nullableStringRowStorage")
	var mounted := true
	var exact := true
	var refused := true
	var undo := true
	var redo := true
	var unicode := true
	var cleared := true
	var bounded := true
	var control_ids: Array[int] = []
	var manager := get_undo_redo()
	for name in initials:
		var property := _inspector_property(name)
		var is_boolean: bool = name == boolean_name
		var packed := not nullable_cells and not is_boolean
		var kind := "BooleanRows" if is_boolean else "StringRows"
		if not nullable_cells:
			kind = "NonNullBooleanRows" if is_boolean else "PackedStringRows"
		var outer_type := TYPE_PACKED_STRING_ARRAY if packed else TYPE_ARRAY
		var field := property.find_child("KotlinValue" + kind, true, false) as TextEdit if property != null else null
		var apply := property.find_child("KotlinApplyValue" + kind, true, false) as Button if property != null else null
		var text := PackedStringArray()
		for row in initials[name]:
			text.append(JSON.stringify(Array(row) if packed else row))
		mounted = mounted and field != null and apply != null and field.text == "\n".join(text) and resource.get(name) == initials[name]
		if field == null or apply == null:
			continue
		control_ids.append(field.get_instance_id())
		var too_many := PackedStringArray()
		too_many.resize(257)
		too_many.fill("true" if is_boolean else '"x"')
		var too_many_rows := PackedStringArray()
		too_many_rows.resize(257)
		too_many_rows.fill("[]")
		var wrong_scalar := '["true"]' if is_boolean else '[true]'
		var invalid := ["null", "[1]", "[[]]", "[null]\n\n[]", "not json", wrong_scalar,
			"[" + ",".join(too_many) + "]", "\n".join(too_many_rows), "x".repeat(8193)]
		if not is_boolean:
			for escape in ["u0000", "U0000", "uD800", "ud800", "uDC00"]:
				invalid.append('["' + String.chr(92) + escape + '"]')
		if not nullable_cells:
			invalid.append("[null]")
			invalid.append("[]\n[null]")
		for bad in invalid:
			field.text = bad
			apply.pressed.emit()
			refused = refused and resource.get(name) == initials[name]
		text.clear()
		for row in values[name]:
			text.append(JSON.stringify(Array(row) if packed else row))
		field.text = "\n".join(text)
		apply.pressed.emit()
		var edited: Variant = resource.get(name)
		var inner_exact: bool = edited[0] is PackedStringArray if packed else edited[0].get_typed_builtin() == (TYPE_NIL if nullable_cells else TYPE_BOOL)
		exact = (exact and edited is Array and edited == values[name] and edited.get_typed_builtin() == outer_type
			and inner_exact and resource.get_script().get_property_default_value(name) == initials[name])
		var history := manager.get_history_undo_redo(manager.get_object_history_id(resource))
		if history != null and history.has_undo():
			history.undo()
			undo = undo and resource.get(name) == initials[name]
			history.redo()
			redo = redo and resource.get(name) == values[name]
		else:
			undo = false
			redo = false
		if not is_boolean:
			var slash := String.chr(92)
			field.text = '["' + slash + 'uD83D' + slash + 'uDE00", "' + slash + slash + 'uD800", "' + slash + slash + 'u0000"]'
			apply.pressed.emit()
			var unicode_row := ["😀", slash + "uD800", slash + "u0000"]
			var unicode_expected := [PackedStringArray(unicode_row)] if packed else [unicode_row]
			unicode = resource.get(name) == unicode_expected
			resource.set(name, values[name])
		field.text = ""
		apply.pressed.emit()
		var empty: Variant = resource.get(name)
		cleared = cleared and empty is Array and empty.is_empty() and empty.get_typed_builtin() == outer_type
		resource.set(name, values[name])
		if packed:
			var large_packed: Array[PackedStringArray] = []
			large_packed.resize(256)
			large_packed.fill(PackedStringArray(["long".repeat(20)]))
			resource.set(name, large_packed)
		else:
			var large := []
			large.resize(256)
			large.fill([true, false, true, false, true, false, true, false] if is_boolean else ["long".repeat(20)])
			resource.set(name, large)
		property.update_property()
		bounded = bounded and not field.editable and apply.disabled
		# Save the value emitted by the widget, including the BOOL inner-array typing on the placeholder.
		resource.set(name, initials[name])
		property.update_property()
		field.text = "\n".join(text)
		apply.pressed.emit()
	var path := "user://p5-289-value-rows-inspector-%d-%s.tres" % [OS.get_process_id(), boolean_name]
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = loaded != null and loaded.get(boolean_name) == values[boolean_name] and loaded.get(string_name) == values[string_name]
	if persisted and not nullable_cells:
		persisted = loaded.get(boolean_name)[0].get_typed_builtin() == TYPE_BOOL and loaded.get(string_name).get_typed_builtin() == TYPE_PACKED_STRING_ARRAY
	var deleted := saved and DirAccess.remove_absolute(path) == OK
	EditorInterface.inspect_object(null)
	await _frames(4)
	var cleaned := deleted and control_ids.size() == 2 and control_ids.all(func(id): return not is_instance_id_valid(id))
	var marker := "EDITOR_NULLABLE_VALUE_ROWS" if nullable_cells else "EDITOR_NONNULL_VALUE_ROWS"
	print(marker, " mounted=", mounted, " stock_hidden=", stock_hidden, " exact=", exact, " refused=", refused,
		" undo=", undo, " redo=", redo, " unicode=", unicode, " cleared=", cleared, " bounded=", bounded, " persisted=", persisted, " cleaned=", cleaned)
	_check(mounted and stock_hidden and exact and refused and undo and redo and unicode and cleared and bounded and persisted and cleaned,
		"Boolean/String row Inspector edit, refusal, bounds, undo/redo, persistence or cleanup failed")

# P5-296 — the four Inspector-enabled Boolean row maps, plus the four storage-only spellings that must stay hidden.
func _verify_generated_boolean_rows_editor() -> void:
	await _frames(10)
	await _verify_generated_boolean_rows()
	print("EDITOR_GENERATED_BOOLEAN_ROWS_RESULT failures=", failures)
	get_tree().quit(failures)


func _verify_generated_boolean_rows() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_generated_bool_rows_probe.kt"))
	var first := 9007199254740992
	var second := first + 1
	var initials := {
		"enumBooleanRows": {ERR_BUSY: [true, false]},
		"flagNullableBooleanRows": {ImageFormatLoader.FLAG_CONVERT_COLORS: [false, null, true]},
	}
	var values := {
		"enumBooleanRows": {first: [false, true], second: [true]},
		"flagNullableBooleanRows": {first: [false, null, true], second: [null]},
	}
	var inspected := true
	var wrong_refused := true
	var exact := true
	var detached := true
	var undo := true
	var redo := true
	var cleared := true
	var widgets: Array[int] = []
	var manager := get_undo_redo()
	EditorInterface.inspect_object(resource)
	await _until(func(): return _inspector_property("enumBooleanRows") != null and _inspector_property("flagNullableBooleanRows") != null)
	for name in initials:
		var nullable_cells: bool = name == "flagNullableBooleanRows"
		var property := _inspector_property(name)
		var kind := "BooleanKeyRowMap" if nullable_cells else "NonNullBooleanKeyRowMap"
		var field := property.find_child("KotlinValue" + kind, true, false) as TextEdit if property != null else null
		var apply := property.find_child("KotlinApplyValue" + kind, true, false) as Button if property != null else null
		var initializer: Variant = resource.get(name)
		inspected = inspected and field != null and apply != null and initializer == initials[name]
		if field == null or apply == null:
			continue
		widgets.append(field.get_instance_id())
		var disallowed := ["1: [true]
2: [1]", "9223372036854775808: [true]", "1: []
1: [false]"]
		if not nullable_cells:
			disallowed.append("1: [null]")
		for text in disallowed:
			field.text = text
			apply.pressed.emit()
			wrong_refused = wrong_refused and resource.get(name) == initializer
		var valid_text := "%d: [false, null, true]
%d: [null]" % [first, second] if nullable_cells 			else "%d: [false, true]
%d: [true]" % [first, second]
		field.text = valid_text
		apply.pressed.emit()
		var result: Dictionary = resource.get(name)
		exact = exact and result == values[name] and result.get_typed_key_builtin() == TYPE_INT 			and result.get_typed_value_builtin() == TYPE_ARRAY
		var method := "echoFlagNullableBooleanRows" if nullable_cells else "echoEnumBooleanRows"
		var echoed: Variant = resource.call(method, result)
		if echoed is Dictionary and echoed == result:
			echoed[first][0] = true
			detached = detached and resource.get(name) == values[name] and result[first][0] == false
		else:
			detached = false
		var history := manager.get_history_undo_redo(manager.get_object_history_id(resource))
		if history != null and history.has_undo():
			history.undo()
			undo = undo and resource.get(name) == initializer
			history.redo()
			redo = redo and resource.get(name) == values[name]
		else:
			undo = false
			redo = false
		field.text = ""
		apply.pressed.emit()
		var empty: Dictionary = resource.get(name)
		cleared = cleared and empty.is_empty() and empty.get_typed_key_builtin() == TYPE_INT 			and empty.get_typed_value_builtin() == TYPE_ARRAY
		field.text = valid_text
		apply.pressed.emit()
	var path := "user://generated-bool-rows-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = loaded != null and values.keys().all(func(name): return loaded.get(name) == values[name])
	var deleted := saved and DirAccess.remove_absolute(path) == OK
	EditorInterface.inspect_object(null)
	await _frames(4)
	var cleaned := deleted and widgets.size() == 2 and widgets.all(func(id): return not is_instance_id_valid(id))
	print("EDITOR_GENERATED_BOOLEAN_ROWS inspected=", inspected, " exact=", exact, " refused=", wrong_refused,
		" detached=", detached, " undo=", undo, " redo=", redo, " cleared=", cleared,
		" persisted=", persisted, " cleaned=", cleaned)
	_check(inspected and exact and wrong_refused and detached and undo and redo and cleared and persisted and cleaned,
		"generated enum/flags Boolean row map acceptance failed")


func _verify_boolean_row_map_inspector(nullable_cells: bool) -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var adjacent := 9007199254740992
	var quoted_key := "a:\"行🎮\\\n"
	var named := "editableNamedBooleanRowMap" if nullable_cells else "editableNamedNonnullBooleanRowMap"
	var indexed := "editableIndexedBooleanRowMap" if nullable_cells else "editableIndexedNonnullBooleanRowMap"
	var inner_type := TYPE_NIL if nullable_cells else TYPE_BOOL
	var initial_cells := [true, null, false] if nullable_cells else [true, false]
	var named_cells := [false, null, true] if nullable_cells else [false, true]
	var adjacent_cells := [false, null] if nullable_cells else [false]
	var next_cells := [null] if nullable_cells else [true]
	var initials := {named: {"行🎮": initial_cells, "": []}, indexed: {adjacent + 1: initial_cells, 0: []}}
	var expected := {
		named: {"行🎮": [true], quoted_key: named_cells, "": []},
		indexed: {adjacent: adjacent_cells, adjacent + 1: next_cells, low: [], high: [true, false]},
	}
	EditorInterface.inspect_object(resource)
	await _until(func(): return _inspector_property(named) != null and _inspector_property(indexed) != null)
	var rows := _property_rows(EditorInterface.get_inspector())
	var stock_hidden := (not rows.has("namedBooleanRows") and not rows.has("namedNullableBooleanRows")
		and not rows.has("indexedBooleanRows") and not rows.has("indexedNullableBooleanRows"))
	var mounted := true
	var metadata := true
	var exact := true
	var refused := true
	var undo := true
	var redo := true
	var cleared := true
	var bounded := true
	var control_ids: Array[int] = []
	var manager := get_undo_redo()
	for name in initials:
		var integer_keys: bool = name == indexed
		var key_type := TYPE_INT if integer_keys else TYPE_STRING
		var render := func(map: Dictionary) -> String:
			var lines := PackedStringArray()
			for entry_key in map:
				lines.append("%s: %s" % [str(entry_key) if integer_keys else JSON.stringify(entry_key), JSON.stringify(map[entry_key])])
			return "\n".join(lines)
		var kind := "BooleanKeyRowMap" if integer_keys else "BooleanStringRowMap"
		if not nullable_cells:
			kind = "NonNull" + kind
		var hint := ("nullable" if nullable_cells else "nonnull") + "_boolean_" + ("key" if integer_keys else "string") + "_row_map"
		var published := false
		for info in resource.get_property_list():
			if info.name == name:
				published = (info.type == TYPE_DICTIONARY and info.hint == PROPERTY_HINT_NONE
					and info.hint_string == "godot_kotlin:" + hint
					and (int(info.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE)
		metadata = metadata and published
		var property := _inspector_property(name)
		var field := property.find_child("KotlinValue" + kind, true, false) as TextEdit if property != null else null
		var apply := property.find_child("KotlinApplyValue" + kind, true, false) as Button if property != null else null
		var initial_text := render.call(initials[name])
		mounted = mounted and field != null and apply != null and field.text == initial_text and resource.get(name) == initials[name]
		if field == null or apply == null:
			continue
		control_ids.append(field.get_instance_id())
		var key := "1" if integer_keys else '"row"'
		var other := "2" if integer_keys else '"other"'
		var cells := PackedStringArray()
		cells.resize(257)
		cells.fill("false")
		var too_many_rows := PackedStringArray()
		for index in range(257):
			too_many_rows.append((str(index) if integer_keys else JSON.stringify(str(index))) + ": []")
		var invalid := [key + ": null", key + ": [[true]]", key + ": [true", key + ": [true] trailing", key + ": ]true[",
			key + ": [1]", key + ": [1.0]",
			key + ": [1e3]", key + ': ["true"]', key + ": [TRUE]", key + ": true",
			key + ": [" + ",".join(cells) + "]", "\n".join(too_many_rows), "x".repeat(8193),
			key + ": [true]\n" + other + ": [1]"]
		if integer_keys:
			invalid.append_array(["9223372036854775808: []", "-9223372036854775809: []", "1.0: []", '"1": []',
				"0: []\n-0: []", "1: [true]\n9223372036854775808: []",
				"%d: []\n%d: []\n%d: []" % [adjacent, adjacent + 1, adjacent]])
		else:
			var escape := String.chr(92)
			invalid.append_array(['row: []', '"a" []', '"a": []\n"' + escape + 'u0061": []',
				'"' + escape + 'u0000": []', '"' + escape + 'uD800": []',
				'"a": [true]\n"' + escape + 'u0000": []'])
		if not nullable_cells:
			invalid.append_array([key + ": [null]", key + ": [true]\n" + other + ": [null]"])
		var accepted_bad := ""
		for bad in invalid:
			field.text = bad
			apply.pressed.emit()
			if resource.get(name) != initials[name]:
				refused = false
				if accepted_bad.is_empty():
					accepted_bad = bad
		if not accepted_bad.is_empty():
			print("P5296_REFUSED_DETAIL ", name, " accepted=", accepted_bad.substr(0, 160).replace("\n", "\\n"))
		var text := render.call(expected[name])
		field.text = text
		apply.pressed.emit()
		var edited: Variant = resource.get(name)
		# Revert belongs to extension_virtuals_probe: the editor's Object.property_get_revert answers null here.
		exact = (exact and edited is Dictionary and edited == expected[name]
			and edited.get_typed_key_builtin() == key_type and edited.get_typed_value_builtin() == TYPE_ARRAY
			and edited.values().all(func(row): return row.get_typed_builtin() == inner_type)
			and resource.get_script().get_property_default_value(name) == initials[name])
		if not exact:
			print("P5296_EXACT_DETAIL ", name, " edited=", edited, " keys=", edited.get_typed_key_builtin(),
				" values=", edited.get_typed_value_builtin(), " rows=", edited.values().map(func(row): return row.get_typed_builtin()),
				" default=", resource.get_script().get_property_default_value(name))
		var history := manager.get_history_undo_redo(manager.get_object_history_id(resource))
		if history != null and history.has_undo():
			history.undo()
			undo = undo and resource.get(name) == initials[name]
			history.redo()
			redo = redo and resource.get(name) == expected[name]
		else:
			undo = false
			redo = false
		field.text = ""
		apply.pressed.emit()
		var empty: Variant = resource.get(name)
		cleared = (cleared and empty is Dictionary and empty.is_empty()
			and empty.get_typed_key_builtin() == key_type and empty.get_typed_value_builtin() == TYPE_ARRAY)
		var empty_map := func():
			var int_rows: Dictionary[int, Array] = {}
			var string_rows: Dictionary[String, Array] = {}
			return int_rows if integer_keys else string_rows
		# The bridge stores at most 256 keys of 256 cells, so the only over-limit value that can exist is one whose
		# text exceeds the editor's own 8192 characters. At the limit the widget stays editable.
		var at_limit: Dictionary = empty_map.call()
		for index in range(256):
			at_limit[index if integer_keys else str(index)] = [true, false]
		resource.set(name, at_limit)
		property.update_property()
		bounded = bounded and field.editable and not apply.disabled
		var long_row: Array = []
		long_row.resize(256)
		long_row.fill(false)
		var over_text: Dictionary = empty_map.call()
		for index in range(8):
			over_text[index if integer_keys else str(index)] = long_row
		resource.set(name, over_text)
		property.update_property()
		bounded = bounded and not field.editable and apply.disabled
		resource.set(name, initials[name])
		property.update_property()
		field.text = text
		apply.pressed.emit()
	var path := "user://p5-296-boolean-row-map-inspector-%d-%s.tres" % [OS.get_process_id(), named]
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = loaded != null
	for name in expected:
		if not persisted:
			break
		var stored: Variant = loaded.get(name)
		persisted = (stored == expected[name] and stored.get_typed_key_builtin() == (TYPE_INT if name == indexed else TYPE_STRING)
			and stored.get_typed_value_builtin() == TYPE_ARRAY
			and stored.values().all(func(row): return row.get_typed_builtin() == inner_type))
	var deleted := saved and DirAccess.remove_absolute(path) == OK
	EditorInterface.inspect_object(null)
	await _frames(4)
	var cleaned := deleted and control_ids.size() == 2 and control_ids.all(func(id): return not is_instance_id_valid(id))
	var marker := "EDITOR_BOOLEAN_ROW_MAPS" if nullable_cells else "EDITOR_NONNULL_BOOLEAN_ROW_MAPS"
	print(marker, " mounted=", mounted, " metadata=", metadata, " stock_hidden=", stock_hidden, " exact=", exact,
		" refused=", refused, " undo=", undo, " redo=", redo, " cleared=", cleared, " bounded=", bounded,
		" persisted=", persisted, " cleaned=", cleaned)
	_check(mounted and metadata and stock_hidden and exact and refused and undo and redo and cleared and bounded and persisted and cleaned,
		"Boolean row-map Inspector edit, refusal, bounds, undo/redo, persistence or cleanup failed")

func _verify_float32_rows_inspector() -> void:
	await _frames(15)
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_float32_rows.kt"))
	EditorInterface.inspect_object(resource)
	await _until(func(): return _inspector_property("nullableErrors") != null)
	var shapes := [
		["rows", "Rows", "", "", null],
		["strings", "StringRowMap", '"edited": ', '"other": ', "edited"],
		["integers", "KeyRowMap", "9007199254740993: ", "0: ", 9007199254740993],
		["errors", "KeyRowMap", "%d: " % ERR_UNAVAILABLE, "0: ", ERR_UNAVAILABLE],
		["unsignedKeys", "KeyRowMap", "18446744073709551615: ", "9223372036854775808: ", -1],
	]
	var ids: Array[int] = []
	var precise := true
	var signed_zero := true
	var refused := true
	var undone := true
	var cleared := true
	var manager := get_undo_redo()
	for shape: Array in shapes:
		for nullable: bool in [false, true]:
			var property: String = shape[0]
			if nullable:
				property = "nullable" + property[0].to_upper() + property.substr(1)
			var kind: String = ("Float" if nullable else "NonNullFloat") + shape[1]
			var widget := _inspector_property(property)
			var field := widget.find_child("KotlinValue" + kind, true, false) as TextEdit if widget else null
			var apply := widget.find_child("KotlinApplyValue" + kind, true, false) as Button if widget else null
			if field == null or apply == null:
				precise = false
				continue
			ids.append(field.get_instance_id())
			var original: Variant = resource.get(property)
			var invalid: Array[String] = ["[3.5e38]", "[1e-60]", "[-1e-60]", "[nan]", '["0.1"]']
			if not nullable:
				invalid.append("[null]")
			for bad: String in invalid:
				field.text = "%s[0.125]\n%s%s" % [shape[2], shape[3], bad]
				apply.pressed.emit()
				refused = refused and resource.get(property) == original
			if shape[0] == "unsignedKeys":
				for invalid_keys: String in ["18446744073709551616: [0.125]", "-1: [0.125]",
						"18446744073709551615: [0.125]\n18446744073709551615: [0.25]"]:
					field.text = invalid_keys
					apply.pressed.emit()
					refused = refused and resource.get(property) == original
			var cells := "[-0.0, null, 0.1, 16777217.0]" if nullable else "[-0.0, 0.1, 16777217.0]"
			field.text = "%s%s\n%s[]" % [shape[2], cells, shape[3]]
			apply.pressed.emit()
			var edited: Variant = resource.get(property)
			var row: Variant = edited[0] if shape[4] == null else edited.get(shape[4])
			var expected := [-0.0, null, 0.10000000149011612, 16777216.0] if nullable else [-0.0, 0.10000000149011612, 16777216.0]
			precise = precise and row == expected and row.get_typed_builtin() == (TYPE_NIL if nullable else TYPE_FLOAT)
			var bytes := PackedByteArray()
			bytes.resize(8)
			if row is Array and not row.is_empty() and typeof(row[0]) == TYPE_FLOAT:
				bytes.encode_double(0, row[0])
			widget.update_property()
			if shape[0] == "unsignedKeys":
				precise = precise and edited.get(-9223372036854775807 - 1) == [] and field.text.contains(shape[3] + "[]")
			signed_zero = signed_zero and bytes[7] == 0x80 and field.text.contains(shape[2] + "[-0.0,")
			var history := manager.get_history_undo_redo(manager.get_object_history_id(resource))
			if history != null and history.has_undo():
				history.undo()
				undone = undone and resource.get(property) == original
				history.redo()
				undone = undone and resource.get(property) == edited
			else:
				undone = false
			apply.pressed.emit()
			precise = precise and resource.get(property) == edited
			field.text = ""
			apply.pressed.emit()
			cleared = cleared and resource.get(property).is_empty()
	EditorInterface.inspect_object(null)
	await _frames(4)
	var cleaned := ids.size() == 10 and ids.all(func(id): return not is_instance_id_valid(id))
	print("EDITOR_FLOAT32_ROWS precise=", precise, " signed_zero=", signed_zero, " refused=", refused,
		" undo_redo=", undone, " cleared=", cleared, " cleaned=", cleaned)
	_check(precise and signed_zero and refused and undone and cleared and cleaned, "Float32 rows lost precision or lifecycle")
	print("EDITOR_FLOAT32_ROWS_RESULT failures=", failures)
	get_tree().quit(failures)

func _verify_outline_rows_editor() -> void:
	await _frames(15)
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_outline_rows.kt"))
	var original: Array[PackedVector2Array] = [PackedVector2Array([Vector2.ZERO, Vector2(1.5, 0.0)])]
	var replacement: Array[PackedVector2Array] = [PackedVector2Array([Vector2(-3.25, 9.5), Vector2(3.5, 0.0)])]
	resource.set("outlines", original)
	EditorInterface.inspect_object(resource)
	await _until(func(): return _inspector_property("outlines") != null)
	var outer := _inspector_property("outlines")
	var metadata := false
	for property: Dictionary in resource.get_property_list():
		if property.name == "outlines":
			metadata = (property.type == TYPE_ARRAY and property.hint == PROPERTY_HINT_TYPE_STRING and property.hint_string == "35:"
				and (property.usage & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR))
	var edited := false
	var undo_redo := false
	var editor_id := outer.get_instance_id() if outer else 0
	if outer != null:
		for child in outer.get_children():
			if child is Button and child.toggle_mode:
				child.button_pressed = true
				child.pressed.emit()
				break
		await _frames(4)
		for row in outer.find_children("*", "EditorProperty", true, false):
			if row.get_edited_property() == &"indices/0":
				row.emit_changed(&"indices/0", replacement[0])
				break
		var saved: Variant = resource.get("outlines")
		edited = saved == replacement and saved.get_typed_builtin() == TYPE_PACKED_VECTOR2_ARRAY
		var manager := get_undo_redo()
		var history := manager.get_history_undo_redo(manager.get_object_history_id(resource))
		if history != null and history.has_undo():
			history.undo()
			undo_redo = resource.get("outlines") == original
			history.redo()
			undo_redo = undo_redo and resource.get("outlines") == replacement
	var routes: Dictionary[String, PackedVector3Array] = {
		"route": PackedVector3Array([Vector3.ZERO, Vector3(3, 4, 0)]), "empty": PackedVector3Array(),
	}
	await _verify_packed_map_editor(resource, "namedRoutes", routes,
		PackedVector3Array([Vector3(5, 6.25, 3)]), TYPE_PACKED_VECTOR3_ARRAY, "EDITOR_PACKED_VECTOR3_MAP")
	var palettes: Dictionary[String, PackedColorArray] = {
		"palette": PackedColorArray([Color.RED, Color.GREEN]), "empty": PackedColorArray(),
	}
	await _verify_packed_map_editor(resource, "namedPalettes", palettes,
		PackedColorArray([Color(2, 0.25, 0.75)]), TYPE_PACKED_COLOR_ARRAY, "EDITOR_PACKED_COLOR_MAP")
	EditorInterface.inspect_object(null)
	await _frames(4)
	var cleaned := editor_id != 0 and not is_instance_id_valid(editor_id)
	print("EDITOR_OUTLINE_ROWS metadata=", metadata, " edited=", edited, " undo_redo=", undo_redo, " cleaned=", cleaned)
	_check(metadata and edited and undo_redo and cleaned, "packed Vector2 outlines lost Inspector typing, editing or cleanup")
	print("EDITOR_OUTLINE_ROWS_RESULT failures=", failures)
	get_tree().quit(failures)


func _verify_packed_byte_rows_editor() -> void:
	await _frames(15)
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_packed_byte_rows.kt"))
	var initial: Array[PackedByteArray] = [PackedByteArray([0, 127, 128, 255]), PackedByteArray()]
	var replacement: Array[PackedByteArray] = [PackedByteArray([255, 16, 128, 0]), PackedByteArray()]
	resource.set("chunks", initial)
	EditorInterface.inspect_object(resource)
	await _until(func(): return _inspector_property("chunks") != null)
	var outer := _inspector_property("chunks")
	var metadata := resource.get_property_list().any(func(info):
		return (info.name == &"chunks" and info.type == TYPE_ARRAY and info.hint == PROPERTY_HINT_TYPE_STRING
			and info.hint_string == "%d:" % TYPE_PACKED_BYTE_ARRAY
			and (info.usage & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)))
	var edited := false
	var undo_redo := false
	var editor_id := outer.get_instance_id() if outer else 0
	if outer != null:
		for child in outer.get_children():
			if child is Button and child.toggle_mode:
				child.button_pressed = true
				child.pressed.emit()
				break
		await _frames(4)
		for row in outer.find_children("*", "EditorProperty", true, false):
			if row.get_edited_property() == &"indices/0":
				row.emit_changed(&"indices/0", replacement[0])
				break
		var stored: Variant = resource.get("chunks")
		edited = stored == replacement and stored.get_typed_builtin() == TYPE_PACKED_BYTE_ARRAY
		var manager := get_undo_redo()
		var history := manager.get_history_undo_redo(manager.get_object_history_id(resource))
		if history != null and history.has_undo():
			history.undo()
			undo_redo = resource.get("chunks") == initial
			history.redo()
			undo_redo = undo_redo and resource.get("chunks") == replacement
	await _verify_packed_byte_map_editor(resource)
	EditorInterface.inspect_object(null)
	await _frames(4)
	var cleaned := editor_id != 0 and not is_instance_id_valid(editor_id)
	print("EDITOR_PACKED_BYTE_ROWS metadata=", metadata, " edited=", edited, " undo_redo=", undo_redo, " cleaned=", cleaned)
	_check(metadata and edited and undo_redo and cleaned, "packed GLTF buffers lost Inspector typing, editing or cleanup")
	print("EDITOR_PACKED_BYTE_ROWS_RESULT failures=", failures)
	get_tree().quit(failures)



func _verify_packed_byte_map_editor(resource: Resource) -> void:
	var initial: Dictionary[String, PackedByteArray] = {"mesh": PackedByteArray([0, 128, 255]), "empty": PackedByteArray()}
	await _verify_packed_map_editor(resource, "chunksByName", initial,
		PackedByteArray([255, 0, 128]), TYPE_PACKED_BYTE_ARRAY, "EDITOR_PACKED_BYTE_MAP")


func _verify_named_2d_paths_editor() -> void:
	await _frames(15)
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_named_paths_2d.kt"))
	var initial: Dictionary[String, PackedVector2Array] = {
		"楼🎮": PackedVector2Array([Vector2.ZERO, Vector2(3, 4)]),
		"empty": PackedVector2Array(),
	}
	EditorInterface.inspect_object(resource)
	await _verify_packed_map_editor(resource, "namedPaths", initial,
		PackedVector2Array([Vector2(5, 6.25)]), TYPE_PACKED_VECTOR2_ARRAY, "EDITOR_NAMED_2D_PATHS")
	print("EDITOR_NAMED_2D_PATHS_RESULT failures=", failures)
	get_tree().quit(failures)

func _verify_named_mesh_indices_editor() -> void:
	await _frames(15)
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_named_mesh_indices.kt"))
	var initial: Dictionary[String, PackedInt32Array] = {
		"面🎮": PackedInt32Array([0, 1, 2, 0, 2, 3]),
		"empty": PackedInt32Array(),
	}
	EditorInterface.inspect_object(resource)
	await _verify_packed_map_editor(resource, "namedIndices", initial,
		PackedInt32Array([0, 2, -2147483648, 2147483647]), TYPE_PACKED_INT32_ARRAY, "EDITOR_NAMED_MESH_INDICES")
	print("EDITOR_NAMED_MESH_INDICES_RESULT failures=", failures)
	get_tree().quit(failures)

func _verify_named_translation_rows_editor() -> void:
	await _frames(15)
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_named_translation_rows.kt"))
	var initial: Dictionary[String, PackedStringArray] = {
		"fr": PackedStringArray(["Sauvegarder 💾", "Quitter"]),
		"empty": PackedStringArray(),
	}
	EditorInterface.inspect_object(resource)
	await _verify_packed_map_editor(resource, "messages", initial,
		PackedStringArray(["Enregistrer", "Quitter"]), TYPE_PACKED_STRING_ARRAY, "EDITOR_NAMED_TRANSLATION_ROWS")
	print("EDITOR_NAMED_TRANSLATION_ROWS_RESULT failures=", failures)
	get_tree().quit(failures)

func _verify_named_animation_samples_editor() -> void:
	await _frames(15)
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_named_animation_samples.kt"))
	var values: Dictionary[String, PackedFloat32Array] = {
		"走🎮": PackedFloat32Array([0.0, 8.0, 16.0]),
		"empty": PackedFloat32Array(),
	}
	var times: Dictionary[String, PackedFloat64Array] = {
		"走🎮": PackedFloat64Array([0.25, 1.25, 2.5]),
		"empty": PackedFloat64Array(),
	}
	EditorInterface.inspect_object(resource)
	await _verify_packed_map_editor(resource, "sampleValues", values,
		PackedFloat32Array([2.5, 8.25, 13.75]), TYPE_PACKED_FLOAT32_ARRAY, "EDITOR_NAMED_ANIMATION_VALUES")
	EditorInterface.inspect_object(resource)
	await _verify_packed_map_editor(resource, "sampleTimes", times,
		PackedFloat64Array([0.25, 1.0000000000000002, 2.75]), TYPE_PACKED_FLOAT64_ARRAY, "EDITOR_NAMED_ANIMATION_TIMES")
	print("EDITOR_NAMED_ANIMATION_SAMPLES_RESULT failures=", failures)
	get_tree().quit(failures)

func _verify_named_astar_routes_editor() -> void:
	await _frames(15)
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_named_astar_routes.kt"))
	var initial: Dictionary[String, PackedInt64Array] = {
		"路🎮": PackedInt64Array([9007199254740993, 9007199254740997, 9223372036854775806]),
		"empty": PackedInt64Array(),
	}
	EditorInterface.inspect_object(resource)
	await _verify_packed_map_editor(resource, "namedRoutes", initial,
		PackedInt64Array([-9223372036854775807 - 1, 9223372036854775807]), TYPE_PACKED_INT64_ARRAY, "EDITOR_NAMED_ASTAR_ROUTES")
	print("EDITOR_NAMED_ASTAR_ROUTES_RESULT failures=", failures)
	get_tree().quit(failures)

func _verify_named_mesh_tangents_editor() -> void:
	await _frames(15)
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_named_mesh_tangents.kt"))
	var initial: Dictionary[String, PackedVector4Array] = {
		"切线🎮": PackedVector4Array([Vector4(1, 0, 0, 1), Vector4(0, 1, 0, -1), Vector4(-1, 0, 0, 1)]),
		"empty": PackedVector4Array(),
	}
	EditorInterface.inspect_object(resource)
	await _verify_packed_map_editor(resource, "namedTangents", initial,
		PackedVector4Array([Vector4(0.25, 1.0, 0.0, -1.0)]), TYPE_PACKED_VECTOR4_ARRAY, "EDITOR_NAMED_MESH_TANGENTS")
	print("EDITOR_NAMED_MESH_TANGENTS_RESULT failures=", failures)
	get_tree().quit(failures)

func _verify_packed_map_editor(resource: Resource, name: String, initial: Dictionary, replacement: Variant,
		value_type: int, marker: String) -> void:
	resource.set(name, initial)
	await _until(func(): return _inspector_property(name) != null)
	var widget := _inspector_property(name)
	var metadata := resource.get_property_list().any(func(info):
		return (str(info.name) == name and info.type == TYPE_DICTIONARY
			and info.hint == PROPERTY_HINT_TYPE_STRING and info.hint_string == "%d:;%d:" % [TYPE_STRING, value_type]
			and (info.usage & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)))
	var edited := false
	var undo_redo := false
	var widget_id := widget.get_instance_id() if widget else 0
	if widget:
		for child in widget.get_children():
			if child is Button and child.toggle_mode:
				child.button_pressed = true
				child.pressed.emit()
				break
		await _frames(4)
		for row in widget.find_children("*", "EditorProperty", true, false):
			if row.get_edited_property() == &"indices/0":
				row.emit_changed(&"indices/0", replacement)
				break
		var current: Variant = resource.get(name)
		var expected := initial.duplicate()
		expected[initial.keys()[0]] = replacement
		edited = (current is Dictionary and current.get_typed_key_builtin() == TYPE_STRING
			and current.get_typed_value_builtin() == value_type
			and current == expected)
		var manager := get_undo_redo()
		var history := manager.get_history_undo_redo(manager.get_object_history_id(resource))
		if history != null and history.has_undo():
			history.undo()
			undo_redo = resource.get(name) == initial
			history.redo()
			undo_redo = undo_redo and resource.get(name) == current
	EditorInterface.inspect_object(null)
	await _frames(4)
	var cleaned := widget_id != 0 and not is_instance_id_valid(widget_id)
	print(marker, " metadata=", metadata, " edited=", edited, " undo_redo=", undo_redo, " cleaned=", cleaned)
	_check(metadata and edited and undo_redo and cleaned, name + " lost Inspector typing, editing or cleanup")

func _verify_nullable_ulong_rows_inspector() -> void:
	await _frames(15)
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_nullable_ulong_rows.kt"))
	var high := -9223372036854775807 - 1
	var cases := {
		"rows": ["NullableULongRows", "rows", "[null, 18446744073709551615]\n[]", "[18446744073709551615, null]\n[9223372036854775808]",
			[[-1, null], [high]], "[18446744073709551616, null]"],
		"namedRows": ["ULongStringRowMap", "string_row_map", "\"default\": [9223372036854775808, null]",
			"\"selected\": [18446744073709551615, null]", {"selected": [-1, null]}, "\"bad\": [-1, null]"],
		"keyedRows": ["ULongKeyRowMap", "key_row_map", "0: [null, 0]\n18446744073709551615: [9223372036854775808, null]",
			"9223372036854775808: [null]\n18446744073709551615: [18446744073709551615, null]",
			{high: [null], -1: [-1, null]}, "18446744073709551616: [null]"],
		"signedRows": ["NonNullULongKeyRowMap", "signed_key_row_map",
			"-9223372036854775807: [18446744073709551615]\n-1: [0]",
			"-9223372036854775808: [18446744073709551615]\n9223372036854775807: [0]", {high: [-1], 9223372036854775807: [0]},
			["-9223372036854775809: [0]", "-1: [null]", "-1: [0]\n-1: [1]"], false],
		"signedNullableRows": ["ULongKeyRowMap", "signed_key_row_map",
			"-9223372036854775807: [null]\n-1: [9223372036854775808, null]",
			"-9223372036854775808: [null, 18446744073709551615]\n9223372036854775807: []",
			{high: [null, -1], 9223372036854775807: []},
			["9223372036854775808: [0]", "-1: [-1]", "-1: [18446744073709551616]"], true],
	}
	var ids: Array[int] = []
	var mounted := true
	var exact := true
	var refused := true
	var undo_redo := true
	var persisted := true
	EditorInterface.inspect_object(resource)
	await _until(func(): return _inspector_property("keyedRows") != null)
	for property: String in cases:
		var spec: Array = cases[property]
		var editor := _inspector_property(property)
		var field := editor.find_child("KotlinExactInt64" + spec[0], true, false) as TextEdit if editor else null
		var apply := editor.find_child("KotlinApplyExactInt64" + spec[0], true, false) as Button if editor else null
		var nullable: bool = spec[6] if spec.size() > 6 else true
		var hint := "godot_kotlin:%s_ulong_%s" % ["nullable" if nullable else "nonnull", spec[1]]
		var hinted := resource.get_property_list().any(func(info): return info.name == property and info.hint_string == hint)
		mounted = mounted and field != null and apply != null and hinted
		if field == null or apply == null:
			continue
		ids.append(field.get_instance_id())
		var initial: Variant = resource.get(property)
		var script_default: Variant = resource.get_script().get_property_default_value(StringName(property))
		exact = exact and field.text == spec[2] and script_default == initial
		var manager := get_undo_redo()
		var history_id := manager.get_object_history_id(resource)
		var history := manager.get_history_undo_redo(history_id)
		var version := history.get_version() if history != null else -1
		var bad_inputs: Array = spec[5] if spec[5] is Array else [spec[5]]
		for bad: String in bad_inputs:
			field.text = bad
			apply.pressed.emit()
			history = manager.get_history_undo_redo(history_id)
			refused = refused and resource.get(property) == initial and (history.get_version() if history != null else -1) == version
		field.text = spec[3]
		apply.pressed.emit()
		editor.update_property()
		exact = exact and field.text == spec[3] and resource.get(property) == spec[4]
		history = manager.get_history_undo_redo(history_id)
		if history == null or not history.has_undo():
			undo_redo = false
		else:
			history.undo()
			undo_redo = undo_redo and resource.get(property) == initial
			history.redo()
			undo_redo = undo_redo and resource.get(property) == spec[4]

	var path := "user://nullable-ulong-row-inspector-%d.tres" % OS.get_process_id()
	if ResourceSaver.save(resource, path) == OK:
		var restored := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
		for property: String in cases:
			persisted = persisted and restored != null and restored.get(property) == cases[property][4]
		persisted = DirAccess.remove_absolute(path) == OK and persisted
	else:
		persisted = false
	EditorInterface.inspect_object(null)
	await _frames(4)
	var cleaned := ids.size() == cases.size()
	for id in ids:
		cleaned = cleaned and not is_instance_id_valid(id)
	_check(mounted and exact and refused and undo_redo and persisted and cleaned, "nullable unsigned rows Inspector boundary")
	print("EDITOR_NULLABLE_ULONG_ROWS mounted=", mounted, " exact=", exact, " refused=", refused,
		" undo_redo=", undo_redo, " persisted=", persisted, " cleaned=", cleaned)
	print("EDITOR_NULLABLE_ULONG_ROWS_RESULT failures=", failures)
	get_tree().quit(failures)


func _verify_ulong_key_rows_inspector() -> void:
	await _frames(15)
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_ulong_key_rows.kt"))
	var property := &"keyedRows"
	var initial := {0: [0], -1: [-9223372036854775807 - 1]}
	var expected := {0: [], 9223372036854775807: [0], -9223372036854775807 - 1: [-1, -2], -1: [-9223372036854775807 - 1]}
	var text := "0: []\n9223372036854775807: [0]\n9223372036854775808: [18446744073709551615, 18446744073709551614]\n18446744073709551615: [9223372036854775808]"
	var metadata := resource.get_property_list().any(func(info):
		return info.name == property and info.type == TYPE_DICTIONARY \
			and info.hint_string == "godot_kotlin:nonnull_ulong_key_row_map" \
			and (info.usage & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE)
	EditorInterface.inspect_object(resource)
	await _until(func(): return _inspector_property(str(property)) != null)
	var widget := _inspector_property(str(property))
	var field := widget.find_child("KotlinExactInt64NonNullULongKeyRowMap", true, false) as TextEdit if widget else null
	var apply := widget.find_child("KotlinApplyExactInt64NonNullULongKeyRowMap", true, false) as Button if widget else null
	var mounted := field != null and apply != null
	var field_id := field.get_instance_id() if mounted else 0
	var edited := false
	var refused := false
	var undo_redo := false
	var removed := false
	if mounted:
		# Placeholders expose authored defaults through Script, not Object's live revert hook.
		var script_default: Variant = resource.get_script().get_property_default_value(property)
		metadata = (field.text == "0: [0]\n18446744073709551615: [9223372036854775808]"
			and resource.get(property) == initial and script_default is Dictionary and script_default == initial
			and script_default.get_typed_key_builtin() == TYPE_INT and script_default.get_typed_value_builtin() == TYPE_ARRAY
			and script_default.values().all(func(row): return row.get_typed_builtin() == TYPE_INT)) and metadata
		var manager := get_undo_redo()
		var history_id := manager.get_object_history_id(resource)
		var history := manager.get_history_undo_redo(history_id)
		var version := history.get_version() if history != null else -1
		var invalid := ["-1: [0]", "-0: []", "18446744073709551616: [0]", "1.0: []", "1e2: []", "2: [null]",
			"2: [-1]", "2: [18446744073709551616]", "00: []", "18446744073709551615: []\n018446744073709551615: []"]
		refused = true
		for entry: String in invalid:
			field.text = "0: [0]\n" + entry
			apply.pressed.emit()
			refused = resource.get(property) == initial and refused
		history = manager.get_history_undo_redo(history_id)
		refused = (history.get_version() if history != null else -1) == version and refused
		field.text = text
		apply.pressed.emit()
		widget.update_property()
		var actual: Variant = resource.get(property)
		edited = actual is Dictionary and actual == expected and field.text == text \
			and actual.get_typed_key_builtin() == TYPE_INT and actual.get_typed_value_builtin() == TYPE_ARRAY \
			and actual.values().all(func(row): return row.get_typed_builtin() == TYPE_INT)
		history = manager.get_history_undo_redo(history_id)
		if history != null and history.has_undo():
			history.undo()
			undo_redo = resource.get(property) == initial
			history.redo()
			undo_redo = resource.get(property) == expected and undo_redo
		field.text = ""
		apply.pressed.emit()
		var empty: Variant = resource.get(property)
		edited = empty is Dictionary and empty.is_empty() and empty.get_typed_key_builtin() == TYPE_INT \
			and empty.get_typed_value_builtin() == TYPE_ARRAY and edited
		field.text = text
		apply.pressed.emit()
		var path := "user://ulong-key-rows-inspector-%d.tres" % OS.get_process_id()
		var saved := ResourceSaver.save(resource, path) == OK
		var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
		edited = loaded != null and loaded.get(property) == expected and edited
		removed = saved and DirAccess.remove_absolute(path) == OK
	EditorInterface.inspect_object(null)
	await _frames(4)
	var cleaned := mounted and removed and not is_instance_id_valid(field_id)
	print("EDITOR_ULONG_KEY_ROWS metadata=", metadata, " edited=", edited, " refused=", refused,
		" undo_redo=", undo_redo, " cleaned=", cleaned)
	_check(metadata and edited and refused and undo_redo and cleaned, "full-width ULong key and cell Inspector boundary failed")
	print("EDITOR_ULONG_KEY_ROWS_RESULT failures=", failures)
	get_tree().quit(failures)


func _verify_ulong_rows_inspector() -> void:
	await _frames(15)
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_ulong_rows.kt"))
	EditorInterface.inspect_object(resource)
	var mounted := await _until(func():
		return _inspector_property("rows") != null and _inspector_property("namedRows") != null)
	var raw := [0, 9223372036854775807, -9223372036854775807 - 1, -2, -1]
	var decimal_row := "[0, 9223372036854775807, 9223372036854775808, 18446744073709551614, 18446744073709551615]"
	var fixtures := [
		["rows", "ULongRows", "[0, 18446744073709551615]\n[]", decimal_row + "\n[]", [raw, []]],
		["namedRows", "NonNullULongStringRowMap", '"defaults": [9223372036854775808]',
			'"values": ' + decimal_row + '\n"empty": []', {"values": raw, "empty": []}],
	]
	var ids: Array[int] = []
	var exact := true
	var refused := true
	var undo_redo := true
	var cleared := true
	var expected := {}
	var manager := get_undo_redo()
	var history_id := manager.get_object_history_id(resource)
	for fixture in fixtures:
		var property: String = fixture[0]
		var kind: String = fixture[1]
		var widget := _inspector_property(property)
		var field := widget.find_child("KotlinExactInt64" + kind, true, false) as TextEdit if widget else null
		var apply := widget.find_child("KotlinApplyExactInt64" + kind, true, false) as Button if widget else null
		if field == null or apply == null:
			mounted = false
			continue
		ids.append(field.get_instance_id())
		mounted = field.text == fixture[2] and mounted
		var prior: Variant = resource.get(property)
		var history := manager.get_history_undo_redo(history_id)
		var version := history.get_version() if history != null else -1
		var failures_to_reject := ["18446744073709551616", "-1", "-0", "null", "1.0", "1e2", '"1"']
		for invalid: String in failures_to_reject:
			field.text = '[0]\n[%s]' % invalid if property == "rows" else '"ok": [0]\n"bad": [%s]' % invalid
			apply.pressed.emit()
			refused = resource.get(property) == prior and refused
		history = manager.get_history_undo_redo(history_id)
		refused = (history.get_version() if history != null else -1) == version and refused
		field.text = fixture[3]
		apply.pressed.emit()
		widget.update_property()
		var actual: Variant = resource.get(property)
		var rows: Array = actual.values() if actual is Dictionary else (actual if actual is Array else [])
		exact = actual == fixture[4] and field.text == fixture[3] and rows.all(
			func(row): return row is Array and row.get_typed_builtin() == TYPE_INT) and exact
		history = manager.get_history_undo_redo(history_id)
		if history == null or not history.has_undo():
			undo_redo = false
		else:
			history.undo()
			undo_redo = resource.get(property) == prior and undo_redo
			history.redo()
			undo_redo = resource.get(property) == fixture[4] and undo_redo
		field.text = ""
		apply.pressed.emit()
		var empty: Variant = resource.get(property)
		cleared = (empty is Array and empty.is_empty() and empty.get_typed_builtin() == TYPE_ARRAY
			if property == "rows" else empty is Dictionary and empty.is_empty() and empty.get_typed_value_builtin() == TYPE_ARRAY) and cleared
		field.text = fixture[3]
		apply.pressed.emit()
		expected[property] = fixture[4]
	var persisted := expected.size() == fixtures.size()
	var deleted := true
	for suffix in ["tres", "res"]:
		var path := "user://ulong-rows-inspector-%d.%s" % [OS.get_process_id(), suffix]
		var saved := ResourceSaver.save(resource, path) == OK
		var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
		persisted = loaded != null and expected.keys().all(func(key):
			return loaded.get(key) == expected[key]) and persisted
		deleted = saved and DirAccess.remove_absolute(path) == OK and deleted
	EditorInterface.inspect_object(null)
	await _frames(4)
	var cleaned := deleted and ids.size() == fixtures.size() and ids.all(func(id): return not is_instance_id_valid(id))
	print("EDITOR_ULONG_ROWS mounted=", mounted, " exact=", exact, " refused=", refused,
		" undo_redo=", undo_redo, " cleared=", cleared, " persisted=", persisted, " cleaned=", cleaned)
	_check(mounted and exact and refused and undo_redo and cleared and persisted and cleaned,
		"full-width unsigned row Inspector boundary failed")
	print("EDITOR_ULONG_ROWS_RESULT failures=", failures)
	get_tree().quit(failures)


func _verify_int32_rows_inspector() -> void:
	await _frames(15)
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_int32_rows.kt"))
	EditorInterface.inspect_object(resource)
	await _until(func(): return _inspector_property("unsignedNullableRows") != null)
	var ids: Array[int] = []
	var exact := true
	var refused := true
	var undone := true
	var cleared := true
	var manager := get_undo_redo()
	var fields := {"rows": [-2147483648, 2147483647], "nullableRows": [-2147483648, 2147483647]}
	for width in [["Byte", -128, 127], ["UByte", 0, 255], ["Short", -32768, 32767],
		["UShort", 0, 65535], ["UInt", 0, 4294967295]]:
		for prefix: String in ["strict", "nullable"]:
			fields[prefix + width[0]] = [width[1], width[2]]
	for property: String in fields:
		var nullable := property.begins_with("nullable")
		var low: int = fields[property][0]
		var high: int = fields[property][1]
		var widget := _inspector_property(property)
		var kind := "Rows" if nullable else "NonNullRows"
		var field := widget.find_child("KotlinExactInt64" + kind, true, false) as TextEdit if widget else null
		var apply := widget.find_child("KotlinApplyExactInt64" + kind, true, false) as Button if widget else null
		if field == null or apply == null:
			exact = false
			continue
		ids.append(field.get_instance_id())
		var prior: Variant = resource.get(property)
		var invalid := ["[0]\n[%d]" % (high + 1), "[%d]" % (low - 1), "[2.0]", '["2"]']
		if not nullable:
			invalid.append("[null]")
		for candidate: String in invalid:
			field.text = candidate
			apply.pressed.emit()
			refused = refused and resource.get(property) == prior
		var row: Array = [high, null, low] if nullable else [high, low]
		var expected := [row, []]
		field.text = (("[%d, null, %d]" if nullable else "[%d, %d]") % [high, low]) + "\n[]"
		apply.pressed.emit()
		var actual: Variant = resource.get(property)
		exact = exact and actual == expected and actual.get_typed_builtin() == TYPE_ARRAY
		exact = exact and actual[0].get_typed_builtin() == (TYPE_NIL if nullable else TYPE_INT)
		var history := manager.get_history_undo_redo(manager.get_object_history_id(resource))
		if history != null and history.has_undo():
			history.undo()
			undone = undone and resource.get(property) == prior
			history.redo()
			undone = undone and resource.get(property) == expected
		else:
			undone = false
		field.text = ""
		apply.pressed.emit()
		var empty: Variant = resource.get(property)
		cleared = cleared and empty is Array and empty.is_empty() and empty.get_typed_builtin() == TYPE_ARRAY
	for property: String in ["unsignedRows", "unsignedNullableRows"]:
		var nullable := property == "unsignedNullableRows"
		var widget := _inspector_property(property)
		var kind := "Int32KeyRowMap" if nullable else "NonNullInt32KeyRowMap"
		var field := widget.find_child("KotlinExactInt64" + kind, true, false) as TextEdit if widget else null
		var apply := widget.find_child("KotlinApplyExactInt64" + kind, true, false) as Button if widget else null
		if field == null or apply == null:
			exact = false
			continue
		ids.append(field.get_instance_id())
		var prior: Variant = resource.get(property)
		var invalid := ["18446744073709551616: []", "-1: []", "0: []\n0: []",
			"0: []\n18446744073709551615: [2147483648]", "18446744073709551615: [-2147483649]"]
		if not nullable:
			invalid.append("18446744073709551615: [null]")
		for candidate: String in invalid:
			field.text = candidate
			apply.pressed.emit()
			refused = refused and resource.get(property) == prior
		var row := [2147483647, null, -2147483648] if nullable else [2147483647, -2147483648]
		var expected := {-1: row, -9223372036854775807 - 1: [], 0: []}
		var cells := "[2147483647, null, -2147483648]" if nullable else "[2147483647, -2147483648]"
		field.text = "18446744073709551615: %s\n9223372036854775808: []\n0: []" % cells
		apply.pressed.emit()
		var edited: Variant = resource.get(property)
		exact = exact and edited == expected and edited[-1].get_typed_builtin() == (TYPE_NIL if nullable else TYPE_INT)
		var history := manager.get_history_undo_redo(manager.get_object_history_id(resource))
		if history != null and history.has_undo():
			history.undo()
			undone = undone and resource.get(property) == prior
			history.redo()
			undone = undone and resource.get(property) == expected
		else:
			undone = false
		field.text = ""
		apply.pressed.emit()
		cleared = cleared and resource.get(property).is_empty()
	for width in [["Byte", "-128", "127", "-129"], ["UByte", "0", "255", "-1"],
		["Short", "-32768", "32767", "32768"], ["UShort", "0", "65535", "65536"],
		["Int", "-2147483648", "2147483647", "2147483648"], ["UInt", "0", "4294967295", "-1"],
		["ULong", "9223372036854775808", "18446744073709551615", "18446744073709551616"]]:
		for nullable in [false, true]:
			var property: String = ("optional" if nullable else "required") + width[0] + "Keys"
			var widget := _inspector_property(property)
			var kind := "KeyMap" if nullable else "NonNullKeyMap"
			var field := widget.find_child("KotlinExactInt64" + kind, true, false) as TextEdit if widget else null
			var apply := widget.find_child("KotlinApplyExactInt64" + kind, true, false) as Button if widget else null
			if field == null or apply == null:
				exact = false
				continue
			ids.append(field.get_instance_id())
			var prior: Variant = resource.get(property)
			for invalid in ["%s: -1" % width[3], "%s: 1\n%s: 2" % [width[1], width[1]], "0: 9223372036854775808"]:
				field.text = invalid
				apply.pressed.emit()
				refused = refused and resource.get(property) == prior
			var first: int = (-9223372036854775807 - 1) if width[0] == "ULong" else int(width[1])
			var second: int = -1 if width[0] == "ULong" else int(width[2])
			var expected: Dictionary = {first: null if nullable else -9223372036854775807 - 1, second: 9223372036854775807}
			field.text = "%s: %s\n%s: 9223372036854775807" % [width[1], "null" if nullable else "-9223372036854775808", width[2]]
			apply.pressed.emit()
			exact = exact and resource.get(property) == expected
			var history := manager.get_history_undo_redo(manager.get_object_history_id(resource))
			if history and history.has_undo():
				history.undo()
				undone = undone and resource.get(property) == prior
				history.redo()
				undone = undone and resource.get(property) == expected
			else:
				undone = false
			field.text = ""
			apply.pressed.emit()
			cleared = cleared and resource.get(property) == {}
	var domains := {"Byte": [-128, 127, "128"], "UByte": [0, 255, "256"],
		"Short": [-32768, 32767, "32768"], "UShort": [0, 65535, "65536"],
		"Int": [-2147483648, 2147483647, "2147483648"], "UInt": [0, 4294967295, "4294967296"],
		"ULong": [-9223372036854775807 - 1, -1, "18446744073709551616"]}
	var checked_pairs := 0
	for key: String in domains.keys() + ["Long"]:
		var key_domain: Array = [-9223372036854775807 - 1, 9223372036854775807, "9223372036854775808"] if key == "Long" else domains[key]
		var key_text := String.num_uint64(key_domain[1]) if key == "ULong" else str(key_domain[1])
		for cell: String in domains:
			var cell_domain: Array = domains[cell]
			var cell_text := String.num_uint64(cell_domain[1]) if cell == "ULong" else str(cell_domain[1])
			for nullable in [false, true]:
				if key == "Long" and nullable:
					continue
				var name: String = ("optional" if nullable else "required") + key + "To" + cell
				var widget := _inspector_property(name)
				var kind := "KeyMap" if nullable else "NonNullKeyMap"
				var field := widget.find_child("KotlinExactInt64" + kind, true, false) as TextEdit if widget else null
				var apply := widget.find_child("KotlinApplyExactInt64" + kind, true, false) as Button if widget else null
				if not field or not apply:
					continue
				ids.append(field.get_instance_id())
				var wanted := {key_domain[1]: cell_domain[1]}
				var text := "%s: %s" % [key_text, cell_text]
				if nullable:
					wanted[1] = null
					text += "\n1: null"
				field.text = text
				apply.pressed.emit()
				if resource.get(name) != wanted:
					continue
				widget.update_property()
				if not field.text.contains("%s: %s" % [key_text, cell_text]):
					continue
				var history := manager.get_history_undo_redo(manager.get_object_history_id(resource))
				if not history or not history.has_undo():
					continue
				history.undo()
				if resource.get(name) != {}:
					continue
				history.redo()
				if resource.get(name) != wanted:
					continue
				var version := history.get_version()
				var rejected := true
				for invalid in ["%s: 0" % key_domain[2], "%s: %s" % [key_text, cell_domain[2]], "1: 0\n1: 1"]:
					field.text = invalid
					apply.pressed.emit()
					rejected = rejected and resource.get(name) == wanted and history.get_version() == version
				field.text = ""
				apply.pressed.emit()
				if rejected and resource.get(name) == {}:
					checked_pairs += 1
	print("EDITOR_FLAT_INTEGER_PAIRS checked=", checked_pairs, " expected=105")
	exact = exact and checked_pairs == 105
	EditorInterface.inspect_object(null)
	await _frames(4)
	var cleaned := ids.size() == 133 and ids.all(func(id): return not is_instance_id_valid(id))
	print("EDITOR_INT32_ROWS exact=", exact, " refused=", refused, " undo_redo=", undone,
		" cleared=", cleared, " cleaned=", cleaned)
	_check(exact and refused and undone and cleared and cleaned, "Int32 row Inspector boundary failed")
	print("EDITOR_INT32_ROWS_RESULT failures=", failures)
	get_tree().quit(failures)


func _verify_unsigned_boolean_rows_inspector() -> void:
	await _frames(15)
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_unsigned_boolean_rows.kt"))
	EditorInterface.inspect_object(resource)
	await _until(func(): return _inspector_property("nullableFlags") != null)
	var ids: Array[int] = []
	var exact := true
	var refused := true
	var undone := true
	var cleared := true
	var manager := get_undo_redo()
	for property: String in ["flags", "nullableFlags"]:
		var nullable := property == "nullableFlags"
		var widget := _inspector_property(property)
		var kind := "BooleanKeyRowMap" if nullable else "NonNullBooleanKeyRowMap"
		var field := widget.find_child("KotlinValue" + kind, true, false) as TextEdit if widget else null
		var apply := widget.find_child("KotlinApplyValue" + kind, true, false) as Button if widget else null
		if field == null or apply == null:
			exact = false
			continue
		ids.append(field.get_instance_id())
		var prior: Variant = resource.get(property)
		var invalid := ["18446744073709551616: []", "-1: []", "0: []\n0: []",
			"0: []\n18446744073709551615: [1]", '18446744073709551615: ["false"]']
		if not nullable:
			invalid.append("18446744073709551615: [null]")
		for candidate: String in invalid:
			field.text = candidate
			apply.pressed.emit()
			refused = refused and resource.get(property) == prior
		var row := [true, null, false] if nullable else [true, false]
		var expected := {-1: row, -9223372036854775807 - 1: [], 0: []}
		var cells := "[true, null, false]" if nullable else "[true, false]"
		field.text = "18446744073709551615: %s\n9223372036854775808: []\n0: []" % cells
		apply.pressed.emit()
		var edited: Variant = resource.get(property)
		exact = exact and edited == expected and edited[-1].get_typed_builtin() == (TYPE_NIL if nullable else TYPE_BOOL)
		var history := manager.get_history_undo_redo(manager.get_object_history_id(resource))
		if history != null and history.has_undo():
			history.undo()
			undone = undone and resource.get(property) == prior
			history.redo()
			undone = undone and resource.get(property) == expected
		else:
			undone = false
		field.text = ""
		apply.pressed.emit()
		cleared = cleared and resource.get(property).is_empty()
	EditorInterface.inspect_object(null)
	await _frames(4)
	var cleaned := ids.size() == 2 and ids.all(func(id): return not is_instance_id_valid(id))
	print("EDITOR_UNSIGNED_BOOLEAN_ROWS exact=", exact, " refused=", refused, " undo_redo=", undone,
		" cleared=", cleared, " cleaned=", cleaned)
	_check(exact and refused and undone and cleared and cleaned, "Unsigned Boolean row Inspector boundary failed")
	print("EDITOR_UNSIGNED_BOOLEAN_ROWS_RESULT failures=", failures)
	get_tree().quit(failures)


func _verify_unsigned_string_rows_inspector() -> void:
	await _frames(15)
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_unsigned_string_rows.kt"))
	EditorInterface.inspect_object(resource)
	await _until(func(): return _inspector_property("nullableText") != null)
	var ids: Array[int] = []
	var exact := true
	var refused := true
	var undone := true
	var cleared := true
	var manager := get_undo_redo()
	for property: String in ["text", "nullableText"]:
		var nullable := property == "nullableText"
		var widget := _inspector_property(property)
		var kind := "TextKeyRowMap" if nullable else "NonNullTextKeyRowMap"
		var field := widget.find_child("KotlinValue" + kind, true, false) as TextEdit if widget else null
		var apply := widget.find_child("KotlinApplyValue" + kind, true, false) as Button if widget else null
		if field == null or apply == null:
			exact = false
			continue
		ids.append(field.get_instance_id())
		var prior: Variant = resource.get(property)
		var invalid := ["18446744073709551616: []", "-1: []", "0: []\n0: []",
			"0: []\n18446744073709551615: [1]", "18446744073709551615: [false]", '18446744073709551615: ["\\u0000"]']
		if not nullable:
			invalid.append("18446744073709551615: [null]")
		for candidate: String in invalid:
			field.text = candidate
			apply.pressed.emit()
			refused = refused and resource.get(property) == prior
		var row := ["猫 🐉", null, "line\nquote \"", ""] if nullable else ["猫 🐉", "line\nquote \"", ""]
		var expected := {-1: row, -9223372036854775807 - 1: [], 0: []}
		var cells := JSON.stringify(row)
		field.text = "18446744073709551615: %s\n9223372036854775808: []\n0: []" % cells
		apply.pressed.emit()
		var edited: Variant = resource.get(property)
		exact = exact and edited == expected and edited[-1].get_typed_builtin() == (TYPE_NIL if nullable else TYPE_STRING)
		widget.update_property()
		exact = exact and field.text.contains("18446744073709551615: " + cells) \
			and field.text.contains("9223372036854775808: []")
		var history := manager.get_history_undo_redo(manager.get_object_history_id(resource))
		if history != null and history.has_undo():
			history.undo()
			undone = undone and resource.get(property) == prior
			history.redo()
			undone = undone and resource.get(property) == expected
		else:
			undone = false
		field.text = ""
		apply.pressed.emit()
		cleared = cleared and resource.get(property).is_empty()
	EditorInterface.inspect_object(null)
	await _frames(4)
	var cleaned := ids.size() == 2 and ids.all(func(id): return not is_instance_id_valid(id))
	print("EDITOR_UNSIGNED_STRING_ROWS exact=", exact, " refused=", refused, " undo_redo=", undone,
		" cleared=", cleared, " cleaned=", cleaned)
	_check(exact and refused and undone and cleared and cleaned, "Unsigned String row Inspector boundary failed")
	print("EDITOR_UNSIGNED_STRING_ROWS_RESULT failures=", failures)
	get_tree().quit(failures)


func _verify_unsigned_integral_rows_inspector() -> void:
	var specs := {
		"signed": ["KeyRowMap", "9007199254740993", "-9223372036854775808", "9223372036854775807", "-9223372036854775809", "9223372036854775808"],
		"bounded": ["UInt32KeyRowMap", "4294967295", "0", "4294967295", "-1", "4294967296"],
	}
	await _verify_unsigned_row_bounds_inspector("integral", "INTEGRAL", specs)


func _verify_unsigned_narrow_rows_inspector() -> void:
	var specs := {
		"byteRows": ["Int8KeyRowMap", "127", "-128", "127", "-129", "128"],
		"uByteRows": ["UInt8KeyRowMap", "255", "0", "255", "-1", "256"],
		"shortRows": ["Int16KeyRowMap", "32767", "-32768", "32767", "-32769", "32768"],
		"uShortRows": ["UInt16KeyRowMap", "65535", "0", "65535", "-1", "65536"],
	}
	await _verify_unsigned_row_bounds_inspector("narrow", "NARROW", specs)


func _verify_unsigned_enum_rows_inspector() -> void:
	var low := "-9223372036854775808"
	var high := "9223372036854775807"
	var under := "-9223372036854775809"
	var over := "9223372036854775808"
	var specs := {
		"errorRows": ["KeyRowMap", str(ERR_BUSY), low, high, under, over],
		"modifierRows": ["KeyRowMap", str(KEY_MASK_SHIFT | KEY_MASK_CTRL), low, high, under, over],
	}
	await _verify_unsigned_row_bounds_inspector("enum", "ENUM", specs)


func _verify_unsigned_row_bounds_inspector(file_kind: String, marker: String, specs: Dictionary) -> void:
	await _frames(15)
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_unsigned_%s_rows.kt" % file_kind))
	EditorInterface.inspect_object(resource)
	var properties := []
	for property: String in specs:
		properties.append([property, false, specs[property]])
		var nullable := "nullable" + property.left(1).to_upper() + property.substr(1)
		properties.append([nullable, true, specs[property]])
	await _until(func(): return _inspector_property(properties[-1][0]) != null)
	var ids: Array[int] = []
	var exact := true
	var refused := true
	var undone := true
	var cleared := true
	var manager := get_undo_redo()
	var min_i64 := -9223372036854775807 - 1
	for entry: Array in properties:
		var property: String = entry[0]
		var nullable: bool = entry[1]
		var spec: Array = entry[2]
		var kind: String = spec[0]
		if not nullable:
			kind = "NonNull" + kind
		var widget := _inspector_property(property)
		var field := widget.find_child("KotlinExactInt64" + kind, true, false) as TextEdit if widget else null
		var apply := widget.find_child("KotlinApplyExactInt64" + kind, true, false) as Button if widget else null
		if field == null or apply == null:
			exact = false
			continue
		ids.append(field.get_instance_id())
		var prior: Variant = resource.get(property)
		var initial: String = spec[1]
		var key := "18446744073709551615"
		exact = exact and field.text.contains("%s: [%s%s]" % [key, initial, ", null" if nullable else ""])
		var invalid := ["18446744073709551616: []", "-1: []", "0: []\n0: []",
			"0: []\n%s: [1.25]" % key, "%s: [true]" % key]
		invalid.append_array(["%s: [%s]" % [key, spec[4]], "%s: [%s]" % [key, spec[5]]])
		if not nullable:
			invalid.append("%s: [null]" % key)
		for candidate: String in invalid:
			field.text = candidate
			apply.pressed.emit()
			refused = refused and resource.get(property) == prior
		var low := String(spec[2]).to_int()
		var high := String(spec[3]).to_int()
		var row := [low, null, high] if nullable else [low, high]
		var expected := {-1: row, min_i64: [], 0: []}
		var cells := "[%d%s, %d]" % [low, ", null" if nullable else "", high]
		field.text = "%s: %s\n9223372036854775808: []\n0: []" % [key, cells]
		apply.pressed.emit()
		var edited: Variant = resource.get(property)
		exact = exact and edited == expected and edited[-1].get_typed_builtin() == (TYPE_NIL if nullable else TYPE_INT)
		widget.update_property()
		exact = exact and field.text.contains(key + ": " + cells) and field.text.contains("9223372036854775808: []")
		var history := manager.get_history_undo_redo(manager.get_object_history_id(resource))
		if history != null and history.has_undo():
			history.undo()
			undone = undone and resource.get(property) == prior
			history.redo()
			undone = undone and resource.get(property) == expected
		else:
			undone = false
		field.text = ""
		apply.pressed.emit()
		cleared = cleared and resource.get(property).is_empty()
	EditorInterface.inspect_object(null)
	await _frames(4)
	var cleaned := ids.size() == properties.size() and ids.all(func(id): return not is_instance_id_valid(id))
	print("EDITOR_UNSIGNED_%s_ROWS exact=" % marker, exact, " refused=", refused, " undo_redo=", undone,
		" cleared=", cleared, " cleaned=", cleaned)
	_check(exact and refused and undone and cleared and cleaned, "Unsigned %s row Inspector boundary failed" % file_kind)
	print("EDITOR_UNSIGNED_%s_ROWS_RESULT failures=" % marker, failures)
	get_tree().quit(failures)


func _verify_keyed_ulong_rows_inspector() -> void:
	await _frames(15)
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_keyed_ulong_rows.kt"))
	EditorInterface.inspect_object(resource)
	var specs := {
		"signedRows": [-32768, 32767, ["-32769: []", "32768: []"]],
		"boundedRows": [4294967295, 0, ["-1: []", "4294967296: []"]],
		"errorRows": [ERR_BUSY, OK, []],
		"modifierRows": [KEY_MASK_SHIFT, KEY_MASK_CTRL | KEY_MASK_ALT, []],
	}
	await _until(func(): return _inspector_property("nullableModifierRows") != null)
	var ids: Array[int] = []
	var exact := true
	var refused := true
	var undone := true
	var cleared := true
	var manager := get_undo_redo()
	for name: String in specs:
		var spec: Array = specs[name]
		var key: int = spec[0]
		var alternate: int = spec[1]
		for nullable: bool in [false, true]:
			var property := "nullable" + name.left(1).to_upper() + name.substr(1) if nullable else name
			var kind := "ULongKeyRowMap" if nullable else "NonNullULongKeyRowMap"
			var widget := _inspector_property(property)
			var field := widget.find_child("KotlinExactInt64" + kind, true, false) as TextEdit if widget else null
			var apply := widget.find_child("KotlinApplyExactInt64" + kind, true, false) as Button if widget else null
			if field == null or apply == null:
				exact = false
				continue
			ids.append(field.get_instance_id())
			var prior: Dictionary = resource.get(property)
			var default_cell := "null" if nullable else "18446744073709551615"
			exact = exact and field.text.contains("%d: [%s]" % [key, default_cell])
			var invalid := ["%d: [-1]" % key, "%d: [18446744073709551616]" % key,
				"%d: [1.25]" % key, "%d: []\n%d: []" % [key, key]]
			invalid.append_array(spec[2])
			if not nullable:
				invalid.append("%d: [null]" % key)
			for draft: String in invalid:
				field.text = draft
				apply.pressed.emit()
				refused = refused and resource.get(property) == prior
			var cells := "[9223372036854775808, %s18446744073709551615]" % ("null, " if nullable else "")
			var expected := {key: [-9223372036854775807 - 1, null, -1] if nullable else [-9223372036854775807 - 1, -1],
				alternate: []}
			field.text = "%d: %s\n%d: []" % [key, cells, alternate]
			apply.pressed.emit()
			var edited: Dictionary = resource.get(property)
			exact = exact and edited == expected
			widget.update_property()
			exact = exact and field.text.contains("%d: %s" % [key, cells]) and field.text.contains("%d: []" % alternate)
			var history := manager.get_history_undo_redo(manager.get_object_history_id(resource))
			if history != null and history.has_undo():
				history.undo()
				undone = undone and resource.get(property) == prior
				history.redo()
				undone = undone and resource.get(property) == expected
			else:
				undone = false
			field.text = ""
			apply.pressed.emit()
			cleared = cleared and resource.get(property).is_empty()
	EditorInterface.inspect_object(null)
	await _frames(4)
	var cleaned := ids.size() == specs.size() * 2 and ids.all(func(id): return not is_instance_id_valid(id))
	_check(exact and refused and undone and cleared and cleaned, "Keyed unsigned-cell Inspector boundary failed")
	print("EDITOR_KEYED_ULONG_ROWS exact=", exact, " refused=", refused, " undo_redo=", undone,
		" cleared=", cleared, " cleaned=", cleaned)
	print("EDITOR_KEYED_ULONG_ROWS_RESULT failures=", failures)
	get_tree().quit(failures)


func _verify_double_row_arrays_inspector() -> void:
	await _frames(15)
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_double_rows.kt"))
	EditorInterface.inspect_object(resource)
	await _until(func(): return _inspector_property("nullableRows") != null)
	var ids: Array[int] = []
	var precise := true
	var signed_zero := true
	var refused := true
	var undone := true
	var cleared := true
	var manager := get_undo_redo()
	var presets := [
		["exactRows", "NonNullDoubleRows", "[-0.0, 0.10000000000000002, -1.2345678901234567e-250]", [-0.0, 0.10000000000000002, -1.2345678901234567e-250]],
		["nullableRows", "DoubleRows", "[-0.0, null, 9.876543210987653e150]", [-0.0, null, 9.876543210987653e150]],
	]
	for preset in presets:
		var property: String = preset[0]
		var kind: String = preset[1]
		var widget := _inspector_property(property)
		var field := widget.find_child("KotlinValue" + kind, true, false) as TextEdit if widget else null
		var apply := widget.find_child("KotlinApplyValue" + kind, true, false) as Button if widget else null
		if field == null or apply == null:
			precise = false
			continue
		ids.append(field.get_instance_id())
		var prior: Variant = resource.get(property)
		for invalid in ["[1]", "[1e9999]", '["1.5"]', "[nan]", "[]\n[1]", "[5e-324]", "[-5e-324]"]:
			field.text = invalid
			apply.pressed.emit()
			refused = refused and resource.get(property) == prior
		field.text = preset[2] + "\n[]"
		apply.pressed.emit()
		var expected: Array = [preset[3], []]
		precise = precise and resource.get(property) == expected
		var bits := PackedByteArray()
		bits.resize(8)
		var first: Variant = resource.get(property)[0][0]
		if typeof(first) == TYPE_FLOAT:
			bits.encode_double(0, first)
		signed_zero = signed_zero and bits[7] == 0x80
		# Refresh the widget from the stored value and check the displayed sign.
		widget.update_property()
		signed_zero = signed_zero and field.text.begins_with("[-0.0,")
		var history := manager.get_history_undo_redo(manager.get_object_history_id(resource))
		if history != null and history.has_undo():
			history.undo()
			undone = undone and resource.get(property) == prior
			history.redo()
			undone = undone and resource.get(property) == expected
		else:
			undone = false
		field.text = ""
		apply.pressed.emit()
		var empty: Variant = resource.get(property)
		cleared = cleared and empty is Array and empty.is_empty() and empty.get_typed_builtin() == TYPE_ARRAY
	EditorInterface.inspect_object(null)
	await _frames(4)
	var cleaned := ids.size() == presets.size() and ids.all(func(id): return not is_instance_id_valid(id))
	print("EDITOR_DOUBLE_ROW_ARRAYS precise=", precise, " refused=", refused, " signed_zero=", signed_zero, " undo_redo=", undone,
		" cleared=", cleared, " cleaned=", cleaned)
	_check(precise and refused and signed_zero and undone and cleared and cleaned, "Double row array Inspector lost precision or cleanup")
	print("EDITOR_DOUBLE_ROW_ARRAYS_RESULT failures=", failures)
	get_tree().quit(failures)

func _verify_double_row_maps_inspector() -> void:
	await _frames(15)
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_double_row_maps.kt"))
	EditorInterface.inspect_object(resource)
	await _until(func(): return _inspector_property("flagsNullableDoubleRows") != null)
	var shapes := [
		["named", '"edited"', '"other"', "edited", "other"],
		["indexed", "9007199254740993", "0", 9007199254740993, 0],
		["enum", "44", "0", 44, 0],
		["flags", "32", "1", 32, 1],
		["unsigned", "18446744073709551615", "9223372036854775808", -1, -9223372036854775807 - 1],
	]
	var ids: Array[int] = []
	var precision := true
	var refusal := true
	var undo_redo := true
	var cleared := true
	var manager := get_undo_redo()
	for shape in shapes:
		for nullable in [false, true]:
			var property: String = shape[0] + ("NullableDoubleRows" if nullable else "DoubleRows")
			var kind := ("Double" if nullable else "NonNullDouble") + ("StringRowMap" if shape[0] == "named" else "KeyRowMap")
			var widget := _inspector_property(property)
			var field := widget.find_child("KotlinValue" + kind, true, false) as TextEdit if widget else null
			var apply := widget.find_child("KotlinApplyValue" + kind, true, false) as Button if widget else null
			if field == null or apply == null:
				precision = false
				continue
			ids.append(field.get_instance_id())
			var initial: Variant = resource.get(property)
			# A valid sibling stays untouched when any cell in the second row is refused.
			var invalid := ["[1]", "[1e500]", "[NaN]", "[false]", "[1.0,]"]
			if not nullable:
				invalid.append("[null]")
			for bad in invalid:
				field.text = "%s: [0.5]\n%s: %s" % [shape[1], shape[2], bad]
				apply.pressed.emit()
				refusal = refusal and resource.get(property) == initial
			if shape[0] == "unsigned":
				for bad_key in ["-1", "18446744073709551616", shape[1]]:
					field.text = "%s: [0.5]\n%s: []" % [shape[1], bad_key]
					apply.pressed.emit()
					refusal = refusal and resource.get(property) == initial
			var decimals := "[1.0000000000000002, null, -16.5]" if nullable else "[1.0000000000000002, -16.5]"
			field.text = "%s: %s\n%s: []" % [shape[1], decimals, shape[2]]
			apply.pressed.emit()
			var row := [1.0000000000000002, null, -16.5] if nullable else [1.0000000000000002, -16.5]
			var expected := {shape[3]: row, shape[4]: []}
			var edited: Variant = resource.get(property)
			precision = (precision and edited == expected and edited[shape[3]][0] != 1.0
				and edited[shape[3]].get_typed_builtin() == (TYPE_NIL if nullable else TYPE_FLOAT))
			var history := manager.get_history_undo_redo(manager.get_object_history_id(resource))
			if history != null and history.has_undo():
				history.undo()
				undo_redo = undo_redo and resource.get(property) == initial
				history.redo()
				undo_redo = undo_redo and resource.get(property) == expected
			else:
				undo_redo = false
			# Submit the refreshed, full-precision text a second time without editing it.
			apply.pressed.emit()
			precision = precision and resource.get(property) == expected
			field.text = ""
			apply.pressed.emit()
			cleared = cleared and resource.get(property).is_empty()
	EditorInterface.inspect_object(null)
	await _frames(4)
	var cleaned := ids.size() == 10 and ids.all(func(id): return not is_instance_id_valid(id))
	print("EDITOR_DOUBLE_ROW_MAPS precision=", precision, " refused=", refusal, " undo_redo=", undo_redo,
		" cleared=", cleared, " cleaned=", cleaned)
	_check(precision and refusal and undo_redo and cleared and cleaned, "Double row maps lost precision or lifecycle")
	print("EDITOR_DOUBLE_ROW_MAPS_RESULT failures=", failures)
	get_tree().quit(failures)

func _verify_narrow_row_keys_inspector(key_kind: String) -> void:
	var profiles := {
		"int8": [-128, 127, ["-129", "128", "1.5"]],
		"uint8": [128, 255, ["-1", "-128", "256", "1.5"]],
		"int16": [-32768, 32767, ["-32769", "32768", "1.5"]],
		"uint16": [32768, 65535, ["-1", "-32768", "65536", "1.5"]],
		"int32": [-2147483648, 2147483647, ["2147483648", "-2147483649", "1.0"]],
		"uint32": [2147483648, 4294967295, ["-1", "-2147483648", "4294967296", "1.5"]],
	}
	var profile: Array = profiles[key_kind]
	var low: int = profile[0]
	var high: int = profile[1]
	var invalid_keys: Array = profile[2]
	await _frames(15)
	var resource := Resource.new()
	var script_path := "res://scripts/kotlin_narrow_row_keys.kt" if key_kind in ["int8", "uint8", "int16", "uint16"] else "res://scripts/kotlin_resource_lifecycle.kt"
	resource.set_script(load(script_path))
	EditorInterface.inspect_object(resource)
	await _until(func(): return _inspector_property(key_kind + "KeyEnumRows") != null)
	var fixtures := [
		["int32KeyLongRows", "ExactInt64NonNullKeyRowMap", "[9007199254740993, -9223372036854775808]", [9007199254740993, -9223372036854775807 - 1]],
		["int32KeyTextRows", "ValueTextKeyRowMap", '["different", null]', ["different", null]],
		["int32KeyUInt8Rows", "ExactInt64NonNullUInt8KeyRowMap", "[255, 19]", [255, 19]],
		["int32KeyEnumRows", "ExactInt64KeyRowMap", "[1, null]", [1, null]],
	]
	var controls: Array[int] = []
	var exact := true
	var refused := true
	var undo_redo := true
	var cleared := true
	var manager := get_undo_redo()
	for fixture in fixtures:
		var property: String = fixture[0].replace("int32", key_kind)
		var kind: String = fixture[1]
		var widget := _inspector_property(property)
		var field := widget.find_child("Kotlin" + kind, true, false) as TextEdit if widget else null
		var apply := widget.find_child("KotlinApply" + kind, true, false) as Button if widget else null
		if field == null or apply == null:
			exact = false
			continue
		controls.append(field.get_instance_id())
		var initial: Variant = resource.get(property)
		for invalid in invalid_keys:
			field.text = "%d: []\n%s: %s" % [high, invalid, fixture[2]]
			apply.pressed.emit()
			refused = refused and resource.get(property) == initial
		field.text = "%d: %s\n%d: []" % [low, fixture[2], high]
		var expected := {low: fixture[3], high: []}
		if key_kind.begins_with("u"):
			field.text += "\n0: []"
			expected[0] = []
		apply.pressed.emit()
		var edited: Variant = resource.get(property)
		exact = exact and edited == expected and edited.get_typed_key_builtin() == TYPE_INT
		var history := manager.get_history_undo_redo(manager.get_object_history_id(resource))
		if history != null and history.has_undo():
			history.undo()
			undo_redo = undo_redo and resource.get(property) == initial
			history.redo()
			undo_redo = undo_redo and resource.get(property) == expected
		else:
			undo_redo = false
		field.text = ""
		apply.pressed.emit()
		var empty: Variant = resource.get(property)
		cleared = cleared and empty is Dictionary and empty.is_empty() and empty.get_typed_key_builtin() == TYPE_INT
	EditorInterface.inspect_object(null)
	await _frames(4)
	var cleaned := controls.size() == fixtures.size() and controls.all(func(id): return not is_instance_id_valid(id))
	print("EDITOR_", key_kind.to_upper(), "_ROW_KEYS exact=", exact, " refused=", refused, " undo_redo=", undo_redo,
		" cleared=", cleared, " cleaned=", cleaned)
	_check(exact and refused and undo_redo and cleared and cleaned, key_kind + " row keys lost width, edits or lifecycle")
	print("EDITOR_", key_kind.to_upper(), "_ROW_KEYS_RESULT failures=", failures)
	get_tree().quit(failures)

func _verify_int8_row_map_inspector() -> void:
	await _frames(15)
	await _verify_narrow_integer_row_map_inspector("Int8", -128, 127)
	await _verify_narrow_integer_row_map_inspector("UInt8", 0, 255)
	print("EDITOR_8BIT_ROWS_RESULT failures=", failures)
	get_tree().quit(failures)

func _verify_int16_row_map_inspector() -> void:
	await _frames(15)
	await _verify_narrow_integer_row_map_inspector("Int16", -32768, 32767)
	await _verify_narrow_integer_row_map_inspector("UInt16", 0, 65535)
	print("EDITOR_16BIT_ROWS_RESULT failures=", failures)
	get_tree().quit(failures)

func _verify_narrow_integer_row_map_inspector(type_name: String, minimum: int, maximum: int) -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	EditorInterface.inspect_object(resource)
	await _until(func(): return (_inspector_property("editableNamed" + type_name + "Rows") != null
		and _inspector_property("editableFlagsNullable" + type_name + "Rows") != null))
	var controls: Array[int] = []
	var exact := true
	var refused := true
	var undo_redo := true
	var cleared := true
	var manager := get_undo_redo()
	for kind in ["Named", "Indexed", "Enum", "Flags"]:
		for nullable in [false, true]:
			var integer_keys: bool = kind != "Named"
			var name: String = "editable" + kind + ("Nullable" if nullable else "") + type_name + "Rows"
			var widget := _inspector_property(name)
			var control := ("" if nullable else "NonNull") + type_name + ("KeyRowMap" if integer_keys else "StringRowMap")
			var field := widget.find_child("KotlinExactInt64" + control, true, false) as TextEdit if widget else null
			var apply := widget.find_child("KotlinApplyExactInt64" + control, true, false) as Button if widget else null
			if field == null or apply == null:
				exact = false
				continue
			controls.append(field.get_instance_id())
			var initial: Variant = resource.get(name)
			var key: Variant = 9007199254740993 if integer_keys else "雪🎮"
			var other: Variant = 9007199254740992 if integer_keys else "empty"
			var key_text: String = str(key) if integer_keys else JSON.stringify(key)
			var other_text: String = str(other) if integer_keys else JSON.stringify(other)
			var bad_cases := [str(maximum + 1), str(minimum - 1), "1.0"]
			if not nullable:
				bad_cases.append("null")
			for invalid in bad_cases:
				field.text = key_text + ": [123]\n" + other_text + ": [" + invalid + "]"
				apply.pressed.emit()
				refused = refused and resource.get(name) == initial
			var cells := [minimum, null, maximum] if nullable else [minimum, maximum]
			field.text = key_text + (": [%d, null, %d]" % [minimum, maximum] if nullable else ": [%d, %d]" % [minimum, maximum]) 				+ "\n" + other_text + ": []"
			apply.pressed.emit()
			var expected := {key: cells, other: []}
			var written: Variant = resource.get(name)
			var key_type := TYPE_INT if integer_keys else TYPE_STRING
			exact = (exact and written == expected and written.get_typed_key_builtin() == key_type
				and written[key].get_typed_builtin() == (TYPE_NIL if nullable else TYPE_INT))
			var history := manager.get_history_undo_redo(manager.get_object_history_id(resource))
			if history != null and history.has_undo():
				history.undo()
				undo_redo = undo_redo and resource.get(name) == initial
				history.redo()
				undo_redo = undo_redo and resource.get(name) == expected
			else:
				undo_redo = false
			field.text = ""
			apply.pressed.emit()
			var empty: Variant = resource.get(name)
			cleared = cleared and empty is Dictionary and empty.is_empty() and empty.get_typed_key_builtin() == key_type
	EditorInterface.inspect_object(null)
	await _frames(4)
	var cleaned := controls.size() == 8 and controls.all(func(id): return not is_instance_id_valid(id))
	print("EDITOR_", type_name.to_upper(), "_ROWS exact=", exact, " refused=", refused, " undo_redo=", undo_redo,
		" cleared=", cleared, " cleaned=", cleaned)
	_check(exact and refused and undo_redo and cleared and cleaned, type_name + " Inspector rows lost width, edits or lifecycle")

func _verify_string_row_map_inspector() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var adjacent := 9007199254740992
	var cases := [
		["editableNamedStringRowMap", false, false],
		["editableNamedNullableStringRowMap", false, true],
		["editableIndexedStringRowMap", true, false],
		["editableIndexedNullableStringRowMap", true, true],
		["editableEnumStringRowMap", true, false],
		["editableEnumNullableStringRowMap", true, true],
		["editableFlagsStringRowMap", true, false],
		["editableFlagsNullableStringRowMap", true, true],
	]
	EditorInterface.inspect_object(resource)
	await _until(func(): return (_inspector_property("editableNamedStringRowMap") != null
		and _inspector_property("editableIndexedNullableStringRowMap") != null))
	var rows := _property_rows(EditorInterface.get_inspector())
	var hidden := not rows.has("storedStringRowMap")
	var exact := true
	var refused := true
	var history_checks := true
	var cleared := true
	var prepared := {}
	var control_ids: Array[int] = []
	var manager := get_undo_redo()
	for row_case in cases:
		var name: String = row_case[0]
		var integer_keys: bool = row_case[1]
		var nullable: bool = row_case[2]
		var key: Variant = adjacent if integer_keys else "a:\"雪\\\n"
		var other: Variant = adjacent + 1 if integer_keys else "行🎮"
		var key_type := TYPE_INT if integer_keys else TYPE_STRING
		var cell_type := TYPE_NIL if nullable else TYPE_STRING
		var kind := ("" if nullable else "NonNull") + "Text" + ("KeyRowMap" if integer_keys else "StringRowMap")
		var hint := ("nullable" if nullable else "nonnull") + "_string_" + ("key" if integer_keys else "string") + "_row_map"
		var published := false
		for info in resource.get_property_list():
			if info.name == name:
				published = (info.type == TYPE_DICTIONARY and info.hint == PROPERTY_HINT_NONE
					and info.hint_string == "godot_kotlin:" + hint
					and (int(info.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE)
		var property := _inspector_property(name)
		var field := property.find_child("KotlinValue" + kind, true, false) as TextEdit if property != null else null
		var apply := property.find_child("KotlinApplyValue" + kind, true, false) as Button if property != null else null
		exact = exact and published and field != null and apply != null
		if field == null or apply == null:
			continue
		control_ids.append(field.get_instance_id())
		var initial: Dictionary = resource.get(name)
		exact = exact and initial == resource.get_script().get_property_default_value(name)
		var key_text := str(key) if integer_keys else JSON.stringify(key)
		var other_text := str(other) if integer_keys else JSON.stringify(other)
		var escaped_nul := String.chr(92) + "u0000"
		var invalid := [key_text + ': ["ok"]\n' + other_text + ': [1]',
			key_text + ': [true]', key_text + ': [["nested"]]', key_text + ': ["' + escaped_nul + '"]',
			key_text + ': []\n' + key_text + ': ["duplicate"]']
		if not nullable:
			invalid.append(key_text + ": [null]")
		for bad in invalid:
			field.text = bad
			apply.pressed.emit()
			refused = refused and resource.get(name) == initial
		var expected_cells := ["", "行🎮", "\\u0000", "雪\n"] if not nullable else ["", null, "行🎮", "\\u0000", "雪\n"]
		var expected := {key: expected_cells, other: []}
		var text := "%s: %s\n%s: []" % [key_text, JSON.stringify(expected_cells), other_text]
		field.text = text
		apply.pressed.emit()
		var value: Variant = resource.get(name)
		exact = (exact and value == expected and value.get_typed_key_builtin() == key_type
			and value.get_typed_value_builtin() == TYPE_ARRAY
			and value.values().all(func(row): return row.get_typed_builtin() == cell_type))
		var history := manager.get_history_undo_redo(manager.get_object_history_id(resource))
		if history != null and history.has_undo():
			history.undo()
			history_checks = history_checks and resource.get(name) == initial
			history.redo()
			history_checks = history_checks and resource.get(name) == expected
		else:
			history_checks = false
		field.text = ""
		apply.pressed.emit()
		var empty: Variant = resource.get(name)
		cleared = (cleared and empty is Dictionary and empty.is_empty()
			and empty.get_typed_key_builtin() == key_type and empty.get_typed_value_builtin() == TYPE_ARRAY)
		field.text = text
		apply.pressed.emit()
		prepared[name] = expected
	var path := "user://kotlin-string-row-map-inspector-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted := loaded != null and prepared.size() == cases.size()
	for name in prepared:
		persisted = persisted and loaded.get(name) == prepared[name]
	var deleted := saved and DirAccess.remove_absolute(path) == OK
	EditorInterface.inspect_object(null)
	await _frames(4)
	var cleaned := deleted and control_ids.size() == cases.size() and control_ids.all(func(id): return not is_instance_id_valid(id))
	print("EDITOR_STRING_ROW_MAPS exact=", exact, " hidden=", hidden, " refused=", refused,
		" undo_redo=", history_checks, " cleared=", cleared, " persisted=", persisted, " cleaned=", cleaned)
	_check(exact and hidden and refused and history_checks and cleared and persisted and cleaned,
		"String row-map Inspector types, refusal, undo/redo, clearing, persistence or cleanup failed")

func _verify() -> void:
	# P5-159 — as in _verify_tool: wait for the edited scene, bounded, rather than a fixed 10 frames.
	await _frames(10)
	await _until(func(): return get_editor_interface().get_edited_scene_root() != null, 300)
	var root = get_editor_interface().get_edited_scene_root()
	_check(root != null, "no edited scene")
	if root != null:
		var player = root.get_node("Player")
		_check(not player.get_script().can_instantiate(), "ordinary script can execute in editor")
		_check(player.get("title") == "Player" and player.get("active") == true, "placeholder defaults missing")
		_check(player.get("speed") == 100.0, "scene override did not populate placeholder")
		get_editor_interface().edit_node(player)
		await get_tree().process_frame
		await get_tree().process_frame
		var rows := _property_rows(get_editor_interface().get_inspector())
		print("EDITOR_PLACEHOLDER_ROWS=", rows)
		_check(rows.has("speed") and rows.has("title") and rows.has("active"), "Inspector did not create exported property rows")
		var manager := get_undo_redo()
		manager.create_action("Kotlin property probe", 0, player, false, false)
		manager.add_do_property(player, "title", "Undo probe")
		manager.add_undo_property(player, "title", "Player")
		manager.commit_action()
		_check(player.get("title") == "Undo probe", "editor property do failed")
		var history := manager.get_history_undo_redo(manager.get_object_history_id(player))
		history.undo()
		_check(player.get("title") == "Player", "editor property undo failed")
		history.redo()
		_check(player.get("title") == "Undo probe", "editor property redo failed")
		player.set("title", "Editor saved")
		player.set("active", false)
		# Engine placeholders use Script defaults for standard Inspector revert. Object's
		# property_can_revert is the custom-revert hook, which placeholders do not override.
		var default_title = player.get_script().get_property_default_value("title")
		_check(default_title == "Player", "placeholder script default wrong")
		player.set("title", default_title)
		_check(player.get("title") == "Player", "placeholder default could not be restored")
		player.set("title", "Editor saved")
		var packed := PackedScene.new()
		_check(packed.pack(root) == OK, "editor scene pack failed")
		_check(ResourceSaver.save(packed, "user://editor-placeholder.tscn") == OK, "editor scene save failed")
		var loaded = ResourceLoader.load("user://editor-placeholder.tscn", "", ResourceLoader.CACHE_MODE_IGNORE)
		if loaded != null:
			var copy = loaded.instantiate()
			_check(copy.get_node("Player").get("title") == "Editor saved", "editor placeholder value was not restored")
			_check(copy.get_node("Player").get("active") == false, "editor Boolean was not restored")
			copy.free()
		else:
			_check(false, "editor scene reload failed")
		await _verify_engine_enum_exports()
		await _verify_exact_int64_inspector()
		await _verify_exact_int64_map_inspector()
		await _verify_exact_int64_key_map_inspector()
		await _verify_exact_nonnull_int64_key_map_inspector()
		await _verify_exact_nonnull_lists_and_string_maps()
		await _verify_exact_ulong_inspector()
		await _verify_exact_int64_rows_inspector()
		await _verify_exact_int64_rows_inspector(false)
		await _verify_exact_int64_rows_inspector(false, true)
		await _verify_exact_int64_enum_inspector()
		await _verify_exact_int64_enum_map_inspector()
		await _verify_exact_int64_enum_key_map_inspector()
		await _verify_exact_int64_enum_rows_inspector()
		await _verify_exact_int64_row_map_inspector()
		await _verify_exact_int64_row_map_inspector(true)
		await _verify_exact_int64_row_map_inspector(false, false)
		await _verify_exact_int64_row_map_inspector(true, false)
		await _verify_exact_int64_row_map_inspector(false, false, true)
		await _verify_exact_int64_row_map_inspector(true, true, true)
		await _verify_value_rows_inspector(true)
		await _verify_value_rows_inspector(false)
		await _verify_boolean_row_map_inspector(true)
		await _verify_boolean_row_map_inspector(false)
		await _verify_string_row_map_inspector()
		await _verify_narrow_integer_row_map_inspector("Int32", -2147483648, 2147483647)
		await _verify_narrow_integer_row_map_inspector("UInt32", 0, 4294967295)
		_verify_container_literal_defaults()
		var probe = KotlinScript.new()
		var state: String = probe.probe_state()
		print("EDITOR_PLACEHOLDER_STATE=", state)
		_check(state.contains("instance_create=0 ") and state.contains("ready=0 "), "editor ran Kotlin game code")
		probe = null
	print("EDITOR_PLACEHOLDER_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("EDITOR_PLACEHOLDER_FAIL: ", detail)
		_loop_lines.append("EDITOR_PLACEHOLDER_FAIL: " + detail)

func _property_rows(node: Node) -> PackedStringArray:
	var rows := PackedStringArray()
	if node is EditorProperty:
		rows.append(node.get_edited_property())
	for child in node.get_children():
		rows.append_array(_property_rows(child))
	return rows


# P3-3 — the build panel driven the way a developer drives it: a real click on "Build Kotlin", a generator error and
# a compiler error each listed at their `.kt:line` with the previous build still deployed, an error opened in the
# external editor (the project copy is stale after a failed build), a clean build that restarts the game the editor
# is running, and a fresh script opened in Godot's own script editor at a line.
const BUILD_PROBE_FILE := "tmp_build_probe.kt"

func _deployed_digest() -> String:
	var manifest := FileAccess.get_file_as_string(ProjectSettings.globalize_path("res://").path_join("../logs/development/deployment.json"))
	var parsed = JSON.parse_string(manifest)
	return str(parsed.get("dylib_sha256", "")) if parsed is Dictionary else ""

func _click(button: BaseButton) -> void:
	var at := button.get_global_rect().get_center()
	for pressed in [true, false]:
		var click := InputEventMouseButton.new()
		click.button_index = MOUSE_BUTTON_LEFT
		click.pressed = pressed
		click.position = at
		click.global_position = at
		button.get_viewport().push_input(click, true)
		await _frames(2)

func _run_build(panel) -> Array:
	var result := []
	var done := func(ok, errs): result.append_array([ok, errs])
	panel.build_finished.connect(done, CONNECT_ONE_SHOT)
	# Running a game switches the bottom dock to the Debugger; bring the build panel back before clicking it.
	Engine.get_meta("godot_kotlin_plugin").show_build_panel()
	# Click only once the button is laid out where the click lands: a first click right after the editor started was
	# measured to miss (the bottom dock had not been sized yet), which is the probe's timing, not the panel's.
	for i in 300:
		if panel.build_button.is_visible_in_tree() and panel.build_button.get_global_rect().size.x > 0 and i >= 10:
			break
		await get_tree().process_frame
	await _frames(10)
	await _click(panel.build_button)
	_check(panel.building, "a real click on Build Kotlin did not start a build")
	var waited := 0
	while result.is_empty() and waited < 60 * 600:
		await get_tree().process_frame
		waited += 1
	_check(not result.is_empty(), "the build did not finish")
	return result

func _write_probe_source(panel, body: String) -> String:
	var path: String = panel.source_dir().path_join(BUILD_PROBE_FILE)
	var file := FileAccess.open(path, FileAccess.WRITE)
	file.store_string(body)
	file.close()
	return path

func _build_loop() -> void:
	await _frames(20)
	var panel = Engine.get_meta("godot_kotlin_build_panel") if Engine.has_meta("godot_kotlin_build_panel") else null
	_check(panel != null, "the godot-kotlin plugin did not add its build panel")
	if panel == null:
		_build_done()
		return
	Engine.get_meta("godot_kotlin_plugin").show_build_panel()
	await _frames(10)
	var marker_dir := OS.get_environment("GODOT_KOTLIN_SHOT_DIR")
	var opened_log := marker_dir.path_join("editor-opened.marker")
	# P5-138 — the open is recorded by the test opener (nothing is launched); the configured command still decides the
	# argv the log line reports, so the {file}/{line}/{col} substitution stays under test.
	OS.set_environment("GODOT_KOTLIN_TEST_OPENER", opened_log)
	ProjectSettings.set_setting("godot_kotlin/editor/external_command",
		["/bin/sh", "-c", "echo \"$0:$1:$2\" >> \"$3\"", "{file}", "{line}", "{col}", opened_log])
	var before := _deployed_digest()
	# 1 — a generator refusal: a `Char` parameter (no engine type carries a UTF-16 unit), line 6.
	var source := _write_probe_source(panel, "package test.project\n\nimport godot.scripting.GodotScript\n\nclass TmpBuildProbe : GodotScript() {\n    fun kotlin_bad(count: Char): Long = 1L\n    fun kotlin_state(): String = \"x\"\n}\n")
	var first: Array = await _run_build(panel)
	var errs: Array = first[1] if first.size() > 1 else []
	print("EDITOR_BUILD_GENERATOR ok=", first[0] if first.size() > 0 else "?", " errors=", errs)
	_check(first.size() > 1 and first[0] == false, "a refused script built successfully")
	_check(errs.any(func(e): return e["file"] == BUILD_PROBE_FILE and e["line"] == 6 and str(e["message"]).contains("Char")),
		"the generator error is not listed at %s:6: %s" % [BUILD_PROBE_FILE, str(errs)])
	_check(_deployed_digest() == before, "a failed build changed the deployed library")
	_check(panel.items.item_count == errs.size() and panel.items.item_count > 0, "the panel lists %d rows for %d errors" % [panel.items.item_count, errs.size()])
	await _frames(10)
	_shot("editor-build-errors.png")
	var index := -1
	for i in errs.size():
		if errs[i]["file"] == BUILD_PROBE_FILE:
			index = i
	panel.items.select(index)
	panel.items.item_activated.emit(index)
	await _frames(30)
	_check(panel.opened.size() == 1 and panel.opened[0]["how"] == "test-opener" and panel.opened[0]["line"] == 6,
		"activating the error did not open the external editor at line 6: %s" % str(panel.opened))
	_check(FileAccess.get_file_as_string(opened_log).contains("%s:6:1" % source), "the external editor did not get %s:6:1: %s" % [source, FileAccess.get_file_as_string(opened_log)])
	# 2 — a compiler error: the generator accepts the shape, kotlinc refuses the body at line 6 column 37.
	_write_probe_source(panel, "package test.project\n\nimport godot.scripting.GodotScript\n\nclass TmpBuildProbe : GodotScript() {\n    fun kotlin_bad(count: Long): Long = \"text\"\n    fun kotlin_state(): String = \"x\"\n}\n")
	var second: Array = await _run_build(panel)
	errs = second[1] if second.size() > 1 else []
	print("EDITOR_BUILD_COMPILER ok=", second[0] if second.size() > 0 else "?", " errors=", errs)
	_check(second.size() > 1 and second[0] == false, "a type error built successfully")
	_check(errs.any(func(e): return e["file"] == BUILD_PROBE_FILE and e["line"] == 6 and e["source"] == source),
		"the compiler error is not listed at %s:6: %s" % [BUILD_PROBE_FILE, str(errs)])
	_check(_deployed_digest() == before, "a failed compile changed the deployed library")
	# 3 — clean build with a game running: the game is restarted as a new process.
	DirAccess.remove_absolute(source)
	EditorInterface.play_custom_scene("res://scene/editor_build_game.tscn")
	await _frames(60)
	_check(EditorInterface.is_playing_scene(), "the editor did not start the game")
	var third: Array = await _run_build(panel)
	print("EDITOR_BUILD_CLEAN ok=", third[0] if third.size() > 0 else "?", " errors=", third[1] if third.size() > 1 else "?")
	_check(third.size() > 1 and third[0] == true and third[1].is_empty(), "the clean build did not succeed: %s" % panel.last_output.right(2000))
	await _frames(60)
	_check(panel.rerun_count == 1 and EditorInterface.is_playing_scene(), "the running game was not restarted (reruns=%d)" % panel.rerun_count)
	EditorInterface.stop_playing_scene()
	# 4 — opening a deployed `.kt` the way the editor does (double-click, debugger jump, `edit_script`) goes to the
	# Kotlin language, which opens the *build input* at that line in the external editor; Godot's text editor stays out.
	var player_source: String = panel.source_dir().path_join("player.kt")
	var text := FileAccess.get_file_as_string(player_source)
	var target_line := 0
	var lines := text.split("\n")
	for i in lines.size():
		if lines[i].contains("fun kotlin_state"):
			target_line = i + 1
	EditorInterface.edit_script(load("res://scripts/player.kt"), target_line, 5)
	await _frames(60)
	var opened_text := FileAccess.get_file_as_string(opened_log)
	print("EDITOR_BUILD_OPEN line=", target_line, " log=", opened_text.strip_edges().replace("\n", " | "))
	_check(opened_text.contains("%s:%d:5" % [player_source.simplify_path(), target_line]),
		"edit_script did not open %s:%d:5 externally: %s" % [player_source.simplify_path(), target_line, opened_text])
	_check(EditorInterface.get_script_editor().get_open_scripts().all(func(s): return not s.resource_path.ends_with(".kt")),
		"a .kt was opened in Godot's own script editor")
	await _frames(10)
	_shot("editor-build-open.png")
	_build_done()

func _build_done() -> void:
	print("EDITOR_BUILD_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)


# P3-4 — the build loop with the editor kept open, three cells recorded separately:
#   game restart   — a build that adds a script, while a game runs; the restarted game is a new process on the new
#                    library and can use the script, the game it replaced could not;
#   editor (stale) — this editor process keeps the image it mapped: the new script is on disk and its table is not in
#                    this process until it reloads — on focus-in or "Reload in Editor" (P5-16,
#                    `verify-editor-hot-reload`); this phase never sends either, so the image is still the old one;
#   editor restart — "Restart Editor" saves the unsaved scene edit, the new editor process reopens the scene with the
#                    edit and sees the new script's table.
const LOOP_PROBE_FILE := "tmp_loop_probe.kt"
const LOOP_SCENE := "res://scene/editor_loop.tscn"

func _loop_marker() -> String:
	return OS.get_environment("GODOT_KOTLIN_SHOT_DIR").path_join("editor-loop-phase.txt")

func _loop_phase() -> void:
	await _frames(20)
	if FileAccess.file_exists(_loop_marker()):
		await _loop_after_restart()
		return
	var panel = Engine.get_meta("godot_kotlin_build_panel") if Engine.has_meta("godot_kotlin_build_panel") else null
	_check(panel != null, "no build panel")
	if panel == null:
		_loop_done("A")
		return
	DirAccess.remove_absolute(ProjectSettings.globalize_path("user://editor-loop-game.txt"))
	# The scene the restart has to keep: one Kotlin node with an unsaved edit.
	var root := Node2D.new()
	root.name = "EditorLoop"
	var player := Node2D.new()
	player.name = "Player"
	root.add_child(player)
	player.owner = root
	player.set_script(load("res://scripts/player.kt"))
	var packed := PackedScene.new()
	packed.pack(root)
	ResourceSaver.save(packed, LOOP_SCENE)
	root.free()
	get_editor_interface().get_resource_filesystem().update_file(LOOP_SCENE)
	await _frames(10)
	get_editor_interface().open_scene_from_path(LOOP_SCENE)
	await _frames(20)
	var edited = get_editor_interface().get_edited_scene_root()
	_check(edited != null and edited.scene_file_path == LOOP_SCENE, "the loop scene did not open")
	if edited == null:
		_loop_done("A")
		return
	var manager := get_undo_redo()
	manager.create_action("Kotlin loop edit", 0, edited, false, false)
	manager.add_do_property(edited.get_node("Player"), "speed", 4.25)
	manager.add_undo_property(edited.get_node("Player"), "speed", 1.0)
	manager.commit_action()
	# As in P3-1: an action committed with a custom context does not flag the scene; the Inspector's own write does.
	get_editor_interface().mark_scene_as_unsaved()
	# Game on the old library.
	EditorInterface.play_custom_scene("res://scene/editor_build_game.tscn")
	await _frames(90)
	# A build that adds a script.
	var source: String = panel.source_dir().path_join(LOOP_PROBE_FILE)
	var file := FileAccess.open(source, FileAccess.WRITE)
	file.store_string("package test.project\n\nimport godot.scripting.GodotScript\n\nclass TmpLoopProbe : GodotScript() {\n    fun kotlin_version(): String = \"v2\"\n    fun kotlin_state(): String = \"script=TmpLoopProbe\"\n}\n")
	file.close()
	var result: Array = await _run_build(panel)
	_check(result.size() > 1 and result[0] == true, "the build that adds a script failed: %s" % panel.last_output.right(1500))
	var games := PackedStringArray()
	var started := Time.get_ticks_msec()
	while Time.get_ticks_msec() - started < 20000:
		games = FileAccess.get_file_as_string("user://editor-loop-game.txt").strip_edges().split("\n")
		if games.size() >= 2:
			break
		await get_tree().process_frame
	print("EDITOR_LOOP_GAMES ", games)
	_check(games.size() == 2 and games[0].ends_with("loop=absent") and games[1].ends_with("loop=v2")
			and games[0].get_slice(" ", 0) != games[1].get_slice(" ", 0),
		"the restarted game is not a new process on the new library: %s" % str(games))
	EditorInterface.stop_playing_scene()
	await _frames(20)
	# This editor process: the file is deployed, its table is not in the image this process mapped.
	var deployed := FileAccess.file_exists("res://scripts/".path_join(LOOP_PROBE_FILE))
	var stale_probe = KotlinScript.new()
	var bound: bool = stale_probe.kotlin_bind_path("res://scripts/".path_join(LOOP_PROBE_FILE))
	print("EDITOR_LOOP_STALE deployed=", deployed, " bound_in_this_editor=", bound)
	_check(deployed and not bound, "expected the new script deployed but unknown to this editor's image (deployed=%s bound=%s)" % [deployed, bound])
	_check(get_editor_interface().get_edited_scene_root().get_node("Player").get("speed") == 4.25, "the unsaved edit is gone before the restart")
	print("EDITOR_LOOP_UNSAVED open=", EditorInterface.get_open_scenes(), " unsaved_before=", EditorInterface.get_unsaved_scenes())
	EditorInterface.save_all_scenes()
	await _frames(10)
	var saved_text := FileAccess.get_file_as_string(LOOP_SCENE)
	print("EDITOR_LOOP_SAVED speed_line=", saved_text.contains("speed = 4.25"), " unsaved_after=", EditorInterface.get_unsaved_scenes(),
		" exists=", FileAccess.file_exists(LOOP_SCENE), " len=", saved_text.length(), " err=", FileAccess.get_open_error())
	_check(saved_text.contains("speed = 4.25"), "saving all scenes did not write the edit:\n%s" % saved_text)
	var marker := FileAccess.open(_loop_marker(), FileAccess.WRITE)
	marker.store_string("restarted from pid %d\n" % OS.get_process_id())
	marker.close()
	print("EDITOR_LOOP_A_RESULT failures=", failures)
	if failures:
		DirAccess.remove_absolute(_loop_marker())
		get_tree().quit(1)
		return
	Engine.get_meta("godot_kotlin_plugin").restart_editor_after_build()

# Editor B is started by the editor's own restart (a new process with the parent's environment but not its stdout),
# so everything it reports goes to a file the harness reads.
var _loop_lines := PackedStringArray()

func _loop_say(text: String) -> void:
	print(text)
	_loop_lines.append(text)

func _loop_after_restart() -> void:
	_loop_say("EDITOR_LOOP_B pid=%d %s" % [OS.get_process_id(), FileAccess.get_file_as_string(_loop_marker()).strip_edges()])
	DirAccess.remove_absolute(_loop_marker())
	await _frames(30)
	var edited = get_editor_interface().get_edited_scene_root()
	_check(edited != null and edited.scene_file_path == LOOP_SCENE, "the restarted editor did not reopen %s" % LOOP_SCENE)
	if edited != null:
		_check(edited.get_node("Player").get("speed") == 4.25, "the edit did not survive the restart: %s" % str(edited.get_node("Player").get("speed")))
	var script = load("res://scripts/".path_join(LOOP_PROBE_FILE))
	var names := []
	if script != null:
		for method in script.get_script_method_list():
			names.append(method["name"])
	_loop_say("EDITOR_LOOP_B_METHODS %s" % str(names))
	_check(names.has("kotlin_version"), "the restarted editor does not see the new script's table")
	_loop_done("B")

func _loop_done(phase: String) -> void:
	_loop_say("EDITOR_LOOP_%s_RESULT failures=%d" % [phase, failures])
	if phase == "B":
		var out := FileAccess.open(OS.get_environment("GODOT_KOTLIN_SHOT_DIR").path_join("editor-loop-b.txt"), FileAccess.WRITE)
		out.store_string("\n".join(_loop_lines) + "\n")
		out.close()
	get_tree().quit(1 if failures else 0)


# Matrix 3.1 — a new `.kt` from the editor's own "New Script" dialog: Kotlin picked in its language menu, the Create
# button clicked, the language's template saved through the `.kt` saver into the build input and the project copy, and
# the next build compiling the new class.
const NEW_SCRIPT := "res://scripts/tmp_new_hero.kt"

func _new_script() -> void:
	await _frames(20)
	var dialog := ScriptCreateDialog.new()
	get_editor_interface().get_base_control().add_child(dialog)
	dialog.config("Node2D", NEW_SCRIPT, false, false)
	var created := []
	dialog.script_created.connect(func(script): created.append(script))
	dialog.popup_centered()
	await _frames(20)
	# Matrix 3.1 (P5-72) — the language is chosen and Create pressed with injected input, as a person does. The
	# editor runs `--single-window` (P5-36), so the dialog is embedded and an event pushed into the root reaches it;
	# in a native dialog window it could not (hover follows the OS pointer), which is why this step used to emit
	# `pressed` instead.
	var language_menu: OptionButton = null
	var kotlin_index := -1
	for child in dialog.find_children("*", "OptionButton", true, false):
		for i in child.item_count:
			if child.get_item_text(i) == "Kotlin":
				language_menu = child
				kotlin_index = i
	_check(language_menu != null, "the New Script dialog does not offer Kotlin")
	# The editor remembers the last language used, so put the menu on another one first (setup, not the step under
	# test) — the GUI choice below then has to happen every run.
	if language_menu != null and language_menu.selected == kotlin_index:
		var other := 0 if kotlin_index != 0 else 1
		language_menu.select(other)
		language_menu.item_selected.emit(other)
		await _frames(5)
	print("EDITOR_NEW_SCRIPT language before the GUI choice: ", language_menu.get_item_text(language_menu.selected) if language_menu != null else "?")
	if language_menu != null and language_menu.selected != kotlin_index:
		await _gui_click(language_menu)
		await _frames(5)
		var popup := language_menu.get_popup()
		_check(popup.visible, "a click on the language drop-down did not open it")
		for step in 12:
			if popup.get_focused_item() == kotlin_index:
				break
			await _key(popup, KEY_DOWN)
		await _key(popup, KEY_ENTER)
		await _until(func(): return language_menu.selected == kotlin_index)
	_check(language_menu != null and language_menu.selected == kotlin_index, "Kotlin was not chosen in the language drop-down")
	# The path field follows the language's extension; give the dialog the target path again after the switch.
	dialog.config("Node2D", NEW_SCRIPT, false, false)
	await _frames(10)
	_shot_window(get_tree().root, "editor-new-script.png")
	var ok := dialog.get_ok_button()
	_check(not ok.disabled, "the dialog refuses the path (Create disabled)")
	for attempt in 2:
		await _gui_click(ok)
		if await _until(func(): return created.size() > 0, 60):
			break
		print("EDITOR_NEW_SCRIPT Create click ", attempt + 1, " did not create; clicking again")
	await _frames(20)
	_check(created.size() == 1, "script_created was not emitted (%d)" % created.size())
	var panel = Engine.get_meta("godot_kotlin_build_panel")
	var input_path: String = panel.source_dir().path_join("tmp_new_hero.kt")
	var input_text := FileAccess.get_file_as_string(input_path)
	var project_text := FileAccess.get_file_as_string(NEW_SCRIPT)
	print("EDITOR_NEW_SCRIPT text=\n", input_text)
	_check(input_text != "" and input_text == project_text, "the build input and the project copy differ or are missing")
	_check(input_text.contains("package test.project") and input_text.contains("import godot.scripting.Node2D")
			and input_text.contains("class TmpNewHero : Node2D()") and input_text.contains("override fun _ready()"),
		"the template is not the Kotlin class expected")
	if created.size() == 1:
		_check(created[0].resource_path == NEW_SCRIPT and created[0].get_class() == "KotlinScript", "the created script is %s at %s" % [created[0].get_class(), created[0].resource_path])
	dialog.queue_free()
	# The next build compiles it.
	var result: Array = await _run_build(panel)
	var registry := FileAccess.get_file_as_string(panel.project_root().path_join("binding/build/generated/godotScripts/generated-script-registry.kt"))
	_check(result.size() > 1 and result[0] == true and registry.contains("\"res://scripts/tmp_new_hero.kt\" to tmpneweroScriptClass".replace("tmpnewero", "tmpnewhero")),
		"the build did not compile the new class: %s" % panel.last_output.right(1500))
	print("EDITOR_NEW_SCRIPT_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)

# P5-15 — the editor's own GUI, driven by input events pushed into the viewports the controls live in (the same
# entry `Viewport::push_input` the OS window feeds), not by calling the docks' methods: the Connections dock connects
# a Kotlin signal to a Kotlin method picked from the dialog's method list, and the Inspector's typed pickers assign a
# KotlinItem resource and a CharacterBody2D node. Each edit is then undone and redone through the editor history,
# saved, and `editor_gui_run.tscn` checks at run time that the connection calls Kotlin.
const GUI_SCENE := "res://scene/editor_gui.tscn"

func _find_class(root: Node, cls: String, visible_only := false) -> Node:
	for child in root.get_children(true):
		if child.get_class() == cls and (not visible_only or (child is Window and child.visible) or (child is CanvasItem and child.is_visible_in_tree())):
			return child
		var found = _find_class(child, cls, visible_only)
		if found != null:
			return found
	return null

func _find_button(root: Node, text: String) -> Button:
	for child in root.get_children(true):
		if child is Button and child.text == text and child.is_visible_in_tree():
			return child
		var found = _find_button(child, text)
		if found != null:
			return found
	return null

func _find_tree(root: Node) -> Tree:
	for child in root.get_children(true):
		if child is Tree:
			return child
		var found = _find_tree(child)
		if found != null:
			return found
	return null

func _tree_items(item: TreeItem, out: Array) -> Array:
	if item == null:
		return out
	out.append(item)
	var child := item.get_first_child()
	while child != null:
		_tree_items(child, out)
		child = child.get_next()
	return out

func _tree_find(tree: Tree, matcher: Callable) -> TreeItem:
	for item in _tree_items(tree.get_root(), []):
		if matcher.call(item):
			return item
	return null

# Every event enters through the root window, in root coordinates, the way the OS window delivers it; with
# `--single-window` the dialogs and popups are embedded, so the root's own sub-window routing decides who gets it.
func _root_point(viewport: Viewport, at: Vector2) -> Vector2:
	var point := at
	var window := viewport as Window
	# An embedded window's position is relative to its embedder — under `--single-window` always the root — not to
	# the window that owns it.
	if window != null and window != get_tree().root and window.is_embedded():
		point += Vector2(window.position)
	return point

func _press_at(viewport: Viewport, at: Vector2, double := false) -> void:
	var root := get_tree().root
	var point := _root_point(viewport, at)
	var move := InputEventMouseMotion.new()
	move.position = point
	move.global_position = point
	root.push_input(move, true)
	await _frames(1)
	for pressed in [true, false]:
		var click := InputEventMouseButton.new()
		click.button_index = MOUSE_BUTTON_LEFT
		click.button_mask = MOUSE_BUTTON_MASK_LEFT if pressed else 0
		click.pressed = pressed
		click.double_click = double and pressed
		click.position = point
		click.global_position = point
		root.push_input(click, true)
		await _frames(2)

func _gui_click(control: Control) -> void:
	await _press_at(control.get_viewport(), control.get_global_rect().get_center())

func _click_tree_item(tree: Tree, item: TreeItem, double := false) -> void:
	tree.scroll_to_item(item)
	await _frames(2)
	var rect := tree.get_item_area_rect(item, 0)
	var at := tree.get_global_rect().position + rect.get_center()
	await _press_at(tree.get_viewport(), at)
	if double:
		await _press_at(tree.get_viewport(), at, true)

func _key(_viewport: Viewport, keycode: Key) -> void:
	for pressed in [true, false]:
		var key := InputEventKey.new()
		key.keycode = keycode
		key.physical_keycode = keycode
		key.pressed = pressed
		get_tree().root.push_input(key, true)
		await _frames(1)

# A click is retried (re-reading the item's rect) while a freshly opened dialog is still settling its layout.
func _select_tree_item(tree: Tree, item: TreeItem) -> bool:
	for attempt in 3:
		await _click_tree_item(tree, item)
		if tree.get_selected() == item:
			return true
		await _frames(10)
	return false

# The tab that holds `control` in its dock, clicked on its tab bar.
func _click_dock_tab(control: Control) -> bool:
	var child: Node = control
	while child.get_parent() != null and not (child.get_parent() is TabContainer):
		child = child.get_parent()
	var tabs := child.get_parent() as TabContainer
	print("EDITOR_GUI dock tab for ", control.get_class(), ": ", tabs, " ", tabs.get_tab_idx_from_control(child) if tabs != null else -1, " current=", tabs.current_tab if tabs != null else -1)
	if tabs == null:
		return false
	var index := tabs.get_tab_idx_from_control(child)
	var bar := tabs.get_tab_bar()
	for attempt in 3:
		var rect := bar.get_tab_rect(index)
		await _press_at(bar.get_viewport(), bar.get_global_rect().position + rect.get_center())
		await _frames(5)
		print("EDITOR_GUI tab bar ", bar.get_global_rect(), " tab ", rect, " visible=", bar.is_visible_in_tree(), " hovered=", get_tree().root.gui_get_hovered_control(), " current=", tabs.current_tab)
		if tabs.current_tab == index:
			return true
	return false

func _gui_phase() -> void:
	await _frames(10)
	var root := Node2D.new()
	root.name = "EditorGui"
	for spec in [["Player", "res://scripts/player.kt"], ["Holder", "res://scripts/export_holder.kt"], ["Loadout", "res://scripts/loadout.kt"], ["Tool", "res://scripts/tool_store.kt"], ["Chain", "res://scripts/chain_child.kt"], ["Arity", "res://scripts/arity_store.kt"], ["GdDefaults", "res://scene/gd_defaults.gd"]]:
		var node := Node2D.new()
		node.name = spec[0]
		root.add_child(node)
		node.owner = root
		node.set_script(load(spec[1]))
	var rider := CharacterBody2D.new()
	rider.name = "Rider"
	root.add_child(rider)
	rider.owner = root
	var packed := PackedScene.new()
	_check(packed.pack(root) == OK and ResourceSaver.save(packed, GUI_SCENE) == OK, "saving the GUI scene failed")
	root.free()
	var fs := get_editor_interface().get_resource_filesystem()
	fs.update_file(GUI_SCENE)
	for i in 300:
		if fs.get_file_type(GUI_SCENE) != "" and not fs.is_scanning():
			break
		await get_tree().process_frame
	get_editor_interface().open_scene_from_path(GUI_SCENE)
	var edited: Node = null
	for i in 300:
		edited = get_editor_interface().get_edited_scene_root()
		if edited != null and edited.scene_file_path == GUI_SCENE:
			break
		await get_tree().process_frame
	_check(edited != null and edited.name == "EditorGui", "the GUI scene did not open")
	if edited == null:
		_gui_done()
		return
	# The first editor start after a library change can still be scanning (and re-reading script classes) when the
	# scene opens, and the editor may then reload the open scene: wait for the scan, and take the edited root afresh
	# before each step so no step works on nodes a reload has replaced.
	await _until(func(): return not fs.is_scanning(), 1200)
	await _frames(30)
	var first_root := get_editor_interface().get_edited_scene_root()
	for step in [_gui_connect, _gui_resource_picker, _gui_node_picker, _gui_array_rows, _gui_dictionary_rows, _gui_scalars, _gui_tool_button, _gui_inherited_exports, _gui_accessor_export, _gui_resource_rows, _gui_script_rows, _gui_method_display]:
		await _until(func(): return not fs.is_scanning(), 1200)
		# A layout restored late (its open scenes) can bring another scene tab to the front during that scan.
		var front := get_editor_interface().get_edited_scene_root()
		if front == null or front.scene_file_path != GUI_SCENE:
			print("EDITOR_GUI another scene tab came to the front before ", step.get_method(), ": ", front.scene_file_path if front else "none")
			get_editor_interface().open_scene_from_path(GUI_SCENE)
			await _until(func(): return get_editor_interface().get_edited_scene_root() != null and get_editor_interface().get_edited_scene_root().scene_file_path == GUI_SCENE)
			await _frames(10)
		var current_root := get_editor_interface().get_edited_scene_root()
		if current_root != first_root:
			print("EDITOR_GUI the edited scene was reloaded before ", step.get_method())
			first_root = current_root
		await step.call(current_root)
	edited = get_editor_interface().get_edited_scene_root()
	get_editor_interface().mark_scene_as_unsaved()
	_check(get_editor_interface().save_scene() == OK, "saving the GUI scene failed")
	# Close the tab: dev.py deletes the scene afterwards, and a layout whose current scene is gone makes the next
	# editor start open nothing (verify_editor's "no edited scene").
	_check(get_editor_interface().close_scene() == OK, "closing the GUI scene failed")
	await _frames(5)
	_gui_done()

func _gui_connect(edited: Node) -> void:
	var player := edited.get_node("Player")
	var holder := edited.get_node("Holder")
	var base := get_editor_interface().get_base_control()
	get_editor_interface().edit_node(player)
	await _frames(10)
	var dock := _find_class(base, "ConnectionsDock") as Control
	_check(dock != null, "no Connections dock")
	if dock == null:
		return
	if not dock.is_visible_in_tree():
		_check(await _click_dock_tab(dock), "clicking the Node tab did not show the Connections dock")
	await _frames(10)
	var tree := _find_tree(dock)
	await _until(func(): return _tree_find(tree, func(item): return item.get_text(0).begins_with("kotlin_damaged")) != null)
	var signal_item := _tree_find(tree, func(item): return item.get_text(0).begins_with("kotlin_damaged"))
	_check(signal_item != null, "the Connections dock does not list kotlin_damaged: %s" % str(_tree_items(tree.get_root(), []).map(func(i): return i.get_text(0))))
	if signal_item == null:
		return
	_check(await _select_tree_item(tree, signal_item), "a click on kotlin_damaged did not select it")
	var connect_button := _find_button(dock, "Connect...")
	_check(connect_button != null and not connect_button.disabled, "the Connect... button is not enabled")
	if connect_button == null:
		return
	var connect_presses := [0]
	connect_button.pressed.connect(func(): connect_presses[0] += 1)
	await _gui_click(connect_button)
	await _frames(10)
	print("EDITOR_GUI connect presses=", connect_presses[0], " hovered=", get_tree().root.gui_get_hovered_control(), " button=", connect_button.get_global_rect(), " disabled=", connect_button.disabled)
	var dialog := _find_class(dock, "ConnectDialog") as ConfirmationDialog
	_check(dialog != null and dialog.visible, "the Connect... click did not open the connect dialog")
	if dialog == null or not dialog.visible:
		return
	var scene_tree := _find_tree(_find_class(dialog, "SceneTreeEditor"))
	var holder_item := _tree_find(scene_tree, func(item): return item.get_text(0) == "Holder")
	_check(holder_item != null, "the dialog's scene tree does not list Holder")
	if holder_item == null:
		return
	await _frames(20)
	_check(await _select_tree_item(scene_tree, holder_item), "clicks on Holder in the dialog's tree did not select it")
	print("EDITOR_GUI dialog window embedded=", dialog.is_embedded(), " pos=", dialog.position, " size=", dialog.size,
		" tree rect=", scene_tree.get_global_rect(), " item rect=", scene_tree.get_item_area_rect(holder_item, 0),
		" selected=", scene_tree.get_selected().get_text(0) if scene_tree.get_selected() != null else "none")
	var pick := _find_button(dialog, "Pick")
	_check(pick != null, "the dialog has no Pick button")
	if pick == null:
		return
	var presses := [0]
	pick.pressed.connect(func(): presses[0] += 1)
	print("EDITOR_GUI pick disabled=", pick.disabled, " focus=", dialog.has_focus())
	await _frames(10)
	await _gui_click(pick)
	var hovered = dialog.gui_get_hovered_control()
	print("EDITOR_GUI pick presses=", presses[0], " hovered=", hovered, " ", hovered.get_global_rect() if hovered != null else "", " focus_owner=", dialog.gui_get_focus_owner())
	await _frames(10)
	var popup: Window = null
	for child in dialog.get_children(true):
		if child is AcceptDialog and child.title == "Select Method":
			popup = child
	print("EDITOR_GUI pick=", pick.get_global_rect(), " popup=", popup, " visible=", popup.visible if popup != null else false)
	_check(popup != null and popup.visible, "the Pick click did not open the method picker")
	var method_tree := _find_tree(popup) if popup != null else null
	var method_names: Array = []
	if method_tree != null:
		method_names = _tree_items(method_tree.get_root(), []).map(func(i): return str(i.get_metadata(0)))
	print("EDITOR_GUI methods offered for Holder: ", method_names.filter(func(n): return n.begins_with("kotlin_")))
	var hit_item := _tree_find(method_tree, func(item): return str(item.get_metadata(0)) == "kotlin_hit") if method_tree != null else null
	_check(hit_item != null, "the method picker does not offer kotlin_hit: %s" % str(method_names))
	if hit_item == null:
		return
	await _click_tree_item(method_tree, hit_item, true)
	await _frames(5)
	var method_edit: LineEdit = null
	for edit in dialog.find_children("*", "LineEdit", true, false):
		if edit.text == "kotlin_hit":
			method_edit = edit
	_check(method_edit != null, "picking kotlin_hit did not fill the receiver method")
	_shot_window(dialog, "editor-gui-connect.png")
	# Measured (P5-67's first regression): once in a while the Connect press lands in the frame the method picker
	# closes and does nothing. Wait for the button, click, and allow one logged re-click — a real refusal still fails.
	for attempt in 2:
		await _until(func(): return dialog.get_ok_button().is_visible_in_tree() and not dialog.get_ok_button().disabled, 120)
		await _frames(3)
		await _gui_click(dialog.get_ok_button())
		if await _until(func(): return not dialog.visible, 60):
			break
		print("EDITOR_GUI Connect click ", attempt + 1, " left the dialog open; clicking again")
	_check(not dialog.visible, "the Connect click did not close the dialog")
	var connected := func() -> bool:
		for connection in player.get_signal_connection_list("kotlin_damaged"):
			if connection["callable"].get_object() == holder and connection["callable"].get_method() == &"kotlin_hit" \
					and int(connection["flags"]) & CONNECT_PERSIST:
				return true
		return false
	_check(connected.call(), "the dialog did not connect kotlin_damaged → Holder.kotlin_hit with CONNECT_PERSIST")
	var history := get_undo_redo().get_history_undo_redo(get_undo_redo().get_object_history_id(edited))
	history.undo()
	_check(not connected.call(), "undo did not remove the connection")
	history.redo()
	_check(connected.call(), "redo did not restore the connection")
	await _gui_goto_method(tree)

# P5-24 — "go to method" on the Kotlin connection: activating its row in the Connections dock asks the script for
# `get_member_line("kotlin_hit")` (`script_goto_method`) and opens the external editor there. The command is a marker
# writer, so the file and line the developer's editor would get are read back and compared with the declaration.
func _gui_goto_method(tree: Tree) -> void:
	var marker := OS.get_environment("GODOT_KOTLIN_SHOT_DIR").path_join("editor-gui-goto.marker")
	if FileAccess.file_exists(marker):
		DirAccess.remove_absolute(marker)
	var previous = ProjectSettings.get_setting("godot_kotlin/editor/external_command", [])
	# P5-138 — recorded by the test opener into the marker; nothing is launched.
	var previous_opener := OS.get_environment("GODOT_KOTLIN_TEST_OPENER")
	OS.set_environment("GODOT_KOTLIN_TEST_OPENER", marker)
	ProjectSettings.set_setting("godot_kotlin/editor/external_command",
		["/bin/sh", "-c", "echo \"$0:$1:$2\" >> \"$3\"", "{file}", "{line}", "{col}", marker])
	await _until(func(): return _tree_find(tree, func(item): return item.get_text(0).contains("kotlin_hit")) != null)
	var row := _tree_find(tree, func(item): return item.get_text(0).contains("kotlin_hit"))
	_check(row != null, "the Connections dock does not show the kotlin_hit connection")
	if row != null:
		await _click_tree_item(tree, row, true)
		await _until(func(): return FileAccess.file_exists(marker), 300)
		var opened := FileAccess.get_file_as_string(marker).strip_edges()
		var declared := -1
		var lines := FileAccess.get_file_as_string("res://scripts/export_holder.kt").split("\n")
		for i in lines.size():
			if lines[i].strip_edges().begins_with("fun kotlin_hit("):
				declared = i + 1
		print("EDITOR_GUI goto method opened=", opened, " declared_line=", declared)
		_check(opened.ends_with("export_holder.kt:%d:1" % declared), "go to method opened %s, expected export_holder.kt:%d:1" % [opened, declared])
	ProjectSettings.set_setting("godot_kotlin/editor/external_command", previous)
	OS.set_environment("GODOT_KOTLIN_TEST_OPENER", previous_opener)

func _inspector_property(path: String) -> EditorProperty:
	for property in get_editor_interface().get_inspector().find_children("*", "EditorProperty", true, false):
		if property.get_edited_property() == StringName(path):
			return property
	return null

func _show_inspector() -> void:
	var inspector := get_editor_interface().get_inspector()
	if not inspector.is_visible_in_tree():
		_check(await _click_dock_tab(inspector), "clicking the Inspector tab did not show the Inspector")

func _gui_resource_picker(edited: Node) -> void:
	var loadout := edited.get_node("Loadout")
	get_editor_interface().edit_node(loadout)
	await _show_inspector()
	await _frames(10)
	var property := _inspector_property("item")
	_check(property != null, "the Inspector has no `item` property for loadout.kt")
	if property == null:
		return
	get_editor_interface().get_inspector().ensure_control_visible(property)
	await _frames(5)
	var picker := property.find_children("*", "EditorResourcePicker", true, false)
	_check(not picker.is_empty() and picker[0].base_type == "KotlinItem", "the item property's picker is not typed KotlinItem")
	if picker.is_empty():
		return
	var edit_button: Button = null
	for child in picker[0].get_children():
		if child is Button and child.toggle_mode:
			edit_button = child
	await _gui_click(edit_button)
	await _frames(5)
	var menu: PopupMenu = null
	for child in picker[0].get_children(true):
		if child is PopupMenu and child.visible:
			menu = child
	_check(menu != null, "a click on the Inspector's picker did not open its menu")
	if menu == null:
		return
	var target := -1
	for i in menu.item_count:
		if menu.get_item_text(i).contains("KotlinItem"):
			target = i
	_check(target >= 0, "the Inspector's picker does not offer KotlinItem")
	if target < 0:
		menu.hide()
		return
	for step in menu.item_count:
		if menu.get_focused_item() == target:
			break
		await _key(menu, KEY_DOWN)
	_check(menu.get_focused_item() == target, "the arrow keys did not reach New KotlinItem (at %d)" % menu.get_focused_item())
	_shot_window(menu, "editor-gui-picker.png")
	await _key(menu, KEY_ENTER)
	await _frames(10)
	var item = loadout.get("item")
	_check(item is Resource and item.get_script() != null and item.get_script().get_global_name() == &"KotlinItem",
		"the Inspector did not assign a new KotlinItem: %s" % str(item))
	var history := get_undo_redo().get_history_undo_redo(get_undo_redo().get_object_history_id(edited))
	history.undo()
	_check(loadout.get("item") == null, "undo did not clear the item: %s" % str(loadout.get("item")))
	history.redo()
	_check(loadout.get("item") == item, "redo did not restore the item")

func _gui_node_picker(edited: Node) -> void:
	var loadout := edited.get_node("Loadout")
	var property := _inspector_property("body")
	_check(property != null, "the Inspector has no `body` property for loadout.kt")
	if property == null:
		return
	get_editor_interface().get_inspector().ensure_control_visible(property)
	await _frames(5)
	var assign: Button = null
	for button in property.find_children("*", "Button", true, false):
		if button.is_visible_in_tree() and button.text.contains("Assign"):
			assign = button
	_check(assign != null, "the body property has no Assign button")
	if assign == null:
		return
	await _gui_click(assign)
	await _frames(10)
	var dialog := _find_class(property, "SceneTreeDialog", true) as ConfirmationDialog
	if dialog == null:
		dialog = _find_class(get_editor_interface().get_base_control(), "SceneTreeDialog", true) as ConfirmationDialog
	_check(dialog != null, "the Assign click did not open the node picker")
	if dialog == null:
		return
	var tree := _find_tree(dialog)
	await _until(func(): return _tree_find(tree, func(item): return item.get_text(0) == "Rider") != null)
	var offered := _tree_items(tree.get_root(), []).filter(func(i): return i.is_selectable(0)).map(func(i): return i.get_text(0))
	print("EDITOR_GUI node picker offers ", offered)
	_check(offered == ["Rider"], "the node picker for CharacterBody2D offers %s" % str(offered))
	var rider_item := _tree_find(tree, func(item): return item.get_text(0) == "Rider")
	if rider_item == null:
		return
	await _click_tree_item(tree, rider_item)
	_shot_window(dialog, "editor-gui-node-picker.png")
	await _gui_click(dialog.get_ok_button())
	await _frames(10)
	_check(loadout.get("body") == edited.get_node("Rider"), "the node picker did not assign Rider: %s" % str(loadout.get("body")))

# P5-23 — the Inspector's array editor on `squad: List<CharacterBody2D?>`: expand it, "Add Element" (the engine puts a
# null in the new row, which a nullable-element container accepts), then the row's own node picker fills it.
# Poll (bounded) until `ready` answers true: a dock or dialog fills its tree a few frames after it is shown.
func _until(ready: Callable, frames := 120) -> bool:
	for i in frames:
		if ready.call():
			return true
		await get_tree().process_frame
	return ready.call()

## P5-108 — scrolls the Inspector until [control] is inside the visible part of its viewport: `ensure_control_visible`
## is deferred, and a property near the end of a long list can still be below the window when the next click lands.
func _reveal(control: Control) -> void:
	var inspector := get_editor_interface().get_inspector()
	inspector.ensure_control_visible(control)
	await _frames(8)
	for attempt in 10:
		var visible := inspector.get_global_rect().grow_individual(0, -200, 0, -200)
		var rect := control.get_global_rect()
		if rect.position.y >= visible.position.y and rect.end.y <= visible.end.y:
			await _frames(4)
			return
		inspector.scroll_vertical += int(rect.get_center().y - visible.get_center().y)
		await _frames(4)

## P5-108 — picks "New <type>" from an EditorResourcePicker the way a person does: the picker's arrow button, then the
## arrow keys and Enter in its menu. Answers whether the menu offered and accepted the entry.
func _pick_new_resource(picker: EditorResourcePicker, type_name: String, shot := "") -> bool:
	var edit_button: Button = null
	for child in picker.get_children():
		if child is Button and child.toggle_mode:
			edit_button = child
	if edit_button == null:
		print("EDITOR_GUI picker for ", type_name, " has no toggle button: ", picker.get_children().map(func(c): return c.get_class()))
		return false
	await _reveal(edit_button)
	await _gui_click(edit_button)
	await _frames(5)
	var menu: PopupMenu = null
	for child in picker.get_children(true):
		if child is PopupMenu and child.visible:
			menu = child
	if menu == null:
		print("EDITOR_GUI picker for ", type_name, " opened no menu (button ", edit_button.get_global_rect(), " root ", get_tree().root.size,
			" inspector ", get_editor_interface().get_inspector().get_global_rect(), " hovered ", get_tree().root.gui_get_hovered_control(),
			" pressed ", edit_button.button_pressed, ")")
		_shot_window(get_tree().root, "editor-gui-picker-miss.png")
		return false
	var target := -1
	for i in menu.item_count:
		# 4.8 lists the creatable types under a "New" separator, one item per class name.
		if menu.get_item_text(i) == "New " + type_name or (menu.get_item_text(i) == type_name and not menu.is_item_separator(i)):
			target = i
	if target < 0:
		print("EDITOR_GUI the picker for ", type_name, " offers ", range(menu.item_count).map(func(i): return menu.get_item_text(i)))
		menu.hide()
		return false
	for step in menu.item_count:
		if menu.get_focused_item() == target:
			break
		await _key(menu, KEY_DOWN)
	if shot != "":
		_shot_window(menu, shot)
	await _key(menu, KEY_ENTER)
	await _frames(10)
	return true

## Matrix 2.9 (P5-108) — an export with the author's own setter (`theme`, which counts its calls) assigned through the
## Inspector's resource picker. In the editor the non-tool script is a placeholder that stores the value; the saved
## scene's run then shows the setter ran once at load and the property owns the resource.
func _gui_accessor_export(edited: Node) -> void:
	var loadout := edited.get_node("Loadout")
	get_editor_interface().edit_node(loadout)
	await _show_inspector()
	await _until(func(): return _inspector_property("theme") != null)
	var property := _inspector_property("theme")
	_check(property != null, "the Inspector has no `theme` property for loadout.kt")
	if property == null:
		return
	get_editor_interface().get_inspector().ensure_control_visible(property)
	await _frames(5)
	var pickers := property.find_children("*", "EditorResourcePicker", true, false)
	_check(not pickers.is_empty() and pickers[0].base_type == "LabelSettings", "the theme property's picker is not typed LabelSettings")
	if pickers.is_empty():
		return
	_check(await _pick_new_resource(pickers[0], "LabelSettings", "editor-gui-accessor-picker.png"), "the theme picker did not offer New LabelSettings")
	var theme = loadout.get("theme")
	print("EDITOR_GUI theme after the picker: ", theme)
	_check(theme is LabelSettings, "the Inspector did not assign a LabelSettings to the accessor export: %s" % str(theme))

## Matrix 3.4 (P5-108) — Resource rows: `looks` (List<LabelSettings?>) takes Add Element's empty slot and then a New
## LabelSettings from the row's own picker; `strictLooks` (List<LabelSettings>) refuses the empty slot, so the list
## stays empty (Kotlin's non-null contract, the documented difference from GDScript's Array[LabelSettings]).
func _gui_resource_rows(edited: Node) -> void:
	var loadout := edited.get_node("Loadout")
	get_editor_interface().edit_node(loadout)
	await _frames(10)
	for name in ["looks", "strictLooks"]:
		await _until(func(): return _inspector_property(name) != null)
		var property := _inspector_property(name)
		_check(property != null, "the Inspector has no `%s` property" % name)
		if property == null:
			return
		get_editor_interface().get_inspector().ensure_control_visible(property)
		await _frames(5)
		var toggle: Button = null
		for b in _buttons(property):
			if b.text.begins_with("Array["):
				toggle = b
		_check(toggle != null, "`%s` shows no Array[...] button" % name)
		if toggle == null:
			return
		await _reveal(toggle)
		await _gui_click(toggle)
		var find_add := func() -> Button:
			var current := _inspector_property(name)
			if current == null:
				return null
			for b in _buttons(current):
				if b.text == "Add Element":
					return b
			return null
		await _until(func(): return find_add.call() != null)
		var add: Button = find_add.call()
		if add == null:
			print("EDITOR_GUI ", name, " buttons after the toggle: ", _buttons(_inspector_property(name)).map(func(b): return b.text))
		_check(add != null, "`%s` shows no Add Element" % name)
		if add == null:
			return
		await _reveal(add)
		await _gui_click(add)
		await _frames(20)
		var after = loadout.get(name)
		print("EDITOR_GUI ", name, " after Add Element: ", after)
		# Matrix 3.4 (P5-305) — "Add Element" inserts a null slot for BOTH spellings: the generator strips the element
		# `?` before computing metadata (script-tables.gradle.kts:6113), so `List<LabelSettings>` and
		# `List<LabelSettings?>` publish the same `Array[LabelSettings]` and the editor placeholder stores [null] for
		# each. Kotlin's non-null contract is enforced only at the Kotlin write boundary, checked where Kotlin runs.
		_check(after is Array and after.size() == 1 and after[0] == null,
			"Add Element did not store one empty slot in `%s`: %s" % [name, str(after)])
		if name == "strictLooks":
			continue
		var find_row_picker := func() -> EditorResourcePicker:
			var current := _inspector_property("looks")
			if current == null:
				return null
			for p in current.find_children("*", "EditorResourcePicker", true, false):
				if p.is_visible_in_tree() and p.base_type == "LabelSettings":
					return p
			return null
		await _until(func(): return find_row_picker.call() != null)
		var row_picker: EditorResourcePicker = find_row_picker.call()
		_check(row_picker != null, "the new `looks` row has no LabelSettings picker")
		if row_picker == null:
			return
		_check(await _pick_new_resource(row_picker, "LabelSettings", "editor-gui-resource-row.png"), "the row picker did not offer New LabelSettings")
		await _until(func(): return loadout.get("looks").size() == 1 and loadout.get("looks")[0] != null)
		var filled = loadout.get("looks")
		print("EDITOR_GUI looks after the row picker: ", filled)
		_check(filled.size() == 1 and filled[0] is LabelSettings, "the row was not filled with a LabelSettings: %s" % str(filled))

## Matrix 2.5/2.6 (P5-109) — how the editor shows Kotlin overloads and default arguments: the Connections dialog's
## method picker for `kotlin_damaged(amount: int)`, opened by clicks, targeting the Arity node. With "Compatible
## Methods Only" on, a default argument is what admits `arity_default_sum(a, b = 5)` and only the one-argument
## `arity_over` overload is offered; with it off, every overload is its own row with its own signature. The picker's
## signature text never shows a default value — the GDScript method `gd_default(a, b = 5)` reads the same way.
func _picker_rows(edited: Node, target: String) -> Array:
	var player := edited.get_node("Player")
	var base := get_editor_interface().get_base_control()
	get_editor_interface().edit_node(player)
	await _frames(10)
	var dock := _find_class(base, "ConnectionsDock") as Control
	if dock == null:
		return []
	if not dock.is_visible_in_tree():
		await _click_dock_tab(dock)
	await _frames(10)
	var tree := _find_tree(dock)
	await _until(func(): return _tree_find(tree, func(item): return item.get_text(0).begins_with("kotlin_damaged")) != null)
	var signal_item := _tree_find(tree, func(item): return item.get_text(0).begins_with("kotlin_damaged"))
	if signal_item == null or not await _select_tree_item(tree, signal_item):
		return []
	var connect_button := _find_button(dock, "Connect...")
	if connect_button == null:
		return []
	await _gui_click(connect_button)
	await _until(func(): var d := _find_class(dock, "ConnectDialog"); return d != null and d.visible, 60)
	var dialog := _find_class(dock, "ConnectDialog") as ConfirmationDialog
	if dialog == null or not dialog.visible:
		return []
	var scene_tree := _find_tree(_find_class(dialog, "SceneTreeEditor"))
	await _frames(20)
	var item := _tree_find(scene_tree, func(i): return i.get_text(0) == target)
	if item == null or not await _select_tree_item(scene_tree, item):
		dialog.hide()
		return []
	var pick := _find_button(dialog, "Pick")
	await _frames(10)
	await _gui_click(pick)
	await _frames(10)
	var popup: Window = null
	for child in dialog.get_children(true):
		if child is AcceptDialog and child.title == "Select Method":
			popup = child
	if popup == null or not popup.visible:
		dialog.hide()
		return []
	return [dialog, popup]

func _row_texts(popup: Window) -> Array:
	var method_tree := _find_tree(popup)
	return _tree_items(method_tree.get_root(), []).map(func(i): return i.get_text(0))

## Sets a check button in the picker to [on] by clicking it (only when it differs); answers the state it had.
func _set_check(popup: Window, text: String, on: bool) -> bool:
	var button := _find_button(popup, text)
	if button == null:
		return on
	var was := button.button_pressed
	if was != on:
		await _gui_click(button)
		await _until(func(): return button.button_pressed == on, 30)
		await _frames(5)
	return was

func _gui_method_display(edited: Node) -> void:
	var opened: Array = await _picker_rows(edited, "Arity")
	_check(opened.size() == 2, "the method picker did not open for the Arity target")
	if opened.size() != 2:
		return
	var dialog: ConfirmationDialog = opened[0]
	var popup: Window = opened[1]
	# The two toggles are remembered per project; set them, and put them back afterwards.
	var had_script_only := await _set_check(popup, "Script Methods Only", true)
	var had_compatible := await _set_check(popup, "Compatible Methods Only", true)
	var compatible := _row_texts(popup).filter(func(s): return str(s).begins_with("arity_"))
	print("EDITOR_GUI picker rows (compatible only) for kotlin_damaged(amount: int): ", compatible)
	_shot_window(popup, "editor-gui-method-overloads.png")
	_check(compatible.has("arity_over(a: int)") and not compatible.has("arity_over()") and not compatible.has("arity_over(a: int, b: int)"),
		"the compatible filter did not pick the one-argument overload: %s" % str(compatible))
	_check(compatible.has("arity_default_sum(a: int, b: int)") and compatible.has("arity_let_sum(a: int, b: int, c: int)")
		and compatible.has("arity_window(a: int, b: int)") and not compatible.has("arity_window()"),
		"a method made compatible by its default arguments is not offered: %s" % str(compatible))
	_check(not compatible.has("arity_greet(prefix: String, suffix: String)"), "a String-parameter method passed the int signal's filter: %s" % str(compatible))
	await _set_check(popup, "Compatible Methods Only", false)
	var all_rows := _row_texts(popup).filter(func(s): return str(s).begins_with("arity_"))
	print("EDITOR_GUI picker rows (all) for Arity: ", all_rows)
	_check(all_rows.has("arity_over()") and all_rows.has("arity_over(a: int)") and all_rows.has("arity_over(a: int, b: int)")
		and all_rows.has("arity_rest()") and all_rows.has("arity_rest(a: int, b: int, ...)"),
		"the overloads are not each listed with their own signature: %s" % str(all_rows))
	_shot_window(popup, "editor-gui-method-overloads-all.png")
	popup.hide()
	await _frames(10)
	# The same dialog, the GDScript node as the target: its defaulted method is drawn without the default too.
	var scene_tree := _find_tree(_find_class(dialog, "SceneTreeEditor"))
	var gd_item := _tree_find(scene_tree, func(i): return i.get_text(0) == "GdDefaults")
	_check(gd_item != null and await _select_tree_item(scene_tree, gd_item), "the dialog did not select GdDefaults")
	var pick := _find_button(dialog, "Pick")
	await _gui_click(pick)
	await _until(func(): return popup.visible, 60)
	var gd_rows := _row_texts(popup).filter(func(s): return str(s).begins_with("gd_"))
	print("EDITOR_GUI picker rows for the GDScript gd_default(a, b = 5): ", gd_rows)
	_check(gd_rows == ["gd_default(a: int, b: int)"], "the GDScript comparison row is %s" % str(gd_rows))
	await _set_check(popup, "Compatible Methods Only", had_compatible)
	await _set_check(popup, "Script Methods Only", had_script_only)
	popup.hide()
	dialog.hide()
	await _frames(10)

## Matrix 3.4 (P5-124) — script-class rows: `kit` (List<KotlinItem?>) takes Add Element's empty slot, then a new
## KotlinItem from the row's own picker (typed by the global class name), the same way a person fills the row.
func _gui_script_rows(edited: Node) -> void:
	var loadout := edited.get_node("Loadout")
	get_editor_interface().edit_node(loadout)
	await _frames(10)
	await _until(func(): return _inspector_property("kit") != null)
	var property := _inspector_property("kit")
	_check(property != null, "the Inspector has no `kit` property")
	if property == null:
		return
	await _reveal(property)
	var toggle: Button = null
	for b in _buttons(property):
		if b.text.begins_with("Array["):
			toggle = b
	_check(toggle != null and toggle.text.begins_with("Array[KotlinItem]"), "`kit` shows no Array[KotlinItem] button: %s" % str(_buttons(property).map(func(b): return b.text)))
	if toggle == null:
		return
	await _reveal(toggle)
	await _gui_click(toggle)
	var find_add := func() -> Button:
		var current := _inspector_property("kit")
		if current == null:
			return null
		for b in _buttons(current):
			if b.text == "Add Element":
				return b
		return null
	await _until(func(): return find_add.call() != null)
	var add: Button = find_add.call()
	_check(add != null, "`kit` shows no Add Element")
	if add == null:
		return
	await _reveal(add)
	await _gui_click(add)
	await _until(func(): return loadout.get("kit") is Array and loadout.get("kit").size() == 1)
	var after = loadout.get("kit")
	print("EDITOR_GUI kit after Add Element: ", after)
	_check(after is Array and after.size() == 1 and after[0] == null, "Add Element did not store one empty slot in `kit`: %s" % str(after))
	var find_row_picker := func() -> EditorResourcePicker:
		var current := _inspector_property("kit")
		if current == null:
			return null
		for p in current.find_children("*", "EditorResourcePicker", true, false):
			if p.is_visible_in_tree() and p.base_type == "KotlinItem":
				return p
		return null
	await _until(func(): return find_row_picker.call() != null)
	var row_picker: EditorResourcePicker = find_row_picker.call()
	_check(row_picker != null, "the new `kit` row has no KotlinItem picker")
	if row_picker == null:
		return
	_check(await _pick_new_resource(row_picker, "KotlinItem", "editor-gui-script-row.png"), "the row picker did not offer New KotlinItem")
	await _until(func(): return loadout.get("kit").size() == 1 and loadout.get("kit")[0] != null)
	var filled = loadout.get("kit")
	print("EDITOR_GUI kit after the row picker: ", filled)
	_check(filled.size() == 1 and filled[0] is Resource and filled[0].get_script() != null
		and filled[0].get_script().get_global_name() == &"KotlinItem", "the row was not filled with a KotlinItem: %s" % str(filled))

func _buttons(root: Node) -> Array:
	return root.find_children("*", "Button", true, false).filter(func(b): return b.is_visible_in_tree())

func _gui_array_rows(edited: Node) -> void:
	var loadout := edited.get_node("Loadout")
	var property := _inspector_property("squad")
	_check(property != null, "the Inspector has no `squad` property for loadout.kt")
	if property == null:
		return
	get_editor_interface().get_inspector().ensure_control_visible(property)
	await _frames(5)
	var labels := _buttons(property).map(func(b): return b.text)
	print("EDITOR_GUI squad buttons before expand: ", labels)
	var toggle: Button = null
	for b in _buttons(property):
		if b.text.begins_with("Array["):
			toggle = b
	_check(toggle != null, "the squad property shows no Array[...] button: %s" % str(labels))
	if toggle == null:
		return
	await _gui_click(toggle)
	# The Inspector rebuilds a property's editor when it unfolds, so the editor is looked up again each time.
	var find_add := func() -> Button:
		var current := _inspector_property("squad")
		if current == null:
			return null
		for b in _buttons(current):
			if b.text == "Add Element":
				return b
		return null
	await _until(func(): return find_add.call() != null)
	property = _inspector_property("squad")
	var add: Button = find_add.call()
	_check(add != null, "expanding the squad array shows no Add Element: %s" % str(_buttons(property).map(func(b): return b.text)))
	if add == null:
		return
	get_editor_interface().get_inspector().ensure_control_visible(add)
	await _frames(5)
	await _gui_click(add)
	await _until(func(): return loadout.get("squad") is Array and loadout.get("squad").size() == 1)
	var after_add = loadout.get("squad")
	print("EDITOR_GUI squad after Add Element: ", after_add)
	_check(after_add is Array and after_add.size() == 1 and after_add[0] == null, "Add Element did not store one empty slot: %s" % str(after_add))
	var find_assign := func() -> Button:
		var current := _inspector_property("squad")
		if current == null:
			return null
		for b in _buttons(current):
			if b.text.contains("Assign"):
				return b
		return null
	await _until(func(): return find_assign.call() != null)
	property = _inspector_property("squad")
	var assign: Button = find_assign.call()
	_check(assign != null, "the new row has no Assign button: %s" % str(_buttons(property).map(func(b): return b.text)))
	if assign == null:
		return
	get_editor_interface().get_inspector().ensure_control_visible(assign)
	await _frames(5)
	await _gui_click(assign)
	await _frames(10)
	var dialog := _find_class(get_editor_interface().get_base_control(), "SceneTreeDialog", true) as ConfirmationDialog
	_check(dialog != null, "the row's Assign click did not open the node picker")
	if dialog == null:
		return
	var tree := _find_tree(dialog)
	await _until(func(): return _tree_find(tree, func(item): return item.get_text(0) == "Rider") != null)
	var rider_item := _tree_find(tree, func(item): return item.get_text(0) == "Rider")
	_check(rider_item != null and await _select_tree_item(tree, rider_item), "the row's node picker did not select Rider")
	_shot_window(dialog, "editor-gui-array-row.png")
	await _gui_click(dialog.get_ok_button())
	await _frames(10)
	var filled = loadout.get("squad")
	print("EDITOR_GUI squad after Assign: ", filled)
	_check(filled is Array and filled.size() == 1 and filled[0] == edited.get_node("Rider"), "the row was not filled with Rider: %s" % str(filled))
	var history := get_undo_redo().get_history_undo_redo(get_undo_redo().get_object_history_id(edited))
	history.undo()
	# The editor may merge "Add Element" and the assignment into one step on this array; either prior state is right.
	var undone = loadout.get("squad")
	print("EDITOR_GUI squad after undo: ", undone)
	_check(undone == [] or (undone.size() == 1 and undone[0] == null), "undo did not return to a prior state: %s" % str(undone))
	history.redo()
	_check(loadout.get("squad").size() == 1 and loadout.get("squad")[0] == edited.get_node("Rider"), "redo did not refill the row")

# P5-34 — scalar edits the way a person makes them (matrix 3.2/3.5/3.6): type a number into `lives`' spin slider and
# press Enter, pick an entry of `stance`'s enum drop-down with the keyboard, then undo with the editor's own shortcut.
# Matrix 3.4 — dictionary rows edited through the Inspector the way a person does: unfold the property, type a key and
# a value into the "New Key"/"New Value" fields, press Add Key/Value Pair, retype an existing row's value, remove the
# row with its Remove button, and undo with Cmd+Z. `posts` (Map<String, Node?>) then takes a key with an empty value.
func _dict_property_toggle(path: String) -> Button:
	var property := _inspector_property(path)
	if property == null:
		return null
	for b in _buttons(property):
		if b.text.begins_with("Dictionary"):
			return b
	return null

func _dict_add_panel(path: String) -> Control:
	var property := _inspector_property(path)
	if property == null:
		return null
	# The innermost panel holding the button: the property's own frame is a PanelContainer around everything.
	var found: Control = null
	for panel in property.find_children("*", "PanelContainer", true, false):
		if panel.is_visible_in_tree() and _buttons(panel).any(func(b): return b.text == "Add Key/Value Pair"):
			if found == null or found.is_ancestor_of(panel):
				found = panel
	return found

func _visible_line_edits(root: Node) -> Array:
	return root.find_children("*", "LineEdit", true, false).filter(func(e): return e.is_visible_in_tree())

func _retype(edit: LineEdit, text: String) -> void:
	get_editor_interface().get_inspector().ensure_control_visible(edit)
	await _frames(3)
	await _gui_click(edit)
	await _frames(3)
	await _shortcut(KEY_A, true)
	await _type_text(text)
	await _shortcut(KEY_ENTER)
	await _frames(3)

func _gui_dictionary_rows(edited: Node) -> void:
	var loadout := edited.get_node("Loadout")
	get_editor_interface().edit_node(loadout)
	await _frames(10)
	await _until(func(): return _dict_property_toggle("nicknames") != null)
	var toggle := _dict_property_toggle("nicknames")
	_check(toggle != null, "the Inspector shows no Dictionary[...] button for `nicknames`")
	if toggle == null:
		return
	get_editor_interface().get_inspector().ensure_control_visible(toggle)
	await _frames(5)
	await _gui_click(toggle)
	await _until(func(): return _dict_add_panel("nicknames") != null)
	var panel := _dict_add_panel("nicknames")
	_check(panel != null, "unfolding `nicknames` shows no Add Key/Value Pair panel")
	if panel == null:
		return
	var fields := _visible_line_edits(panel)
	_check(fields.size() == 2, "the new-pair panel has %d text fields, not key and value" % fields.size())
	if fields.size() != 2:
		return
	await _retype(fields[0], "ace")
	await _retype(_visible_line_edits(_dict_add_panel("nicknames"))[1], "pilot")
	var add: Button = _buttons(_dict_add_panel("nicknames")).filter(func(b): return b.text == "Add Key/Value Pair")[0]
	get_editor_interface().get_inspector().ensure_control_visible(add)
	await _frames(5)
	await _gui_click(add)
	await _until(func(): return loadout.get("nicknames").size() == 1)
	var after_add: Dictionary = loadout.get("nicknames")
	print("EDITOR_GUI nicknames after Add Key/Value Pair: ", after_add, " value type ", typeof(after_add.get("ace")))
	_check(after_add.size() == 1 and after_add.get("ace") == &"pilot" and typeof(after_add.get("ace")) == TYPE_STRING_NAME, "Add Key/Value Pair stored %s" % str(after_add))
	# The row itself: its value field (outside the new-pair panel) is retyped in place.
	var row_value := func() -> LineEdit:
		var property := _inspector_property("nicknames")
		var add_panel := _dict_add_panel("nicknames")
		if property == null:
			return null
		for e in _visible_line_edits(property):
			if (add_panel == null or not add_panel.is_ancestor_of(e)) and e.text == "pilot":
				return e
		return null
	await _until(func(): return row_value.call() != null)
	var row: LineEdit = row_value.call()
	_check(row != null, "the new row shows no `pilot` value field")
	if row == null:
		return
	await _retype(row, "captain")
	await _until(func(): return loadout.get("nicknames").get("ace") == &"captain")
	print("EDITOR_GUI nicknames after retyping the row: ", loadout.get("nicknames"))
	_check(loadout.get("nicknames") == {"ace": &"captain"}, "retyping the row left %s" % str(loadout.get("nicknames")))
	# A second row, then its Remove button (rows are slots in order; the new-pair panel's own buttons are not rows).
	await _retype(_visible_line_edits(_dict_add_panel("nicknames"))[0], "bob")
	await _retype(_visible_line_edits(_dict_add_panel("nicknames"))[1], "x")
	var add2: Button = _buttons(_dict_add_panel("nicknames")).filter(func(b): return b.text == "Add Key/Value Pair")[0]
	get_editor_interface().get_inspector().ensure_control_visible(add2)
	await _frames(5)
	await _gui_click(add2)
	await _until(func(): return loadout.get("nicknames").size() == 2)
	print("EDITOR_GUI nicknames after the second pair: ", loadout.get("nicknames"))
	_check(loadout.get("nicknames") == {"ace": &"captain", "bob": &"x"}, "the second pair left %s" % str(loadout.get("nicknames")))
	var row_removes := func() -> Array:
		var property := _inspector_property("nicknames")
		var add_panel := _dict_add_panel("nicknames")
		if property == null:
			return []
		return _buttons(property).filter(func(b): return b.get_accessibility_name() == "Remove" and (add_panel == null or not add_panel.is_ancestor_of(b)))
	await _until(func(): return row_removes.call().size() == 2)
	var removes: Array = row_removes.call()
	_check(removes.size() == 2, "two rows show %d Remove buttons" % removes.size())
	if removes.size() != 2:
		return
	get_editor_interface().get_inspector().ensure_control_visible(removes[1])
	await _frames(5)
	await _gui_click(removes[1])
	await _until(func(): return loadout.get("nicknames").size() == 1)
	print("EDITOR_GUI nicknames after Remove on the second row: ", loadout.get("nicknames"))
	_check(loadout.get("nicknames") == {"ace": &"captain"}, "Remove on the second row left %s" % str(loadout.get("nicknames")))
	# The Inspector merges consecutive edits of one property into one undo step (UndoRedo MERGE_ENDS), so Cmd+Z goes
	# back to before the first pair and Shift+Cmd+Z forward to the last state. Nothing holds focus once the removed
	# row's button is gone: a click on the property's label gives the shortcut a focused editor, as a person would.
	var history := get_undo_redo().get_history_undo_redo(get_undo_redo().get_object_history_id(edited))
	var label_property := _inspector_property("nicknames")
	await _press_at(label_property.get_viewport(), label_property.get_global_rect().position + Vector2(20, 12))
	await _frames(5)
	await _shortcut(KEY_Z, true)
	await _until(func(): return loadout.get("nicknames").is_empty())
	print("EDITOR_GUI nicknames after Cmd+Z: ", loadout.get("nicknames"), " history now at ", history.get_current_action_name())
	_check(loadout.get("nicknames").is_empty(), "Cmd+Z did not undo the merged dictionary edits: %s" % str(loadout.get("nicknames")))
	await _shortcut(KEY_Z, true, true)
	await _until(func(): return loadout.get("nicknames").size() == 1)
	print("EDITOR_GUI nicknames after Shift+Cmd+Z: ", loadout.get("nicknames"))
	_check(loadout.get("nicknames") == {"ace": &"captain"}, "Shift+Cmd+Z did not redo the dictionary edits: %s" % str(loadout.get("nicknames")))
	# posts: Map<String, Node?> — a key whose value is left empty is a null slot, as GDScript's Dictionary[String, Node].
	await _until(func(): return _dict_property_toggle("posts") != null)
	var posts_toggle := _dict_property_toggle("posts")
	_check(posts_toggle != null, "the Inspector shows no Dictionary[...] button for `posts`")
	if posts_toggle == null:
		return
	get_editor_interface().get_inspector().ensure_control_visible(posts_toggle)
	await _frames(5)
	await _gui_click(posts_toggle)
	await _until(func(): return _dict_add_panel("posts") != null)
	var posts_panel := _dict_add_panel("posts")
	_check(posts_panel != null and _visible_line_edits(posts_panel).size() >= 1, "unfolding `posts` shows no new-key field")
	if posts_panel == null or _visible_line_edits(posts_panel).is_empty():
		return
	await _retype(_visible_line_edits(posts_panel)[0], "gate")
	var posts_add: Button = _buttons(_dict_add_panel("posts")).filter(func(b): return b.text == "Add Key/Value Pair")[0]
	get_editor_interface().get_inspector().ensure_control_visible(posts_add)
	await _frames(5)
	await _gui_click(posts_add)
	await _until(func(): return loadout.get("posts").size() == 1)
	print("EDITOR_GUI posts after Add Key/Value Pair: ", loadout.get("posts"))
	# A typed Dictionary[String, Node] holds an empty slot as a null Object, as GDScript's does.
	var posts: Dictionary = loadout.get("posts")
	_check(posts.size() == 1 and posts.has("gate") and posts["gate"] == null, "posts did not take an empty slot: %s" % str(posts))

# Matrix 2.4 — a three-level Kotlin chain (ChainChild : ChainMiddle : ChainBase) in the Inspector: the exports each
# ancestor declares are listed for the leaf, and the ones declared up the chain are edited through their own widgets
# (`tier` in ChainBase via its spin slider, `note` in ChainMiddle via its text field). The categories the Inspector
# draws are printed: since P5-41 `get_base_script()` answers the parent script, so the editor can see the chain.
func _gui_inherited_exports(edited: Node) -> void:
	var chain := edited.get_node("Chain")
	get_editor_interface().edit_node(chain)
	await _frames(10)
	await _until(func(): return _inspector_property("tier") != null and _inspector_property("note") != null and _inspector_property("extra") != null)
	var categories := get_editor_interface().get_inspector().find_children("*", "EditorInspectorCategory", true, false) \
		.filter(func(c): return c.is_visible_in_tree()).map(func(c): return c.get("label") if "label" in c else c.get_tooltip_text())
	print("EDITOR_GUI chain categories: ", categories)
	# P5-64 — a section per script in the chain, as GDScript's Inspector shows (leaf, middle, base).
	# A script section's title is drawn, not exposed (its tooltip text reads `class||`); the engine classes' read
	# `class|Node2D|`. So: three script sections, all before the first engine class — and the screenshot shows them.
	var script_sections := categories.filter(func(c): return str(c) == "class||").size()
	var first_engine := categories.find("class|Node2D|")
	_check(script_sections == 3 and first_engine == 3,
		"the Inspector shows %d per-script sections before the engine classes: %s" % [script_sections, str(categories)])
	_shot_window(get_tree().root, "editor-gui-chain-sections.png")
	for name in ["extra", "note", "tier", "tag"]:
		_check(_inspector_property(name) != null, "the Inspector does not list the inherited export `%s` for ChainChild" % name)
	var tier := _inspector_property("tier")
	if tier == null:
		return
	get_editor_interface().get_inspector().ensure_control_visible(tier)
	await _frames(5)
	var sliders := tier.find_children("*", "EditorSpinSlider", true, false)
	_check(not sliders.is_empty(), "`tier` (declared in ChainBase) shows no spin slider")
	if sliders.is_empty():
		return
	await _gui_click(sliders[0])
	await _frames(5)
	await _shortcut(KEY_A, true)
	await _type_text("9")
	await _shortcut(KEY_ENTER)
	await _until(func(): return chain.get("tier") == 9)
	var note := _inspector_property("note")
	var fields: Array = note.find_children("*", "LineEdit", true, false) if note != null else []
	_check(not fields.is_empty(), "`note` (declared in ChainMiddle) shows no text field")
	if not fields.is_empty():
		await _retype(fields[0], "edited")
		await _until(func(): return chain.get("note") == "edited")
	# (No method call here: in the editor a non-tool script's node holds a placeholder, which answers properties only;
	# the saved scene's run checks the Kotlin side.)
	print("EDITOR_GUI chain after editing: tier=", chain.get("tier"), " note=", chain.get("note"))
	_check(chain.get("tier") == 9 and chain.get("note") == "edited", "the inherited exports were not edited: tier=%s note=%s" % [chain.get("tier"), chain.get("note")])

func _type_text(text: String) -> void:
	for ch in text:
		for pressed in [true, false]:
			var key := InputEventKey.new()
			key.unicode = ch.unicode_at(0)
			key.keycode = OS.find_keycode_from_string(ch)
			key.pressed = pressed
			get_tree().root.push_input(key, true)
			await _frames(1)

func _shortcut(keycode: Key, meta := false, shift := false) -> void:
	for pressed in [true, false]:
		var key := InputEventKey.new()
		key.keycode = keycode
		key.physical_keycode = keycode
		key.meta_pressed = meta
		key.shift_pressed = shift
		key.pressed = pressed
		get_tree().root.push_input(key, true)
		await _frames(2)

func _gui_scalars(edited: Node) -> void:
	var loadout := edited.get_node("Loadout")
	get_editor_interface().edit_node(loadout)
	await _frames(10)
	# lives: Int — an EditorSpinSlider; a click without dragging opens its text field.
	var lives := _inspector_property("lives")
	_check(lives != null, "the Inspector has no `lives` property")
	if lives == null:
		return
	get_editor_interface().get_inspector().ensure_control_visible(lives)
	await _frames(5)
	var sliders := lives.find_children("*", "EditorSpinSlider", true, false)
	_check(not sliders.is_empty(), "`lives` shows no spin slider")
	if sliders.is_empty():
		return
	await _gui_click(sliders[0])
	await _frames(5)
	await _shortcut(KEY_A, true)  # select the old text (Cmd+A on macOS)
	await _type_text("42")
	await _shortcut(KEY_ENTER)
	await _until(func(): return loadout.get("lives") == 42)
	print("EDITOR_GUI lives after typing: ", loadout.get("lives"))
	_check(loadout.get("lives") == 42, "typing 42 into lives left %s" % str(loadout.get("lives")))
	# stance: a Kotlin enum class — PROPERTY_HINT_ENUM, an OptionButton.
	var stance := _inspector_property("stance")
	_check(stance != null, "the Inspector has no `stance` property")
	if stance == null:
		return
	get_editor_interface().get_inspector().ensure_control_visible(stance)
	await _frames(5)
	var options := stance.find_children("*", "OptionButton", true, false)
	_check(not options.is_empty(), "`stance` shows no drop-down")
	if options.is_empty():
		return
	var option: OptionButton = options[0]
	var labels := []
	for i in option.item_count:
		labels.append(option.get_item_text(i))
	print("EDITOR_GUI stance offers ", labels)
	_check(labels == ["Idle", "Guard", "Charge"] or labels == ["IDLE", "GUARD", "CHARGE"], "the stance drop-down offers %s" % str(labels))
	await _gui_click(option)
	await _frames(5)
	var popup := option.get_popup()
	_check(popup.visible, "a click on the stance drop-down did not open it")
	for step in 5:
		if popup.get_focused_item() == 2:
			break
		await _key(popup, KEY_DOWN)
	await _key(popup, KEY_ENTER)
	await _until(func(): return loadout.get("stance") == 2)
	_check(loadout.get("stance") == 2, "choosing Charge left stance at %s" % str(loadout.get("stance")))
	# Undo through the shortcut the editor binds (Cmd+Z on macOS), not through the history API.
	await _shortcut(KEY_Z, true)
	await _until(func(): return loadout.get("stance") == 1)
	print("EDITOR_GUI stance after Cmd+Z: ", loadout.get("stance"))
	_check(loadout.get("stance") == 1, "Cmd+Z did not undo the stance choice: %s" % str(loadout.get("stance")))
	await _shortcut(KEY_Z, true, true)
	await _until(func(): return loadout.get("stance") == 2)
	_check(loadout.get("stance") == 2, "Shift+Cmd+Z did not redo the stance choice: %s" % str(loadout.get("stance")))

# P5-36 — the tool button drawn by the Inspector for `@ExportToolButton`, clicked like a person would.
func _gui_tool_button(edited: Node) -> void:
	var tool := edited.get_node("Tool")
	get_editor_interface().edit_node(tool)
	await _frames(10)
	var find := func() -> Button:
		for b in get_editor_interface().get_inspector().find_children("*", "Button", true, false):
			if b.is_visible_in_tree() and b.text == "Bump":
				return b
		return null
	await _until(func(): return find.call() != null)
	var button: Button = find.call()
	_check(button != null, "the Inspector shows no Bump button for the tool script")
	if button == null:
		return
	get_editor_interface().get_inspector().ensure_control_visible(button)
	await _frames(5)
	var before := int(tool.call("kotlin_bumped"))
	await _gui_click(button)
	await _until(func(): return int(tool.call("kotlin_bumped")) == before + 1)
	print("EDITOR_GUI tool button bumped ", before, " -> ", tool.call("kotlin_bumped"))
	_check(int(tool.call("kotlin_bumped")) == before + 1, "clicking Bump did not run kotlin_bump")

func _gui_done() -> void:
	print("EDITOR_GUI_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)

# P5-16 — editor GDExtension hot reload. A frame-driven state machine, not a coroutine: the engine ends a reload by
# reloading every script, which cancels a suspended GDScript function. The phase lives in Engine metadata, which that
# reload does not touch. dev.py edits tool_store.kt and rebuilds (a staged deploy: the library behind the same path is
# a new real file) between "ready" and "go"; the reload itself is the editor's own focus-in path.
func _process(_delta: float) -> void:
	if OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") != "hotreload":
		return
	var dir := OS.get_environment("GODOT_KOTLIN_HOT_DIR")
	var frames := int(Engine.get_meta("kotlin_hot_frames", 0)) + 1
	Engine.set_meta("kotlin_hot_frames", frames)
	var phase := int(Engine.get_meta("kotlin_hot_phase", 0))
	var root = get_editor_interface().get_edited_scene_root()
	match phase:
		0:
			if frames < 30:
				return
			_check(root != null and root.name == "HotReload", "the hot-reload scene is not open")
			if root == null:
				_hot_done()
				return
			var tool = root.get_node("Tool")
			var player = root.get_node("Player")
			print("EDITOR_HOT before tool=", tool.call("kotlin_state"), " hot=", tool.has_method("kotlin_hot"), " processed=", tool.call("kotlin_processed"))
			_check(not tool.has_method("kotlin_hot"), "the tool already answers kotlin_hot before the rebuild")
			# Unsaved edits on both kinds of node: a real @Tool instance and a placeholder.
			tool.set("label", "edited-before-reload")
			player.set("speed", 6.5)
			# A focus-in with nothing changed must not reload.
			get_tree().root.propagate_notification(NOTIFICATION_APPLICATION_FOCUS_IN)
			Engine.set_meta("kotlin_hot_phase", 1)
			Engine.set_meta("kotlin_hot_frames", 0)
		1:
			if frames < 30:
				return
			_check(not root.get_node("Tool").has_method("kotlin_hot"), "an unchanged library reloaded on focus-in")
			Engine.set_meta("kotlin_hot_processed_before", int(root.get_node("Tool").call("kotlin_processed")))
			# The probe is a script too, and is reloaded with the rest; what it counted so far rides in Engine metadata.
			Engine.set_meta("kotlin_hot_failures", failures)
			FileAccess.open(dir.path_join("editor-hot-ready.txt"), FileAccess.WRITE).store_string(str(OS.get_process_id()))
			Engine.set_meta("kotlin_hot_phase", 2)
		2:
			if FileAccess.file_exists(dir.path_join("editor-hot-go.txt")):
				get_tree().root.propagate_notification(NOTIFICATION_APPLICATION_FOCUS_IN)
				Engine.set_meta("kotlin_hot_phase", 3)
				Engine.set_meta("kotlin_hot_frames", 0)
			elif frames > 60 * 600:
				_check(false, "dev.py never said go")
				_hot_done()
		3:
			if frames < 90:
				return
			failures = maxi(failures, int(Engine.get_meta("kotlin_hot_failures", 0)))
			var tool = root.get_node("Tool")
			var player = root.get_node("Player")
			var state := str(tool.call("kotlin_state")) if tool.has_method("kotlin_state") else "-"
			var hot := str(tool.call("kotlin_hot")) if tool.has_method("kotlin_hot") else "absent"
			var processed := int(tool.call("kotlin_processed")) if tool.has_method("kotlin_processed") else -1
			print("EDITOR_HOT after tool=", state, " hot=", hot, " level=", tool.get("hot_level"), " processed=", processed,
				" player_speed=", player.get("speed"))
			_check(hot == "hot-v2", "the tool node does not run the rebuilt code: kotlin_hot=%s" % hot)
			_check(tool.get("label") == "edited-before-reload", "the tool's exported value was not carried: %s" % tool.get("label"))
			_check(tool.get("hot_level") == 3, "the export the rebuild added is not on the tool: %s" % tool.get("hot_level"))
			_check(processed > 0, "the reloaded tool instance does not process: %d" % processed)
			_check(player.get("speed") == 6.5, "the placeholder lost its unsaved edit: %s" % player.get("speed"))
			var fresh := Node2D.new()
			fresh.set_script(load("res://scripts/tool_store.kt"))
			_check(fresh.has_method("kotlin_hot") and fresh.call("kotlin_hot") == "hot-v2", "a new instance is not on the rebuilt code")
			fresh.free()
			Engine.set_meta("kotlin_hot_phase", 4)
			_hot_done()

func _hot_done() -> void:
	print("EDITOR_HOT_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)


# Matrix 5.1/5.7 — the editor's own Debugger panel over a Kotlin stop. An EditorDebuggerPlugin hands over the session;
# breakpoints go in through `EditorDebuggerSession.set_breakpoint` (what the script editor's gutter calls) once the
# played scene has connected. At each stop the panel's own widgets are read — the "Stack Frames" tree rows and the
# variables inspector's rows — and driven with injected clicks: a caller frame row, then the Continue button.
const PANEL_SCENE := "res://scene/break_panel_probe.tscn"
const PANEL_STORE := "res://scripts/break_store.kt"

class PanelPlugin extends EditorDebuggerPlugin:
	var session: EditorDebuggerSession = null
	var breaks := 0
	var continues := 0
	var output := PackedStringArray()
	func _has_capture(prefix: String) -> bool:
		return false
	func _setup_session(id: int) -> void:
		session = get_session(id)
		session.breaked.connect(func(_can_debug): breaks += 1)
		session.continued.connect(func(): continues += 1)

func _panel_line(needle: String) -> int:
	var lines := FileAccess.get_file_as_string(PANEL_STORE).split("\n")
	for i in lines.size():
		if lines[i].contains(needle):
			return i + 1
	return -1

func _panel_debugger() -> Node:
	for d in get_editor_interface().get_base_control().find_children("*", "ScriptEditorDebugger", true, false):
		if d.is_visible_in_tree():
			return d
	var all := get_editor_interface().get_base_control().find_children("*", "ScriptEditorDebugger", true, false)
	return all[0] if not all.is_empty() else null

func _panel_stack_rows(debugger: Node) -> Array:
	for tree in debugger.find_children("*", "Tree", true, false):
		if tree.get_column_title(0) == "Stack Frames" and tree.get_root() != null:
			return _tree_items(tree.get_root(), []).filter(func(i): return i != tree.get_root())
	return []

func _panel_stack_tree(debugger: Node) -> Tree:
	for tree in debugger.find_children("*", "Tree", true, false):
		if tree.get_column_title(0) == "Stack Frames":
			return tree
	return null

# The variables inspector's rows as {"Locals/note": value, …}: the property names the panel lists, each read off the
# object the panel is showing.
func _panel_variables(debugger: Node) -> Dictionary:
	var rows := {}
	for inspector in debugger.find_children("*", "EditorDebuggerInspector", true, false):
		var shown = inspector.get_edited_object()
		for property in inspector.find_children("*", "EditorProperty", true, false):
			var name := String(property.get_edited_property())
			if name != "" and shown != null:
				rows[name] = shown.get(name)
	return rows

func _panel_button(debugger: Node, tooltip: String) -> Button:
	for b in debugger.find_children("*", "Button", true, false):
		if b.tooltip_text == tooltip and b.is_visible_in_tree():
			return b
	return null

func _panel_continue(debugger: Node) -> Button:
	for b in debugger.find_children("*", "Button", true, false):
		if b.tooltip_text == "Continue":
			return b
	return null

func _debug_panel_phase() -> void:
	await _frames(30)
	var plugin := PanelPlugin.new()
	add_debugger_plugin(plugin)
	var outer := _panel_line("fun kotlin_outer(")
	var inner := _panel_line("fun kotlin_inner(")
	print("DEBUG_PANEL breakpoints at ", PANEL_STORE, ":", outer, " and :", inner)
	get_editor_interface().play_custom_scene(PANEL_SCENE)
	await _until(func(): return plugin.session != null and plugin.session.is_active(), 1200)
	_check(plugin.session != null and plugin.session.is_active(), "the played scene never connected to the editor's debugger")
	if plugin.session == null or not plugin.session.is_active():
		_debug_panel_done(plugin)
		return
	# The played scene's prints reach the editor as the debugger's "output" messages (what the Output panel shows).
	var listening := _panel_debugger()
	if listening != null:
		listening.debug_data.connect(func(msg, data):
			if msg == "output" and data.size() > 0:
				for text in data[0]:
					plugin.output.append(str(text)))
	plugin.session.set_breakpoint(PANEL_STORE, outer, true)
	plugin.session.set_breakpoint(PANEL_STORE, inner, true)
	# Stop 1: kotlin_outer's entry.
	await _until(func(): return plugin.breaks >= 1, 1200)
	_check(plugin.breaks >= 1 and plugin.session.is_breaked(), "the Kotlin breakpoint never stopped the played scene")
	if plugin.breaks < 1:
		_debug_panel_done(plugin)
		return
	var debugger := _panel_debugger()
	_check(debugger != null and debugger.is_visible_in_tree(), "the Debugger panel is not shown at the stop")
	if debugger == null:
		_debug_panel_done(plugin)
		return
	await _until(func(): return not _panel_stack_rows(debugger).is_empty() and _panel_variables(debugger).has("Members/hits"), 600)
	var rows := _panel_stack_rows(debugger).map(func(i): return i.get_text(0))
	var vars := _panel_variables(debugger)
	print("DEBUG_PANEL stop 1 frames: ", rows)
	print("DEBUG_PANEL stop 1 variables: ", vars)
	_check(not rows.is_empty() and rows[0] == "0 - %s:%d - at function: kotlin_outer" % [PANEL_STORE, outer], "stop 1's top frame row is %s" % str(rows.slice(0, 1)))
	_check(vars.get("Locals/note") == "panel" and vars.get("Locals/times") == 4 and vars.has("Locals/hook"), "stop 1's locals are %s" % str(vars))
	_check(vars.get("Members/label") == "under-editor" and vars.get("Members/hits") == 0, "stop 1's members are %s" % str(vars))
	_shot_window(get_tree().root, "editor-debug-panel-stop1.png")
	# P5-130 — the panel's own "Step Over" button, clicked twice: since P5-111 a step lands on kotlin_outer's body
	# lines (:entry+1, then :entry+2), each a new stop the panel shows with the frame's executing line and live members.
	for expected in [[outer + 1, 0], [outer + 2, 4]]:
		var before_step: int = plugin.breaks
		var step := _panel_button(debugger, "Step Over")
		_check(step != null, "the Step Over button is missing at the stop")
		if step == null:
			break
		await _until(func(): return not step.disabled, 300)
		await _frames(3)
		await _gui_click(step)
		await _until(func(): return plugin.breaks > before_step, 600)
		await _until(func(): return not _panel_stack_rows(debugger).is_empty() and _panel_stack_rows(debugger)[0].get_text(0).contains(":%d " % expected[0]) and _panel_variables(debugger).has("Members/hits"), 600)
		var step_rows := _panel_stack_rows(debugger).map(func(i): return i.get_text(0))
		var step_vars := _panel_variables(debugger)
		print("DEBUG_PANEL after Step Over: ", step_rows.slice(0, 1), " hits=", step_vars.get("Members/hits"))
		_check(plugin.breaks == before_step + 1 and not step_rows.is_empty() and step_rows[0] == "0 - %s:%d - at function: kotlin_outer" % [PANEL_STORE, expected[0]]
			and step_vars.get("Members/hits") == expected[1], "Step Over stopped at %s with hits=%s, expected :%d and %d" % [str(step_rows.slice(0, 1)), str(step_vars.get("Members/hits")), expected[0], expected[1]])
	_shot_window(get_tree().root, "editor-debug-panel-step.png")
	var breaks_before_continue: int = plugin.breaks
	var go := _panel_continue(debugger)
	_check(go != null, "the Continue button is missing at the stop")
	if go == null:
		_debug_panel_done(plugin)
		return
	await _panel_click_continue(debugger, plugin)
	# Stop 2: kotlin_inner's entry, reached through the GDScript callable while kotlin_outer is on the stack.
	await _until(func(): return plugin.breaks > breaks_before_continue, 1200)
	_check(plugin.breaks > breaks_before_continue, "Continue did not run on to the second Kotlin breakpoint")
	if plugin.breaks <= breaks_before_continue:
		_debug_panel_done(plugin)
		return
	# The remote stack dump lists the breaking language's frames only (`RemoteDebugger::debug` walks
	# `get_break_language()`'s levels), so the GDScript lambda between the two Kotlin calls is not a row — as a
	# GDScript stop lists no Kotlin frames.
	await _until(func(): return _panel_stack_rows(debugger).size() == 2 and _panel_variables(debugger).has("Members/hits"), 600)
	rows = _panel_stack_rows(debugger).map(func(i): return i.get_text(0))
	vars = _panel_variables(debugger)
	print("DEBUG_PANEL stop 2 frames: ", rows)
	print("DEBUG_PANEL stop 2 variables: ", vars)
	# P5-111 — the caller frame shows the line it is executing (the call into the GDScript lambda), as a GDScript
	# caller frame does, not its declaration line.
	var outer_call := _panel_line("val inner = hook.callWith(times)")
	_check(rows == ["0 - %s:%d - at function: kotlin_inner" % [PANEL_STORE, inner], "1 - %s:%d - at function: kotlin_outer" % [PANEL_STORE, outer_call]],
		"stop 2's frame rows are %s" % str(rows))
	_check(vars.get("Locals/value") == 4 and vars.get("Members/hits") == 4, "stop 2's variables are %s" % str(vars))
	# A click on the kotlin_outer row asks the game for that frame's variables, as a person inspecting the caller would.
	var tree := _panel_stack_tree(debugger)
	var outer_item := _tree_find(tree, func(i): return i.get_text(0).ends_with("at function: kotlin_outer"))
	_check(outer_item != null, "stop 2 lists no kotlin_outer caller frame: %s" % str(rows))
	if outer_item != null:
		await _click_tree_item(tree, outer_item)
		await _until(func(): return _panel_variables(debugger).get("Locals/note") == "panel" and _panel_variables(debugger).has("Members/hits"), 600)
		vars = _panel_variables(debugger)
		print("DEBUG_PANEL stop 2 after clicking the caller frame: ", vars)
		_check(vars.get("Locals/note") == "panel" and vars.get("Locals/times") == 4 and not vars.has("Locals/value") and vars.get("Members/hits") == 4, "the caller frame's variables are %s" % str(vars))
		_shot_window(get_tree().root, "editor-debug-panel-caller.png")
	await _panel_click_continue(debugger, plugin)
	await _until(func(): return not plugin.session.is_active(), 1200)
	_check(not plugin.session.is_active(), "the played scene did not finish after Continue")
	_check(plugin.breaks == 4, "the scene stopped %d times, not four (two breakpoints, two Step Over stops)" % plugin.breaks)
	await _debug_panel_errors(debugger)
	_debug_panel_done(plugin)

# Matrix 5.7 — the Errors page: the played scene's Kotlin throw must be listed as a Kotlin error at the `.kt`
# declaration with a Kotlin stack, and a double-click on it must send the editor to that line (here: the external
# editor, which a Kotlin script asks for).
func _debug_panel_errors(debugger: Node) -> void:
	var fail_line := _panel_line("fun kotlin_fail(")
	var find_error := func() -> TreeItem:
		for tree in debugger.find_children("*", "Tree", true, false):
			if tree.get_columns() != 2 or tree.get_root() == null:
				continue
			for item in _tree_items(tree.get_root(), []):
				if item.get_text(1).contains("Kotlin script BreakStore.kotlin_fail failed: panel-fail:errors-page"):
					return item
		return null
	await _until(func(): return find_error.call() != null, 600)
	var error: TreeItem = find_error.call()
	_check(error != null, "the Errors page lists no Kotlin error for kotlin_fail")
	if error == null:
		return
	var rows := []
	var child := error.get_first_child()
	while child != null:
		rows.append([child.get_text(0), child.get_text(1)])
		child = child.get_next()
	print("DEBUG_PANEL error row: ", error.get_text(1), " children: ", rows)
	var source_rows := rows.filter(func(r): return r[0] == "<Kotlin Source>")
	_check(not source_rows.is_empty() and source_rows[0][1] == "break_store.kt:%d @ kotlin_fail()" % fail_line,
		"the error's source row is %s, expected <Kotlin Source> break_store.kt:%d @ kotlin_fail()" % [str(source_rows), fail_line])
	# Called from GDScript, the stack row is GDScript's: `RemoteDebugger::_err_handler` takes the first registered
	# language that has frames (core/debugger/remote_debugger.cpp:118-125), and GDScript registers first.
	_check(rows.any(func(r): return r[0] == "<Stack Trace>" and r[1].begins_with("break_panel_probe.gd:")),
		"the mixed-stack error's stack row is not the GDScript caller: %s" % str(rows))
	# Reached from the message queue there is no GDScript frame, so the stack is the Kotlin one.
	var find_deferred := func() -> TreeItem:
		for tree in debugger.find_children("*", "Tree", true, false):
			if tree.get_columns() != 2 or tree.get_root() == null:
				continue
			for item in _tree_items(tree.get_root(), []):
				if item.get_text(1).contains("Kotlin script BreakStore.kotlin_fail failed: panel-fail:deferred"):
					return item
		return null
	await _until(func(): return find_deferred.call() != null, 300)
	var deferred: TreeItem = find_deferred.call()
	var deferred_rows := []
	if deferred != null:
		var d := deferred.get_first_child()
		while d != null:
			deferred_rows.append([d.get_text(0), d.get_text(1)])
			d = d.get_next()
	print("DEBUG_PANEL deferred error children: ", deferred_rows)
	# P5-111 — the Kotlin stack row names the line that threw (the frame's executing line), the source row the method.
	var throw_line := _panel_line("error(\"panel-fail:")
	_check(deferred_rows.any(func(r): return r[0] == "<Stack Trace>" and r[1] == "break_store.kt:%d @ kotlin_fail()" % throw_line),
		"the Kotlin-only error carries no Kotlin stack frame: %s" % str(deferred_rows))
	# Bring the Errors page to the front by its tab, then double-click the error row.
	var tree := error.get_tree()
	for bar in debugger.find_children("*", "TabBar", true, false):
		for i in bar.tab_count:
			if bar.get_tab_title(i).begins_with("Errors"):
				var rect: Rect2 = bar.get_tab_rect(i)
				await _press_at(bar.get_viewport(), bar.get_global_rect().position + rect.get_center())
	await _until(func(): return tree.is_visible_in_tree(), 120)
	_check(tree.is_visible_in_tree(), "clicking the Errors tab did not show the error list")
	_shot_window(get_tree().root, "editor-debug-panel-errors.png")
	await _click_tree_item(tree, error, true)
	await _frames(20)
	print("DEBUG_PANEL_ERROR_ACTIVATED line=", fail_line)

# Clicks the panel's Continue button once it is enabled, and confirms the session left the break. Measured: about one
# run in three, a click landing in the same frame the panel re-enabled the button did nothing; a second click (what a
# person does) is allowed once and logged, so a real refusal still fails.
func _panel_click_continue(debugger: Node, plugin) -> void:
	for attempt in 2:
		await _until(func(): return _panel_continue(debugger) != null and not _panel_continue(debugger).disabled, 300)
		var go := _panel_continue(debugger)
		if go == null:
			return
		await _frames(3)
		var before: int = plugin.continues
		await _gui_click(go)
		# `continued` fires once per resume; the next stop may follow at once, so "not breaked" is not the signal.
		if await _until(func(): return plugin.continues > before or not plugin.session.is_active(), 120):
			return
		print("DEBUG_PANEL Continue click ", attempt + 1, " left the session at the break; clicking again")

func _debug_panel_done(plugin: EditorDebuggerPlugin) -> void:
	if get_editor_interface().is_playing_scene():
		get_editor_interface().stop_playing_scene()
	for text in plugin.output:
		print("DEBUG_PANEL_GAME ", text.strip_edges())
	remove_debugger_plugin(plugin)
	print("DEBUG_PANEL_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)


# P5-341 — matrix 5.1's other door: a Kotlin breakpoint placed by *clicking* the built-in script editor's gutter.
# `dev.py verify-editor-debug-panel` proves the call the gutter makes (`EditorDebuggerSession.set_breakpoint`); this
# phase makes the click itself. The chain it drives is language-agnostic — `TextEdit::_gui_input` hit-tests the gutter
# band under the mouse and emits `gutter_clicked`, `CodeEdit::_gutter_clicked` toggles that row's breakpoint metadata
# and emits `breakpoint_toggled`, `ScriptTextEditor::_breakpoint_toggled` answers with
# `EditorDebuggerNode::set_breakpoint(path, row + 1, enabled)`, which lists `Line %d` in the Debugger panel's
# Breakpoints tree and replays its whole map to the session a played scene connects to. Nothing there asks GDScript's
# leave, so what has to be earned is that a Kotlin row goes through it: the mark lands, the game stops at it, a mark on
# a Kotlin line that carries no hook stops nothing, and a second click takes the breakpoint out of the editor's marks,
# the panel's list and the game's table at once.
#
# The click point is derived from the engine's own geometry, not guessed: `get_pos_at_line_column(row, 0).x` is
# `total gutter width + line start margin - h scroll`, so the main gutter — the first CodeEdit adds, found here by its
# name because ScriptTextEditor appends its own connection gutter — spans x in [margin, margin + line height) while
# breakpoints are drawn. A press left of that band is dropped by the engine before it touches the caret, and a press
# right of it would be the line-number gutter, so the candidates stay inside one line height and can only reach this
# gutter or nothing. The answer is read back from `get_breakpointed_lines()` — the same metadata
# `ScriptTextEditor::_breakpoint_toggled` consults — so a miss is reported as a miss rather than papered over.
#
# Like the Debugger panel phase, this needs an editor that draws (`--editor --single-window`, no `--headless`):
# `get_pos_at_line_column` answers only for rows the text layout cache has drawn.

# The gutter index the engine draws breakpoint marks in, found by name for the reason above.
func _gutter_main_index(code: CodeEdit) -> int:
	for index in code.get_gutter_count():
		if code.get_gutter_name(index) == "main_gutter":
			return index
	return -1

# The rows the editor's own CodeEdit has marked, ascending. `get_breakpointed_lines` answers a PackedInt32Array, which
# has no list conversion here, so the rows are collected one by one.
func _gutter_marks(code: CodeEdit) -> Array:
	var out := []
	for row in code.get_breakpointed_lines():
		out.append(int(row))
	return out

# The rows one click changed: the symmetric difference of the mark lists before and after it.
func _gutter_changed(before: Array, after: Array) -> Array:
	var out := []
	for row in after:
		if not before.has(row):
			out.append(row)
	for row in before:
		if not after.has(row):
			out.append(row)
	return out

# The Debugger panel's Breakpoints list for the Kotlin file — `Line %d` per breakpoint under the file's own item,
# ascending by line, and no item at all once the last one was cleared, which is what `set_breakpoint(…, false)`
# leaves behind. This is the engine-side bookkeeping a gutter click has to reach.
func _gutter_panel_lines(debugger: Node) -> Array:
	if debugger == null:
		return []
	for tree in debugger.find_children("*", "Tree", true, false):
		if tree.get_root() == null:
			continue
		var file := _tree_find(tree, func(i): return i.get_text(0) == PANEL_STORE)
		if file == null:
			continue
		var lines := []
		var child := file.get_first_child()
		while child != null:
			lines.append(child.get_text(0))
			child = child.get_next()
		return lines
	return []

func _gutter_after(text: String, needle: String) -> String:
	var at := text.find(needle)
	if at < 0:
		return ""
	return text.substr(at + needle.length()).split("\n")[0].strip_edges()

# One real click in [row]'s breakpoint gutter: a motion and a left-button press and release pushed through the root,
# the way the window delivers them. Returns the point that made the editor's own mark list differ from the state
# before by exactly [row] — which covers marking an unmarked row and unmarking a marked one. The centre of the main
# gutter's band goes first, its two edges after; a point that changed some *other* row undoes itself and is reported,
# a point that changed nothing moves on.
func _gutter_click(code: CodeEdit, row: int) -> Dictionary:
	var before := _gutter_marks(code)
	var height: int = code.get_line_height()
	code.unfold_line(row)
	# `can_be_hidden` false: the row has to be drawn for the engine to have geometry for it.
	code.set_caret_line(row, true, false)
	var point := Vector2(-1, -1)
	for _wait in 60:
		await _frames(1)
		point = code.get_pos_at_line_column(row, 0)
		if height > 0 and point.x >= 0:
			break
	if height <= 0 or point.x < 0:
		print("EDITOR_BREAKPOINT_GUTTER_CLICK row=", row, " height=", height, " pos=", str(point),
			" visible=", code.get_first_visible_line(), "-", code.get_last_full_visible_line(), " detail=no-geometry")
		return {"detail": "no-geometry", "marks": _gutter_marks(code)}
	var margin := int(point.x - code.get_total_gutter_width() + code.get_h_scroll())
	var y := int(point.y - height / 2.0)
	var tries := 0
	for x in [margin + int(height / 2.0), margin + 2, margin + height - 3]:
		tries += 1
		await _press_at(code.get_viewport(), code.get_global_rect().position + Vector2(x, y))
		var marks := _gutter_marks(code)
		var changed := _gutter_changed(before, marks)
		if changed == [row]:
			print("EDITOR_BREAKPOINT_GUTTER_CLICK row=", row, " x=", x, " y=", y, " tries=", tries,
				" marks=", str(marks), " detail=ok")
			return {"detail": "ok", "marks": marks}
		if changed.is_empty():
			continue
		await _press_at(code.get_viewport(), code.get_global_rect().position + Vector2(x, y))
		print("EDITOR_BREAKPOINT_GUTTER_CLICK row=", row, " x=", x, " y=", y, " tries=", tries,
			" marks=", str(_gutter_marks(code)), " hit=", str(changed), " detail=other-row")
		return {"detail": "other-row", "marks": _gutter_marks(code)}
	print("EDITOR_BREAKPOINT_GUTTER_CLICK row=", row, " x=-1 y=", y, " tries=", tries, " margin=", margin,
		" height=", height, " marks=", str(_gutter_marks(code)), " detail=no-answer")
	return {"detail": "no-answer", "marks": _gutter_marks(code)}

# Plays the panel scene with whatever marks the editor holds, continues every stop it causes, and reports the run:
# whether the game answered that the breakpoints had arrived, how many new stops the editor counted, at which Kotlin
# function each stopped (the panel's own top "Stack Frames" row), and the scene's answer and failure count.
func _gutter_play(plugin, debugger, index: int, expect: Array) -> Dictionary:
	var out := {"connected": false, "finished": false, "stops": 0, "arrived": false, "answer": "", "failures": "-"}
	var base: int = plugin.breaks
	var output_base: int = plugin.output.size()
	# The previous session's object stays alive after its scene ends; dropping the reference is what makes the wait
	# below answer for *this* play rather than for the last one.
	plugin.session = null
	get_editor_interface().play_custom_scene(PANEL_SCENE)
	if not await _until(func(): return plugin.session != null and plugin.session.is_active(), 1800):
		print("EDITOR_BREAKPOINT_GUTTER_PLAY index=", index, " detail=no-session")
		_check(false, "play %d of %s never connected to the editor's debugger" % [index, PANEL_SCENE])
		return out
	out["connected"] = true
	for want in expect:
		var line: int = want[0]
		var function: String = want[1]
		var top := "0 - %s:%d - at function: %s" % [PANEL_STORE, line, function]
		if not await _until(func(): return plugin.breaks > base + out["stops"], 2400):
			print("EDITOR_BREAKPOINT_GUTTER_STOP play=", index, " stop=", int(out["stops"]) + 1, " line=", line,
				" function=", function, " breaks=", plugin.breaks - base, " detail=missing")
			_check(false, "play %d never stopped at the Kotlin breakpoint on %s:%d" % [index, PANEL_STORE, line])
			return out
		out["stops"] = int(out["stops"]) + 1
		await _until(func(): return not _panel_stack_rows(debugger).is_empty() and _panel_stack_rows(debugger)[0].get_text(0) == top, 900)
		var rows := _panel_stack_rows(debugger).map(func(i): return i.get_text(0))
		var detail := "ok"
		if rows.is_empty() or rows[0] != top:
			detail = "top=%s" % str(rows.slice(0, 1))
			_check(false, "play %d stop %d's top frame row is %s, not %s" % [index, out["stops"], str(rows.slice(0, 1)), top])
		print("EDITOR_BREAKPOINT_GUTTER_STOP play=", index, " stop=", out["stops"], " line=", line, " function=", function,
			" breaks=", plugin.breaks - base, " panel=", str(_gutter_panel_lines(debugger)), " detail=", detail)
		await _panel_click_continue(debugger, plugin)
	out["finished"] = await _until(func(): return not plugin.session.is_active(), 3600)
	var text := ""
	for i in range(output_base, plugin.output.size()):
		text += plugin.output[i] + "\n"
	out["arrived"] = not text.contains("the editor's breakpoints never arrived")
	out["answer"] = _gutter_after(text, "BREAK_PANEL_ANSWER ")
	out["failures"] = _gutter_after(text, "BREAK_PANEL_RESULT failures=")
	print("EDITOR_BREAKPOINT_GUTTER_PLAY index=", index, " stops=", out["stops"], " arrived=", int(out["arrived"]),
		" answer=", out["answer"], " failures=", out["failures"], " detail=", "finished" if out["finished"] else "did-not-finish")
	if not out["finished"]:
		_check(false, "play %d did not finish after its continues" % index)
	return out

func _gutter_done(plugin) -> void:
	if get_editor_interface().is_playing_scene():
		get_editor_interface().stop_playing_scene()
	for text in plugin.output:
		print("EDITOR_BREAKPOINT_GUTTER_GAME ", text.strip_edges())
	remove_debugger_plugin(plugin)
	print("EDITOR_BREAKPOINT_GUTTER_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)

func _kotlin_breakpoint_gutter() -> void:
	await _frames(30)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var outer := _panel_line("fun kotlin_outer(")
	var inner := _panel_line("fun kotlin_inner(")
	var comment := _panel_line("// P5-25 — the target of")
	_check(outer > 0 and inner > outer and comment == 1,
		"break_store.kt read as outer=%d inner=%d comment=%d" % [outer, inner, comment])
	var plugin := PanelPlugin.new()
	add_debugger_plugin(plugin)
	var script_editor := get_editor_interface().get_script_editor()
	get_editor_interface().edit_script(load(PANEL_STORE), outer, 1, false)
	await _frames(10)
	var tab := script_editor.get_current_editor()
	var code := tab.get_base_editor() as CodeEdit if tab != null else null
	if code == null:
		_check(false, "no built-in CodeEdit tab for %s" % PANEL_STORE)
		_gutter_done(plugin)
		return
	_check(script_editor.get_current_script() != null and script_editor.get_current_script().resource_path == PANEL_STORE,
		"the current script tab is not the Kotlin store")
	_check(code.is_drawing_breakpoints_gutter(), "the Kotlin tab draws no breakpoint gutter")
	_check(_gutter_main_index(code) >= 0, "no gutter of the Kotlin tab is named main_gutter")
	# The marks, the panel's list and the game's table all count the same lines, so the tab has to be showing this file.
	_check(code.get_line(outer - 1).contains("fun kotlin_outer(") and code.get_line(comment - 1).contains("// P5-25"),
		"the tab is not showing break_store.kt: row %d reads %s" % [outer - 1, code.get_line(outer - 1)])
	# The click sequence below attributes every mark to one of its own presses, so the tab has to start unmarked.
	var stale := _gutter_marks(code)
	print("EDITOR_BREAKPOINT_GUTTER stale=", str(stale))
	if not stale.is_empty():
		code.clear_breakpointed_lines()
	var debugger := _panel_debugger()
	if debugger == null:
		_check(false, "the Debugger panel was not found")
		_gutter_done(plugin)
		return
	debugger.debug_data.connect(func(msg, data):
		if msg == "output" and data.size() > 0:
			for text in data[0]:
				plugin.output.append(str(text)))
	print("EDITOR_BREAKPOINT_GUTTER setup display=", DisplayServer.get_name(), " gutter=", _gutter_main_index(code),
		" drawn=", code.is_drawing_breakpoints_gutter(), " height=", code.get_line_height(),
		" total=", code.get_total_gutter_width(), " rows=", code.get_line_count(),
		" outer=", outer, " inner=", inner, " comment=", comment)
	# 1 — click the declaration row of each of the two Kotlin methods the played scene calls.
	var set_outer := await _gutter_click(code, outer - 1)
	var set_inner := await _gutter_click(code, inner - 1)
	_check(set_outer["detail"] == "ok" and set_inner["detail"] == "ok", "the two gutter clicks did not both mark their row")
	_check(_gutter_marks(code) == [outer - 1, inner - 1], "the tab's marks after the clicks are %s, not %s" % [str(_gutter_marks(code)), str([outer - 1, inner - 1])])
	_check(_gutter_panel_lines(debugger) == ["Line %d" % outer, "Line %d" % inner],
		"the Debugger panel lists %s" % str(_gutter_panel_lines(debugger)))
	print("EDITOR_BREAKPOINT_GUTTER_SET marks=", str(_gutter_marks(code)), " panel=", str(_gutter_panel_lines(debugger)))
	var first := await _gutter_play(plugin, debugger, 1, [[outer, "kotlin_outer"], [inner, "kotlin_inner"]])
	_check(first["arrived"] and first["answer"].contains("outer:panel:4:true") and first["failures"] == "0",
		"the played scene did not accept the clicked breakpoints: %s" % str(first))
	# 2 — a mark on a Kotlin line that carries no hook: the file's own header comment. The editor marks it, as it marks
	# a GDScript comment; the parity claim is that the run does not stop there, so the stop count stays at two.
	var mark_comment := await _gutter_click(code, comment - 1)
	_check(mark_comment["detail"] == "ok" and _gutter_marks(code) == [comment - 1, outer - 1, inner - 1],
		"the comment row's click left the marks at %s" % str(_gutter_marks(code)))
	print("EDITOR_BREAKPOINT_GUTTER_COMMENT marks=", str(_gutter_marks(code)), " panel=", str(_gutter_panel_lines(debugger)))
	var second := await _gutter_play(plugin, debugger, 2, [[outer, "kotlin_outer"], [inner, "kotlin_inner"]])
	_check(second["stops"] == 2 and second["arrived"] and second["answer"].contains("outer:panel:4:true") and second["failures"] == "0",
		"the extra mark on the comment line changed the run: %s" % str(second))
	# 3 — a second click on a marked row removes it, and the removal has to leave the editor's marks, the panel's list
	# and the game's own table together: kotlin_inner answers no more, kotlin_outer still stops, and the scene's own
	# `EngineDebugger.is_breakpoint` check reports the missing one.
	var unmark_comment := await _gutter_click(code, comment - 1)
	_check(unmark_comment["detail"] == "ok" and _gutter_marks(code) == [outer - 1, inner - 1],
		"the comment row's second click left the marks at %s" % str(_gutter_marks(code)))
	var unmark_inner := await _gutter_click(code, inner - 1)
	_check(unmark_inner["detail"] == "ok" and _gutter_marks(code) == [outer - 1],
		"the click on kotlin_inner's row left the marks at %s" % str(_gutter_marks(code)))
	_check(_gutter_panel_lines(debugger) == ["Line %d" % outer], "the Debugger panel still lists %s" % str(_gutter_panel_lines(debugger)))
	print("EDITOR_BREAKPOINT_GUTTER_CLEAR marks=", str(_gutter_marks(code)), " panel=", str(_gutter_panel_lines(debugger)))
	var third := await _gutter_play(plugin, debugger, 3, [[outer, "kotlin_outer"]])
	_check(third["stops"] == 1 and not third["arrived"] and third["answer"].contains("outer:panel:4:true") and third["failures"] == "1",
		"the removed mark did not reach the game: %s" % str(third))
	var unmark_outer := await _gutter_click(code, outer - 1)
	_check(unmark_outer["detail"] == "ok" and _gutter_marks(code).is_empty() and _gutter_panel_lines(debugger).is_empty(),
		"the last row's click left marks=%s panel=%s" % [str(_gutter_marks(code)), str(_gutter_panel_lines(debugger))])
	print("EDITOR_BREAKPOINT_GUTTER_CLEARED marks=", str(_gutter_marks(code)), " panel=", str(_gutter_panel_lines(debugger)))
	_shot_window(get_tree().root, "editor-breakpoint-gutter.png")
	_gutter_done(plugin)


# P5-169 — a Kotlin EditorPlugin through the engine's normal addon path, in an isolated project copy (dev.py
# verify-editor-plugin adds res://addons/kotlin_probe_plugin/plugin.cfg there): enabled, its callbacks recorded, its
# toolbar button and Tool-menu item present, disabled (both removed, the instance freed), re-enabled as a new script
# instance, disabled again — with the script-instance, Callable-handout and owned-reference ledgers equal before/after.
func _plugin_ledger() -> Dictionary:
	var state := str(KotlinScript.new().probe_state())
	var out := {}
	for key in ["instances_alive", "instance_create", "instance_free", "conn_handout_live", "owned_live", "cb_held_live", "conn_live"]:
		var tail := state.get_slice(key + "=", 1)
		out[key] = int(tail.get_slice(" ", 0).get_slice("]", 0)) if tail != "" else -1
	return out

func _toolbar_button() -> Node:
	return get_editor_interface().get_base_control().find_child("KotlinPluginButton", true, false)

func _kotlin_plugin_phase() -> void:
	await _frames(20)
	var addon := "kotlin_probe_plugin"
	Engine.set_meta("kotlin_plugin_events", "")
	var before := _plugin_ledger()
	var rounds := []
	for round in 2:
		get_editor_interface().set_plugin_enabled(addon, true)
		await _frames(5)
		var enabled := get_editor_interface().is_plugin_enabled(addon)
		var button := _toolbar_button()
		var button_ok: bool = button != null and button is Button and button.text == "Kotlin"
		var during := _plugin_ledger()
		get_editor_interface().set_plugin_enabled(addon, false)
		await _frames(5)
		var disabled := not get_editor_interface().is_plugin_enabled(addon)
		var gone := _toolbar_button() == null
		rounds.append({"enabled": enabled, "button": button_ok, "alive_during": during["instances_alive"] - before["instances_alive"],
			"disabled": disabled, "button_gone": gone})
	var events := str(Engine.get_meta("kotlin_plugin_events"))
	# The negative: a Kotlin script that is not an EditorPlugin, named by an addon, is refused by the engine.
	get_editor_interface().set_plugin_enabled("kotlin_wrong_plugin", true)
	await _frames(5)
	var wrong_enabled := get_editor_interface().is_plugin_enabled("kotlin_wrong_plugin")
	print("EDITOR_PLUGIN_WRONG enabled=", wrong_enabled)
	_check(not wrong_enabled, "an addon naming a non-EditorPlugin Kotlin script was enabled")
	await _frames(5)
	var after := _plugin_ledger()
	print("EDITOR_PLUGIN_ROUNDS=", rounds)
	print("EDITOR_PLUGIN_EVENTS=", events)
	print("EDITOR_PLUGIN_LEDGER before=", before, " after=", after)
	for r in rounds:
		_check(r["enabled"] and r["button"] and r["alive_during"] == 1 and r["disabled"] and r["button_gone"], "a plugin round answered %s" % str(r))
	_check(events == "enter;enable;disable;exit;enter;enable;disable;exit", "the Kotlin plugin's callbacks ran as %s" % events)
	_check(after["instance_create"] - before["instance_create"] == 2 and after["instance_free"] - before["instance_free"] == 2,
		"two enables did not make and free two script instances: %s -> %s" % [str(before), str(after)])
	for key in ["instances_alive", "conn_handout_live", "owned_live", "cb_held_live"]:
		_check(after[key] == before[key], "%s moved %s -> %s across enable/disable" % [key, before[key], after[key]])
	await _kotlin_main_screen_phase()
	await _kotlin_inspector_phase()
	print("EDITOR_PLUGIN_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)


# P5-171 — a Kotlin main-screen plugin: enabled, its tab shown and hidden through `set_main_screen_editor` (the engine
# calls `_make_visible`), disabled, twice. Its control lives under the editor's main screen and is gone afterwards.
func _main_screen_label() -> Node:
	# In 4.8 the legacy main-screen container reparents the plugin's control into an EditorDock (deferred).
	return get_editor_interface().get_base_control().find_child("KotlinMainScreen", true, false)

func _kotlin_main_screen_phase() -> void:
	var addon := "kotlin_main_plugin"
	Engine.set_meta("kotlin_main_events", "")
	var before := _plugin_ledger()
	var rounds := []
	for round in 2:
		get_editor_interface().set_plugin_enabled(addon, true)
		await _frames(5)
		var label := _main_screen_label()
		var present: bool = label != null
		var in_dock: bool = label != null and label.get_parent() is EditorDock
		get_editor_interface().set_main_screen_editor("KotlinMain")
		await _frames(3)
		var shown: bool = label != null and label.is_visible_in_tree()
		get_editor_interface().set_main_screen_editor("2D")
		await _frames(3)
		var hidden_again: bool = label != null and not label.is_visible_in_tree()
		get_editor_interface().set_plugin_enabled(addon, false)
		await _frames(5)
		rounds.append({"present": present, "in_dock": in_dock, "shown": shown, "hidden_again": hidden_again,
			"gone": _main_screen_label() == null and not get_editor_interface().is_plugin_enabled(addon)})
	var events := str(Engine.get_meta("kotlin_main_events"))
	await _frames(5)
	var after := _plugin_ledger()
	print("EDITOR_MAIN_ROUNDS=", rounds)
	print("EDITOR_MAIN_EVENTS=", events)
	print("EDITOR_MAIN_LEDGER before=", before, " after=", after)
	for r in rounds:
		_check(r["present"] and r["in_dock"] and r["shown"] and r["hidden_again"] and r["gone"], "a main-screen round answered %s" % str(r))
	var round_events := []
	var current := []
	for e in events.split(";"):
		current.append(e)
		if e == "exit":
			round_events.append(current)
			current = []
	_check(round_events.size() == 2, "the main-screen plugin did not run two enter..exit rounds: %s" % events)
	for rr in round_events:
		var to_main: int = rr.find("screen:KotlinMain")
		_check(rr[0] == "enter" and rr[-1] == "exit" and rr.has("icon") and rr.has("enable") and rr.has("disable")
				and to_main > rr.find("enable") and rr.find("screen:2D", to_main) > to_main and rr.find("disable") > rr.find("screen:2D", to_main),
			"a main-screen round's callbacks ran as %s" % str(rr))
	_check(after["instance_create"] - before["instance_create"] == 2 and after["instance_free"] - before["instance_free"] == 2,
		"two main-screen enables did not make and free two script instances: %s -> %s" % [str(before), str(after)])
	for key in ["instances_alive", "conn_handout_live", "owned_live", "cb_held_live", "conn_live"]:
		_check(after[key] == before[key], "main screen: %s moved %s -> %s" % [key, before[key], after[key]])

# P5-172 — a Kotlin EditorInspectorPlugin registered by a Kotlin editor plugin: inspecting a Sprite2D runs its
# callbacks and shows its Label in the inspector; another object class is not handled; after the plugin is disabled the
# same inspection reaches nothing. Twice, with the inspector plugin (a reference counted object) freed each time.
func _inspector_label() -> Node:
	return get_editor_interface().get_inspector().find_child("KotlinInspectorLabel", true, false)

func _kotlin_inspector_phase() -> void:
	var addon := "kotlin_inspector_plugin"
	Engine.set_meta("kotlin_inspector_events", "")
	var sprite := Sprite2D.new()
	var other := Node3D.new()
	var before := _plugin_ledger()
	var rounds := []
	for round in 2:
		get_editor_interface().set_plugin_enabled(addon, true)
		await _frames(5)
		Engine.set_meta("kotlin_inspector_events", "")
		get_editor_interface().inspect_object(sprite)
		await _frames(5)
		var on_sprite := str(Engine.get_meta("kotlin_inspector_events"))
		var label_shown := _inspector_label() != null
		Engine.set_meta("kotlin_inspector_events", "")
		get_editor_interface().inspect_object(other)
		await _frames(5)
		var on_other := str(Engine.get_meta("kotlin_inspector_events"))
		var label_on_other := _inspector_label() != null
		get_editor_interface().set_plugin_enabled(addon, false)
		await _frames(5)
		Engine.set_meta("kotlin_inspector_events", "")
		get_editor_interface().inspect_object(sprite)
		await _frames(5)
		var after_disable := str(Engine.get_meta("kotlin_inspector_events"))
		# Leave the inspector on another object, so the next round's inspection of the sprite is a fresh edit.
		get_editor_interface().inspect_object(other)
		await _frames(3)
		rounds.append({"on_sprite": on_sprite, "label_shown": label_shown, "on_other": on_other, "label_on_other": label_on_other,
			"after_disable": after_disable, "label_after_disable": _inspector_label() != null})
	await _frames(5)
	var after := _plugin_ledger()
	print("EDITOR_INSPECTOR_ROUNDS=", rounds)
	print("EDITOR_INSPECTOR_LEDGER before=", before, " after=", after)
	for r in rounds:
		_check(r["on_sprite"].begins_with("can_handle:Sprite2D=true;begin") and r["on_sprite"].contains("property:position") and r["on_sprite"].ends_with("end")
				and r["label_shown"], "inspecting a Sprite2D ran %s (label %s)" % [r["on_sprite"], r["label_shown"]])
		_check(r["on_other"] == "can_handle:Node3D=false" and not r["label_on_other"], "inspecting a Node3D ran %s (label %s)" % [r["on_other"], r["label_on_other"]])
		_check(r["after_disable"] == "" and not r["label_after_disable"], "after the plugin was disabled the inspector still ran %s" % r["after_disable"])
	_check(after["instance_create"] - before["instance_create"] == 4 and after["instance_free"] - before["instance_free"] == 4,
		"two inspector enables did not make and free 2 x (host + inspector plugin) script instances: %s -> %s" % [str(before), str(after)])
	for key in ["instances_alive", "conn_handout_live", "owned_live", "cb_held_live", "conn_live"]:
		_check(after[key] == before[key], "inspector: %s moved %s -> %s" % [key, before[key], after[key]])
	sprite.free()
	other.free()


# P5-174 — the Kotlin EditorImportPlugin, registered by KotlinPipelineHost through the standard addon entry, in an
# isolated project copy (dev.py verify-editor-pipeline adds the addon and res://pipeline/sample.kimp): two rounds of
# enable → the editor imports the .kimp → change the source and reimport → change an import option and reimport →
# disable → a scan imports nothing. The imported resource is read back from the engine each time (and its file under
# .godot/imported), and the script-instance / owned-reference ledgers are equal before and after.
func _pipeline_log() -> String:
	var path := OS.get_environment("GODOT_KOTLIN_PIPELINE_LOG")
	return FileAccess.get_file_as_string(path) if FileAccess.file_exists(path) else ""

func _imported_name(path: String) -> String:
	var res = ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	return res.resource_name if res != null else "<none>"

func _set_import_option(path: String, key: String, value) -> void:
	var cfg := ConfigFile.new()
	cfg.load(path + ".import")
	cfg.set_value("params", key, value)
	cfg.save(path + ".import")

func _kotlin_pipeline_phase() -> void:
	await _frames(20)
	var addon := "kotlin_pipeline_plugin"
	var source := "res://pipeline/sample.kimp"
	var fs := get_editor_interface().get_resource_filesystem()
	if not await _until_ms(func(): return not fs.is_scanning() and fs.get_filesystem_path("res://pipeline") != null, 15000):
		_check(false, "initial pipeline source directory was not scanned")
		get_tree().quit(failures)
		return
	var before := _plugin_ledger()
	var rounds := []
	for round in 2:
		var text := "round%d" % round
		# The scan compares modification times in whole seconds (FileAccess::get_modified_time, editor_file_system.cpp
		# :1584-1596): a rewrite in the same second as the last import is not seen as a change, and round 1's first
		# import then never happens (seen once in five runs). Wait for the clock to pass the recorded time first.
		var stamp := FileAccess.get_modified_time(source)
		var next_second := func(): return int(Time.get_unix_time_from_system()) > stamp
		await _until_ms(next_second, 3000)
		var f := FileAccess.open(source, FileAccess.WRITE)
		f.store_string(text)
		f.close()
		var log_before := _pipeline_log().length()
		get_editor_interface().set_plugin_enabled(addon, true)
		var imported := func(): return not fs.is_scanning() and ResourceLoader.exists(source) and _imported_name(source) == text
		await _until_ms(func(): return not fs.is_scanning(), 15000)
		if not imported.call():
			fs.scan()
		if not await _until_ms(imported, 60000):
			_check(false, "the resource importer did not produce round %d" % round)
			get_editor_interface().set_plugin_enabled(addon, false)
			get_tree().quit(failures)
			return
		var first := _imported_name(source)
		var imported_files := Array(DirAccess.get_files_at("res://.godot/imported")).filter(func(n): return n.begins_with("sample.kimp-") and n.ends_with(".res"))
		f = FileAccess.open(source, FileAccess.WRITE)
		f.store_string(text + "-changed")
		f.close()
		fs.reimport_files(PackedStringArray([source]))
		await _frames(5)
		var changed := _imported_name(source)
		_set_import_option(source, "suffix", "!")
		fs.reimport_files(PackedStringArray([source]))
		await _frames(5)
		var with_option := _imported_name(source)
		_set_import_option(source, "suffix", "")
		get_editor_interface().set_plugin_enabled(addon, false)
		await _frames(5)
		var log_disabled := _pipeline_log().length()
		fs.scan()
		for i in 120:
			await get_tree().process_frame
			if not fs.is_scanning():
				break
		await _frames(5)
		var log_after_scan := _pipeline_log().length()
		rounds.append({"first": first, "imported_file": imported_files.size() == 1, "changed": changed, "with_option": with_option,
			"quiet_after_disable": log_after_scan == log_disabled, "logged": log_disabled > log_before,
			"still_loadable": _imported_name(source) == text + "-changed!"})
	await _frames(5)
	var after := _plugin_ledger()
	print("EDITOR_PIPELINE_ROUNDS=", rounds)
	print("EDITOR_PIPELINE_LOG=", _pipeline_log().replace("\n", "|"))
	print("EDITOR_PIPELINE_LEDGER before=", before, " after=", after)
	for i in rounds.size():
		var r: Dictionary = rounds[i]
		var text := "round%d" % i
		_check(r["first"] == text and r["imported_file"] and r["changed"] == text + "-changed" and r["with_option"] == text + "-changed!"
				and r["quiet_after_disable"] and r["logged"] and r["still_loadable"], "a pipeline round answered %s" % str(r))
	var log := _pipeline_log()
	_check(log.count("host:enter") == 2 and log.count("host:exit") == 2, "the host plugin did not enter and exit twice: %s" % log)
	for key in ["instances_alive", "conn_handout_live", "owned_live", "cb_held_live", "conn_live"]:
		_check(after[key] == before[key], "pipeline: %s moved %s -> %s" % [key, before[key], after[key]])
	print("EDITOR_PIPELINE_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)


# P5-177 — the Kotlin EditorNode3DGizmoPlugin, registered by KotlinGizmoHost through the standard addon entry, in an
# isolated copy (dev.py verify-editor-gizmo adds the addon and res://gizmo/gizmo_scene.tscn, opened here). Two rounds:
# enable → add a KotlinGizmoTarget and a PlainNode to the edited scene → a transform change makes the engine request
# gizmos (`_has_gizmo` yes / no) and redraw → another change redraws with the new length → select it → disable → a
# further change runs no Kotlin callback and the node carries no Kotlin gizmo any more. Ledgers equal before/after.
func _kotlin_gizmos(node: Node3D) -> Array:
	var script = load("res://scripts/kotlin_gizmo_plugin.kt")
	return node.get_gizmos().filter(func(g): return g is EditorNode3DGizmo and g.get_plugin() != null and g.get_plugin().get_script() == script)

func _kotlin_gizmo_phase() -> void:
	await _frames(20)
	var ei := get_editor_interface()
	ei.open_scene_from_path("res://gizmo/gizmo_scene.tscn")
	var ready := await _until_ms(func():
		var edited := ei.get_edited_scene_root()
		return edited != null and edited.scene_file_path == "res://gizmo/gizmo_scene.tscn" and edited.is_inside_tree()
	, 8000)
	var root := ei.get_edited_scene_root()
	_check(ready, "the gizmo scene did not attach: %s" % str(root))
	if not ready:
		get_tree().quit(1)
		return
	ei.set_main_screen_editor("3D")
	await _frames(5)
	var before := _plugin_ledger()
	var rounds := []
	for round in 2:
		var mark := _pipeline_log().length()
		ei.set_plugin_enabled("kotlin_gizmo_plugin", true)
		await _frames(5)
		var target := Node3D.new()
		target.name = "KotlinGizmoTarget%d" % round
		root.add_child(target)
		target.owner = root
		var plain := Node3D.new()
		plain.name = "PlainNode%d" % round
		root.add_child(plain)
		plain.owner = root
		target.scale = Vector3(1.5, 1.5, 1.5)
		plain.scale = Vector3(1.5, 1.5, 1.5)
		await _frames(5)
		var gizmos_on := _kotlin_gizmos(target).size()
		var gizmo_node: Node = _kotlin_gizmos(target)[0].get_node_3d() if gizmos_on == 1 else null
		var plain_gizmos := _kotlin_gizmos(plain).size()
		target.scale = Vector3(2.5, 2.5, 2.5)
		await _frames(5)
		ei.get_selection().clear()
		ei.get_selection().add_node(target)
		ei.edit_node(target)
		await _frames(5)
		var while_on := _pipeline_log().substr(mark)
		ei.set_plugin_enabled("kotlin_gizmo_plugin", false)
		await _frames(5)
		var mark_off := _pipeline_log().length()
		var gizmos_off := _kotlin_gizmos(target).size()
		target.scale = Vector3(3.5, 3.5, 3.5)
		target.update_gizmos()
		await _frames(5)
		var after_off := _pipeline_log().substr(mark_off)
		ei.get_selection().clear()
		target.free()
		plain.free()
		await _frames(3)
		var name := "KotlinGizmoTarget%d" % round
		rounds.append({"gizmos_on": gizmos_on, "gizmo_node_is_target": gizmo_node == target, "plain_gizmos": plain_gizmos,
			"asked_target": while_on.contains("gizmo:has:%s=true" % name), "asked_plain": while_on.contains("gizmo:has:PlainNode%d=false" % round),
			"redraw_15": while_on.contains("gizmo:redraw:%s length=1.5 segments=2 material=true" % name),
			"redraw_25": while_on.contains("gizmo:redraw:%s length=2.5 segments=2 material=true" % name),
			"redraw_selected": while_on.contains("length=2.5 segments=2 material=true selected=true"),
			"plain_redraws": while_on.count("gizmo:redraw:PlainNode"), "named": while_on.contains("gizmo:name"),
			"gizmos_off": gizmos_off, "callbacks_after_off": after_off.strip_edges()})
	await _frames(5)
	var after := _plugin_ledger()
	print("EDITOR_GIZMO_ROUNDS=", rounds)
	print("EDITOR_GIZMO_LOG=", _pipeline_log().replace("\n", "|"))
	print("EDITOR_GIZMO_LEDGER before=", before, " after=", after)
	for r in rounds:
		_check(r["gizmos_on"] == 1 and r["gizmo_node_is_target"] and r["plain_gizmos"] == 0 and r["asked_target"] and r["asked_plain"]
				and r["redraw_15"] and r["redraw_25"] and r["redraw_selected"] and r["plain_redraws"] == 0 and r["named"]
				and r["gizmos_off"] == 0 and r["callbacks_after_off"] == "", "a gizmo round answered %s" % str(r))
	var log := _pipeline_log()
	_check(log.count("gizmo-host:enter") == 2 and log.count("gizmo-host:exit") == 2, "the gizmo host did not enter and exit twice: %s" % log)
	for key in ["instances_alive", "conn_handout_live", "owned_live", "cb_held_live", "conn_live"]:
		_check(after[key] == before[key], "gizmo: %s moved %s -> %s" % [key, before[key], after[key]])
	_check(after["instance_create"] - before["instance_create"] == 4 and after["instance_free"] - before["instance_free"] == 4,
		"gizmo: expected 4 script instances made and freed, ledger %s -> %s" % [before, after])
	print("EDITOR_GIZMO_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)


# P5-178 — the Kotlin EditorDebuggerPlugin, registered by KotlinDebuggerHost through the standard addon entry, in an
# isolated copy (dev.py verify-editor-debugger adds the addon, res://debugger/game.tscn and `--headless` as the copy's
# run argument). Three plays of the game from this editor — Kotlin plugin on, off, on again. The game sends
# `other:noise`, `kotlin:ping` [41, "from-game"] and then `obs:ready`; a GDScript observer plugin (prefix `obs`) sees the
# last one and the session's started/stopped signals, so it tells when the `kotlin:` message has been dispatched
# whether or not Kotlin is listening. With the plugin on, Kotlin answers `kotlin:pong` and the game confirms with
# `kotlin:got_pong`; the editor then ends the session (`stop_playing_scene`).
class DebuggerObserver extends EditorDebuggerPlugin:
	var ready := 0
	var started := 0
	var stopped := 0
	func _setup_session(session_id: int) -> void:
		var session := get_session(session_id)
		session.started.connect(func(): started += 1)
		session.stopped.connect(func(): stopped += 1)
	func _has_capture(prefix: String) -> bool:
		return prefix == "obs"
	func _capture(message: String, data: Array, session_id: int) -> bool:
		if message == "obs:ready":
			ready += 1
		return true

func _until_ms(ready: Callable, ms: int) -> bool:
	var end := Time.get_ticks_msec() + ms
	while Time.get_ticks_msec() < end:
		if ready.call():
			return true
		await get_tree().process_frame
	return ready.call()

func _kotlin_debugger_phase() -> void:
	await _frames(20)
	var ei := get_editor_interface()
	var observer := DebuggerObserver.new()
	add_debugger_plugin(observer)
	await _frames(5)
	var before := _plugin_ledger()
	var runs := []
	for step in ["on0", "off", "on1"]:
		var on: bool = step != "off"
		var mark := _pipeline_log().length()
		if on:
			ei.set_plugin_enabled("kotlin_debugger_plugin", true)
			await _frames(5)
		var mark_play := _pipeline_log().length()
		var ready_before := observer.ready
		var started_before := observer.started
		var stopped_before := observer.stopped
		ei.play_custom_scene("res://debugger/game.tscn")
		var game_ready := await _until_ms(func(): return observer.ready > ready_before, 60000)
		var confirmed := false
		if on:
			confirmed = await _until_ms(func(): return _pipeline_log().substr(mark_play).contains("dbg:capture:kotlin:got_pong"), 30000)
		else:
			await _frames(30)
		var active_at_stop := ei.is_playing_scene()
		ei.stop_playing_scene()
		var ended := await _until_ms(func(): return not ei.is_playing_scene() and observer.stopped > stopped_before, 30000)
		await _frames(10)
		var during := _pipeline_log().substr(mark_play)
		var mark_end := _pipeline_log().length()
		if on:
			ei.set_plugin_enabled("kotlin_debugger_plugin", false)
			await _frames(10)
		var teardown := _pipeline_log().substr(mark_end).strip_edges()
		runs.append({"step": step, "game_ready": game_ready, "active_at_stop": active_at_stop, "ended": ended,
			"observer_started": observer.started - started_before, "observer_stopped": observer.stopped - stopped_before,
			"confirmed": confirmed, "kotlin": during.strip_edges().split("\n") if during.strip_edges() != "" else [],
			"setup": _pipeline_log().substr(mark, mark_play - mark).strip_edges(), "teardown": teardown})
	await _frames(10)
	remove_debugger_plugin(observer)
	var after := _plugin_ledger()
	print("EDITOR_DEBUGGER_RUNS=", runs)
	print("EDITOR_DEBUGGER_LOG=", _pipeline_log().replace("\n", "|"))
	print("EDITOR_DEBUGGER_LEDGER before=", before, " after=", after)
	for r in runs:
		_check(r["game_ready"] and r["active_at_stop"] and r["ended"] and r["observer_started"] == 1 and r["observer_stopped"] == 1,
			"debugger run %s: the session did not start, carry the game's messages and end: %s" % [r["step"], str(r)])
		var k: Array = r["kotlin"]
		if r["step"] == "off":
			_check(k.is_empty() and r["setup"] == "" and r["teardown"] == "", "debugger run off: Kotlin callbacks with the plugin disabled: %s" % str(r))
		else:
			_check(r["confirmed"] and r["setup"] == "dbg:setup:0\ndbg-host:enter" and r["teardown"] == "dbg-host:exit", "debugger run %s: setup %s" % [r["step"], str(r)])
			_check(k.has("dbg:started:0") and k.has("dbg:has_capture:other=false") and k.has("dbg:has_capture:kotlin=true")
					and k.has("dbg:capture:kotlin:ping data=[41, from-game] session=0") and k.has("dbg:capture:kotlin:got_pong data=[42] session=0")
					and k.has("dbg:stopped:0") and k.has("dbg:has_capture:obs=false") and k.count("dbg:started:0") == 1 and k.count("dbg:stopped:0") == 1,
				"debugger run %s: Kotlin saw %s" % [r["step"], str(k)])
			_check(k.find("dbg:started:0") < k.find("dbg:capture:kotlin:ping data=[41, from-game] session=0")
					and k.find("dbg:capture:kotlin:got_pong data=[42] session=0") < k.find("dbg:stopped:0") and k.back() == "dbg:stopped:0",
				"debugger run %s: out of order %s" % [r["step"], str(k)])
	for key in ["instances_alive", "conn_handout_live", "owned_live", "cb_held_live", "conn_live"]:
		_check(after[key] == before[key], "debugger: %s moved %s -> %s" % [key, before[key], after[key]])
	_check(after["instance_create"] - before["instance_create"] == 4 and after["instance_free"] - before["instance_free"] == 4,
		"debugger: expected 4 script instances made and freed, ledger %s -> %s" % [before, after])
	print("EDITOR_DEBUGGER_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)


# P5-181 — the Kotlin EditorTranslationParserPlugin, registered by KotlinTranslationHost through the standard addon
# entry, in an isolated copy (dev.py verify-editor-translation adds the addon, res://i18n/strings.ktr, a GDScript
# source and both as `internationalization/locale/translations_pot_files`). Three generations — Kotlin parser on, off,
# on again — each through the Localization tab's own Generate button and its save dialog's OK button, to a new .pot.
# `_customize_strings` is the binding's boundary here: the engine hands it an Array of PackedStringArray, and the Kotlin
# argument reader refuses nested containers (GodotContainers.walkIndexed: all-or-nothing, no nested arrays), so the
# call ends at the argument with `container_fail` +1 and the template is left as parsed. The last step adds this
# GDScript twin next to the Kotlin parser: the engine calls the twin's `_customize_strings` and its entry lands.
class TwinTranslationParser extends EditorTranslationParserPlugin:
	var customized := 0
	func _get_recognized_extensions() -> PackedStringArray:
		return PackedStringArray(["twin"])
	func _parse_file(path: String) -> Array[PackedStringArray]:
		return []
	func _customize_strings(strings: Array[PackedStringArray]) -> Array[PackedStringArray]:
		customized += 1
		var out := strings.duplicate()
		# P5-186 — written into the argument in place, then a separate array returned: does the engine read the argument?
		strings.append(PackedStringArray(["twin-inplace-dropped", "", "", "written in place, not returned"]))
		out.append(PackedStringArray(["from-gdscript-customize", "", "", "added by the GDScript twin"]))
		return out

# P5-186 — the second twin edits the argument in place and returns that same array; it also changes one element it read
# out (`var first: PackedStringArray = strings[0]`) without writing it back, to see whether the elements are shared.
class TwinSameArrayParser extends EditorTranslationParserPlugin:
	var customized := 0
	var given_typed := ""
	func _get_recognized_extensions() -> PackedStringArray:
		return PackedStringArray(["twin2"])
	func _parse_file(path: String) -> Array[PackedStringArray]:
		return []
	func _customize_strings(strings: Array[PackedStringArray]) -> Array[PackedStringArray]:
		customized += 1
		given_typed = "typed=%s builtin=%d size=%d" % [strings.is_typed(), strings.get_typed_builtin(), strings.size()]
		var first: PackedStringArray = strings[0]
		first.set(0, "mutated-element")
		strings.append(PackedStringArray(["twin-inplace-kept", "", "", "written in place and returned"]))
		return strings

func _probe_count(key: String) -> int:
	var tail := str(KotlinScript.new().probe_state()).get_slice(key + "=", 1)
	return int(tail.get_slice(" ", 0).get_slice("]", 0)) if tail != "" else -1

# A refused argument is a GDScript runtime error in the *calling* function, which ends it; one call per helper keeps the
# refusal inside the helper (it answers null) — the way array_probe's `_call1` does.
func _customize_direct(parser: Object, argument) -> Variant:
	return parser.call("_customize_strings", argument)

func _localization_parts() -> Dictionary:
	var found := {}
	for editor in get_tree().root.find_children("*", "LocalizationEditor", true, false):
		for b in editor.find_children("*", "Button", true, false):
			if b.text == "Generate":
				found["button"] = b
		for d in editor.find_children("*", "EditorFileDialog", true, false):
			if d.file_mode == EditorFileDialog.FILE_MODE_SAVE_FILE and "*.pot" in Array(d.filters).map(func(f): return f.split(";")[0].strip_edges()):
				found["dialog"] = d
	return found

func _kotlin_translation_phase() -> void:
	await _frames(20)
	var ei := get_editor_interface()
	var parts := _localization_parts()
	_check(parts.has("button") and parts.has("dialog"), "the Localization tab's Generate button / save dialog were not found: %s" % str(parts))
	if not (parts.has("button") and parts.has("dialog")):
		get_tree().quit(1)
		return
	var before := _plugin_ledger()
	var runs := []
	var twin := TwinTranslationParser.new()
	var twin_same := TwinSameArrayParser.new()
	var sources: PackedStringArray = ProjectSettings.get_setting("internationalization/locale/translations_pot_files")
	# P5-187 — "empty": the .ktr source alone and empty, so `_customize_strings` receives an empty typed array;
	# "drop": a source asking the Kotlin parser to return an empty array, so the engine has nothing to write.
	for step in ["on0", "off", "on1", "twin", "empty", "drop"]:
		var on: bool = step != "off"
		var f := FileAccess.open("res://i18n/strings.ktr", FileAccess.WRITE)
		if step == "empty":
			f.store_string("")
		elif step == "drop":
			f.store_string("drop-all|||\n")
		else:
			f.store_string("hello-kotlin|menu|hello-kotlins|greeting from %s\nbye-kotlin|||plain entry\n" % step)
		f.close()
		var only_ktr: bool = step == "empty" or step == "drop"
		ProjectSettings.set_setting("internationalization/locale/translations_pot_files", PackedStringArray(["res://i18n/strings.ktr"]) if only_ktr else sources)
		var mark := _pipeline_log().length()
		if on:
			ei.set_plugin_enabled("kotlin_translation_plugin", true)
			await _frames(5)
		if step == "twin":
			add_translation_parser_plugin(twin)
			add_translation_parser_plugin(twin_same)
		var mark_gen := _pipeline_log().length()
		var refused_before := _probe_count("container_fail")
		var out := "res://i18n/template_%s.pot" % step
		parts["button"].pressed.emit()
		await _frames(3)
		var dialog: EditorFileDialog = parts["dialog"]
		var shown := dialog.visible
		dialog.current_path = out
		dialog.get_ok_button().pressed.emit()
		await _until(func(): return FileAccess.file_exists(out), 60 if step == "drop" else 120)
		await _frames(3)
		if dialog.visible:
			dialog.hide()
		var during := _pipeline_log().substr(mark_gen).strip_edges()
		var refused := _probe_count("container_fail") - refused_before
		var mark_end := _pipeline_log().length()
		if step == "twin":
			remove_translation_parser_plugin(twin)
			remove_translation_parser_plugin(twin_same)
		if on:
			ei.set_plugin_enabled("kotlin_translation_plugin", false)
			await _frames(5)
		var pot := FileAccess.get_file_as_string(out)
		runs.append({"step": step, "dialog_shown": shown, "written": FileAccess.file_exists(out),
			"setup": _pipeline_log().substr(mark, mark_gen - mark).strip_edges(), "kotlin": during.split("\n") if during != "" else [],
			"teardown": _pipeline_log().substr(mark_end).strip_edges(),
			"customize_refused": refused, "twin_customized": twin.customized, "twin_same_customized": twin_same.customized,
			"semantics": {"given": twin_same.given_typed, "inplace_dropped_in_pot": pot.contains("twin-inplace-dropped"),
				"inplace_returned_in_pot": pot.contains("msgid \"twin-inplace-kept\""), "element_write_in_pot": pot.contains("msgctxt \"menu\"\nmsgid \"mutated-element\"")},
			"twin_entry": pot.contains("#. TRANSLATORS: added by the GDScript twin\nmsgid \"from-gdscript-customize\""),
			"ctx_plural": pot.contains("#. TRANSLATORS: greeting from %s\n#: i18n/strings.ktr\nmsgctxt \"menu\"\nmsgid \"hello-kotlin\"\nmsgid_plural \"hello-kotlins\"" % step),
			"plain": pot.contains("#. TRANSLATORS: plain entry\n#: i18n/strings.ktr\nmsgid \"BYE-KOTLIN\""),
			"unedited": pot.contains("msgid \"bye-kotlin\""),
			"customized": pot.contains("#. TRANSLATORS: added by _customize_strings\nmsgid \"from-customize\""),
			"msgids": pot.count("\nmsgid \"") - 1,
			"gdscript": pot.contains("msgid \"from-gdscript\""), "kotlin_entries": pot.count("kotlin\"") + pot.count("from-customize")})
	ProjectSettings.set_setting("internationalization/locale/translations_pot_files", sources)
	# P5-187 — the argument rule, called directly on a parser of the probe's own (a Kotlin script on a fresh
	# EditorTranslationParserPlugin): only a typed Array[PackedStringArray] is read; an untyped array of them, a typed
	# array of another Packed type, an array of arrays and a String are each refused whole (`err_invalid_argument`),
	# the first three at the type check (`container_fail`). The good call answers a new typed array.
	var direct := EditorTranslationParserPlugin.new()
	direct.set_script(load("res://scripts/kotlin_translation_parser.kt"))
	var invalid_before := _probe_count("err_invalid_argument")
	var fail_before := _probe_count("container_fail")
	var bad_ints: Array[PackedInt32Array] = [PackedInt32Array([1])]
	var refusals := [_customize_direct(direct, [PackedStringArray(["untyped"])]), _customize_direct(direct, bad_ints),
		_customize_direct(direct, [["nested"]]), _customize_direct(direct, "text")]
	var good_in: Array[PackedStringArray] = [PackedStringArray(["solo", "", "", ""]), PackedStringArray(["bye-kotlin", "", "", "c"])]
	var good = direct.call("_customize_strings", good_in)
	var direct_result := {"refusals": refusals, "invalid": _probe_count("err_invalid_argument") - invalid_before,
		"container_fail": _probe_count("container_fail") - fail_before, "good_typed": good is Array and good.is_typed() and good.get_typed_builtin() == TYPE_PACKED_STRING_ARRAY,
		"good": good, "input_untouched": good_in.size() == 2 and good_in[1][0] == "bye-kotlin"}
	direct = null
	print("EDITOR_TRANSLATION_DIRECT ", direct_result)
	_check(refusals == [null, null, null, null] and direct_result["invalid"] == 4 and direct_result["container_fail"] == 3 and direct_result["good_typed"]
			and str(good) == str([PackedStringArray(["solo", "", "", ""]), PackedStringArray(["BYE-KOTLIN", "", "", "c"]), PackedStringArray(["from-customize", "", "", "added by _customize_strings"])])
			and direct_result["input_untouched"], "direct _customize_strings calls: %s" % str(direct_result))
	await _frames(5)
	var after := _plugin_ledger()
	print("EDITOR_TRANSLATION_RUNS=", runs)
	print("EDITOR_TRANSLATION_LOG=", _pipeline_log().replace("\n", "|"))
	print("EDITOR_TRANSLATION_LEDGER before=", before, " after=", after)
	for r in runs:
		if r["step"] == "empty":
			_check(r["written"] and r["kotlin"].has("tr:parse:res://i18n/strings.ktr entries=0") and r["kotlin"].has("tr:customize given=0")
					and r["customized"] and r["msgids"] == 1 and r["customize_refused"] == 0, "translation run empty: %s" % str(r))
			continue
		if r["step"] == "drop":
			_check(not r["written"] and r["kotlin"].has("tr:customize given=1") and r["kotlin"].has("tr:customize dropped all")
					and r["customize_refused"] == 0, "translation run drop: an empty return should leave nothing to write: %s" % str(r))
			continue
		_check(r["dialog_shown"] and r["written"] and r["gdscript"], "translation run %s: no template written through the dialog: %s" % [r["step"], str(r)])
		if r["step"] == "off":
			_check(r["kotlin"].is_empty() and r["setup"] == "" and r["teardown"] == "" and r["kotlin_entries"] == 0 and r["customize_refused"] == 0,
				"translation run off: Kotlin entries or callbacks with the parser disabled: %s" % str(r))
		else:
			var k: Array = r["kotlin"]
			_check(r["setup"].ends_with("tr-host:enter") and r["teardown"] == "tr-host:exit" and (r["ctx_plural"] or r["step"] == "twin") and r["plain"]
					and k.has("tr:extensions") and k.has("tr:parse:res://i18n/strings.ktr entries=2") and k.has("tr:customize given=3")
					and k.find("tr:parse:res://i18n/strings.ktr entries=2") < k.find("tr:customize given=3")
					and r["customized"] and not r["unedited"] and r["customize_refused"] == 0 and r["twin_entry"] == (r["step"] == "twin")
					and r["twin_customized"] == (1 if r["step"] == "twin" else 0) and r["twin_same_customized"] == r["twin_customized"],
				"translation run %s: %s" % [r["step"], str(r)])
	# P5-186 — the engine's `_customize_strings` contract, read off the GDScript twins in the "twin" generation: the
	# argument is a typed Array[PackedStringArray]; only the returned array is used (an in-place write to the argument
	# that is not returned is lost); an element read out of it is shared with the argument (Packed arrays inside a
	# Variant are reference counted), so writing it reaches the template when that array is returned.
	var sem: Dictionary = runs[3]["semantics"]
	print("EDITOR_TRANSLATION_SEMANTICS ", sem)
	_check(sem["given"].begins_with("typed=true builtin=%d" % TYPE_PACKED_STRING_ARRAY) and not sem["inplace_dropped_in_pot"]
			and sem["inplace_returned_in_pot"] and sem["element_write_in_pot"], "customize semantics: %s" % str(sem))
	for key in ["instances_alive", "conn_handout_live", "owned_live", "cb_held_live", "conn_live"]:
		_check(after[key] == before[key], "translation: %s moved %s -> %s" % [key, before[key], after[key]])
	_check(after["instance_create"] - before["instance_create"] == 11 and after["instance_free"] - before["instance_free"] == 11,
		"translation: expected 11 script instances made and freed, ledger %s -> %s" % [before, after])
	print("EDITOR_TRANSLATION_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)


# P5-183 — the Kotlin import plugin's presets through the editor's Import dock, in an isolated copy (dev.py
# verify-editor-import-presets adds the pipeline addon and res://pipeline/a.kimp "alpha", b.kimp "beta"). The
# FileSystem dock's public `navigate_to_path` selects one file and points the Import dock at it (`select_file` does not
# update that dock: filesystem_dock.cpp:895-915); its Preset menu item and its Reimport button are
# activated as a click would (the popup's `index_pressed`, the button's `pressed`), which makes the engine ask Kotlin for
# that preset's options, write them to the file's `.import` and reimport it.
func _import_params(path: String) -> String:
	var cfg := ConfigFile.new()
	cfg.load(path + ".import")
	return "suffix=%s upper=%s" % [cfg.get_value("params", "suffix", "?"), cfg.get_value("params", "upper", "?")]

func _apply_preset(dock: Node, path: String, index: int) -> Dictionary:
	get_editor_interface().get_file_system_dock().navigate_to_path(path)
	await _frames(10)
	var label := ""
	for l in dock.find_children("*", "Label", true, false):
		if l.text == path.get_file():
			label = l.text
	var preset: MenuButton = null
	var reimport: Button = null
	for b in dock.find_children("*", "Button", true, false):
		if b is MenuButton and b.text == "Preset":
			preset = b
		elif b.text == "Reimport":
			reimport = b
	if preset == null or reimport == null:
		return {"found": false}
	var popup := preset.get_popup()
	var items := []
	for i in popup.item_count:
		items.append(popup.get_item_text(i))
	# Only an item the menu shows can be pressed: activating a missing index reaches `_preset_selected` with no importer.
	if index >= popup.item_count or items[index] != ["Plain", "Shout"][index]:
		return {"found": false, "dock_on": label, "items": items}
	var mark := _pipeline_log().length()
	popup.index_pressed.emit(index)
	await _frames(2)
	var enabled := not reimport.disabled
	reimport.pressed.emit()
	await _frames(15)
	return {"found": true, "dock_on": label, "items": items, "reimport_enabled": enabled, "asked": _pipeline_log().substr(mark).strip_edges()}

func _kotlin_presets_phase() -> void:
	await _frames(20)
	var ei := get_editor_interface()
	var fs := ei.get_resource_filesystem()
	var a := "res://pipeline/a.kimp"
	var b := "res://pipeline/b.kimp"
	var before := _plugin_ledger()
	ei.set_plugin_enabled("kotlin_pipeline_plugin", true)
	var imported := func(): return not fs.is_scanning() and ResourceLoader.exists(a) and ResourceLoader.exists(b) and _imported_name(a) == "alpha" and _imported_name(b) == "beta"
	await _until_ms(func(): return not fs.is_scanning(), 10000)
	if not imported.call():
		fs.scan()
	if not await _until_ms(imported, 60000):
		_check(false, "the import presets fixtures were not imported")
		print("EDITOR_PRESETS_RESULT failures=", failures)
		get_tree().quit(failures)
		return
	var first := {"a": _imported_name(a), "b": _imported_name(b), "a_params": _import_params(a), "b_params": _import_params(b)}
	var docks := get_tree().root.find_children("*", "ImportDock", true, false)
	_check(docks.size() == 1, "the Import dock was not found (%d)" % docks.size())
	if docks.size() != 1:
		get_tree().quit(1)
		return
	var shout_a := await _apply_preset(docks[0], a, 1)
	var after_a := {"a": _imported_name(a), "b": _imported_name(b), "a_params": _import_params(a), "b_params": _import_params(b)}
	fs.reimport_files(PackedStringArray([a, b]))
	await _frames(10)
	var together := {"a": _imported_name(a), "b": _imported_name(b)}
	var shout_b := await _apply_preset(docks[0], b, 1)
	var plain_a := await _apply_preset(docks[0], a, 0)
	var last := {"a": _imported_name(a), "b": _imported_name(b), "a_params": _import_params(a), "b_params": _import_params(b)}
	ei.set_plugin_enabled("kotlin_pipeline_plugin", false)
	await _frames(10)
	# Engine fact: the Import dock keeps a reference to the importer of the file it shows (import_dock.cpp,
	# `params->importer`), and `ImportDock::clear()` (a non-imported selection) does not drop it — only editing another
	# imported file does. So the Kotlin importer outlives the plugin's removal until the dock shows res://icon.svg.
	var alive_while_shown: int = _plugin_ledger()["instances_alive"] - before["instances_alive"]
	ei.get_file_system_dock().navigate_to_path("res://project.godot")
	await _frames(10)
	var alive_after_clear: int = _plugin_ledger()["instances_alive"] - before["instances_alive"]
	ei.get_file_system_dock().navigate_to_path("res://icon.svg")
	await _frames(10)
	var after := _plugin_ledger()
	print("EDITOR_PRESETS_DOCK alive_while_shown=", alive_while_shown, " after_clear=", alive_after_clear,
		" after_other_import=", after["instances_alive"] - before["instances_alive"])
	_check(alive_after_clear == 1, "expected the cleared Import dock still to hold the Kotlin importer, got %d" % alive_after_clear)
	_check(alive_while_shown == 1, "expected the Import dock to hold exactly the Kotlin importer after disable, got %d" % alive_while_shown)
	print("EDITOR_PRESETS first=", first, " shout_a=", shout_a, " after_a=", after_a, " together=", together, " shout_b=", shout_b,
		" plain_a=", plain_a, " last=", last)
	print("EDITOR_PRESETS_LEDGER before=", before, " after=", after)
	_check(first == {"a": "alpha", "b": "beta", "a_params": "suffix= upper=false", "b_params": "suffix= upper=false"}, "first import: %s" % str(first))
	_check(shout_a["found"] and shout_a["dock_on"] == "a.kimp" and shout_a["items"].slice(0, 2) == ["Plain", "Shout"] and shout_a["reimport_enabled"]
			and shout_a["asked"].contains("import:options:a.kimp preset=1") and shout_a["asked"].contains("import:res://pipeline/a.kimp=ALPHA!:0")
			and not shout_a["asked"].contains("b.kimp"), "preset Shout on a.kimp: %s" % str(shout_a))
	_check(after_a == {"a": "ALPHA!", "b": "beta", "a_params": "suffix=! upper=true", "b_params": "suffix= upper=false"}, "after Shout on a: %s" % str(after_a))
	_check(together == {"a": "ALPHA!", "b": "beta"}, "reimporting both kept each file's options: %s" % str(together))
	_check(shout_b["found"] and shout_b["dock_on"] == "b.kimp" and shout_b["asked"].contains("import:res://pipeline/b.kimp=BETA!:0")
			and not shout_b["asked"].contains("a.kimp"), "preset Shout on b.kimp: %s" % str(shout_b))
	_check(plain_a["found"] and plain_a["asked"].contains("import:res://pipeline/a.kimp=alpha:0") and not plain_a["asked"].contains("b.kimp"),
		"preset Plain on a.kimp: %s" % str(plain_a))
	_check(last == {"a": "alpha", "b": "BETA!", "a_params": "suffix= upper=false", "b_params": "suffix=! upper=true"}, "last: %s" % str(last))
	for key in ["instances_alive", "conn_handout_live", "owned_live", "cb_held_live", "conn_live"]:
		_check(after[key] == before[key], "presets: %s moved %s -> %s" % [key, before[key], after[key]])
	_check(after["instance_create"] - before["instance_create"] == 3 and after["instance_free"] - before["instance_free"] == 3,
		"presets: expected 3 script instances made and freed, ledger %s -> %s" % [before, after])
	print("EDITOR_PRESETS_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)


# P5-188/P5-193 — the Kotlin EditorSceneFormatImporter, registered by KotlinSceneImporterHost through the standard
# addon entry, in an isolated copy (dev.py verify-editor-scene-importer adds the addon, res://scenes3d/sample.kscn for
# Kotlin and res://scenes3d/twin.kscn2 for a GDScript twin importer). Since P5-193 `options` reaches Kotlin as a
# read-only deep copy (SceneImportOptions). Two rounds: enable → a scan imports the .kscn through Kotlin → an edit of
# the file's .import (nodes/root_name and a nested `_subresources/kotlin/rename`) and a reimport → in round 1 a bad
# shape (an Array inside the options) refused whole, then repaired → disable → a scan with a further change runs no
# Kotlin callback. Then direct calls with refused shapes. The twin pins the engine's own option semantics (P5-192).
class TwinSceneImporter extends EditorSceneFormatImporter:
	var options_shape := ""
	# P5-192 — every call's full option shape (key:type, nested Dictionaries expanded), what the previous call's writes
	# left behind, and the root name the options ask for; then this call writes into the options (top level and nested).
	var calls := []
	func _get_extensions() -> PackedStringArray:
		return PackedStringArray(["kscn2"])
	static func describe(value, depth := 0) -> String:
		if typeof(value) == TYPE_DICTIONARY:
			var parts := []
			for key in value:
				parts.append("%s:%s" % [key, describe(value[key], depth + 1)])
			parts.sort()
			return "Dictionary{%s}" % ",".join(parts)
		if typeof(value) == TYPE_ARRAY:
			return "Array[%d]" % value.size()
		return type_string(typeof(value))
	func _import_scene(path: String, flags: int, options: Dictionary) -> Object:
		var nested := []
		for key in options:
			if typeof(options[key]) in [TYPE_DICTIONARY, TYPE_ARRAY]:
				nested.append("%s:%s" % [key, type_string(typeof(options[key]))])
		nested.sort()
		options_shape = "keys=%d nested=%s" % [options.size(), ",".join(nested)]
		var subresources: Dictionary = options.get("_subresources", {})
		calls.append({"flags": flags, "shape": describe(options), "root_name": options.get("nodes/root_name", "?"),
			"saw_top_write": options.has("twin_top"), "saw_nested_write": subresources.has("twin_nested")})
		options["twin_top"] = 1
		subresources["twin_nested"] = 1
		var root := Node3D.new()
		root.name = "TwinRoot"
		var child := Node3D.new()
		child.name = "ChildA"
		root.add_child(child)
		child.owner = root
		return root

func _imported_tree(path: String) -> String:
	var packed = ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	if not (packed is PackedScene):
		return "<not a scene: %s>" % str(packed)
	var root: Node = packed.instantiate()
	var names := [root.name, root.get_class()]
	for child in root.get_children():
		names.append("%s/%s" % [child.name, child.owner == root])
	root.free()
	return ",".join(names.map(func(n): return str(n)))

# A rewrite in the same second as the last import is not a change to the scan (see P5-182); wait the second out.
func _write_scene_source(path: String, text: String) -> void:
	var stamp := FileAccess.get_modified_time(path)
	var next_second := func(): return int(Time.get_unix_time_from_system()) > stamp
	await _until_ms(next_second, 3000)
	var f := FileAccess.open(path, FileAccess.WRITE)
	f.store_string(text)
	f.close()

func _scene_products(file: String) -> int:
	return Array(DirAccess.get_files_at("res://.godot/imported")).filter(func(n): return n.begins_with(file + "-") and n.ends_with(".scn")).size()

func _set_import_params(path: String, params: Dictionary) -> void:
	var cfg := ConfigFile.new()
	cfg.load(path + ".import")
	for key in params:
		cfg.set_value("params", key, params[key])
	cfg.save(path + ".import")

func _scene_import_direct(importer: Object, options) -> Variant:
	return importer.call("_import_scene", "res://scenes3d/sample.kscn", 0, options)

func _kotlin_scene_phase() -> void:
	await _frames(20)
	var ei := get_editor_interface()
	var fs := ei.get_resource_filesystem()
	var source := "res://scenes3d/sample.kscn"
	# Wait for the startup scan to finish before registering a different set of importers.
	if not await _until_ms(func(): return not fs.is_scanning() and fs.get_filesystem_path("res://scenes3d") != null, 15000):
		_check(false, "initial scene source directory was not scanned")
		get_tree().quit(failures)
		return
	var before := _plugin_ledger()
	var twin := TwinSceneImporter.new()
	add_scene_format_importer_plugin(twin)
	var rounds := []
	for round in 2:
		var mark := _pipeline_log().length()
		ei.set_plugin_enabled("kotlin_scene_plugin", true)
		await _frames(5)
		for path in [source, "res://scenes3d/twin.kscn2"]:
			await _write_scene_source(path, "Root%d\nChildA\nChildB\n" % round)
		if FileAccess.file_exists(source + ".import"):
			_set_import_params(source, {"nodes/root_name": "", "_subresources": {}})
		await _until_ms(func(): return not fs.is_scanning(), 15000)
		fs.scan()
		var want := "Root%d,Node3D,ChildA/true,ChildB/true" % round
		var imported := func(): return not fs.is_scanning() and _scene_products("sample.kscn") == 1 and _scene_products("twin.kscn2") == 1 and ResourceLoader.exists(source) and _imported_tree(source) == want
		if not await _until_ms(imported, 60000):
			_check(false, "the scene importer did not produce round %d" % round)
			ei.set_plugin_enabled("kotlin_scene_plugin", false)
			remove_scene_format_importer_plugin(twin)
			get_tree().quit(failures)
			return
		var first := _imported_tree(source)
		# The file's .import edited: the root name option and a nested rename only this Kotlin importer knows.
		_set_import_params(source, {"nodes/root_name": "Renamed%d" % round, "_subresources": {"kotlin": {"rename": {"ChildB": "ChildZ"}}}})
		fs.reimport_files(PackedStringArray([source]))
		await _frames(10)
		var edited := _imported_tree(source)
		var bad := {}
		if round == 1:
			# A shape outside the measured set — an Array inside the options — is refused whole: no scene is written for
			# that import (the previous product stays), and a repaired .import imports again.
			var refused_before := _probe_count("err_invalid_argument")
			var fail_before := _probe_count("container_fail")
			_set_import_params(source, {"_subresources": {"kotlin": {"rename": {"ChildB": "ChildBad"}, "bad": [1, 2]}}})
			fs.reimport_files(PackedStringArray([source]))
			await _frames(10)
			bad = {"refused": _probe_count("err_invalid_argument") - refused_before, "container_fail": _probe_count("container_fail") - fail_before,
				"tree": _imported_tree(source)}
			_set_import_params(source, {"_subresources": {"kotlin": {"rename": {"ChildB": "ChildFixed"}}}})
			fs.reimport_files(PackedStringArray([source]))
			await _frames(10)
			bad["repaired"] = _imported_tree(source)
		var during := _pipeline_log().substr(mark).strip_edges()
		var mark_end := _pipeline_log().length()
		ei.set_plugin_enabled("kotlin_scene_plugin", false)
		await _frames(5)
		var mark_off := _pipeline_log().length()
		var teardown := _pipeline_log().substr(mark_end, mark_off - mark_end).strip_edges()
		await _write_scene_source(source, "Off%d\n" % round)
		fs.scan()
		var scanned := func(): return not fs.is_scanning()
		await _until_ms(scanned, 30000)
		await _frames(5)
		rounds.append({"first": first, "edited": edited, "bad": bad, "kotlin": during.split("\n"), "teardown": teardown,
			"after_off": _pipeline_log().substr(mark_off).strip_edges(), "still_loadable": _imported_tree(source),
			"twin_tree": _imported_tree("res://scenes3d/twin.kscn2")})
	# Direct calls on an importer of the probe's own: the measured shapes read; an Array, a math value, a non-text key
	# and a non-Dictionary are each refused whole (err_invalid_argument +4; container_fail +4 — the non-text key is
	# counted by the dictionary walk and by the copy, the String never reaches the copy). The source now holds one
	# line ("Off1"), so the good call's scene is its root alone.
	var direct := EditorSceneFormatImporter.new()
	direct.set_script(load("res://scripts/kotlin_scene_importer.kt"))
	var invalid_before := _probe_count("err_invalid_argument")
	var fail_before := _probe_count("container_fail")
	var refusals := [_scene_import_direct(direct, {"x": [1]}), _scene_import_direct(direct, {"x": Vector2(1, 2)}),
		_scene_import_direct(direct, {1: 2}), _scene_import_direct(direct, "text")]
	var good_options := {"nodes/root_name": &"Direct", "animation/fps": 24, "nodes/root_scale": 2.5, "animation/import": false,
		"nodes/root_script": null, "_subresources": {"kotlin": {"rename": {"ChildB": "ChildDirect"}}}}
	var good = _scene_import_direct(direct, good_options)
	var good_tree := ""
	if good is Node:
		good_tree = ",".join([good.name] + good.get_children().map(func(c): return str(c.name)))
		good.free()
	var direct_result := {"refusals": refusals, "invalid": _probe_count("err_invalid_argument") - invalid_before,
		"container_fail": _probe_count("container_fail") - fail_before, "good_tree": good_tree,
		"options_untouched": good_options["_subresources"] == {"kotlin": {"rename": {"ChildB": "ChildDirect"}}}}
	direct = null
	var direct_log := _pipeline_log()
	print("EDITOR_SCENE_DIRECT ", direct_result)
	_check(refusals == [null, null, null, null] and direct_result["invalid"] == 4 and direct_result["container_fail"] == 4
			and good_tree == "Direct" and direct_result["options_untouched"]
			and direct_log.contains("nodes=1 root=Direct keys=6 fps=24 scale=2.5 import=false script_nil=true subresources=Dictionary renames=[ChildB]"),
		"direct _import_scene calls: %s" % str(direct_result))
	# P5-192 — an option edited in the twin file's .import, then a reimport: the next call carries the new value;
	# whether the previous call's writes (top level, nested _subresources) persisted, in the options or in the file.
	var twin_cfg := ConfigFile.new()
	twin_cfg.load("res://scenes3d/twin.kscn2.import")
	twin_cfg.set_value("params", "nodes/root_name", "ChangedRoot")
	twin_cfg.save("res://scenes3d/twin.kscn2.import")
	fs.reimport_files(PackedStringArray(["res://scenes3d/twin.kscn2"]))
	await _frames(10)
	twin_cfg = ConfigFile.new()
	twin_cfg.load("res://scenes3d/twin.kscn2.import")
	var saved_sub = twin_cfg.get_value("params", "_subresources", {})
	var twin_report := {"calls": twin.calls, "file_has_top_write": twin_cfg.has_section_key("params", "twin_top"),
		"file_has_nested_write": typeof(saved_sub) == TYPE_DICTIONARY and saved_sub.has("twin_nested")}
	print("EDITOR_SCENE_TWIN ", twin_report)
	var last_call: Dictionary = twin.calls.back() if not twin.calls.is_empty() else {}
	# Measured contract: the top-level Dictionary is a fresh copy per call (a write there is gone next time and never
	# reaches the file), but a nested Dictionary is the engine's own — the twin's write into `_subresources` is seen by
	# the next call and saved into the .import file. A .import edit reaches the next call's value.
	_check(twin.calls.size() >= 3 and last_call.get("root_name") == "ChangedRoot" and not last_call.get("saw_top_write", true)
			and not twin_report["file_has_top_write"] and twin.calls[1].get("saw_nested_write", false) and twin_report["file_has_nested_write"]
			and String(twin.calls[0].get("shape", "")).contains("_subresources:Dictionary{}"), "twin option semantics: %s" % str(twin_report))
	remove_scene_format_importer_plugin(twin)
	twin = null
	await _frames(5)
	var after := _plugin_ledger()
	print("EDITOR_SCENE_ROUNDS=", rounds)
	print("EDITOR_SCENE_LEDGER before=", before, " after=", after)
	for i in rounds.size():
		var r: Dictionary = rounds[i]
		var k: Array = r["kotlin"]
		var joined := "|".join(k)
		_check(r["first"] == "Root%d,Node3D,ChildA/true,ChildB/true" % i and r["edited"] == "Renamed%d,Node3D,ChildA/true,ChildZ/true" % i
				and k.has("scene-host:enter") and joined.contains("nodes=3 root=Root%d" % i) and joined.contains("fps=30 scale=1.0 import=true script_nil=true subresources=Dictionary renames=null")
				and joined.contains("nodes=3 root=Renamed%d" % i) and joined.contains("renames=[ChildB]")
				and r["teardown"] == "scene-host:exit" and r["after_off"] == "" and r["twin_tree"] == "TwinRoot,Node3D,ChildA/true",
			"scene round %d: %s" % [i, str(r)])
		if i == 1:
			_check(r["bad"].get("refused") == 1 and r["bad"].get("container_fail") == 1 and r["bad"].get("tree") == "Renamed1,Node3D,ChildA/true,ChildZ/true"
					and r["bad"].get("repaired") == "Renamed1,Node3D,ChildA/true,ChildFixed/true" and r["still_loadable"] == "Renamed1,Node3D,ChildA/true,ChildFixed/true",
				"scene round 1 bad shape: %s" % str(r["bad"]))
		else:
			_check(r["still_loadable"] == "Renamed0,Node3D,ChildA/true,ChildZ/true", "scene round 0 after disable: %s" % r["still_loadable"])
	for key in ["instances_alive", "conn_handout_live", "owned_live", "cb_held_live", "conn_live"]:
		_check(after[key] == before[key], "scene: %s moved %s -> %s" % [key, before[key], after[key]])
	_check(after["instance_create"] - before["instance_create"] == 5 and after["instance_free"] - before["instance_free"] == 5,
		"scene: expected 5 script instances made and freed, ledger %s -> %s" % [before, after])
	print("EDITOR_SCENE_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)


# P5-189 — the Kotlin EditorResourceConversionPlugin, registered by KotlinConverterHost through the standard addon entry,
# in an isolated copy (dev.py verify-editor-converter adds the addon and res://convert/convert_scene.tscn: a
# CollisionShape3D whose shape is a BoxShape3D of size.x 2). The node is inspected; the Inspector's resource picker for
# `shape` opens its menu through its own edit button (`pressed`), which makes the engine ask Kotlin `_handles` and
# `_converts_to`; the "Convert to SphereShape3D" item is chosen as a click would (`id_pressed`), the engine calls
# `_convert` and assigns the answer to the property. Two rounds, then the menu with the plugin disabled.
func _shape_picker() -> EditorResourcePicker:
	for prop in get_editor_interface().get_inspector().find_children("*", "EditorPropertyResource", true, false):
		if prop.get_edited_property() == &"shape":
			var pickers := prop.find_children("*", "EditorResourcePicker", true, false)
			return pickers[0] if not pickers.is_empty() else null
	return null

func _open_picker_menu(picker: EditorResourcePicker) -> PopupMenu:
	for b in picker.find_children("*", "Button", true, false):
		# The edit (menu) button — the Quick Load button beside it has the same theme variation but no toggle mode
		# (editor_resource_picker.cpp:1548-1561).
		if b.theme_type_variation == &"EditorInspectorFlatButton" and b.toggle_mode:
			b.pressed.emit()
			break
	await _frames(3)
	var menus := picker.find_children("*", "PopupMenu", true, false)
	return menus[0] if not menus.is_empty() else null

func _menu_items(menu: PopupMenu) -> Array:
	var items := []
	if menu != null:
		for i in menu.item_count:
			items.append(menu.get_item_text(i))
	return items

func _kotlin_convert_phase() -> void:
	await _frames(20)
	var ei := get_editor_interface()
	ei.open_scene_from_path("res://convert/convert_scene.tscn")
	var ready := await _until_ms(func():
		var edited := ei.get_edited_scene_root()
		return edited != null and edited.scene_file_path == "res://convert/convert_scene.tscn" and edited.is_inside_tree()
	, 8000)
	var root := ei.get_edited_scene_root()
	if not ready:
		_check(false, "the editor did not attach the fixture scene")
		get_tree().quit(failures)
		return
	var shape_node: CollisionShape3D = root.get_node_or_null("Shape") if root != null else null
	_check(shape_node != null and shape_node.shape is BoxShape3D, "the conversion scene did not open with its BoxShape3D: %s" % str(shape_node))
	if shape_node == null:
		get_tree().quit(1)
		return
	var before := _plugin_ledger()
	var rounds := []
	for round in 2:
		var box := BoxShape3D.new()
		box.size = Vector3(2.0 + round * 2.0, 1.0, 1.0)
		shape_node.shape = box
		var mark := _pipeline_log().length()
		ei.set_plugin_enabled("kotlin_converter_plugin", true)
		await _frames(5)
		ei.inspect_object(shape_node)
		await _frames(5)
		var picker := _shape_picker()
		var picker_found := picker != null
		var menu: PopupMenu = await _open_picker_menu(picker) if picker != null else null
		var items := _menu_items(menu)
		var index := items.find("Convert to SphereShape3D")
		if index >= 0:
			menu.id_pressed.emit(menu.get_item_id(index))
			await _frames(5)
		if menu != null:
			menu.hide()
		var converted := shape_node.shape
		# Negative while enabled: the property now holds the sphere; reopening the menu asks Kotlin, which declines.
		ei.inspect_object(root)
		await _frames(3)
		ei.inspect_object(shape_node)
		await _frames(5)
		var mark_decline := _pipeline_log().length()
		var picker_sphere := _shape_picker()
		var menu_sphere: PopupMenu = await _open_picker_menu(picker_sphere) if picker_sphere != null else null
		var items_sphere := _menu_items(menu_sphere)
		if menu_sphere != null:
			menu_sphere.hide()
		var declined := _pipeline_log().substr(mark_decline).strip_edges()
		var during := _pipeline_log().substr(mark).strip_edges()
		var mark_end := _pipeline_log().length()
		ei.set_plugin_enabled("kotlin_converter_plugin", false)
		await _frames(5)
		var teardown := _pipeline_log().substr(mark_end).strip_edges()
		# Disabled: a BoxShape3D again, the menu reopened — no conversion item, no Kotlin call.
		shape_node.shape = BoxShape3D.new()
		ei.inspect_object(root)
		await _frames(3)
		ei.inspect_object(shape_node)
		await _frames(5)
		var mark_off := _pipeline_log().length()
		var picker_off := _shape_picker()
		var menu_off: PopupMenu = await _open_picker_menu(picker_off) if picker_off != null else null
		var items_off := _menu_items(menu_off)
		if menu_off != null:
			menu_off.hide()
		await _frames(3)
		rounds.append({"picker": picker_found, "items": items.filter(func(t): return t.begins_with("Convert")), "converted": converted.get_class() if converted != null else "null",
			"radius": converted.radius if converted is SphereShape3D else -1.0, "kotlin": during.split("\n"), "teardown": teardown,
			"items_sphere": items_sphere.filter(func(t): return t.begins_with("Convert")), "declined": declined,
			"items_off": items_off.filter(func(t): return t.begins_with("Convert")), "menu_off": menu_off != null, "after_off": _pipeline_log().substr(mark_off).strip_edges()})
		ei.inspect_object(root)
		await _frames(3)
	shape_node.shape = null
	await _frames(10)
	var after := _plugin_ledger()
	print("EDITOR_CONVERT_ROUNDS=", rounds)
	print("EDITOR_CONVERT_LEDGER before=", before, " after=", after)
	for i in rounds.size():
		var r: Dictionary = rounds[i]
		var k: Array = r["kotlin"]
		var size_x := 2.0 + i * 2.0
		_check(r["picker"] and r["items"] == ["Convert to SphereShape3D"] and r["converted"] == "SphereShape3D" and is_equal_approx(r["radius"], size_x / 2.0)
				and k.has("convert-host:enter") and k.has("convert:handles:BoxShape3D=true") and k.has("convert:to")
				and k.has("convert:convert:BoxShape3D size.x=%s -> SphereShape3D radius=%s" % [size_x, size_x / 2.0])
				and k.find("convert:handles:BoxShape3D=true") < k.find("convert:to") and k.find("convert:to") < k.find("convert:convert:BoxShape3D size.x=%s -> SphereShape3D radius=%s" % [size_x, size_x / 2.0])
				and r["items_sphere"].is_empty() and r["declined"] == "convert:handles:SphereShape3D=false"
				and r["teardown"] == "convert-host:exit" and r["menu_off"] and r["items_off"].is_empty() and r["after_off"] == "",
			"conversion round %d: %s" % [i, str(r)])
	for key in ["instances_alive", "conn_handout_live", "owned_live", "cb_held_live", "conn_live"]:
		_check(after[key] == before[key], "convert: %s moved %s -> %s" % [key, before[key], after[key]])
	_check(after["instance_create"] - before["instance_create"] == 4 and after["instance_free"] - before["instance_free"] == 4,
		"convert: expected 4 script instances made and freed, ledger %s -> %s" % [before, after])
	print("EDITOR_CONVERT_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)


# P5-197 — the Kotlin EditorScenePostImportPlugin, registered by KotlinPostImportHost through the standard addon entry,
# in an isolated copy (dev.py verify-editor-post-import adds the addon and res://escn/sample.escn, a text scene the
# engine's own .escn importer reads). Two rounds: enable → reimport (the engine adds Kotlin's `kotlin/marker` option,
# default "post", and runs pre/internal/post processing: the saved scene gains Kotlin_post) → edit the option in the
# .import and reimport (Kotlin_edited<n>) → disable → reimport (the plain scene, no Kotlin call). Ledgers equal.
func _kotlin_post_import_phase() -> void:
	await _frames(20)
	var ei := get_editor_interface()
	var fs := ei.get_resource_filesystem()
	var source := "res://escn/sample.escn"
	var ready := func(): return not fs.is_scanning() and _scene_products("sample.escn") == 1
	await _until_ms(ready, 60000)
	var baseline := _imported_tree(source)
	var before := _plugin_ledger()
	var rounds := []
	for round in 2:
		var mark := _pipeline_log().length()
		ei.set_plugin_enabled("kotlin_post_import_plugin", true)
		await _frames(5)
		fs.reimport_files(PackedStringArray([source]))
		await _frames(10)
		var with_default := _imported_tree(source)
		var cfg := ConfigFile.new()
		cfg.load(source + ".import")
		var saved_marker = cfg.get_value("params", "kotlin/marker", "<absent>")
		_set_import_params(source, {"kotlin/marker": "edited%d" % round})
		fs.reimport_files(PackedStringArray([source]))
		await _frames(10)
		var with_edit := _imported_tree(source)
		var during := _pipeline_log().substr(mark).strip_edges()
		var mark_end := _pipeline_log().length()
		ei.set_plugin_enabled("kotlin_post_import_plugin", false)
		await _frames(5)
		var mark_off := _pipeline_log().length()
		var teardown := _pipeline_log().substr(mark_end, mark_off - mark_end).strip_edges()
		fs.reimport_files(PackedStringArray([source]))
		await _frames(10)
		rounds.append({"with_default": with_default, "saved_marker": saved_marker, "with_edit": with_edit, "kotlin": during.split("\n"),
			"teardown": teardown, "after_off": _pipeline_log().substr(mark_off).strip_edges(), "plain_again": _imported_tree(source)})
		_set_import_params(source, {"kotlin/marker": "post"})
	await _frames(5)
	var after := _plugin_ledger()
	print("EDITOR_POST_BASELINE ", baseline)
	print("EDITOR_POST_ROUNDS=", rounds)
	print("EDITOR_POST_LEDGER before=", before, " after=", after)
	_check(baseline == "EscnRoot,Node3D,ChildA/true", "the .escn did not import as a plain scene first: %s" % baseline)
	for i in rounds.size():
		var r: Dictionary = rounds[i]
		var joined := "|".join(r["kotlin"])
		_check(r["with_default"] == "EscnRoot,Node3D,ChildA/true,Kotlin_post/true" and r["saved_marker"] == "post"
				and r["with_edit"] == "EscnRoot,Node3D,ChildA/true,Kotlin_edited%d/true" % i
				and joined.contains("post-host:enter") and joined.contains("post:options:sample.escn")
				and joined.contains("post:pre:EscnRoot marker=post") and joined.contains("post:post:EscnRoot marker=post nodes=2")
				and joined.contains("post:pre:EscnRoot marker=edited%d" % i) and joined.contains("post:post:EscnRoot marker=edited%d nodes=2" % i)
				and joined.find("post:pre:EscnRoot marker=post") < joined.find("post:post:EscnRoot marker=post")
				and r["teardown"] == "post-host:exit" and r["after_off"] == "" and r["plain_again"] == "EscnRoot,Node3D,ChildA/true",
			"post-import round %d: %s" % [i, str(r)])
	for key in ["instances_alive", "conn_handout_live", "owned_live", "cb_held_live", "conn_live"]:
		_check(after[key] == before[key], "post-import: %s moved %s -> %s" % [key, before[key], after[key]])
	_check(after["instance_create"] - before["instance_create"] == 4 and after["instance_free"] - before["instance_free"] == 4,
		"post-import: expected 4 script instances made and freed, ledger %s -> %s" % [before, after])
	print("EDITOR_POST_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)


# P5-198 — the Kotlin EditorScenePostImport through the per-file import option `import_script/path` (no addon), in an
# isolated copy (dev.py verify-editor-post-import-script adds res://escn/sample.escn). Two rounds: name the Kotlin
# script in the .import and reimport (the saved scene gains Script_sample; Kotlin sees the source path) → clear the
# option and reimport (plain, no Kotlin call). Then a negative: the option names a Kotlin script whose base is another
# editor class (kotlin_scene_importer.kt) — the engine refuses it as not an EditorScenePostImport, no Kotlin instance is
# made and the scene imports plain. One script instance per accepted import; ledgers equal.
func _kotlin_post_script_phase() -> void:
	await _frames(20)
	var ei := get_editor_interface()
	var fs := ei.get_resource_filesystem()
	var source := "res://escn/sample.escn"
	var ready := func(): return not fs.is_scanning() and _scene_products("sample.escn") == 1
	await _until_ms(ready, 60000)
	var baseline := _imported_tree(source)
	var before := _plugin_ledger()
	var rounds := []
	for round in 2:
		var mark := _pipeline_log().length()
		_set_import_params(source, {"import_script/path": "res://scripts/kotlin_post_import_script.kt"})
		fs.reimport_files(PackedStringArray([source]))
		await _frames(10)
		var with_script := _imported_tree(source)
		var during := _pipeline_log().substr(mark).strip_edges()
		var alive_after_import: int = _plugin_ledger()["instances_alive"] - before["instances_alive"]
		_set_import_params(source, {"import_script/path": ""})
		var mark_off := _pipeline_log().length()
		fs.reimport_files(PackedStringArray([source]))
		await _frames(10)
		rounds.append({"with_script": with_script, "kotlin": during, "alive_after_import": alive_after_import,
			"after_clear": _pipeline_log().substr(mark_off).strip_edges(), "plain_again": _imported_tree(source)})
	var mark_neg := _pipeline_log().length()
	var created_before: int = _plugin_ledger()["instance_create"]
	_set_import_params(source, {"import_script/path": "res://scripts/kotlin_scene_importer.kt"})
	fs.reimport_files(PackedStringArray([source]))
	await _frames(10)
	# The engine reports the refusal through EditorNode::add_io_error, i.e. in the editor's load-error dialog, not on
	# stdout (editor_node.cpp:5682-5692); read it there, then close the dialog.
	var io_error := ""
	for label in get_tree().root.find_children("*", "RichTextLabel", true, false):
		if label.get_parsed_text().contains("not a subtype of EditorScenePostImport"):
			io_error = label.get_parsed_text().strip_edges()
			var dialog: Node = label
			while dialog != null and not (dialog is Window):
				dialog = dialog.get_parent()
			if dialog != null:
				dialog.hide()
	var negative := {"tree": _imported_tree(source), "kotlin": _pipeline_log().substr(mark_neg).strip_edges(),
		"instances_made": _plugin_ledger()["instance_create"] - created_before, "io_error": io_error}
	_set_import_params(source, {"import_script/path": ""})
	fs.reimport_files(PackedStringArray([source]))
	await _frames(10)
	var after := _plugin_ledger()
	print("EDITOR_POSTSCRIPT_BASELINE ", baseline)
	print("EDITOR_POSTSCRIPT_ROUNDS=", rounds, " negative=", negative)
	print("EDITOR_POSTSCRIPT_LEDGER before=", before, " after=", after)
	_check(baseline == "EscnRoot,Node3D,ChildA/true", "the .escn did not import as a plain scene first: %s" % baseline)
	for i in rounds.size():
		var r: Dictionary = rounds[i]
		_check(r["with_script"] == "EscnRoot,Node3D,ChildA/true,Script_sample/true" and r["kotlin"] == "postscript:res://escn/sample.escn root=EscnRoot"
				and r["alive_after_import"] == 0 and r["after_clear"] == "" and r["plain_again"] == "EscnRoot,Node3D,ChildA/true",
			"post-import script round %d: %s" % [i, str(r)])
	_check(negative["tree"] == "EscnRoot,Node3D,ChildA/true" and negative["kotlin"] == "" and negative["instances_made"] == 0
			and negative["io_error"].contains("Script is not a subtype of EditorScenePostImport: res://scripts/kotlin_scene_importer.kt"),
		"a Kotlin script of another base named as the post-import script: %s" % str(negative))
	for key in ["instances_alive", "conn_handout_live", "owned_live", "cb_held_live", "conn_live"]:
		_check(after[key] == before[key], "post-import script: %s moved %s -> %s" % [key, before[key], after[key]])
	_check(after["instance_create"] - before["instance_create"] == 2 and after["instance_free"] - before["instance_free"] == 2,
		"post-import script: expected 2 script instances made and freed, ledger %s -> %s" % [before, after])
	print("EDITOR_POSTSCRIPT_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)


# P5-201 — the Kotlin EditorContextMenuPlugin for the FileSystem dock, registered by KotlinContextMenuHost through the
# standard addon entry, in an isolated copy (dev.py verify-editor-context-menu adds the addon and res://ctx/a.txt,
# res://ctx/notes.md). The dock's public `navigate_to_path` selects a file; the dock's own right-click signal for that
# selection (the tree's `item_mouse_selected` or the file list's `item_clicked`, with the right button — what a click
# emits) makes the engine build the menu and ask both Kotlin callbacks. Each item is chosen through `id_pressed`,
# and the engine calls the corresponding action with either the modern dictionary or legacy path array.
# Two cycles verify both marker files, exclusion of notes.md, no callbacks after disable and balanced ledgers.
# A retained copy of the modern Callable stays invalid after the original plugin instance is freed.
func _fs_context_menu(path: String) -> Dictionary:
	var dock := get_editor_interface().get_file_system_dock()
	dock.navigate_to_path(path)
	await _frames(5)
	var via := ""
	for t in dock.find_children("*", "Tree", true, false):
		var it: TreeItem = t.get_selected()
		if it != null and str(it.get_metadata(0)) == path:
			t.item_mouse_selected.emit(Vector2(8, 8), MOUSE_BUTTON_RIGHT)
			via = "tree"
			break
	if via == "":
		for list in dock.find_children("*", "ItemList", true, false):
			for i in list.item_count:
				if list.is_selected(i) and str(list.get_item_metadata(i)) == path:
					list.item_clicked.emit(i, Vector2(8, 8), MOUSE_BUTTON_RIGHT)
					via = "list"
					break
			if via != "":
				break
	await _frames(3)
	var menu: PopupMenu = null
	for m in dock.find_children("*", "PopupMenu", true, false):
		if m.visible:
			menu = m
	return {"via": via, "menu": menu, "items": _menu_items(menu)}

func _context_options_direct(plugin: Object, argument: Dictionary) -> void:
	plugin.call("_get_menu_options", argument)

func _context_action_direct(action: Callable, argument: Dictionary) -> void:
	action.call(argument)

func _context_action_missing_argument(action: Callable) -> void:
	action.call()

func _context_action_extra_argument(action: Callable, argument: Dictionary) -> void:
	action.call(argument, argument)

func _context_wrong_shapes(plugin: Object, action: Callable) -> bool:
	var empty: Dictionary[StringName, Variant] = {&"selected_files": PackedStringArray()}
	_context_options_direct(plugin, empty)
	_context_action_direct(action, empty)
	var wrong_values: Dictionary[StringName, Variant] = {&"selected_files": ["res://ctx/a.txt"]}
	var extra_key: Dictionary[StringName, Variant] = {&"selected_files": PackedStringArray(["res://ctx/a.txt"]), &"extra": true}
	var wrong_key: Dictionary[StringName, Variant] = {&"other": PackedStringArray(["res://ctx/a.txt"])}
	var wrong := [wrong_values, extra_key, wrong_key, {&"selected_files": PackedStringArray(["res://ctx/a.txt"])}]
	var invalid_before := _probe_count("err_invalid_argument")
	var action_before := _probe_count("conn_bad_arg")
	var log_before := _pipeline_log()
	for value in wrong:
		_context_options_direct(plugin, value)
		_context_action_direct(action, value)
	_context_action_missing_argument(action)
	_context_action_extra_argument(action, empty)
	var invalid := _probe_count("err_invalid_argument") - invalid_before
	var action_invalid := _probe_count("conn_bad_arg") - action_before
	print("EDITOR_CONTEXT_REFUSALS listing=", invalid, " action=", action_invalid, " no_user_calls=", _pipeline_log() == log_before)
	return invalid == wrong.size() and action_invalid == wrong.size() + 2 and _pipeline_log() == log_before

func _kotlin_context_phase() -> void:
	await _frames(20)
	var ei := get_editor_interface()
	var fs := ei.get_resource_filesystem()
	var ready := func(): return not fs.is_scanning() and fs.get_filesystem_path("res://ctx") != null
	await _until_ms(ready, 30000)
	var before := _plugin_ledger()
	var engine_freed_before := _probe_count("conn_engine_freed")
	var rounds := []
	for round in 2:
		for suffix in ["kotlin-mark", "kotlin-modern-mark"]:
			var marker := "res://ctx/a.txt." + str(suffix)
			if FileAccess.file_exists(marker):
				DirAccess.remove_absolute(ProjectSettings.globalize_path(marker))
		var mark := _pipeline_log().length()
		ei.set_plugin_enabled("kotlin_context_menu_plugin", true)
		await _frames(5)
		var opened: Dictionary = await _fs_context_menu("res://ctx/a.txt")
		var index: int = opened["items"].find("Mark with Kotlin")
		if index >= 0:
			opened["menu"].id_pressed.emit(opened["menu"].get_item_id(index))
			await _frames(3)
		if opened["menu"] != null:
			opened["menu"].hide()
		var marked := FileAccess.get_file_as_string("res://ctx/a.txt.kotlin-mark")
		var modern: Dictionary = await _fs_context_menu("res://ctx/a.txt")
		var modern_index: int = modern["items"].find("Mark with Kotlin (modern)")
		if modern_index >= 0:
			modern["menu"].id_pressed.emit(modern["menu"].get_item_id(modern_index))
			await _frames(3)
		if modern["menu"] != null:
			modern["menu"].hide()
		var modern_marked := FileAccess.get_file_as_string("res://ctx/a.txt.kotlin-modern-mark")
		var logged_id := _pipeline_log().substr(mark).get_slice("ctx-host:id:", 1).get_slice("\n", 0)
		var plugin_id := int(logged_id)
		var plugin := instance_from_id(plugin_id) if is_instance_id_valid(plugin_id) else null
		var held_action := Callable()
		if plugin != null:
			held_action = plugin.call("kotlin_modern_action")
		var action_valid := held_action.is_valid()
		var refused_shapes := round != 0 or (action_valid and _context_wrong_shapes(plugin, held_action))
		plugin = null
		var other: Dictionary = await _fs_context_menu("res://ctx/notes.md")
		if other["menu"] != null:
			other["menu"].hide()
		var during := _pipeline_log().substr(mark).strip_edges()
		var mark_end := _pipeline_log().length()
		ei.set_plugin_enabled("kotlin_context_menu_plugin", false)
		await _frames(5)
		var mark_off := _pipeline_log().length()
		var teardown := _pipeline_log().substr(mark_end, mark_off - mark_end).strip_edges()
		var off: Dictionary = await _fs_context_menu("res://ctx/a.txt")
		if off["menu"] != null:
			off["menu"].hide()
		await _frames(3)
		rounds.append({"via": opened["via"], "offered": index >= 0, "marked": marked, "other_offered": other["items"].has("Mark with Kotlin"),
			"modern_offered": modern_index >= 0, "modern_marked": modern_marked, "other_modern": other["items"].has("Mark with Kotlin (modern)"),
			"action_valid": action_valid, "action_stale": not held_action.is_valid(), "plugin_freed": not is_instance_id_valid(plugin_id),
			"refused_shapes": refused_shapes,
			"other_menu": other["menu"] != null, "kotlin": during.split("\n"), "teardown": teardown,
			"off_menu": off["menu"] != null, "off_offered": off["items"].has("Mark with Kotlin") or off["items"].has("Mark with Kotlin (modern)"),
			"after_off": _pipeline_log().substr(mark_off).strip_edges()})
		held_action = Callable()
	await _frames(5)
	var after := _plugin_ledger()
	_check(_probe_count("conn_engine_freed") - engine_freed_before == 4,
		"context menu: expected both engine Callable copies to die after both rounds")
	print("EDITOR_CONTEXT_ROUNDS=", rounds)
	print("EDITOR_CONTEXT_LEDGER before=", before, " after=", after)
	for i in rounds.size():
		var r: Dictionary = rounds[i]
		var k: Array = r["kotlin"]
		_check(r["via"] != "" and r["offered"] and r["marked"] == "marked by Kotlin: res://ctx/a.txt"
				and k.has("ctx-host:enter") and k.has("ctx:popup:res://ctx/a.txt offered=true") and k.has("ctx:mark:res://ctx/a.txt")
				and k.find("ctx:popup:res://ctx/a.txt offered=true") < k.find("ctx:mark:res://ctx/a.txt")
				and r["modern_offered"] and r["modern_marked"] == "marked by Kotlin: res://ctx/a.txt"
				and k.has("ctx:options:res://ctx/a.txt offered=true") and k.has("ctx:modern-mark:res://ctx/a.txt")
				and k.find("ctx:options:res://ctx/a.txt offered=true") < k.find("ctx:modern-mark:res://ctx/a.txt")
				and r["action_valid"] and r["action_stale"] and r["plugin_freed"] and r["refused_shapes"]
				and (i != 0 or k.has("ctx:options: offered=false"))
				and r["other_menu"] and not r["other_offered"] and not r["other_modern"]
				and k.has("ctx:popup:res://ctx/notes.md offered=false") and k.has("ctx:options:res://ctx/notes.md offered=false")
				and r["teardown"] == "ctx-host:exit" and r["off_menu"] and not r["off_offered"] and r["after_off"] == "",
			"context menu round %d: %s" % [i, str(r)])
	for key in ["instances_alive", "conn_handout_live", "owned_live", "cb_held_live", "conn_live"]:
		_check(after[key] == before[key], "context menu: %s moved %s -> %s" % [key, before[key], after[key]])
	_check(after["instance_create"] - before["instance_create"] == 4 and after["instance_free"] - before["instance_free"] == 4,
		"context menu: expected 4 script instances made and freed, ledger %s -> %s" % [before, after])
	print("EDITOR_CONTEXT_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)


# P5-202 — the Kotlin EditorScript (a @GlobalClass inheriting EditorScript) run from the Command Palette, in an isolated
# copy (dev.py verify-editor-script adds res://es/es_scene.tscn). The palette is opened through the editor menu's own
# "Command Palette..." item (`id_pressed`, what choosing it emits), which makes the engine list the EditorScript
# inheritors; the search box is filled as typing would (`text_changed`), the Kotlin entry selected and confirmed through
# the dialog's OK button. Two runs on the open scene (each adds FromKotlinEditorScript, then the probe removes it), then
# the scene is closed and a third run acts on whichever scene the editor now edits (get_scene follows the editor).
# One script instance per run, freed after; ledgers equal.
func _command_palette() -> Node:
	var palettes := get_tree().root.find_children("*", "EditorCommandPalette", true, false)
	return palettes[0] if not palettes.is_empty() else null

func _run_palette_entry(display: String) -> Dictionary:
	var opened := false
	for menu in get_tree().root.find_children("*", "PopupMenu", true, false):
		for i in menu.item_count:
			if menu.get_item_text(i) == "Command Palette...":
				menu.id_pressed.emit(menu.get_item_id(i))
				opened = true
				break
		if opened:
			break
	await _frames(3)
	var palette := _command_palette()
	if palette == null or not palette.visible:
		return {"opened": opened, "shown": false}
	var search: LineEdit = palette.find_children("*", "LineEdit", true, false)[0]
	search.text = display
	search.text_changed.emit(display)
	await _frames(2)
	var tree: Tree = palette.find_children("*", "Tree", true, false)[0]
	var found: TreeItem = null
	var item := tree.get_root()
	while item != null:
		if item.get_text(0) == display:
			found = item
			break
		item = item.get_next_in_tree()
	if found == null:
		palette.hide()
		return {"opened": opened, "shown": true, "entry": false}
	var key := str(found.get_metadata(0))
	tree.set_selected(found, 0)
	palette.get_ok_button().pressed.emit()
	await _frames(3)
	return {"opened": opened, "shown": true, "entry": true, "key": key, "hidden": not palette.visible}

func _kotlin_editor_script_phase() -> void:
	await _frames(20)
	var ei := get_editor_interface()
	ei.open_scene_from_path("res://es/es_scene.tscn")
	var ready := await _until_ms(func():
		var edited := ei.get_edited_scene_root()
		return edited != null and edited.scene_file_path == "res://es/es_scene.tscn" and edited.is_inside_tree()
	, 8000)
	var root := ei.get_edited_scene_root()
	if not ready:
		_check(false, "the editor did not attach the fixture scene")
		get_tree().quit(failures)
		return
	var before := _plugin_ledger()
	var runs := []
	for run in 2:
		var mark := _pipeline_log().length()
		var made_before: int = _plugin_ledger()["instance_create"]
		var result: Dictionary = await _run_palette_entry("Kotlin Editor Script Probe")
		var added := root.get_node_or_null("FromKotlinEditorScript")
		result["added"] = added != null and added.owner == root
		result["kotlin"] = _pipeline_log().substr(mark).strip_edges()
		result["instances_made"] = _plugin_ledger()["instance_create"] - made_before
		result["alive_after"] = _plugin_ledger()["instances_alive"] - before["instances_alive"]
		if added != null:
			added.free()
		runs.append(result)
	# The scene closed: get_scene answers the scene the editor edits now, and the run acts on it.
	ei.close_scene()
	await _frames(10)
	var current := ei.get_edited_scene_root()
	var mark_none := _pipeline_log().length()
	var none: Dictionary = await _run_palette_entry("Kotlin Editor Script Probe")
	none["kotlin"] = _pipeline_log().substr(mark_none).strip_edges()
	none["expected"] = "es:run scene=%s" % (current.name if current != null else "none")
	var other_added := current.get_node_or_null("FromKotlinEditorScript") if current != null else null
	none["added_to_current"] = other_added != null if current != null else true
	if other_added != null:
		other_added.free()
	await _frames(5)
	var after := _plugin_ledger()
	print("EDITOR_SCRIPT_RUNS=", runs, " no_scene=", none)
	print("EDITOR_SCRIPT_LEDGER before=", before, " after=", after)
	for i in runs.size():
		var r: Dictionary = runs[i]
		_check(r.get("opened") and r.get("shown") and r.get("entry") and r.get("key") == "editor_scripts/KotlinEditorScriptProbe" and r.get("hidden")
				and r.get("added") and r.get("kotlin") == "es:run scene=EsRoot" and r.get("instances_made") == 1 and r.get("alive_after") == 0,
			"editor script run %d: %s" % [i, str(r)])
	_check(none.get("entry") and none.get("kotlin") == none.get("expected") and none.get("added_to_current"),
		"editor script after closing the scene: %s" % str(none))
	for key in ["instances_alive", "conn_handout_live", "owned_live", "cb_held_live", "conn_live"]:
		_check(after[key] == before[key], "editor script: %s moved %s -> %s" % [key, before[key], after[key]])
	_check(after["instance_create"] - before["instance_create"] == 3 and after["instance_free"] - before["instance_free"] == 3,
		"editor script: expected 3 script instances made and freed, ledger %s -> %s" % [before, after])
	print("EDITOR_SCRIPT_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)


# Open a real script tab, and ask the editor's Syntax Highlighter submenu to populate itself.
func _syntax_open(path: String) -> Dictionary:
	var script_editor := EditorInterface.get_script_editor()
	EditorInterface.edit_script(load(path))
	await _frames(5)
	var editor := script_editor.get_current_editor()
	var code: CodeEdit = editor.get_base_editor() as CodeEdit if editor != null else null
	for popup in script_editor.find_children("*", "PopupMenu", true, false):
		for index in popup.item_count:
			if popup.get_item_text(index) == "Syntax Highlighter":
				var menu := popup.get_node_or_null(NodePath(popup.get_item_submenu(index))) as PopupMenu
				if menu != null:
					menu.about_to_popup.emit()
					return {"code": code, "menu": menu}
	_check(false, "Syntax Highlighter submenu unavailable for " + path)
	return {}

func _syntax_menu_items(menu: PopupMenu) -> Array[String]:
	var items: Array[String] = []
	for index in menu.item_count:
		items.append(menu.get_item_text(index))
	return items

func _kotlin_syntax_highlighting_phase() -> void:
	await _frames(20)
	var addon := "kotlin_syntax_highlighter_plugin"
	var kotlin_name := "Kotlin Probe Colors"
	var script_editor := EditorInterface.get_script_editor()
	var twin: EditorSyntaxHighlighter = load("res://highlight/twin.gd").new()
	var native_twin: EditorSyntaxHighlighter = load("res://highlight/native_twin.gd").new()
	var before := _plugin_ledger()
	script_editor.register_syntax_highlighter(twin)
	script_editor.register_syntax_highlighter(native_twin)
	for round in 2:
		EditorInterface.set_plugin_enabled(addon, true)
		await _frames(4)
		var path := "res://highlight/on_%s.gd" % round
		var tab: Dictionary = await _syntax_open(path)
		if tab.is_empty():
			break
		var code: CodeEdit = tab.code
		var menu: PopupMenu = tab.menu
		var items := _syntax_menu_items(menu)
		var twin_index := items.find("GDScript Probe Colors")
		var native_index := items.rfind("GDScript")
		var kotlin_index := items.find(kotlin_name)
		_check(code != null and twin_index >= 0 and kotlin_index >= 0 and items.count("GDScript") == 2, "highlighter menu: " + str(items))
		if code == null or twin_index < 0 or kotlin_index < 0 or items.count("GDScript") != 2:
			break
		menu.id_pressed.emit(menu.get_item_id(native_index))
		_check(code.syntax_highlighter is GDScriptSyntaxHighlighter and code.syntax_highlighter.get_script() == null,
			"the built-in GDScript highlighter factory should produce a native clone without the registered script")
		# The new reference attached to a different editor can dispatch the inherited virtual. It is specifically
		# ScriptEditor's use of the native factory that loses the script.
		var scratch := CodeEdit.new()
		scratch.text = "extends Node # orange"
		scratch.syntax_highlighter = native_twin
		var manual := native_twin.get_line_syntax_highlighting(0)
		scratch.syntax_highlighter = null
		scratch.free()
		_check(manual == {0: {"color": Color.VIOLET}}, "manually attached native-class twin did not dispatch: " + str(manual))
		menu.id_pressed.emit(menu.get_item_id(twin_index))
		var expected := code.syntax_highlighter.get_line_syntax_highlighting(0)
		_check(expected == {0: {"color": Color(1.0, 0.5, 0.0)}, 4: {"color": Color.BLUE}}, "GDScript color contract: " + str(expected))
		menu.id_pressed.emit(menu.get_item_id(kotlin_index))
		var selected := code.syntax_highlighter
		_check(selected.get_script() != null and selected.get_script().resource_path.ends_with("kotlin_syntax_highlighter.kt"),
			"the actual CodeEdit did not select the cloned Kotlin highlighter")
		var clone_id := selected.get_instance_id()
		var registrations := _pipeline_log().split("highlight:register:")
		var registered_id := int(registrations[-1].get_slice("\n", 0))
		_check(is_instance_id_valid(registered_id) and clone_id != registered_id,
			"editor must clone the registered Kotlin instance: prototype=%s clone=%s" % [registered_id, clone_id])
		var colors := selected.get_line_syntax_highlighting(0)
		var empty := selected.get_line_syntax_highlighting(1)
		_check(colors == expected and colors.keys() == [0, 4] and empty.is_empty(),
			"Kotlin colors, column order and empty output: %s / %s" % [colors, empty])
		code.set_line(0, "extends Node # green")
		var updated := selected.get_line_syntax_highlighting(0)
		_check(updated == {0: {"color": Color.LIME}}, "editing the line did not invalidate cached Kotlin colors")
		# Ask the real native highlighter to reject an invalid column from Kotlin. No partial map can reach CodeEdit.
		code.set_line(0, "extends Node # invalid")
		var invalid := selected.get_line_syntax_highlighting(0)
		_check(invalid.is_empty() and "highlight:line:0:extends Node # invalid" in _pipeline_log(),
			"invalid Kotlin colors did not produce an empty native fallback")
		code.set_line(0, "extends Node # orange")
		code.tag_saved_version()
		selected = null
		EditorInterface.set_plugin_enabled(addon, false)
		await _frames(4)
		# Unregistering removes the prototype, while the already open tab still owns its clone.
		_check(not is_instance_id_valid(registered_id) and is_instance_id_valid(clone_id), "prototype/clone lifetime after unregister")
		_check(script_editor.close_file(path) == OK, "closing the Kotlin-highlighted tab")
		await _frames(4)
		_check(not is_instance_id_valid(clone_id), "closed tab retained the Kotlin clone")
		var mark := _pipeline_log()
		var off_path := "res://highlight/off_%s.gd" % round
		var off: Dictionary = await _syntax_open(off_path)
		_check(not off.is_empty() and not _syntax_menu_items(off.menu).has(kotlin_name), "unregistered Kotlin highlighter appears in a new tab")
		_check(_pipeline_log() == mark, "Kotlin ran after unregistering and closing its tab")
		_check(script_editor.close_file(off_path) == OK, "closing the unhighlighted tab")
		await _frames(4)
		print("EDITOR_SYNTAX_ROUND=", round, " colors=", colors, " empty=", empty, " updated=", updated, " invalid=", invalid,
			" native_clone_script=false")
	script_editor.unregister_syntax_highlighter(native_twin)
	script_editor.unregister_syntax_highlighter(twin)
	var after := _plugin_ledger()
	for key in ["instances_alive", "conn_handout_live", "owned_live", "cb_held_live", "conn_live"]:
		_check(after[key] == before[key], "syntax highlighter: %s moved %s -> %s" % [key, before[key], after[key]])
	_check(after["instance_create"] - before["instance_create"] == 6 and after["instance_free"] - before["instance_free"] == 6,
		"syntax highlighter: expected two hosts, two prototypes and two editor-created clones")
	print("EDITOR_SYNTAX_LEDGER before=", before, " after=", after)
	print("EDITOR_SYNTAX_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)

func _completion_choices(editor: CodeEdit, source: String) -> Array[String]:
	editor.cancel_code_completion()
	editor.text = source
	editor.set_caret_line(editor.get_line_count() - 1)
	editor.set_caret_column(editor.get_line(editor.get_caret_line()).length())
	editor.request_code_completion(true)
	var choices: Array[String] = []
	for choice in editor.get_code_completion_options():
		choices.append(str(choice.get("insert_text", "")))
	return choices

func _completion_lookup(editor: CodeEdit, source: String, symbol: String) -> void:
	editor.text = source
	var row := editor.get_line_count() - 1
	var column := editor.get_line(row).find(symbol)
	editor.symbol_lookup.emit(symbol, row, column + 1)

func _kotlin_completion() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var script_editor := get_editor_interface().get_script_editor()
	get_editor_interface().edit_script(load("res://scripts/debug_store.kt"), 1, 0, false)
	await _frames(10)
	var tab := script_editor.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "Kotlin CodeEdit tab unavailable")
	if editor != null:
		var original := editor.text
		_check(_completion_choices(editor, "debug_") == ["debug_bump", "debug_capture", "debug_delegate_reads", "debug_throw"], "missing compiled Kotlin functions")
		_check(_completion_choices(editor, "this.la").has("label"), "missing this-qualified exported property")
		_check(_completion_choices(editor, "ret").has("return"), "missing Kotlin keyword")
		_check(_completion_choices(editor, "other.debug_").is_empty(), "arbitrary receiver suggestions")
		_check(_completion_choices(editor, "/* /* inner */ debug_").is_empty(), "comment suggestions")
		_check(_completion_choices(editor, 'val s = "debug_').is_empty(), "string suggestions")
		var typed := "package test.project\nimport test.project.ChainMiddle as ParentAlias\nclass DebugStore : GodotScript() {\n    fun inspect(target: ParentAlias) {\n        "
		var same_package := "package test.project\nclass DebugStore : GodotScript() {\n    fun inspect(target: ChainBase) {\n        "
		_check(_completion_choices(editor, typed + "target.base_") == ["base_only", "base_tagged"], "typed alias receiver missed inherited members")
		_check(_completion_choices(editor, same_package + "target.ti") == ["tier"], "same-package receiver missed exported property")
		_check(_completion_choices(editor, typed + 'val target = "shadow"\n        target.base_').is_empty(), "shadowed receiver received compiled suggestions")
		_check(_completion_choices(editor, typed.replace("ParentAlias) {", "ParentAlias?) {") + "target.base_").is_empty(), "nullable receiver received unsafe dot suggestions")
		_check(_completion_choices(editor, typed + "run { target.base_").is_empty(), "nested lambda received unproved receiver suggestions")
		_check(_completion_choices(editor, typed + 'val text = "${ "inner" + target.base_').is_empty(), "string interpolation received outer-buffer suggestions")

		var inherited := ["base_only", "base_tagged"]
		var editable := typed + "val local = "
		_check(_completion_choices(editor, editable + "ParentAlias()\n        local.base_") == inherited, "inferred constructor type missed members")
		_check(_completion_choices(editor, editable + "target\n        local.base_") == inherited, "local alias missed inherited members")
		_check(_completion_choices(editor, editable + "ChainChild()\n        local.child_") == ["child_method"], "unsaved edit did not change inferred type")
		_check(_completion_choices(editor, editable + "ChainBase()\n        local.child_").is_empty(), "old inferred type survived buffer edit")
		_check(_completion_choices(editor, typed + "listOf(target).first().base_") == inherited, "generic factory element was not inferred")
		var continued := typed + "val selected =\n\n            listOf(target)\n\n                .first()\n\n        selected.base_"
		_check(_completion_choices(editor, continued) == inherited, "blank lines broke a continued initializer")
		_check(_completion_choices(editor, typed + "val choices: List<ChainBase> = listOf(target)\n        choices[0].base_") == inherited, "declared generic element type unavailable")
		_check(_completion_choices(editor, typed + "listOf(target).firstOrNull()?.base_") == inherited, "nullable generic result unavailable")
		_check(_completion_choices(editor, typed + "listOf(target).firstOrNull().base_").is_empty(), "nullable generic result accepted unsafe dot")
		var nullable := typed.replace("ParentAlias) {", "ParentAlias?) {")
		_check(_completion_choices(editor, nullable + "target?.base_") == inherited, "explicit safe call unavailable")
		_check(_completion_choices(editor, nullable + "target!!.base_") == inherited, "non-null assertion unavailable")
		_check(_completion_choices(editor, nullable + "if (target != null) {\n            val nested = target\n            nested.base_") == inherited, "branch smart cast did not inform nested alias")
		_check(_completion_choices(editor, nullable + "if (target != null) {\n            target.base_only(1L)\n        }\n        target.base_").is_empty(), "smart cast leaked past branch")
		_check(_completion_choices(editor, typed + "if (true) {\n            val target = ChainBase()\n        }\n        target.middle_") == ["middle_only"], "closed block leaked its shadow")
		_check(_completion_choices(editor, typed + "if (true) {\n            val target = ChainBase()\n            target.middle_").is_empty(), "outer receiver survived inner shadow")
		var loadout := typed.replace("target: ParentAlias", "target: Loadout")
		_check(_completion_choices(editor, loadout + "target.kotlin_item_back()?.tit") == ["title"], "compiled method return type unavailable")
		_check(_completion_choices(editor, loadout + "target.item?.tit") == ["title"], "compiled property type unavailable")
		_check(_completion_choices(editor, loadout + "target.kit[0]?.tit") == ["title"], "compiled generic property element unavailable")

		_completion_lookup(editor, typed + "other.base_only(1L)", "base_only")
		await _frames(3)
		_check(script_editor.get_current_script().resource_path.ends_with("/debug_store.kt"), "unresolved receiver jumped to a declaration")
		_completion_lookup(editor, typed + "val inferred = target\n        inferred.base_only(1L)", "base_only")
		await _frames(3)
		var destination := script_editor.get_current_editor()
		var destination_code := destination.get_base_editor() as CodeEdit if destination != null else null
		var inherited_line := destination_code.get_line(destination_code.get_caret_line()) if destination_code != null else ""
		_check(script_editor.get_current_script().resource_path.ends_with("/chain_base.kt")
			and inherited_line.contains("fun base_only("), "inherited member lookup did not reach its declaration")
		editor.text = original
		editor.tag_saved_version()
		if destination_code != null:
			destination_code.tag_saved_version()
		get_editor_interface().edit_script(load("res://scripts/chain_middle.kt"), 1, 0, true)
		await _frames(3)
		var middle := script_editor.get_current_editor()
		var middle_code := middle.get_base_editor() as CodeEdit if middle != null else null
		_check(middle_code != null, "parent lookup tab unavailable")
		if middle_code != null:
			var middle_original := middle_code.text
			var middle_source := "package test.project\nclass ChainMiddle : ChainBase() {\n    fun inspect() {\n        "
			_check(_completion_choices(middle_code, middle_source + "super.base_") == ["base_only", "base_tagged"], "super receiver missed parent members")
			_completion_lookup(middle_code, middle_source + "super.tier", "tier")
			await _frames(3)
			var property_editor := script_editor.get_current_editor()
			var property_code := property_editor.get_base_editor() as CodeEdit if property_editor != null else null
			var property_line := property_code.get_line(property_code.get_caret_line()) if property_code != null else ""
			_check(script_editor.get_current_script().resource_path.ends_with("/chain_base.kt")
				and property_line.contains("var tier:"), "super property lookup did not reach its declaration")
			middle_code.text = middle_original
			middle_code.tag_saved_version()
			if property_code != null:
				property_code.tag_saved_version()
		# Close the probe's tabs while the editor is active. Buffer versions can become dirty through
		# completion fixture edits or indentation normalization when a target tab first opens.
		for file in ["debug_store.kt", "chain_middle.kt", "chain_base.kt"]:
			_check(script_editor.close_file("res://scripts/" + file) == OK, "failed to close completion tab " + file)
		await _frames(3)
	print("KOTLIN_COMPLETION_INFERENCE locals=true generics=true safe_calls=true smart_casts=true edited_buffer=true")
	print("KOTLIN_COMPLETION_RESULT failures=", failures)
	get_tree().quit(failures)

func _kotlin_analysis_cross_lookup(argument_mode := "", array_element := "Int", array_initializer := "intArrayOf(7, 8)") -> void:
	# The headless probe drives symbol selection; the minimap only draws the editor viewport.
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	var argument_overloads := not argument_mode.is_empty()
	var local_references := argument_mode == "locals"
	var aliased := argument_mode == "alias"
	var vararg_arrays := argument_mode == "vararg_array"
	var vararg_wide := argument_mode == "vararg_wide"
	var vararg_empty := argument_mode == "vararg_empty"
	var ordinary_many := argument_mode == "ordinary_many"
	var nullable_literal := argument_mode == "nullable"
	var vararg_arguments := argument_mode == "vararg" or vararg_arrays or vararg_wide or vararg_empty
	var array_type := "Array<String>" if array_element == "String" else array_element + "Array"
	var package_qualified := argument_mode == "qualified"
	var default_arguments := argument_mode == "defaults" or package_qualified
	var contextual_integrals := argument_mode == "integral"
	var character_literals := argument_mode == "character"
	var signed_literals := argument_mode == "signed"
	var floating_literals := argument_mode == "floating" or signed_literals
	var wide_literals := argument_mode == "primitive" or floating_literals or character_literals or contextual_integrals or default_arguments or vararg_arguments or ordinary_many or nullable_literal
	var reordered_arguments := argument_mode == "named" or local_references or aliased or wide_literals
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := get_editor_interface().get_script_editor()
	var overlay_path := "res://scripts/chain_middle.kt"
	var active_path := "res://scripts/debug_store.kt"
	var indexed_path := "res://scripts/p5273_analysis_index.kt"
	get_editor_interface().edit_script(load(overlay_path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var overlay := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(overlay != null and DisplayServer.get_name() == "headless", "cross-file Analysis API CodeEdit unavailable")
	if overlay == null:
		get_tree().quit(failures)
		return
	var overlay_original := overlay.text
	var overlay_disk := FileAccess.get_file_as_string(overlay_path)
	var active_disk := FileAccess.get_file_as_string(active_path)
	var declaration := "fun standaloneAcross(value: Int): Int = value" if argument_overloads else "fun standaloneAcross(): Int = 17"
	var overlay_decoy := "fun standaloneAcross(value: String): String = value\n" if argument_overloads else "\n"
	var positional := "7" if argument_overloads else ""
	if reordered_arguments:
		declaration = "fun standaloneAcross(count: Int, label: String): Int = count"
		overlay_decoy = "fun standaloneAcross(count: String, label: Int): String = count\n"
		positional = '7, "overlay"'
	if wide_literals:
		declaration = "fun standaloneAcross(count: Long, label: Boolean): Long = count"
		overlay_decoy = "fun standaloneAcross(count: Boolean, label: Long): Boolean = count\n"
		positional = "7L, true"
	if floating_literals:
		declaration = "fun standaloneAcross(count: Float, label: Double): Float = count"
		overlay_decoy = "fun standaloneAcross(count: Double, label: Float): Double = count\n"
		positional = "1.25f, 2.5e0"
	if signed_literals:
		declaration = "fun standaloneAcross(count: Float, label: Long): Float = count"
		overlay_decoy = "fun standaloneAcross(count: Long, label: Float): Long = count\n"
		positional = "-1.25f, +7L"
	if character_literals:
		declaration = "fun standaloneAcross(count: Char, label: String): Char = count"
		overlay_decoy = "fun standaloneAcross(count: String, label: Char): String = count\n"
		positional = "'a', \"overlay\""
	if contextual_integrals:
		declaration = "fun standaloneAcross(count: Long, label: String): Long = count"
		overlay_decoy = "fun standaloneAcross(count: Int, label: Int): Int = count\n"
		positional = "7, \"overlay\""
	if default_arguments:
		declaration = "fun standaloneAcross(count: Int = 7, label: String = \"default\"): Int = count"
		overlay_decoy = "fun standaloneAcross(count: String, label: Int = 0): String = count\n"
		positional = "7"
	if vararg_arguments:
		declaration = "fun standaloneAcross(vararg values: Int): Int = values.sum()"
		overlay_decoy = "fun standaloneAcross(vararg values: String): String = values.first()\n"
		positional = "7, 8"
	if vararg_arrays:
		declaration = declaration.replace("Int", array_element)
	if vararg_wide:
		positional = "7, 8, 9, 10, 11"
	if vararg_empty:
		declaration = "fun standaloneAcross(label: String = \"default\", vararg values: Int): Int = values.sum()"
		overlay_decoy = "fun standaloneAcross(label: String, vararg values: String): String = label\n"
		positional = ""
	if array_element == "String":
		declaration = "fun standaloneAcross(vararg values: String): Int = values.size"
		overlay_decoy = "fun standaloneAcross(vararg values: Int): Int = values.sum()\n"
	if ordinary_many:
		declaration = "fun standaloneAcross(count: Long, label: String, flag: Boolean = true): Long = count"
		overlay_decoy = "fun standaloneAcross(count: Boolean, label: Long, flag: String): Boolean = count\n"
		positional = '7L, "overlay", true'
	if nullable_literal:
		declaration = "fun standaloneAcross(count: Int?, label: String): Int = count ?: 0"
		overlay_decoy = "fun standaloneAcross(count: String?, label: Int): Int = label\n"
		positional = 'null, "overlay"'
	var overlay_import := "import analysis.support.standaloneAcross"
	var indexed_import := "import analysis.support.standaloneIndexed"
	if aliased:
		overlay_import = "import analysis.support.`overlay target` as standaloneAcross"
		indexed_import = "import analysis.support.`indexed target` as standaloneIndexed"
		declaration = declaration.replace("standaloneAcross", "`overlay target`")
		overlay_decoy = overlay_decoy.replace("standaloneAcross", "`overlay target`")
	if package_qualified:
		overlay_import = "// No import for the package-qualified call."
		indexed_import = overlay_import
	var qualifier := "analysis.support." if package_qualified else ""
	var overlay_prefix := "package analysis.support\n" + overlay_decoy
	var source := "package test.project\n" + overlay_import + "\nfun inspect()"
	if local_references:
		positional = "actualNumber, actualLabel"
		source += ': Int { val actualNumber: Int = 7; val actualLabel = "local"; return '
	elif vararg_arrays:
		positional = "*items"
		source += " { val items = " + array_initializer + "; "
	else:
		source += " = "
	source += qualifier + "standaloneAcross(" + positional + ")" + (" }" if local_references or vararg_arrays else "") + "\n"
	var deadline := 31000 if OS.get_environment("GODOT_KOTLIN_COMPLETION_LARGE_INDEX") == "1" else 21000
	overlay.tag_saved_version()
	overlay.text = overlay_prefix + declaration + "\n"
	get_editor_interface().edit_script(load(active_path), 1, 0, false)
	await _frames(10)
	tab = scripts.get_current_editor()
	var active := tab.get_base_editor() as CodeEdit if tab != null else null
	var overlay_ready := await _until_ms(func(): return scripts.get_unsaved_files().has(overlay_path), 2000)
	_check(active != null and overlay_ready, "dirty overlay was not available")
	if active == null:
		get_tree().quit(failures)
		return
	var original := active.text
	active.text = source
	_analysis_cross_click(active, "standaloneAcross")
	var overlay_jump := await _until_ms(func():
		return (scripts.get_current_script().resource_path == overlay_path and overlay.get_caret_line() == 2
			and overlay.get_line(2) == declaration)
	, 18000)

	# Let ScriptEditor finish laying out the tab that navigation just opened.
	await _frames(3)
	overlay.set_caret_line(0, false)
	overlay.text = overlay_prefix + "// Declaration moved while the disk source stayed unchanged.\n\n" + declaration + "\n"
	get_editor_interface().edit_script(load(active_path), 1, 0, false)
	await _frames(10)
	_analysis_cross_click(active, "standaloneAcross")
	var revised_overlay := await _until_ms(func():
		return (scripts.get_current_script().resource_path == overlay_path and overlay.get_caret_line() == 4
			and overlay.get_line(4) == declaration)
	, 18000)

	get_editor_interface().edit_script(load(active_path), 1, 0, false)
	await _frames(10)
	var mutable_fallback := false
	if local_references:
		active.text = source.replace("val actualNumber", "var actualNumber")
		_analysis_cross_click(active, "standaloneAcross")
		mutable_fallback = await _until_ms(func():
			return (scripts.get_current_script().resource_path == overlay_path and overlay.get_caret_line() == 4
				and overlay.get_line(4) == declaration)
		, 18000)
		_check(mutable_fallback, "mutable local fallback missed the correct declaration")
		get_editor_interface().edit_script(load(active_path), 1, 0, false)
		await _frames(10)
	var wide_controls := []
	if wide_literals:
		var local := source.replace("fun inspect() = ", "fun inspect(): Long { val number: Long = 7L; val flag = true; return ")
		local = local.replace(positional, "number, flag").strip_edges() + " }\n"
		var fallback_source := source.replace(positional, "7, true")
		if floating_literals:
			local = source.replace("fun inspect() = ", "fun inspect(): Float { val number = 1.25f; val flag: Double = 2.5e0; return ")
			local = local.replace(positional, "number, flag").strip_edges() + " }\n"
			fallback_source = source.replace("fun inspect() = ", "fun inspect(): Float { var number = 1.25f; val flag = 2.5; return ")
			fallback_source = fallback_source.replace(positional, "number, flag").strip_edges() + " }\n"
		if signed_literals:
			local = source.replace("fun inspect() = ", "fun inspect(): Float { val number = -1.25f; val flag: Long = +7L; return ")
			local = local.replace(positional, "number, flag").strip_edges() + " }\n"
			fallback_source = source.replace("fun inspect() = ", "fun inspect(): Float { val number = -1.0f - 0.25f; val flag = +7L; return ")
			fallback_source = fallback_source.replace(positional, "number, flag").strip_edges() + " }\n"
		if character_literals:
			local = source.replace("fun inspect() = ", "fun inspect(): Char { val number: Char = '\\n'; val flag = \"overlay\"; return ")
			local = local.replace(positional, "number, flag").strip_edges() + " }\n"
			fallback_source = source.replace("fun inspect() = ", "fun inspect(): Char { val number = 'a' + 1; val flag = \"overlay\"; return ")
			fallback_source = fallback_source.replace(positional, "number, flag").strip_edges() + " }\n"
		if contextual_integrals:
			local = source.replace("fun inspect() = ", "fun inspect(): Long { val number: Long = -7; val flag = \"overlay\"; return ")
			local = local.replace(positional, "number, flag").strip_edges() + " }\n"
			fallback_source = source.replace("fun inspect() = ", "fun inspect(): Long { val number = 1L + 6L; val flag = \"overlay\"; return ")
			fallback_source = fallback_source.replace(positional, "number, flag").strip_edges() + " }\n"
		if default_arguments:
			local = source.replace("fun inspect() = ", "fun inspect(): Int { val number = 7; return ")
			local = local.replace("(" + positional + ")", "(number)").strip_edges() + " }\n"
			fallback_source = source.replace("fun inspect() = ", "fun inspect(): Int { val number = 3 + 4; return ")
			fallback_source = fallback_source.replace("(" + positional + ")", "(number)").strip_edges() + " }\n"
		if argument_mode == "vararg" or vararg_arrays:
			local = source.replace("fun inspect() = ", "fun inspect(): Int { val number = 7; return ")
			local = local.replace("(" + positional + ")", "(number, 8)").strip_edges() + " }\n"
			fallback_source = source.replace("fun inspect() = ", "fun inspect(): Int { val number = 3 + 4; return ")
			fallback_source = fallback_source.replace("(" + positional + ")", "(number, 8)").strip_edges() + " }\n"
		if vararg_wide:
			local = source.replace("fun inspect() = ", "fun inspect(): Int { val number = 7; return ")
			local = local.replace("(" + positional + ")", "(number, 8, 9, 10, 11)").strip_edges() + " }\n"
			fallback_source = source.replace("fun inspect() = ", "fun inspect(): Int { val number = 3 + 4; return ")
			fallback_source = fallback_source.replace("(" + positional + ")", "(number, 8, 9, 10, 11)").strip_edges() + " }\n"
		if vararg_empty:
			local = source.replace("standaloneAcross()", "standaloneAcross(values = intArrayOf(7, 8))")
			fallback_source = source.replace("standaloneAcross()", "standaloneAcross(\"named\", 7)")
		if vararg_arrays:
			local = source.replace("val items =", "val items: " + array_type + " =").replace("(*items)", "(values = items)")
			fallback_source = source.replace("val items =", "var items =")
		if ordinary_many:
			local = source.replace("fun inspect() = ", "fun inspect(): Long { val number = 7L; return ")
			local = local.replace("(" + positional + ")", '(number, "overlay", true)').strip_edges() + " }\n"
			fallback_source = local.replace("val number = 7L", "val number = 3L + 4L")
		if nullable_literal:
			local = source.replace("fun inspect() = ", "fun inspect(): Int { val number: Int? = null; return ")
			local = local.replace("(" + positional + ")", '(number, "overlay")').strip_edges() + " }\n"
			fallback_source = local.replace("val number: Int? = null", "val number: Int? = 3 + 4")
		var witnesses := [local, fallback_source]
		if ordinary_many:
			witnesses.append(source.replace("(" + positional + ")", '(label = "overlay", count = 7L)'))
		if vararg_arguments and not vararg_empty:
			witnesses.append(source.replace("(" + positional + ")", "(*" + array_initializer + ")"))
		if vararg_wide:
			witnesses.append(source.replace("(" + positional + ")", "(7" + ", 7".repeat(16) + ")"))
		if vararg_arrays:
			witnesses.append(source.replace("val items = " + array_initializer, "val items: " + array_type + " = \"invalid\""))
			witnesses.append(source.replace("(*items)", "(values = " + array_initializer + ")"))
			witnesses.append(source.replace("(*items)", "(values = *" + array_initializer + ")"))
			var empty_factory := "arrayOf<String>()" if array_element == "String" else array_initializer.get_slice("(", 0) + "()"
			witnesses.append(source.replace("(*items)", "(*" + empty_factory + ")"))
			if array_element == "String":
				witnesses.append(source.replace("(*items)", "(values = emptyArray<String>())"))
		if default_arguments:
			witnesses.append(source.replace("(" + positional + ")", "()"))
		if character_literals:
			witnesses.append(source.replace(positional, "'ab', \"overlay\""))
		for witness in witnesses:
			active.text = witness
			_analysis_cross_click(active, "standaloneAcross")
			wide_controls.append(await _until_ms(func():
				return (scripts.get_current_script().resource_path == overlay_path and overlay.get_caret_line() == 4
					and overlay.get_line(4) == declaration)
			, 18000))
			get_editor_interface().edit_script(load(active_path), 1, 0, false)
			await _frames(10)
		_check(wide_controls.count(true) == witnesses.size(), "local literal or guarded fallback missed the applicable overload")
	var indexed_declaration := "fun standaloneIndexed(value: String): String = value" if argument_overloads else "fun standaloneIndexed(): Int = 23"
	var indexed_decoy := "fun standaloneIndexed(value: Int): Int = value" if argument_overloads else "// Indexed source."
	if reordered_arguments:
		indexed_declaration = "fun standaloneIndexed(count: Int, label: String): Int = count"
		indexed_decoy = "fun standaloneIndexed(count: String, label: Int): String = count"
	if wide_literals:
		indexed_declaration = "fun standaloneIndexed(count: Long, label: Boolean): Long = count"
		indexed_decoy = "fun standaloneIndexed(count: Boolean, label: Long): Boolean = count"
	if floating_literals:
		indexed_declaration = "fun standaloneIndexed(count: Float, label: Double): Float = count"
		indexed_decoy = "fun standaloneIndexed(count: Double, label: Float): Double = count"
	if signed_literals:
		indexed_declaration = "fun standaloneIndexed(count: Float, label: Long): Float = count"
		indexed_decoy = "fun standaloneIndexed(count: Long, label: Float): Long = count"
	if character_literals:
		indexed_declaration = "fun standaloneIndexed(count: Char, label: String): Char = count"
		indexed_decoy = "fun standaloneIndexed(count: String, label: Char): String = count"
	if contextual_integrals:
		indexed_declaration = "fun standaloneIndexed(count: Short, label: Byte): Short = count"
		indexed_decoy = "fun standaloneIndexed(count: String, label: Char): String = count"
	if default_arguments:
		indexed_declaration = "fun standaloneIndexed(count: Int = 7, label: String): String = label"
		indexed_decoy = "fun standaloneIndexed(count: String = \"default\", label: Int): Int = label"
	if vararg_arguments:
		indexed_declaration = "fun standaloneIndexed(vararg values: Int, label: String): String = label"
		indexed_decoy = "fun standaloneIndexed(vararg values: String, label: String): String = label"
	if vararg_arrays:
		indexed_declaration = indexed_declaration.replace("values: Int", "values: " + array_element)
	if vararg_empty:
		indexed_declaration = "fun standaloneIndexed(label: String = \"default\", vararg values: Int): String = label"
		indexed_decoy = "fun standaloneIndexed(label: String, vararg values: String): String = label"
	if array_element == "String":
		indexed_declaration = "fun standaloneIndexed(vararg values: String, label: String): String = label"
		indexed_decoy = "fun standaloneIndexed(vararg values: Int, label: String): String = label"
	if ordinary_many:
		indexed_declaration = "fun standaloneIndexed(count: Short, label: Byte, flag: Boolean): Short = count"
		indexed_decoy = "fun standaloneIndexed(count: String, label: Char, flag: Boolean): String = count"
	if nullable_literal:
		indexed_declaration = "fun standaloneIndexed(count: Byte?, label: String): String = label"
		indexed_decoy = "fun standaloneIndexed(count: Boolean?, label: Int): Int = label"
	if aliased:
		indexed_declaration = indexed_declaration.replace("standaloneIndexed", "`indexed target`")
		indexed_decoy = indexed_decoy.replace("standaloneIndexed", "`indexed target`")
	var indexed_source := "package analysis.support\n\n" + indexed_decoy + "\n" + indexed_declaration + "\n"
	_check(not FileAccess.file_exists(indexed_path), "temporary indexed fixture already exists")
	var file := FileAccess.open(indexed_path, FileAccess.WRITE) if not FileAccess.file_exists(indexed_path) else null
	var indexed_jump := false
	var stale_refused := false
	var ambiguous_refused := false
	var collision_fallback := false
	if file != null:
		file.store_string(indexed_source)
		file.close()
		active.set_caret_line(0, false)
		active.text = source.replace(overlay_import, indexed_import).replace("standaloneAcross(", "standaloneIndexed(")
		if argument_overloads:
			var indexed_arguments := 'label = "text", count = 7' if reordered_arguments else '"text"'
			if local_references:
				indexed_arguments = "label = actualLabel, count = actualNumber"
			elif wide_literals:
				indexed_arguments = "label = 2.5, count = 1.25F" if floating_literals else "label = false, count = 7L"
			if signed_literals:
				indexed_arguments = "label = +7L, count = -1.25F"
			if character_literals:
				indexed_arguments = "label = \"indexed\", count = 'α'"
			if contextual_integrals:
				indexed_arguments = "label = 127, count = -32768"
			if default_arguments:
				indexed_arguments = "label = \"indexed\""
			if vararg_arguments:
				indexed_arguments = "7, label = \"indexed\""
			if vararg_wide:
				indexed_arguments = "7, 8, 9, label = \"indexed\""
			if vararg_empty:
				indexed_arguments = "label = \"indexed\""
			if vararg_arrays:
				indexed_arguments = "values = items, label = \"indexed\""
			if ordinary_many:
				indexed_arguments = "flag = false, label = 127, count = -32768"
			if nullable_literal:
				indexed_arguments = 'label = "indexed", count = null'
			if vararg_empty:
				active.text = active.text.replace("standaloneIndexed()", "standaloneIndexed(" + indexed_arguments + ")")
			else:
				active.text = active.text.replace("(" + positional + ")", "(" + indexed_arguments + ")")
		_analysis_cross_click(active, "standaloneIndexed")
		var base := get_editor_interface().get_base_control()
		indexed_jump = await _until_ms(func():
			var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
			if dialog == null or not dialog.visible or dialog.title != indexed_path:
				return false
			var code := dialog.get_node_or_null("KotlinSourceCode") as CodeEdit
			return (code != null and not code.editable and code.get_caret_line() == 3
				and code.get_line(3) == indexed_declaration)
		, 18000)
		var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
		if dialog != null:
			dialog.hide()
		file = FileAccess.open(indexed_path, FileAccess.WRITE)
		if file != null:
			file.store_string(indexed_source.replace("package analysis.support\n", "package analysis.support\n// Updated after the lookup.\n\n"))
			file.close()
			_analysis_cross_click(active, "standaloneIndexed")
			stale_refused = not await _until_ms(func(): return dialog != null and dialog.visible, 1000)

		if aliased:
			file = FileAccess.open(indexed_path, FileAccess.WRITE)
			if file != null:
				file.store_string("package analysis.alternative\nfun alternate(count: String, label: Int): String = count\n")
				file.close()
				active.text = source.replace(overlay_import, overlay_import + "\nimport analysis.alternative.alternate as standaloneAcross")
				_analysis_cross_click(active, "standaloneAcross", 3)
				collision_fallback = await _until_ms(func():
					return (scripts.get_current_script().resource_path == overlay_path and overlay.get_caret_line() == 4
						and overlay.get_line(4) == declaration)
				, 18000)
				_check(collision_fallback, "competing alias import fallback missed the applicable overload")
				get_editor_interface().edit_script(load(active_path), 1, 0, false)
				await _frames(10)

		file = FileAccess.open(indexed_path, FileAccess.WRITE)
		if file != null:
			file.store_string("package analysis.support\n" + declaration.left(declaration.rfind(" = ")) + " = 59\n")
			file.close()
			# Change the request text to avoid reusing the preceding overlay result.
			active.text = source + "// Two different source snapshots now declare the imported callable.\n"
			_analysis_cross_click(active, "standaloneAcross")
			ambiguous_refused = not await _until_ms(func():
				return scripts.get_current_script().resource_path != active_path or (dialog != null and dialog.visible)
			, deadline)
		_check(DirAccess.remove_absolute(ProjectSettings.globalize_path(indexed_path)) == OK, "temporary indexed fixture cleanup failed")
	if argument_overloads:
		overlay.set_caret_line(0, false)
		overlay.text = "package analysis.support\n" + declaration + "\n"
		var wrong_arguments := 'note = "wrong", count = 7' if reordered_arguments else '"wrong"'
		if local_references:
			wrong_arguments = "note = actualLabel, count = actualNumber"
		elif wide_literals:
			wrong_arguments = "note = 2.5, count = 1.25f" if floating_literals else "note = false, count = 7L"
		if signed_literals:
			wrong_arguments = "note = +7L, count = -1.25f"
		if character_literals:
			wrong_arguments = "note = \"wrong\", count = 'a'"
		if contextual_integrals:
			wrong_arguments = "note = \"wrong\", count = 7"
		if default_arguments:
			wrong_arguments = "note = 7"
		if vararg_arguments:
			wrong_arguments = "note = 7"
		if vararg_arrays:
			wrong_arguments = "values = emptyArray<Any>()" if array_element == "String" else "note = items"
		if ordinary_many:
			wrong_arguments = 'flag = "invalid", label = "overlay", count = 7L'
		if nullable_literal:
			wrong_arguments = 'count = "invalid", label = "overlay"'
		if vararg_empty:
			active.text = source.replace("standaloneAcross()", "standaloneAcross(" + wrong_arguments + ")")
		else:
			active.text = source.replace("(" + positional + ")", "(" + wrong_arguments + ")")
		_analysis_cross_click(active, "standaloneAcross")
		var wrong_refused := not await _until_ms(func():
			return scripts.get_current_script().resource_path != active_path
		, deadline)
		_check(wrong_refused, "invalid arguments selected an overload")
		var null_refusals := []
		if nullable_literal:
			var refused_declarations := [
				"fun standaloneAcross(count: Int, label: String): Int = count",
				declaration + "\nfun standaloneAcross(count: String?, label: String): Int = 0",
			]
			for refused_declaration in refused_declarations:
				overlay.text = "package analysis.support\n" + refused_declaration + "\n"
				active.text = source
				_analysis_cross_click(active, "standaloneAcross")
				null_refusals.append(not await _until_ms(func():
					return scripts.get_current_script().resource_path != active_path
				, deadline))
				get_editor_interface().edit_script(load(active_path), 1, 0, false)
				await _frames(10)
			_check(null_refusals == [true, true], "null selected a nonnullable or ambiguous overload")
		if local_references:
			print("KOTLIN_ANALYSIS_LOCAL_LOOKUP val_overlay=", overlay_jump, " val_indexed=", indexed_jump,
				" mutable_fallback=", mutable_fallback, " wrong_name_refused=", wrong_refused)
		elif aliased:
			print("KOTLIN_ANALYSIS_ALIAS_LOOKUP overlay_alias=", overlay_jump, " reordered_indexed_alias=", indexed_jump,
				" collision_fallback=", collision_fallback, " wrong_name_refused=", wrong_refused)
		elif vararg_arrays:
			var marker := "KOTLIN_ANALYSIS_VARARG_ARRAY_LOOKUP"
			if array_element != "Int":
				marker = "KOTLIN_ANALYSIS_VARARG_" + array_element.to_upper() + "_ARRAY_LOOKUP"
			print(marker, " spread_overlay=", overlay_jump, " named_tail_indexed=", indexed_jump,
				" typed_named_overlay=", wide_controls[0], " mutable_fallback=", wide_controls[1],
				" direct_spread=", wide_controls[2], " invalid_initializer_fallback=", wide_controls[3],
				" direct_named=", wide_controls[4], " direct_named_spread=", wide_controls[5],
				" empty_direct_spread=", wide_controls[6],
				" empty_generic_named=", wide_controls[7] if array_element == "String" else "n/a",
				" invalid_arguments_refused=", wrong_refused)
		elif nullable_literal:
			print("KOTLIN_ANALYSIS_NULLABLE_LOOKUP literal_overlay=", overlay_jump,
				" reordered_indexed=", indexed_jump, " typed_null_local=", wide_controls[0],
				" computed_fallback=", wide_controls[1], " wrong_type_refused=", wrong_refused,
				" nonnullable_refused=", null_refusals[0], " ambiguous_refused=", null_refusals[1])
		elif ordinary_many:
			print("KOTLIN_ANALYSIS_MANY_LOOKUP positional_overlay=", overlay_jump,
				" reordered_indexed=", indexed_jump, " local_vals=", wide_controls[0],
				" computed_fallback=", wide_controls[1], " reordered_default=", wide_controls[2],
				" wrong_type_refused=", wrong_refused)
		elif vararg_wide:
			print("KOTLIN_ANALYSIS_VARARG_WIDE_LOOKUP positional_overlay=", overlay_jump, " named_tail_indexed=", indexed_jump,
				" local_vals=", wide_controls[0], " computed_fallback=", wide_controls[1],
				" spread_fallback=", wide_controls[2], " ceiling_fallback=", wide_controls[3],
				" wrong_name_refused=", wrong_refused)
		elif vararg_empty:
			print("KOTLIN_ANALYSIS_VARARG_EMPTY_LOOKUP omitted_overlay=", overlay_jump, " omitted_indexed=", indexed_jump,
				" named_array_fallback=", wide_controls[0], " element_and_default=", wide_controls[1],
				" spread_fallback=", wide_controls[2], " wrong_name_refused=", wrong_refused)
		elif vararg_arguments:
			print("KOTLIN_ANALYSIS_VARARG_LOOKUP positional_overlay=", overlay_jump, " named_tail_indexed=", indexed_jump,
				" local_vals=", wide_controls[0], " computed_fallback=", wide_controls[1],
				" spread_fallback=", wide_controls[2], " wrong_name_refused=", wrong_refused)
		elif package_qualified:
			print("KOTLIN_ANALYSIS_QUALIFIED_LOOKUP package_overlay=", overlay_jump, " package_indexed=", indexed_jump,
				" local_vals=", wide_controls[0], " computed_fallback=", wide_controls[1],
				" qualified_noargs=", wide_controls[2], " wrong_name_refused=", wrong_refused)
		elif default_arguments:
			print("KOTLIN_ANALYSIS_DEFAULT_LOOKUP omitted_tail_overlay=", overlay_jump, " omitted_first_named_indexed=", indexed_jump,
				" local_vals=", wide_controls[0], " computed_fallback=", wide_controls[1],
				" noargs_defaults=", wide_controls[2], " wrong_name_refused=", wrong_refused)
		elif contextual_integrals:
			print("KOTLIN_ANALYSIS_INTEGRAL_LOOKUP contextual_long_overlay=", overlay_jump, " named_short_byte_indexed=", indexed_jump,
				" typed_local_vals=", wide_controls[0], " computed_fallback=", wide_controls[1], " wrong_name_refused=", wrong_refused)
		elif character_literals:
			print("KOTLIN_ANALYSIS_CHARACTER_LOOKUP positional_overlay=", overlay_jump, " reordered_indexed=", indexed_jump,
				" escaped_local_vals=", wide_controls[0], " computed_fallback=", wide_controls[1],
				" malformed_fallback=", wide_controls[2], " wrong_name_refused=", wrong_refused)
		elif signed_literals:
			print("KOTLIN_ANALYSIS_SIGNED_LOOKUP positional_overlay=", overlay_jump, " reordered_indexed=", indexed_jump,
				" local_vals=", wide_controls[0], " computed_fallback=", wide_controls[1], " wrong_name_refused=", wrong_refused)
		elif floating_literals:
			print("KOTLIN_ANALYSIS_FLOATING_LOOKUP positional_overlay=", overlay_jump, " reordered_indexed=", indexed_jump,
				" local_vals=", wide_controls[0], " mutable_fallback=", wide_controls[1], " wrong_name_refused=", wrong_refused)
		elif wide_literals:
			print("KOTLIN_ANALYSIS_PRIMITIVE_LOOKUP positional_overlay=", overlay_jump, " reordered_indexed=", indexed_jump,
				" local_vals=", wide_controls[0], " unsuffixed_lookup=", wide_controls[1], " wrong_name_refused=", wrong_refused)
		elif reordered_arguments:
			print("KOTLIN_ANALYSIS_NAMED_LOOKUP positional_overlay=", overlay_jump, " reordered_indexed=", indexed_jump,
				" wrong_name_refused=", wrong_refused)
		else:
			print("KOTLIN_ANALYSIS_ARGUMENT_LOOKUP int_overlay=", overlay_jump, " string_indexed=", indexed_jump,
				" wrong_refused=", wrong_refused)
	var disk_unchanged := FileAccess.get_file_as_string(active_path) == active_disk and FileAccess.get_file_as_string(overlay_path) == overlay_disk
	_check(overlay_jump and revised_overlay and indexed_jump, "cross-file Analysis API lookup missed an exact source line")
	_check(stale_refused and ambiguous_refused and disk_unchanged, "cross-file Analysis API lookup accepted stale or ambiguous source")
	print("KOTLIN_ANALYSIS_CROSS_LOOKUP overlay=", overlay_jump, " revised_overlay=", revised_overlay,
		" indexed=", indexed_jump, " stale_refused=", stale_refused, " ambiguous_refused=", ambiguous_refused,
		" disk_unchanged=", disk_unchanged)
	active.set_caret_line(0, false)
	active.text = original
	active.tag_saved_version()
	overlay.set_caret_line(0, false)
	overlay.text = overlay_original
	overlay.tag_saved_version()
	for path in [active_path, overlay_path]:
		_check(scripts.close_file(path) == OK, "could not close Analysis API probe tab " + path)
	await _frames(3)
	get_tree().quit(failures)

func _analysis_cross_click(editor: CodeEdit, symbol: String, row := 2) -> void:
	editor.symbol_lookup.emit(symbol, row, editor.get_line(row).find(symbol) + 1)

func _kotlin_analysis_lookup() -> void:
	# The headless probe drives symbol selection; the minimap only draws the editor viewport.
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var path := "res://scripts/debug_store.kt"
	get_editor_interface().edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := get_editor_interface().get_script_editor().get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "standalone Analysis API CodeEdit unavailable")
	if editor != null:
		var disk := FileAccess.get_file_as_string(path)
		var original := editor.text
		var local := """package test.project
fun inspect(): Int {
    fun standaloneJump(): Int = 17
    val prefix = "🎮"; return standaloneJump()
}
"""
		var local_jump := await _analysis_probe_lookup(editor, local, "standaloneJump", 3, 2)
		var local_cases := [
			["fun standaloneJump(count: Int, label: String, flag: Boolean = true): Int = count",
			 'standaloneJump(label = "local", count = 7)'],
			["fun standaloneJump(count: Int?, label: String): Int = count ?: 0",
			 'standaloneJump(null, "local")'],
			["fun standaloneJump(vararg values: Int): Int = values.sum()",
			 "standaloneJump(*intArrayOf(7, 8))"],
		]
		var local_arguments := []
		for sample in local_cases:
			var local_source := "package test.project\n"
			local_source += "fun standaloneJump(count: Boolean, label: Int): Int = label\n"
			local_source += "fun inspect(): Int {\n    " + str(sample[0]) + "\n"
			local_source += "    return " + str(sample[1]) + "\n}\n"
			local_arguments.append(await _analysis_probe_lookup(editor, local_source, "standaloneJump", 4, 3))
		_check(local_arguments == [true, true, true], "local argument lookup missed the applicable declaration")
		var nonlocal := """package test.project
fun standaloneOutside(): Int = 23
fun inspect(): Int = standaloneOutside()
"""
		var nonlocal_jump := await _analysis_probe_lookup(editor, nonlocal, "standaloneOutside", 2, 1)
		var ambiguous := """package test.project
fun inspect(): Int {
    fun standaloneConflict(): Int = 31
    fun standaloneConflict(): Int = 37
    return standaloneConflict()
}
"""
		editor.set_caret_line(0, false)
		editor.text = ambiguous
		var column := editor.get_line(4).find("standaloneConflict") + 1
		editor.symbol_lookup.emit("standaloneConflict", 4, column)
		var host_deadline := 31000 if OS.get_environment("GODOT_KOTLIN_COMPLETION_LARGE_INDEX") == "1" else 21000
		var ambiguous_unchanged := not await _until_ms(func(): return editor.get_caret_line() != 0, host_deadline)
		var disk_unchanged := FileAccess.get_file_as_string(path) == disk
		_check(local_jump, "standalone same-buffer lookup did not land at the local declaration")
		_check(nonlocal_jump, "standalone refusal did not fall back to the nonlocal declaration")
		_check(ambiguous_unchanged and disk_unchanged, "ambiguous lookup moved the caret or saved the buffer")
		print("KOTLIN_ANALYSIS_CODEEDIT_ARGUMENTS defaults=", local_arguments[0],
			" nullable=", local_arguments[1], " spread=", local_arguments[2])
		print("KOTLIN_ANALYSIS_CODEEDIT_RESULT local_jump=", local_jump, " nonlocal_jump=", nonlocal_jump,
			" ambiguous_unchanged=", ambiguous_unchanged, " disk_unchanged=", disk_unchanged)
		await _frames(3)
		editor.text = original
		editor.tag_saved_version()
		_check(get_editor_interface().get_script_editor().close_file(path) == OK, "could not close local Analysis API probe tab")
	await _frames(3)
	get_tree().quit(failures)

func _analysis_arity_bounds() -> void:
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := get_editor_interface().get_script_editor()
	var path := "res://scripts/debug_store.kt"
	get_editor_interface().edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "arity boundary CodeEdit unavailable")
	if editor != null:
		var original := editor.text
		var disk := FileAccess.get_file_as_string(path)
		var count := OS.get_environment("GODOT_KOTLIN_ANALYSIS_ARITY").to_int()
		var parameters: Array[String] = []
		var arguments: Array[String] = []
		for index in count:
			parameters.append("arg%d: Int" % index)
			arguments.append(str(index))
		var source := "package test.project\nfun inspect(): Int {\n"
		source += "    fun standaloneArity(" + ", ".join(parameters) + "): Int = 23\n"
		source += "    return standaloneArity(" + ", ".join(arguments) + ")\n}\n"
		var jumped := await _analysis_probe_lookup(editor, source, "standaloneArity", 3, 2)
		var unchanged := editor.text == source and FileAccess.get_file_as_string(path) == disk
		# Above the standalone Analysis API ceiling, the normal FIR resolver remains available.
		_check(jumped, "arity " + str(count) + ": lookup did not reach the selected declaration")
		_check(unchanged, "arity lookup changed the unsaved buffer or source file")
		print("KOTLIN_ANALYSIS_ARITY count=", count, " jumped=", jumped, " unchanged=", unchanged)
		editor.set_caret_line(0, false)
		editor.set_v_scroll(0)
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK, "could not close arity boundary tab")
	await _frames(3)
	print("KOTLIN_ANALYSIS_ARITY_RESULT failures=", failures)
	get_tree().quit(failures)

func _analysis_probe_lookup(editor: CodeEdit, source: String, symbol: String, row: int, expected_row: int) -> bool:
	editor.set_caret_line(0, false)
	editor.text = source
	editor.symbol_lookup.emit(symbol, row, editor.get_line(row).find(symbol) + 1)
	return await _until_ms(func(): return editor.get_caret_line() == expected_row, 18000)

func _kotlin_binary_alias_chain() -> void:
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "closed alias chain requires headless Kotlin CodeEdit")
	if editor != null:
		var original := editor.text
		var base := EditorInterface.get_base_control()
		var mismatch := OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE_FOCUS") == "mismatch"
		var cases := [
			["ChainedListAnchor", "class ChainedListAnchor(val items: ChainedRoot = emptyList())"],
			["ChainedMapAnchor", "class ChainedMapAnchor(val map: ChainedMap = emptyMap())"],
			["ChainedCallbackAnchor", "class ChainedCallbackAnchor(val selector: ChainedSelector = { it.size })"],
		]
		if OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kbinaryparameterizedalias":
			cases = [
				["GenericItemsAnchor", "class GenericItemsAnchor(val items: GenericItems<AnchorInput> = emptyList())"],
				["GenericIndexAnchor", "class GenericIndexAnchor(val index: GenericIndex<String, AnchorInput> = emptyMap())"],
				["GenericSelectorAnchor", "class GenericSelectorAnchor(val selector: GenericSelector<AnchorInput> = { it.size })"],
			]
			if not mismatch:
				cases.append(["ChainedListAnchor", "class ChainedListAnchor(val items: ChainedRoot = emptyList())"])
		if not mismatch:
			cases.append(["ClosedListAliasAnchor", "class ClosedListAliasAnchor(val objects: ClosedListInput = emptyList())"])
			cases.append(["ClosedCallbackAliasAnchor", "class ClosedCallbackAliasAnchor(val render: ClosedCallbackInput = { it.size })"])
		for fixture in cases:
			var symbol: String = fixture[0]
			var source := "package test.project\nimport p5233.external.%s\nval inspect = %s()\n" % [symbol, symbol]
			editor.text = source
			var column := editor.get_line(2).find(symbol) + 1
			var passed := false
			if mismatch:
				passed = await _p5295_lookup_refused(editor, base, symbol, 2, column)
			else:
				editor.set_caret_line(0, false)
				editor.symbol_lookup.emit(symbol, 2, column)
				passed = await _until_ms(func():
					var popup := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
					if popup == null or not popup.visible or popup.title != "library/external/attached/p5233/External.kt":
						return false
					var code := popup.get_node_or_null("KotlinSourceCode") as CodeEdit
					return code != null and not code.editable and code.get_line(code.get_caret_line()).strip_edges() == fixture[1]
				, 21000)
				var popup := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
				if popup != null:
					popup.hide()
			passed = passed and editor.text == source and editor.get_caret_line() == 0
			print("KOTLIN_BINARY_ALIAS_CHAIN case=", symbol, " mismatch=", mismatch, " passed=", passed)
			_check(passed, "closed typealias chain picked an unexpected attachment target for " + symbol)
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK and FileAccess.get_file_as_string(path) == disk,
			"closed alias chain preview changed the original source")
	await _frames(3)
	print("KOTLIN_BINARY_ALIAS_CHAIN_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_binary_references() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "binary reference lookup requires headless Kotlin CodeEdit")
	if editor != null:
		var original := editor.text
		var base := EditorInterface.get_base_control()
		var cases := [
			["function_alias", "import p5233.external.`object` as SourceFunction",
				"val inspect: (String, String) -> String = String::SourceFunction", "SourceFunction",
				["fun String.", "`object`(", "value: String,"]],
			["property_alias", "import p5233.external.p5249BinaryExtension as SourceProperty",
				"val inspect = String::SourceProperty", "SourceProperty", ["var String.p5249BinaryExtension: Int"]],
			["bare_sibling_alias", "import p5233.external.BareSiblingAliasAnchor",
				"val inspect = BareSiblingAliasAnchor()", "BareSiblingAliasAnchor",
				["class BareSiblingAliasAnchor(val input: BareSiblingInput? = null)"]],
			["plain_sibling_alias_target", "import p5233.external.PlainTargetAliasAnchor",
				"val inspect = PlainTargetAliasAnchor()", "PlainTargetAliasAnchor",
				["class PlainTargetAliasAnchor(val input: PlainSiblingInput? = null)"]],
			["local_alias_with_sibling_witness", "import p5233.external.CrossPackageAliasAnchor",
				"val inspect = CrossPackageAliasAnchor()", "CrossPackageAliasAnchor",
				["class CrossPackageAliasAnchor(val input: CrossPackageInput? = null)"]],
			["closed_list_alias", "import p5233.external.ClosedListAliasAnchor",
				"val inspect = ClosedListAliasAnchor()", "ClosedListAliasAnchor",
				["class ClosedListAliasAnchor(val objects: ClosedListInput = emptyList())"]],
			["closed_callback_alias", "import p5233.external.ClosedCallbackAliasAnchor",
				"val inspect = ClosedCallbackAliasAnchor { it.size }", "ClosedCallbackAliasAnchor",
				["class ClosedCallbackAliasAnchor(val render: ClosedCallbackInput = { it.size })"]],
			["nullable_alias_chain", "import p5233.external.NullableAliasAnchor",
				"val inspect = NullableAliasAnchor()", "NullableAliasAnchor",
				["class NullableAliasAnchor(val input: NullableOwnerInput? = null)"]],
			["nested_sibling_alias_list", "import p5233.external.NestedTypesAliasAnchor",
				"val inspect = NestedTypesAliasAnchor()", "NestedTypesAliasAnchor",
				["constructor(items: List<PlainSiblingInput?> = emptyList()) { require(items.size >= 0) }"]],
			["nested_sibling_alias_callback", "import p5233.external.NestedTypesAliasAnchor",
				"val inspect = NestedTypesAliasAnchor { it.size }", "NestedTypesAliasAnchor",
				["constructor(select: (List<PlainSiblingInput?>) -> Int) { require(select(emptyList()) >= 0) }"]],
			["imported_sibling_alias_target", "import p5233.external.ImportedTargetAliasAnchor",
				"val inspect = ImportedTargetAliasAnchor()", "ImportedTargetAliasAnchor",
				["class ImportedTargetAliasAnchor(val input: ImportedInput? = null)"]],
			["default_shadow_alias_target", "import p5233.external.DefaultShadowAliasAnchor",
				"val inspect = DefaultShadowAliasAnchor()", "DefaultShadowAliasAnchor",
				["class DefaultShadowAliasAnchor(val input: DefaultShadowInput? = null)"]],
			["ambiguous", "import p5233.external.`object` as SourceFunction",
				"val inspect = String::SourceFunction", "SourceFunction", []],
		]
		for item in cases:
			var name: String = item[3]
			var body := "package test.project\n%s\n%s\n" % [item[1], item[2]]
			var expected: Array = item[4]
			editor.text = body
			editor.symbol_lookup.emit(name, 2, editor.get_line(2).find(name) + 1)
			var opened := await _until_ms(func():
				var popup := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
				return popup != null and popup.visible
			, 21000)
			var selected := false
			if opened:
				var popup := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
				var code := popup.get_node_or_null("KotlinSourceCode") as CodeEdit
				if not expected.is_empty() and code != null and not code.editable \
						and popup.title == "library/external/attached/p5233/External.kt":
					selected = true
					for index in range(expected.size()):
						selected = selected and code.get_line(code.get_caret_line() + index).strip_edges() == expected[index]
				popup.hide()
			var passed := opened == (not expected.is_empty()) and selected == opened and editor.text == body
			print("KOTLIN_BINARY_REFERENCE case=", item[0], " passed=", passed, " opened=", opened)
			_check(passed, "unexpected KLIB source target for " + item[0])

		await _kotlin_binary_reference_completion(editor)
		editor.cancel_code_completion()
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK, "failed to close the binary reference lookup tab")
		_check(FileAccess.get_file_as_string(path) == disk, "binary reference lookup touched the source file")
		await _frames(3)
	print("KOTLIN_BINARY_REFERENCE_RESULT failures=", failures)
	get_tree().quit(failures)

func _kotlin_navigation_priority() -> void:
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "navigation priority needs headless CodeEdit")
	if editor != null:
		var original := editor.text
		var phase := OS.get_environment("GODOT_KOTLIN_NAVIGATION_PRIORITY_PHASE")
		var state := OS.get_environment("GODOT_KOTLIN_NAVIGATION_PRIORITY_STATE")
		if phase == "hover":
			editor.text = """package test.project
import p5233.external.p5249BinaryExtension as OriginalProperty
val value = "original".OriginalProperty // priority-hold-hover
"""
			editor.symbol_hovered.emit("OriginalProperty", 2, editor.get_line(2).find("OriginalProperty") + 1)
		else:
			editor.text = """package test.project
val value = "original".priorityPending
"""
			editor.set_caret_line(1)
			editor.set_caret_column(editor.get_line(1).length())
			editor.request_code_completion(true)
		var held := await _until_ms(func(): return FileAccess.get_file_as_string(state) == "running", 3500)
		var active := """package test.project
import p5233.external.p5256CompoundExtension as TargetSetter
fun inspect(text: String?) {
    val original = text?.TargetSetter--
}
"""
		editor.text = active
		editor.symbol_lookup.emit("TargetSetter", 3, editor.get_line(3).find("TargetSetter") + 1)
		var base := EditorInterface.get_base_control()
		var delivered := await _until_ms(func():
			var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
			if dialog == null or not dialog.visible or dialog.title != "library/external/attached/p5233/External.kt":
				return false
			var code := dialog.get_node_or_null("KotlinSourceCode") as CodeEdit
			return code != null and not code.editable and code.get_line(code.get_caret_line()).contains(
				"set(value) { check(value >= 1) }")
		, 10000)
		var cancelled := FileAccess.get_file_as_string(state) == "cancelled"
		var buffer_same := editor.text == active and FileAccess.get_file_as_string(path) == disk
		_check(held and cancelled and delivered and buffer_same, "click did not preempt the held background compiler")
		print("KOTLIN_NAVIGATION_PRIORITY phase=", phase, " held=", held, " cancelled=", cancelled,
			" delivered=", delivered, " buffer_unchanged=", buffer_same)
		var popup := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
		if popup != null:
			popup.hide()
		editor.cancel_code_completion()
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK, "failed to close navigation priority tab")
		await _frames(3)
	print("KOTLIN_NAVIGATION_PRIORITY_RESULT failures=", failures)
	get_tree().quit(failures)

func _kotlin_binary_alias_refusal() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "binary alias refusal requires headless Kotlin CodeEdit")
	if editor != null:
		var original := editor.text
		var base := EditorInterface.get_base_control()
		editor.text = ("package test.project\nimport p5233.external.P5265PrimaryData\n"
			+ "val inspect = P5265PrimaryData(\"control\")\n")
		editor.symbol_lookup.emit("P5265PrimaryData", 2, editor.get_line(2).find("P5265PrimaryData") + 1)
		var control := await _until_ms(func():
			var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
			if dialog == null or not dialog.visible or dialog.title != "library/external/attached/p5233/External.kt":
				return false
			var code := dialog.get_node_or_null("KotlinSourceCode") as CodeEdit
			return code != null and not code.editable \
				and code.get_line(code.get_caret_line()).contains("class P5265PrimaryData")
		, 18000)
		var popup := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
		if popup != null:
			popup.hide()
		var focus := OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE_FOCUS")
		if focus == "unproven":
			editor.text = ("package test.project\nimport p5233.external.CrossPackageAliasAnchor\n"
				+ "val inspect = CrossPackageAliasAnchor()\n")
			var refused := await _p5295_lookup_refused(editor, base, "CrossPackageAliasAnchor", 2,
				editor.get_line(2).find("CrossPackageAliasAnchor") + 1)
			_check(control and refused, "accepted a source coordinate without a known alias type witness")
			print("KOTLIN_BINARY_UNPROVEN_ALIAS_REFUSAL case=", OS.get_environment("GODOT_KOTLIN_ALIAS_PROOF_CASE"),
				" control=", control, " refused=", refused)
		elif focus == "closed_type":
			var closed_refused: Array[bool] = []
			for name: String in ["ClosedListAliasAnchor", "ClosedCallbackAliasAnchor"]:
				editor.text = "package test.project\nimport p5233.external.%s\nval inspect = %s()\n" % [name, name]
				closed_refused.append(await _p5295_lookup_refused(editor, base, name, 2,
					editor.get_line(2).find(name) + 1))
			_check(control and closed_refused.all(func(refused: bool) -> bool: return refused),
				"accepted mismatched closed typealias source")
			print("KOTLIN_BINARY_CLOSED_TYPE_ALIAS_REFUSAL control=", control, " list=", closed_refused[0],
				" callback=", closed_refused[1])
		elif focus == "nullable":
			editor.text = ("package test.project\nimport p5233.external.NullableAliasAnchor\n"
				+ "val inspect = NullableAliasAnchor()\n")
			var refused := await _p5295_lookup_refused(editor, base, "NullableAliasAnchor", 2,
				editor.get_line(2).find("NullableAliasAnchor") + 1)
			_check(control and refused, "accepted a stale nullable alias chain")
			print("KOTLIN_BINARY_NULLABLE_ALIAS_REFUSAL control=", control, " refused=", refused)
		elif focus == "nested":
			var nested_refused: Array[bool] = []
			for call in ["NestedTypesAliasAnchor()", "NestedTypesAliasAnchor { it.size }"]:
				editor.text = ("package test.project\nimport p5233.external.NestedTypesAliasAnchor\n"
					+ "val inspect = " + call + "\n")
				nested_refused.append(await _p5295_lookup_refused(editor, base, "NestedTypesAliasAnchor", 2,
					editor.get_line(2).find("NestedTypesAliasAnchor") + 1))
			_check(control and nested_refused.all(func(refused: bool) -> bool: return refused),
				"accepted mismatched aliased types in a nested formal parameter")
			print("KOTLIN_BINARY_NESTED_ALIAS_REFUSAL control=", control, " list=", nested_refused[0],
				" callback=", nested_refused[1])
		else:
			editor.text = ("package test.project\nimport p5233.external.BareSiblingAliasAnchor\n"
				+ "val inspect = BareSiblingAliasAnchor()\n")
			var refused := await _p5295_lookup_refused(editor, base, "BareSiblingAliasAnchor", 2,
				editor.get_line(2).find("BareSiblingAliasAnchor") + 1)
			editor.text = ("package test.project\nimport p5233.external.PlainTargetAliasAnchor\n"
				+ "val inspect = PlainTargetAliasAnchor()\n")
			var plain_refused := await _p5295_lookup_refused(editor, base, "PlainTargetAliasAnchor", 2,
				editor.get_line(2).find("PlainTargetAliasAnchor") + 1)
			var shadow_refusals := {}
			for name: String in ["ImportedTargetAliasAnchor", "DefaultShadowAliasAnchor"]:
				editor.text = "package test.project\nimport p5233.external.%s\nval inspect = %s()\n" % [name, name]
				shadow_refusals[name] = await _p5295_lookup_refused(editor, base, name, 2,
					editor.get_line(2).find(name) + 1)
			var import_refused: bool = shadow_refusals["ImportedTargetAliasAnchor"]
			var default_refused: bool = shadow_refusals["DefaultShadowAliasAnchor"]
			_check(control and refused and plain_refused and import_refused and default_refused,
				"accepted mismatched aliased constructor source")
			print("KOTLIN_BINARY_ALIAS_REFUSAL control=", control, " same_length_sibling_mismatch_refused=", refused,
				" plain_target_mismatch_refused=", plain_refused, " imported_target_mismatch_refused=", import_refused,
				" default_shadow_mismatch_refused=", default_refused)
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK, "failed to close the binary alias lookup tab")
		_check(FileAccess.get_file_as_string(path) == disk, "binary alias lookup touched the source file")
		await _frames(3)
	print("KOTLIN_BINARY_ALIAS_REFUSAL_RESULT failures=", failures)
	get_tree().quit(failures)

func _kotlin_binary_reference_completion(editor: CodeEdit) -> void:
	var cases := [
		["imported_member", "import p5233.external.P5247BinaryModel",
			"val probe = P5247BinaryModel()::p5247BinaryMem", "p5247BinaryMem", ["p5247BinaryMember"]],
		["star_property", "import p5233.external.*",
			"val probe = String::p5249BinaryExt", "p5249BinaryExt", ["p5249BinaryExtension"]],
		["expected_type", "import p5233.external.*",
			"val probe: (String, String) -> Int = String::p5233ReferenceFormat",
			"p5233ReferenceFormat", ["p5233ReferenceFormatText"]],
		["explicit_alias", "import p5233.external.`object` as SourceFunction",
			"val probe: (String, String) -> String = String::SourceFun", "SourceFun", ["SourceFunction"]],
	]
	for item in cases:
		var body := "package test.project\n%s\n%s\n" % [item[1], item[2]]
		var exact := await _await_compiler_options(editor, body, 2, item[3], item[4])
		var passed := exact and editor.text == body
		print("KOTLIN_BINARY_REFERENCE_COMPLETION case=", item[0], " passed=", passed)
		_check(passed, "unexpected KLIB completion for " + item[0])

func _kotlin_bare_expression_completion() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "bare expression completion requires headless Kotlin CodeEdit")
	if editor != null:
		var original := editor.text
		var local_source := """package test.project
fun render(seedChoice: String): String {
    val liveChoice = seedChoice.trim()
    return liveCh
}
"""
		var local := await _await_compiler_options(editor, local_source, 3, "liveCh", ["liveChoice"])
		_check(local and editor.text == local_source, "completion did not include the unsaved local expression")
		var argument_source := """package test.project
val transform: (String) -> Int = {
    lambdaInput ->
    val selected: String = lambdaIn
    selected.length
}
"""
		var parameter := await _await_compiler_options(editor, argument_source, 3, "lambdaIn", ["lambdaInput"])
		_check(parameter and editor.text == argument_source, "completion did not include the lambda parameter")
		var scope_source := """package test.project
fun other(): String { val scopeInvisible = "no"; return scopeInvisible }
fun inspect(seed: String): String {
    val scopeShadowed = seed
    return run {
        val scopeShadowed = 42
        val scopeLive = seed
        val chosen: String = scope
        chosen
    }
}
"""
		var scoped := await _await_compiler_options(editor, scope_source, 7, "scope", ["scopeLive"])
		_check(scoped and editor.text == scope_source, "a hidden or incompatible declaration was offered")
		var revised_source := scope_source.replace("val scopeLive =", "val scopeRevised =")
		var revised := await _await_compiler_options(editor, revised_source, 7, "scope", ["scopeRevised"])
		_check(revised and editor.text == revised_source, "completion returned an outdated local declaration")
		var imported_source := """package test.project
import sdk.editor.values.importedChoice as sharedText
import sdk.editor.values.wrongValue as sharedNumber
fun inspect(): String = shared
"""
		var imported := await _await_compiler_options(editor, imported_source, 3, "shared", ["sharedText"])
		_check(imported and editor.text == imported_source, "imported value completion ignored the expected type")
		var enum_source := """package test.project
import sdk.editor.values.ImportedStatus
import sdk.editor.values.ImportedStatus.READY as activeState
fun inspect(): ImportedStatus = activeSt
"""
		var imported_enum := await _await_compiler_options(editor, enum_source, 3, "activeSt", ["activeState"])
		_check(imported_enum and editor.text == enum_source, "completion did not include the imported enum entry")
		editor.cancel_code_completion()
		editor.text = enum_source.replace("= activeSt", "= activeState")
		editor.set_caret_line(0, false)
		editor.symbol_hovered.emit("activeState", 3, editor.get_line(3).find("activeState") + 1)
		var enum_hover := await _until_ms(func():
			var panel := editor.get_node_or_null("KotlinSymbolTooltip")
			if panel == null or panel.get_child_count() != 1:
				return false
			var label := panel.get_child(0) as Label
			return (label != null and label.text.contains("enum class ImportedStatus { READY }")
				and label.text.ends_with("res://scripts/BareImportedValues.kt:5") and editor.get_caret_line() == 0)
		, 18000)
		editor.text = enum_source
		var hover_cleared := await _until_ms(func(): return not editor.has_node("KotlinSymbolTooltip"), 2000)
		_check(enum_hover and hover_cleared, "imported enum entry hover was missing or not invalidated")
		var over_budget := """package test.project
fun inspect(): Int {
    val budgetA = 1
    val budgetB = 2
    val budgetC = 3
    val budgetD = 4
    val budgetE = 5
    return budget
}
"""
		editor.cancel_code_completion()
		editor.text = over_budget
		editor.set_caret_line(7)
		editor.set_caret_column(editor.get_line(7).length())
		editor.request_code_completion(true)
		var excess := await _until_ms(func(): return not editor.get_code_completion_options().is_empty(), 21000)
		_check(not excess and editor.text == over_budget, "overflow completion offered unproved candidates")
		print("KOTLIN_BARE_EXPRESSION_COMPLETION local=", local, " lambda_parameter=", parameter,
			" scoped_expected_type=", scoped, " unsaved_revised=", revised, " excess_refused=", not excess,
			" imported_value=", imported, " imported_enum=", imported_enum, " enum_hover=", enum_hover,
			" hover_cleared=", hover_cleared)
		editor.cancel_code_completion()
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK, "failed to close bare completion tab")
		_check(FileAccess.get_file_as_string(path) == disk, "bare completion touched the source file")
		await _frames(3)
	print("KOTLIN_BARE_EXPRESSION_COMPLETION_RESULT failures=", failures)
	get_tree().quit(failures)

func _kotlin_indexed_constructor_aliases() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "constructor alias completion requires CodeEdit")
	if editor != null:
		var original := editor.text
		var base := EditorInterface.get_base_control()
		var local := "package test.project\nval reference: (String) -> Any = ::AgendaText\n"
		var imported := "package test.project\nimport model.refs.PanelAlias as ScreenChoice\nval reference: (String) -> Any = ::ScreenChoice\n"
		for row in [
			["local", local, 1, "AgendaText", "AgendaTe", "ConstructorAliases.kt", 4],
			["renamed", imported, 2, "ScreenChoice", "ScreenCh", "ExternalConstructorAliases.kt", 4],
		]:
			var partial := String(row[1]).replace("::" + str(row[3]), "::" + str(row[4]))
			var completed := await _await_compiler_options(editor, partial, row[2], row[4], [row[3]], 12500)
			if completed:
				editor.set_code_completion_selected_index(0)
				editor.confirm_code_completion(true)
				completed = editor.text == row[1]
			editor.cancel_code_completion()
			var exact := await _analysis_source_preview(editor, base, row[1], row[6], row[3], row[5], row[2])
			print("KOTLIN_INDEXED_CONSTRUCTOR_ALIAS case=", row[0], " completion=", completed, " exact=", exact)
			_check(completed and exact, "constructor alias reference failed for " + row[0])
		var ordinary := "package test.project\nval reference: (String) -> Any = ::IndexedCard\n"
		var unchanged := await _analysis_source_preview(editor, base, ordinary, 1, "IndexedCard", "ConstructorAliases.kt", 1)
		print("KOTLIN_INDEXED_CONSTRUCTOR_ALIAS ordinary_constructor=", unchanged)
		_check(unchanged, "ordinary constructor reference no longer opens its source")
		editor.text = "package test.project\nval reference = ::AgendaText\n"
		var refused := await _p5295_lookup_refused(editor, base, "AgendaText", 1, editor.get_line(1).find("AgendaText") + 1)
		print("KOTLIN_INDEXED_CONSTRUCTOR_ALIAS ambiguous_refused=", refused)
		_check(refused, "ambiguous constructor reference selected one overload")
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK and FileAccess.get_file_as_string(path) == disk,
			"constructor alias reference changed the saved file")
	await _frames(3)
	print("KOTLIN_INDEXED_CONSTRUCTOR_ALIAS_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_indexed_nested_singletons() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "nested singleton completion requires CodeEdit")
	if editor != null:
		var original := editor.text
		var rows := [
			["direct", "package test.project\nimport model.nodes.Mode\nimport model.nodes.Panel.Display\nimport model.nodes.Panel.DisplayWrong\nimport model.nodes.Panel.DisplayClass\nfun inspect(): Mode =\n    Disp\n",
				6, "Disp", ["Display"]],
			["alias", "package test.project\nimport model.nodes.Mode\nimport model.nodes.Panel.Disabled as SceneDisabled\nfun inspect(): Mode =\n    SceneDis\n",
				4, "SceneDis", ["SceneDisabled"]],
			["top_level_control", "package test.project\nimport model.nodes.Mode\nimport model.nodes.KnownDisplay\nfun inspect(): Mode =\n    KnownD\n",
				4, "KnownD", ["KnownDisplay"]],
		]
		for row in rows:
			var passed := await _await_compiler_options(editor, row[1], row[2], row[3], row[4], 12500)
			passed = passed and editor.text == row[1]
			print("KOTLIN_INDEXED_NESTED_SINGLETON case=", row[0], " passed=", passed)
			_check(passed, "indexed nested singleton completion failed for " + row[0])
			if passed and row[0] == "alias":
				editor.set_code_completion_selected_index(0)
				editor.confirm_code_completion(true)
				var inserted: bool = editor.text == String(row[1]).replace("    SceneDis\n", "    SceneDisabled\n")
				print("KOTLIN_INDEXED_NESTED_SINGLETON alias_inserted=", inserted)
				_check(inserted, "nested singleton completion changed the import or original expression")
		editor.cancel_code_completion()
		var base := EditorInterface.get_base_control()
		var lookup_rows := [
			["direct", "package test.project\nimport model.nodes.Mode\nimport model.nodes.Panel.Display\nfun inspect(): Mode = Display\n",
				4, "Display", 3],
			["alias", "package test.project\nimport model.nodes.Mode\nimport model.nodes.Panel.Disabled as SceneDisabled\nfun inspect(): Mode = SceneDisabled\n",
				5, "SceneDisabled", 3],
			["qualified", "package test.project\nimport model.nodes.Mode\nfun inspect(): Mode = model.nodes.Panel.Display\n",
				4, "Display", 2],
		]
		for row in lookup_rows:
			var exact := await _analysis_source_preview(editor, base, row[1], row[2], row[3], "NestedSingletons.kt", row[4])
			print("KOTLIN_INDEXED_NESTED_SINGLETON_LOOKUP case=", row[0], " exact=", exact)
			_check(exact, "singleton value did not preview its exact source declaration: " + row[0])
		editor.text = "package test.project\nimport model.nodes.Panel.Display\nfun inspect(): String = Display\n"
		var wrong_type := await _p5295_lookup_refused(editor, base, "Display", 2, editor.get_line(2).find("Display") + 1)
		print("KOTLIN_INDEXED_NESTED_SINGLETON_LOOKUP incompatible_refused=", wrong_type)
		_check(wrong_type, "incompatible singleton value was allowed to navigate")
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK and FileAccess.get_file_as_string(path) == disk,
			"nested singleton completion changed the saved file")
	await _frames(3)
	print("KOTLIN_INDEXED_NESTED_SINGLETON_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_qualified_package_calls() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "qualified package calls require CodeEdit")
	if editor != null:
		var original := editor.text
		var cases := [
			["int", "package test.project\nfun inspect(): String = editor.assets.zoneLo(7)\n", 1, "zoneLo", "zoneLookup"],
			["string", 'package test.project\nfun inspect(): String = editor.assets.zoneLo(text = "yes")\n', 1, "zoneLo", "zoneLocal"],
			["value", "package test.project\nfun inspect(): String = editor.assets.zoneCa\n", 1, "zoneCa", "zoneCaption"],
			["empty_call", "package test.project\nfun inspect(): String = editor.assets.areaTi()\n", 1, "areaTi", "areaTitle"],
		]
		for fixture in cases:
			var source: String = fixture[1]
			var expected := source.replace(fixture[3], fixture[4])
			var passed := true
			for replace in [true, false]:
				var completed := await _await_compiler_options(editor, source, fixture[2], fixture[3], [fixture[4]], 10000)
				if completed:
					editor.set_code_completion_selected_index(0)
					editor.confirm_code_completion(replace)
					completed = editor.text == expected
					if completed:
						editor.undo()
						completed = editor.text == source
				editor.cancel_code_completion()
				passed = completed and passed
			print("KOTLIN_QUALIFIED_PACKAGE_CALL case=", fixture[0], " preserved=", passed)
			_check(passed, "qualified package call did not offer the compiler-resolved declaration")
		var source := """package test.project
class LocalAssets { fun zoneLocal(id: Int): String = id.toString() }
class LocalEditor(val assets: LocalAssets)
val editor = LocalEditor(LocalAssets())
fun inspect(): String = editor.assets.zoneLo(7)
"""
		var shadow := await _await_compiler_options(editor, source, 4, "zoneLo", ["zoneLocal"], 10000)
		_check(shadow and editor.text == source, "package completion changed a resolved member receiver")
		var refused := true
		for fixture in [
			["package test.project\nfun inspect(): String = editor.assets.zoneLo(true)\n", "zoneLo"],
			["package test.project\nfun inspect(): String = editor.assets.areaTi\n", "areaTi"],
			["package test.project\nfun inspect(): String = editor.assets.zoneCa()\n", "zoneCa"],
		]:
			editor.cancel_code_completion()
			editor.text = fixture[0]
			editor.set_caret_line(1)
			editor.set_caret_column(editor.get_line(1).find(fixture[1]) + str(fixture[1]).length())
			editor.request_code_completion(true)
			var offered := await _until_ms(func(): return not editor.get_code_completion_options().is_empty(), 6000)
			refused = refused and not offered and editor.text == fixture[0]
		print("KOTLIN_QUALIFIED_PACKAGE_CALL shadow=", shadow, " refused=", refused)
		_check(refused, "qualified package completion accepted a wrong type or missing call syntax")
		editor.cancel_code_completion()
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK and FileAccess.get_file_as_string(path) == disk,
			"qualified package completion changed the saved file")
	await _frames(3)
	print("KOTLIN_QUALIFIED_PACKAGE_CALL_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_indexed_bare_packages() -> void:
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "indexed package completion requires CodeEdit")
	if editor != null:
		var original := editor.text
		var rows := [
			["same_package", "package test.project\nfun inspect(): String = group\n", 1, "group", ["groupTitle"]],
			["wildcard", "package test.project\nimport editor.assets.*\nfun inspect(): String = zone\n", 2, "zone", ["zoneName"]],
			["existing_arguments", 'package test.project\nfun inspect(): String = siblingF("name")\n', 1, "siblingF", ["siblingFind"]],
			["same_package_constructor", "package test.project\nfun inspect(): StageCabin =\n    StageCa(7)\n", 2, "StageCa",
				["StageCabin", "StageCaptain"]],
			["wildcard_secondary_constructor", "package test.project\nimport editor.assets.*\nfun inspect(): TownTower =\n    TownTo(4)\n",
				3, "TownTo", ["TownTower"]],
			["explicit_type_arguments",
				'package test.project\nfun inspect(): StageGeneric<String> =\n    StageGe<String>("name")\n', 2, "StageGe",
				["StageGeneric"]],
			["same_package_singleton", "package test.project\nfun inspect(): TerrainRole =\n    TerrainCa\n",
				2, "TerrainCa", ["TerrainCache"]],
			["wildcard_data_object", "package test.project\nimport editor.assets.*\nfun inspect(): RouteRole =\n    RouteB\n",
				3, "RouteB", ["RouteBeacon"]],
			["same_package_extension_property", "package test.project\nfun Shelf.inspect(): String =\n    shelfCa\n",
				2, "shelfCa", ["shelfCaption"]],
			["wildcard_generic_extension_property",
				"package test.project\nimport editor.assets.*\nfun List<String>?.inspect(): Int =\n    wardL\n",
				3, "wardL", ["wardLimit"]],
			["unbound_extension_property_reference",
				"package test.project\nfun inspect(): (Shelf) -> String =\n    Shelf::shelfCa\n",
				2, "shelfCa", ["shelfCaption"]],
			["bound_generic_extension_property_reference",
				"package test.project\nimport editor.assets.*\nfun inspect(values: List<String>?): () -> Int =\n    values::wardL\n",
				3, "wardL", ["wardLimit"]],
			["same_package_function_receiver_property",
				"package test.project\nfun ((Int) -> String).inspect(): Int =\n    renderC\n",
				2, "renderC", ["renderCount"]],
			["wildcard_function_receiver_reference",
				"package test.project\nimport editor.assets.*\nfun inspect(transform: (Int) -> String): (Int) -> Int =\n    transform::stampT\n",
				3, "stampT", ["stampText"]],
			["local_and_indexed", 'package test.project\nfun inspect(): String {\n    val groupLocal = "local"\n    return group\n}\n',
				3, "group", ["groupLocal", "groupTitle"]],
		]
		for row in rows:
			var exact := await _await_compiler_options(editor, row[1], row[2], row[3], row[4], 12500)
			var passed: bool = exact and editor.text == row[1]
			print("KOTLIN_INDEXED_BARE_PACKAGE case=", row[0], " passed=", passed)
			_check(passed, "indexed Kotlin bare completion failed for " + row[0])
			if passed and row[0] == "wildcard_function_receiver_reference":
				editor.set_code_completion_selected_index(0)
				editor.confirm_code_completion(true)
				var function_receiver_inserted: bool = editor.text == String(row[1]).replace("::stampT\n", "::stampText\n")
				print("KOTLIN_INDEXED_BARE_PACKAGE function_receiver_inserted=", function_receiver_inserted)
				_check(function_receiver_inserted, "function-type receiver completion changed the authored receiver")
			if passed and row[0] == "bound_generic_extension_property_reference":
				editor.set_code_completion_selected_index(0)
				editor.confirm_code_completion(true)
				var reference_inserted: bool = editor.text == String(row[1]).replace("::wardL\n", "::wardLimit\n")
				print("KOTLIN_INDEXED_BARE_PACKAGE extension_reference_inserted=", reference_inserted)
				_check(reference_inserted, "extension property reference completion changed the bound receiver")
			if passed and row[0] == "wildcard_generic_extension_property":
				editor.set_code_completion_selected_index(0)
				editor.confirm_code_completion(true)
				var extension_inserted: bool = editor.text == String(row[1]).replace("wardL\n", "wardLimit\n")
				print("KOTLIN_INDEXED_BARE_PACKAGE extension_property_inserted=", extension_inserted)
				_check(extension_inserted, "extension property completion changed the receiver or surrounding expression")
			if passed and row[0] == "same_package_singleton":
				editor.set_code_completion_selected_index(0)
				editor.confirm_code_completion(true)
				var object_inserted: bool = editor.text == String(row[1]).replace("TerrainCa\n", "TerrainCache\n")
				print("KOTLIN_INDEXED_BARE_PACKAGE singleton_inserted=", object_inserted)
				_check(object_inserted, "singleton completion changed the surrounding expression")
			if passed and row[0] == "wildcard_secondary_constructor":
				editor.set_code_completion_selected_index(0)
				editor.confirm_code_completion(true)
				var inserted := editor.text == String(row[1]).replace("TownTo(4)", "TownTower(4)")
				print("KOTLIN_INDEXED_BARE_PACKAGE constructor_inserted=", inserted)
				_check(inserted, "constructor completion changed existing arguments")
		var refused_source := "package test.project\nfun inspect(): Int = packageCap\n"
		editor.cancel_code_completion()
		editor.text = refused_source
		editor.set_caret_line(1)
		editor.set_caret_column(editor.get_line(1).length())
		editor.request_code_completion(true)
		var excessive := await _until_ms(func(): return not editor.get_code_completion_options().is_empty(), 21000)
		_check(not excessive and editor.text == refused_source, "indexed package completion exceeded its candidate limit")
		print("KOTLIN_INDEXED_BARE_PACKAGE overflow_refused=", not excessive)
		editor.cancel_code_completion()
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK and FileAccess.get_file_as_string(path) == disk,
			"indexed package completion changed the saved file")
	await _frames(3)
	print("KOTLIN_INDEXED_BARE_PACKAGE_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_indexed_completion_refresh() -> void:
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var active_path := "res://scripts/debug_store.kt"
	var active_disk := FileAccess.get_file_as_string(active_path)
	EditorInterface.edit_script(load(active_path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "indexed completion refresh needs headless CodeEdit")
	if editor != null:
		var original := editor.text
		var indexed_path := "res://scripts/BareImportedValues.kt"
		var indexed_source := FileAccess.get_file_as_string(indexed_path)
		var active_source := """package test.project
import sdk.editor.values.importedChoice as sharedText
import sdk.editor.values.wrongValue as sharedNumber
fun inspect(): String = shared
"""
		var initial := await _await_compiler_options(editor, active_source, 3, "shared", ["sharedText"])
		var row := editor.get_caret_line()
		var column := editor.get_caret_column()
		var revised := indexed_source.replace("importedChoice: String = \"yes\"", "importedChoice: Int = 5")
		revised = revised.replace("wrongValue: Int = 4", "wrongValue: String = \"new\"")
		var file := FileAccess.open(indexed_path, FileAccess.WRITE)
		_check(file != null and revised != indexed_source, "indexed completion fixture could not be rewritten")
		if file != null:
			file.store_string(revised)
			file.close()
			editor.cancel_code_completion()
			editor.request_code_completion(true)
			var stale := editor.get_code_completion_options().any(func(option: Dictionary) -> bool:
				return option.get("insert_text", "") == "sharedText"
			)
			var refreshed := await _until_ms(func():
				var options := editor.get_code_completion_options()
				return options.size() == 1 and options[0].get("insert_text", "") == "sharedNumber"
			, 18000)
			var buffer_same := (editor.text == active_source and editor.get_caret_line() == row
				and editor.get_caret_column() == column and FileAccess.get_file_as_string(active_path) == active_disk)
			file = FileAccess.open(indexed_path, FileAccess.WRITE)
			var restored := file != null
			if restored:
				file.store_string(indexed_source)
				file.close()
				restored = FileAccess.get_file_as_string(indexed_path) == indexed_source
			_check(initial and not stale and refreshed and buffer_same and restored,
				"cached indexed completion did not refresh after the indexed source changed")
			print("KOTLIN_INDEXED_COMPLETION_REFRESH initial=", initial, " stale_offered=", stale, " refreshed=", refreshed,
				" active_buffer_unchanged=", buffer_same, " indexed_fixture_restored=", restored)
		editor.cancel_code_completion()
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(active_path) == OK, "failed to close indexed completion refresh tab")
		await _frames(3)
	print("KOTLIN_INDEXED_COMPLETION_REFRESH_RESULT failures=", failures)
	get_tree().quit(failures)

func _kotlin_indexed_hover_invalidation() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var saved := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "hover invalidation needs headless CodeEdit")
	if editor != null:
		var original := editor.text
		var source := "package test.project\nimport sdk.editor.hover.currentReceiver\nfun inspect() = currentReceiver().hoverTarget()\n"
		var dependency := "res://scripts/HoverTypes.kt"
		var old_type := FileAccess.get_file_as_string(dependency)
		var declarations := "res://scripts/HoverMembers.kt"
		var old_declarations := FileAccess.get_file_as_string(declarations)
		var tooltip_text := func() -> String:
			var panel := editor.get_node_or_null("KotlinSymbolTooltip")
			if panel == null or panel.get_child_count() != 1:
				return ""
			var label := panel.get_child(0) as Label
			return label.text if label != null else ""
		var filesystem := EditorInterface.get_resource_filesystem()
		var idle := await _until_ms(func(): return not filesystem.is_scanning(), 5000)
		_check(idle, "initial project filesystem scan did not finish")
		var events := [0]
		var record_filesystem_change := func(): events[0] += 1
		filesystem.filesystem_changed.connect(record_filesystem_change)
		editor.text = source
		editor.set_caret_line(0, false)
		var column := editor.get_line(2).find("hoverTarget") + 1
		editor.symbol_hovered.emit("hoverTarget", 2, column)
		var first := await _until_ms(func(): return tooltip_text.call().ends_with("HoverMembers.kt:2"), 18000)
		if OS.get_environment("GODOT_KOTLIN_HOVER_INVALIDATION_MODE") == "repath":
			var resource := scripts.get_current_script()
			var moved_path := "res://scripts/hover_moved.kt"
			var before := int(events[0])
			var version := editor.get_version()
			resource.take_over_path(moved_path)
			var same_widget := scripts.get_current_editor().get_base_editor() == editor \
				and scripts.get_current_script() == resource and resource.resource_path == moved_path
			var cleared := await _until_ms(func(): return tooltip_text.call().is_empty(), 1200)
			var stale := tooltip_text.call()
			var no_scan := int(events[0]) == before
			resource.take_over_path(path)
			_check(resource.resource_path == path, "hover fixture could not restore the script path")
			editor.symbol_hovered.emit("hoverTarget", 2, column)
			var fresh := await _until_ms(func(): return tooltip_text.call().ends_with("res://scripts/HoverMembers.kt:2"), 18000)
			var unchanged := editor.text == source and editor.get_version() == version and editor.get_caret_line() == 0 \
				and FileAccess.get_file_as_string(path) == saved and FileAccess.get_file_as_string(declarations) == old_declarations
			_check(first and same_widget and no_scan and cleared and fresh and unchanged,
				"a changed script path left an old hover visible or prevented the restored coordinate")
			print("KOTLIN_INDEXED_HOVER_INVALIDATION mode=repath initial=", first, " same_widget=", same_widget,
				" no_filesystem_change=", no_scan, " cleared=", cleared, " stale_coordinate=", stale.get_slice("\n", 1),
				" fresh=", fresh, " buffer_version_and_declarations_unchanged=", unchanged)
		else:
			var changed := FileAccess.open(dependency, FileAccess.WRITE)
			_check(first and changed != null, "first hover or saved dependency was unavailable")
			if changed != null:
				changed.store_string(old_type.replace("FirstReceiver", "SecondReceiver"))
				changed.close()
			var before := int(events[0])
			filesystem.scan()
			var scanned := await _until_ms(func(): return events[0] > before and not filesystem.is_scanning(), 8000)
			var cleared := await _until_ms(func(): return tooltip_text.call().is_empty(), 1200)
			var stale := tooltip_text.call()
			editor.symbol_hovered.emit("hoverTarget", 2, column)
			var fresh := await _until_ms(func(): return tooltip_text.call().ends_with("HoverMembers.kt:3"), 18000)
			var unchanged := editor.text == source and editor.get_caret_line() == 0 \
				and FileAccess.get_file_as_string(path) == saved and FileAccess.get_file_as_string(declarations) == old_declarations
			var restore := FileAccess.open(dependency, FileAccess.WRITE)
			restore.store_string(old_type)
			restore.close()
			_check(first and scanned and cleared and fresh and unchanged,
				"a project filesystem change left the stale hover visible or prevented the fresh coordinate")
			print("KOTLIN_INDEXED_HOVER_INVALIDATION initial=", first, " filesystem_change=", scanned,
				" cleared=", cleared, " stale_coordinate=", stale.get_slice("\n", 1),
				" fresh=", fresh, " buffer_and_declarations_unchanged=", unchanged)
		editor.text = original
		editor.tag_saved_version()
		filesystem.filesystem_changed.disconnect(record_filesystem_change)
		_check(scripts.close_file(path) == OK, "could not close indexed hover tab")
		await _frames(3)
	print("KOTLIN_INDEXED_HOVER_INVALIDATION_RESULT failures=", failures)
	get_tree().quit(failures)

func _kotlin_indexed_completion_delivery() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := get_editor_interface().get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	get_editor_interface().edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "completion delivery requires headless CodeEdit")
	if editor != null:
		var original := editor.text
		var gate := OS.get_environment("GODOT_KOTLIN_COMPLETION_DELIVERY_GATE")
		var receiver := OS.get_environment("GODOT_KOTLIN_COMPLETION_DELIVERY_MODE") == "receiver"
		var active := """package test.project
import sdk.editor.values.importedChoice as sharedText
import sdk.editor.values.wrongValue as sharedNumber
fun inspect(): String = shared
"""
		var active_row := 3
		if receiver:
			active = "package test.project\nimport sdk.editor.values.currentReceiver\nfun inspect() = currentReceiver().shared\n"
			active_row = 2
		var warm := OS.get_environment("GODOT_KOTLIN_COMPLETION_DELIVERY_PHASE") == "warm-cache"
		var option_names := func():
			return editor.get_code_completion_options().map(func(option): return option.get("insert_text", ""))
		var indexed_path := "res://scripts/BareImportedValues.kt"
		var dependency := "res://scripts/SourceTypes.kt"
		var indexed := FileAccess.get_file_as_string(indexed_path)
		var old_types := FileAccess.get_file_as_string(dependency)
		editor.text = active
		editor.set_caret_line(active_row)
		editor.set_caret_column(editor.get_line(active_row).length())
		editor.request_code_completion(true)
		var ready := await _until_ms(func(): return FileAccess.file_exists(gate), 18000)
		var warm_old := false
		var within_lease := false
		var lease_start := 0
		if warm:
			var release := FileAccess.open(gate + ".release", FileAccess.WRITE)
			release.store_string("release")
			release.close()
			var first := await _until_ms(func(): return option_names.call() == ["sharedText"], 8000)
			lease_start = Time.get_ticks_msec()
			editor.cancel_code_completion()
			editor.request_code_completion(true)
			warm_old = first and await _until_ms(func(): return option_names.call() == ["sharedText"], 3500)
		var revised := old_types.replace("PrimaryValue = String", "PrimaryValue = Int")
		revised = revised.replace("SecondaryValue = Int", "SecondaryValue = String")
		if receiver:
			revised = old_types.replace("PrimaryValue = FirstReceiver", "PrimaryValue = SecondReceiver")
		var changed := FileAccess.open(dependency, FileAccess.WRITE)
		_check(ready and changed != null and revised != old_types, "old completion or saved dependency was unavailable")
		if changed != null:
			changed.store_string(revised)
			changed.close()
		var retired := false
		var stale_options: Array = []
		if warm:
			within_lease = Time.get_ticks_msec() - lease_start < 4000
		else:
			var release := FileAccess.open(gate + ".release", FileAccess.WRITE)
			release.store_string("release")
			release.close()
			retired = await _until_ms(func(): return not _kotlin_completion_has_job(), 8000)
			await _frames(3)
			stale_options = option_names.call()
			if receiver:
				# Ordinary completions can reuse a result for five seconds. Re-query after its lease.
				var refresh_at := Time.get_ticks_msec() + 5100
				await _until_ms(func(): return Time.get_ticks_msec() >= refresh_at, 5500)
		editor.cancel_code_completion()
		editor.request_code_completion(true)
		var fresh := await _until_ms(func():
			var options: Array = option_names.call()
			if warm and options.has("sharedText") and not stale_options.has("sharedText"):
				stale_options.append("sharedText")
			return options == ["sharedNumber"]
		, 18000)
		if warm:
			retired = await _until_ms(func(): return not _kotlin_completion_has_job(), 2000)
			_check(warm_old and within_lease, "unchanged ordinary result was not observed within the original cache lease")
			print("KOTLIN_INDEXED_COMPLETION_DELIVERY_CACHE stable_requery=", warm_old, " within_lease=", within_lease)
		var stale := not stale_options.is_empty()
		var active_same := editor.text == active and editor.get_caret_line() == active_row \
			and editor.get_caret_column() == editor.get_line(active_row).length() and FileAccess.get_file_as_string(path) == disk
		var indexed_same := FileAccess.get_file_as_string(indexed_path) == indexed
		var restore := FileAccess.open(dependency, FileAccess.WRITE)
		restore.store_string(old_types)
		restore.close()
		_check(ready and retired and not stale and fresh and active_same and indexed_same,
			"a stale completion was delivered or the refreshed completion was lost")
		print("KOTLIN_INDEXED_COMPLETION_DELIVERY held=", ready, " retired=", retired, " stale_offered=", stale,
			" stale_options=", stale_options, " fresh=", fresh,
			" active_buffer_unchanged=", active_same, " candidate_file_unchanged=", indexed_same)
		editor.cancel_code_completion()
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK, "could not close completion delivery tab")
		await _frames(3)
	print("KOTLIN_INDEXED_COMPLETION_DELIVERY_RESULT failures=", failures)
	get_tree().quit(failures)

func _kotlin_completion_has_job() -> bool:
	var jobs := DirAccess.open("user://")
	if jobs == null:
		return false
	jobs.include_hidden = true
	var prefix := ".kotlin-completion-%s-" % OS.get_process_id()
	for directory in jobs.get_directories():
		if directory.begins_with(prefix):
			return true
	return false

func _kotlin_completion_names(editor: CodeEdit) -> Array[String]:
	var names: Array[String] = []
	for option in editor.get_code_completion_options():
		names.append(str(option.get("insert_text", "")))
	return names

func _kotlin_indexed_completion_scope() -> void:
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var active_path := "res://scripts/debug_store.kt"
	var active_disk := FileAccess.get_file_as_string(active_path)
	EditorInterface.edit_script(load(active_path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "indexed completion scope needs headless CodeEdit")
	if editor != null:
		var original := editor.text
		var indexed_path := "res://scripts/BareSecondChoice.kt"
		var indexed_source := FileAccess.get_file_as_string(indexed_path)
		var unchanged_path := "res://scripts/BareImportedValues.kt"
		var unchanged_source := FileAccess.get_file_as_string(unchanged_path)
		for scenario: Array in [
			["empty", "Boolean", [], "true", ["sharedSecond"]],
			["unchanged_candidate", "String", ["sharedText"], "\"new\"", ["sharedSecond", "sharedText"]],
		]:
			var source := """package test.project
import sdk.editor.values.importedChoice as sharedText
import sdk.editor.values.secondChoice as sharedSecond
fun inspect(): %s = shared
""" % scenario[1]
			editor.cancel_code_completion()
			editor.text = source
			editor.set_caret_line(3)
			editor.set_caret_column(editor.get_line(3).length())
			var column := editor.get_caret_column()
			editor.request_code_completion(true)
			var initial_scheduled := _kotlin_completion_has_job()
			var initial_finished := await _until_ms(func(): return not _kotlin_completion_has_job(), 18000)
			var initial : bool = initial_scheduled and initial_finished and _kotlin_completion_names(editor) == scenario[2]
			var revised := indexed_source.replace("Int = 5", "%s = %s" % [scenario[1], scenario[3]])
			var file := FileAccess.open(indexed_path, FileAccess.WRITE)
			_check(file != null and revised != indexed_source, "could not revise the indexed completion scope")
			if file == null:
				break
			file.store_string(revised)
			file.close()
			editor.cancel_code_completion()
			editor.request_code_completion(true)
			var scheduled := _kotlin_completion_has_job()
			var delivered := false
			if scheduled:
				delivered = await _until_ms(func():
					return not _kotlin_completion_has_job() and _kotlin_completion_names(editor) == scenario[4]
				, 18000)
			await _frames(3)
			var no_repeat := not _kotlin_completion_has_job()
			var unchanged := (editor.text == source and editor.get_caret_line() == 3 and editor.get_caret_column() == column
				and FileAccess.get_file_as_string(active_path) == active_disk
				and FileAccess.get_file_as_string(unchanged_path) == unchanged_source)
			file = FileAccess.open(indexed_path, FileAccess.WRITE)
			var restored := file != null
			if restored:
				file.store_string(indexed_source)
				file.close()
				restored = FileAccess.get_file_as_string(indexed_path) == indexed_source
			_check(initial and scheduled and delivered and no_repeat and unchanged and restored,
				"cached completion ignored a source that newly contributes a candidate")
			print("KOTLIN_INDEXED_COMPLETION_SCOPE case=", scenario[0], " initial=", initial,
				" scheduled=", scheduled, " delivered=", delivered, " no_repeat=", no_repeat,
				" buffers_unchanged=", unchanged, " fixture_restored=", restored)
		editor.cancel_code_completion()
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(active_path) == OK, "could not close the indexed completion scope tab")
		await _frames(3)
	print("KOTLIN_INDEXED_COMPLETION_SCOPE_RESULT failures=", failures)
	get_tree().quit(failures)

func _kotlin_loop_label_lookup() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "loop label lookup requires CodeEdit")
	if editor != null:
		var original := editor.text
		var source := """package test.project
fun scan() {
    outer@ for (item in 0..2) {
        inner@ while (item >= 0) {
            if (item == 0) continue@outer
            break@inner
        }
    }
    same@ for (item in 0..2) {
        same@ do {
            if (item > 0) break@same
            break
        } while (false)
    }
}
"""
		for fixture in [["outer_continue", "outer", 4, 2], ["inner_break", "inner", 5, 3], ["shadowed_do_while", "same", 10, 9]]:
			var exact := await _analysis_probe_lookup(editor, source, fixture[1], fixture[2], fixture[3])
			var unchanged := editor.text == source
			print("KOTLIN_LOOP_LABEL_LOOKUP case=", fixture[0], " exact=", exact, " unchanged=", unchanged)
			_check(exact and unchanged, "loop jump did not select its authored label")
		var base := EditorInterface.get_base_control()
		editor.text = source
		var bare := await _p5295_lookup_refused(editor, base, "break", 11, editor.get_line(11).find("break") + 1)
		var invalid := source.replace("break@inner", "break@missing")
		editor.text = invalid
		var unknown := await _p5295_lookup_refused(editor, base, "missing", 5, editor.get_line(5).find("missing") + 1)
		print("KOTLIN_LOOP_LABEL_LOOKUP bare_refused=", bare, " unknown_refused=", unknown)
		_check(bare and unknown, "a loop jump without a proven label supplied a destination")
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK and FileAccess.get_file_as_string(path) == disk,
			"loop label lookup changed the saved file")
	await _frames(3)
	print("KOTLIN_LOOP_LABEL_LOOKUP_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_return_label_lookup() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "return label lookup requires CodeEdit")
	if editor != null:
		var original := editor.text
		var source := """package test.project
fun single(): Int =
    run step@ {
        return@step 7
    }
fun nested(): Int =
    run step@ {
        run step@ {
            return@step 9
        }
    }
fun implicit(): Int =
    run {
        return@run 11
    }
"""
		for fixture in [["single", 3, 2], ["shadowed", 8, 7]]:
			var exact := await _analysis_probe_lookup(editor, source, "step", fixture[1], fixture[2])
			var unchanged := editor.text == source
			print("KOTLIN_RETURN_LABEL_LOOKUP case=", fixture[0], " exact=", exact, " unchanged=", unchanged)
			_check(exact and unchanged, "return did not select its authored label")
		var base := EditorInterface.get_base_control()
		editor.text = source
		var implicit_refused := await _p5295_lookup_refused(editor, base, "run", 13, editor.get_line(13).find("run") + 1)
		var invalid := source.replace("return@step 7", "return@unknown 7")
		editor.text = invalid
		var unknown_refused := await _p5295_lookup_refused(editor, base, "unknown", 3, editor.get_line(3).find("unknown") + 1)
		print("KOTLIN_RETURN_LABEL_LOOKUP implicit_refused=", implicit_refused, " unknown_refused=", unknown_refused)
		_check(implicit_refused and unknown_refused, "unproven return label supplied a destination")
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK and FileAccess.get_file_as_string(path) == disk,
			"return label lookup changed the saved file")
	await _frames(3)
	print("KOTLIN_RETURN_LABEL_LOOKUP_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_super_receiver_lookup() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "super receiver lookup requires CodeEdit")
	if editor != null:
		var original := editor.text
		var source := """package test.project
open class Base<T> {
    open fun render(value: T): Int = 1
    val inherited: Int = 7
}
interface Overlay {
    fun render(value: String): Int = 2
}
class Child : Base<String>(), Overlay {
    override fun render(value: String): Int =
        super<Base>.render(value) +
        super<Overlay>.render(value)
    fun property(): Int = super.inherited
}
class Single : Base<String>() {
    fun plain(value: String): Int = super.render(value)
}
"""
		var cases := [
			["explicit_generic_base", "super", 10, 1],
			["explicit_interface", "super", 11, 5],
			["property_receiver", "super", 12, 1],
			["implicit_supertype", "super", 15, 1],
			["member_control", "inherited", 12, 3],
		]
		for fixture in cases:
			var exact := await _analysis_probe_lookup(editor, source, fixture[1], fixture[2], fixture[3])
			var unchanged := editor.text == source
			print("KOTLIN_SUPER_RECEIVER_LOOKUP case=", fixture[0], " exact=", exact, " unchanged=", unchanged)
			_check(exact and unchanged, "super did not select its exact resolved source type")
		var invalid := source.replace("super<Base>.render(value)", "super<Base>.render(17)")
		editor.text = invalid
		var base := EditorInterface.get_base_control()
		var refused := await _p5295_lookup_refused(editor, base, "super", 10, editor.get_line(10).find("super") + 1)
		print("KOTLIN_SUPER_RECEIVER_LOOKUP invalid_refused=", refused)
		_check(refused, "an invalid super call supplied a destination")
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK and FileAccess.get_file_as_string(path) == disk,
			"super receiver lookup changed the saved file")
	await _frames(3)
	print("KOTLIN_SUPER_RECEIVER_LOOKUP_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_extension_receiver_lookup() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "extension receiver lookup requires CodeEdit")
	if editor != null:
		var original := editor.text
		var source := """package test.project
fun
    String?.nullableReceiver(): String? =
        this
val
    String.propertyReceiver: String
    get() = this
class Outer {
    fun
        String.memberReceiver(): String =
            this@memberReceiver
    fun dispatch(): Outer =
        this
}
val inferred: String.() -> String = {
    this
}
"""
		for fixture in [["nullable_function", 3, 2], ["property", 6, 5], ["member_label", 10, 9], ["class_control", 12, 7]]:
			var exact := await _analysis_probe_lookup(editor, source, "this", fixture[1], fixture[2])
			var unchanged := editor.text == source
			print("KOTLIN_EXTENSION_RECEIVER_LOOKUP case=", fixture[0], " exact=", exact, " unchanged=", unchanged)
			_check(exact and unchanged, "this did not select its authored extension receiver")
		var base := EditorInterface.get_base_control()
		editor.text = source
		var refused := await _p5295_lookup_refused(editor, base, "this", 15, editor.get_line(15).find("this") + 1)
		print("KOTLIN_EXTENSION_RECEIVER_LOOKUP inferred_refused=", refused)
		_check(refused, "inferred receiver returned an unproven source coordinate")
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK and FileAccess.get_file_as_string(path) == disk,
			"extension receiver lookup changed the saved file")
	await _frames(3)
	print("KOTLIN_EXTENSION_RECEIVER_LOOKUP_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_this_label_lookup() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "this label lookup requires CodeEdit")
	if editor != null:
		var original := editor.text
		var source := """package test.project
class Outer {
    inner class Inner {
        fun enclosing(): Outer =
            this@Outer
        fun own(): Inner =
            this@Inner
        fun String.extensionReceiver(): String =
            this@extensionReceiver
    }
}
"""
		var cases := [
			["enclosing_class", "Outer", 4, 1],
			["inner_class", "Inner", 6, 2],
			["extension_owner", "extensionReceiver", 8, 7],
			["keyword_control", "this", 4, 1],
		]
		for fixture in cases:
			var exact := await _analysis_probe_lookup(editor, source, fixture[1], fixture[2], fixture[3])
			var unchanged := editor.text == source
			print("KOTLIN_THIS_LABEL_LOOKUP case=", fixture[0], " exact=", exact, " unchanged=", unchanged)
			_check(exact and unchanged, "this label did not select its authored owner")
		var invalid := source.replace("this@Outer", "this@Missing")
		editor.text = invalid
		var base := EditorInterface.get_base_control()
		var refused := await _p5295_lookup_refused(editor, base, "Missing", 4, editor.get_line(4).find("Missing") + 1)
		print("KOTLIN_THIS_LABEL_LOOKUP invalid_refused=", refused)
		_check(refused, "an unresolved this label supplied a destination")
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK and FileAccess.get_file_as_string(path) == disk,
			"this label lookup changed the saved file")
	await _frames(3)
	print("KOTLIN_THIS_LABEL_LOOKUP_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_this_receiver_lookup() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "this receiver lookup requires CodeEdit")
	if editor != null:
		var original := editor.text
		var source := """package test.project
class Outer {
    inner class Inner {
        fun immediate(): Inner =
            this
        fun enclosing(): Outer =
            this@Outer
        fun explicit(): Inner =
            this@Inner
    }
}
object Singleton {
    fun instance(): Singleton = this
}
"""
		var cases := [
			["inner", 4, 2],
			["outer_label", 6, 1],
			["inner_label", 8, 2],
			["object", 12, 11],
		]
		for fixture in cases:
			var exact := await _analysis_probe_lookup(editor, source, "this", fixture[1], fixture[2])
			var unchanged := editor.text == source
			print("KOTLIN_THIS_RECEIVER_LOOKUP case=", fixture[0], " exact=", exact, " unchanged=", unchanged)
			_check(exact and unchanged, "this did not select its compiler-bound class or object")
		var invalid := source.replace("this@Outer", "this@Missing")
		editor.text = invalid
		var base := EditorInterface.get_base_control()
		var refused := await _p5295_lookup_refused(editor, base, "this", 6, editor.get_line(6).find("this") + 1)
		print("KOTLIN_THIS_RECEIVER_LOOKUP invalid_refused=", refused)
		_check(refused, "an unresolved this label supplied a destination")
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK and FileAccess.get_file_as_string(path) == disk,
			"this receiver lookup changed the saved file")
	await _frames(3)
	print("KOTLIN_THIS_RECEIVER_LOOKUP_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_backing_field_lookup() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "backing field lookup requires CodeEdit")
	if editor != null:
		var original := editor.text
		var source := """package test.project
class Score {
    var points: Int = 1
        get() = field
        set(value) {
            field = value
            field += 1
        }
    fun visible(): Int {
        val field = 9
        return field
    }
}
"""
		var cases := [
			["getter_read", 3, 2],
			["setter_write", 5, 2],
			["setter_compound", 6, 2],
			["local_control", 10, 9],
		]
		for fixture in cases:
			var exact := await _analysis_probe_lookup(editor, source, "field", fixture[1], fixture[2])
			var unchanged := editor.text == source
			print("KOTLIN_BACKING_FIELD_LOOKUP case=", fixture[0], " exact=", exact, " unchanged=", unchanged)
			_check(exact and unchanged, "field did not select its exact source declaration")
		var invalid := source.replace("field = value", 'field = "bad"')
		editor.text = invalid
		var base := EditorInterface.get_base_control()
		var refused := await _p5295_lookup_refused(editor, base, "field", 5, editor.get_line(5).find("field") + 1)
		print("KOTLIN_BACKING_FIELD_LOOKUP invalid_refused=", refused)
		_check(refused, "invalid field assignment supplied a destination")
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK and FileAccess.get_file_as_string(path) == disk,
			"backing field lookup changed the saved file")
	await _frames(3)
	print("KOTLIN_BACKING_FIELD_LOOKUP_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_scoped_binding_lookup() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "scoped binding lookup requires CodeEdit")
	if editor != null:
		var original := editor.text
		var source := """package test.project
fun scan(items: List<Int>): Int {
    val item = 42
    for (item in items) {
        return item
    }
    return item
}
fun recover(): String? = try {
    error("broken")
} catch (caught: Exception) {
    caught.message
}
class Payload
fun localTypes(value: Any): Int {
    class Payload(val count: Int)
    val candidate: Payload? =
        value as? Payload
    return candidate?.count ?: 0
}
fun outerType(value: Payload) = value
"""
		var cases := [["loop", "item", 4, 3], ["local_control", "item", 6, 2], ["catch", "caught", 11, 10],
			["shadowed_local_type", "Payload", 16, 15], ["local_safe_cast", "Payload", 17, 15],
			["outer_type_control", "Payload", 20, 13]]
		for fixture in cases:
			var exact := await _analysis_probe_lookup(editor, source, fixture[1], fixture[2], fixture[3])
			var unchanged := editor.text == source
			print("KOTLIN_SCOPED_BINDING_LOOKUP case=", fixture[0], " exact=", exact, " unchanged=", unchanged)
			_check(exact and unchanged, "local reference did not select its exact authored binding")
		var invalid := source.replace("caught.message", "unbound.message")
		editor.text = invalid
		var base := EditorInterface.get_base_control()
		var refused := await _p5295_lookup_refused(editor, base, "unbound", 11, editor.get_line(11).find("unbound") + 1)
		print("KOTLIN_SCOPED_BINDING_LOOKUP invalid_refused=", refused)
		_check(refused, "unbound local reference supplied a destination")
		editor.text = source.replace("candidate: Payload?", "candidate: Payload<String>?")
		var invalid_type := await _p5295_lookup_refused(editor, base, "Payload", 16, editor.get_line(16).find("Payload") + 1)
		print("KOTLIN_SCOPED_BINDING_LOOKUP invalid_local_type_refused=", invalid_type)
		_check(invalid_type, "invalid local type application supplied a destination")
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK and FileAccess.get_file_as_string(path) == disk,
			"scoped binding lookup changed the saved file")
	await _frames(3)
	print("KOTLIN_SCOPED_BINDING_LOOKUP_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_type_parameter_lookup() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "type parameter lookup requires CodeEdit")
	if editor != null:
		var original := editor.text
		var source := """package test.project
class Choice
class Outer<
    Choice,
> {
    val items: List<Choice?> = emptyList()
    fun <
        Choice,
    > nested(value: Choice): Choice =
        identity<Choice>(value)
}
fun <R> identity(value: R): R = value
typealias Alias<
    Item,
> = List<Item>
val plain: Choice? = null
class Constrained<
    P,
> where
    P : CharSequence
fun <
    Q,
> constrained(value: Q): Q where
    Q : Comparable<Q> = value
"""
		var cases := [
			["class", "Choice", 5, 3],
			["shadowed_function", "Choice", 8, 7],
			["call_type_argument", "Choice", 9, 7],
			["alias_parameter", "Item", 14, 13],
			["class_control", "Choice", 15, 1],
			["class_where", "P", 19, 17],
			["function_where", "Q", 23, 21],
		]
		for fixture in cases:
			var exact := await _analysis_probe_lookup(editor, source, fixture[1], fixture[2], fixture[3])
			var unchanged := editor.text == source
			print("KOTLIN_TYPE_PARAMETER_LOOKUP case=", fixture[0], " exact=", exact, " unchanged=", unchanged)
			_check(exact and unchanged, "compiler type parameter coordinate did not match the authored source")
		var invalid := source.replace("List<Choice?>", "List<Choice<Int>>")
		editor.text = invalid
		var base := EditorInterface.get_base_control()
		var refused := await _p5295_lookup_refused(editor, base, "Choice", 5, editor.get_line(5).find("Choice") + 1)
		print("KOTLIN_TYPE_PARAMETER_LOOKUP invalid_refused=", refused)
		_check(refused, "invalid applied type parameter supplied a destination")
		var unknown := source.replace("Q : Comparable<Q>", "Unknown : Comparable<Q>")
		editor.text = unknown
		var unknown_refused := await _p5295_lookup_refused(editor, base, "Unknown", 23, editor.get_line(23).find("Unknown") + 1)
		print("KOTLIN_TYPE_PARAMETER_LOOKUP unknown_where_refused=", unknown_refused)
		_check(unknown_refused, "unbound where constraint returned a source location")
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK and FileAccess.get_file_as_string(path) == disk,
			"type parameter lookup changed the saved file")
	await _frames(3)
	print("KOTLIN_TYPE_PARAMETER_LOOKUP_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_type_annotation_lookup() -> void:
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "type lookup requires headless Kotlin CodeEdit")
	if editor != null:
		var original := editor.text
		var base := EditorInterface.get_base_control()
		var fixtures := [
			["generic_nullable", "import sdk.editor.models.RouteProfile as LocalProfile",
				"fun inspect(value: List<LocalProfile?>): Int = value.size", "LocalProfile", "class RouteProfile(val revision: Int)"],
			["source_alias", "import sdk.editor.models.SelectedProfile as ActiveProfile",
				"val selected: ActiveProfile? = null", "ActiveProfile", "typealias SelectedProfile = RouteProfile"],
			["nested_leaf", "import sdk.editor.models.Parent",
				"val selected: Parent.Child? = null", "Child", "class Child"],
			["qualified_outer", "import sdk.editor.models.Outer",
				"val selected: Outer.Middle.Leaf? = null", "Outer", "class Outer {"],
			["qualified_middle", "import sdk.editor.models.Outer",
				"val selected: Outer.Middle.Leaf? = null", "Middle", "class Middle {"],
			["imported_nested_middle", "import sdk.editor.models.Outer.Middle",
				"val selected: Middle.Leaf? = null", "Middle", "class Middle {"],
			["package_qualified_middle", "",
				"val selected: sdk.editor.models.Outer.Middle.Leaf? = null", "Middle", "class Middle {"],
			["renamed_qualifier_outer", "import sdk.editor.models.Outer as Renamed",
				"val selected: Renamed.Middle.Leaf? = null", "Renamed", "class Outer {"],
			["renamed_qualifier_middle", "import sdk.editor.models.Outer as Renamed",
				"val selected: Renamed.Middle.Leaf? = null", "Middle", "class Middle {"],
			["renamed_nested_middle", "import sdk.editor.models.Outer.Middle as Renamed",
				"val selected: Renamed.Leaf? = null", "Renamed", "class Middle {"],
			["renamed_qualifier_leaf", "import sdk.editor.models.Outer as Renamed",
				"val selected: Renamed.Middle.Leaf? = null", "Leaf", "class Leaf"],
			["constructor_outer", "import sdk.editor.models.Outer",
				"val selected = Outer.Middle.Leaf()", "Outer", "class Outer {"],
			["constructor_middle", "import sdk.editor.models.Outer",
				"val selected = Outer.Middle.Leaf()", "Middle", "class Middle {"],
			["constructor_alias_outer", "import sdk.editor.models.Outer as Renamed",
				"val selected = Renamed.Middle.Leaf()", "Renamed", "class Outer {"],
			["constructor_escaped_owner", "import sdk.editor.models.`object`",
				"val selected = `object`.Middle.Leaf()", "object", "class `object` {"],
			["companion_call_middle", "import sdk.editor.models.Outer",
				"val selected = Outer.Middle.create()", "Middle", "class Middle {"],
			["companion_property_middle", "import sdk.editor.models.Outer",
				"val selected = Outer.Middle.mark", "Middle", "class Middle {"],
		]
		for fixture in fixtures:
			var body := "package test.project\n%s\n%s\n" % [fixture[1], fixture[2]]
			var symbol: String = fixture[3]
			var expected: String = fixture[4]
			editor.text = body
			editor.symbol_lookup.emit(symbol, 2, editor.get_line(2).find(symbol) + 1)
			var opened := await _until_ms(func():
				var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
				if dialog == null or not dialog.visible or not dialog.title.ends_with("/EditorModels.kt"):
					return false
				var code := dialog.get_node_or_null("KotlinSourceCode") as CodeEdit
				return code != null and not code.editable and code.get_line(code.get_caret_line()).strip_edges() == expected
			, 18000)
			var popup := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
			if popup != null:
				popup.hide()
			print("KOTLIN_TYPE_ANNOTATION_LOOKUP case=", fixture[0], " exact=", opened)
			_check(opened and editor.text == body, "wrong classified source location for " + fixture[0])
		var updated := "package test.project\n// Unsaved declaration line.\ntypealias BufferProfile = String\nval selected: BufferProfile? = null\n"
		var local := await _analysis_probe_lookup(editor, updated, "BufferProfile", 3, 2)
		_check(local and editor.text == updated, "type alias did not follow the unsaved local declaration")
		editor.text = "package test.project\nimport sdk.editor.models.*\nimport sdk.editor.decoys.*\nval selected: RouteProfile? = null\n"
		var ambiguous := await _p5295_lookup_refused(editor, base, "RouteProfile", 3, editor.get_line(3).find("RouteProfile") + 1)
		_check(ambiguous, "ambiguous imported type returned a navigation target")
		print("KOTLIN_TYPE_ANNOTATION_LOCAL unsaved=", local, " ambiguous_refused=", ambiguous)
		var denied := [
			["package_segment", "", "val selected: sdk.editor.models.Outer.Middle.Leaf? = null", "models"],
			["expression_package_segment", "", "val selected = sdk.editor.models.Outer.Middle.Leaf()", "models"],
			["unresolved_qualifier", "import sdk.editor.decoys.Outer as Renamed",
				"val selected: Renamed.Middle.Leaf? = null", "Middle"],
		]
		for fixture in denied:
			editor.text = "package test.project\n%s\n%s\n" % [fixture[1], fixture[2]]
			var symbol: String = fixture[3]
			var refused := await _p5295_lookup_refused(editor, base, symbol, 2, editor.get_line(2).find(symbol) + 1)
			print("KOTLIN_TYPE_ANNOTATION_LOOKUP case=", fixture[0], " refused=", refused)
			_check(refused, "unproven qualifier returned a navigation target for " + fixture[0])
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK, "failed to close the type lookup tab")
		_check(FileAccess.get_file_as_string(path) == disk, "type lookup touched the source file")
		await _frames(3)
	print("KOTLIN_TYPE_ANNOTATION_LOOKUP_RESULT failures=", failures)
	get_tree().quit(failures)

func _kotlin_annotation_name_lookup() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "annotation lookup requires headless Kotlin CodeEdit")
	if editor != null:
		var original := editor.text
		var base := EditorInterface.get_base_control()
		var cases := [
			["implicit_constructor", "import audit.tags.AuditTag\n@AuditTag fun inspect() = 0", "AuditTag", true],
			["alias", "import audit.tags.AuditTag as Review\n@Review(7) fun inspect() = 0", "Review", true],
			["qualified", "@audit.tags.AuditTag(7) fun inspect() = 0", "AuditTag", true],
			["use_site", "import audit.tags.AuditTag\n@get:AuditTag(7) val inspect: Int get() = 0", "AuditTag", true],
			["unrelated_body_error", "import audit.tags.AuditTag\n@AuditTag(7) fun inspect() = unresolvedBody()", "AuditTag", true],
			["wrong_argument", "import audit.tags.AuditTag\n@AuditTag(\"wrong\") fun inspect() = 0", "AuditTag", false],
			["wrong_target", "import audit.tags.AuditTag\n@AuditTag class Inspect", "AuditTag", false],
			["inaccessible", "import audit.tags.*\n@HiddenTag fun inspect() = 0", "HiddenTag", false],
			["ambiguous", "import audit.tags.*\nimport audit.decoy.*\n@AuditTag fun inspect() = 0", "AuditTag", false],
			["label", "fun inspect() = run done@ { return@done 7 }", "done", false],
		]
		for fixture in cases:
			var body: String = fixture[1]
			var symbol: String = fixture[2]
			var source := "package test.project\n" + body + "\n"
			var row := body.count("\n") + 1
			editor.text = source
			var column := editor.get_line(row).rfind(symbol) + 1
			if not fixture[3]:
				var refused := await _p5295_lookup_refused(editor, base, symbol, row, column)
				print("KOTLIN_ANNOTATION_NAME_LOOKUP case=", fixture[0], " refused=", refused)
				_check(refused, "unproven annotation or label returned a navigation target")
				continue
			editor.set_caret_line(0, false)
			editor.symbol_lookup.emit(symbol, row, column)
			var exact := await _until_ms(func():
				var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
				if dialog == null or not dialog.visible or not dialog.title.ends_with("/EditorAnnotations.kt"):
					return false
				var preview := dialog.get_node_or_null("KotlinSourceCode") as CodeEdit
				return preview != null and not preview.editable and preview.get_caret_line() == 2 \
					and preview.get_line(2) == "annotation class AuditTag(val level: Int = 0)"
			, 18000)
			var popup := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
			if popup != null:
				popup.hide()
			var unchanged := editor.text == source and editor.get_caret_line() == 0
			print("KOTLIN_ANNOTATION_NAME_LOOKUP case=", fixture[0], " exact=", exact, " unchanged=", unchanged)
			_check(exact and unchanged, "annotation name did not open the exact source without editing the buffer")
		var completion_refused := true
		for prefix: String in ["@", "@Aud"]:
			editor.cancel_code_completion()
			var source := "package test.project\nimport audit.tags.AuditTag\n" + prefix
			editor.text = source
			editor.set_caret_line(2, false)
			editor.set_caret_column(prefix.length())
			editor.request_code_completion(true)
			var offered := await _until_ms(func(): return not editor.get_code_completion_options().is_empty(), 1500)
			completion_refused = not offered and editor.text == source and completion_refused
		print("KOTLIN_ANNOTATION_NAME_COMPLETION refused=", completion_refused)
		_check(completion_refused, "source navigation widened annotation completion")
		editor.cancel_code_completion()
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK, "failed to close the annotation lookup tab")
		_check(FileAccess.get_file_as_string(path) == disk, "annotation lookup touched the source file")
		await _frames(3)
	print("KOTLIN_ANNOTATION_NAME_LOOKUP_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_analysis_member_reference(receiver_shape: String) -> void:
	var marker := "KOTLIN_ANALYSIS_" + receiver_shape.to_upper() + "_MEMBER_REF"
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var overlay_path := "res://scripts/chain_middle.kt"
	var active_path := "res://scripts/debug_store.kt"
	var overlay_disk := FileAccess.get_file_as_string(overlay_path)
	var active_disk := FileAccess.get_file_as_string(active_path)
	EditorInterface.edit_script(load(overlay_path), 1, 0, false)
	await _frames(10)
	var overlay_tab := scripts.get_current_editor()
	var overlay := overlay_tab.get_base_editor() as CodeEdit if overlay_tab != null else null
	EditorInterface.edit_script(load(active_path), 1, 0, false)
	var ready := await _until_ms(func():
		var tab := scripts.get_current_editor()
		var code := tab.get_base_editor() as CodeEdit if tab != null else null
		return code != null and code.get_signal_connection_list("symbol_lookup").size() >= 2
	, 2500)
	_check(ready and overlay != null and DisplayServer.get_name() == "headless", "member reference requires two headless Kotlin tabs")
	if ready and overlay != null:
		var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
		var overlay_original := overlay.text
		var active_original := editor.text
		var base := EditorInterface.get_base_control()
		var source := """package test.project
import analysis.unbound_member.Fixture
fun inspect() {
    val action: BODY
}
"""
		var declarations := """class Fixture {
    fun pick(value: Int): Int = value
    fun pick(value: String): Int = value.length
    val label: String = "fixture"
    private fun hidden(value: Int): Int = value
}
class Holder(val fixture: Fixture, val optional: Fixture?)
"""
		var normal := "package analysis.unbound_member\n" + declarations
		var revised := "package analysis.unbound_member\n// declarations moved\n\n" + declarations
		var cases := [["(Fixture, Int) -> Int = Fixture::pick", "pick", normal, 2],
			["(Fixture, String) -> Int = Fixture::pick", "pick", revised, 5],
			["(Fixture) -> String = Fixture::label", "label", revised, 6]]
		var invalid_cases := [["(Fixture, Int) -> Int = Fixture::hidden", "hidden"],
			["(String, String) -> Int = Fixture::pick", "pick"]]
		if receiver_shape == "bound":
			source = source.replace("analysis.unbound_member.Fixture", "analysis.unbound_member.Holder") \
				.replace("inspect()", "inspect(holder: Holder)")
			cases = [["(Int) -> Int = holder.fixture::pick", "pick", normal, 2],
				["(String) -> Int = holder.fixture::pick", "pick", revised, 5],
				["() -> String = holder.fixture::label", "label", revised, 6]]
			invalid_cases = [["(Int) -> Int = holder.fixture::hidden", "hidden"],
				["(String) -> Int = holder.optional::pick", "pick"]]
		var lookup_row := 3
		if receiver_shape == "qualified":
			source = """package test.project
import analysis.unbound_member.Gallery
typealias Processor = Gallery.Mixer
fun inspect() {
    val action: BODY
}
"""
			declarations = """class Gallery {
    class Mixer {
        fun pick(value: Int): Int = value
        fun pick(value: String): Int = value.length
        val label: String = "fixture"
        private fun hidden(value: Int): Int = value
    }
}
"""
			normal = "package analysis.unbound_member\n" + declarations
			revised = "package analysis.unbound_member\n// declarations moved\n\n" + declarations
			lookup_row = 4
			cases = [["(Gallery.Mixer, Int) -> Int = Gallery.Mixer::pick", "pick", normal, 3],
				["(Processor, String) -> Int = Processor::pick", "pick", revised, 6],
				["(Gallery.Mixer) -> String = analysis.unbound_member.Gallery.Mixer::label", "label", revised, 7]]
			invalid_cases = [["(Gallery.Mixer, Int) -> Int = Gallery.Mixer::hidden", "hidden"],
				["(String, String) -> Int = Processor::pick", "pick"]]
		var landed: Array[bool] = []
		for fixture in cases:
			overlay.text = fixture[2]
			overlay.set_caret_line(0, false)
			EditorInterface.edit_script(load(active_path), 1, 0, false)
			await _frames(10)
			var query := source.replace("BODY", fixture[0])
			editor.text = query
			editor.symbol_lookup.emit(fixture[1], lookup_row, editor.get_line(lookup_row).rfind(fixture[1]) + 1)
			var exact := await _until_ms(func():
				return scripts.get_current_script().resource_path == overlay_path and overlay.get_caret_line() == fixture[3]
			, 18000)
			landed.append(exact and editor.text == query and overlay.text == fixture[2])
			await _frames(3)
		_check(landed.count(true) == 3, "member reference missed its dirty declaration")
		EditorInterface.edit_script(load(active_path), 1, 0, false)
		await _frames(10)
		var refused := true
		for invalid in invalid_cases:
			editor.text = source.replace("BODY", invalid[0])
			refused = await _p5295_lookup_refused(editor, base, invalid[1], lookup_row, editor.get_line(lookup_row).rfind(invalid[1]) + 1) and refused
		var disk_preserved := FileAccess.get_file_as_string(overlay_path) == overlay_disk and FileAccess.get_file_as_string(active_path) == active_disk
		_check(refused and disk_preserved, "invalid member reference opened a target or changed a disk file")
		print(marker, " initial=", landed[0], " revised=", landed[1],
			" property=", landed[2], " refused=", refused, " disk=", disk_preserved)
		editor.text = active_original
		editor.tag_saved_version()
		overlay.text = overlay_original
		overlay.tag_saved_version()
		_check(scripts.close_file(active_path) == OK and scripts.close_file(overlay_path) == OK,
			"member reference fixture tabs could not close")
	await _frames(3)
	print(marker, "_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_analysis_lexical_member() -> void:
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var overlay_path := "res://scripts/chain_middle.kt"
	var active_path := "res://scripts/debug_store.kt"
	var overlay_disk := FileAccess.get_file_as_string(overlay_path)
	var active_disk := FileAccess.get_file_as_string(active_path)
	EditorInterface.edit_script(load(overlay_path), 1, 0, false)
	await _frames(10)
	var overlay_tab := scripts.get_current_editor()
	var overlay := overlay_tab.get_base_editor() as CodeEdit if overlay_tab != null else null
	EditorInterface.edit_script(load(active_path), 1, 0, false)
	var ready := await _until_ms(func():
		var tab := scripts.get_current_editor()
		var code := tab.get_base_editor() as CodeEdit if tab != null else null
		return code != null and code.get_signal_connection_list("symbol_lookup").size() >= 2
	, 2500)
	_check(ready and overlay != null and DisplayServer.get_name() == "headless", "lexical member requires two headless Kotlin tabs")
	if ready and overlay != null:
		var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
		var overlay_original := overlay.text
		var active_original := editor.text
		var base := EditorInterface.get_base_control()
		var source := """package test.project
import analysis.member_scope.Fixture
fun Fixture.inspect() = BODY
"""
		var declarations := """class Fixture {
    fun format(value: Int): String = value.toString()
    fun format(value: String): String = value
    val serial: Int = 7
    private fun hidden(value: Int): Int = value
}
"""
		var normal := "package analysis.member_scope\n" + declarations
		var revised := "package analysis.member_scope\n// declarations moved\n\n" + declarations
		var landed: Array[bool] = []
		for fixture in [["format(7)", "format", normal, 2], ['format("value")', "format", revised, 5],
			["serial", "serial", revised, 6]]:
			overlay.text = fixture[2]
			overlay.set_caret_line(0, false)
			EditorInterface.edit_script(load(active_path), 1, 0, false)
			await _frames(10)
			var query := source.replace("BODY", fixture[0])
			editor.text = query
			editor.symbol_lookup.emit(fixture[1], 2, editor.get_line(2).find(fixture[1]) + 1)
			var exact := await _until_ms(func():
				return scripts.get_current_script().resource_path == overlay_path and overlay.get_caret_line() == fixture[3]
			, 18000)
			landed.append(exact and editor.text == query and overlay.text == fixture[2])
			await _frames(3)
		_check(landed.count(true) == 3, "lexical member access missed its dirty declaration")
		EditorInterface.edit_script(load(active_path), 1, 0, false)
		await _frames(10)
		var refused := true
		for invalid in [[source.replace("BODY", "hidden(7)"), "hidden"],
			[source.replace("Fixture.inspect", "String.inspect").replace("BODY", "format(7)"), "format"]]:
			editor.text = invalid[0]
			refused = await _p5295_lookup_refused(editor, base, invalid[1], 2, editor.get_line(2).find(invalid[1]) + 1) and refused
		var disk_preserved := FileAccess.get_file_as_string(overlay_path) == overlay_disk and FileAccess.get_file_as_string(active_path) == active_disk
		_check(refused and disk_preserved, "invalid lexical member access jumped or changed a disk file")
		print("KOTLIN_ANALYSIS_LEXICAL_MEMBER initial=", landed[0], " revised=", landed[1],
			" property=", landed[2], " refused=", refused, " disk=", disk_preserved)
		editor.text = active_original
		editor.tag_saved_version()
		overlay.text = overlay_original
		overlay.tag_saved_version()
		_check(scripts.close_file(active_path) == OK and scripts.close_file(overlay_path) == OK,
			"lexical member fixture tabs could not close")
	await _frames(3)
	print("KOTLIN_ANALYSIS_LEXICAL_MEMBER_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_analysis_inner_constructor() -> void:
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var overlay_path := "res://scripts/chain_middle.kt"
	var active_path := "res://scripts/debug_store.kt"
	var overlay_disk := FileAccess.get_file_as_string(overlay_path)
	var active_disk := FileAccess.get_file_as_string(active_path)
	EditorInterface.edit_script(load(overlay_path), 1, 0, false)
	await _frames(10)
	var overlay_tab := scripts.get_current_editor()
	var overlay := overlay_tab.get_base_editor() as CodeEdit if overlay_tab != null else null
	EditorInterface.edit_script(load(active_path), 1, 0, false)
	var ready := await _until_ms(func():
		var tab := scripts.get_current_editor()
		var code := tab.get_base_editor() as CodeEdit if tab != null else null
		return code != null and code.get_signal_connection_list("symbol_lookup").size() >= 2
	, 2500)
	_check(ready and overlay != null and DisplayServer.get_name() == "headless",
		"inner constructors require two headless Kotlin tabs")
	if ready and overlay != null:
		var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
		var overlay_original := overlay.text
		var active_original := editor.text
		var source := """package test.project
import audit.inner.Outer
import audit.inner.Child
QUERY
"""
		var declarations := """open class Outer {
    inner class Widget(val text: String) {
        constructor(
            level: Int,
        ) : this(level.toString())
        private constructor(other: Boolean) : this(other.toString())
    }
}
class Child : Outer()
"""
		var normal := "package audit.inner\n" + declarations
		var revised := "package audit.inner\n// moved the constructors without saving\n\n" + declarations
		var cases := [
			["fun inspect(outer: Outer) = outer.Widget(7)", "Widget", normal, "        constructor("],
			['fun inspect(outer: Outer?) = outer?.Widget("go")', "Widget", revised, "    inner class Widget(val text: String) {"],
			['fun inspect(outer: Child) = outer.Widget("go")', "Widget", revised, "    inner class Widget(val text: String) {"],
			["fun inspect(outer: Outer) = outer.Widget(level = 7)", "level", revised, "            level: Int,"],
			["fun Outer.inspect() = Widget(7)", "Widget", revised, "        constructor("],
		]
		var results: Array[bool] = []
		for fixture in cases:
			overlay.text = fixture[2]
			var row: int = overlay.text.split("\n").find(fixture[3])
			overlay.set_caret_line(0, false)
			EditorInterface.edit_script(load(active_path), 1, 0, false)
			await _frames(8)
			var query := source.replace("QUERY", fixture[0])
			editor.text = query
			editor.symbol_lookup.emit(fixture[1], 3, editor.get_line(3).find(fixture[1]) + 1)
			var exact := await _until_ms(func():
				return scripts.get_current_script().resource_path == overlay_path and overlay.get_caret_line() == row
			, 18000)
			results.append(row >= 0 and exact and editor.text == query and overlay.text == fixture[2])
			await _frames(3)
		_check(results.count(true) == 5, "inner constructor missed its exact authored declaration")
		EditorInterface.edit_script(load(active_path), 1, 0, false)
		await _frames(10)
		var base := EditorInterface.get_base_control()
		var refused := true
		for invalid in ["fun inspect() = Outer.Widget(7)", "fun inspect(outer: Outer) = outer.Widget(true)"]:
			editor.text = source.replace("QUERY", invalid)
			refused = await _p5295_lookup_refused(editor, base, "Widget", 3, editor.get_line(3).find("Widget") + 1) and refused
		var unchanged := FileAccess.get_file_as_string(active_path) == active_disk and FileAccess.get_file_as_string(overlay_path) == overlay_disk
		_check(refused and unchanged, "an invalid inner constructor jumped or changed either disk file")
		print("KOTLIN_ANALYSIS_INNER_CONSTRUCTOR secondary=", results[0], " safe=", results[1], " subtype=", results[2],
			" parameter=", results[3], " lexical=", results[4], " refused=", refused, " disk=", unchanged)
		editor.text = active_original
		editor.tag_saved_version()
		overlay.text = overlay_original
		overlay.tag_saved_version()
		_check(scripts.close_file(active_path) == OK and scripts.close_file(overlay_path) == OK,
			"inner constructor fixture tabs did not close")
	await _frames(3)
	print("KOTLIN_ANALYSIS_INNER_CONSTRUCTOR_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_analysis_bound_receiver() -> void:
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var overlay_path := "res://scripts/chain_middle.kt"
	var active_path := "res://scripts/debug_store.kt"
	var overlay_disk := FileAccess.get_file_as_string(overlay_path)
	var active_disk := FileAccess.get_file_as_string(active_path)
	EditorInterface.edit_script(load(overlay_path), 1, 0, false)
	await _frames(10)
	var overlay_tab := scripts.get_current_editor()
	var overlay := overlay_tab.get_base_editor() as CodeEdit if overlay_tab != null else null
	EditorInterface.edit_script(load(active_path), 1, 0, false)
	var ready := await _until_ms(func():
		var tab := scripts.get_current_editor()
		var code := tab.get_base_editor() as CodeEdit if tab != null else null
		return code != null and code.get_signal_connection_list("symbol_lookup").size() >= 2
	, 2500)
	_check(ready and overlay != null and DisplayServer.get_name() == "headless",
		"bound receiver navigation needs two headless Kotlin tabs")
	if ready and overlay != null:
		var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
		var overlay_original := overlay.text
		var active_original := editor.text
		var source := """package test.project
import audit.bounds.Tinted
import audit.bounds.Tagged
QUERY
"""
		var declarations := """interface Tinted { val color: String }
interface Parent {
    fun render(
        mode: Int,
    ): Int
    fun render(mode: String): String
}
interface Tagged : Parent
"""
		var normal := "package audit.bounds\n" + declarations
		var revised := "package audit.bounds\n// moved declarations\n\n" + declarations
		var cases := [
			["fun <T : Tagged> inspect(peer: T) = peer.render(7)", "render", normal, "    fun render("],
			['fun <T : Tagged?> inspect(peer: T) = peer?.render("wide")', "render", revised, "    fun render(mode: String): String"],
			["fun <T> inspect(peer: T) where T : Tinted, T : Tagged = peer.color", "color", revised,
				"interface Tinted { val color: String }"],
			["fun inspect(peer: Any) = if (peer is Tinted && peer is Tagged) peer.render(mode = 7) else 0",
				"mode", revised, "        mode: Int,"],
		]
		var results: Array[bool] = []
		for fixture in cases:
			overlay.text = fixture[2]
			var row: int = overlay.text.split("\n").find(fixture[3])
			overlay.set_caret_line(0, false)
			EditorInterface.edit_script(load(active_path), 1, 0, false)
			await _frames(8)
			var query := source.replace("QUERY", fixture[0])
			editor.text = query
			editor.symbol_lookup.emit(fixture[1], 3, editor.get_line(3).find(fixture[1]) + 1)
			var exact := await _until_ms(func():
				return scripts.get_current_script().resource_path == overlay_path and overlay.get_caret_line() == row
			, 18000)
			results.append(row >= 0 and exact and editor.text == query and overlay.text == fixture[2])
			await _frames(3)
		_check(results.count(true) == 4, "bound receiver missed the precise authored declaration")
		EditorInterface.edit_script(load(active_path), 1, 0, false)
		await _frames(10)
		var base := EditorInterface.get_base_control()
		var refused := true
		for invalid in [
			"fun <T : Tinted> inspect(peer: T) = peer.render(7)",
			"fun <T : Tagged?> inspect(peer: T) = peer.render(7)",
		]:
			editor.text = source.replace("QUERY", invalid)
			refused = await _p5295_lookup_refused(editor, base, "render", 3, editor.get_line(3).find("render") + 1) and refused
		var unchanged := FileAccess.get_file_as_string(active_path) == active_disk and FileAccess.get_file_as_string(overlay_path) == overlay_disk
		_check(refused and unchanged, "invalid bound receiver jumped or changed either disk file")
		print("KOTLIN_ANALYSIS_BOUND_RECEIVER inherited=", results[0], " safe=", results[1],
			" multiple_property=", results[2], " smart_cast_parameter=", results[3], " refused=", refused, " disk=", unchanged)
		editor.text = active_original
		editor.tag_saved_version()
		overlay.text = overlay_original
		overlay.tag_saved_version()
		_check(scripts.close_file(active_path) == OK and scripts.close_file(overlay_path) == OK,
			"bound receiver fixture tabs did not close")
	await _frames(3)
	print("KOTLIN_ANALYSIS_BOUND_RECEIVER_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_analysis_object_extension() -> void:
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var overlay_path := "res://scripts/chain_middle.kt"
	var active_path := "res://scripts/debug_store.kt"
	var overlay_disk := FileAccess.get_file_as_string(overlay_path)
	var active_disk := FileAccess.get_file_as_string(active_path)
	EditorInterface.edit_script(load(overlay_path), 1, 0, false)
	await _frames(10)
	var overlay_tab := scripts.get_current_editor()
	var overlay := overlay_tab.get_base_editor() as CodeEdit if overlay_tab != null else null
	EditorInterface.edit_script(load(active_path), 1, 0, false)
	var ready := await _until_ms(func():
		var tab := scripts.get_current_editor()
		var code := tab.get_base_editor() as CodeEdit if tab != null else null
		return code != null and code.get_signal_connection_list("symbol_lookup").size() >= 2
	, 2500)
	_check(ready and overlay != null and DisplayServer.get_name() == "headless",
		"object extension navigation needs two headless Kotlin tabs")
	if ready and overlay != null:
		var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
		var overlay_original := overlay.text
		var active_original := editor.text
		var source := """package test.project
import audit.nav.Tools.Rules.render as configure
import audit.nav.Tools.Rules.depth as height
fun inspect(text: TYPE) = CALL
"""
		var declarations := """object Tools {
    object Rules {
        fun String.render(
            exact: Int,
        ): String = this + exact
        val String.depth: Int get() = length
        private fun String.hidden(): Int = length
    }
}
"""
		var normal := "package audit.nav\n" + declarations
		var revised := "package audit.nav\n// moved the declarations without saving\n\n" + declarations
		var cases := [
			["String", "text.configure(7)", "configure", normal, "        fun String.render("],
			["String", "text.height", "height", normal, "        val String.depth: Int get() = length"],
			["String?", "text?.height", "height", revised, "        val String.depth: Int get() = length"],
			["String", "text.configure(exact = 7)", "exact", revised, "            exact: Int,"],
		]
		var results: Array[bool] = []
		for fixture in cases:
			overlay.text = fixture[3]
			var row: int = overlay.text.split("\n").find(fixture[4])
			overlay.set_caret_line(0, false)
			EditorInterface.edit_script(load(active_path), 1, 0, false)
			await _frames(8)
			var query := source.replace("TYPE", fixture[0]).replace("CALL", fixture[1])
			editor.text = query
			editor.symbol_lookup.emit(fixture[2], 3, editor.get_line(3).find(fixture[2]) + 1)
			var exact := await _until_ms(func():
				return scripts.get_current_script().resource_path == overlay_path and overlay.get_caret_line() == row
			, 18000)
			results.append(row >= 0 and exact and editor.text == query and overlay.text == fixture[3])
			await _frames(3)
		_check(results.count(true) == 4, "aliased object extension missed the precise authored declaration")
		EditorInterface.edit_script(load(active_path), 1, 0, false)
		await _frames(10)
		var base := EditorInterface.get_base_control()
		var refused := true
		for fixture in [
			[source.replace("CALL", "text.configure(true)"), "configure"],
			[source.replace("Rules.render as configure", "Rules.hidden as configure").replace("CALL", "text.configure()"), "configure"],
		]:
			editor.text = fixture[0].replace("TYPE", "String")
			refused = await _p5295_lookup_refused(editor, base, fixture[1], 3, editor.get_line(3).find(fixture[1]) + 1) and refused
		var unchanged := FileAccess.get_file_as_string(active_path) == active_disk and FileAccess.get_file_as_string(overlay_path) == overlay_disk
		_check(refused and unchanged, "invalid aliased object extension jumped or changed either disk file")
		print("KOTLIN_ANALYSIS_OBJECT_EXTENSION function=", results[0], " property=", results[1],
			" safe=", results[2], " parameter=", results[3], " refused=", refused, " disk=", unchanged)
		editor.text = active_original
		editor.tag_saved_version()
		overlay.text = overlay_original
		overlay.tag_saved_version()
		_check(scripts.close_file(active_path) == OK and scripts.close_file(overlay_path) == OK,
			"object extension fixture tabs did not close")
	await _frames(3)
	print("KOTLIN_ANALYSIS_OBJECT_EXTENSION_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_analysis_callback_argument() -> void:
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var overlay_path := "res://scripts/chain_middle.kt"
	var active_path := "res://scripts/debug_store.kt"
	var overlay_disk := FileAccess.get_file_as_string(overlay_path)
	var active_disk := FileAccess.get_file_as_string(active_path)
	EditorInterface.edit_script(load(overlay_path), 1, 0, false)
	await _frames(10)
	var overlay_tab := scripts.get_current_editor()
	var overlay := overlay_tab.get_base_editor() as CodeEdit if overlay_tab != null else null
	EditorInterface.edit_script(load(active_path), 1, 0, false)
	var ready := await _until_ms(func():
		var tab := scripts.get_current_editor()
		var code := tab.get_base_editor() as CodeEdit if tab != null else null
		return code != null and code.get_signal_connection_list("symbol_lookup").size() >= 2
	, 2500)
	_check(ready and overlay != null and DisplayServer.get_name() == "headless",
		"named callback argument lookup requires two headless Kotlin tabs")
	if ready and overlay != null:
		var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
		var overlay_original := overlay.text
		var active_original := editor.text
		var source := """package test.project
import audit.route.Permit
import audit.route.Router
import audit.route.ship as deliver
context(permit: Permit)
fun inspect(router: TYPE) = CALL
"""
		var declarations := """class Permit
class Router {
    fun route(
        destination: Int, // int
        block: (Int) -> String,
    ): String = block(destination)
    fun route(
        destination: String, // string
        block: (String) -> String,
    ): String = block(destination)
}
context(permit: Permit)
fun Router.ship(
    destination: Int, // extension
    block: (Int) -> String,
): String = block(destination)
"""
		var normal := "package audit.route\n" + declarations
		var revised := "package audit.route\n// shifted parameter locations\n\n" + declarations
		var cases := [
			["Router", "router.route(destination = 7) { it.toString() }", normal, "        destination: Int, // int"],
			["Router", 'router.route(destination = "west") { value: String -> value }', revised, "        destination: String, // string"],
			["Router?", "router?.route(destination = 7) { it.toString() }", revised, "        destination: Int, // int"],
			["Router", "router.deliver(destination = 7) { it.toString() }", revised, "    destination: Int, // extension"],
		]
		var results: Array[bool] = []
		for item in cases:
			overlay.text = item[2]
			var row: int = overlay.text.split("\n").find(item[3])
			overlay.set_caret_line(0, false)
			EditorInterface.edit_script(load(active_path), 1, 0, false)
			await _frames(8)
			var query := source.replace("TYPE", item[0]).replace("CALL", item[1])
			editor.text = query
			editor.symbol_lookup.emit("destination", 5, editor.get_line(5).find("destination") + 1)
			var opened := await _until_ms(func():
				return scripts.get_current_script().resource_path == overlay_path and overlay.get_caret_line() == row
			, 18000)
			results.append(row >= 0 and opened and editor.text == query and overlay.text == item[2])
			await _frames(3)
		_check(results.count(true) == 4, "named callback call missed its exact dirty parameter declaration")
		EditorInterface.edit_script(load(active_path), 1, 0, false)
		await _frames(10)
		var base := EditorInterface.get_base_control()
		var refused := true
		for invalid in [
			source.replace("CALL", "router.route(destination = 7) { it + 1 }"),
			source.replace("context(permit: Permit)", "").replace("CALL", "router.deliver(destination = 7) { it.toString() }"),
		]:
			editor.text = invalid.replace("TYPE", "Router")
			refused = await _p5295_lookup_refused(editor, base, "destination", 5, editor.get_line(5).find("destination") + 1) and refused
		var preserved := FileAccess.get_file_as_string(active_path) == active_disk and FileAccess.get_file_as_string(overlay_path) == overlay_disk
		_check(refused and preserved, "an invalid named callback call jumped or changed its source")
		print("KOTLIN_ANALYSIS_CALLBACK_ARGUMENT member_int=", results[0], " member_string=", results[1],
			" safe=", results[2], " contextual_alias=", results[3], " refused=", refused, " disk=", preserved)
		editor.text = active_original
		editor.tag_saved_version()
		overlay.text = overlay_original
		overlay.tag_saved_version()
		_check(scripts.close_file(active_path) == OK and scripts.close_file(overlay_path) == OK,
			"callback argument fixture tabs could not close")
	await _frames(3)
	print("KOTLIN_ANALYSIS_CALLBACK_ARGUMENT_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_analysis_qualified_argument() -> void:
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var overlay_path := "res://scripts/chain_middle.kt"
	var active_path := "res://scripts/debug_store.kt"
	var overlay_disk := FileAccess.get_file_as_string(overlay_path)
	var active_disk := FileAccess.get_file_as_string(active_path)
	EditorInterface.edit_script(load(overlay_path), 1, 0, false)
	await _frames(10)
	var overlay_tab := scripts.get_current_editor()
	var overlay := overlay_tab.get_base_editor() as CodeEdit if overlay_tab != null else null
	EditorInterface.edit_script(load(active_path), 1, 0, false)
	var ready := await _until_ms(func():
		var tab := scripts.get_current_editor()
		var code := tab.get_base_editor() as CodeEdit if tab != null else null
		return code != null and code.get_signal_connection_list("symbol_lookup").size() >= 2
	, 2500)
	_check(ready and overlay != null and DisplayServer.get_name() == "headless",
		"qualified argument lookup requires two headless Kotlin tabs")
	if ready and overlay != null:
		var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
		var overlay_original := overlay.text
		var active_original := editor.text
		var source := """package test.project
import audit.qualified.Worker
import audit.qualified.tune as adjust
fun inspect(worker: TYPE) = CALL
"""
		var declarations := """open class Parent {
    fun build(
        scale: Int,
    ) = scale
    fun build(
        scale: String,
    ) = scale.length
}
class Worker : Parent() {
    private fun hidden(scale: Int) = scale
}
fun Worker.tune(
    scale: Int,
) = scale
"""
		var normal := "package audit.qualified\n" + declarations
		var revised := "package audit.qualified\n// parameter declaration moved\n\n" + declarations
		var positive := [["Worker", "worker.build(scale = 7)", normal, 3],
			["Worker", 'worker.build(scale = "wide")', revised, 8],
			["Worker?", "worker?.build(scale = 7)", revised, 5],
			["Worker", "worker.adjust(scale = 7)", revised, 15]]
		var results: Array[bool] = []
		for item in positive:
			overlay.text = item[2]
			overlay.set_caret_line(0, false)
			EditorInterface.edit_script(load(active_path), 1, 0, false)
			await _frames(8)
			var query := source.replace("TYPE", item[0]).replace("CALL", item[1])
			editor.text = query
			editor.symbol_lookup.emit("scale", 3, editor.get_line(3).find("scale") + 1)
			var opened := await _until_ms(func():
				return scripts.get_current_script().resource_path == overlay_path and overlay.get_caret_line() == item[3]
			, 18000)
			results.append(opened and editor.text == query and overlay.text == item[2])
			await _frames(3)
		_check(results.count(true) == 4, "named receiver call missed the exact dirty parameter declaration")
		EditorInterface.edit_script(load(active_path), 1, 0, false)
		await _frames(10)
		var base := EditorInterface.get_base_control()
		var refused := true
		for invalid in ["worker.build(scale = true)", "worker.hidden(scale = 7)"]:
			editor.text = source.replace("TYPE", "Worker").replace("CALL", invalid)
			refused = await _p5295_lookup_refused(editor, base, "scale", 3, editor.get_line(3).find("scale") + 1) and refused
		var preserved := FileAccess.get_file_as_string(active_path) == active_disk and FileAccess.get_file_as_string(overlay_path) == overlay_disk
		_check(refused and preserved, "invalid named receiver call jumped or changed its source")
		print("KOTLIN_ANALYSIS_QUALIFIED_ARGUMENT inherited_int=", results[0], " inherited_string=", results[1],
			" safe=", results[2], " extension_alias=", results[3], " refused=", refused, " disk=", preserved)
		editor.text = active_original
		editor.tag_saved_version()
		overlay.text = overlay_original
		overlay.tag_saved_version()
		_check(scripts.close_file(active_path) == OK and scripts.close_file(overlay_path) == OK,
			"qualified argument fixture tabs could not close")
	await _frames(3)
	print("KOTLIN_ANALYSIS_QUALIFIED_ARGUMENT_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_analysis_member_invoke() -> void:
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var overlay_path := "res://scripts/chain_middle.kt"
	var active_path := "res://scripts/debug_store.kt"
	var overlay_disk := FileAccess.get_file_as_string(overlay_path)
	var active_disk := FileAccess.get_file_as_string(active_path)
	EditorInterface.edit_script(load(overlay_path), 1, 0, false)
	await _frames(10)
	var overlay_tab := scripts.get_current_editor()
	var overlay := overlay_tab.get_base_editor() as CodeEdit if overlay_tab != null else null
	EditorInterface.edit_script(load(active_path), 1, 0, false)
	var ready := await _until_ms(func():
		var tab := scripts.get_current_editor()
		var code := tab.get_base_editor() as CodeEdit if tab != null else null
		return code != null and code.get_signal_connection_list("symbol_lookup").size() >= 2
	, 2500)
	_check(ready and overlay != null and DisplayServer.get_name() == "headless",
		"member function value requires two headless Kotlin tabs")
	if ready and overlay != null:
		var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
		var original_overlay := overlay.text
		var original_active := editor.text
		var source := """package test.project
import analysis.callbacks.Holder
fun inspect(holder: TYPE) = CALL
"""
		var declarations := """class Configuration(val callback: (String) -> Int)
class Holder(val config: Configuration) {
    val callback: (Int) -> Int = { it }
    private val hidden: (Int) -> Int = { it }
}
"""
		var normal := "package analysis.callbacks\n" + declarations
		var revised := "package analysis.callbacks\n// moved without saving\n\n" + declarations
		var landed: Array[bool] = []
		var calls := [["Holder", "holder.callback(7)", normal, 3],
			["Holder", 'holder.config.callback("value")', revised, 3],
			["Holder?", "holder?.callback(7)", revised, 5]]
		for fixture in calls:
			overlay.text = fixture[2]
			overlay.set_caret_line(0, false)
			EditorInterface.edit_script(load(active_path), 1, 0, false)
			await _frames(10)
			var query := source.replace("TYPE", fixture[0]).replace("CALL", fixture[1])
			editor.text = query
			editor.symbol_lookup.emit("callback", 2, editor.get_line(2).find("callback") + 1)
			var exact := await _until_ms(func():
				return scripts.get_current_script().resource_path == overlay_path and overlay.get_caret_line() == fixture[3]
			, 18000)
			landed.append(exact and editor.text == query and overlay.text == fixture[2])
			await _frames(3)
		_check(landed.count(true) == 3, "function-valued member calls missed the exact dirty declaration")
		EditorInterface.edit_script(load(active_path), 1, 0, false)
		await _frames(10)
		var base := EditorInterface.get_base_control()
		var refused := true
		for invalid in [["holder.config.callback(true)", "callback"], ["holder.hidden(7)", "hidden"]]:
			editor.text = source.replace("TYPE", "Holder").replace("CALL", invalid[0])
			refused = await _p5295_lookup_refused(editor, base, invalid[1], 2, editor.get_line(2).find(invalid[1]) + 1) and refused
		var unchanged := FileAccess.get_file_as_string(active_path) == active_disk and FileAccess.get_file_as_string(overlay_path) == overlay_disk
		_check(refused and unchanged, "invalid member function call changed the editor selection or files")
		print("KOTLIN_ANALYSIS_MEMBER_INVOKE direct=", landed[0], " constructor_property=", landed[1],
			" safe=", landed[2], " refused=", refused, " disk=", unchanged)
		editor.text = original_active
		editor.tag_saved_version()
		overlay.text = original_overlay
		overlay.tag_saved_version()
		_check(scripts.close_file(active_path) == OK and scripts.close_file(overlay_path) == OK,
			"member function value fixture tabs could not close")
	await _frames(3)
	print("KOTLIN_ANALYSIS_MEMBER_INVOKE_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_analysis_implicit_extension_property() -> void:
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var overlay_path := "res://scripts/chain_middle.kt"
	var active_path := "res://scripts/debug_store.kt"
	var overlay_disk := FileAccess.get_file_as_string(overlay_path)
	var active_disk := FileAccess.get_file_as_string(active_path)
	EditorInterface.edit_script(load(overlay_path), 1, 0, false)
	await _frames(10)
	var overlay_tab := scripts.get_current_editor()
	var overlay := overlay_tab.get_base_editor() as CodeEdit if overlay_tab != null else null
	EditorInterface.edit_script(load(active_path), 1, 0, false)
	var ready := await _until_ms(func():
		var tab := scripts.get_current_editor()
		var code := tab.get_base_editor() as CodeEdit if tab != null else null
		return code != null and code.get_signal_connection_list("symbol_lookup").size() >= 2
	, 2500)
	_check(ready and overlay != null and DisplayServer.get_name() == "headless",
		"implicit extension property requires two headless Kotlin tabs")
	if ready and overlay != null:
		var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
		var overlay_original := overlay.text
		var active_original := editor.text
		var base := EditorInterface.get_base_control()
		var source := """package test.project
import analysis.lexical.notch as scale
import analysis.lexical.fixed
fun String.inspect() BODY
"""
		var declarations := """var String.notch: Int
    get() = length
    set(value) { require(value >= 0) }
val String.fixed: Int
    get() = length
"""
		var normal := "package analysis.lexical\n" + declarations
		var revised := "package analysis.lexical\n// declaration moved\n\n" + declarations
		var landed: Array[bool] = []
		for fixture in [["= scale", normal, 1], ["{ scale = 4 }", revised, 3], ["{ scale += 2 }", revised, 3]]:
			overlay.text = fixture[1]
			overlay.set_caret_line(0, false)
			EditorInterface.edit_script(load(active_path), 1, 0, false)
			await _frames(10)
			var query := source.replace("BODY", fixture[0])
			editor.text = query
			editor.symbol_lookup.emit("scale", 3, editor.get_line(3).find("scale") + 1)
			var exact := await _until_ms(func():
				return scripts.get_current_script().resource_path == overlay_path and overlay.get_caret_line() == fixture[2]
			, 18000)
			landed.append(exact and editor.text == query and overlay.text == fixture[1])
			await _frames(3)
		_check(landed.count(true) == 3, "implicit extension property missed its dirty declaration")
		EditorInterface.edit_script(load(active_path), 1, 0, false)
		await _frames(10)
		var refused := true
		for invalid in [[source.replace("BODY", "{ fixed = 4 }"), "fixed"],
			[source.replace("String.inspect", "Int.inspect").replace("BODY", "= scale"), "scale"]]:
			editor.text = invalid[0]
			refused = await _p5295_lookup_refused(editor, base, invalid[1], 3, editor.get_line(3).find(invalid[1]) + 1) and refused
		var disk_preserved := FileAccess.get_file_as_string(overlay_path) == overlay_disk and FileAccess.get_file_as_string(active_path) == active_disk
		_check(refused and disk_preserved, "invalid extension property access jumped or changed a disk file")
		print("KOTLIN_ANALYSIS_IMPLICIT_EXTENSION_PROPERTY read=", landed[0], " write=", landed[1],
			" compound=", landed[2], " refused=", refused, " disk=", disk_preserved)
		editor.text = active_original
		editor.tag_saved_version()
		overlay.text = overlay_original
		overlay.tag_saved_version()
		_check(scripts.close_file(active_path) == OK and scripts.close_file(overlay_path) == OK,
			"implicit extension property fixture tabs could not close")
	await _frames(3)
	print("KOTLIN_ANALYSIS_IMPLICIT_EXTENSION_PROPERTY_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_analysis_implicit_extension() -> void:
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var overlay_path := "res://scripts/chain_middle.kt"
	var active_path := "res://scripts/debug_store.kt"
	var overlay_disk := FileAccess.get_file_as_string(overlay_path)
	var active_disk := FileAccess.get_file_as_string(active_path)
	EditorInterface.edit_script(load(overlay_path), 1, 0, false)
	await _frames(10)
	var overlay_tab := scripts.get_current_editor()
	var overlay := overlay_tab.get_base_editor() as CodeEdit if overlay_tab != null else null
	EditorInterface.edit_script(load(active_path), 1, 0, false)
	var ready := await _until_ms(func():
		var tab := scripts.get_current_editor()
		var code := tab.get_base_editor() as CodeEdit if tab != null else null
		return code != null and code.get_signal_connection_list("symbol_lookup").size() >= 2
	, 2500)
	_check(ready and overlay != null and DisplayServer.get_name() == "headless", "implicit extension requires two headless Kotlin tabs")
	if ready and overlay != null:
		var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
		var overlay_original := overlay.text
		var active_original := editor.text
		var base := EditorInterface.get_base_control()
		var source := """package test.project
import analysis.lexical.markArg as mark
fun String.inspect() = mark(7)
"""
		var declarations := 'fun String.markArg(value: Int): String = value.toString()\nfun String.markArg(value: String): String = value\n'
		var overlay_source := "package analysis.lexical\n" + declarations
		var revised_source := "package analysis.lexical\n// moved without saving\n\n" + declarations
		var landed: Array[bool] = []
		for fixture in [[source, overlay_source, 1], [source.replace("mark(7)", 'mark("value")'), revised_source, 4]]:
			overlay.text = fixture[1]
			overlay.set_caret_line(0, false)
			EditorInterface.edit_script(load(active_path), 1, 0, false)
			await _frames(10)
			editor.text = fixture[0]
			editor.symbol_lookup.emit("mark", 2, editor.get_line(2).find("mark") + 1)
			var exact := await _until_ms(func():
				return scripts.get_current_script().resource_path == overlay_path and overlay.get_caret_line() == fixture[2]
			, 18000)
			landed.append(exact and editor.text == fixture[0] and overlay.text == fixture[1])
			await _frames(3)
		_check(landed.count(true) == 2, "implicit receiver did not open the revised dirty extension declaration")
		EditorInterface.edit_script(load(active_path), 1, 0, false)
		await _frames(10)
		var refused := true
		for invalid in [source.replace("String.inspect", "Int.inspect"), source.replace("mark(7)", "mark(true)")]:
			editor.text = invalid
			refused = await _p5295_lookup_refused(editor, base, "mark", 2, editor.get_line(2).find("mark") + 1) and refused
		var disk_preserved := FileAccess.get_file_as_string(overlay_path) == overlay_disk and FileAccess.get_file_as_string(active_path) == active_disk
		_check(refused and disk_preserved, "invalid implicit extension call jumped or changed a disk file")
		print("KOTLIN_ANALYSIS_IMPLICIT_EXTENSION initial=", landed[0], " revised=", landed[1],
			" refused=", refused, " disk=", disk_preserved)
		editor.text = active_original
		editor.tag_saved_version()
		overlay.text = overlay_original
		overlay.tag_saved_version()
		_check(scripts.close_file(active_path) == OK and scripts.close_file(overlay_path) == OK,
			"implicit extension fixture tabs could not close")
	await _frames(3)
	print("KOTLIN_ANALYSIS_IMPLICIT_EXTENSION_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_analysis_same_buffer_call() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	var ready := await _until_ms(func():
		var tab := scripts.get_current_editor()
		var code := tab.get_base_editor() as CodeEdit if tab != null else null
		return code != null and code.get_signal_connection_list("symbol_lookup").size() >= 2
	, 2500)
	_check(ready and DisplayServer.get_name() == "headless", "same-buffer call requires headless Kotlin CodeEdit")
	if ready:
		var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
		var original := editor.text
		var base := EditorInterface.get_base_control()
		var source := """package test.project

fun choose(value: Int): String = "number"
fun choose(value: String): String = "text"
fun maybe(value: Int?): String = "optional number"
fun maybe(value: String?): String = "optional text"
fun inspect() = BODY
"""
		var direct := source.replace("BODY", "choose(7)")
		var direct_jump := await _analysis_probe_lookup(editor, direct, "choose", 6, 2)
		direct_jump = direct_jump and editor.text == direct
		var qualified := source.replace("BODY", 'test.project.choose("value")')
		var qualified_jump := await _analysis_probe_lookup(editor, qualified, "choose", 6, 3)
		qualified_jump = qualified_jump and editor.text == qualified
		var aliased := source.replace("package test.project\n\n", "package test.project\nimport test.project.choose as nearAlias\n") \
			.replace("BODY", 'nearAlias("value")')
		var alias_jump := await _analysis_probe_lookup(editor, aliased, "nearAlias", 6, 3)
		alias_jump = alias_jump and editor.text == aliased
		_check(direct_jump and qualified_jump and alias_jump, "a same-buffer call selected the wrong overload")
		var refused := true
		for fixture in [["choose(true)", "choose"], ["maybe(null)", "maybe"]]:
			editor.text = source.replace("BODY", fixture[0])
			refused = await _p5295_lookup_refused(editor, base, fixture[1], 6, editor.get_line(6).find(fixture[1]) + 1) and refused
		_check(refused, "a wrong or ambiguous same-buffer call opened a destination")
		print("KOTLIN_ANALYSIS_SAME_BUFFER_CALL direct=", direct_jump, " qualified=", qualified_jump,
			" alias=", alias_jump, " refused=", refused)
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK and FileAccess.get_file_as_string(path) == disk,
			"same-buffer call lookup changed the original project source")
	await _frames(3)
	print("KOTLIN_ANALYSIS_SAME_BUFFER_CALL_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_analysis_smart_cast_argument() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	var ready := await _until_ms(func():
		var tab := scripts.get_current_editor()
		var code := tab.get_base_editor() as CodeEdit if tab != null else null
		return code != null and code.get_signal_connection_list("symbol_lookup").size() >= 2
	, 2500)
	_check(ready and DisplayServer.get_name() == "headless", "smart-cast argument requires headless Kotlin CodeEdit")
	if ready:
		var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
		var original := editor.text
		var base := EditorInterface.get_base_control()
		var source := """package test.project
import sdk.editor.members.Outer
fun inspect(palette: Outer.Palette, input: Any?, number: Int?) = BODY
"""
		var type_test := await _analysis_source_preview(editor, base,
			source.replace("BODY", 'if (input is String) palette.format(input) else ""'), 5)
		var null_test := await _analysis_source_preview(editor, base,
			source.replace("BODY", 'if (number != null) palette.format(number) else ""'), 4)
		var property := await _analysis_source_preview(editor, base,
			source.replace("BODY", 'if (palette.maybeTitle != null) palette.format(palette.maybeTitle) else ""'), 5)
		_check(type_test and null_test and property, "a stable smart-cast argument selected the wrong overload")
		var refused := true
		for fixture in [
			"palette.format(input)",
			'if (palette.looseTitle != null) palette.format(palette.looseTitle) else ""',
		]:
			editor.text = source.replace("BODY", fixture)
			refused = await _p5295_lookup_refused(editor, base, "format", 2, editor.get_line(2).find("format") + 1) and refused
		_check(refused, "an unrefined or unstable read opened a destination")
		print("KOTLIN_ANALYSIS_SMART_CAST_ARGUMENT type=", type_test, " null=", null_test,
			" property=", property, " refused=", refused)
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK and FileAccess.get_file_as_string(path) == disk,
			"smart-cast argument lookup changed the original project source")
	await _frames(3)
	print("KOTLIN_ANALYSIS_SMART_CAST_ARGUMENT_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_analysis_call_receiver() -> void:
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	var ready := await _until_ms(func():
		var tab := scripts.get_current_editor()
		var code := tab.get_base_editor() as CodeEdit if tab != null else null
		return code != null and code.get_signal_connection_list("symbol_lookup").size() >= 2
	, 2500)
	_check(ready and DisplayServer.get_name() == "headless", "call receivers require headless Kotlin CodeEdit")
	if ready:
		var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
		var original := editor.text
		var base := EditorInterface.get_base_control()
		var source := """package test.project
import sdk.editor.members.Outer
class Provider { fun create(): Outer.Palette? = Outer.Palette() }
class Holder(val palette: Outer.Palette = Outer.Palette())
fun create(seed: Int) = Outer.Palette()
fun inspect(provider: Provider) = BODY
"""
		var cases := [
			["create(7).format(7)", 4, "format"],
			['Outer.Palette().format("text")', 5, "format"],
			['provider.create()?.format("text")', 5, "format"],
			["Holder().palette.title", 12, "title"],
		]
		var landed: Array[bool] = []
		for fixture in cases:
			var query := source.replace("BODY", fixture[0])
			landed.append(await _analysis_source_preview(editor, base, query, fixture[1], fixture[2], "AnalysisMembers.kt", 5))
		_check(landed.count(true) == 4, "call receivers missed the precise authored method or property")
		var refused := true
		for invalid in ["create(true).format(7)", "provider.create().format(7)"]:
			editor.text = source.replace("BODY", invalid)
			refused = await _p5295_lookup_refused(editor, base, "format", 5, editor.get_line(5).find("format") + 1) and refused
		var unchanged := FileAccess.get_file_as_string(path) == disk
		_check(refused and unchanged, "an invalid receiver navigated or changed the disk source")
		print("KOTLIN_ANALYSIS_CALL_RECEIVER factory=", landed[0], " constructor=", landed[1],
			" nullable_factory=", landed[2], " property_chain=", landed[3], " refused=", refused, " disk=", unchanged)
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK, "could not close the call receiver tab")
	await _frames(3)
	print("KOTLIN_ANALYSIS_CALL_RECEIVER_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_analysis_branch_argument() -> void:
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	var ready := await _until_ms(func():
		var tab := scripts.get_current_editor()
		var code := tab.get_base_editor() as CodeEdit if tab != null else null
		return code != null and code.get_signal_connection_list("symbol_lookup").size() >= 2
	, 2500)
	_check(ready and DisplayServer.get_name() == "headless", "branch arguments require headless Kotlin CodeEdit")
	if ready:
		var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
		var original := editor.text
		var base := EditorInterface.get_base_control()
		var source := """package test.project
import sdk.editor.members.Outer
enum class Mode { FIXED, ALTERNATE }
fun inspect(palette: Outer.Palette, mode: Mode, input: Any?, enabled: Boolean, keys: Map<String, Int>) = BODY
"""
		var cases := [
			["palette.format(if (enabled && input is String) input else palette.title)", 5],
			['palette.format(when (mode) { Mode.FIXED -> keys["row"] ?: 0; Mode.ALTERNATE -> palette.title.length })', 4],
			["palette.format(value = when (val item = input) { is String -> item; else -> palette.captionFor(2) })", 5],
			["palette.format(if (enabled) { val local = palette.captionFor(2); local } else palette.descriptor.text)", 5],
			['palette.format(when { input is String -> input; else -> palette.title })', 5],
		]
		var landed: Array[bool] = []
		for fixture in cases:
			var query := source.replace("BODY", fixture[0])
			landed.append(await _analysis_source_preview(editor, base, query, fixture[1], "format", "AnalysisMembers.kt", 3))
		_check(landed.count(true) == 5, "a typed branch argument missed its exact overload")
		var refused := true
		for invalid in [
			"palette.format(when (mode) { Mode.FIXED -> 7 })",
			"palette.format(if (enabled) palette.descriptor.hiddenText else palette.title)",
			"palette.format(if (enabled) palette.title else 7)",
		]:
			editor.text = source.replace("BODY", invalid)
			refused = await _p5295_lookup_refused(editor, base, "format", 3, editor.get_line(3).find("format") + 1) and refused
		var unchanged := FileAccess.get_file_as_string(path) == disk
		_check(refused and unchanged, "an invalid branch argument navigated or changed the disk source")
		print("KOTLIN_ANALYSIS_BRANCH_ARGUMENT smart_cast=", landed[0], " exhaustive_enum=", landed[1],
			" subject_binding=", landed[2], " block=", landed[3], " subjectless=", landed[4],
			" refused=", refused, " disk=", unchanged)
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK, "could not close the branch argument tab")
	await _frames(3)
	print("KOTLIN_ANALYSIS_BRANCH_ARGUMENT_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_analysis_elvis_argument() -> void:
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	var ready := await _until_ms(func():
		var tab := scripts.get_current_editor()
		var code := tab.get_base_editor() as CodeEdit if tab != null else null
		return code != null and code.get_signal_connection_list("symbol_lookup").size() >= 2
	, 2500)
	_check(ready and DisplayServer.get_name() == "headless", "Elvis arguments require headless Kotlin CodeEdit")
	if ready:
		var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
		var original := editor.text
		var base := EditorInterface.get_base_control()
		var source := """package test.project
import sdk.editor.members.Outer
fun inspect(palette: Outer.Palette, other: Outer.Palette?, input: String?, keys: Map<String, Int>): String { return BODY }
"""
		var cases := [
			['palette.format(input ?: "fallback")', 5],
			["palette.format(value = other?.title ?: palette.descriptor.text)", 5],
			['palette.format(keys["row"] ?: 7)', 4],
			['palette.format(input ?: return "none")', 5],
		]
		var landed: Array[bool] = []
		for fixture in cases:
			var query := source.replace("BODY", fixture[0])
			landed.append(await _analysis_source_preview(editor, base, query, fixture[1]))
		_check(landed.count(true) == 4, "an Elvis argument missed its exact overload")
		var refused := true
		for invalid in [
			"palette.format(input ?: 7)",
			"palette.format(input ?: palette.descriptor.hiddenText)",
		]:
			editor.text = source.replace("BODY", invalid)
			refused = await _p5295_lookup_refused(editor, base, "format", 2, editor.get_line(2).find("format") + 1) and refused
		var unchanged := FileAccess.get_file_as_string(path) == disk
		_check(refused and unchanged, "an invalid Elvis argument navigated or changed its source file")
		print("KOTLIN_ANALYSIS_ELVIS_ARGUMENT local=", landed[0], " safe_property=", landed[1],
			" map=", landed[2], " early_return=", landed[3], " refused=", refused, " disk=", unchanged)
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK, "could not close the Elvis argument tab")
	await _frames(3)
	print("KOTLIN_ANALYSIS_ELVIS_ARGUMENT_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_analysis_explicit_read_argument() -> void:
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	var ready := await _until_ms(func():
		var tab := scripts.get_current_editor()
		var code := tab.get_base_editor() as CodeEdit if tab != null else null
		return code != null and code.get_signal_connection_list("symbol_lookup").size() >= 2
	, 2500)
	_check(ready and DisplayServer.get_name() == "headless", "typed explicit arguments require headless Kotlin CodeEdit")
	if ready:
		var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
		var original := editor.text
		var base := EditorInterface.get_base_control()
		var source := """package test.project
import sdk.editor.members.Outer
fun inspect(palette: Outer.Palette, input: Any?, text: String?) = BODY
"""
		var cases := [
			["palette.format(input as Int)", 4, "format"],
			["palette.formatOptional(value = input as? String)", 11, "formatOptional"],
			["palette.format(text!!)", 5, "format"],
			['palette.format(try { palette.captionFor(7) } catch (failure: IllegalArgumentException) { "fallback" })', 5, "format"],
		]
		var landed: Array[bool] = []
		for fixture in cases:
			var query := source.replace("BODY", fixture[0])
			landed.append(await _analysis_source_preview(editor, base, query, fixture[1], fixture[2]))
		_check(landed.count(true) == 4, "an explicitly typed argument missed its exact overload")
		var refused := true
		for invalid in [
			"palette.format(input as MissingType)",
			'palette.format(try { 7 } catch (failure: IllegalArgumentException) { "incompatible" })',
		]:
			editor.text = source.replace("BODY", invalid)
			refused = await _p5295_lookup_refused(editor, base, "format", 2, editor.get_line(2).find("format") + 1) and refused
		var unchanged := FileAccess.get_file_as_string(path) == disk
		_check(refused and unchanged, "an incompatible explicit argument navigated or changed the source file")
		print("KOTLIN_ANALYSIS_EXPLICIT_READ_ARGUMENT cast=", landed[0], " safe_cast=", landed[1],
			" asserted=", landed[2], " try_catch=", landed[3], " refused=", refused, " disk=", unchanged)
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK, "could not close the typed argument tab")
	await _frames(3)
	print("KOTLIN_ANALYSIS_EXPLICIT_READ_ARGUMENT_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_analysis_string_template_argument() -> void:
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	var ready := await _until_ms(func():
		var tab := scripts.get_current_editor()
		var code := tab.get_base_editor() as CodeEdit if tab != null else null
		return code != null and code.get_signal_connection_list("symbol_lookup").size() >= 2
	, 2500)
	_check(ready and DisplayServer.get_name() == "headless", "interpolated argument requires headless Kotlin CodeEdit")
	if ready:
		var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
		var original := editor.text
		var base := EditorInterface.get_base_control()
		var source := """package test.project
import sdk.editor.members.Outer
fun inspect(palette: Outer.Palette, label: String, values: List<Int>, row: Int) = BODY
"""
		var cases := [
			'palette.format("label: $label")',
			'palette.format("${palette.descriptor.text}")',
			'palette.format(value = "item ${values[row]}")',
			'palette.format("""items:\n${values[row]}""")',
		]
		var landed: Array[bool] = []
		for fixture in cases:
			var query := source.replace("BODY", fixture)
			landed.append(await _analysis_source_preview(editor, base, query, 5))
		_check(landed.count(true) == 4, "template arguments selected the wrong overload")
		var refused := true
		for invalid in ['palette.format("$missing")', 'palette.format("${palette.descriptor.hiddenText}")']:
			editor.text = source.replace("BODY", invalid)
			refused = await _p5295_lookup_refused(editor, base, "format", 2, editor.get_line(2).find("format") + 1) and refused
		var unchanged := FileAccess.get_file_as_string(path) == disk
		_check(refused and unchanged, "an invalid template navigated or changed the source file")
		print("KOTLIN_ANALYSIS_STRING_TEMPLATE_ARGUMENT short=", landed[0], " braced=", landed[1],
			" named=", landed[2], " raw=", landed[3], " refused=", refused, " disk=", unchanged)
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK, "could not close the interpolated argument tab")
	await _frames(3)
	print("KOTLIN_ANALYSIS_STRING_TEMPLATE_ARGUMENT_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_analysis_index_argument() -> void:
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	var ready := await _until_ms(func():
		var tab := scripts.get_current_editor()
		var code := tab.get_base_editor() as CodeEdit if tab != null else null
		return code != null and code.get_signal_connection_list("symbol_lookup").size() >= 2
	, 2500)
	_check(ready and DisplayServer.get_name() == "headless", "indexed argument requires headless Kotlin CodeEdit")
	if ready:
		var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
		var original := editor.text
		var base := EditorInterface.get_base_control()
		var source := """package test.project
import sdk.editor.members.Outer
class Grid {
    operator fun get(x: Int, y: Int): String = "cell"
    operator fun get(x: String, y: Int): Int = y
}
fun inspect(palette: Outer.Palette, cells: List<String>, numbers: IntArray, keys: Map<String, String>, grid: Grid, row: Int) = BODY
"""
		var cases := [
			["palette.format(cells[row])", 5, "format"],
			["palette.format(numbers[0])", 4, "format"],
			['palette.formatOptional(keys["title"])', 11, "formatOptional"],
			['palette.format(grid["column", row])', 4, "format"],
		]
		var landed: Array[bool] = []
		for fixture in cases:
			var query := source.replace("BODY", fixture[0])
			landed.append(await _analysis_source_preview(editor, base, query, fixture[1], fixture[2], "AnalysisMembers.kt", 6))
		_check(landed.count(true) == 4, "indexed arguments selected the wrong overload")
		var refused := true
		for invalid in ['palette.format(cells["wrong"])', 'palette.format(keys["title"])']:
			editor.text = source.replace("BODY", invalid)
			refused = await _p5295_lookup_refused(editor, base, "format", 6, editor.get_line(6).find("format") + 1) and refused
		var unchanged := FileAccess.get_file_as_string(path) == disk
		_check(refused and unchanged, "an invalid indexed argument navigated or changed the source file")
		print("KOTLIN_ANALYSIS_INDEX_ARGUMENT list=", landed[0], " primitive_array=", landed[1],
			" nullable_map=", landed[2], " overloaded_multi_index=", landed[3], " refused=", refused, " disk=", unchanged)
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK, "could not close the indexed argument tab")
	await _frames(3)
	print("KOTLIN_ANALYSIS_INDEX_ARGUMENT_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_analysis_local_read_argument() -> void:
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	var ready := await _until_ms(func():
		var tab := scripts.get_current_editor()
		var code := tab.get_base_editor() as CodeEdit if tab != null else null
		return code != null and code.get_signal_connection_list("symbol_lookup").size() >= 2
	, 2500)
	_check(ready and DisplayServer.get_name() == "headless", "local argument requires headless Kotlin CodeEdit")
	if ready:
		var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
		var original := editor.text
		var base := EditorInterface.get_base_control()
		var source := """package test.project
import sdk.editor.members.Outer
fun inspect(palette: Outer.Palette, other: Outer.Palette?, enabled: Boolean): String { BODY }
"""
		var cases := [
			["val cached = palette.captionFor(2); return palette.format(cached)", 5],
			["val cached = palette.descriptor.text; return palette.format(cached)", 5],
			["val cached = if (enabled) 7 else 2; return palette.format(cached)", 4],
			['val cached = other?.title; return if (cached != null) palette.format(cached) else ""', 5],
		]
		var landed: Array[bool] = []
		for fixture in cases:
			var query := source.replace("BODY", fixture[0])
			landed.append(await _analysis_source_preview(editor, base, query, fixture[1]) and editor.text == query)
		_check(landed.count(true) == 4, "stable local arguments selected the wrong overload")
		var refused := true
		for invalid in [
			"val cached = enabled; return palette.format(cached)",
			"val cached = other?.title; return palette.format(cached)",
		]:
			editor.text = source.replace("BODY", invalid)
			refused = await _p5295_lookup_refused(editor, base, "format", 2, editor.get_line(2).find("format") + 1) and refused
		var unchanged := FileAccess.get_file_as_string(path) == disk
		_check(refused and unchanged, "an incompatible stable local argument navigated or changed the source file")
		print("KOTLIN_ANALYSIS_LOCAL_READ_ARGUMENT call=", landed[0], " property=", landed[1],
			" computed=", landed[2], " smart_cast=", landed[3], " refused=", refused, " disk=", unchanged)
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK, "could not close the local argument tab")
	await _frames(3)
	print("KOTLIN_ANALYSIS_LOCAL_READ_ARGUMENT_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_analysis_read_argument() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	var ready := await _until_ms(func():
		var tab := scripts.get_current_editor()
		var code := tab.get_base_editor() as CodeEdit if tab != null else null
		return code != null and code.get_signal_connection_list("symbol_lookup").size() >= 2
	, 2500)
	_check(ready and DisplayServer.get_name() == "headless", "read argument requires headless Kotlin CodeEdit")
	if ready:
		var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
		var original := editor.text
		var base := EditorInterface.get_base_control()
		var source := """package test.project
import sdk.editor.members.Outer
fun inspect(palette: Outer.Palette, other: Outer.Palette?, number: Int) = palette.format(number)
"""
		var parameter := await _analysis_source_preview(editor, base, source, 4)
		var property_chain := await _analysis_source_preview(editor, base, source.replace("format(number)",
			"format(palette.descriptor.text)"), 5)
		var safe_property := await _analysis_source_preview(editor, base, source.replace("format(number)",
			"formatOptional(other?.title)"), 11, "formatOptional")
		_check(parameter and property_chain and safe_property, "a typed read argument selected the wrong overload")
		var refused := true
		for fixture in [
			"format(palette.descriptor.hiddenText)",
			"format(other?.title)",
		]:
			editor.text = source.replace("format(number)", fixture)
			refused = await _p5295_lookup_refused(editor, base, "format", 2, editor.get_line(2).find("format") + 1) and refused
		_check(refused, "an inaccessible or nullable read argument opened a destination")
		print("KOTLIN_ANALYSIS_READ_ARGUMENT parameter=", parameter, " chain=", property_chain,
			" safe=", safe_property, " refused=", refused)
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK and FileAccess.get_file_as_string(path) == disk,
			"read argument lookup changed the original project source")
	await _frames(3)
	print("KOTLIN_ANALYSIS_READ_ARGUMENT_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_analysis_safe_argument() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	var ready := await _until_ms(func():
		var tab := scripts.get_current_editor()
		var code := tab.get_base_editor() as CodeEdit if tab != null else null
		return code != null and code.get_signal_connection_list("symbol_lookup").size() >= 2
	, 2500)
	_check(ready and DisplayServer.get_name() == "headless", "safe argument requires headless Kotlin CodeEdit")
	if ready:
		var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
		var original := editor.text
		var base := EditorInterface.get_base_control()
		var source := """package test.project
import sdk.editor.members.Outer
fun inspect(palette: Outer.Palette, other: Outer.Palette?) = palette.format(palette.captionFor(2))
"""
		var direct := await _analysis_source_preview(editor, base, source, 5)
		var nullable := await _analysis_source_preview(editor, base,
			source.replace("format(palette.captionFor(2))", "formatOptional(other?.captionFor(2))"), 11, "formatOptional")
		var fallback := await _analysis_source_preview(editor, base,
			source.replace("format(palette.captionFor(2))", 'format(other?.captionFor(2) ?: "fallback")'), 5)
		_check(direct and nullable and fallback, "safe or Elvis argument selected the wrong overload")
		var refused := true
		for fixture in [
			"format(other?.captionFor(2))",
			"format(other?.captionFor(2) ?: 3)",
		]:
			editor.text = source.replace("format(palette.captionFor(2))", fixture)
			refused = await _p5295_lookup_refused(editor, base, "format", 2, editor.get_line(2).find("format") + 1) and refused
		_check(refused, "incompatible safe or Elvis argument opened a destination")
		print("KOTLIN_ANALYSIS_SAFE_ARGUMENT direct=", direct, " nullable=", nullable, " elvis=", fallback, " refused=", refused)
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK and FileAccess.get_file_as_string(path) == disk,
			"safe argument lookup changed the original project source")
	await _frames(3)
	print("KOTLIN_ANALYSIS_SAFE_ARGUMENT_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_analysis_conditional_call() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	var ready := await _until_ms(func():
		var tab := scripts.get_current_editor()
		var code := tab.get_base_editor() as CodeEdit if tab != null else null
		return code != null and code.get_signal_connection_list("symbol_lookup").size() >= 2
	, 2500)
	_check(ready and DisplayServer.get_name() == "headless", "conditional call requires headless Kotlin CodeEdit")
	if ready:
		var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
		var original := editor.text
		var base := EditorInterface.get_base_control()
		var source := """package test.project
import sdk.editor.members.Outer
fun inspect(palette: Outer.Palette, flag: Boolean) = palette.format(7)
fun chooseNumber(): Int = 7
"""
		var arithmetic := await _analysis_source_preview(editor, base, source.replace("format(7)", "format(3 + 4)"), 4)
		var conditional := await _analysis_source_preview(editor, base,
			source.replace("format(7)", "format(if (flag) 7 else 9)"), 4)
		var cases := await _analysis_source_preview(editor, base,
			source.replace("format(7)", 'format(when (3) { 1, 3 -> "yes"; else -> "no" })'), 5)
		var nested := await _analysis_source_preview(editor, base,
			source.replace("format(7)", "format(chooseNumber())"), 4)
		var qualified_nested := await _analysis_source_preview(editor, base,
			source.replace("format(7)", "format(palette.captionFor(2))"), 5)
		_check(arithmetic and conditional and cases and nested and qualified_nested,
			"computed argument selected the wrong overload")
		var refused := true
		for fixture in [
			"format(if (flag) 7 else unavailable)",
			"format(when (3) { 2 -> 7 })",
			"format(palette.captionFor(true))",
		]:
			editor.text = source.replace("format(7)", fixture)
			refused = await _p5295_lookup_refused(editor, base, "format", 2, editor.get_line(2).find("format") + 1) and refused
		_check(refused, "invalid computed argument opened a destination")
		print("KOTLIN_ANALYSIS_CONDITIONAL_CALL arithmetic=", arithmetic, " if=", conditional, " when=", cases,
			" nested=", nested, " qualified_nested=", qualified_nested, " refused=", refused)
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK and FileAccess.get_file_as_string(path) == disk,
			"conditional call lookup changed the original project source")
	await _frames(3)
	print("KOTLIN_ANALYSIS_CONDITIONAL_CALL_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_analysis_member_lookup() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	var ready := await _until_ms(func():
		var tab := scripts.get_current_editor()
		var current := scripts.get_current_script()
		var code := tab.get_base_editor() as CodeEdit if tab != null else null
		return (current != null and current.resource_path == path and code != null
			and code.get_signal_connection_list("symbol_lookup").size() >= 2)
	, 2500)
	_check(ready and DisplayServer.get_name() == "headless", "member lookup requires headless Kotlin CodeEdit")
	if ready:
		var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
		var original := editor.text
		var base := EditorInterface.get_base_control()
		var source := """package test.project
import sdk.editor.members.Outer
fun inspect(palette: Outer.Palette) = palette.format(7)
"""
		var direct := await _analysis_source_preview(editor, base, source, 4)
		var revised := await _analysis_source_preview(editor, base, source.replace("format(7)", "format(\"text\")"), 5)
		var safe := await _analysis_source_preview(editor, base, source.replace("Palette)", "Palette?)").replace("palette.", "palette?."), 4)
		var arithmetic := await _analysis_source_preview(editor, base, source.replace("format(7)", "format(2 + 5)"), 4)
		var parenthesized := await _analysis_source_preview(editor, base, source.replace("format(7)", 'format(("te" + "xt"))'), 5)
		_check(direct and revised and safe and arithmetic and parenthesized,
			"Analysis API member lookup lost the receiver or selected the wrong overload")
		var refused := true
		for fixture in [
			[source.replace("Palette)", "Palette?)"), "format"],
			[source.replace("format(7)", "ambiguous(null)"), "ambiguous"],
			[source.replace("format(7)", "hidden(7)"), "hidden"],
			[source.replace("format(7)", "format(2 + unavailable)"), "format"],
		]:
			editor.text = fixture[0]
			var symbol: String = fixture[1]
			refused = await _p5295_lookup_refused(editor, base, symbol, 2, editor.get_line(2).find(symbol) + 1) and refused
		_check(refused, "invalid, invisible or ambiguous member lookup opened a target")
		# The normal FIR fallback is still expected to work when the optional
		# Analysis API declines its complete-corpus file ceiling.
		var added: Array[String] = []
		for index in range(65):
			var filename := "res://scripts/MemberCap%03d.kt" % index
			var file := FileAccess.open(filename, FileAccess.WRITE)
			if file != null:
				file.store_string("package member.cap_%03d\nfun decoy() = %d\n" % [index, index])
				file.close()
				added.append(filename)
		var fallback := await _analysis_source_preview(editor, base, source.replace("format(7)", "format(9)"), 4)
		_check(added.size() == 65 and fallback, "member lookup did not fall back above the standalone file ceiling")
		for filename in added:
			_check(DirAccess.remove_absolute(filename) == OK, "failed to remove member index fixture")
		print("KOTLIN_ANALYSIS_MEMBER_LOOKUP direct=", direct, " unsaved_revised=", revised,
			" safe=", safe, " arithmetic=", arithmetic, " parenthesized=", parenthesized,
			" refused=", refused, " oversized_fallback=", fallback)
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK, "failed to close the Analysis API member fixture tab")
		_check(FileAccess.get_file_as_string(path) == disk, "member lookup touched the source file")
		await _frames(3)
	print("KOTLIN_ANALYSIS_MEMBER_LOOKUP_RESULT failures=", failures)
	get_tree().quit(failures)


func _analysis_source_preview(editor: CodeEdit, base: Control, source: String, expected_row: int,
		symbol := "format", source_file := "AnalysisMembers.kt", caller_row := 2) -> bool:
	editor.text = source
	editor.set_caret_line(0, false)
	editor.symbol_lookup.emit(symbol, caller_row, editor.get_line(caller_row).find(symbol) + 1)
	var exact := await _until_ms(func():
		var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
		if dialog == null or not dialog.visible or not dialog.title.ends_with("/" + source_file):
			return false
		var preview := dialog.get_node_or_null("KotlinSourceCode") as CodeEdit
		return preview != null and not preview.editable and preview.get_caret_line() == expected_row
	, 21000)
	var popup := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
	if popup != null:
		popup.hide()
	return exact and editor.text == source and editor.get_caret_line() == 0


func _kotlin_analysis_constructor_lookup() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	var ready := await _until_ms(func():
		var tab := scripts.get_current_editor()
		var current := scripts.get_current_script()
		var code := tab.get_base_editor() as CodeEdit if tab != null else null
		return (current != null and current.resource_path == path and code != null
			and code.get_signal_connection_list("symbol_lookup").size() >= 2)
	, 2500)
	_check(ready and DisplayServer.get_name() == "headless", "constructor lookup requires headless Kotlin CodeEdit")
	if ready:
		var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
		var original := editor.text
		var base := EditorInterface.get_base_control()
		var target := "AnalysisConstructors.kt"
		var source := """package test.project
import sdk.editor.constructors.Outer.Preset as Choice
fun inspect() = Choice(label = "quiet", level = 17)
"""
		var primary := await _analysis_source_preview(editor, base, source, 3, "Choice", target)
		var revised_source := source.replace('label = "quiet", level = 17', '"quiet"')
		var secondary := await _analysis_source_preview(editor, base, revised_source, 4, "Choice", target)
		var qualified := "package test.project\nfun inspect() = sdk.editor.constructors.Outer.Preset(17)\n"
		var defaulted := await _analysis_source_preview(editor, base, qualified, 3, "Preset", target, 1)
		_check(primary and secondary and defaulted, "constructor lookup selected a wrong overload or wrote the editor buffer")
		var refused := true
		for fixture in [
			["Ambiguous", "Ambiguous(null)"],
			["HiddenPreset", "HiddenPreset(17)"],
			["Outer.Preset", "Preset(false)"],
		]:
			var candidate := "package test.project\nimport sdk.editor.constructors.%s\nfun inspect() = %s\n" % fixture
			editor.text = candidate
			var symbol := str(fixture[0]).get_slice(".", str(fixture[0]).get_slice_count(".") - 1)
			refused = await _p5295_lookup_refused(editor, base, symbol, 2, editor.get_line(2).find(symbol) + 1) and refused
		_check(refused, "invalid, inaccessible or ambiguous constructors opened a target")
		var added: Array[String] = []
		for index in range(65):
			var filename := "res://scripts/ConstructorCap%03d.kt" % index
			var file := FileAccess.open(filename, FileAccess.WRITE)
			if file != null:
				file.store_string("package constructor.cap_%03d\nfun decoy() = %d\n" % [index, index])
				file.close()
				added.append(filename)
		var fallback := await _analysis_source_preview(editor, base, qualified.replace("(17)", "(23)"), 3, "Preset", target, 1)
		_check(added.size() == 65 and fallback, "constructor lookup did not fall back above the standalone file ceiling")
		for filename in added:
			_check(DirAccess.remove_absolute(filename) == OK, "failed to remove constructor index fixture")
		print("KOTLIN_ANALYSIS_CONSTRUCTOR_LOOKUP primary=", primary, " unsaved_secondary=", secondary,
			" qualified_default=", defaulted, " refused=", refused, " oversized_fallback=", fallback)
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK, "failed to close the Analysis API constructor fixture tab")
		_check(FileAccess.get_file_as_string(path) == disk, "constructor lookup touched the source file")
		await _frames(3)
	print("KOTLIN_ANALYSIS_CONSTRUCTOR_LOOKUP_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_analysis_extension_lookup() -> void:
	# Like the standalone locality probe, drive the caret without the headless minimap draw.
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	var ready := await _until_ms(func():
		var tab := scripts.get_current_editor()
		var current := scripts.get_current_script()
		var code := tab.get_base_editor() as CodeEdit if tab != null else null
		return (current != null and current.resource_path == path and code != null
			and code.get_signal_connection_list("symbol_lookup").size() >= 2)
	, 2500)
	_check(ready and DisplayServer.get_name() == "headless", "extension lookup requires headless Kotlin CodeEdit")
	if ready:
		var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
		var original := editor.text
		var base := EditorInterface.get_base_control()
		var target := "AnalysisExtensions.kt"
		var source := """package test.project
import sdk.editor.extensions.render as Render
fun inspect(view: List<String>) = view.Render(7)
"""
		var inferred := await _analysis_source_preview(editor, base, source, 2, "Render", target)
		var revised_source := source.replace("List<String>", "String")
		var revised := await _analysis_source_preview(editor, base, revised_source, 3, "Render", target)
		var nullable := revised_source.replace("view: String", "view: String?").replace("view.", "view?.")
		var safe := await _analysis_source_preview(editor, base, nullable, 3, "Render", target)
		var member_source := """package test.project
class Panel {
    fun inspect(view: String) = view.render(7)
    private fun String.render(level: Int) = "panel"
}
"""
		var member := await _analysis_probe_lookup(editor, member_source, "render", 2, 3)
		_check(inferred and revised and safe and member and editor.text == member_source,
			"extension lookup ignored its receiver, scope, unsaved state or selected overload")
		var refused := true
		for fixture in [
			[source.replace("List<String>", "List<Int>"), "Render"],
			["package test.project\nimport sdk.editor.extensions.ambiguous\nfun inspect(view: String) = view.ambiguous(null)\n", "ambiguous"],
			["package test.project\nimport sdk.editor.extensions.hidden\nfun inspect(view: String) = view.hidden(7)\n", "hidden"],
		]:
			editor.text = fixture[0]
			var symbol: String = fixture[1]
			refused = await _p5295_lookup_refused(editor, base, symbol, 2, editor.get_line(2).find(symbol) + 1) and refused
		_check(refused, "invalid, invisible or ambiguous extension opened a target")
		var added: Array[String] = []
		for index in range(65):
			var filename := "res://scripts/ExtensionCap%03d.kt" % index
			var file := FileAccess.open(filename, FileAccess.WRITE)
			if file != null:
				file.store_string("package extension.cap_%03d\nfun decoy() = %d\n" % [index, index])
				file.close()
				added.append(filename)
		var fallback := await _analysis_source_preview(editor, base, source.replace("(7)", "(23)"), 2, "Render", target)
		_check(added.size() == 65 and fallback, "extension lookup did not fall back above the standalone file ceiling")
		for filename in added:
			_check(DirAccess.remove_absolute(filename) == OK, "failed to remove extension index fixture")
		print("KOTLIN_ANALYSIS_EXTENSION_LOOKUP inferred=", inferred, " unsaved_revised=", revised,
			" safe=", safe, " member=", member, " refused=", refused, " oversized_fallback=", fallback)
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK, "failed to close the Analysis API extension fixture tab")
		_check(FileAccess.get_file_as_string(path) == disk, "extension lookup touched the source file")
		await _frames(3)
	print("KOTLIN_ANALYSIS_EXTENSION_LOOKUP_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_intersection_completion() -> void:
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	var ready := await _until_ms(func():
		var tab := scripts.get_current_editor()
		return tab != null and tab.get_base_editor() is CodeEdit
	, 2500)
	_check(ready and DisplayServer.get_name() == "headless", "intersection completion requires headless Kotlin CodeEdit")
	if ready:
		var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
		var original := editor.text
		var source := """package test.project
interface First { val dualFirst: Int }
interface Second { fun dualSecond(): Int }
fun First.dualFromFirst(): Int = dualFirst
fun Second.dualFromSecond(): Int = dualSecond()
QUERY
"""
		var row := source.split("\n").size() - 2
		var both := ["dualFirst", "dualFromFirst", "dualFromSecond", "dualSecond"]
		var first := ["dualFirst", "dualFromFirst"]
		var constraints := source.replace("QUERY", "fun <T> inspect(peer: T) where T : First, T : Second = peer.dual")
		var constrained := await _await_compiler_options(editor, constraints, row, "peer.dual", both, 14000)
		if constrained:
			editor.set_code_completion_selected_index(3)
			editor.confirm_code_completion(false)
			constrained = editor.text == constraints.replace("= peer.dual", "= peer.dualSecond")
			if constrained:
				editor.undo()
				constrained = editor.text == constraints
		var safe := constraints.replace("peer: T)", "peer: T?)").replace("= peer.dual", "= peer?.dual")
		var safe_constrained := await _await_compiler_options(editor, safe, row, "peer?.dual", both, 14000)
		var reduced := constraints.replace(", T : Second", "")
		var removed_bound := await _await_compiler_options(editor, reduced, row, "peer.dual", first, 14000)
		var smart := source.replace("QUERY", "fun inspect(peer: Any) = if (peer is First && peer is Second) peer.dual else 0")
		var smart_cast := await _await_compiler_options(editor, smart, row, "peer.dual", both, 14000)
		var narrowed := smart.replace(" && peer is Second", "")
		var removed_cast := await _await_compiler_options(editor, narrowed, row, "peer.dual", first, 14000)
		_check(constrained and safe_constrained and removed_bound and smart_cast and removed_cast and editor.text == narrowed,
			"intersection completion lost a valid bound or offered a member outside its scope")
		print("KOTLIN_INTERSECTION_COMPLETION bounds_insert_undo=", constrained, " safe=", safe_constrained,
			" removed_bound=", removed_bound, " compound_smart_cast=", smart_cast, " removed_cast=", removed_cast)
		editor.cancel_code_completion()
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK and FileAccess.get_file_as_string(path) == disk,
			"intersection completion changed its disk source")
	await _frames(3)
	print("KOTLIN_INTERSECTION_COMPLETION_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_bound_receiver_completion() -> void:
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	var ready := await _until_ms(func():
		var tab := scripts.get_current_editor()
		return tab != null and tab.get_base_editor() is CodeEdit
	, 2500)
	_check(ready and DisplayServer.get_name() == "headless", "bound receiver completion requires headless Kotlin CodeEdit")
	if ready:
		var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
		var original := editor.text
		var source := """package test.project
open class Base {
    fun upperMethod(): Int = 7
    val upperValue: Int = 8
    private val upperHidden: Int = 9
}
open class Child : Base()
open class Model<R>(val data: R) { fun upperModel(): R = data }
fun Model<String>.upperText(): String = data
fun Model<Int>.upperNumeric(): Int = data
fun <T : BOUND> inspect(peer: T) = peer.ACCESS
"""
		var owner := source.replace("BOUND", "Child").replace("ACCESS", "upper")
		var inherited := await _await_compiler_options(editor, owner, 10, "peer.upper", ["upperMethod", "upperValue"], 14000)
		if inherited:
			editor.set_code_completion_selected_index(1)
			editor.confirm_code_completion(false)
			inherited = editor.text == owner.replace("= peer.upper", "= peer.upperValue")
			if inherited:
				editor.undo()
				inherited = editor.text == owner
		var safe := owner.replace("Child>", "Child?>").replace("= peer.upper", "= peer?.upper")
		var safe_bound := await _await_compiler_options(editor, safe, 10, "peer?.upper", ["upperMethod", "upperValue"], 14000)
		var generic := owner.replace("Child>", "Model<String>>")
		var text_bound := await _await_compiler_options(editor, generic, 10, "peer.upper", ["upperModel", "upperText"], 14000)
		var changed := generic.replace("Model<String>>", "Model<Int>>")
		var int_bound := await _await_compiler_options(editor, changed, 10, "peer.upper", ["upperModel", "upperNumeric"], 14000)
		var nullable := owner.replace("Child>", "Child?>")
		editor.cancel_code_completion()
		editor.text = nullable
		editor.set_caret_line(10, false)
		editor.set_caret_column(editor.get_line(10).length())
		editor.request_code_completion(true)
		var appeared := await _until_ms(func(): return not editor.get_code_completion_options().is_empty(), 10000)
		var unsafe_refused := not appeared and editor.text == nullable
		_check(inherited and safe_bound and text_bound and int_bound and unsafe_refused,
			"the generic upper bound did not determine the exact CodeEdit menu")
		print("KOTLIN_BOUND_RECEIVER_COMPLETION inherited_insert_undo=", inherited, " safe=", safe_bound,
			" text_bound=", text_bound, " edited_int_bound=", int_bound, " unsafe_refused=", unsafe_refused)
		editor.cancel_code_completion()
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK and FileAccess.get_file_as_string(path) == disk,
			"generic completion changed its disk source")
	await _frames(3)
	print("KOTLIN_BOUND_RECEIVER_COMPLETION_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_object_extension_completion() -> void:
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	var ready := await _until_ms(func():
		var tab := scripts.get_current_editor()
		return tab != null and tab.get_base_editor() is CodeEdit
	, 2500)
	_check(ready and DisplayServer.get_name() == "headless", "object extensions require headless Kotlin CodeEdit")
	if ready:
		var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
		var original := editor.text
		var source := """package test.project
import audit.objectext.Holder.Extensions.render as menuLabel
import audit.objectext.Holder.Extensions.menuLevel
import audit.objectext.Holder.Extensions.wrong as menuWrong
import audit.objectext.menuTopLevel
fun inspect(text: String) = text.menu
"""
		var expected := ["menuLabel", "menuLevel", "menuTopLevel"]
		var imported := await _await_compiler_options(editor, source, 5, "text.menu", expected, 14000)
		if imported:
			editor.set_code_completion_selected_index(1)
			editor.confirm_code_completion(false)
			imported = editor.text == source.replace("= text.menu", "= text.menuLevel")
			if imported:
				editor.undo()
				imported = editor.text == source
		var safe := source.replace("text: String)", "text: String?)").replace("= text.menu", "= text?.menu")
		var safe_import := await _await_compiler_options(editor, safe, 5, "text?.menu", expected, 14000)
		var edited := source.replace("as menuLabel", "as menuRevised")
		var revised := await _await_compiler_options(editor, edited, 5, "text.menu",
			["menuLevel", "menuRevised", "menuTopLevel"], 14000)
		var private_import := source.replace("Extensions.wrong as menuWrong", "Extensions.hidden as menuHidden")
		var private_refused := await _await_compiler_options(editor, private_import, 5, "text.menu", expected, 14000)
		var absent := "package test.project\nimport audit.objectext.menuTopLevel\nfun inspect(text: String) = text.menu\n"
		var absent_refused := await _await_compiler_options(editor, absent, 2, "text.menu", ["menuTopLevel"], 14000)
		_check(imported and safe_import and revised and private_refused and absent_refused and editor.text == absent,
			"object extension completion lost import identity, visibility or buffer text")
		print("KOTLIN_OBJECT_EXTENSION_COMPLETION alias_property_insert_undo=", imported, " safe=", safe_import,
			" dirty_alias=", revised, " hidden_refused=", private_refused, " absent_refused=", absent_refused)
		editor.cancel_code_completion()
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK and FileAccess.get_file_as_string(path) == disk,
			"object extension completion changed its disk source")
	await _frames(3)
	print("KOTLIN_OBJECT_EXTENSION_COMPLETION_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_member_visibility_completion() -> void:
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	var ready := await _until_ms(func():
		var tab := scripts.get_current_editor()
		return tab != null and tab.get_base_editor() is CodeEdit
	, 2500)
	_check(ready and DisplayServer.get_name() == "headless", "member visibility requires headless Kotlin CodeEdit")
	if ready:
		var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
		var original := editor.text
		var source := """package test.project
open class Base {
    private fun visibilityPrivate(): Int = 7
    private val visibilityProperty: Int = 8
    protected fun visibilityProtected(): Int = 9
    fun visibilityPublic(): Int = 10
    OWNER
}
class Derived : Base() {
    CHILD
}
OUTSIDE
"""
		var all_members := ["visibilityPrivate", "visibilityProperty", "visibilityProtected", "visibilityPublic"]
		var owner := source.replace("OWNER", "fun probe(peer: Base) = peer.visibility").replace("CHILD", "").replace("OUTSIDE", "")
		var inside := await _await_compiler_options(editor, owner, 6, "peer.visibility", all_members, 14000)
		if inside:
			editor.set_code_completion_selected_index(1)
			editor.confirm_code_completion(false)
			inside = editor.text == owner.replace("peer.visibility", "peer.visibilityProperty")
			if inside:
				editor.undo()
				inside = editor.text == owner
		var derived := source.replace("OWNER", "").replace("CHILD", "fun probe(peer: Derived?) = peer?.visibility").replace("OUTSIDE", "")
		var subclass := await _await_compiler_options(editor, derived, 9, "peer?.visibility",
			["visibilityProtected", "visibilityPublic"], 14000)
		var base_receiver := derived.replace("peer: Derived?", "peer: Base?")
		var base_typed := await _await_compiler_options(editor, base_receiver, 9, "peer?.visibility", ["visibilityPublic"], 14000)
		var outside := source.replace("OWNER", "").replace("CHILD", "").replace("OUTSIDE", "fun probe(peer: Derived) = peer.visibility")
		var unrelated := await _await_compiler_options(editor, outside, 11, "peer.visibility", ["visibilityPublic"], 14000)
		_check(inside and subclass and base_typed and unrelated and editor.text == outside,
			"member completion violated Kotlin receiver visibility or changed the unsaved buffer")
		print("KOTLIN_MEMBER_VISIBILITY_COMPLETION owner_insert_undo=", inside, " subclass_safe=", subclass,
			" base_type_refused=", base_typed, " outside_refused=", unrelated)
		editor.cancel_code_completion()
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK and FileAccess.get_file_as_string(path) == disk,
			"member visibility completion changed the disk source")
	await _frames(3)
	print("KOTLIN_MEMBER_VISIBILITY_COMPLETION_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_context_member_completion() -> void:
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	var ready := await _until_ms(func():
		var tab := scripts.get_current_editor()
		var current := scripts.get_current_script()
		return (current != null and current.resource_path == path
			and tab != null and tab.get_base_editor() is CodeEdit)
	, 2500)
	_check(ready and DisplayServer.get_name() == "headless", "context member completion requires headless Kotlin CodeEdit")
	if ready:
		var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
		var original := editor.text
		var source := """package test.project
class Permit
class Token
open class GateBase<T> {
    context(permission: Permit)
    fun featureAction(): Int = permission.hashCode()
    context(item: T)
    fun featureGeneric(): Int = item.hashCode()
    fun featurePlain(): Int = 0
    context(permission: Permit)
    val featureValue: Int get() = permission.hashCode()
}
class Gate : GateBase<Token>()
context(permission: Permit, token: Token)
fun inspect(gate: Gate) = gate.feature
"""
		var options := ["featureAction", "featureGeneric", "featurePlain", "featureValue"]
		var exact := await _await_compiler_options(editor, source, 14, "feature", options, 14000)
		var missing_source := source.replace("context(permission: Permit, token: Token)", "")
		var missing := await _await_compiler_options(editor, missing_source, 14, "feature", ["featurePlain"], 14000)
		var ambiguous_source := source.replace("permission: Permit, token: Token", "first: Permit, second: Permit, token: Token")
		var ambiguous := await _await_compiler_options(editor, ambiguous_source, 14, "feature",
			["featureGeneric", "featurePlain"], 14000)
		var nearest_source := ambiguous_source.replace("= gate.feature", "= context(Permit()) { gate.feature }")
		var nearest := await _await_compiler_options(editor, nearest_source, 14, "feature", options, 14000)
		var changed_source := source.replace("permission: Permit, token: Token", "permission: Permit")
		var revised := await _await_compiler_options(editor, changed_source, 14, "feature",
			["featureAction", "featurePlain", "featureValue"], 14000)
		var safe_source := source.replace("gate: Gate)", "gate: Gate?)").replace("gate.feature", "gate?.feature")
		var safe := await _await_compiler_options(editor, safe_source, 14, "feature", options, 14000)
		_check(exact and missing and ambiguous and nearest and revised and safe and editor.text == safe_source,
			"context member completion did not respect compiler scope or unsaved revisions")
		print("KOTLIN_CONTEXT_MEMBER_COMPLETION exact=", exact, " missing=", missing,
			" ambiguous=", ambiguous, " nearest=", nearest, " revised=", revised, " safe=", safe)
		var generic := """package test.project
open class Token
class Child : Token()
class Alternative : Token()
class Grant<T>(val value: T)
class Proof<T>
class Gate {
    context(grant: Grant<T>)
    fun <T : Token> featureBound(): T = grant.value
    context(grant: Grant<T>, proof: Proof<T>)
    fun <T : Token> featurePaired(): T = grant.value
    fun featurePlain(): Int = 0
}
context(grant: Grant<Child>, proof: Proof<Child>)
fun inspect(gate: Gate) = gate.feature
"""
		var generic_row := generic.split("\n").size() - 2
		var generic_exact := await _await_compiler_options(editor, generic, generic_row, "feature",
			["featureBound", "featurePaired", "featurePlain"], 14000)
		var generic_missing := generic.replace("context(grant: Grant<Child>, proof: Proof<Child>)", "")
		var generic_refused_missing := await _await_compiler_options(editor, generic_missing, generic_row, "feature",
			["featurePlain"], 14000)
		var wrong_bounds := generic.replace("Grant<Child>, proof: Proof<Child>", "Grant<String>, proof: Proof<String>")
		var generic_refused_bounds := await _await_compiler_options(editor, wrong_bounds, generic_row, "feature",
			["featurePlain"], 14000)
		var conflicting := generic.replace("proof: Proof<Child>", "proof: Proof<Alternative>")
		var generic_refused_mismatch := await _await_compiler_options(editor, conflicting, generic_row, "feature",
			["featureBound", "featurePlain"], 14000)
		var competing := generic.replace("context(grant: Grant<Child>, proof: Proof<Child>)",
			"context(grant: Grant<Child>, other: Grant<Alternative>, proof: Proof<Child>)")
		var generic_refused_ambiguity := await _await_compiler_options(editor, competing, generic_row, "feature",
			["featurePlain"], 14000)
		_check(generic_exact and generic_refused_missing and generic_refused_bounds and generic_refused_mismatch
			and generic_refused_ambiguity and editor.text == competing, "generic contextual member completion scope mismatch")
		print("KOTLIN_CONTEXT_GENERIC_MEMBER_COMPLETION exact=", generic_exact, " missing=", generic_refused_missing,
			" bounds=", generic_refused_bounds, " mismatch=", generic_refused_mismatch, " ambiguous=", generic_refused_ambiguity)
		var callback_source := """package test.project
class Grant<T>(val value: T)
class Receiver {
    context(grant: Grant<T>)
    fun <T> callbackSelect(project: (T) -> String): String = project(grant.value)
    fun callbackPlain(project: (Int) -> String): String = project(7)
}
context(number: Grant<Int>, text: Grant<String>)
fun inspect(receiver: Receiver) = receiver.callback { value: Int -> value.toString() }
"""
		var call_row := 8
		var exact_call := await _await_compiler_options(editor, callback_source, call_row, "receiver.callback",
			["callbackPlain", "callbackSelect"], 19000)
		if exact_call:
			editor.set_code_completion_selected_index(1)
			editor.confirm_code_completion(false)
			exact_call = editor.text == callback_source.replace("receiver.callback ", "receiver.callbackSelect ")
			if exact_call:
				editor.undo()
				exact_call = editor.text == callback_source
		var named_source := callback_source.replace(
			"receiver.callback { value: Int -> value.toString() }",
			"receiver.callback(project = { value: Int -> value.toString() })")
		var named_call := await _await_compiler_options(editor, named_source, call_row, "receiver.callback",
			["callbackPlain", "callbackSelect"], 19000)
		var wrong_argument := callback_source.replace("number: Grant<Int>, text: Grant<String>", "text: Grant<String>")
		var mismatch_call := await _await_compiler_options(editor, wrong_argument, call_row, "receiver.callback",
			["callbackPlain"], 19000)
		var ambiguous_argument := callback_source.replace("text: Grant<String>", "other: Grant<Int>")
		var ambiguous_call := await _await_compiler_options(editor, ambiguous_argument, call_row, "receiver.callback",
			["callbackPlain"], 19000)
		_check(exact_call and named_call and mismatch_call and ambiguous_call and editor.text == ambiguous_argument,
			"contextual member call completion ignored supplied arguments or altered the buffer")
		print("KOTLIN_CONTEXT_MEMBER_ARGUMENT_COMPLETION trailing_insert_undo=", exact_call, " named=", named_call,
			" mismatch_refused=", mismatch_call, " ambiguity_refused=", ambiguous_call)

		editor.cancel_code_completion()
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK and FileAccess.get_file_as_string(path) == disk,
			"context member completion altered its original project source")
		await _frames(3)
	print("KOTLIN_CONTEXT_MEMBER_COMPLETION_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_context_exact_completion() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	var ready := await _until_ms(func():
		var tab := scripts.get_current_editor()
		var current := scripts.get_current_script()
		return (current != null and current.resource_path == path
			and tab != null and tab.get_base_editor() is CodeEdit)
	, 2500)
	_check(ready and DisplayServer.get_name() == "headless", "exact context completion requires headless Kotlin CodeEdit")
	if ready:
		var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
		var original := editor.text
		var source := """package test.project
class Choice<T>(val value: T)
context(choice: Choice<T>)
fun <T> String.contextExactMatch(project: (T) -> String): String = project(choice.value)
fun String.contextLegacy(): Int = length
context(whole: Choice<Int>, text: Choice<String>)
fun inspect(view: String): String = view.contextExact() { number: Int -> number.toString() }
"""
		var competing := await _await_compiler_options(editor, source, 6, "contextExact", ["contextExactMatch"], 19000)
		var projected_source := source.replace("class Choice<T>", "class Choice<out T>") \
			.replace("context(whole: Choice<Int>, text: Choice<String>)", "context(whole: Choice<Int>)")
		var projected := await _await_compiler_options(editor, projected_source, 6, "contextExact", ["contextExactMatch"], 19000)
		var ordinary := await _await_compiler_options(editor,
			source.replace("fun inspect(view: String): String = view.contextExact() { number: Int -> number.toString() }",
				"fun inspect(view: String) = view.contextLeg"), 6, "contextLeg", ["contextLegacy"], 19000)
		var refused := true
		for requirement in ["", "context(whole: Choice<Int>, other: Choice<Int>)"]:
			editor.cancel_code_completion()
			var negative := source.replace("context(whole: Choice<Int>, text: Choice<String>)", requirement)
			editor.text = negative
			editor.set_caret_line(6, false)
			editor.set_caret_column(editor.get_line(6).find("contextExact") + "contextExact".length())
			editor.request_code_completion(true)
			var appeared := await _until_ms(func(): return not editor.get_code_completion_options().is_empty(), 18000)
			refused = not appeared and editor.text == negative and refused
		print("KOTLIN_CONTEXT_EXACT_COMPLETION competing=", competing, " projected=", projected,
			" ordinary=", ordinary, " refused=", refused)
		_check(competing and projected and ordinary and refused,
			"compiler-authoritative context completion missed a valid selected callable or admitted an invalid candidate")
		editor.cancel_code_completion()
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK and FileAccess.get_file_as_string(path) == disk,
			"context completion altered its original project source")
		await _frames(3)
	print("KOTLIN_CONTEXT_EXACT_COMPLETION_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_analysis_context_lookup() -> void:
	# Like the standalone locality probe, drive the caret without the headless minimap draw.
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	var ready := await _until_ms(func():
		var tab := scripts.get_current_editor()
		var current := scripts.get_current_script()
		var code := tab.get_base_editor() as CodeEdit if tab != null else null
		return (current != null and current.resource_path == path and code != null
			and code.get_signal_connection_list("symbol_lookup").size() >= 2)
	, 2500)
	_check(ready and DisplayServer.get_name() == "headless", "context extension lookup requires headless Kotlin CodeEdit")
	if ready:
		var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
		var original := editor.text
		var base := EditorInterface.get_base_control()
		var target := "AnalysisContexts.kt"
		var source := """package test.project
import model.context.Env
import model.context.Token
import model.context.command as Command
context(env: Env, token: Token)
fun inspect(view: String) = view.Command(7)
"""
		var exact := await _analysis_source_preview(editor, base, source, 9, "Command", target, 5)
		var safe_source := source.replace("view: String", "view: String?").replace("view.Command(7)", "view?.Command(\"v\")")
		var safe := await _analysis_source_preview(editor, base, safe_source, 11, "Command", target, 5)
		var generic := """package test.project
import model.context.Choice
import model.context.render as Render
context(whole: Choice<Int>, text: Choice<String>)
fun inspect(view: String) = view.Render { value: Int -> value.toString() }
"""
		var inferred := await _analysis_source_preview(editor, base, generic, 6, "Render", target, 4)
		var revised := await _analysis_source_preview(editor, base,
			generic.replace("value: Int -> value.toString()", "value: String -> value"), 6, "Render", target, 4)
		var property := await _analysis_source_preview(editor, base, """package test.project
import model.context.Env
import model.context.title as Title
context(env: Env)
fun inspect(view: String) = view.Title
""", 13, "Title", target, 4)
		_check(exact and safe and inferred and revised and property, "selected context or exact source location was lost")
		var supplied := source.replace("context(env: Env, token: Token)\n", "") \
			.replace("= view.Command(7)", "= context(Env(), Token()) { view.Command(7) }")
		var supplied_fallback := await _analysis_source_preview(editor, base, supplied, 9, "Command", target, 4)
		_check(supplied_fallback, "FIR did not retain the explicit context scope workflow")
		var refused := true
		for text: String in [
			source.replace(", token: Token", ""),
			source.replace("token: Token", "token: Token, other: Token"),
			source.replace("Command(7)", "Command(7.0)"),
		]:
			editor.text = text
			refused = await _p5295_lookup_refused(editor, base, "Command", 5, editor.get_line(5).find("Command") + 1) and refused
		_check(refused, "missing or ambiguous context, or wrong value type, opened a target")
		var added: Array[String] = []
		for index in range(65):
			var filename := "res://scripts/ContextLookupCap%03d.kt" % index
			var file := FileAccess.open(filename, FileAccess.WRITE)
			if file != null:
				file.store_string("package contextlookup.cap_%03d\nfun decoy() = %d\n" % [index, index])
				file.close()
				added.append(filename)
		var fallback := await _analysis_source_preview(editor, base, source.replace("Command(7)", "Command(9)"), 9, "Command", target, 5)
		_check(added.size() == 65 and fallback, "FIR did not retain contextual lookup above the standalone file ceiling")
		for filename in added:
			_check(DirAccess.remove_absolute(filename) == OK, "failed to remove context lookup fixture")
		print("KOTLIN_ANALYSIS_CONTEXT_LOOKUP exact=", exact, " safe=", safe, " inferred=", inferred,
			" unsaved_revised=", revised, " property=", property, " supplied_fallback=", supplied_fallback,
			" refused=", refused, " oversized_fallback=", fallback)
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK and FileAccess.get_file_as_string(path) == disk,
			"context extension lookup changed the original project source")
		await _frames(3)
	print("KOTLIN_ANALYSIS_CONTEXT_LOOKUP_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_analysis_context_call() -> void:
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	var ready := await _until_ms(func():
		var tab := scripts.get_current_editor()
		var current := scripts.get_current_script()
		var code := tab.get_base_editor() as CodeEdit if tab != null else null
		return (current != null and current.resource_path == path and code != null
			and code.get_signal_connection_list("symbol_lookup").size() >= 2)
	, 2500)
	_check(ready and DisplayServer.get_name() == "headless", "context call lookup requires headless Kotlin CodeEdit")
	if ready:
		var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
		var original := editor.text
		var base := EditorInterface.get_base_control()
		var target := "AnalysisContextCalls.kt"
		var imported := """package test.project
import model.contextcalls.Env
import model.contextcalls.Token
import model.contextcalls.inspect as Process
context(env: Env, token: Token)
fun examine() = Process(7)
"""
		var aliased := await _analysis_source_preview(editor, base, imported, 7, "Process", target, 5)
		var revised := await _analysis_source_preview(editor, base, imported.replace("Process(7)", 'Process("v")'),
			9, "Process", target, 5)
		var qualified := imported.replace("import model.contextcalls.inspect as Process", "") \
			.replace("Process(7)", "model.contextcalls.inspect(7)")
		var qualified_call := await _analysis_source_preview(editor, base, qualified, 7, "inspect", target, 5)
		var member := """package test.project
import model.contextcalls.Env
import model.contextcalls.Token
import model.contextcalls.Reader
context(env: Env, token: Token)
fun examine(source: Reader) = source.read(7)
"""
		var explicit := await _analysis_source_preview(editor, base, member, 15, "read", target, 5)
		var safe_source := member.replace("source: Reader", "source: Reader?").replace("source.read(7)", 'source?.read("v")')
		var safe := await _analysis_source_preview(editor, base, safe_source, 17, "read", target, 5)
		_check(aliased and revised and qualified_call and explicit and safe, "context call lost exact navigation")
		var refused := true
		for text: String in [
			imported.replace(", token: Token", ""),
			imported.replace("token: Token", "token: Token, other: Token"),
			imported.replace("Process(7)", "Process(7.0)"),
			imported.replace("inspect as Process", "hidden as Process"),
		]:
			editor.text = text
			refused = await _p5295_lookup_refused(editor, base, "Process", 5, editor.get_line(5).find("Process") + 1) and refused
		_check(refused, "unresolved or inaccessible context call opened a target")
		print("KOTLIN_ANALYSIS_CONTEXT_CALL alias=", aliased, " revised=", revised,
			" qualified=", qualified_call, " member=", explicit, " safe=", safe, " refused=", refused)
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK and FileAccess.get_file_as_string(path) == disk,
			"context call lookup changed the original project source")
		await _frames(3)
	print("KOTLIN_ANALYSIS_CONTEXT_CALL_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_analysis_explicit_type_lookup() -> void:
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	var ready := await _until_ms(func():
		var tab := scripts.get_current_editor()
		var current := scripts.get_current_script()
		var code := tab.get_base_editor() as CodeEdit if tab != null else null
		return (current != null and current.resource_path == path and code != null
			and code.get_signal_connection_list("symbol_lookup").size() >= 2)
	, 2500)
	_check(ready and DisplayServer.get_name() == "headless", "explicit type lookup requires headless Kotlin CodeEdit")
	if ready:
		var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
		var original := editor.text
		var base := EditorInterface.get_base_control()
		var target := "AnalysisExplicitTypes.kt"
		var imported := """package test.project
import model.explicit.choose as Process
fun examine() = Process<Int>(7)
"""
		var aliased := await _analysis_source_preview(editor, base, imported, 2, "Process", target, 2)
		var revised := await _analysis_source_preview(editor, base, imported.replace("Process<Int>(7)", 'Process<Long>("v")'),
			3, "Process", target, 2)
		var member_source := """package test.project
import model.explicit.Reader
fun examine(source: Reader?) = source?.read<String>("v")
"""
		var member := await _analysis_source_preview(editor, base, member_source, 8, "read", target, 2)
		var extension_source := """package test.project
import model.explicit.decorate as Paint
fun examine(source: String) = source.Paint<kotlin.Int, model.explicit.Reader>(7)
"""
		var extension := await _analysis_source_preview(editor, base, extension_source, 5, "Paint", target, 2)
		var constructor_source := """package test.project
import model.explicit.Store as Box
fun examine() = Box<Int>("v")
"""
		var constructor := await _analysis_source_preview(editor, base, constructor_source, 11, "Box", target, 2)
		_check(aliased and revised and member and extension and constructor, "explicit arguments lost compiler lookup")
		var refused := true
		for source: String in [
			imported.replace("Process<Int>", "Process<String>"),
			imported.replace("Process<Int>", "Process<Absent>"),
			imported.replace("choose as Process", "hidden as Process"),
		]:
			editor.text = source
			refused = await _p5295_lookup_refused(editor, base, "Process", 2, editor.get_line(2).find("Process") + 1) and refused
		_check(refused, "invalid explicit arguments or private calls opened a target")
		print("KOTLIN_ANALYSIS_EXPLICIT_TYPE_LOOKUP alias=", aliased, " revised=", revised,
			" member=", member, " extension=", extension, " constructor=", constructor, " refused=", refused)
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK and FileAccess.get_file_as_string(path) == disk,
			"explicit type lookup changed the original project source")
		await _frames(3)
	print("KOTLIN_ANALYSIS_EXPLICIT_TYPE_LOOKUP_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_analysis_extension_reference() -> void:
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	var ready := await _until_ms(func():
		var tab := scripts.get_current_editor()
		var current := scripts.get_current_script()
		var code := tab.get_base_editor() as CodeEdit if tab != null else null
		return (current != null and current.resource_path == path and code != null
			and code.get_signal_connection_list("symbol_lookup").size() >= 2)
	, 2500)
	_check(ready and DisplayServer.get_name() == "headless", "extension reference requires headless Kotlin CodeEdit")
	if ready:
		var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
		var original := editor.text
		var base := EditorInterface.get_base_control()
		var target := "AnalysisExtensionReferences.kt"
		var source := """package test.project
import model.extrefs.decorate as Render
fun inspect(subject: String) {
    val selected: (Int) -> String = subject::Render
}
"""
		var bound := await _analysis_source_preview(editor, base, source, 2, "Render", target, 3)
		var revised := await _analysis_source_preview(editor, base, source.replace("(Int)", "(String)"),
			3, "Render", target, 3)
		var classifier := """package test.project
import model.extrefs.describe as Inspect
val selected: (String) -> Int = String::Inspect
"""
		var unbound := await _analysis_source_preview(editor, base, classifier, 4, "Inspect", target, 2)
		var member := """package test.project
import model.extrefs.caption as Length
fun inspect(subject: String) {
    val selected: () -> Int = subject::Length
}
"""
		var property := await _analysis_source_preview(editor, base, member, 5, "Length", target, 3)
		_check(bound and revised and unbound and property, "extension callable reference did not reach its declaration")
		var refused := true
		for fixture in [
			[source.replace("(Int)", "(Double)"), "Render"],
			[source.replace("decorate as Render", "hidden as Render"), "Render"],
			[classifier.replace("String::Inspect", "Int::Inspect"), "Inspect"],
		]:
			editor.text = fixture[0]
			var symbol: String = fixture[1]
			var row := 3 if fixture[0].contains("fun inspect") else 2
			refused = await _p5295_lookup_refused(editor, base, symbol, row, editor.get_line(row).rfind(symbol) + 1) and refused
		_check(refused, "invalid extension callable reference opened a source")
		print("KOTLIN_ANALYSIS_EXTENSION_REFERENCE bound=", bound, " revised=", revised,
			" unbound=", unbound, " property=", property, " refused=", refused)
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK and FileAccess.get_file_as_string(path) == disk,
			"extension reference changed the original project source")
		await _frames(3)
	print("KOTLIN_ANALYSIS_EXTENSION_REFERENCE_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_analysis_callable_reference() -> void:
	# Like the standalone locality probe, drive the caret without the headless minimap draw.
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	var ready := await _until_ms(func():
		var tab := scripts.get_current_editor()
		var current := scripts.get_current_script()
		var code := tab.get_base_editor() as CodeEdit if tab != null else null
		return (current != null and current.resource_path == path and code != null
			and code.get_signal_connection_list("symbol_lookup").size() >= 2)
	, 2500)
	_check(ready and DisplayServer.get_name() == "headless", "callable reference lookup requires headless Kotlin CodeEdit")
	if ready:
		var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
		var original := editor.text
		var base := EditorInterface.get_base_control()
		var target := "AnalysisCallableReferences.kt"
		var source := """package test.project
import model.refs.choose as select
val chosen: (String) -> Int = ::select
"""
		var imported := await _analysis_source_preview(editor, base, source, 3, "select", target, 2)
		var revised := await _analysis_source_preview(editor, base, source.replace("(String)", "(Int)"), 2, "select", target, 2)
		var member := """package test.project
import model.refs.Owner
fun inspect(owner: Owner) {
    val chosen: (String) -> Int = owner::pick
}
"""
		var bound := await _analysis_source_preview(editor, base, member, 7, "pick", target, 3)
		var property := await _analysis_source_preview(editor, base,
			member.replace("(String) -> Int", "() -> String").replace("::pick", "::label"), 8, "label", target, 3)
		var constructor := """package test.project
import model.refs.Preset as Constructor
val chosen: (String) -> Any = ::Constructor
"""
		var secondary := await _analysis_source_preview(editor, base, constructor, 12, "Constructor", target, 2)
		var primary := await _analysis_source_preview(editor, base, constructor.replace("(String)", "(Int)"), 11, "Constructor", target, 2)
		_check(imported and revised and bound and property and secondary and primary,
			"Analysis API callable reference did not reach the exact source declaration")
		var unbound := await _analysis_source_preview(editor, base,
			member.replace("(String)", "(Owner, String)").replace("owner::pick", "Owner::pick"), 7, "pick", target, 3)
		_check(unbound, "unbound callable reference did not reach its source declaration")
		var refused := true
		for fixture in [
			[source.replace("(String)", "(Double)"), "select"],
			[source.replace(": (String) -> Int", ""), "select"],
			[source.replace("choose as select", "hidden").replace("::select", "::hidden"), "hidden"],
		]:
			editor.text = fixture[0]
			var symbol: String = fixture[1]
			refused = await _p5295_lookup_refused(editor, base, symbol, 2, editor.get_line(2).rfind(symbol) + 1) and refused
		_check(refused, "incompatible, ambiguous or invisible reference opened a target")
		var expression_body := await _analysis_source_preview(editor, base,
			"package test.project\nimport model.refs.choose as select\nfun expected(): (String) -> Int = ::select\n", 3, "select", target)
		var block_return := await _analysis_source_preview(editor, base,
			"package test.project\nimport model.refs.choose as select\nfun expected(): (Int) -> Int { return ::select }\n", 2, "select", target)
		var direct_argument := await _analysis_source_preview(editor, base,
			"package test.project\nimport model.refs.choose as select\nimport model.refs.consumeText\nfun expected() = consumeText(::select)\n",
			3, "select", target, 3)
		var named_argument := await _analysis_source_preview(editor, base,
			"package test.project\nimport model.refs.choose as select\nimport model.refs.consumeNumber\nfun expected() = consumeNumber(action = ::select)\n",
			2, "select", target, 3)
		var constructor_argument := await _analysis_source_preview(editor, base,
			"package test.project\nimport model.refs.Preset as Constructor\nimport model.refs.consumePreset\nfun expected() = consumePreset(::Constructor)\n",
			12, "Constructor", target, 3)
		var contextual_refused := true
		for fixture in [
			["consumeText", "consumeText(::select, false)"],
			["consumeEither", "consumeEither(::select, null)"],
		]:
			editor.text = "package test.project\nimport model.refs.choose as select\nimport model.refs.%s\nfun expected() = %s\n" % fixture
			contextual_refused = await _p5295_lookup_refused(editor, base, "select", 3, editor.get_line(3).find("select") + 1) and contextual_refused
		_check(expression_body and block_return and direct_argument and named_argument and constructor_argument and contextual_refused,
			"callable reference did not use the enclosing return or argument context")
		print("KOTLIN_ANALYSIS_CALLABLE_CONTEXT expression_body=", expression_body, " block_return=", block_return,
			" argument=", direct_argument, " named=", named_argument, " constructor=", constructor_argument,
			" refused=", contextual_refused)
		var added: Array[String] = []
		for index in range(65):
			var filename := "res://scripts/CallableReferenceCap%03d.kt" % index
			var file := FileAccess.open(filename, FileAccess.WRITE)
			if file != null:
				file.store_string("package references.cap_%03d\nfun decoy() = %d\n" % [index, index])
				file.close()
				added.append(filename)
		var fallback := await _analysis_source_preview(editor, base, source.replace("chosen", "fallbackChosen"), 3, "select", target, 2)
		_check(added.size() == 65 and fallback, "callable reference did not fall back above the standalone file ceiling")
		for filename in added:
			_check(DirAccess.remove_absolute(filename) == OK, "could not remove callable reference index fixture")
		print("KOTLIN_ANALYSIS_CALLABLE_REFERENCE imported=", imported, " unsaved_revised=", revised,
			" bound=", bound, " property=", property, " primary=", primary, " secondary=", secondary,
			" unbound_fallback=", unbound, " refused=", refused, " oversized_fallback=", fallback)
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK and FileAccess.get_file_as_string(path) == disk,
			"callable reference changed the original source")
		await _frames(3)
	print("KOTLIN_ANALYSIS_CALLABLE_REFERENCE_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_analysis_extension_property_lookup() -> void:
	# Like the standalone locality probe, drive the caret without the headless minimap draw.
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	var ready := await _until_ms(func():
		var tab := scripts.get_current_editor()
		var current := scripts.get_current_script()
		var code := tab.get_base_editor() as CodeEdit if tab != null else null
		return (current != null and current.resource_path == path and code != null
			and code.get_signal_connection_list("symbol_lookup").size() >= 2)
	, 2500)
	_check(ready and DisplayServer.get_name() == "headless", "extension property lookup requires headless Kotlin CodeEdit")
	if ready:
		var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
		var original := editor.text
		var base := EditorInterface.get_base_control()
		var target := "AnalysisExtensionProperties.kt"
		var source := """package test.project
import sdk.editor.extensionproperties.title as Label
fun inspect(view: List<String>) = view.Label
"""
		var inferred := await _analysis_source_preview(editor, base, source, 2, "Label", target)
		var revised_source := source.replace("List<String>", "String")
		var revised := await _analysis_source_preview(editor, base, revised_source, 4, "Label", target)
		var nullable := revised_source.replace("view: String", "view: String?").replace("view.", "view?.")
		var safe := await _analysis_source_preview(editor, base, nullable, 4, "Label", target)
		var mutable_read := await _analysis_source_preview(editor, base,
			"package test.project\nimport sdk.editor.extensionproperties.editable\nfun inspect(view: String) = view.editable\n",
			11, "editable", target)
		var member_source := """package test.project
class Panel {
    fun inspect(view: String) = view.title
    private val String.title: String get() = "panel"
}
"""
		var member := await _analysis_probe_lookup(editor, member_source, "title", 2, 3)
		_check(inferred and revised and safe and mutable_read and member and editor.text == member_source,
			"extension property lookup ignored its receiver, unsaved state, mutability or getter declaration")
		var refused := true
		for fixture in [
			[source.replace("List<String>", "List<Int>"), "Label", 2],
			["package test.project\nimport sdk.editor.extensionproperties.Both\nimport sdk.editor.extensionproperties.conflict\nfun inspect(view: Both) = view.conflict\n", "conflict", 3],
			["package test.project\nimport sdk.editor.extensionproperties.hidden\nfun inspect(view: String) = view.hidden\n", "hidden", 2],
		]:
			editor.text = fixture[0]
			var symbol: String = fixture[1]
			var line: int = fixture[2]
			refused = await _p5295_lookup_refused(editor, base, symbol, line, editor.get_line(line).find(symbol) + 1) and refused
		_check(refused, "invalid, invisible or ambiguous extension property opened a target")
		var added: Array[String] = []
		for index in range(65):
			var filename := "res://scripts/ExtensionPropertyCap%03d.kt" % index
			var file := FileAccess.open(filename, FileAccess.WRITE)
			if file != null:
				file.store_string("package extensionproperty.cap_%03d\nfun decoy() = %d\n" % [index, index])
				file.close()
				added.append(filename)
		var fallback := await _analysis_source_preview(editor, base, source.replace("inspect", "inspectLater"), 2, "Label", target)
		_check(added.size() == 65 and fallback, "extension property lookup did not fall back above the standalone file ceiling")
		for filename in added:
			_check(DirAccess.remove_absolute(filename) == OK, "failed to remove extension property index fixture")
		print("KOTLIN_ANALYSIS_EXTENSION_PROPERTY_LOOKUP inferred=", inferred, " unsaved_revised=", revised,
			" safe=", safe, " mutable_read=", mutable_read, " member=", member, " refused=", refused,
			" oversized_fallback=", fallback)
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK, "failed to close the Analysis API extension property fixture tab")
		_check(FileAccess.get_file_as_string(path) == disk, "extension property lookup touched the source file")
		await _frames(3)
	print("KOTLIN_ANALYSIS_EXTENSION_PROPERTY_LOOKUP_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_attached_bare_completion() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "attachment completion requires headless Kotlin CodeEdit")
	if editor != null:
		var original := editor.text
		var typed_source := """package test.project
import sdk.attachmentmenu.menuTitle as attachedTitle
import sdk.attachmentmenu.menuCount as attachedCount
fun inspect(): String = attached
"""
		if OS.get_environment("GODOT_KOTLIN_ATTACHED_MENU_MISMATCH") == "1":
			var refused := await _attached_menu_refused(editor, typed_source, 3)
			_check(refused, "a mismatched source archive offered an attachment candidate")
			print("KOTLIN_ATTACHED_BARE_COMPLETION source_mismatch_refused=", refused)
		else:
			var typed := await _await_compiler_options(editor, typed_source, 3, "attached", ["attachedTitle"], 18000)
			var revised_source := typed_source.replace("(): String", "(): Int")
			var revised := await _await_compiler_options(editor, revised_source, 3, "attached", ["attachedCount"], 18000)
			var invocation_source := """package test.project
import sdk.attachmentmenu.menuFormat as attachedFormat
fun inspect(): String = attached(17)
"""
			var invoked := await _await_compiler_options(editor, invocation_source, 2, "attached", ["attachedFormat"], 18000)
			_check(typed and revised and invoked and editor.text == invocation_source,
				"attached completion lost the exact expected type, current buffer, or written argument")
			var over_budget := """package test.project
import sdk.attachmentmenu.menuTitle as attachedA
import sdk.attachmentmenu.menuTitle as attachedB
import sdk.attachmentmenu.menuTitle as attachedC
import sdk.attachmentmenu.menuTitle as attachedD
import sdk.attachmentmenu.menuTitle as attachedE
fun inspect(): String = attached
"""
			var refused := await _attached_menu_refused(editor, over_budget, 6)
			_check(refused, "more than four attachment spellings reached the menu")
			print("KOTLIN_ATTACHED_BARE_COMPLETION typed=", typed, " unsaved_revised=", revised,
				" invocation=", invoked, " budget_refused=", refused)
		editor.cancel_code_completion()
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK, "failed to close the attachment completion tab")
		_check(FileAccess.get_file_as_string(path) == disk, "attachment completion touched the source file")
		await _frames(3)
	print("KOTLIN_ATTACHED_BARE_COMPLETION_RESULT failures=", failures)
	get_tree().quit(failures)


func _attached_menu_refused(editor: CodeEdit, source: String, row: int) -> bool:
	editor.cancel_code_completion()
	editor.text = source
	editor.set_caret_line(row)
	editor.set_caret_column(editor.get_line(row).length())
	editor.request_code_completion(true)
	var offered := await _until_ms(func(): return not editor.get_code_completion_options().is_empty(), 21000)
	return not offered and editor.text == source


func _kotlin_import_lookup() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	var ready := await _until_ms(func():
		var tab := scripts.get_current_editor()
		var current := scripts.get_current_script()
		var code := tab.get_base_editor() as CodeEdit if tab != null else null
		# The stock ScriptEditor handler is present before Kotlin connects on its editor tick.
		return (current != null and current.resource_path == path and code != null
			and code.get_signal_connection_list("symbol_lookup").size() >= 2)
	, 2500)
	_check(ready and DisplayServer.get_name() == "headless", "import navigation requires headless Kotlin CodeEdit")
	if ready:
		var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
		var original := editor.text
		var base := EditorInterface.get_base_control()
		var cases := [
			["property_directive", "import sdk.editor.config.answerSize as importedSize", 1, "answerSize", 3, "val String.answerSize: Int get() = length"],
			["alias_declaration", "import sdk.editor.config.answerSize as importedSize", 1, "importedSize", 3, "val String.answerSize: Int get() = length"],
			["alias_usage", "import sdk.editor.config.answerSize as importedSize\nfun inspect() = \"abc\".importedSize", 2, "importedSize", 3, "val String.answerSize: Int get() = length"],
			["unique_function", "import sdk.editor.config.uniqueSetting", 1, "uniqueSetting", 4, "fun uniqueSetting() = 17"],
			["inaccessible", "import sdk.editor.config.hiddenSetting", 1, "hiddenSetting", -1, ""],
			["overload_group", "import sdk.editor.config.overloadSetting as Choose", 1, "Choose", -1, ""],
			["conflicting_alias", "import sdk.editor.config.answerSize as Selected\nimport sdk.editor.config.uniqueSetting as Selected", 1, "Selected", -1, ""],
			["package_segment", "import sdk.editor.config.Outer.Middle.Mark", 1, "config", -1, ""],
		]
		var annotated_body := "import sdk.editor.config.Outer.Middle.Mark as Review\n@Review fun inspect() = 0"
		var classifiers := [
			["classifier_directive", "import sdk.editor.config.Profile as Pick", 1, "Profile", 8, "class Profile"],
			["typealias_declaration", "import sdk.editor.config.ActiveProfile as Current", 1, "Current", 9, "typealias ActiveProfile = Profile"],
			["nested_owner", annotated_body, 1, "Outer", 11, "class Outer {"],
			["nested_middle", annotated_body, 1, "Middle", 12, "    class Middle {"],
			["nested_annotation", annotated_body, 1, "Mark", 13, "        annotation class Mark"],
			["nested_annotation_alias", annotated_body, 1, "Review", 13, "        annotation class Mark"],
			["annotation_usage", annotated_body, 2, "Review", 13, "        annotation class Mark"],
			["private_nested", "import sdk.editor.config.Outer.HiddenProfile as Missing", 1, "Missing", -1, ""],
		]
		var enum_body := "import sdk.editor.config.ViewState.READY as Current\nfun inspect() = Current"
		var members := [
			["object_property", "import sdk.editor.config.Theme.accent", 1, "accent", 19, "    val accent = 3"],
			["object_function_alias", "import sdk.editor.config.Theme.format as Render", 1, "Render", 20, "    fun format(value: Int) = value"],
			["companion_property", "import sdk.editor.config.Palette.Options.text", 1, "text", 28, "        const val text = \"bright\""],
			["companion_owner", "import sdk.editor.config.Palette.Options.text", 1, "Options", 27, "    companion object Options {"],
			["enum_entry_alias", enum_body, 1, "Current", 33, "    READY, BUSY"],
		]
		match OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE_FOCUS"):
			"import_classifiers":
				cases = classifiers
			"import_members":
				cases = members + [
					["enum_entry_usage", enum_body, 2, "Current", 33, "    READY, BUSY"],
					["private_object_member", "import sdk.editor.config.Theme.hidden as Inaccessible", 1, "Inaccessible", -1, ""],
					["object_overload_group", "import sdk.editor.config.Theme.overloaded as Unresolved", 1, "Unresolved", -1, ""],
					["member_package_segment", "import sdk.editor.config.Palette.Options.text", 1, "config", -1, ""],
				]
			_:
				cases.append_array(classifiers)
				cases.append_array(members)
		for fixture in cases:
			var row: int = fixture[2]
			var name: String = fixture[3]
			var expected_row: int = fixture[4]
			var source: String = "package test.project\n" + fixture[1] + "\n"
			editor.text = source
			var column := editor.get_line(row).find(name) + 1
			if expected_row < 0:
				var refused := await _p5295_lookup_refused(editor, base, name, row, column)
				print("KOTLIN_IMPORT_LOOKUP case=", fixture[0], " refused=", refused)
				_check(refused, "unproven import offered a target")
				continue
			editor.set_caret_line(0, false)
			editor.symbol_lookup.emit(name, row, column)
			var exact := await _until_ms(func():
				var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
				if dialog == null or not dialog.visible or not dialog.title.ends_with("/EditorImportModel.kt"):
					return false
				var preview := dialog.get_node_or_null("KotlinSourceCode") as CodeEdit
				return (preview != null and not preview.editable and preview.get_caret_line() == expected_row
					and preview.get_line(expected_row) == fixture[5])
			, 18000)
			var popup := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
			if popup != null:
				popup.hide()
			var unchanged := editor.text == source and editor.get_caret_line() == 0
			print("KOTLIN_IMPORT_LOOKUP case=", fixture[0], " exact=", exact, " unchanged=", unchanged)
			_check(exact and unchanged, "import did not open the exact source without changing the edited buffer")
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK, "failed to close the import lookup tab")
		_check(FileAccess.get_file_as_string(path) == disk, "import lookup touched the source file")
		await _frames(3)
	print("KOTLIN_IMPORT_LOOKUP_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_annotation_completion() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	var ready := await _until_ms(func():
		return (scripts.get_current_script() != null and scripts.get_current_script().resource_path == path
			and scripts.get_current_editor() != null and scripts.get_current_editor().get_base_editor() is CodeEdit)
	, 2500)
	_check(ready and DisplayServer.get_name() == "headless", "annotation completion requires headless Kotlin CodeEdit")
	if ready:
		var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
		var original := editor.text
		var imports := """package test.project
import audit.tags.AuditTag
import audit.tags.AuditClassOnly
import audit.tags.AuditOrdinary
@Aud
fun inspect() = 0
"""
		var direct := await _await_compiler_options(editor, imports, 4, "Aud", ["AuditTag"], 18000)
		_check(direct and editor.text == imports, "completion ignored the imported annotation or offered an invalid target")
		var alias := """package test.project
import audit.tags.AuditTag as Review
@get:Rev(7) val inspect: Int get() = 0
"""
		var getter := await _await_compiler_options(editor, alias, 2, "Rev", ["Review"], 18000)
		_check(getter and editor.text == alias, "completion ignored the annotation alias or changed its arguments")
		var local := """package test.project
@Target(AnnotationTarget.FUNCTION) annotation class LocalMarker
@LocalM fun inspect() = 0
"""
		var local_type := await _await_compiler_options(editor, local, 2, "LocalM", ["LocalMarker"], 18000)
		_check(local_type and editor.text == local, "completion ignored an unsaved annotation declaration")
		var refused := true
		for fixture in [
			["import audit.tags.HiddenTag\n@HiddenT fun inspect() = 0", "HiddenT", 18000],
			["import audit.tags.AuditTag\nfun inspect() = run Aud@ { return@Aud 7 }", "return@Aud", 2000],
		]:
			editor.cancel_code_completion()
			var source: String = "package test.project\n" + fixture[0] + "\n"
			editor.text = source
			editor.set_caret_line(2)
			editor.set_caret_column(editor.get_line(2).find(fixture[1]) + fixture[1].length())
			editor.request_code_completion(true)
			var offered := await _until_ms(func(): return not editor.get_code_completion_options().is_empty(), fixture[2])
			refused = refused and not offered and editor.text == source
		_check(refused, "completion offered an inaccessible annotation or a return label")
		print("KOTLIN_ANNOTATION_COMPLETION imported=", direct, " use_site_alias=", getter,
			" unsaved_local=", local_type, " refused=", refused)
		editor.cancel_code_completion()
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK, "failed to close the annotation completion tab")
		_check(FileAccess.get_file_as_string(path) == disk, "annotation completion touched the source file")
		await _frames(3)
	print("KOTLIN_ANNOTATION_COMPLETION_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_named_argument_completion() -> void:
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "argument label completion requires CodeEdit")
	if editor != null:
		var original := editor.text
		var header := "package test.project\nimport editor.options.*\n"
		var rows := [
			["function", header + "fun inspect() = configureText(1, optionT = 12)\n", 2, "optionT", ["optionTimeout"]],
			["constructor", header + "fun inspect() = Panel(layoutW = 30)\n", 2, "layoutW", ["layoutWidth"]],
			["member_overload", header + "fun inspect() = Preferences().apply(1, preset = 2)\n", 2, "preset", ["presetWidth"]],
			["unsaved_overload", header + "fun inspect() = Preferences().apply(\"one\", preset = \"wide\")\n", 2, "preset", ["presetName"]],
		]
		for row in rows:
			var exact := await _await_compiler_options(editor, row[1], row[2], row[3], row[4], 13000)
			var passed: bool = exact and editor.text == row[1]
			print("KOTLIN_NAMED_ARGUMENT_COMPLETION case=", row[0], " passed=", passed)
			_check(passed, "argument label completion failed for " + row[0])
		var refused_source := header + "fun inspect() = configureText(1, optionTimeout = 2, optionT = 7)\n"
		editor.cancel_code_completion()
		editor.text = refused_source
		editor.set_caret_line(2)
		editor.set_caret_column(editor.get_line(2).rfind("optionT") + "optionT".length())
		editor.request_code_completion(true)
		var offered := await _until_ms(func(): return not editor.get_code_completion_options().is_empty(), 16000)
		_check(not offered and editor.text == refused_source, "duplicate or mistyped argument label was offered")
		print("KOTLIN_NAMED_ARGUMENT_COMPLETION duplicate_refused=", not offered)
		editor.cancel_code_completion()
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK and FileAccess.get_file_as_string(path) == disk,
			"argument label completion changed the saved file")
	await _frames(3)
	print("KOTLIN_NAMED_ARGUMENT_COMPLETION_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_constructor_alias_argument_labels() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "constructor alias labels require CodeEdit")
	if editor != null:
		var original := editor.text
		var base := EditorInterface.get_base_control()
		var fixtures := [
			["generic_alias", "package test.project\nfun run() = audit.construct.TextHolder(det = \"kept\")\n",
				1, 2],
			["renamed_secondary", "package test.project\nimport audit.construct.PanelAlias as Screen\nfun run() = Screen(det = \"kept\")\n",
				2, 9],
			["ordinary_control", "package test.project\nimport audit.construct.Holder\nfun run() = Holder<String>(det = \"kept\")\n",
				2, 2],
		]
		for row in fixtures:
			var expected := String(row[1]).replace("(det =", "(details =")
			var completed := await _await_compiler_options(editor, row[1], row[2], "det", ["details"], 12500)
			if completed:
				editor.set_code_completion_selected_index(0)
				editor.confirm_code_completion(true)
				completed = editor.text == expected
			editor.cancel_code_completion()
			var exact := await _analysis_source_preview(editor, base, expected, row[3], "details", "ConstructorAliasLabels.kt", row[2])
			print("KOTLIN_CONSTRUCTOR_ALIAS_ARGUMENT_LABEL case=", row[0], " completion=", completed, " exact=", exact)
			_check(completed and exact, "constructor alias argument label failed for " + row[0])
		editor.text = "package test.project\nfun run() = audit.construct.AmbiguousAlias(details = null)\n"
		var ambiguous := await _p5295_lookup_refused(editor, base, "details", 1, editor.get_line(1).find("details") + 1)
		print("KOTLIN_CONSTRUCTOR_ALIAS_ARGUMENT_LABEL ambiguous_refused=", ambiguous)
		_check(ambiguous, "ambiguous constructor alias navigated to one candidate")
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK and FileAccess.get_file_as_string(path) == disk,
			"constructor alias argument labels changed the saved file")
	await _frames(3)
	print("KOTLIN_CONSTRUCTOR_ALIAS_ARGUMENT_LABEL_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_inherited_argument_labels() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "inherited labels require CodeEdit")
	if editor != null:
		var original := editor.text
		var base := EditorInterface.get_base_control()
		var fixtures := [
			["superclass", "package test.project\nimport audit.members.Panel\nfun run(panel: Panel) = panel.inspect(det = \"kept\")\n",
				2, "details", 2],
			["interface", "package test.project\nimport audit.members.NamedPanel\nfun run(panel: NamedPanel) = panel.show(det = \"kept\")\n",
				2, "details", 7],
			["ordinary_control", "package test.project\nimport audit.members.neutral\nfun run() = neutral(det = \"kept\")\n",
				2, "detailValue", 10],
		]
		for row in fixtures:
			var expected := String(row[1]).replace("(det =", "(" + str(row[3]) + " =")
			var completed := await _await_compiler_options(editor, row[1], row[2], "det", [row[3]], 12500)
			if completed:
				editor.set_code_completion_selected_index(0)
				editor.confirm_code_completion(true)
				completed = editor.text == expected
			editor.cancel_code_completion()
			var exact := await _analysis_source_preview(editor, base, expected, row[4], row[3], "InheritedArgumentLabels.kt", row[2])
			print("KOTLIN_INHERITED_ARGUMENT_LABEL case=", row[0], " completion=", completed, " exact=", exact)
			_check(completed and exact, "inherited argument label failed for " + row[0])
		editor.text = "package test.project\nimport audit.members.Both\nfun run(value: Both) = value.choose(details = \"kept\")\n"
		var ambiguous := await _p5295_lookup_refused(editor, base, "details", 2, editor.get_line(2).find("details") + 1)
		print("KOTLIN_INHERITED_ARGUMENT_LABEL intersection_refused=", ambiguous)
		_check(ambiguous, "intersection parameter navigated to an arbitrary source")
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK and FileAccess.get_file_as_string(path) == disk,
			"inherited argument labels changed the saved file")
	await _frames(3)
	print("KOTLIN_INHERITED_ARGUMENT_LABEL_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_delegated_argument_labels() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "delegated argument labels require CodeEdit")
	if editor != null:
		var original := editor.text
		var base := EditorInterface.get_base_control()
		var fixtures := [
			["this", "package test.project\nclass Local(\n    val details: String,\n) {\n    constructor(seed: Int) : this(det = seed.toString())\n}\n",
				4, "details", 2],
			["super", "package test.project\nimport audit.construct.Panel\nclass Child : Panel {\n    constructor(seed: Int) : super(det = seed.toString())\n}\n",
				3, "details", 2],
			["ordinary_control", "package test.project\nimport audit.construct.neutral\nfun inspect() = neutral(det = \"kept\")\n",
				2, "detailValue", 4],
		]
		for row in fixtures:
			var expected := String(row[1]).replace("(det =", "(" + str(row[3]) + " =")
			var completed := await _await_compiler_options(editor, row[1], row[2], "det", [row[3]], 12500)
			if completed:
				editor.set_code_completion_selected_index(0)
				editor.confirm_code_completion(true)
				completed = editor.text == expected
			editor.cancel_code_completion()
			var exact := false
			if row[0] == "this":
				exact = await _analysis_probe_lookup(editor, expected, row[3], row[2], row[4])
				exact = exact and editor.text == expected
			else:
				exact = await _analysis_source_preview(editor, base, expected, row[4], row[3], "DelegatedLabels.kt", row[2])
			print("KOTLIN_DELEGATED_ARGUMENT_LABEL case=", row[0], " completion=", completed, " exact=", exact)
			_check(completed and exact, "delegated argument label failed for " + row[0])
		editor.text = "package test.project\nimport audit.construct.Panel\nclass Child : Panel {\n    constructor() : super(details = 7)\n}\n"
		var wrong := await _p5295_lookup_refused(editor, base, "details", 3, editor.get_line(3).find("details") + 1)
		print("KOTLIN_DELEGATED_ARGUMENT_LABEL invalid_refused=", wrong)
		_check(wrong, "invalid delegated argument navigated")
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK and FileAccess.get_file_as_string(path) == disk,
			"delegated argument labels changed the saved file")
	await _frames(3)
	print("KOTLIN_DELEGATED_ARGUMENT_LABEL_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_annotation_vararg_labels() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "annotation vararg labels require CodeEdit")
	if editor != null:
		var original := editor.text
		var base := EditorInterface.get_base_control()
		var fixtures := [
			["array", "package test.project\nimport audit.tags.CollectionTag\n@CollectionTag(na = [\"preserve\", \"these\"]) fun inspect() = 0\n",
				2, "na", "names", 3],
			["empty_alias", "package test.project\n@get:audit.tags.CollectionAlias(na = []) val inspect: Int get() = 0\n",
				1, "na", "names", 3],
			["scalar_control", "package test.project\nimport audit.tags.CollectionTag\n@CollectionTag(no = \"kept\") fun inspect() = 0\n",
				2, "no", "note", 4],
		]
		for row in fixtures:
			var expected := String(row[1]).replace("(" + str(row[3]) + " =", "(" + str(row[4]) + " =")
			var completed := await _await_compiler_options(editor, row[1], row[2], row[3], [row[4]], 12500)
			if completed:
				editor.set_code_completion_selected_index(0)
				editor.confirm_code_completion(true)
				completed = editor.text == expected
			editor.cancel_code_completion()
			var exact := await _analysis_source_preview(editor, base, expected, row[5], row[4], "AnnotationVarargLabels.kt", row[2])
			print("KOTLIN_ANNOTATION_VARARG_LABEL case=", row[0], " completion=", completed, " exact=", exact)
			_check(completed and exact, "annotation vararg label failed for " + row[0])
		var quoted_completions := [
			["keyword", "package test.project\n@audit.tags.QuotedTag(`wh` = \"kept\") fun inspect() = 0\n",
				"`wh", "`when", "when", true],
			["first_word", "package test.project\n@audit.tags.QuotedTag(`searc` = [\"kept\"]) fun inspect() = 0\n",
				"`searc", "`search keys", "search keys", true],
			["existing_prefix", "package test.project\n@get:audit.tags.QuotedAlias(`search ke` = []) val inspect: Int get() = 0\n",
				"`search ke", "`search keys", "keys", true],
			["ordinary_merge", "package test.project\nfun inspect() = audit.tags.trace(`trace i` = \"kept\")\n",
				"`trace i", "`trace id", "id", false],
		]
		for row in quoted_completions:
			var expected := String(row[1]).replace(row[2], row[3])
			var completed := await _await_compiler_options(editor, row[1], 1, row[2], [row[4]], 8000)
			if completed:
				editor.set_code_completion_selected_index(0)
				editor.confirm_code_completion(row[5])
				completed = editor.text == expected
				if completed:
					editor.undo()
					completed = editor.text == row[1]
			editor.cancel_code_completion()
			print("KOTLIN_QUOTED_ARGUMENT_COMPLETION case=", row[0], " preserved=", completed)
			_check(completed, "quoted argument label completion failed for " + row[0])
		var quoted_labels := [
			["quoted_scalar", "package test.project\n@audit.tags.QuotedTag(`when` = \"kept\") fun inspect() = 0\n",
				"when", 11],
			["quoted_vararg_alias", "package test.project\n@get:audit.tags.QuotedAlias(`search keys` = []) val inspect: Int get() = 0\n",
				"search", 10],
			["quoted_call_control", "package test.project\nfun inspect() = audit.tags.trace(`trace id` = \"kept\")\n",
				"trace id", 15],
		]
		for row in quoted_labels:
			var exact := await _analysis_source_preview(editor, base, row[1], row[3], row[2],
				"AnnotationVarargLabels.kt", 1)
			print("KOTLIN_QUOTED_ARGUMENT_LABEL case=", row[0], " exact=", exact)
			_check(exact, "quoted argument label failed for " + row[0])
		editor.text = "package test.project\n@audit.tags.QuotedAlias(`search keys` = [7]) fun inspect() = 0\n"
		var quoted_refused := await _p5295_lookup_refused(editor, base, "keys", 1, editor.get_line(1).find("keys") + 1)
		print("KOTLIN_QUOTED_ARGUMENT_LABEL invalid_refused=", quoted_refused)
		_check(quoted_refused, "invalid quoted annotation array navigated")
		var invalid := "package test.project\n@audit.tags.QuotedAlias(`search ke` = [7]) fun inspect() = 0\n"
		editor.text = invalid
		editor.set_caret_line(1)
		editor.set_caret_column(editor.get_line(1).find("search ke") + "search ke".length())
		editor.request_code_completion(true)
		var invalid_menu := await _until_ms(func(): return not editor.get_code_completion_options().is_empty(), 6000)
		var rejected := not invalid_menu and editor.text == invalid
		print("KOTLIN_QUOTED_ARGUMENT_COMPLETION invalid_refused=", rejected)
		_check(rejected, "invalid annotation array offered a quoted label")
		editor.cancel_code_completion()
		editor.text = "package test.project\nimport audit.tags.CollectionTag\n@CollectionTag(names = [7]) fun inspect() = 0\n"
		var wrong := await _p5295_lookup_refused(editor, base, "names", 2, editor.get_line(2).find("names") + 1)
		print("KOTLIN_ANNOTATION_VARARG_LABEL invalid_refused=", wrong)
		_check(wrong, "invalid annotation array navigated")
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK and FileAccess.get_file_as_string(path) == disk,
			"annotation vararg labels changed the saved file")
	await _frames(3)
	print("KOTLIN_ANNOTATION_VARARG_LABEL_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_quoted_label_middle() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "quoted label middle requires CodeEdit")
	if editor != null:
		var original := editor.text
		var rows := [
			["current_tail", "@audit.tags.QuotedTag(`search key` = [\"keep\"]) fun test() = 0",
				"`search ke", "`search key`", "`search keys`", "keys"],
			["following_word", "@get:audit.tags.QuotedAlias(`sear keys` = []) val test: Int get() = 0",
				"`sea", "`sear keys`", "`search keys`", "search"],
			["both_sides", "fun test() = audit.tags.submit(`channel rou name` = \"keep\")",
				"`channel ro", "`channel rou name`", "`channel route name`", "route"],
			["punctuation_end", "@audit.tags.PunctuatedTag(`search-ke` = \"kept\") fun test() = 0",
				"`search-ke", "`search-ke`", "`search-keys`", "keys"],
			["punctuation_both", "@get:audit.tags.PunctuatedAlias(`range-fi+limit` = []) val test: Int get() = 0",
				"`range-f", "`range-fi+limit`", "`range-filter+limit`", "filter"],
			["punctuation_right", "fun test() = audit.tags.owners(`owner!trac-id` = \"keep\")",
				"`owner!tra", "`owner!trac-id`", "`owner!trace-id`", "trace"],
			["tab_separator", "fun test() = audit.tags.tabLabel(`trace\tke` = \"keep\")",
				"`trace\tke", "`trace\tke`", "`trace\tkeys`", "keys"],
			["tab_vararg_alias", "@get:audit.tags.TabAlias(`trace\tke+limit` = []) val test: Int get() = 0",
				"`trace\tk", "`trace\tke+limit`", "`trace\tkeys+limit`", "keys"],
			["combining_tail", "fun test() = audit.tags.composedLabel(`cafe\u0301` = \"keep\")",
				"`cafe", "`cafe\u0301`", "`cafe\u0301Keys`", "cafe\u0301Keys"],
			["combining_prefix", "@get:audit.tags.UnicodeLabelAlias(`re\u0301sume-keys` = []) val test: Int get() = 0",
				"`re\u0301s", "`re\u0301sume-keys`", "`re\u0301sume\u0301-keys`", "re\u0301sume\u0301"],
			["single_quote_right", "fun test() = audit.tags.singleQuoteLabel(`sear'keys` = \"keep\")",
				"`se", "`sear'keys`", "`search'keys`", "search"],
			["double_quote_right", "@get:audit.tags.DoubleQuoteAlias(`sear\"keys` = []) val test: Int get() = 0",
				"`se", "`sear\"keys`", "`search\"keys`", "search"],
			["balanced_quotes_left", "fun test() = audit.tags.balancedQuoteLabel(`owner'a'ke` = \"keep\")",
				"`owner'a'ke", "`owner'a'ke`", "`owner'a'keys`", "keys"],
			["nonbreaking_space", "fun test() = audit.tags.nonbreakingLabel(`trace\u00a0ke` = \"keep\")",
				"`trace\u00a0ke", "`trace\u00a0ke`", "`trace\u00a0keys`", "trace\u00a0keys"],
			["en_dash_tail", "fun test() = audit.tags.dashLabel(`trace\u2013key` = \"keep\")",
				"`trace\u2013ke", "`trace\u2013key`", "`trace\u2013keys`", "trace\u2013keys"],
			["middle_dot_alias", "@get:audit.tags.MiddleDotAlias(`trace\u00b7ke+limit` = []) val test: Int get() = 0",
				"`trace\u00b7k", "`trace\u00b7ke+limit`", "`trace\u00b7keys+limit`", "trace\u00b7keys"],
		]
		var glyphs := OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kquotedlabelglyphs"
		if glyphs:
			rows = [
				["currency_before_caret", 'fun test() = audit.tags.mixedGlyphs(`trace€🚀∑、 key` = "keep")',
					"`trace€", "`trace€🚀∑、 key`", "`trace€🚀∑、 keys`", "trace€🚀∑、 keys"],
				["symbol_in_prefix", 'fun test() = audit.tags.mixedGlyphs(`trace€🚀∑、 ke` = "keep")',
					"`trace€🚀∑、 k", "`trace€🚀∑、 ke`", "`trace€🚀∑、 keys`", "trace€🚀∑、 keys"],
				["edge_separators", 'fun test() = audit.tags.edgeLabel(`-9tra keys+` = "keep")',
					"`-9tr", "`-9tra keys+`", "`-9trace keys+`", "9trace"],
				["trailing_separator", 'fun test() = audit.tags.edgeLabel(`-9trace ke+` = "keep")',
					"`-9trace k", "`-9trace ke+`", "`-9trace keys+`", "keys"],
				["leading_emoji_alias", "@get:audit.tags.SymbolAlias(`🚀move→ke+limit` = []) val test: Int get() = 0",
					"`🚀", "`🚀move→ke+limit`", "`🚀move→keys+limit`", "🚀move→keys"],
			]
		for row in rows:
			var source := "package test.project\n" + str(row[1]) + "\n"
			var expected := source.replace(row[3], row[4])
			var passed := true
			for replace in [true, false]:
				var present := await _await_compiler_options(editor, source, 1, row[2], [row[5]], 8000)
				if present:
					editor.set_code_completion_selected_index(0)
					editor.confirm_code_completion(replace)
					present = editor.text == expected
					if present:
						editor.undo()
						present = editor.text == source
				editor.cancel_code_completion()
				passed = passed and present
			print("KOTLIN_QUOTED_LABEL_MIDDLE case=", row[0], " preserved=", passed)
			_check(passed, "quoted label middle completion failed for " + row[0])
		var refused := true
		var rejected_rows := [
			["@audit.tags.QuotedTag(`search kez` = [\"keep\"]) fun test() = 0", "search ke"],
			["@audit.tags.QuotedTag(`sear notes` = []) fun test() = 0", "sea"],
			["@audit.tags.QuotedAlias(`search key` = [7]) fun test() = 0", "search ke"],
			["@audit.tags.PunctuatedAlias(`range-fi+wrong` = []) fun test() = 0", "range-f"],
			["@audit.tags.PunctuatedAlias(`range-fi+limit` = [7]) fun test() = 0", "range-f"],
			["fun test() = audit.tags.composedLabel(`caf\u00e9` = \"keep\")", "`caf"],
			["fun test() = audit.tags.singleQuoteLabel(`search'ke` = \"keep\")", "`search'ke"],
			["@get:audit.tags.DoubleQuoteAlias(`search\"ke` = []) val test: Int get() = 0", "`search\"ke"],
			["fun test() = audit.tags.singleQuoteLabel(`search` = \"keep\")", "`search"],
			["@get:audit.tags.DoubleQuoteAlias(`sear\"keys` = [7]) val test: Int get() = 0", "`se"],
			["fun test() = audit.tags.dashLabel(`trace\u2013kez` = \"keep\")", "`trace\u2013ke"],
			["@get:audit.tags.MiddleDotAlias(`trace\u00b7ke+limit` = [7]) val test: Int get() = 0", "`trace\u00b7k"],
		]
		if glyphs:
			rejected_rows = [
				['fun test() = audit.tags.mixedGlyphs(`trace€🚀∑、 kez` = "keep")', "`trace€"],
				["@get:audit.tags.SymbolAlias(`🚀move→ke+limit` = [7]) val test: Int get() = 0", "`🚀"],
			]
		for row in rejected_rows:
			var untouched := "package test.project\n" + str(row[0]) + "\n"
			editor.text = untouched
			editor.set_caret_line(1)
			editor.set_caret_column(editor.get_line(1).find(row[1]) + str(row[1]).length())
			editor.request_code_completion(true)
			var opened := await _until_ms(func(): return not editor.get_code_completion_options().is_empty(), 4000)
			refused = refused and not opened and editor.text == untouched
			editor.cancel_code_completion()
		print("KOTLIN_QUOTED_LABEL_MIDDLE refused=", refused)
		_check(refused, "quoted label middle should preserve mismatched suffix or invalid value")
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK and FileAccess.get_file_as_string(path) == disk,
			"quoted label middle changed the saved file")
	await _frames(3)
	print("KOTLIN_QUOTED_LABEL_MIDDLE_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_annotation_argument_labels() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "annotation labels require CodeEdit")
	if editor != null:
		var original := editor.text
		var base := EditorInterface.get_base_control()
		var fixtures := [
			["direct", "package test.project\nimport audit.tags.AuditTag\n@AuditTag(det = \"x\") fun inspect() = 0\n",
				2, "details", 3],
			["qualified_alias", "package test.project\n@get:audit.tags.AuditAlias(det = \"x\") val inspect: Int get() = 0\n",
				1, "details", 3],
			["ordinary_control", "package test.project\nimport audit.tags.refine\nfun inspect() = refine(det = \"x\")\n",
				2, "detailValue", 7],
		]
		for row in fixtures:
			var expected := String(row[1]).replace("(det =", "(" + str(row[3]) + " =")
			var completed := await _await_compiler_options(editor, row[1], row[2], "det", [row[3]], 12500)
			if completed:
				editor.set_code_completion_selected_index(0)
				editor.confirm_code_completion(true)
				completed = editor.text == expected
			editor.cancel_code_completion()
			var exact := await _analysis_source_preview(editor, base, expected, row[4], row[3], "AnnotationLabels.kt", row[2])
			print("KOTLIN_ANNOTATION_ARGUMENT_LABEL case=", row[0], " completion=", completed, " exact=", exact)
			_check(completed and exact, "annotation argument label failed for " + row[0])
		editor.text = "package test.project\nimport audit.tags.AuditTag\n@AuditTag(details = 7) fun inspect() = 0\n"
		var wrong := await _p5295_lookup_refused(editor, base, "details", 2, editor.get_line(2).find("details") + 1)
		print("KOTLIN_ANNOTATION_ARGUMENT_LABEL invalid_refused=", wrong)
		_check(wrong, "invalid annotation argument navigated")
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK and FileAccess.get_file_as_string(path) == disk,
			"annotation argument labels changed the saved file")
	await _frames(3)
	print("KOTLIN_ANNOTATION_ARGUMENT_LABEL_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_annotation_packages() -> void:
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "package annotation completion requires CodeEdit")
	if editor != null:
		var original := editor.text
		var rows := [
			["same_package", "package test.project\n@ProjectM fun inspect() = 0\n", 1, "ProjectM", ["ProjectMarker"]],
			["wildcard", "package test.project\nimport editor.labels.*\n@Session fun inspect() = 0\n", 2, "Session", ["SessionMarker"]],
			["qualified", "package test.project\n@editor.labels.Session fun inspect() = 0\n", 1, "Session", ["SessionMarker"]],
			["qualified_use_site", "package test.project\n@get:editor.labels.Session(7) val inspect: Int get() = 0\n", 1, "Session", ["SessionMarker"]],
			["same_package_typealias", "package test.project\n@InspectL fun inspect() = 0\n", 1, "InspectL", ["InspectLabel"]],
			["wildcard_typealias", "package test.project\nimport editor.labels.*\n@ReviewSt(7) fun inspect() = 0\n",
				2, "ReviewSt", ["ReviewStamp"]],
			["qualified_typealias", "package test.project\n@get:editor.labels.ReviewSt(7) val inspect: Int get() = 0\n",
				1, "ReviewSt", ["ReviewStamp"]],
		]
		for row in rows:
			var exact := await _await_compiler_options(editor, row[1], row[2], row[3], row[4], 9500)
			var passed: bool = exact and editor.text == row[1]
			print("KOTLIN_ANNOTATION_PACKAGE case=", row[0], " passed=", passed)
			_check(passed, "package annotation completion failed for " + row[0])
			if passed and row[0] == "qualified_typealias":
				editor.set_code_completion_selected_index(0)
				editor.confirm_code_completion(true)
				var inserted: bool = editor.text == String(row[1]).replace("ReviewSt(7)", "ReviewStamp(7)")
				print("KOTLIN_ANNOTATION_PACKAGE alias_inserted=", inserted)
				_check(inserted, "annotation alias insertion changed the use-site or arguments")
		editor.cancel_code_completion()
		var base := EditorInterface.get_base_control()
		var alias_use := "package test.project\n@InspectLabel fun inspect() = 0\n"
		var alias_exact := await _analysis_source_preview(editor, base, alias_use, 7, "InspectLabel", "LocalAnnotations.kt", 1)
		print("KOTLIN_ANNOTATION_PACKAGE alias_exact=", alias_exact)
		_check(alias_exact, "annotation alias use did not open its exact declaration")
		editor.text = "package test.project\n@InspectLabelWrong fun inspect() = 0\n"
		var wrong_use_refused := await _p5295_lookup_refused(editor, base, "InspectLabelWrong", 1, 2)
		print("KOTLIN_ANNOTATION_PACKAGE wrong_use_site_refused=", wrong_use_refused)
		_check(wrong_use_refused, "invalid target annotation alias navigated")
		var ambiguous_source := "package test.project\nimport editor.labels.*\nimport editor.labels.other.*\n@SessionM fun inspect() = 0\n"
		editor.cancel_code_completion()
		editor.text = ambiguous_source
		editor.set_caret_line(3)
		editor.set_caret_column(editor.get_line(3).find("SessionM") + "SessionM".length())
		editor.request_code_completion(true)
		var offered := await _until_ms(func(): return not editor.get_code_completion_options().is_empty(), 21000)
		_check(not offered and editor.text == ambiguous_source, "ambiguous wildcard annotation was offered")
		print("KOTLIN_ANNOTATION_PACKAGE ambiguous_refused=", not offered)
		editor.cancel_code_completion()
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK and FileAccess.get_file_as_string(path) == disk,
			"package annotation completion changed the saved file")
	await _frames(3)
	print("KOTLIN_ANNOTATION_PACKAGE_RESULT failures=", failures)
	get_tree().quit(failures)


func _kotlin_parameter_lookup() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "parameter lookup requires the headless Kotlin CodeEdit")
	if editor != null:
		var previous := editor.text
		var focus := OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE_FOCUS")
		if focus != "named_arguments":
			_check(await _parameter_lookup_workflow(editor, path), "parameter and local declaration lookup failed")
			_check(await _destructured_lookup_workflow(editor, path), "destructured declaration lookup failed")
			_check(await _implicit_invoke_lookup_workflow(editor), "implicit invocation lookup failed")
		if focus != "parameter_declarations":
			_check(await _named_argument_lookup_workflow(editor), "named argument label lookup failed")
		editor.text = previous
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK, "failed to close the parameter lookup tab")
		_check(FileAccess.get_file_as_string(path) == disk, "parameter lookup touched the source file")
		await _frames(3)
	print("KOTLIN_PARAMETER_LOOKUP_RESULT failures=", failures)
	get_tree().quit(failures)

func _named_argument_lookup_workflow(editor: CodeEdit) -> bool:
	var base := EditorInterface.get_base_control()
	var passed := true
	var cases := [
		["int_overload", "choose", 'choose(format = "r", level = 7)', "level", 3, "level: Int,"],
		["string_overload", "choose", 'choose(level = "r", format = 7)', "level", 7, "level: String,"],
		["constructor_parameter", "NamedDestination", "NamedDestination(detail = 7)", "detail", 13, "val detail: Int,"],
		["callee", "choose", 'choose(format = "r", level = 7)', "choose", 2, "fun choose("],
		["vararg_array", "gather", "gather(samples = intArrayOf(7, 8))", "samples", 16, "vararg samples: Int,"],
		["vararg_spread", "gather", 'gather(samples = *arrayOf("ok"))', "samples", 20, "vararg samples: String,"],
		["vararg_empty", "gather", "gather(samples = intArrayOf(), factor = 4)", "samples", 16, "vararg samples: Int,"],
		["vararg_tail", "gather", "gather(7, 8, factor = 5)", "factor", 17, "factor: Int = 1,"],
		["vararg_wrong_type", "gather", "gather(samples = booleanArrayOf(true))", "samples", 0, ""],
		["data_copy_generated", "CopyState", 'CopyState(0, "").copy(health = 7)', "health", 24, "val health: Int,"],
		["data_copy_second", "CopyState", 'CopyState(0, "").copy(label = "ready")', "label", 25, "val label: String,"],
		["data_copy_authored", "CopyState", 'CopyState(0, "").copy(health = "authored")', "health", 28, "health: String,"],
		["data_copy_generic", "Content", 'Content("old").copy(element = "new")', "element", 32, "val element: T,"],
		["data_copy_invalid", "CopyState", 'CopyState(0, "").copy(health = true)', "health", 0, ""],
		["unknown_label", "choose", 'choose(format = "r", missing = 7)', "missing", 0, ""],
		["ambiguous_overload", "nullableChoice", "nullableChoice(level = null)", "level", 0, ""],
	]
	var analysis_only := OS.get_environment("GODOT_KOTLIN_EDITOR_PROBE") == "kanalysisnamedargumentlookup"
	for fixture in cases:
		var id: String = fixture[0]
		if analysis_only and (id.begins_with("vararg_") or id.begins_with("data_copy_")):
			continue
		var source := "package test.project\nimport audit.named.%s\nval selected = %s\n" % [fixture[1], fixture[2]]
		var label: String = fixture[3]
		var line: int = fixture[4]
		editor.cancel_code_completion()
		editor.text = source
		var column := editor.get_line(2).find(label) + 1
		if line == 0:
			var refused := await _p5295_lookup_refused(editor, base, label, 2, column)
			print("KOTLIN_NAMED_ARGUMENT_LOOKUP case=", fixture[0], " refused=", refused)
			passed = refused and passed
			continue
		editor.set_caret_line(0, false)
		editor.symbol_lookup.emit(label, 2, column)
		var exact := await _until_ms(func():
			var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
			if dialog == null or not dialog.visible or not dialog.title.ends_with("/NamedCallModel.kt"):
				return false
			var preview := dialog.get_node_or_null("KotlinSourceCode") as CodeEdit
			return preview != null and not preview.editable and preview.get_caret_line() + 1 == line \
				and preview.get_line(line - 1).strip_edges() == fixture[5]
		, 18000)
		var popup := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
		if popup != null:
			popup.hide()
		var unchanged := editor.text == source and editor.get_caret_line() == 0
		print("KOTLIN_NAMED_ARGUMENT_LOOKUP case=", fixture[0], " exact=", exact, " unchanged=", unchanged)
		passed = exact and unchanged and passed
	return passed

func _parameter_lookup_workflow(editor: CodeEdit, path: String) -> bool:
	var source := """package test.project

fun inspect(
    scopeArgument: String,
): Int {
    val outside = scopeArgument.length
    val inside = run {
        val scopeArgument = listOf(1)
        scopeArgument.size
    }
    return outside + inside
}

val transform: (String) -> Int = {
    lambdaArgument ->
    lambdaArgument.length
}

context(requestContext: String)
fun contextProbe(): Int =
    requestContext.length

class Diameter(baseMeasure: Int) {
    val result = baseMeasure + 1
}

val implicit: (String) -> Int = {
    it.length
}
"""
	var parameter := await _analysis_probe_lookup(editor, source, "scopeArgument", 5, 3)
	var shadow := await _analysis_probe_lookup(editor, source, "scopeArgument", 8, 7)
	var lambda := await _analysis_probe_lookup(editor, source, "lambdaArgument", 15, 14)
	var context_argument := await _analysis_probe_lookup(editor, source, "requestContext", 20, 18)
	var initializer := await _analysis_probe_lookup(editor, source, "baseMeasure", 23, 22)
	editor.text = source
	editor.cancel_code_completion()
	editor.set_caret_line(0, false)
	editor.symbol_hovered.emit("scopeArgument", 5, editor.get_line(5).find("scopeArgument") + 1)
	var hover := await _until_ms(func():
		var panel := editor.get_node_or_null("KotlinSymbolTooltip")
		if panel == null or panel.get_child_count() != 1:
			return false
		var label := panel.get_child(0) as Label
		return (label != null and label.text.begins_with("scopeArgument: String")
			and label.text.ends_with(path + ":4") and editor.get_caret_line() == 0)
	, 18000)
	var live := source.replace("scopeArgument: String", "scopeArgument: CharSequence")
	editor.text = live
	var cleared := await _until_ms(func(): return not editor.has_node("KotlinSymbolTooltip"), 2000)
	editor.symbol_hovered.emit("scopeArgument", 5, editor.get_line(5).find("scopeArgument") + 1)
	var unsaved := await _until_ms(func():
		var panel := editor.get_node_or_null("KotlinSymbolTooltip")
		if panel == null or panel.get_child_count() != 1:
			return false
		var label := panel.get_child(0) as Label
		return label != null and label.text.begins_with("scopeArgument: CharSequence")
	, 18000)
	var refused := await _p5295_lookup_refused(editor, EditorInterface.get_base_control(), "it", 27, editor.get_line(27).find("it") + 1)
	_check(editor.text == live, "parameter reference modified the unsaved buffer")
	print("KOTLIN_PARAMETER_LOOKUP value=", parameter, " shadow=", shadow, " lambda=", lambda, " context=", context_argument,
		" initializer=", initializer, " hover=", hover, " hover_cleared=", cleared, " unsaved=", unsaved, " implicit_refused=", refused)
	return parameter and shadow and lambda and context_argument and initializer and hover and cleared and unsaved and refused

func _destructured_lookup_workflow(editor: CodeEdit, path: String) -> bool:
	var source := """package test.project
val selected: Int = 17

fun inspect(pair: Pair<String, Int>): Int {
    var (selected, _) = pair
    selected += "!"
    return selected.length
}

fun iteration(pairs: List<Pair<String, Int>>): Int {
    for ((_, selected) in pairs) {
        return selected
    }
    return 0
}

val transform: (Pair<String, Int>) -> Int = {
    (selected, _) ->
    selected.length
}
"""
	var write := await _analysis_probe_lookup(editor, source, "selected", 5, 4)
	var read := await _analysis_probe_lookup(editor, source, "selected", 6, 4)
	var loop := await _analysis_probe_lookup(editor, source, "selected", 11, 10)
	var lambda := await _analysis_probe_lookup(editor, source, "selected", 18, 17)
	editor.set_caret_line(0, false)
	editor.cancel_code_completion()
	editor.symbol_hovered.emit("selected", 11, editor.get_line(11).find("selected") + 1)
	var hover := await _until_ms(func():
		var panel := editor.get_node_or_null("KotlinSymbolTooltip")
		if panel == null or panel.get_child_count() != 1:
			return false
		var label := panel.get_child(0) as Label
		return label != null and label.text.begins_with("for ((_, selected) in pairs) {") \
			and label.text.ends_with(path + ":11") and editor.get_caret_line() == 0
	, 18000)
	var live := source.replace("for ((_, selected) in pairs)", "for ((selected, _) in pairs)").replace(
		"        return selected", "        return selected.length")
	editor.text = live
	var cleared := await _until_ms(func(): return not editor.has_node("KotlinSymbolTooltip"), 2000)
	var updated := await _analysis_probe_lookup(editor, live, "selected", 11, 10)
	_check(editor.text == live, "destructured reference modified the unsaved buffer")
	print("KOTLIN_DESTRUCTURED_LOOKUP write=", write, " read=", read, " loop=", loop, " lambda=", lambda,
		" hover=", hover, " hover_cleared=", cleared, " updated_unsaved=", updated)
	return write and read and loop and lambda and hover and cleared and updated

func _kotlin_function_value_lookup() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := EditorInterface.get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "function value lookup requires headless Kotlin CodeEdit")
	if editor != null:
		var original := editor.text
		var source := """package test.project
import audit.values.indexedCallback as chosenCallback
class CallableOperator { operator fun invoke(value: Int) = value + 1 }
fun evaluate(callback: (Int) -> Int): Int {
    val localCallback: (Int) -> Int = { it + 2 }
    val customCallback = CallableOperator()
    val localResult = localCallback(7)
    val parameterResult = callback(8)
    val indexedResult = chosenCallback(9)
    val operatorResult = customCallback(10)
    return localResult + parameterResult + indexedResult + operatorResult
}
"""
		var local := await _analysis_probe_lookup(editor, source, "localCallback", 6, 4)
		var parameter := await _analysis_probe_lookup(editor, source, "callback", 7, 3)
		var base := EditorInterface.get_base_control()
		editor.set_caret_line(0, false)
		editor.symbol_lookup.emit("chosenCallback", 8, editor.get_line(8).find("chosenCallback") + 1)
		var indexed := await _until_ms(func():
			var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
			if dialog == null or not dialog.visible or not dialog.title.ends_with("/FunctionValueModel.kt"):
				return false
			var preview := dialog.get_node_or_null("KotlinSourceCode") as CodeEdit
			return preview != null and not preview.editable and preview.get_caret_line() == 1 \
				and preview.get_line(1).begins_with("val indexedCallback: (Int) -> Int")
		, 18000)
		var popup := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
		if popup != null:
			popup.hide()
		var custom := await _analysis_probe_lookup(editor, source, "customCallback", 9, 5)
		var invalid := source.replace("callback(8)", 'callback("wrong")')
		editor.text = invalid
		var wrong := await _p5295_lookup_refused(editor, base, "callback", 7, editor.get_line(7).find("callback") + 1)
		var unchanged := editor.text == invalid and FileAccess.get_file_as_string(path) == disk
		_check(local and parameter and indexed and custom and wrong and unchanged, "function value lookup or fallback failed")
		print("KOTLIN_FUNCTION_VALUE_LOOKUP local=", local, " parameter=", parameter, " indexed_alias=", indexed,
			" custom_fir=", custom, " wrong_argument_refused=", wrong, " unchanged=", unchanged)
		_check(await _named_invoke_lookup_workflow(editor), "implicit invoke argument did not resolve the authored parameter")
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK, "could not close function value lookup tab")
	await _frames(3)
	print("KOTLIN_FUNCTION_VALUE_LOOKUP_RESULT failures=", failures)
	get_tree().quit(failures)

func _named_invoke_lookup_workflow(editor: CodeEdit) -> bool:
	var source := """package test.project
class Action {
    operator fun invoke(
        amount: Int,
    ): Int = amount
    operator fun invoke(
        amount: String,
    ): Int = amount.length
}
fun inspect(): Int {
    val action = Action()
    val number = action(amount = 7)
    val text = action(amount = "ok")
    return number + text
}
"""
	var number := await _analysis_probe_lookup(editor, source, "amount", 11, 3)
	var text := await _analysis_probe_lookup(editor, source, "amount", 12, 6)
	var binding := await _analysis_probe_lookup(editor, source, "action", 11, 10)
	var base := EditorInterface.get_base_control()
	var refused := true
	for argument: String in ["amount = true", "missing = 7"]:
		var invalid := source.replace("amount = 7", argument)
		var label := argument.get_slice(" ", 0)
		editor.text = invalid
		var rejected := await _p5295_lookup_refused(editor, base, label, 11, editor.get_line(11).find(label) + 1)
		refused = refused and rejected and editor.text == invalid
	print("KOTLIN_IMPLICIT_INVOKE_ARGUMENT_LOOKUP number=", number, " text=", text,
		" binding=", binding, " refused=", refused)
	return number and text and binding and refused


func _implicit_invoke_lookup_workflow(editor: CodeEdit) -> bool:
	var source := """package test.project
fun route(value: Int) = -value
class Operation {
    operator fun invoke(value: Int): Int = value * 2
}
fun inspect(step: (Int) -> Int): Int {
    val ordinary = Operation()
    val route by lazy { Operation() }
    val delegated = route(8)
    val called = ordinary(7)
    val explicit = ordinary.invoke(9)
    return step(explicit + delegated + called)
}
"""
	var delegated := await _analysis_probe_lookup(editor, source, "route", 8, 7)
	var ordinary := await _analysis_probe_lookup(editor, source, "ordinary", 9, 6)
	var explicit := await _analysis_probe_lookup(editor, source, "invoke", 10, 3)
	var function_parameter := await _analysis_probe_lookup(editor, source, "step", 11, 5)
	var live := source.replace("    val route by", "    // Unsaved editor comment.\n    val route by")
	var shifted := await _analysis_probe_lookup(editor, live, "route", 9, 8)
	var invalid := live.replace("route(8)", "route(\"wrong\")")
	editor.text = invalid
	var rejected := await _p5295_lookup_refused(editor, EditorInterface.get_base_control(), "route", 9,
		editor.get_line(9).find("route") + 1)
	_check(editor.text == invalid, "implicit invocation modified the unsaved buffer")
	print("KOTLIN_IMPLICIT_INVOKE_LOOKUP delegated=", delegated, " local=", ordinary, " explicit=", explicit,
		" parameter=", function_parameter, " shifted_unsaved=", shifted, " wrong_argument_refused=", rejected)
	return delegated and ordinary and explicit and function_parameter and shifted and rejected

func _default_kotlin_source_workflow() -> void:
	await _frames(15)
	var path := "res://scripts/debug_store.kt"
	var scripts := EditorInterface.get_script_editor()
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "default Kotlin CodeEdit unavailable")
	if editor != null:
		var original := editor.text
		var disk := FileAccess.get_file_as_string(path)
		var completion := """package test.project
fun String.sourceWorkflowExtension(): Int = length
fun sample() = "kotlin".sourceWorkflow
"""
		var completed := await _await_compiler_options(editor, completion, 2, "sourceWorkflow", ["sourceWorkflowExtension"], 24000)
		var trailing := """package test.project
fun sample(): String {
    fun sourceWorkflow(value: Int, render: (Int) -> String): String = render(value)
    return sourceWorkflow(7) { it.toString() }
}
"""
		var jumped := await _analysis_probe_lookup(editor, trailing, "sourceWorkflow", 3, 2)
		var only_lambda := """package test.project
fun sample(): String {
    fun sourceWorkflow(render: (Int) -> String): String = render(7)
    return sourceWorkflow { it.toString() }
}
"""
		var jumped_without_parentheses := await _analysis_probe_lookup(editor, only_lambda, "sourceWorkflow", 3, 2)
		var generic_trailing := trailing.replace("fun sourceWorkflow(value: Int, render: (Int)", "fun <T> sourceWorkflow(value: T, render: (T)")
		var generic_jumped := await _analysis_probe_lookup(editor, generic_trailing, "sourceWorkflow", 3, 2)
		editor.text = only_lambda
		editor.cancel_code_completion()
		editor.set_caret_line(0, false)
		editor.symbol_hovered.emit("sourceWorkflow", 3, editor.get_line(3).find("sourceWorkflow") + 1)
		var hover := await _until_ms(func():
			var panel := editor.get_node_or_null("KotlinSymbolTooltip")
			if panel == null or panel.get_child_count() != 1:
				return false
			var label := panel.get_child(0) as Label
			return (label != null and label.text.begins_with("fun sourceWorkflow(render: (Int) -> String)")
				and label.text.ends_with("res://scripts/debug_store.kt:3") and editor.get_caret_line() == 0)
		, 18000)
		var wrong_body := only_lambda.replace("it.toString()", "it + 1")
		editor.text = wrong_body
		var hover_cleared := await _until_ms(func(): return not editor.has_node("KotlinSymbolTooltip"), 2000)
		var rejected := await _p5295_lookup_refused(editor, EditorInterface.get_base_control(),
			"sourceWorkflow", 3, wrong_body.split("\n")[3].find("sourceWorkflow") + 1)
		_check(await _callable_reference_workflow(editor, path), "Kotlin callable reference navigation or hover failed")
		_check(await _reference_completion_workflow(editor), "Kotlin callable reference completion failed")
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK, "could not close the default Kotlin probe tab")
		var unchanged := FileAccess.get_file_as_string(path) == disk
		_check(completed and jumped and jumped_without_parentheses and generic_jumped and hover and hover_cleared and rejected and unchanged,
			"default Kotlin completion, semantic hover or expected-type navigation failed")
		print("KOTLIN_SOURCE_WORKFLOW completion=", completed, " trailing=", jumped,
			" bare_lambda=", jumped_without_parentheses, " generic_lambda=", generic_jumped, " hover=", hover, " hover_cleared=", hover_cleared,
			" wrong_body_refused=", rejected, " disk_unchanged=", unchanged)
	print("KOTLIN_SOURCE_WORKFLOW_RESULT failures=", failures)
	get_tree().quit(failures)

func _callable_reference_workflow(editor: CodeEdit, path: String) -> bool:
	var source := """package test.project

fun sourceReference(value: Int) = value + 1
fun sourceReference(value: String) = value.length

class ReferenceTarget {
    val sourceValue: String = "source"
    fun sourceAction(number: Int) = number + 2
}
fun String.sourceExtension() = length

val chosen: (String) -> Int = ::sourceReference
val bound = ReferenceTarget()::sourceAction
val unbound = ReferenceTarget::sourceValue
val extension = String::sourceExtension
"""
	var selected := await _analysis_probe_lookup(editor, source, "sourceReference", 11, 3)
	var bound := await _analysis_probe_lookup(editor, source, "sourceAction", 12, 7)
	var unbound := await _analysis_probe_lookup(editor, source, "sourceValue", 13, 6)
	var extension := await _analysis_probe_lookup(editor, source, "sourceExtension", 14, 9)
	editor.text = source
	editor.cancel_code_completion()
	editor.set_caret_line(0, false)
	editor.symbol_hovered.emit("sourceValue", 13, editor.get_line(13).find("sourceValue") + 1)
	var hover := await _until_ms(func():
		var panel := editor.get_node_or_null("KotlinSymbolTooltip")
		if panel == null or panel.get_child_count() != 1:
			return false
		var label := panel.get_child(0) as Label
		return (label != null and label.text.begins_with("val sourceValue: String")
			and label.text.ends_with(path + ":7") and editor.get_caret_line() == 0)
	, 18000)
	var ambiguous := source.replace("chosen: (String) -> Int =", "chosen =")
	editor.text = ambiguous
	var hover_cleared := await _until_ms(func(): return not editor.has_node("KotlinSymbolTooltip"), 2000)
	var refused := await _p5295_lookup_refused(editor, EditorInterface.get_base_control(),
		"sourceReference", 11, editor.get_line(11).find("sourceReference") + 1)
	print("KOTLIN_CALLABLE_REFERENCE selected=", selected, " bound=", bound, " unbound=", unbound,
		" extension=", extension, " hover=", hover, " hover_cleared=", hover_cleared, " ambiguity_refused=", refused)
	return selected and bound and unbound and extension and hover and hover_cleared and refused

func _reference_completion_workflow(editor: CodeEdit) -> bool:
	var source := """package test.project
fun referenceChooseInt(value: Int) = value + 1
fun referenceChooseText(value: String) = value.length
class ReferenceTarget {
    fun sourceMethod(value: String) = value.length
    fun sourceMethodInt(value: Int) = value + 1
    val sourcePropertyText: String = "source"
    val sourcePropertyNumber: Int = 7
}
fun String.sourceExtensionOne() = length
fun Long.sourceExtensionTwo() = toInt()
val pick: (String) -> Int = ::referenceChooseText
val bound: (String) -> Int = ReferenceTarget()::sourceMethod
val unbound: (String) -> Int = String::sourceExtensionOne
val property: kotlin.reflect.KProperty0<String> = ReferenceTarget()::sourcePropertyText
"""
	var chosen := await _await_compiler_options(editor, source.replace("::referenceChooseText", "::referenceChoose"),
		source.left(source.find("val pick:")).count("\n"), "referenceChoose", ["referenceChooseText"])
	var bound := await _await_compiler_options(editor, source.replace("::sourceMethod", "::sourceMetho"),
		source.left(source.find("val bound:")).count("\n"), "sourceMetho", ["sourceMethod"])
	var unbound := await _await_compiler_options(editor, source.replace("::sourceExtensionOne", "::sourceExtension"),
		source.left(source.find("val unbound:")).count("\n"), "sourceExtension", ["sourceExtensionOne"])
	var property := await _await_compiler_options(editor, source.replace("::sourcePropertyText", "::sourceProperty"),
		source.left(source.find("val property:")).count("\n"), "sourceProperty", ["sourcePropertyText"])
	print("KOTLIN_REFERENCE_COMPLETION expected_type=", chosen, " bound_receiver=", bound, " unbound_receiver=", unbound,
		" property_type=", property)
	return chosen and bound and unbound and property

func _constructor_reference_probe() -> void:
	await _frames(15)
	var path := "res://scripts/debug_store.kt"
	var scripts := EditorInterface.get_script_editor()
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "constructor reference CodeEdit unavailable")
	if editor != null:
		var original := editor.text
		var disk := FileAccess.get_file_as_string(path)
		_check(await _constructor_reference_workflow(editor, path), "Kotlin constructor reference workflow failed")
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK, "could not close the Kotlin constructor reference probe tab")
		_check(FileAccess.get_file_as_string(path) == disk, "constructor reference modified the source file")
	print("KOTLIN_CONSTRUCTOR_REFERENCE_RESULT failures=", failures)
	get_tree().quit(failures)

func _constructor_reference_workflow(editor: CodeEdit, path: String) -> bool:
	var source := """package test.project
class ConstructorRefText(val text: String)
class ConstructorRefTextNumber(val number: Int)

class ConstructorRefOverload(val number: Int) {
    constructor(text: String) : this(text.length)
}
class ConstructorRefOverloadNumber(val number: Int)
val selected: (String) -> Any = ::ConstructorRefOverload
val primary: (String) -> Any = ::ConstructorRefText
val completion: (String) -> Any = ::ConstructorRefText
"""
	var secondary := await _analysis_probe_lookup(editor, source, "ConstructorRefOverload", 8, 5)
	var primary := await _analysis_probe_lookup(editor, source, "ConstructorRefText", 9, 1)
	# Each prefix covers a compatible constructor and a wrong-type constructor. Keep them within a
	# single two-worker compiler wave and wait through the existing 20-second editor request cap.
	var primary_source := source.replace("val completion: (String) -> Any = ::ConstructorRefText",
		"val completion: (String) -> Any = ::ConstructorRefTex")
	var primary_started := Time.get_ticks_msec()
	var primary_options := await _await_compiler_options(editor, primary_source, 10, "ConstructorRefTex",
		["ConstructorRefText"], 20500)
	var primary_elapsed := Time.get_ticks_msec() - primary_started
	var secondary_source := source.replace("val completion: (String) -> Any = ::ConstructorRefText",
		"val completion: (String) -> Any = ::ConstructorRefOverl")
	var secondary_started := Time.get_ticks_msec()
	var secondary_options := await _await_compiler_options(editor, secondary_source, 10, "ConstructorRefOverl",
		["ConstructorRefOverload"], 20500)
	var completion_elapsed := Time.get_ticks_msec() - secondary_started
	var completed := primary_options and secondary_options
	print("KOTLIN_CONSTRUCTOR_REFERENCE_COMPLETION primary=", primary_options, " secondary=", secondary_options,
		" primary_elapsed_ms=", primary_elapsed, " secondary_elapsed_ms=", completion_elapsed)
	editor.text = source
	editor.cancel_code_completion()
	editor.set_caret_line(0, false)
	# Observe the full native 20-second request budget plus editor delivery time.
	var hover_started := Time.get_ticks_msec()
	editor.symbol_hovered.emit("ConstructorRefOverload", 8, editor.get_line(8).rfind("ConstructorRefOverload") + 1)
	var hover := await _until_ms(func():
		var panel := editor.get_node_or_null("KotlinSymbolTooltip")
		if panel == null or panel.get_child_count() != 1:
			return false
		var label := panel.get_child(0) as Label
		return (label != null and label.text.begins_with("constructor(text: String)")
			and label.text.ends_with(path + ":6") and editor.get_caret_line() == 0)
	, 20500)
	print("KOTLIN_CONSTRUCTOR_REFERENCE_HOVER elapsed_ms=", Time.get_ticks_msec() - hover_started)
	var ambiguous := source.replace("val selected: (String) -> Any", "val selected")
	editor.text = ambiguous
	var cleared := await _until_ms(func(): return not editor.has_node("KotlinSymbolTooltip"), 2000)
	var refused := await _p5295_lookup_refused(editor, EditorInterface.get_base_control(),
		"ConstructorRefOverload", 8, editor.get_line(8).rfind("ConstructorRefOverload") + 1)
	print("KOTLIN_CONSTRUCTOR_REFERENCE primary=", primary, " overloaded_secondary=", secondary,
		" typed_completion=", completed, " hover=", hover, " hover_cleared=", cleared,
		" ambiguous_refused=", refused)
	return primary and secondary and completed and hover and cleared and refused

func _kotlin_compiler_completion() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var script_editor := get_editor_interface().get_script_editor()
	var index_path := "res://scripts/chain_child.kt"
	var index_original := FileAccess.get_file_as_string(index_path)
	var index_source := index_original + """

/** The index points to the declaration name, not this comment. */
fun ChainBase.p5ClosedExtension() = "indexed"
fun <T : ChainBase> T.p5ClosedGeneric() = "generic receiver"
fun <T : Number> T.p5ClosedWrongBound() = "wrong bound"
val ChainBase.p5ClosedProperty: String get() = "indexed"
private fun ChainBase.p5ClosedHidden() = "hidden"
fun KotlinItem.p5ClosedWrong() = "wrong receiver"
"""
	var index_file := FileAccess.open(index_path, FileAccess.WRITE)
	_check(index_file != null, "closed project-index fixture was not writable")
	if index_file != null:
		index_file.store_string(index_source)
		index_file.close()
	var path := "res://scripts/debug_store.kt"
	get_editor_interface().edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := script_editor.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "compiler completion CodeEdit unavailable")
	if editor != null:
		var original := editor.text
		var source := """package test.project
import godot.scripting.GodotScript

class DebugStore : GodotScript() {
    fun inspect() {
        val chosen = ChainChild().through { listOf(it).map { item -> item }.single() }
        chosen.base_
    }
}

private fun <T, R> T.through(block: (T) -> R): R = block(this)
"""
		var row := 6
		var prefix := "base_"
		var column := source.split("\n")[row].find(prefix)
		var expected := ["base_only", "base_tagged"]
		var got := await _await_compiler_options(editor, source, row, prefix, expected)
		_check(got, "K2 did not infer the result of the unsaved generic extension and lambda")
		# A click may need a new verified lookup after an ordinary completion.
		# Wait until it reaches the requested declaration before replacing the buffer or switching tabs.
		var inherited_lookup := false
		if got:
			editor.text = source.replace("chosen.base_", "chosen.base_only(1L)")
			editor.symbol_lookup.emit("base_only", row, column + 1)
			inherited_lookup = await _until_ms(func():
				return _compiler_symbol_at(script_editor, "res://scripts/chain_base.kt", "fun base_only(")
			, COMPILER_CONTEXT_OBSERVE_MS)
			_check(inherited_lookup, "K2-inferred receiver did not navigate to its inherited declaration")
			if inherited_lookup:
				var target_code := script_editor.get_current_editor().get_base_editor() as CodeEdit
				target_code.tag_saved_version()
		var overlay_path := "res://scripts/chain_middle.kt"
		get_editor_interface().edit_script(load(overlay_path), 1, 0, false)
		await _frames(3)
		var overlay_tab := script_editor.get_current_editor()
		var overlay := overlay_tab.get_base_editor() as CodeEdit if overlay_tab != null else null
		_check(overlay != null, "compiler overlay tab unavailable")
		if overlay != null:
			var overlay_original := overlay.text
			var overlay_disk := FileAccess.get_file_as_string(overlay_path)
			overlay.tag_saved_version()
			overlay.text += "\nfun ChainChild.liveOverlay() = ChainBase()\n"
			await _frames(3)
			_check(script_editor.get_unsaved_files().has(overlay_path), "editor did not mark the second Kotlin tab dirty")
			get_editor_interface().edit_script(load(path), 1, 0, false)
			await _frames(3)
			var overlay_source := source.replace("ChainChild().through { listOf(it).map { item -> item }.single() }", "ChainChild().liveOverlay()")
			var overlay_ok := await _await_compiler_options(editor, overlay_source, row, "base_", expected)
			_check(overlay_ok, "K2 did not resolve an extension in the unsaved second tab")
			overlay.text = overlay_original + "\nfun ChainChild.liveOverlay() = KotlinItem()\n"
			await _frames(3)
			var revised_ok := await _await_compiler_options(editor, overlay_source.replace("chosen.base_", "chosen.tit"), row, "tit", ["title"])
			_check(revised_ok, "K2 retained the previous type after another tab changed")
			_check(FileAccess.get_file_as_string(overlay_path) == overlay_disk, "compiler overlay wrote to the project source")
			print("KOTLIN_COMPILER_OVERLAYS inferred=", overlay_ok, " revised=", revised_ok, " disk_unchanged=", FileAccess.get_file_as_string(overlay_path) == overlay_disk)
			var library_source := overlay_source.replace("ChainChild().liveOverlay()", "listOf(1, 2)").replace("chosen.base_", "chosen.lastIndexO")
			var library_ok := await _await_compiler_options(editor, library_source, row, "lastIndexO", ["lastIndexOf"])
			_check(library_ok, "FIR did not list the public Kotlin List member")
			overlay.text = overlay_original + """
class CompilerOverlayValue {
    private fun compilerOnlyHidden() = 0
    fun compilerOnlyVisible() = 1
}
fun ChainChild.liveOverlay() = CompilerOverlayValue()
"""
			var member_source := overlay_source.replace("chosen.base_", "chosen.compilerOnly")
			var member_ok := await _await_compiler_options(editor, member_source, row, "compilerOnly", ["compilerOnlyVisible"])
			_check(member_ok, "FIR exposed the wrong public member set for an unsaved Kotlin class")
			var location_ok := false
			if member_ok:
				editor.text = member_source.replace("chosen.compilerOnly", "chosen.compilerOnlyVisible()")
				editor.symbol_lookup.emit("compilerOnlyVisible", row, member_source.split("\n")[row].find("compilerOnly") + 1)
				location_ok = await _until_ms(func():
					return _compiler_symbol_at(script_editor, overlay_path, "fun compilerOnlyVisible(")
				, COMPILER_CONTEXT_OBSERVE_MS)
				_check(location_ok, "FIR member lookup did not reach the unsaved second-tab declaration")
			print("KOTLIN_COMPILER_MEMBERS stdlib=", library_ok, " public_only=", member_ok, " dirty_lookup=", location_ok)
			get_editor_interface().edit_script(load(path), 1, 0, false)
			await _frames(3)
			overlay.text = overlay_original.replace("fun middle_only(", "fun middle_fresh(")
			var renamed_source := overlay_source.replace("ChainChild().liveOverlay()", "ChainMiddle()").replace("chosen.base_", "chosen.middle_")
			var renamed_ok := await _await_compiler_options(editor, renamed_source, row, "middle_", ["middle_fresh"])
			_check(renamed_ok, "compiled table reintroduced a member removed from the current Kotlin class")
			print("KOTLIN_COMPILER_SOURCE_CLASS stale_member_excluded=", renamed_ok)
			overlay.text = overlay_original
			overlay.tag_saved_version()
			_check(script_editor.close_file(overlay_path) == OK, "failed to close compiler overlay tab")
		get_editor_interface().edit_script(load(path), 1, 0, false)
		await _frames(3)
		var index_probe := source.replace("chosen.base_", "chosen.p5Closed")
		var indexed := await _await_compiler_options(editor, index_probe, row, "p5Closed", ["p5ClosedExtension", "p5ClosedGeneric", "p5ClosedProperty"])
		_check(indexed, "closed extension completion missed its receiver type or scope")
		var alias_probe := index_probe.replace("import godot.scripting.GodotScript", "import godot.scripting.GodotScript\nimport test.project.p5ClosedExtension as p5AliasExtension").replace("chosen.p5Closed", "chosen.p5Alias")
		var alias_row := row + 1
		var aliased := await _await_compiler_options(editor, alias_probe, alias_row, "p5Alias", ["p5AliasExtension"])
		_check(aliased, "FIR extension completion missed the import alias")
		var indexed_location := false
		if aliased:
			editor.text = alias_probe.replace("chosen.p5Alias", "chosen.p5AliasExtension()")
			editor.symbol_lookup.emit("p5AliasExtension", alias_row, alias_probe.split("\n")[alias_row].find("p5Alias") + 1)
			indexed_location = await _until_ms(func():
				return _compiler_symbol_at(script_editor, index_path, "fun ChainBase.p5ClosedExtension(")
			, COMPILER_CONTEXT_OBSERVE_MS)
			_check(indexed_location, "lookup did not open the closed extension declaration")
			if indexed_location:
				var indexed_code := script_editor.get_current_editor().get_base_editor() as CodeEdit
				indexed_code.tag_saved_version()
				_check(script_editor.close_file(index_path) == OK, "could not close indexed declaration tab")
		get_editor_interface().edit_script(load(path), 1, 0, false)
		await _frames(3)
		_check(FileAccess.get_file_as_string(index_path) == index_source, "K2 project indexing rewrote the source")
		print("KOTLIN_COMPILER_PROJECT_INDEX extensions=", indexed, " alias=", aliased, " closed_lookup=", indexed_location)
		var lexical_source := """package test.project
import godot.scripting.GodotScript

class DebugStore : GodotScript() {
    private fun List<String>.p5230ScopeMember() = size
    private val List<String>.p5230ScopeProperty: Int get() = size
    fun inspect() {
        fun List<String>.p5230ScopeOuter() = size
        fun List<String>.p5230ScopeShadow() = 1
        if (true) {
            fun List<String>.p5230ScopeShadow() = 2
            fun List<Int>.p5230ScopeWrong() = size
            val chosen = listOf("one")
            chosen.p5230Scope
            fun List<String>.p5230ScopeLater() = 0
        } else {
            fun List<String>.p5230ScopeSibling() = 0
        }
    }
}
"""
		var lexical_row := 13
		var lexical_names := ["p5230ScopeMember", "p5230ScopeOuter", "p5230ScopeProperty", "p5230ScopeShadow"]
		var lexical := await _await_compiler_options(editor, lexical_source, lexical_row, "p5230Scope", lexical_names)
		_check(lexical, "K2 did not select visible block and dispatch-receiver extensions")
		var local_lookup := false
		if lexical:
			editor.text = lexical_source.replace("chosen.p5230Scope", "chosen.p5230ScopeShadow()")
			editor.symbol_lookup.emit("p5230ScopeShadow", lexical_row, lexical_source.split("\n")[lexical_row].find("p5230Scope") + 1)
			local_lookup = await _until_ms(func():
				return _compiler_symbol_at(script_editor, path, "p5230ScopeShadow() = 2")
			, COMPILER_CONTEXT_OBSERVE_MS)
			_check(local_lookup, "local extension lookup did not select the innermost declaration")
		var supplemental_source := source.replace(
			"ChainChild().through { listOf(it).map { item -> item }.single() }", 'mutableListOf("one")').replace(
			"chosen.base_", "chosen.p5230Indexed")
		var supplemental := await _await_compiler_options(editor, supplemental_source, row, "p5230Indexed",
			["p5230IndexedGeneric", "p5230IndexedProperty"])
		_check(supplemental, "K2 did not index the supplemental root with parameterized receiver bounds and exclusions")
		var binary_source := supplemental_source.replace("chosen.p5230Indexed", "chosen.chunk")
		var binary := await _await_compiler_options(editor, binary_source, row, "chunk", ["chunked"])
		_check(binary, "K2 did not include a default-imported binary Kotlin extension")
		var binary_alias := binary_source.replace("import godot.scripting.GodotScript",
			"import godot.scripting.GodotScript\nimport kotlin.collections.indexOfFirst as p5230BinaryFind").replace(
			"chosen.chunk", "chosen.p5230Binary")
		var binary_import := await _await_compiler_options(editor, binary_alias, row + 1, "p5230Binary", ["p5230BinaryFind"])
		_check(binary_import, "K2 did not include an alias imported from the Kotlin library")
		print("KOTLIN_COMPILER_EXTENDED_INDEX supplemental=", supplemental, " lexical=", lexical,
			" local_lookup=", local_lookup, " binary=", binary, " binary_alias=", binary_import)

		var library_lookup := await _p5231_compiler_lookup(editor, script_editor, path)
		_check(library_lookup, "Gradle source roots, same-package index, overload, or source library lookup failed")
		var binary_lookup := await _p5232_binary_lookup(editor)
		_check(binary_lookup, "binary Kotlin library lookup did not open the exact stdlib overloads")
		var attached_lookup := await _p5233_attached_library_lookup(editor)
		_check(attached_lookup, "third-party Kotlin library lookup did not open the exact attached overloads")
		var attached_properties := await _p5247_attached_library_properties(editor)
		_check(attached_properties, "binary Kotlin property lookup did not open the getter declarations")

		var attached_writes := await _p5249_attached_library_writes(editor)
		_check(attached_writes, "binary Kotlin property write lookup did not open the setter-backed declarations")
		var compound_writes := await _p5256_attached_compound_writes(editor)
		_check(compound_writes, "binary Kotlin compound lookup did not distinguish write-back and in-place reads")
		var update_writes := await _p5257_attached_update_writes(editor)
		_check(update_writes, "binary Kotlin prefix/postfix lookup did not open the exact setter")



		var attached_constructors := await _p5248_attached_library_constructors(editor)
		_check(attached_constructors, "binary Kotlin constructor lookup did not open the selected overloads")

		var discovered_lookup := await _p5234_gradle_lookup(editor)
		_check(discovered_lookup, "Gradle-discovered Kotlin dependency sources were not opened")
		var external_root := await _p5244_external_source_root(editor)
		_check(external_root, "K2 external project source grant or declaration coordinates failed")

		var large_graph := await _p5234_large_dependency_graph(editor, script_editor, path)
		_check(large_graph, "K2 did not resolve the expanded same-package dependency graph")

		editor.text = original
		editor.tag_saved_version()
		_check(script_editor.close_file(path) == OK, "failed to close compiler completion probe")
		if inherited_lookup:
			_check(script_editor.close_file("res://scripts/chain_base.kt") == OK, "failed to close compiler lookup target")
		await _frames(3)
	index_file = FileAccess.open(index_path, FileAccess.WRITE)
	if index_file != null:
		index_file.store_string(index_original)
		index_file.close()
	print("KOTLIN_COMPILER_COMPLETION_RESULT failures=", failures)
	get_tree().quit(failures)

func _kotlin_compiler_context() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := get_editor_interface().get_script_editor()
	var path := "res://scripts/debug_store.kt"
	get_editor_interface().edit_script(load(path), 1, 0, false)
	await _frames(10)
	var current := scripts.get_current_editor()
	var editor := current.get_base_editor() as CodeEdit if current != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "context probe requires the headless Kotlin CodeEdit")
	if editor != null:
		var original := editor.text
		var dispatch_scope := await _p5235_implicit_dispatch(editor)
		_check(dispatch_scope, "K2 did not preserve implicit dispatch scope and overload selection")
		var initializer_scope := await _p5236_initializer_dispatch(editor)
		_check(initializer_scope, "K2 did not preserve property and init receiver scopes")
		var local_initializer_scope := await _p5237_local_initializer_dispatch(editor)
		_check(local_initializer_scope, "K2 did not preserve local class and anonymous object init receivers")
		var context_extensions := await _p5239_context_extensions(editor)
		_check(context_extensions, "K2 did not preserve contextual extension applicability or overload lookup")
		var accessor_initializer_scope := await _p5238_accessor_initializer_dispatch(editor)
		_check(accessor_initializer_scope, "K2 did not preserve accessor and constructor body init receivers")
		var header_initializer_scope := await _p5239_header_initializer_dispatch(editor)
		_check(header_initializer_scope, "K2 did not preserve constructor delegation and default-argument init receivers")
		var generic_context := await _p5240_generic_context_extensions(editor)
		_check(generic_context, "K2 did not preserve receiver-fixed generic context applicability or overload lookup")
		var inferred_context := await _p5241_inferred_context_extensions(editor)
		_check(inferred_context, "K2 did not preserve context-fixed generic extension applicability or navigation")
		var argument_context := await _p5250_argument_context_extensions(editor)
		_check(argument_context, "K2 did not apply invariant ordinary arguments to contextual extensions")
		var named_context := await _p5251_named_context_extensions(editor)
		_check(named_context, "K2 did not apply reordered named and omitted default contextual arguments")
		var vararg_context := await _p5252_vararg_context_extensions(editor)
		_check(vararg_context, "K2 did not apply ordinary vararg elements to contextual arguments")
		var packed_vararg := await _p5254_packed_vararg_context_extensions(editor)
		_check(packed_vararg, "K2 did not preserve array shapes in contextual varargs")
		var non_tail_vararg := await _p5258_non_tail_vararg_context_extensions(editor)
		_check(non_tail_vararg, "K2 did not map named parameters after a contextual vararg")
		var trailing_lambda := await _p5259_trailing_lambda_context_extensions(editor)
		_check(trailing_lambda, "K2 did not validate a resolved trailing lambda after contextual varargs")
		var prefix_budget := await _p5260_prefix_budget(editor)
		_check(prefix_budget, "prefix candidates exhausted the active receiver's dependency budget")
		var late_buffer_reference := await _p5261_late_buffer_reference(editor)
		_check(late_buffer_reference, "a reference after the disk header budget lost its receiver or declaration")
		var projected_arguments := await _p5262_projected_context_arguments(editor)
		_check(projected_arguments, "K2 did not validate projected arguments after exact contextual bindings")
		var nested_projection := await _p5263_nested_projection_arguments(editor)
		_check(nested_projection, "K2 did not fix an invariant type inside a projected argument")
		var mirror_budget := await _p5268_mirror_dependency_budget(editor)
		_check(mirror_budget, "byte-identical closed mirrors hid the selected overload's dependency")
		var caret_budget := await _p5295_caret_index_budget(editor)
		_check(caret_budget, "an over-budget jump lost the declaration under the caret or accepted a refused name")
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK, "failed to close compiler context probe")
		await _frames(3)
	print("KOTLIN_COMPILER_CONTEXT_RESULT failures=", failures)
	get_tree().quit(failures)

func _p5231_compiler_lookup(editor: CodeEdit, scripts: ScriptEditor, path: String) -> bool:
	var source := """package test.project
import godot.scripting.GodotScript
import p5231.library.p5231LibraryLabel

class DebugStore : GodotScript() {
    fun inspect() {
        val chosen = listOf("one")
        chosen.p5231LibraryLabel().uppercas
    }
}

fun List<String>.p5231Choose(value: Int) = 1
fun List<String>.p5231Choose(value: String) = 2
"""
	var row := 7
	var large_index := await _await_compiler_options(editor, source, row, "uppercas", ["uppercase"])
	var chosen := source.replace('p5231LibraryLabel().uppercas', 'p5231Choose("two")')
	editor.text = chosen
	editor.set_caret_line(0)
	var column := chosen.split("\n")[row].find("p5231Choose") + 1
	editor.symbol_lookup.emit("p5231Choose", row, column)
	var overload := await _until_ms(func():
		return scripts.get_current_script().resource_path == path \
			and editor.get_line(editor.get_caret_line()).contains("p5231Choose(value: String)")
	, 18000)
	var library := source.replace("p5231LibraryLabel().uppercas", "p5231LibraryLabel()")
	editor.text = library
	editor.symbol_lookup.emit("p5231LibraryLabel", row, library.split("\n")[row].find("p5231LibraryLabel") + 1)
	var base := get_editor_interface().get_base_control()
	var library_preview := await _until_ms(func():
		var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
		if dialog == null or not dialog.visible:
			return false
		var code := dialog.get_node_or_null("KotlinSourceCode") as CodeEdit
		return code != null and not code.editable and dialog.title.ends_with("/zz-library/Library.kt") \
			and code.get_line(code.get_caret_line()).contains("fun List<String>.p5231LibraryLabel(")
	, 18000)
	var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
	if dialog != null:
		dialog.hide()
	print("KOTLIN_COMPILER_LARGE_PROJECT index=", large_index, " overload=", overload,
		" source_library=", library_preview, " same_package_unrelated_files=320 gradle_manifest=true")
	return large_index and overload and library_preview

func _p5232_binary_lookup(editor: CodeEdit) -> bool:
	var source := """package test.project
import godot.scripting.GodotScript

class DebugStore : GodotScript() {
    fun inspect() {
        val transformed = listOf("one").chunked(2) { it.first() }
        val plain = listOf("two").chunked(2)
    }
}
"""
	var base := get_editor_interface().get_base_control()
	var results := []
	editor.text = source
	for row in [5, 6]:
		var column := source.split("\n")[row].find("chunked") + 1
		editor.symbol_lookup.emit("chunked", row, column)
		var opened := await _until_ms(func():
			var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
			if dialog == null or not dialog.visible or dialog.title != "stdlib/commonMain/generated/_Collections.kt":
				return false
			var code := dialog.get_node_or_null("KotlinSourceCode") as CodeEdit
			if code == null or code.editable:
				return false
			var declaration := code.get_line(code.get_caret_line())
			return declaration.contains("Iterable<T>.chunked(size: Int") \
				and declaration.contains("transform:") == (row == 5)
		, 19500)
		results.append(opened)
		var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
		if dialog != null:
			dialog.hide()
	print("KOTLIN_COMPILER_BINARY_SOURCE transform_overload=", results[0], " plain_overload=", results[1])
	return results == [true, true]

func _p5290_binary_hyphen_lookup() -> void:
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var path := "res://scripts/debug_store.kt"
	get_editor_interface().edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := get_editor_interface().get_script_editor().get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "hyphenated library CodeEdit unavailable")
	if editor == null:
		get_tree().quit(failures)
		return
	var original := editor.text
	var source := """package test.project
import p5290.external.`format-label` as FormatAlias
import p5290.external.`item-count` as CountAlias
import p5290.external.`P5290-Model` as ModelAlias
fun inspect() {
	val numeric = "one".FormatAlias(7)
	val textual = "two".FormatAlias("value")
	val count = "three".CountAlias
	val model = ModelAlias("value")
}
"""
	var base := get_editor_interface().get_base_control()
	var results := []
	editor.text = source
	for witness in [
		[5, "FormatAlias", "fun String.`format-label`(value: Int)"],
		[6, "FormatAlias", "fun String."],
		[7, "CountAlias", "val String.`item-count`: Int"],
		[8, "ModelAlias", "data class `P5290-Model`(val label: String)"],
	]:
		var row: int = witness[0]
		var symbol: String = witness[1]
		var expected: String = witness[2]
		editor.symbol_lookup.emit(symbol, row, editor.get_line(row).find(symbol) + 1)
		results.append(await _until_ms(func():
			var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
			if dialog == null or not dialog.visible or dialog.title != "library/external/attached/p5290/External.kt":
				return false
			var code := dialog.get_node_or_null("KotlinSourceCode") as CodeEdit
			if code == null or code.editable or not code.get_line(code.get_caret_line()).begins_with(expected):
				return false
			var line := code.get_caret_line()
			return row != 6 or (code.get_line(line + 1).strip_edges() == "`format-label`("
				and code.get_line(line + 2).strip_edges() == "value: String,")
		, 19500))
		var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
		if dialog != null:
			dialog.hide()
	_check(results == [true, true, true, true], "hyphenated library lookup missed the exact declaration")
	print("KOTLIN_COMPILER_HYPHENATED_SOURCE int_overload=", results[0], " string_overload=", results[1],
		" property=", results[2], " constructor=", results[3])
	editor.text = original
	editor.tag_saved_version()
	get_tree().quit(failures)

func _async_navigation_gate() -> void:
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := get_editor_interface().get_script_editor()
	var path := "res://scripts/debug_store.kt"
	var case := OS.get_environment("GODOT_KOTLIN_ASYNC_CASE")
	if case == "replace-lookup":
		await _async_navigation_replacement(scripts, path)
		return
	if case in ["member-property-lookup", "member-property-this-lookup", "member-property-chain-lookup", "member-property-super-lookup", "member-property-object-lookup", "member-property-mutation-lookup", "extension-property-lookup", "member-call-receiver-lookup", "invalid-call-input-lookup"]:
		await _async_navigation_authored_targets(scripts, path, case)
		return
	if case in ["property-read-lookup", "same-package-overload-lookup"]:
		await _async_navigation_indexed_source(scripts, path, case == "same-package-overload-lookup")
		return
	if case in ["template-lookup", "template-short-lookup", "template-escaped-lookup"]:
		await _async_navigation_templates(scripts, path, case)
		return
	if case in ["destination-match", "destination-stale", "destination-overlay"]:
		await _async_navigation_destination(scripts, path, case)
		return
	if case in ["destination-cache-match", "destination-cache-stale"]:
		await _async_navigation_closed_cache(scripts, path, case == "destination-cache-stale")
		return
	var target := "res://nav_async/Target.kt"
	get_editor_interface().edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "asynchronous navigation CodeEdit unavailable")
	if editor != null:
		var original := editor.text
		var disk := FileAccess.get_file_as_string(path)
		var target_original := FileAccess.get_file_as_string(target)
		var source := "package test.project\nimport async.boundary.asyncTarget\nfun inspect() = asyncTarget()\n"
		var overload_case := case.begins_with("overload-")
		var after_receipt := case.ends_with("-after-receipt")
		var added_overload := OS.get_environment("GODOT_KOTLIN_ASYNC_ADDED_OVERLOAD")
		var dependency_case := case.begins_with("dependency-")
		var dependency := OS.get_environment("GODOT_KOTLIN_ASYNC_WORKSPACE_DEPENDENCY") if case.begins_with("dependency-workspace-") else "res://nav_async/Dependency.kt"
		var dependency_original := ""
		var target_declaration := "fun asyncTarget(): Int = 17"
		var source_row := 2
		if dependency_case:
			source = "package test.project\nimport async.boundary.asyncTarget\nimport async.boundary.asyncDependency\nfun inspect() = asyncTarget(asyncDependency())\n"
			dependency_original = FileAccess.get_file_as_string(dependency)
			target_declaration = "fun asyncTarget(value: Int): Int = 17"
			source_row = 3
		if overload_case:
			source = "package test.project\nimport async.boundary.asyncTarget\nfun inspect() = asyncTarget(7)\n"
			target_declaration = "fun asyncTarget(value: Any): Int = 17"
		var gate := OS.get_environment("GODOT_KOTLIN_ASYNC_GATE")
		var base := get_editor_interface().get_base_control()
		editor.text = source
		if case == "repath-tab":
			editor.tag_saved_version()
		editor.set_caret_line(0, false)
		editor.symbol_lookup.emit("asyncTarget", source_row, editor.get_line(source_row).find("asyncTarget") + 1)
		var ready := await _until_ms(func(): return FileAccess.file_exists(gate + ".ready"), 18000)
		_check(ready, "real compiler did not reach the answer gate")
		if case == "shutdown":
			# Keep the tab active, restoring the saved buffer so shutdown does not open a save dialog.
			_check(scripts.get_current_editor().get_base_editor() == editor and editor.text == source,
				"the pending request no longer belongs to the active unsaved tab")
			editor.text = original
			editor.tag_saved_version()
			var editor_node: Node = base
			while editor_node != null and not editor_node.is_class("EditorNode"):
				editor_node = editor_node.get_parent()
			_check(editor_node != null, "could not find the editor's close entry point")
			print("KOTLIN_ASYNC_NAVIGATION_SHUTDOWN pending=", ready)
			print("KOTLIN_ASYNC_NAVIGATION_RESULT failures=", failures)
			if editor_node != null and failures == 0:
				editor_node.notification.call_deferred(NOTIFICATION_WM_CLOSE_REQUEST)
			else:
				get_tree().quit(failures)
			return
		var expected_text := source
		var expected_path := path
		var switched_buffer: CodeEdit
		var switched_text := ""
		var closed := false
		if ready:
			if overload_case and not after_receipt:
				var file := FileAccess.open(added_overload, FileAccess.WRITE)
				_check(file != null, "could not add a competitor after the compiler produced its answer")
				if file != null:
					file.store_string("package async.boundary\nfun asyncTarget(value: Int): Int = 29\n")
					file.close()
				var original_same := FileAccess.get_file_as_string(target) == target_original
				_check(original_same and FileAccess.file_exists(added_overload),
					"the stronger overload must be added without touching the selected source")
				print("KOTLIN_ASYNC_NAVIGATION_OVERLOAD added=", FileAccess.file_exists(added_overload),
					" original_unchanged=", original_same)
			elif case == "disk-replace":
				var replacement := target + ".replacement"
				var file := FileAccess.open(replacement, FileAccess.WRITE)
				file.store_string("package async.boundary\n\nfun asyncTarget(): Int = 29\n")
				file.close()
				_check(DirAccess.rename_absolute(ProjectSettings.globalize_path(replacement), ProjectSettings.globalize_path(target)) == OK,
					"could not atomically replace the indexed source")
			elif case in ["dependency-replace", "dependency-workspace-replace"]:
				var replacement := dependency + ".replacement"
				var file := FileAccess.open(replacement, FileAccess.WRITE)
				file.store_string("package async.boundary\nfun asyncDependency(): Any = 7\n")
				file.close()
				_check(DirAccess.rename_absolute(ProjectSettings.globalize_path(replacement), ProjectSettings.globalize_path(dependency)) == OK,
					"could not replace a dependency of the selected overload")
				var target_unchanged := FileAccess.get_file_as_string(target) == target_original
				var current_dependency := FileAccess.get_file_as_string(dependency)
				var same_size := current_dependency.to_utf8_buffer().size() == dependency_original.to_utf8_buffer().size()
				_check(target_unchanged and same_size and current_dependency != dependency_original,
					"the dependency must change without changing size or touching the overload source")
				print("KOTLIN_ASYNC_NAVIGATION_DEPENDENCY target_unchanged=", target_unchanged, " same_size=", same_size)
			elif case == "buffer-edit":
				expected_text += "// edited while the answer was pending\n"
				editor.text = expected_text
			elif case == "switch-tab":
				expected_path = "res://scripts/chain_middle.kt"
				get_editor_interface().edit_script(load(expected_path), 1, 0, false)
				var switched := scripts.get_current_editor()
				switched_buffer = switched.get_base_editor() as CodeEdit if switched != null else null
				_check(switched_buffer != null and switched_buffer != editor, "switched Kotlin tab unavailable")
				if switched_buffer != null:
					switched_text = switched_buffer.text
			elif case == "close-tab":
				_check(scripts.get_open_scripts().size() == 1, "the request must be in the last script tab")
				editor.text = original
				editor.tag_saved_version()
				closed = scripts.close_file(path) == OK
				_check(closed, "could not close the last script tab")
			elif case == "disable-editor":
				ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", false)
			elif case == "repath-tab":
				var resource := scripts.get_current_script()
				expected_path = "res://scripts/nav_async_relocated.kt"
				resource.take_over_path(expected_path)
				_check(scripts.get_current_editor().get_base_editor() == editor and resource.resource_path == expected_path,
					"the original CodeEdit did not preserve its identity across the path change")
				_check(scripts.get_unsaved_files().is_empty(), "the moved tab was unexpectedly marked dirty")
				print("KOTLIN_ASYNC_NAVIGATION_REPATH same_widget=true path=", resource.resource_path)
			var cancel_request := case in ["switch-tab", "close-tab", "disable-editor"]
			if case != "expired" and not cancel_request:
				var release := FileAccess.open(gate + ".release", FileAccess.WRITE)
				release.store_string("release")
				release.close()
			if case == "late-exit":
				# Keep only this disposable headless editor busy until the live host exits after its budget.
				OS.delay_msec(22000)
			var finished := await _until_ms(func(): return FileAccess.file_exists(gate + ".finished"), 4000 if cancel_request else 24000)
			_check(finished, "compiler gate did not exit or observe cancellation")
			var arrived := await _until_ms(func():
				var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
				return dialog != null and dialog.visible
			, 4000)
			var selected := false
			var readonly := true
			var observed_line := 0
			var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
			if dialog != null and dialog.visible:
				var code := dialog.get_node_or_null("KotlinSourceCode") as CodeEdit
				readonly = code != null and not code.editable
				if code != null:
					observed_line = code.get_caret_line() + 1
					selected = readonly and dialog.title.ends_with("nav_async/Target.kt") \
						and code.get_line(code.get_caret_line()) == target_declaration
				dialog.hide()
			var current := scripts.get_current_script()
			var unchanged := FileAccess.get_file_as_string(path) == disk
			if closed:
				unchanged = unchanged and current == null and scripts.get_open_scripts().is_empty()
			else:
				unchanged = unchanged and editor.text == expected_text and editor.get_caret_line() == 0 \
					and current != null and current.resource_path == expected_path \
					and (switched_buffer == null or switched_buffer.text == switched_text)
			if after_receipt:
				_check(FileAccess.file_exists(gate + ".mutation") and FileAccess.file_exists(added_overload)
					and FileAccess.get_file_as_string(target) == target_original,
					"the stronger overload was not added after the first receipt with the selected source unchanged")
			var expired := FileAccess.get_file_as_string(gate + ".finished") == "cancelled"
			var should_arrive := case in ["control", "overload-ignored-added", "dependency-static", "dependency-workspace-static"]
			_check(arrived == should_arrive and selected == should_arrive and readonly and unchanged,
				"a stale answer changed the editor or reached a declaration")
			_check(expired == (case == "expired" or cancel_request), "source cancellation witness disagreed with the case")
			print("KOTLIN_ASYNC_NAVIGATION case=", case, " gate_ready=", ready, " selected=", selected,
				" source_cancelled=", expired, " readonly=", readonly, " unchanged=", unchanged, " line=", observed_line)
		if overload_case and FileAccess.file_exists(added_overload):
			_check(DirAccess.remove_absolute(added_overload) == OK, "could not remove the temporary overload")
		if case in ["dependency-replace", "dependency-workspace-replace"]:
			var file := FileAccess.open(dependency, FileAccess.WRITE)
			file.store_string(dependency_original)
			file.close()
		if case == "repath-tab":
			var resource := scripts.get_current_script()
			_check(resource != null and resource.resource_path == expected_path, "relocated script was replaced")
			if resource != null:
				resource.take_over_path(path)
		if case == "disk-replace":
			var file := FileAccess.open(target, FileAccess.WRITE)
			file.store_string(target_original)
			file.close()
		if case == "disable-editor":
			_check(DirAccess.remove_absolute(gate + ".started") == OK, "could not clear the compiler spawn marker")
			editor.symbol_lookup.emit("asyncTarget", 2, editor.get_line(2).find("asyncTarget") + 1)
			var spawned := await _until_ms(func(): return FileAccess.file_exists(gate + ".started"), 1200)
			_check(not spawned, "disabled built-in editor spawned a compiler job")
			print("KOTLIN_ASYNC_NAVIGATION_DISABLED spawned=", spawned)
			ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
			editor.text = original
			editor.tag_saved_version()
			closed = scripts.close_file(path) == OK
			_check(closed, "could not close the existing tab before reopening")
		if closed:
			await _async_navigation_reopen(scripts, path, original, source, gate, base)
		else:
			editor.set_caret_line(0, false)
			editor.text = original
			editor.tag_saved_version()
			if switched_buffer != null:
				switched_buffer.tag_saved_version()
				_check(scripts.close_file(expected_path) == OK, "could not close the switched tab")
			_check(scripts.close_file(path) == OK, "could not close asynchronous navigation tab")
	await _frames(3)
	print("KOTLIN_ASYNC_NAVIGATION_RESULT failures=", failures)
	get_tree().quit(failures)

func _async_navigation_authored_targets(scripts: ScriptEditor, path: String, case: String) -> void:
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "authored Kotlin lookup requires CodeEdit")
	if editor != null:
		var gate := OS.get_environment("GODOT_KOTLIN_ASYNC_GATE")
		var base := EditorInterface.get_base_control()
		var original := editor.text
		var disk := FileAccess.get_file_as_string(path)
		var imports := "package test.project\nimport async.boundary.LookupReceiver\n"
		var rows := [
			["fun readOverride(item: LookupReceiver): String = item.label", "label", '    override val label: String get() = "derived"'],
			["fun readInherited(item: LookupReceiver): Int = item.inherited", "inherited", "    val inherited: Int get() = 61"],
			["fun readNullableState(item: LookupReceiver?): Int? = item?.state", "state", "    var state: Int = 17"],
			["fun readNullableOverride(item: LookupReceiver?): String? = item?.label", "label", '    override val label: String get() = "derived"'],
			["fun readSerial(item: LookupReceiver): Int = item.serial", "serial", "class LookupReceiver(val serial: Int) : LookupBase() {"],
			["fun readPrivate(item: LookupReceiver): Int = item.hidden", "hidden", ""],
			["fun readMissing(item: LookupReceiver): Int = item.missing", "missing", ""],
		]
		var this_receiver := case == "member-property-this-lookup"
		var chain_receiver := case == "member-property-chain-lookup"
		var super_receiver := case == "member-property-super-lookup"
		var object_receiver := case == "member-property-object-lookup"
		var mutation := case == "member-property-mutation-lookup"
		var extension_property := case == "extension-property-lookup"
		var call_receiver := case == "member-call-receiver-lookup"
		var invalid_call_input := case == "invalid-call-input-lookup"
		var starting_line := 2
		if this_receiver:
			imports = "package test.project\nimport async.boundary.LookupBase\nclass Derived : LookupBase() {\n"
			starting_line = 3
			rows = [
				["    fun readExplicit(): Int = this.inherited", "inherited", "    val inherited: Int get() = 61"],
				["    fun readImplicit(): Int = inherited", "inherited", "    val inherited: Int get() = 61"],
				["    inner class Inner { val inherited: Int = 99; fun readOuter(): Int = this@Derived.inherited }", "inherited", "    val inherited: Int get() = 61"],
				["    fun readPrivate(): Int = this.hidden", "hidden", ""],
				["    fun readMissing(): Int = missing", "missing", ""],
			]
		elif chain_receiver:
			imports = "package test.project\nimport async.boundary.PropertyHolder\n"
			rows = [
				["fun readChain(item: PropertyHolder): Int = item.child.state", "state", "    var state: Int = 17"],
				["fun readSafe(item: PropertyHolder?): Int? = item?.child?.state", "state", "    var state: Int = 17"],
				["fun readNested(item: PropertyHolder): Int = item.nested . child .state", "state", "    var state: Int = 17"],
				["fun refuseIntermediate(item: PropertyHolder): Int = item.missing.state", "state", ""],
				["fun refuseTerminal(item: PropertyHolder): Int = item.child.missing", "missing", ""],
			]
		elif super_receiver:
			imports = "package test.project\nimport async.boundary.LookupSuper\nimport async.boundary.LookupLeft\nimport async.boundary.LookupRight\n"
			starting_line = 4
			rows = [
				["class Derived : LookupSuper() { override val badge: Int get() = 41; fun read(): Int = super.badge }",
					"badge", "    protected open val badge: Int get() = 17"],
				["class ReadLeft : LookupLeft, LookupRight { override val badge: Int get() = 41; fun read(): Int = super<LookupLeft>.badge }",
					"badge", "    val badge: Int get() = 21"],
				["class ReadRight : LookupLeft, LookupRight { override val badge: Int get() = 41; fun read(): Int = super<LookupRight>.badge }",
					"badge", "    val badge: Int get() = 31"],
				["class PrivateRead : LookupSuper() { fun read(): Int = super.hidden }", "hidden", ""],
				["class Ambiguous : LookupLeft, LookupRight { override val badge: Int get() = 41; fun read(): Int = super.badge }",
					"badge", ""],
			]
		elif object_receiver:
			imports = "package test.project\nimport async.boundary.NavigationRegistry as RegistryAlias\nimport async.boundary.NavigationCatalog\n"
			starting_line = 3
			rows = [
				["fun readAliased(): Int = RegistryAlias.code", "code", "    val code: Int get() = 171"],
				["fun readCompanion(): Int = NavigationCatalog.code", "code", "        val code: Int get() = 239"],
				["fun readNamed(): Int = NavigationCatalog.Named.code", "code", "        val code: Int get() = 239"],
				["fun readRegistry(): Int = async.boundary.NavigationRegistry.code", "code", "    val code: Int get() = 171"],
				["fun readQualified(): Int = async.boundary.NavigationCatalog.code", "code", "        val code: Int get() = 239"],
				["fun refusePrivate(): Int = RegistryAlias.hidden", "hidden", ""],
				["fun refuseUnknown(): Int = NavigationCatalog.Missing.code", "code", ""],
			]
		elif mutation:
			imports = "package test.project\nimport async.boundary.mutableSetting\nimport async.boundary.MutationTarget\n"
			starting_line = 3
			rows = [
				["fun writeGlobal() { mutableSetting = 7 }", "mutableSetting", "var mutableSetting: Int = 17"],
				["fun writeMember(item: MutationTarget) { item.updated = 9 }", "updated", "    var updated: Int = 23"],
				["fun compoundMember(item: MutationTarget) { item.updated += 2 }", "updated", "    var updated: Int = 23"],
				["fun incrementMember(item: MutationTarget) { item.updated++ }", "updated", "    var updated: Int = 23"],
				["fun decrementGlobal() { --mutableSetting }", "mutableSetting", "var mutableSetting: Int = 17"],
				["fun inPlace(item: MutationTarget) { item.edits += 1 }", "edits", "    val edits = EditCounter()"],
				["fun refuseReadOnly(item: MutationTarget) { item.view = 9 }", "view", ""],
			]
		elif extension_property:
			imports = "package test.project\nimport async.boundary.ExtensionHolder\nimport async.boundary.setting as level\nimport async.boundary.readonly\n"
			starting_line = 4
			rows = [
				["fun read(holder: ExtensionHolder): Int = holder.receiver.level", "level", "var ExtensionReceiver.setting: Int"],
				["fun readSafe(holder: ExtensionHolder?): Int? = holder?.receiver?.level", "level", "var ExtensionReceiver.setting: Int"],
				["fun write(holder: ExtensionHolder?) { holder?.receiver?.level = 11 }", "level", "var ExtensionReceiver.setting: Int"],
				["fun accumulate(holder: ExtensionHolder) { holder.receiver.level += 2 }", "level", "var ExtensionReceiver.setting: Int"],
				["fun update(holder: ExtensionHolder) { --holder.receiver.level }", "level", "var ExtensionReceiver.setting: Int"],
				["fun refuseReadOnly(holder: ExtensionHolder) { holder.receiver.readonly = 1 }", "readonly", ""],
				["fun refuseWrongType(holder: ExtensionHolder) { holder.receiver.level = false }", "level", ""],
			]
		elif call_receiver:
			imports = "package test.project\nimport async.boundary.CallBase\nimport async.boundary.CallHolder\nimport async.boundary.CallLeft\nimport async.boundary.CallRight\nimport async.boundary.encoded as aliasEncode\n"
			starting_line = 6
			rows = [
				["fun ordinary(holder: CallHolder) = holder.child.describe(7)", "describe", "    fun describe(value: Int): Int = value + 17"],
				['fun safe(holder: CallHolder?) = holder?.child?.describe("text")', "describe", "    fun describe(value: String): Int = value.length + 23"],
				["class Implicit : CallBase() { fun here() = describe(7) }", "describe", "    fun describe(value: Int): Int = value + 17"],
				['class Explicit : CallBase() { fun here() = this.describe("text") }', "describe", "    fun describe(value: String): Int = value.length + 23"],
				["class Outer(val holder: CallHolder) { inner class Inner { fun here() = this@Outer.holder.child.describe(7) } }", "describe", "    fun describe(value: Int): Int = value + 17"],
				["class Override : CallBase() { override fun resolve(value: Int) = value; fun here() = super.resolve(7) }", "resolve", "    protected open fun resolve(value: Int): Int = value + 11"],
				["class Choice : CallLeft, CallRight { override fun choose(value: Int) = value; fun here() = super<CallRight>.choose(7) }", "choose", "    fun choose(value: Int): Int = value + 41"],
				["fun singleton() = async.boundary.CallRegistry.select(7)", "select", "    fun select(value: Int): Int = value + 53"],
				["fun extension(holder: CallHolder?) = holder?.child?.aliasEncode(7)", "aliasEncode", "fun CallChild.encoded(value: Int): Int = value + 61"],
				["fun refuseType(holder: CallHolder) = holder.child.describe(false)", "describe", ""],
				["fun refuseVisibility(holder: CallHolder) = holder.child.hidden(7)", "hidden", ""],
			]
		elif invalid_call_input:
			imports = "package test.project\nimport async.boundary.choose\nimport async.boundary.number\nimport async.boundary.singleton\n"
			starting_line = 4
			rows = [
				["fun validNested() = choose(number(7))", "choose", 'fun choose(value: Int): String = "exact"'],
				["fun validReceiver() = singleton(7).picked(17)", "picked", "    fun picked(arg: Int): Int = arg"],
				["fun validDespiteNeighbors() = choose(17)", "choose", 'fun choose(value: Int): String = "exact"'],
				["fun invalidProvider() = choose(number(false))", "choose", ""],
				["fun unresolvedProvider() = choose(unknown())", "choose", ""],
				["fun unresolvedValue() = choose(unknown)", "choose", ""],
				["fun invalidReceiver() = singleton(false).picked(17)", "picked", ""],
				["fun invalidIndex() = choose(arrayOf(17)[false])", "choose", ""],
				['fun invalidCondition() = "🎮" + choose(if (17) 1 else 2)', "choose", ""],
				["fun invalidArithmetic() = choose(1 + false)", "choose", ""],
			]
		var source := imports
		for row in rows:
			source += row[0] + "\n"
		if this_receiver:
			source += "}\n"
		editor.text = source
		var passed_rows := []
		for index in rows.size():
			var row: Array = rows[index]
			var line := index + starting_line
			for suffix in [".started", ".ready", ".release", ".finished"]:
				if FileAccess.file_exists(gate + suffix):
					DirAccess.remove_absolute(gate + suffix)
			var caret_line := editor.get_caret_line()
			var caret_column := editor.get_caret_column()
			editor.symbol_lookup.emit(row[1], line, editor.get_line(line).rfind(row[1]) + 1)
			var ready := await _until_ms(func(): return FileAccess.file_exists(gate + ".ready"), 18000)
			var release := FileAccess.open(gate + ".release", FileAccess.WRITE)
			if release != null:
				release.close()
			var arrived := await _until_ms(func():
				var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
				return dialog != null and dialog.visible
			, 5500 if row[2].is_empty() else 8500)
			var matches_target: bool = not arrived and row[2].is_empty() and scripts.get_current_editor() == tab \
				and editor.get_caret_line() == caret_line and editor.get_caret_column() == caret_column
			var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
			if dialog != null and dialog.visible:
				var code := dialog.get_node_or_null("KotlinSourceCode") as CodeEdit
				matches_target = code != null and not code.editable and dialog.title.ends_with("scripts/TemplateTargets.kt") \
					and code.get_line(code.get_caret_line()) == row[2]
				dialog.hide()
			passed_rows.append(ready and matches_target and editor.text == source and FileAccess.get_file_as_string(path) == disk)
		_check(passed_rows.size() == rows.size() and not passed_rows.has(false), "authored Kotlin targets or refusals did not match")
		if this_receiver:
			print("KOTLIN_ASYNC_NAVIGATION_MEMBER_PROPERTY_THIS explicit=", passed_rows[0], " implicit=", passed_rows[1],
				" outer=", passed_rows[2], " private_refused=", passed_rows[3], " missing_refused=", passed_rows[4])
		elif chain_receiver:
			print("KOTLIN_ASYNC_NAVIGATION_MEMBER_PROPERTY_CHAIN simple=", passed_rows[0], " safe=", passed_rows[1],
				" nested=", passed_rows[2], " intermediate_refused=", passed_rows[3], " terminal_refused=", passed_rows[4])
		elif super_receiver:
			print("KOTLIN_ASYNC_NAVIGATION_MEMBER_PROPERTY_SUPER base=", passed_rows[0], " left=", passed_rows[1],
				" right=", passed_rows[2], " private_refused=", passed_rows[3], " ambiguous_refused=", passed_rows[4])
		elif object_receiver:
			print("KOTLIN_ASYNC_NAVIGATION_MEMBER_PROPERTY_OBJECT alias=", passed_rows[0], " companion=", passed_rows[1],
				" named=", passed_rows[2], " package_object=", passed_rows[3], " package_companion=", passed_rows[4],
				" private_refused=", passed_rows[5], " unknown_refused=", passed_rows[6])
		elif mutation:
			print("KOTLIN_ASYNC_NAVIGATION_MEMBER_PROPERTY_MUTATION global=", passed_rows[0], " member=", passed_rows[1],
				" compound=", passed_rows[2], " increment=", passed_rows[3], " decrement=", passed_rows[4],
				" in_place_fir=", passed_rows[5], " readonly_refused=", passed_rows[6])
		elif extension_property:
			print("KOTLIN_ASYNC_NAVIGATION_EXTENSION_PROPERTY chain=", passed_rows[0], " safe=", passed_rows[1],
				" write=", passed_rows[2], " compound=", passed_rows[3], " prefix=", passed_rows[4],
				" readonly_refused=", passed_rows[5], " wrong_type_refused=", passed_rows[6])
		elif call_receiver:
			print("KOTLIN_ASYNC_NAVIGATION_CALL_RECEIVER chain=", passed_rows[0], " safe=", passed_rows[1],
				" implicit=", passed_rows[2], " explicit=", passed_rows[3], " outer=", passed_rows[4],
				" super=", passed_rows[5], " qualified_super=", passed_rows[6], " singleton=", passed_rows[7],
				" extension=", passed_rows[8], " wrong_type_refused=", passed_rows[9], " private_refused=", passed_rows[10])
		elif invalid_call_input:
			print("KOTLIN_ASYNC_NAVIGATION_CALL_INPUT valid_nested=", passed_rows[0], " valid_receiver=", passed_rows[1],
				" unrelated_errors_preserved=", passed_rows[2], " nested_refused=", passed_rows[3],
				" missing_call_refused=", passed_rows[4], " missing_value_refused=", passed_rows[5],
				" receiver_refused=", passed_rows[6], " index_refused=", passed_rows[7],
				" condition_refused=", passed_rows[8], " arithmetic_refused=", passed_rows[9])
		else:
			print("KOTLIN_ASYNC_NAVIGATION_MEMBER_PROPERTY override=", passed_rows[0], " inherited=", passed_rows[1],
				" safe_var=", passed_rows[2], " safe_override=", passed_rows[3], " constructor_val=", passed_rows[4],
				" private_refused=", passed_rows[5], " missing_refused=", passed_rows[6])
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK, "could not close authored Kotlin lookup tab")
	await _frames(3)
	print("KOTLIN_ASYNC_NAVIGATION_RESULT failures=", failures)
	get_tree().quit(failures)

func _async_navigation_indexed_source(scripts: ScriptEditor, path: String, same_package: bool) -> void:
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "indexed source lookup CodeEdit unavailable")
	if editor != null:
		var gate := OS.get_environment("GODOT_KOTLIN_ASYNC_GATE")
		var base := EditorInterface.get_base_control()
		var original := editor.text
		var disk := FileAccess.get_file_as_string(path)
		var source := """package test.project
import async.boundary.descriptor
import async.boundary.readings as chosenReading
fun readDescriptor(): String = descriptor
fun readAliased(): Int = chosenReading
"""
		var selected := []
		var rows := [[3, "descriptor", 'val descriptor: String = "answer"'],
			[4, "chosenReading", "var readings: Int = 17"]]
		if same_package:
			source = """package test.project
fun readInt(): Int = samePackageTarget(7)
fun readOther(): Int = samePackageTarget("other")
"""
			rows = [[1, "samePackageTarget", "fun samePackageTarget(value: Int): Int = 17"],
				[2, "samePackageTarget", "fun samePackageTarget(value: String): Int = 29"]]
		editor.text = source
		for lookup in rows:
			for suffix in [".started", ".ready", ".release", ".finished"]:
				if FileAccess.file_exists(gate + suffix):
					DirAccess.remove_absolute(gate + suffix)
			editor.symbol_lookup.emit(lookup[1], lookup[0], editor.get_line(lookup[0]).rfind(lookup[1]) + 1)
			var ready := await _until_ms(func(): return FileAccess.file_exists(gate + ".ready"), 18000)
			var release := FileAccess.open(gate + ".release", FileAccess.WRITE)
			if release != null:
				release.close()
			var arrived := await _until_ms(func():
				var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
				return dialog != null and dialog.visible
			, 2500)
			var matches_target := false
			var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
			if dialog != null and dialog.visible:
				var code := dialog.get_node_or_null("KotlinSourceCode") as CodeEdit
				matches_target = code != null and not code.editable and dialog.title.ends_with("scripts/TemplateTargets.kt") \
					and code.get_line(code.get_caret_line()) == lookup[2]
				dialog.hide()
			selected.append(ready and arrived and matches_target)
		var unchanged := editor.text == source and FileAccess.get_file_as_string(path) == disk
		_check(selected == [true, true] and unchanged, "indexed source lookup selected the wrong target")
		if same_package:
			print("KOTLIN_ASYNC_NAVIGATION_SAME_PACKAGE int=", selected[0], " string=", selected[1],
				" unchanged=", unchanged)
		else:
			print("KOTLIN_ASYNC_NAVIGATION_PROPERTY_READ imported=", selected[0], " alias=", selected[1],
				" unchanged=", unchanged)
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK, "could not close indexed lookup tab")
	await _frames(3)
	print("KOTLIN_ASYNC_NAVIGATION_RESULT failures=", failures)
	get_tree().quit(failures)

func _async_navigation_templates(scripts: ScriptEditor, path: String, case: String) -> void:
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "template navigation CodeEdit unavailable")
	if editor != null:
		var gate := OS.get_environment("GODOT_KOTLIN_ASYNC_GATE")
		var base := EditorInterface.get_base_control()
		var original := editor.text
		var disk := FileAccess.get_file_as_string(path)
		var short := case == "template-short-lookup"
		var escaped := case == "template-escaped-lookup"
		var symbol := "asyncLabel" if short else "asyncTarget"
		var negatives := [
			'fun plain() = "asyncTarget(7)"',
			'fun escaped() = "\\${asyncTarget(7)}"',
			'fun quoted() = "${"asyncTarget(7)"}"',
		]
		var positives := [
			'fun ordinary() = "${asyncTarget(7)}"',
			'fun raw() = """before ${asyncTarget(7)} after"""',
			'fun nested() = "${"nested ${asyncTarget(7)}"}"',
		]
		var expected_line := "fun asyncTarget(value: Int): Int = 17"
		if short:
			negatives = [
				'fun plain() = "asyncLabel"',
				'fun escaped() = "\\$asyncLabel"',
				'fun quoted() = "${"asyncLabel"}"',
				'fun comment() = "${/* $asyncLabel */ 7}"',
			]
			positives = [
				'fun ordinary() = "$asyncLabel"',
				'fun raw() = """before $asyncLabel.after"""',
				'fun nested() = "${"nested $asyncLabel"}"',
			]
			expected_line = 'val asyncLabel: String get() = "indexed value"'
		var imported := symbol
		if escaped:
			symbol = "target"
			imported = "`target name`"
			negatives = [
				'fun plain() = "`target name`(7)"',
				'fun escaped() = "\\${`target name`(7)}"',
				'fun quoted() = "${"`target name`(7)"}"',
				'fun comment() = "${/* `target name`(7) */ 7}"',
			]
			positives = [
				'fun bare() = `target name`(7)',
				'fun ordinary() = "${`target name`(7)}"',
				'fun raw() = """before ${`target name`(7)} after"""',
				'fun nested() = "${"nested ${`target name`(7)}"}"',
			]
			expected_line = "fun `target name`(value: Int): Int = 17"
		var source := "package test.project\nimport async.boundary." + imported + "\n" + "\n".join(negatives + positives) + "\n"
		var first_positive := 2 + negatives.size()
		editor.text = source
		var found := []
		for row in range(2, first_positive + positives.size()):
			for suffix in [".started", ".ready", ".release", ".finished"]:
				if FileAccess.file_exists(gate + suffix):
					DirAccess.remove_absolute(gate + suffix)
			editor.symbol_lookup.emit(symbol, row, editor.get_line(row).find(symbol) + 1)
			var started := await _until_ms(func(): return FileAccess.file_exists(gate + ".started"), 700 if row < first_positive else 2500)
			if not started:
				found.append(false)
				continue
			var ready := await _until_ms(func(): return FileAccess.file_exists(gate + ".ready"), 18000)
			var release := FileAccess.open(gate + ".release", FileAccess.WRITE)
			if release != null:
				release.close()
			var arrived := await _until_ms(func():
				var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
				return dialog != null and dialog.visible
			, 2500)
			var selected := false
			var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
			if dialog != null and dialog.visible:
				var code := dialog.get_node_or_null("KotlinSourceCode") as CodeEdit
				selected = code != null and not code.editable and dialog.title.ends_with("scripts/TemplateTargets.kt") \
					and code.get_line(code.get_caret_line()) == expected_line
				dialog.hide()
			found.append(true if row < first_positive else ready and arrived and selected)
		var unchanged := editor.text == source and FileAccess.get_file_as_string(path) == disk
		var expected := []
		expected.resize(negatives.size() + positives.size())
		for i in range(expected.size()):
			expected[i] = i >= negatives.size()
		_check(found == expected and unchanged, "template lookup selected the wrong target: %s" % [found])
		if escaped:
			print("KOTLIN_ASYNC_NAVIGATION_TEMPLATE_ESCAPED literal=", found[0], " escaped=", found[1],
				" quoted=", found[2], " comment=", found[3], " bare=", found[4], " ordinary=", found[5],
				" raw=", found[6], " nested=", found[7], " unchanged=", unchanged)
		elif short:
			print("KOTLIN_ASYNC_NAVIGATION_TEMPLATE_SHORT literal=", found[0], " escaped=", found[1],
				" quoted=", found[2], " comment=", found[3], " ordinary=", found[4], " raw=", found[5],
				" nested=", found[6], " unchanged=", unchanged)
		else:
			print("KOTLIN_ASYNC_NAVIGATION_TEMPLATE literal=", found[0], " escaped=", found[1], " quoted=", found[2],
				" ordinary=", found[3], " raw=", found[4], " nested=", found[5], " unchanged=", unchanged)
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK, "could not close template navigation tab")
	await _frames(3)
	print("KOTLIN_ASYNC_NAVIGATION_RESULT failures=", failures)
	get_tree().quit(failures)

func _async_navigation_replacement(scripts: ScriptEditor, path: String) -> void:
	get_editor_interface().edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "replacement navigation CodeEdit unavailable")
	if editor != null:
		var gate := OS.get_environment("GODOT_KOTLIN_ASYNC_GATE")
		var base := EditorInterface.get_base_control()
		var original := editor.text
		var disk := FileAccess.get_file_as_string(path)
		var source := "package test.project\nimport async.boundary.asyncTarget\nimport async.boundary.asyncReplacement\nfun first() = asyncTarget()\nfun second() = asyncReplacement()\n"
		editor.text = source
		var first_column := editor.get_line(3).find("asyncTarget") + 1
		editor.symbol_lookup.emit("asyncTarget", 3, first_column)
		var first_ready := await _until_ms(func(): return FileAccess.file_exists(gate + ".first.ready"), 18000)
		editor.symbol_lookup.emit("asyncTarget", 3, first_column)
		await get_tree().create_timer(0.35).timeout
		var coalesced := FileAccess.get_file_as_string(gate + ".requests") == "first\n"
		editor.symbol_lookup.emit("asyncReplacement", 4, editor.get_line(4).find("asyncReplacement") + 1)
		# Keep the first answer blocked until the second starts and the old host observes cancellation.
		var started := await _until_ms(func(): return FileAccess.file_exists(gate + ".second.started"), 4000)
		var finished := await _until_ms(func(): return FileAccess.file_exists(gate + ".first.finished"), 4000) if started else false
		var cancelled := finished and FileAccess.get_file_as_string(gate + ".first.finished") == "cancelled"
		if not cancelled:
			# Release the old process even when the implementation cannot preempt it.
			var release := FileAccess.open(gate + ".first.release", FileAccess.WRITE)
			if release != null:
				release.close()
		var second_ready := await _until_ms(func(): return FileAccess.file_exists(gate + ".second.ready"), 18000)
		var second_release := FileAccess.open(gate + ".second.release", FileAccess.WRITE)
		if second_release != null:
			second_release.close()
		var arrived := await _until_ms(func():
			var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
			return dialog != null and dialog.visible
		, 4000)
		var selected := false
		var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
		if dialog != null and dialog.visible:
			var code := dialog.get_node_or_null("KotlinSourceCode") as CodeEdit
			selected = code != null and not code.editable and dialog.title.ends_with("nav_async/Target.kt") \
				and code.get_line(code.get_caret_line()) == "fun asyncReplacement(): Int = 29"
			dialog.hide()
		var unchanged := editor.text == source and FileAccess.get_file_as_string(path) == disk
		_check(first_ready and coalesced and started and cancelled and second_ready and arrived and selected and unchanged,
			"replaced lookup failed to preempt the old request or changed the active buffer")
		print("KOTLIN_ASYNC_NAVIGATION_REPLACEMENT first_ready=", first_ready, " coalesced=", coalesced,
			" second_started_while_held=", started, " first_cancelled=", cancelled, " second_selected=", selected, " unchanged=", unchanged)
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK, "could not close replacement navigation tab")
	await _frames(3)
	print("KOTLIN_ASYNC_NAVIGATION_RESULT failures=", failures)
	get_tree().quit(failures)

func _async_navigation_destination(scripts: ScriptEditor, path: String, case: String) -> void:
	var stale := case == "destination-stale"
	var overlay := case == "destination-overlay"
	var target := "res://scripts/chain_middle.kt"
	var settings := EditorInterface.get_editor_settings()
	settings.set_setting("text_editor/behavior/files/auto_reload_scripts_on_external_change", false)
	var target_disk := FileAccess.get_file_as_string(target)
	EditorInterface.edit_script(load(target), 1, 0, false)
	await _frames(10)
	var destination := scripts.get_current_editor().get_base_editor() as CodeEdit
	var original_destination := destination.text
	if overlay:
		destination.text += "\nfun asyncTarget(): Int = 17\n"
	var expected_destination := destination.text
	var original_line := destination.get_caret_line()
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
	var original := editor.text
	var source := "package test.project\nfun inspect() = asyncTarget()\n"
	editor.text = source
	editor.set_caret_line(0, false)
	if stale:
		var file := FileAccess.open(target, FileAccess.WRITE)
		file.store_string(target_disk + "\nfun asyncTarget(): Int = 17\n")
		file.close()
	var same := destination.text == FileAccess.get_file_as_string(target)
	var dirty := scripts.get_unsaved_files().has(target)
	_check(same == not (stale or overlay) and dirty == overlay,
		"destination fixture text or unsaved state does not match its selected mode")
	var gate := OS.get_environment("GODOT_KOTLIN_ASYNC_GATE")
	editor.symbol_lookup.emit("asyncTarget", 1, editor.get_line(1).find("asyncTarget") + 1)
	var ready := await _until_ms(func(): return FileAccess.file_exists(gate + ".ready"), 18000)
	_check(ready, "real compiler did not reach the destination answer gate")
	if ready:
		var release := FileAccess.open(gate + ".release", FileAccess.WRITE)
		release.store_string("release")
		release.close()
		var finished := await _until_ms(func(): return FileAccess.file_exists(gate + ".finished"), 4000)
		_check(finished, "destination compiler gate did not exit")
		var navigated := await _until_ms(func(): return scripts.get_current_script().resource_path == target, 4000)
		var declaration := destination.get_line(destination.get_caret_line()) == "fun asyncTarget(): Int = 17"
		var preserved := destination.text == expected_destination and editor.text == source and (not stale or destination.get_caret_line() == original_line)
		print("KOTLIN_ASYNC_DESTINATION stale=", stale, " dirty=", dirty, " same=", same, " navigated=", navigated, " declaration=", declaration, " preserved=", preserved)
		_check(navigated == not stale and declaration == not stale and preserved,
			"lookup applied a coordinate to a different editor text")
	if stale:
		var restore := FileAccess.open(target, FileAccess.WRITE)
		restore.store_string(target_disk)
		restore.close()
	if overlay:
		destination.text = original_destination
		destination.tag_saved_version()
	editor.text = original
	editor.tag_saved_version()
	_check(scripts.close_file(path) == OK and scripts.close_file(target) == OK, "could not close destination fixture tabs")
	await _frames(3)
	print("KOTLIN_ASYNC_NAVIGATION_RESULT failures=", failures)
	get_tree().quit(failures)

func _async_navigation_closed_cache(scripts: ScriptEditor, path: String, stale: bool) -> void:
	var target := "res://scripts/chain_middle.kt"
	var target_disk := FileAccess.get_file_as_string(target)
	var retained := load(target) as Script
	retained.source_code = target_disk
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
	var original := editor.text
	var source := "package test.project\nfun inspect() = asyncTarget()\n"
	editor.text = source
	editor.set_caret_line(0, false)
	if stale:
		var file := FileAccess.open(target, FileAccess.WRITE)
		file.store_string(target_disk + "\nfun asyncTarget(): Int = 17\n")
		file.close()
	var same := retained.source_code == FileAccess.get_file_as_string(target)
	_check(same == not stale and ResourceLoader.get_cached_ref(target) == retained
		and not scripts.get_open_scripts().has(retained), "closed destination cache fixture was not isolated")
	var gate := OS.get_environment("GODOT_KOTLIN_ASYNC_GATE")
	editor.symbol_lookup.emit("asyncTarget", 1, editor.get_line(1).find("asyncTarget") + 1)
	var ready := await _until_ms(func(): return FileAccess.file_exists(gate + ".ready"), 18000)
	_check(ready, "real compiler did not reach the closed cache answer gate")
	if ready:
		var release := FileAccess.open(gate + ".release", FileAccess.WRITE)
		release.store_string("release")
		release.close()
		_check(await _until_ms(func(): return FileAccess.file_exists(gate + ".finished"), 4000),
			"closed cache compiler gate did not exit")
		var navigated := await _until_ms(func(): return scripts.get_current_script().resource_path == target, 4000)
		var selected := scripts.get_current_editor().get_base_editor() as CodeEdit
		var declaration := navigated and selected.get_line(selected.get_caret_line()) == "fun asyncTarget(): Int = 17"
		var preserved := (retained.source_code == target_disk and editor.text == source
			and (not stale or (not scripts.get_open_scripts().has(retained) and editor.get_caret_line() == 0)))
		print("KOTLIN_ASYNC_DESTINATION cache=true stale=", stale, " same=", same,
			" navigated=", navigated, " declaration=", declaration, " preserved=", preserved)
		_check(navigated == not stale and declaration == not stale and preserved,
			"lookup applied a coordinate to a different cached script or changed editor state")
	if scripts.get_open_scripts().has(retained):
		_check(scripts.close_file(target) == OK, "could not close cached destination fixture tab")
	if stale:
		var restore := FileAccess.open(target, FileAccess.WRITE)
		restore.store_string(target_disk)
		restore.close()
	editor.text = original
	editor.tag_saved_version()
	_check(scripts.close_file(path) == OK, "could not close cached source fixture tab")
	await _frames(3)
	print("KOTLIN_ASYNC_NAVIGATION_RESULT failures=", failures)
	get_tree().quit(failures)

func _async_navigation_reopen(scripts: ScriptEditor, path: String, original: String, source: String, gate: String, base: Control) -> void:
	for marker in [".ready", ".finished"]:
		_check(DirAccess.remove_absolute(gate + marker) == OK, "could not clear the previous request marker")
	EditorInterface.edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and editor.text == original, "reopened script differs from the saved buffer")
	if editor == null:
		return
	editor.text = source
	editor.set_caret_line(0, false)
	editor.symbol_lookup.emit("asyncTarget", 2, editor.get_line(2).find("asyncTarget") + 1)
	var ready := await _until_ms(func(): return FileAccess.file_exists(gate + ".ready"), 18000)
	_check(ready, "reopened tab did not submit a fresh compiler request")
	if ready:
		var release := FileAccess.open(gate + ".release", FileAccess.WRITE)
		release.store_string("release")
		release.close()
	var selected := await _until_ms(func():
		var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
		if dialog == null or not dialog.visible or not dialog.title.ends_with("nav_async/Target.kt"):
			return false
		var code := dialog.get_node_or_null("KotlinSourceCode") as CodeEdit
		return code != null and not code.editable and code.get_line(code.get_caret_line()) == "fun asyncTarget(): Int = 17"
	, 4000)
	var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
	if dialog != null:
		dialog.hide()
	var unchanged := editor.text == source and editor.get_caret_line() == 0
	print("KOTLIN_ASYNC_NAVIGATION_REOPEN fresh=", ready, " selected=", selected, " unchanged=", unchanged)
	_check(ready and selected and unchanged, "reopened tab did not navigate using the new request")
	editor.set_caret_line(0, false)
	editor.text = original
	editor.tag_saved_version()
	_check(scripts.close_file(path) == OK, "could not close the reopened tab")


func _secondary_constructor_lookup() -> void:
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := get_editor_interface().get_script_editor()
	var path := "res://scripts/debug_store.kt"
	get_editor_interface().edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "secondary constructor CodeEdit unavailable")
	if editor != null:
		var original := editor.text
		var disk := FileAccess.get_file_as_string(path)
		var base := get_editor_interface().get_base_control()
		var samples := [
			["primary-super", "PublicModel", "class Derived : Pick(7)", 3, "open class PublicModel("],
			["secondary-string-super", "PublicModel", 'class Derived : Pick("seven")', 5, "    public constructor(value: String)"],
			["secondary-string-body", "PublicModel", 'class Derived : Pick("seven") { val extra = 3 }', 5, "    public constructor(value: String)"],
			["secondary-list-super", "PublicModel", "class Derived : Pick(listOf(7))", 6, "    constructor(value: List<Int>)"],
			["secondary-internal", "PublicModel", "class Derived : Pick(7L)", 0, ""],
			["secondary-ambiguous", "AmbiguousModel", "class Derived : Pick(null)", 0, ""],
			["secondary-string-call", "PublicModel", 'fun inspect() = Pick("seven")', 5, "    public constructor(value: String)"],
		]
		for sample in samples:
			var case: String = sample[0]
			var source := "package test.project\nimport module.secondary." + str(sample[1]) + " as Pick\n" + str(sample[2]) + "\n"
			var expected_line: int = sample[3]
			editor.set_caret_line(0, false)
			editor.text = source
			editor.symbol_lookup.emit("Pick", 2, editor.get_line(2).rfind("Pick") + 1)
			var arrived := await _until_ms(func():
				var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
				return dialog != null and dialog.visible
			, 21000)
			var actual_line := 0
			var actual_source := ""
			var actual_anchor := ""
			var readonly := true
			var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
			if dialog != null and dialog.visible:
				var code := dialog.get_node_or_null("KotlinSourceCode") as CodeEdit
				readonly = code != null and not code.editable
				if code != null:
					actual_source = dialog.title
					actual_line = code.get_caret_line() + 1
					actual_anchor = code.get_line(code.get_caret_line())
				dialog.hide()
			var unchanged := editor.text == source and editor.get_caret_line() == 0 \
				and scripts.get_current_script().resource_path == path \
				and FileAccess.get_file_as_string(path) == disk
			var positive := expected_line > 0
			_check(arrived == positive and readonly and unchanged and actual_line == expected_line,
				case + ": incorrect secondary constructor or source coordinate")
			if positive:
				_check(actual_source == "library/secondary/attached/Constructors.kt" and actual_anchor.begins_with(str(sample[4])),
					case + ": selected a different declaration")
			print("KOTLIN_SECONDARY_CONSTRUCTORS case=", case, " expected=", positive, " arrived=", arrived,
				" readonly=", readonly, " unchanged=", unchanged, " source=", actual_source, " line=", actual_line)
		editor.set_caret_line(0, false)
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK, "could not close secondary constructor tab")
	await _frames(3)
	print("KOTLIN_SECONDARY_CONSTRUCTORS_RESULT failures=", failures)
	get_tree().quit(failures)

func _module_visibility_lookup() -> void:
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := get_editor_interface().get_script_editor()
	var path := "res://scripts/debug_store.kt"
	get_editor_interface().edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "module visibility CodeEdit unavailable")
	if editor != null:
		var original := editor.text
		var disk := FileAccess.get_file_as_string(path)
		var base := get_editor_interface().get_base_control()
		var samples := [
			["function-public", "publicFunction", "Pick(7)", 3, "fun publicFunction(value: Int)"],
			["function-internal", "internalFunction", "Pick(7)", 0, ""],
			["property-public", "publicValue", "Pick", 5, "val publicValue:"],
			["property-internal", "internalValue", "Pick", 0, ""],
			["property-shadowed", "publicValue", "run { val Pick = 29; Pick }", 0, ""],
			["constructor-public", "PublicModel", "Pick(7)", 7, "class PublicModel("],
			["constructor-internal", "InternalModel", "Pick(7)", 0, ""],
			["constructor-hidden", "ConstructorHidden", "Pick(7)", 0, ""],
			["overload-visible", "modulePick", "Pick(7)", 10, "fun modulePick(value: Any)"],
		]
		for sample in samples:
			var case: String = sample[0]
			var source := "package test.project\nimport module.visibility." + str(sample[1]) + " as Pick\nfun inspect() = " + str(sample[2]) + "\n"
			var expected_line: int = sample[3]
			editor.set_caret_line(0, false)
			editor.text = source
			editor.symbol_lookup.emit("Pick", 2, editor.get_line(2).rfind("Pick") + 1)
			var arrived := await _until_ms(func():
				var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
				return dialog != null and dialog.visible
			, 21000)
			var actual_line := 0
			var actual_source := ""
			var actual_anchor := ""
			var readonly := true
			var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
			if dialog != null and dialog.visible:
				var code := dialog.get_node_or_null("KotlinSourceCode") as CodeEdit
				readonly = code != null and not code.editable
				if code != null:
					actual_source = dialog.title
					actual_line = code.get_caret_line() + 1
					actual_anchor = code.get_line(code.get_caret_line())
				dialog.hide()
			var unchanged := editor.text == source and (case == "property-shadowed" or editor.get_caret_line() == 0) \
				and scripts.get_current_script().resource_path == path \
				and FileAccess.get_file_as_string(path) == disk
			var positive := expected_line > 0
			_check(arrived == positive and readonly and unchanged and actual_line == expected_line,
				case + ": incorrect module visibility or source coordinate")
			if positive:
				_check(actual_source == "library/visibility/attached/Visibility.kt" and actual_anchor.begins_with(str(sample[4])),
					case + ": selected a different declaration")
			print("KOTLIN_MODULE_VISIBILITY case=", case, " expected=", positive, " arrived=", arrived,
				" readonly=", readonly, " unchanged=", unchanged, " source=", actual_source, " line=", actual_line)
		editor.set_caret_line(0, false)
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK, "could not close module visibility tab")
	await _frames(3)
	print("KOTLIN_MODULE_VISIBILITY_RESULT failures=", failures)
	get_tree().quit(failures)

func _binary_plus_lookup() -> void:
	EditorInterface.get_editor_settings().set_setting("text_editor/appearance/minimap/show_minimap", false)
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var scripts := get_editor_interface().get_script_editor()
	var path := "res://scripts/debug_store.kt"
	get_editor_interface().edit_script(load(path), 1, 0, false)
	await _frames(10)
	var tab := scripts.get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "plus library CodeEdit unavailable")
	if editor != null:
		var original := editor.text
		var disk := FileAccess.get_file_as_string(path)
		var source := "package test.project\nimport plus.probe.`format+label` as FormatAlias\nimport plus.probe.`item+count` as CountAlias\nimport plus.probe.`Plus+Model` as ModelAlias\nfun inspect() {\n    val named = \"sample\".FormatAlias(7)\n    val count = \"sample\".CountAlias\n    val model = ModelAlias(\"sample\")\n}\n"
		var punctuation := OS.get_environment("GODOT_KOTLIN_BINARY_NAME_SPELLING") == "punctuation"
		if punctuation:
			source = source.replace("format+label", "format!").replace("item+count", "item^count").replace("Plus+Model", "Check=Model")
			source = source.trim_suffix("}\n") + "    \"sample\".CountAlias = 9\n    \"sample\".CountAlias += 2\n}\n"
		editor.text = source
		var positive := OS.get_environment("GODOT_KOTLIN_BINARY_PLUS_EXPECT") == "selected"
		var base := get_editor_interface().get_base_control()
		var anchors := ["fun String.`format+label`", "val String.`item+count`", "data class `Plus+Model`"]
		var symbols := ["FormatAlias", "CountAlias", "ModelAlias"]
		if punctuation:
			anchors = ["fun String.`format!`", "var String.`item^count`", "data class `Check=Model`",
				"    set(value)", "    set(value)"]
			symbols.append_array(["CountAlias", "CountAlias"])
		var indexes := range(symbols.size()) if positive else [0]
		if OS.get_environment("GODOT_KOTLIN_BINARY_NAME_CASE") == "wrong-setter":
			indexes = [3]
		for index in indexes:
			var symbol: String = symbols[index]
			var row: int = 5 + index
			editor.set_caret_line(0, false)
			editor.symbol_lookup.emit(symbol, row, editor.get_line(row).find(symbol) + 1)
			var arrived := await _until_ms(func():
				var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
				return dialog != null and dialog.visible
			, 21000)
			var selected := false
			var readonly := true
			var observed_line := 0
			var observed_source := ""
			var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
			if dialog != null and dialog.visible:
				var code := dialog.get_node_or_null("KotlinSourceCode") as CodeEdit
				readonly = code != null and not code.editable
				if code != null:
					observed_line = code.get_caret_line() + 1
					observed_source = dialog.title
				selected = readonly and dialog.title == "library/plus/attached/Plus.kt" \
					and code.get_line(code.get_caret_line()).begins_with(anchors[index])
				dialog.hide()
			var unchanged := editor.text == source and editor.get_caret_line() == 0 \
				and FileAccess.get_file_as_string(path) == disk
			_check(arrived == positive and selected == positive and readonly and unchanged, "plus name selected an incorrect source attachment")
			print("KOTLIN_BINARY_PLUS symbol=", symbol, " selected=", selected, " expected=", positive,
				" readonly=", readonly, " unchanged=", unchanged, " source=", observed_source, " line=", observed_line, " lookup_row=", row + 1)
		editor.set_caret_line(0, false)
		editor.text = original
		editor.tag_saved_version()
		_check(scripts.close_file(path) == OK, "could not close plus-name probe tab")
	await _frames(3)
	print("KOTLIN_BINARY_PLUS_RESULT failures=", failures)
	get_tree().quit(failures)

func _p5233_attached_library_lookup(editor: CodeEdit) -> bool:
	var source := """package test.project
import godot.scripting.GodotScript
import p5233.external.`cafe\u0301` as p5233Format

class DebugStore : GodotScript() {
    fun inspect() {
        val numeric = "one".p5233Format(7)
        val textual = "two".p5233Format("value")
    }
}
"""
	var base := get_editor_interface().get_base_control()
	var results := []
	editor.text = source
	for row in [6, 7]:
		var column := source.split("\n")[row].find("p5233Format") + 1
		editor.symbol_lookup.emit("p5233Format", row, column)
		var opened := await _until_ms(func():
			var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
			if dialog == null or not dialog.visible or dialog.title != "library/external/attached/p5233/External.kt":
				return false
			var code := dialog.get_node_or_null("KotlinSourceCode") as CodeEdit
			if code == null or code.editable:
				return false
			var line := code.get_caret_line()
			if row == 6:
				return code.get_line(line).contains("`cafe\u0301`(value: Int)")
			return code.get_line(line) == "fun String." and code.get_line(line + 1).strip_edges() == "`cafe\u0301`(" \
				and code.get_line(line + 2).strip_edges() == "value: String,"
		, 19500)
		results.append(opened)
		var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
		if dialog != null:
			dialog.hide()
	print("KOTLIN_COMPILER_ATTACHED_LIBRARY int_overload=", results[0], " string_overload=", results[1],
		" multiline_utf16=", results[1], " escaped_overloads=", results == [true, true], " decomposed_overloads=", results == [true, true])
	return results == [true, true]

func _p5247_attached_library_properties(editor: CodeEdit) -> bool:
	var source := """package test.project
import p5233.external.P5247BinaryModel
import p5233.external.`me\u0301trica` as p5247BinaryAlias

fun inspect(model: P5247BinaryModel, text: String?) {
    val member = model.p5247BinaryMember
    val extension = text?.p5247BinaryAlias
}
"""
	var base := get_editor_interface().get_base_control()
	var results := []
	editor.text = source
	for row in [5, 6]:
		var symbol := "p5247BinaryMember" if row == 5 else "p5247BinaryAlias"
		var expected := "val p5247BinaryMember:" if row == 5 else "val String.`me\u0301trica`:"
		var column := source.split("\n")[row].find(symbol) + 1
		editor.symbol_lookup.emit(symbol, row, column)
		results.append(await _until_ms(func():
			var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
			if dialog == null or not dialog.visible or dialog.title != "library/external/attached/p5233/External.kt":
				return false
			var code := dialog.get_node_or_null("KotlinSourceCode") as CodeEdit
			return code != null and not code.editable and code.get_line(code.get_caret_line()).contains(expected)
		, 25000))
		var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
		if dialog != null:
			dialog.hide()
	print("KOTLIN_COMPILER_BINARY_PROPERTY_SOURCE member=", results[0], " safe_alias_extension=", results[1], " escaped_property_alias=", results[1], " decomposed_property_alias=", results[1])
	return results == [true, true]

func _p5249_attached_library_writes(editor: CodeEdit) -> bool:
	var source := """package test.project
import p5233.external.P5247BinaryModel
import p5233.external.p5249BinaryExtension as p5249WriteAlias

fun inspect(model: P5247BinaryModel, text: String?) {
    model.p5249BinaryMember = 7
    text?.p5249WriteAlias = 7
    model.p5256Compound = 7
}
"""
	var base := get_editor_interface().get_base_control()
	var results := []
	editor.text = source
	var symbols := ["p5249BinaryMember", "p5249WriteAlias", "p5256Compound"]
	var anchors := ["var p5249BinaryMember:", "set(value) { check(value >= 0) }", "set(value) { field = value }"]
	for index in range(symbols.size()):
		var row := 5 + index
		var symbol: String = symbols[index]
		var expected: String = anchors[index]
		var column := source.split("\n")[row].find(symbol) + 1
		editor.symbol_lookup.emit(symbol, row, column)
		results.append(await _until_ms(func():
			var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
			if dialog == null or not dialog.visible or dialog.title != "library/external/attached/p5233/External.kt":
				return false
			var code := dialog.get_node_or_null("KotlinSourceCode") as CodeEdit
			return code != null and not code.editable and code.get_line(code.get_caret_line()).contains(expected)
		, 25000))
		var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
		if dialog != null:
			dialog.hide()
	print("KOTLIN_COMPILER_BINARY_DIRECT_SETTER_ANCHORS default_declaration=", results[0],
		" explicit_alias_setter=", results[1], " explicit_member_setter=", results[2])
	return results == [true, true, true]

func _p5256_attached_compound_writes(editor: CodeEdit) -> bool:
	var source := """package test.project
import p5233.external.P5247BinaryModel
import p5233.external.p5256CompoundExtension as p5256UpdateAlias

fun inspect(model: P5247BinaryModel, text: String?) {
    model.p5256Compound += 7
    text?.p5256UpdateAlias -= 7
    model.p5256Accumulator += 7
}
"""
	var base := get_editor_interface().get_base_control()
	var results := []
	editor.text = source
	var symbols := ["p5256Compound", "p5256UpdateAlias", "p5256Accumulator"]
	var anchors := ["set(value) { field = value }", "set(value) { check(value >= 1) }", "val p5256Accumulator ="]
	for index in range(symbols.size()):
		var row := 5 + index
		var symbol: String = symbols[index]
		var expected: String = anchors[index]
		var column := source.split("\n")[row].find(symbol) + 1
		editor.symbol_lookup.emit(symbol, row, column)
		results.append(await _until_ms(func():
			var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
			if dialog == null or not dialog.visible or dialog.title != "library/external/attached/p5233/External.kt":
				return false
			var code := dialog.get_node_or_null("KotlinSourceCode") as CodeEdit
			return code != null and not code.editable and code.get_line(code.get_caret_line()).contains(expected)
		, 25000))
		var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
		if dialog != null:
			dialog.hide()
	print("KOTLIN_COMPILER_BINARY_COMPOUND_SOURCE member_setter=", results[0],
		" safe_alias_setter=", results[1], " inplace_getter=", results[2])
	return results == [true, true, true]

func _p5257_attached_update_writes(editor: CodeEdit) -> bool:
	var source := """package test.project
import p5233.external.P5247BinaryModel
import p5233.external.p5256CompoundExtension as p5257UpdateAlias

fun inspect(model: P5247BinaryModel, text: String?) {
    val before = ++model.p5256Compound
    val after = text?.p5257UpdateAlias--
}
"""
	var base := get_editor_interface().get_base_control()
	var results := []
	editor.text = source
	for row in [5, 6]:
		var symbol := "p5256Compound" if row == 5 else "p5257UpdateAlias"
		var expected := "set(value) { field = value }" if row == 5 else "set(value) { check(value >= 1) }"
		var column := source.split("\n")[row].find(symbol) + 1
		editor.symbol_lookup.emit(symbol, row, column)
		results.append(await _until_ms(func():
			var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
			if dialog == null or not dialog.visible or dialog.title != "library/external/attached/p5233/External.kt":
				return false
			var code := dialog.get_node_or_null("KotlinSourceCode") as CodeEdit
			return code != null and not code.editable and code.get_line(code.get_caret_line()).contains(expected)
		, 25000))
		var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
		if dialog != null:
			dialog.hide()
	print("KOTLIN_COMPILER_BINARY_UPDATE_SOURCE prefix_increment=", results[0],
		" safe_alias_postfix_decrement=", results[1])
	return results == [true, true]

func _p5248_attached_library_constructors(editor: CodeEdit) -> bool:
	var source := """package test.project
import p5233.external.P5248ConstructorModel as ModelAlias
import p5233.external.AnchorInput
import p5233.external.FunctionAnchor
import p5233.external.GenericDefaultAnchor
import p5233.external.ReceiverAnchor
import p5233.external.SuspendedAnchor
import p5233.external.ContextualAnchor
import p5233.external.AliasedTypeAnchor
import p5233.external.CrossFileAliasAnchor
import p5233.external.CrossPackageAliasAnchor
import p5233.external.ImportedAliasAnchor
import p5233.external.QualifiedAliasAnchor
import p5233.external.P5265PrimaryData
import p5233.external.P5265OpenPrimary as OpenAlias
import p5233.external.`when` as AnnotatedAlias

fun inspect() {
    val numeric = ModelAlias(7)
    val textual = ModelAlias(value = "seven")
    val data = P5265PrimaryData(text = "data")
    val opened = OpenAlias(count = 7)
    val annotated = AnnotatedAlias(label = "annotation")
    val callback = FunctionAnchor({ _: AnchorInput -> 1 })
    val default = FunctionAnchor()
    val genericDefault = GenericDefaultAnchor()
    val receiver = ReceiverAnchor()
    val suspended = SuspendedAnchor()
    val contextual = ContextualAnchor()
    val aliased = AliasedTypeAnchor()
    val crossFile = CrossFileAliasAnchor()
    val crossPackage = CrossPackageAliasAnchor()
    val secondaryReference: (String) -> Any = ::ModelAlias
    val primaryReference: (String) -> Any = ::P5265PrimaryData
    val importedAlias = ImportedAliasAnchor()
    val qualifiedAlias = QualifiedAliasAnchor()
}
"""
	var base := get_editor_interface().get_base_control()
	var results := []
	editor.text = source
	var symbols := ["ModelAlias", "ModelAlias", "P5265PrimaryData", "OpenAlias", "AnnotatedAlias", "FunctionAnchor", "FunctionAnchor", "GenericDefaultAnchor",
		"ReceiverAnchor", "SuspendedAnchor", "ContextualAnchor", "AliasedTypeAnchor", "CrossFileAliasAnchor", "CrossPackageAliasAnchor",
		"ModelAlias", "P5265PrimaryData", "ImportedAliasAnchor", "QualifiedAliasAnchor"]
	var anchors := ["constructor(value: Int)", "constructor(value: String)",
		"data class P5265PrimaryData(val text: String)", "constructor(val count: Int)",
		"data class `when`(val label: String)",
		"constructor(callback: ((item: p5233.external.AnchorInput) -> Int)?",
		"constructor(callback: ((item: p5233.external.AnchorInput) -> Int)?",
		"constructor(input: p5233.external.AnchorInput? = attachedDefault<",
		"class ReceiverAnchor(val callback:", "class SuspendedAnchor(val callback:", "class ContextualAnchor(val callback:",
		"class AliasedTypeAnchor(val input: p5233.external.ConstructorAlias?",
		"class CrossFileAliasAnchor(val input: CrossFileInput?",
		"class CrossPackageAliasAnchor(val input: CrossPackageInput?",
		"constructor(value: String)", "data class P5265PrimaryData(val text: String)",
		"class ImportedAliasAnchor(val input: ImportedConstructorInput?",
		"class QualifiedAliasAnchor(val input: p5233.sibling.CrossPackageTarget?"]
	var first_call := source.left(source.find("    val numeric")).count("\n")
	for index in range(symbols.size()):
		var row := first_call + index
		var symbol: String = symbols[index]
		var expected: String = anchors[index]
		var column := source.split("\n")[row].find(symbol) + 1
		editor.symbol_lookup.emit(symbol, row, column)
		results.append(await _until_ms(func():
			var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
			if dialog == null or not dialog.visible or dialog.title != "library/external/attached/p5233/External.kt":
				return false
			var code := dialog.get_node_or_null("KotlinSourceCode") as CodeEdit
			return code != null and not code.editable and code.get_line(code.get_caret_line()).contains(expected)
		, 25000))
		var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
		if dialog != null:
			dialog.hide()
	print("KOTLIN_COMPILER_BINARY_CONSTRUCTOR_SOURCE positional_int=", results[0], " named_string_alias=", results[1],
		" data_primary=", results[2], " open_explicit_primary_alias=", results[3],
		" annotated_primary_alias=", results[4], " escaped_primary_alias=", results[4],
		" nullable_named_function=", results[5], " nullable_function_default=", results[6], " generic_default=", results[7],
		" receiver_function=", results[8], " suspend_function=", results[9], " context_function=", results[10],
		" local_typealias=", results[11], " cross_file_typealias=", results[12], " cross_package_typealias=", results[13],
		" reference_secondary=", results[14], " reference_primary=", results[15],
		" imported_typealias=", results[16], " qualified_typealias=", results[17])
	return results.size() == symbols.size() and false not in results

func _p5234_gradle_lookup(editor: CodeEdit) -> bool:
	var source := """package test.project
import godot.scripting.GodotScript
import p5234.fixture.p5234Format
import p5234.fixture.detail
import p5234.fixture.workspaceVisible

class DebugStore : GodotScript() {
    fun inspect() {
        val direct = "one".p5234Format(7)
        val transitive = detail(7)
        val project_module = workspaceVisible(7)
    }
}
"""
	var base := get_editor_interface().get_base_control()
	var results := []
	editor.text = source
	for item in [["val direct", "p5234Format", "Format.kt"],
			["val transitive", "detail", "Detail.kt"], ["val project_module", "workspaceVisible", "Workspace.kt"]]:
		var lines := source.split("\n")
		var row := Array(lines).find_custom(func(line): return line.contains(item[0]))
		var member: String = item[1]
		var filename: String = item[2]
		var column := lines[row].find(member) + 1
		editor.symbol_lookup.emit(member, row, column)
		var opened := await _until_ms(func():
			var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
			if dialog == null or not dialog.visible or not dialog.title.begins_with("library/gradle-"):
				return false
			var code := dialog.get_node_or_null("KotlinSourceCode") as CodeEdit
			return dialog.title.ends_with("/macosArm64Main/p5234/fixture/" + filename) \
				and code != null and not code.editable and code.get_line(code.get_caret_line()).contains(member + "(")
		, 25000)
		results.append(opened)
		var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
		if dialog != null:
			dialog.hide()
	var hidden := source.replace("workspaceVisible", "workspaceHidden")
	editor.text = hidden
	var rows := hidden.split("\n")
	var hidden_row := Array(rows).find_custom(func(line): return line.contains("val project_module"))
	var refused := await _p5295_lookup_refused(editor, base, "workspaceHidden",
		hidden_row, rows[hidden_row].find("workspaceHidden") + 1)
	print("KOTLIN_COMPILER_GRADLE_ATTACHMENTS direct=", results[0], " transitive=", results[1])
	print("KOTLIN_COMPILER_GRADLE_PROJECT_ATTACHMENT readonly=", results[2], " internal_refused=", refused)
	return results == [true, true, true] and refused

func _p5244_external_source_root(editor: CodeEdit) -> bool:
	var source := """package test.project
import p5244.sibling.*

fun inspect() = "hello".p5244External
"""
	var row := 3
	var prefix := "p5244External"
	var complete := await _await_compiler_options(editor, source, row, prefix,
		["p5244ExternalFormat", "p5244ExternalLength"], 25000)
	var results := []
	var base := get_editor_interface().get_base_control()
	if complete:
		for argument in ["7", '"world"']:
			var call: String = "p5244ExternalFormat(" + argument + ")"
			editor.text = source.replace(prefix, call)
			editor.symbol_lookup.emit("p5244ExternalFormat", row, source.split("\n")[row].find(prefix) + 1)
			var expected := "value: Int" if argument == "7" else "value: String"
			results.append(await _until_ms(func():
				var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
				if dialog == null or not dialog.visible or dialog.title != "library/workspace-root-1/External.kt":
					return false
				var code := dialog.get_node_or_null("KotlinSourceCode") as CodeEdit
				return code != null and not code.editable and code.get_line(code.get_caret_line()).contains(expected)
			, 25000))
			var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
			if dialog != null:
				dialog.hide()
	var lookup := results == [true, true]
	print("KOTLIN_COMPILER_EXTERNAL_SOURCE_ROOT completion_and_escape_refusal=", complete,
		" exact_overloads_and_read_only=", lookup)
	return complete and lookup

func _p5234_large_dependency_graph(editor: CodeEdit, scripts: ScriptEditor, path: String) -> bool:
	var competing_path := "res://scripts/chain_middle.kt"
	get_editor_interface().edit_script(load(competing_path), 1, 0, false)
	await _frames(3)
	var tab := scripts.get_current_editor()
	var competing := tab.get_base_editor() as CodeEdit if tab != null else null
	if competing == null:
		return false
	var original := competing.text
	var dirty := PackedStringArray([original.replace("package test.project", "package test.project\nimport p5234.budget.*"),
		"fun p5253WideOverlay() {"])
	for index in range(800):
		dirty.append("unrelated%03d()" % index)
	dirty.append("}")
	competing.text = "\n".join(dirty)
	await _frames(3)
	var dirty_visible := scripts.get_unsaved_files().has(competing_path)
	get_editor_interface().edit_script(load(path), 1, 0, false)
	await _frames(3)

	var lines: Array[String] = [
		"package test.project",
		"import godot.scripting.GodotScript",
		"import p5234.budget.*",
		"class DebugStore : GodotScript() {",
		"    fun inspect() {",
	]
	for index in range(280):
		lines.append("        budget%03d()" % index)
	lines.append("        val chosen = chain00()")
	lines.append("        chosen.p5243LeafR")
	var row := lines.size() - 1
	lines.append("    }")
	lines.append("}")
	var source := "\n".join(lines)
	var complete := await _await_compiler_options(editor, source, row, "p5243LeafR", ["p5243LeafResult"], 28000)
	var lookup := false
	if complete:
		editor.text = source.replace("p5243LeafR", "p5243LeafResult()")
		editor.symbol_lookup.emit("p5243LeafResult", row, lines[row].find("p5243LeafR") + 1)
		var base := get_editor_interface().get_base_control()
		lookup = await _until_ms(func():
			var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
			if dialog == null or not dialog.visible or not dialog.title.ends_with("/zz-budget/Chain33.kt"):
				return false
			var code := dialog.get_node_or_null("KotlinSourceCode") as CodeEdit
			return code != null and not code.editable and code.get_line(code.get_caret_line()).contains("fun p5243LeafResult(")
		, 25000)
		var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
		if dialog != null:
			dialog.hide()
	competing.text = original
	competing.tag_saved_version()
	var closed := scripts.close_file(competing_path) == OK
	var budget_dir := DirAccess.open("res://gradle-custom/native-kotlin/zz-budget")
	var package_files := 0
	if budget_dir != null:
		for file in budget_dir.get_files():
			if file.ends_with(".kt"):
				package_files += 1
	print("KOTLIN_COMPILER_LARGE_DEPENDENCY_GRAPH inferred=", complete, " lookup=", lookup,
		" files=", package_files, " dependency_depth=34 file_budget=768 reachable_bytes_gt_6mib=true requested_profile_mib=",
		OS.get_environment("GODOT_KOTLIN_COMPLETION_LARGE_INDEX_MIB"),
		" dirty_competing_references=800 dirty_visible=", dirty_visible)
	return complete and lookup and dirty_visible and closed

func _p5235_implicit_dispatch(editor: CodeEdit) -> bool:
	var source := """package test.project
import godot.scripting.GodotScript

@DslMarker
@Target(AnnotationTarget.CLASS, AnnotationTarget.TYPE)
annotation class P5235Dsl

open class P5235Base<T> {
    fun T.p5235DispatchInherited() = 1
    protected fun T.p5235DispatchProtected() = 2
}

class P5235Lambda : P5235Base<String>() {
    fun String.p5235DispatchResolve(value: String) = value
    private fun String.p5235DispatchPrivate() = length
    val String.p5235DispatchProperty get() = length
}

@P5235Dsl
class P5235OuterDsl {
    fun String.p5235DispatchHiddenDsl() = length
}

class P5235InnerDsl {
    fun String.p5235DispatchVisibleDsl() = length
}

fun p5235Inner(block: @P5235Dsl P5235InnerDsl.() -> Unit) = P5235InnerDsl().block()
fun String.p5235Sentinel() = length

class DebugStore : GodotScript() {
    private fun String.p5235DispatchOuter() = length
    fun String.p5235DispatchResolve(value: Int) = value
    inner class Inner {
        fun inspect() {
            with(P5235Lambda()) {
                with(P5235OuterDsl()) {
                    p5235Inner {
                        "one".p5235Dispatch
                    }
                }
            }
        }
    }
    class Nested {
        fun inspect() {
            "two".p5235Dispatch
        }
    }
}
"""
	var marker := '                        "one".p5235Dispatch'
	var row := source.split("\n").find(marker)
	var expected := ["p5235DispatchInherited", "p5235DispatchOuter", "p5235DispatchProperty",
		"p5235DispatchResolve", "p5235DispatchVisibleDsl"]
	# Retain the active target while checking separate static-nested scope in a later request.
	var ordinary := source.replace('            "two".p5235Dispatch', '            "two".length')
	var scoped := await _await_compiler_options(editor, ordinary, row, "p5235Dispatch", expected)
	editor.text = ordinary.replace(marker, marker + "Resolve")
	editor.set_caret_line(0)
	editor.symbol_lookup.emit("p5235DispatchResolve", row, marker.find("p5235Dispatch") + 1)
	await _frames(3)
	var bare_ambiguous := editor.get_caret_line() == 0
	var results := []
	for item in [
		['Resolve("value")', "p5235DispatchResolve", "p5235DispatchResolve(value: String)"],
		["Resolve(7)", "p5235DispatchResolve", "p5235DispatchResolve(value: Int)"],
		["Inherited()", "p5235DispatchInherited", "p5235DispatchInherited() = 1"],
	]:
		editor.text = ordinary.replace(marker, marker + item[0])
		editor.set_caret_line(0)
		editor.symbol_lookup.emit(item[1], row, marker.find("p5235Dispatch") + 1)
		var matched := await _until_ms(func():
			return editor.get_line(editor.get_caret_line()).contains(item[2])
		, COMPILER_CONTEXT_OBSERVE_MS)
		results.append(matched)

	var nested := source.replace(marker, '                        "one".length').replace(
		'            "two".p5235Dispatch', '            "two".p5235')
	var nested_row := nested.split("\n").find('            "two".p5235')
	var marker_options := await _await_compiler_options(editor, nested, nested_row, "p5235", ["p5235Sentinel"])
	print("KOTLIN_COMPILER_IMPLICIT_DISPATCH scoped=", scoped, " nearest_overload=", results[0],
		" outer_overload=", results[1], " inherited_lookup=", results[2], " static_boundary=", marker_options,
		" bare_ambiguous=", bare_ambiguous)
	return scoped and results == [true, true, true] and marker_options and bare_ambiguous

func _p5236_initializer_dispatch(editor: CodeEdit) -> bool:
	var source := """package test.project
import godot.scripting.GodotScript

open class P5236InitBase<T>(seed: Int) {
    fun T.p5236InitInherited() = 1
    protected fun T.p5236InitProtected() = 2
    private fun T.p5236InitHidden() = 3
}

class P5236InitNear {
    fun String.p5236InitNear() = length
    fun String.p5236InitPick(value: String) = value.length
    private fun String.p5236InitHiddenNear() = length
}

class DebugStore : GodotScript() {
    private fun String.p5236InitOuter() = length
    fun String.p5236InitPick(value: Int) = value

    companion object {
        private fun String.p5236InitCompanion() = length
    }

    inner class Inner : P5236InitBase<String>("super".length) {
        private fun String.p5236InitInner() = length
        val initialized = with(P5236InitNear()) { "property".length }
        init {
            val candidate: Any = "body"
            if (candidate is String) candidate.length
        }
    }

    class StaticNested {
        init { "static".length }
    }
}
"""
	var property_marker := '"property".length'
	var init_marker := 'candidate.length'
	var init_names := ["p5236InitCompanion", "p5236InitInherited", "p5236InitInner",
		"p5236InitOuter", "p5236InitPick", "p5236InitProtected"]
	var property_names := init_names.duplicate()
	property_names.insert(3, "p5236InitNear")
	var checks := []
	for item in [
		[property_marker, property_names],
		[init_marker, init_names],
		['"static".length', ["p5236InitCompanion"]],
		['"super".length', ["p5236InitCompanion", "p5236InitOuter", "p5236InitPick"]],
	]:
		var selected: String = item[0]
		var row := source.left(source.find(selected)).count("\n")
		var partial := source.replace(selected, selected.trim_suffix("length") + "p5236Init")
		checks.append(await _await_compiler_options(editor, partial, row, "p5236Init", item[1], COMPILER_CONTEXT_OBSERVE_MS))

	var complete := source.replace(property_marker, '"property".p5236InitPick("chosen")')
	var line := '        val initialized = with(P5236InitNear()) { "property".p5236InitPick("chosen") }'
	var row := complete.split("\n").find(line)
	editor.text = complete
	editor.set_caret_line(0)
	editor.symbol_lookup.emit("p5236InitPick", row, line.find("p5236InitPick") + 1)
	var lookup := await _until_ms(func():
		return editor.get_line(editor.get_caret_line()).contains("p5236InitPick(value: String)")
	, COMPILER_CONTEXT_OBSERVE_MS)
	print("KOTLIN_COMPILER_INITIALIZER_DISPATCH property=", checks[0], " init=", checks[1],
		" static_companion=", checks[2], " super_boundary=", checks[3], " overload_lookup=", lookup)
	return checks == [true, true, true, true] and lookup

func _p5237_local_initializer_dispatch(editor: CodeEdit) -> bool:
	var source := """package test.project
import godot.scripting.GodotScript

open class P5237LocalBase<T> {
    protected fun T.p5237ScopeInherited() = 1
    private fun T.p5237ScopeHidden() = 2
}

class P5237ExtensionReceiver {
    fun String.p5237ScopeFunction() = length
}

class P5237LambdaReceiver {
    fun String.p5237ScopeLambda() = length
}

class DebugStore : GodotScript() {
    private fun String.p5237ScopeOuter() = length
    fun String.p5237ScopePick(value: Int) = value

    private val property = object : P5237LocalBase<String>() {
        private fun String.p5237ScopeProperty() = length
        init { "property".length }
    }

    private fun P5237ExtensionReceiver.inspect() {
        class Local : P5237LocalBase<String>() {
            private fun String.p5237ScopeLocal() = length
            fun String.p5237ScopePick(value: String) = value.length
            init { "local".length }
        }
        with(P5237LambdaReceiver()) {
            val captured = object : P5237LocalBase<String>() {
                private fun String.p5237ScopeAnonymous() = length
                init { "lambda".length }
            }
        }
    }
}
"""
	var checks := []
	for item in [
		['"property".length', ["p5237ScopeInherited", "p5237ScopeOuter", "p5237ScopePick", "p5237ScopeProperty"]],
		['"local".length', ["p5237ScopeFunction", "p5237ScopeInherited", "p5237ScopeLocal", "p5237ScopeOuter", "p5237ScopePick"]],
		['"lambda".length', ["p5237ScopeAnonymous", "p5237ScopeFunction", "p5237ScopeInherited", "p5237ScopeLambda",
			"p5237ScopeOuter", "p5237ScopePick"]],
	]:
		var selected: String = item[0]
		var row := source.left(source.find(selected)).count("\n")
		var partial := source.replace(selected, selected.trim_suffix("length") + "p5237Scope")
		checks.append(await _await_compiler_options(editor, partial, row, "p5237Scope", item[1], COMPILER_CONTEXT_OBSERVE_MS))

	var marked := source.replace("class P5237ExtensionReceiver", "@DslMarker\nannotation class P5237Dsl\n\n@P5237Dsl\nclass P5237ExtensionReceiver").replace(
		"class P5237LambdaReceiver", "@P5237Dsl\nclass P5237LambdaReceiver").replace('"lambda".length', '"lambda".p5237Scope')
	var marked_row := marked.left(marked.find('"lambda".p5237Scope')).count("\n")
	var dsl := await _await_compiler_options(editor, marked, marked_row, "p5237Scope",
		["p5237ScopeAnonymous", "p5237ScopeInherited", "p5237ScopeLambda", "p5237ScopeOuter", "p5237ScopePick"], COMPILER_CONTEXT_OBSERVE_MS)

	var lookups := []
	for item in [
		['"selected"', "p5237ScopePick(value: String)"],
		["7", "p5237ScopePick(value: Int)"],
	]:
		var invocation := '"local".p5237ScopePick(%s)' % item[0]
		var line := '            init { %s }' % invocation
		editor.text = source.replace('"local".length', invocation)
		editor.set_caret_line(0)
		editor.symbol_lookup.emit("p5237ScopePick", editor.text.split("\n").find(line), line.find("p5237ScopePick") + 1)
		lookups.append(await _until_ms(func():
			return editor.get_line(editor.get_caret_line()).contains(item[1])
		, COMPILER_CONTEXT_OBSERVE_MS))
	print("KOTLIN_COMPILER_LOCAL_INITIALIZER_DISPATCH anonymous_property=", checks[0], " local_class=", checks[1],
		" receiver_lambda=", checks[2], " dsl_boundary=", dsl, " nearest_overload=", lookups[0], " outer_overload=", lookups[1])
	return checks == [true, true, true] and dsl and lookups == [true, true]

func _p5239_context_extensions(editor: CodeEdit) -> bool:
	var source := """package test.project

open class ContextEnv
class ContextToken
class ContextMissing

context(environment: ContextEnv)
fun String.p5239ContextPick(value: String) = value.length
context(environment: ContextEnv)
fun String.p5239ContextPick(value: Int) = value
context(environment: ContextEnv)
val String.p5239ContextProperty: Int get() = length
context(environment: ContextEnv, token: ContextToken)
fun String.p5239ContextPair() = length
context(missing: ContextMissing)
fun String.p5239ContextMissing() = length
fun String.p5239ContextOrdinary() = length

context(environment: ContextEnv, token: ContextToken)
fun uniqueContext() = "unique".length
fun missingContext() = "missing".length
context(first: ContextEnv, second: ContextEnv)
fun ambiguousContext() = "ambiguous".length
context(environment: ContextEnv)
fun nestedContext() = context(ContextEnv()) { "nested".length }
"""
	var checks := []
	for item in [
		['"unique".length', ["p5239ContextOrdinary", "p5239ContextPair", "p5239ContextPick", "p5239ContextProperty"]],
		['"missing".length', ["p5239ContextOrdinary"]],
		['"ambiguous".length', ["p5239ContextOrdinary"]],
		['"nested".length', ["p5239ContextOrdinary", "p5239ContextPick", "p5239ContextProperty"]],
	]:
		var selected: String = item[0]
		var row := source.left(source.find(selected)).count("\n")
		var partial := source.replace(selected, selected.trim_suffix("length") + "p5239Context")
		checks.append(await _await_compiler_options(editor, partial, row, "p5239Context", item[1], COMPILER_CONTEXT_OBSERVE_MS))

	var invocation := '"unique".p5239ContextPick(7)'
	var line := "fun uniqueContext() = %s" % invocation
	editor.text = source.replace('"unique".length', invocation)
	editor.set_caret_line(0)
	editor.symbol_lookup.emit("p5239ContextPick", editor.text.split("\n").find(line), line.find("p5239ContextPick") + 1)
	var lookup := await _until_ms(func():
		return editor.get_line(editor.get_caret_line()).contains("p5239ContextPick(value: Int)")
	, COMPILER_CONTEXT_OBSERVE_MS)
	print("KOTLIN_COMPILER_CONTEXT_EXTENSIONS unique=", checks[0], " missing=", checks[1],
		" ambiguous=", checks[2], " nearest=", checks[3], " overload=", lookup)
	return checks == [true, true, true, true] and lookup

func _p5238_accessor_initializer_dispatch(editor: CodeEdit) -> bool:
	var source := """package test.project
import godot.scripting.GodotScript

open class P5238Base : GodotScript() {
    protected fun String.p5238ScopeInherited() = length
    private fun String.p5238ScopeHidden() = length
}
class P5238Access {
    fun String.p5238ScopeReceiver() = length
}
class DebugStore : P5238Base {
    private fun String.p5238ScopeOuter() = length
    fun String.p5238ScopePick(value: Int) = value
    var P5238Access.p5238Sample: Int
        get() {
            val nested = object {
                fun String.p5238ScopeGet() = length
                fun String.p5238ScopePick(value: String) = value.length
                init { "getter".length }
            }
            return 0
        }
        set(value) {
            class Local {
                fun String.p5238ScopeSet() = length
                init { "setter".length }
            }
            Local()
        }
    constructor() : super() {
        val nested = object {
            fun String.p5238ScopeConstructor() = length
            init { "ctor".length }
        }
    }
}
"""
	var checks := []
	for item in [
		['"getter".length', ["p5238ScopeGet", "p5238ScopeInherited", "p5238ScopeOuter", "p5238ScopePick", "p5238ScopeReceiver"]],
		['"setter".length', ["p5238ScopeInherited", "p5238ScopeOuter", "p5238ScopePick", "p5238ScopeReceiver", "p5238ScopeSet"]],
		['"ctor".length', ["p5238ScopeConstructor", "p5238ScopeInherited", "p5238ScopeOuter", "p5238ScopePick"]],
	]:
		var selected: String = item[0]
		var row := source.left(source.find(selected)).count("\n")
		var partial := source.replace(selected, selected.trim_suffix("length") + "p5238Scope")
		# The large-index compiler request has a 23-second deadline.
		var started := Time.get_ticks_msec()
		var completed := await _await_compiler_options(editor, partial, row, "p5238Scope", item[1], COMPILER_CONTEXT_OBSERVE_MS)
		checks.append(completed)
		var actual: Array[String] = []
		for option in editor.get_code_completion_options():
			actual.append(str(option.get("insert_text", "")))
		print("KOTLIN_COMPILER_ACCESSOR_REQUEST case=", selected, " elapsed_ms=",
			Time.get_ticks_msec() - started, " options=", actual, " ok=", completed)

	var lookups := []
	for item in [
		['"selected"', "p5238ScopePick(value: String)"],
		["7", "p5238ScopePick(value: Int)"],
	]:
		var invocation := '"getter".p5238ScopePick(%s)' % item[0]
		var line := "                init { %s }" % invocation
		editor.text = source.replace('"getter".length', invocation)
		editor.set_caret_line(0)
		editor.symbol_lookup.emit("p5238ScopePick", editor.text.split("\n").find(line), line.find("p5238ScopePick") + 1)
		lookups.append(await _until_ms(func():
			return editor.get_line(editor.get_caret_line()).contains(item[1])
		, COMPILER_CONTEXT_OBSERVE_MS))
	print("KOTLIN_COMPILER_ACCESSOR_INITIALIZER_DISPATCH getter=", checks[0], " setter=", checks[1],
		" constructor_body=", checks[2], " nearest_overload=", lookups[0], " outer_overload=", lookups[1])
	return checks == [true, true, true] and lookups == [true, true]

func _p5239_header_initializer_dispatch(editor: CodeEdit) -> bool:
	var source := """package test.project
import godot.scripting.GodotScript

open class P5239Base(val arg: Any) : GodotScript() {
    protected fun String.p5239ScopeInherited() = length
}
class P5239Receiver {
    fun String.p5239ScopeReceiver() = length
}
class P5239Outer {
    private fun String.p5239ScopeOuter() = length
    fun String.p5239ScopePick(value: Int) = value

    inner class Delegated : P5239Base {
        private fun String.p5239ScopeNotReady() = length
        constructor(arg: Any = object : P5239Base("") {
            fun String.p5239ScopeConstructorDefault() = length
            init { "ctorDefault".length }
        }) : super(object : P5239Base(arg) {
            fun String.p5239ScopeSuper() = length
            init { "delegated".length }
        })
    }
    inner class Primary(arg: Any = object : P5239Base("") {
        fun String.p5239ScopePrimaryDefault() = length
        init { "primaryDefault".length }
    }) : P5239Base(object : P5239Base(arg) {
        fun String.p5239ScopePrimarySuper() = length
        init { "primarySuper".length }
    }) {
        private fun String.p5239ScopePrimaryNotReady() = length
    }
    inner class ThisCall(arg: Any) : P5239Base(arg) {
        private fun String.p5239ScopeThisNotReady() = length
        constructor() : this(object : P5239Base("") {
            fun String.p5239ScopeThis() = length
            init { "delegatedThis".length }
        })
    }
    fun P5239Receiver.call(arg: Any = object : P5239Base("") {
        fun String.p5239ScopeDefault() = length
        fun String.p5239ScopePick(value: String) = value.length
        init { "default".length }
    }) = arg
}
"""
	var checks := []
	for item in [
		['"delegated".length', ["p5239ScopeInherited", "p5239ScopeOuter", "p5239ScopePick", "p5239ScopeSuper"]],
		['"ctorDefault".length', ["p5239ScopeConstructorDefault", "p5239ScopeInherited", "p5239ScopeOuter", "p5239ScopePick"]],
		['"default".length', ["p5239ScopeDefault", "p5239ScopeInherited", "p5239ScopeOuter", "p5239ScopePick", "p5239ScopeReceiver"]],
	]:
		var selected: String = item[0]
		var row := source.left(source.find(selected)).count("\n")
		var partial := source.replace(selected, selected.trim_suffix("length") + "p5239Scope")
		var started := Time.get_ticks_msec()
		var matched := await _await_compiler_options(editor, partial, row, "p5239Scope", item[1], COMPILER_CONTEXT_OBSERVE_MS)
		print("KOTLIN_COMPILER_HEADER_REQUEST case=", selected, " elapsed_ms=", Time.get_ticks_msec() - started, " ok=", matched)
		checks.append(matched)

	var lookups := []
	for item in [
		['"selected"', "p5239ScopePick(value: String)"],
		["7", "p5239ScopePick(value: Int)"],
	]:
		var invocation := '"default".p5239ScopePick(%s)' % item[0]
		var line := "        init { %s }" % invocation
		editor.text = source.replace('"default".length', invocation)
		editor.set_caret_line(0)
		editor.symbol_lookup.emit("p5239ScopePick", editor.text.split("\n").find(line), line.find("p5239ScopePick") + 1)
		lookups.append(await _until_ms(func():
			return editor.get_line(editor.get_caret_line()).contains(item[1])
		, COMPILER_CONTEXT_OBSERVE_MS))
	print("KOTLIN_COMPILER_HEADER_INITIALIZER_DISPATCH delegation=", checks[0], " constructor_default=", checks[1],
		" callable_default=", checks[2], " nearest_overload=", lookups[0], " outer_overload=", lookups[1])
	return checks == [true, true, true] and lookups == [true, true]

func _p5240_generic_context_extensions(editor: CodeEdit) -> bool:
	var source := """package test.project

open class P5240Box<T>(val item: T)
class P5240StringBox : P5240Box<String>("value")
class P5240Ticket<T>(val value: T)
class P5240Envelope<T>(val value: T)
class P5240Pair<A, B>(val first: A, val second: B)
fun Any.p5240ContextOrdinary() = 1

context(ticket: P5240Ticket<T>)
fun <T> P5240Box<T>.p5240ContextPick(value: String) = value.length
context(ticket: P5240Ticket<T>)
fun <T> P5240Box<T>.p5240ContextPick(value: Int) = value
context(ticket: P5240Ticket<T>)
val <T> P5240Box<T>.p5240ContextProperty: T get() = ticket.value
context(ticket: P5240Ticket<T>)
fun <T : CharSequence> P5240Box<T>.p5240ContextBound() = ticket.value.length
context(ticket: P5240Ticket<T>)
fun <T> P5240Envelope<P5240Box<T>>.p5240ContextNested() = ticket.value
context(ticket: P5240Ticket<out T>)
fun <T> List<T>.p5240ContextCovariant() = ticket.value
context(ticket: P5240Ticket<T>)
fun <T> P5240Pair<T, List<T>>.p5240ContextMixedVariance() = ticket.value

context(ticket: P5240Ticket<String>)
fun typed(receiver: P5240Box<String>) = receiver.item
context(ticket: P5240Ticket<String>)
fun inherited(receiver: P5240StringBox) = receiver.item
context(ticket: P5240Ticket<Int>)
fun wrong(receiver: P5240Box<String>) = receiver.item
fun missing(receiver: P5240Box<String>) = receiver.item
context(first: P5240Ticket<String>, second: P5240Ticket<String>)
fun ambiguous(receiver: P5240Box<String>) = receiver.item
context(ticket: P5240Ticket<String>)
fun nested(receiver: P5240Envelope<P5240Box<String>>) = receiver.value
context(ticket: P5240Ticket<String>)
fun covariant(receiver: List<String>) = receiver.size
context(ticket: P5240Ticket<String>)
fun mixed(receiver: P5240Pair<String, List<String>>) = receiver.first
"""
	var eligible := ["p5240ContextBound", "p5240ContextOrdinary", "p5240ContextPick", "p5240ContextProperty"]
	var ordinary := ["p5240ContextOrdinary"]
	var checks := []
	for item in [
		["typed", eligible],
		["inherited", eligible],
		["wrong", ordinary],
		["missing", ordinary],
		["ambiguous", ordinary],
		["nested", ["p5240ContextNested", "p5240ContextOrdinary"]],
		["covariant", ordinary],
		["mixed", ["p5240ContextMixedVariance", "p5240ContextOrdinary"]],
	]:
		var lines := source.split("\n")
		var row := 0
		while not lines[row].begins_with("fun %s(" % item[0]):
			row += 1
		var selected := lines[row]
		var partial := source.replace(selected, selected.get_slice(" = ", 0) + " = receiver.p5240Context")
		checks.append(await _await_compiler_options(editor, partial, row, "p5240Context", item[1], COMPILER_CONTEXT_OBSERVE_MS))

	var invocation := "fun typed(receiver: P5240Box<String>) = receiver.p5240ContextPick(7)"
	editor.text = source.replace("fun typed(receiver: P5240Box<String>) = receiver.item", invocation)
	editor.set_caret_line(0)
	editor.symbol_lookup.emit("p5240ContextPick", editor.text.split("\n").find(invocation), invocation.find("p5240ContextPick") + 1)
	var lookup := await _until_ms(func():
		return editor.get_line(editor.get_caret_line()).contains("p5240ContextPick(value: Int)")
	, COMPILER_CONTEXT_OBSERVE_MS)
	print("KOTLIN_COMPILER_GENERIC_CONTEXT_EXTENSIONS invariant=", checks[0], " inherited=", checks[1],
		" wrong=", checks[2], " missing=", checks[3], " ambiguous=", checks[4],
		" nested=", checks[5], " covariant_boundary=", checks[6], " mixed_variance=", checks[7], " overload=", lookup)
	return checks == [true, true, true, true, true, true, true, true] and lookup

func _p5241_inferred_context_extensions(editor: CodeEdit) -> bool:
	var source := """package test.project
open class P5241Ticket<T>(val value: T)
class P5241StringTicket : P5241Ticket<String>("tag")
class P5241Aux<T>
fun Any.p5241ContextOrdinary() = 1
context(ticket: P5241Ticket<T>)
fun <T> String.p5241ContextInferred(): T = ticket.value
context(ticket: P5241Ticket<T>)
fun <T : CharSequence> String.p5241ContextBound(): T = ticket.value
context(ticket: P5241Ticket<T>)
fun <T> List<T>.p5241ContextCovariant(): T = ticket.value
context(ticket: P5241Ticket<T>, aux: P5241Aux<T>)
fun <T> String.p5241ContextCoupled(): T = ticket.value
context(ticket: P5241Ticket<T>, aux: P5241Aux<U>)
fun <T, U> String.p5241ContextIndependent(): Pair<T, P5241Aux<U>> = ticket.value to aux
context(ticket: P5241Ticket<T>, aux: P5241Aux<U>)
fun <T, U> P5241Ticket<T>.p5241ReceiverAndContext(): Pair<T, P5241Aux<U>> = ticket.value to aux
context(ticket: P5241Ticket<out T>)
fun <T> String.p5241ContextProjected(): T = ticket.value

context(ticket: P5241StringTicket)
fun inherited() = "inherited".length
context(ticket: P5241Ticket<Int>)
fun bound() = "bound".length
context(ticket: P5241Ticket<Any>, wrong: P5241Ticket<Int>)
fun wide(receiver: List<String>) = receiver.size
context(first: P5241Ticket<String>, second: P5241Ticket<Int>)
fun ambiguous() = "ambiguous".length
fun missing() = "missing".length
context(projected: P5241Ticket<*>)
fun projected() = "projected".length
context(outer: P5241Ticket<String>)
fun nearest() = context(P5241Ticket(1)) { "nearest".length }
context(ticket: P5241Ticket<String>, aux: P5241Aux<String>)
fun coupled() = "coupled".length
context(ticket: P5241Ticket<String>, aux: P5241Aux<Int>)
fun conflict() = "conflict".length
context(first: P5241Ticket<String>, second: P5241Ticket<Int>, aux: P5241Aux<String>)
fun duplicate() = "duplicate".length
context(ticket: P5241Ticket<String>, aux: P5241Aux<Int>)
fun receiverAndContext(receiver: P5241Ticket<String>) = receiver.value
"""
	var eligible := ["p5241ContextBound", "p5241ContextInferred", "p5241ContextOrdinary"]
	var ordinary := ["p5241ContextOrdinary"]
	var checks := []
	for item in [
		["inherited", eligible],
		["bound", ["p5241ContextInferred", "p5241ContextOrdinary"]],
		["wide", ["p5241ContextCovariant", "p5241ContextOrdinary"]],
		["ambiguous", ["p5241ContextBound", "p5241ContextOrdinary"]],
		["missing", ordinary],
		["projected", ordinary],
		["nearest", eligible],
		["coupled", ["p5241ContextBound", "p5241ContextCoupled", "p5241ContextIndependent", "p5241ContextInferred", "p5241ContextOrdinary"]],
		["conflict", ["p5241ContextBound", "p5241ContextIndependent", "p5241ContextInferred", "p5241ContextOrdinary"]],
		["duplicate", ["p5241ContextBound", "p5241ContextOrdinary"]],
	]:
		var start := source.find("fun %s(" % item[0])
		var row := source.left(start).count("\n")
		var line := source.split("\n")[row]
		var partial := source.replace(line, line.replace(".length", ".p5241Context").replace(".size", ".p5241Context"))
		checks.append(await _await_compiler_options(editor, partial, row, "p5241Context", item[1], COMPILER_CONTEXT_OBSERVE_MS))

	var receiver_site := "fun receiverAndContext(receiver: P5241Ticket<String>) = receiver."
	var receiver_source := source.replace(receiver_site + "value", receiver_site + "p5241Receiver")
	var receiver_row := receiver_source.left(receiver_source.find(receiver_site)).count("\n")
	var held_state := OS.get_environment("GODOT_KOTLIN_NAVIGATION_PRIORITY_STATE")
	var held := false
	var path := "res://scripts/debug_store.kt"
	var disk := FileAccess.get_file_as_string(path)
	if not held_state.is_empty():
		# The old request must still own its input when the user requests another receiver.
		var old_expression := 'fun duplicate() = "duplicate".p5241Hold'
		editor.cancel_code_completion()
		editor.text = source.replace('fun duplicate() = "duplicate".length', old_expression)
		editor.set_caret_line(editor.text.split("\n").find(old_expression))
		editor.set_caret_column(old_expression.length())
		editor.request_code_completion(true)
		held = await _until_ms(func(): return FileAccess.get_file_as_string(held_state) == "running", 5000)
	var receiver_match := await _await_compiler_options(editor, receiver_source, receiver_row, "p5241Receiver", ["p5241ReceiverAndContext"], COMPILER_CONTEXT_OBSERVE_MS)
	if not held_state.is_empty():
		var cancelled := FileAccess.get_file_as_string(held_state) == "cancelled"
		var unchanged := editor.text == receiver_source and FileAccess.get_file_as_string(path) == disk
		_check(held and cancelled and receiver_match and unchanged,
			"obsolete context completion blocked the replacement receiver")
		print("KOTLIN_COMPILER_COMPLETION_PREEMPTION held=", held, " cancelled=", cancelled,
			" receiver=", receiver_match, " buffer_unchanged=", unchanged)
	var invocation := 'fun coupled() = "coupled".p5241ContextCoupled()'
	editor.text = source.replace('fun coupled() = "coupled".length', invocation)
	editor.set_caret_line(0)
	editor.symbol_lookup.emit("p5241ContextCoupled", editor.text.split("\n").find(invocation), invocation.find("p5241ContextCoupled") + 1)
	var lookup := await _until_ms(func():
		return editor.get_line(editor.get_caret_line()).contains("fun <T> String.p5241ContextCoupled()")
	, COMPILER_CONTEXT_OBSERVE_MS)
	print("KOTLIN_COMPILER_INFERRED_CONTEXT_EXTENSIONS inherited=", checks[0], " bound=", checks[1],
		" covariant=", checks[2], " ambiguous=", checks[3], " missing=", checks[4],
		" projected_boundary=", checks[5], " nearest=", checks[6])
	print("KOTLIN_COMPILER_JOINT_CONTEXT_EXTENSIONS shared=", checks[7], " conflict=", checks[8],
		" duplicate=", checks[9], " receiver=", receiver_match, " lookup=", lookup)
	return not checks.has(false) and receiver_match and lookup

func _p5250_argument_context_extensions(editor: CodeEdit) -> bool:
	var source := """package test.project
class P5250Ticket<T>(val value: T)
class P5250Box<T>(val value: T)
fun String.p5250Ordinary(box: P5250Box<*>) = 1
context(ticket: P5250Ticket<T>)
fun <T> String.p5250ContextArgument(box: P5250Box<T>): T = ticket.value
context(first: P5250Ticket<String>, second: P5250Ticket<Int>)
fun eligible(box: P5250Box<String>) = "".length
context(first: P5250Ticket<String>, second: P5250Ticket<String>, other: P5250Ticket<Int>)
fun ambiguous(box: P5250Box<String>) = "".length
context(other: P5250Ticket<Int>)
fun mismatch(box: P5250Box<String>) = "".length
"""
	var checks := []
	for item in [
		["eligible", ["p5250ContextArgument", "p5250Ordinary"]],
		["ambiguous", ["p5250Ordinary"]],
		["mismatch", ["p5250Ordinary"]],
	]:
		var start := source.find("fun %s(" % item[0])
		var row := source.left(start).count("\n")
		var line := source.split("\n")[row]
		var partial := source.replace(line, line.replace(".length", ".p5250(box)"))
		checks.append(await _await_compiler_options(editor, partial, row, "p5250", item[1], COMPILER_CONTEXT_OBSERVE_MS))
	var invocation := 'fun eligible(box: P5250Box<String>): String = "".p5250ContextArgument(box)'
	editor.text = source.replace('fun eligible(box: P5250Box<String>) = "".length', invocation)
	editor.set_caret_line(0)
	editor.symbol_lookup.emit("p5250ContextArgument", editor.text.split("\n").find(invocation),
		invocation.find("p5250ContextArgument") + 1)
	var lookup := await _until_ms(func():
		return editor.get_line(editor.get_caret_line()).contains("fun <T> String.p5250ContextArgument(")
	, COMPILER_CONTEXT_OBSERVE_MS)
	print("KOTLIN_COMPILER_ARGUMENT_CONTEXT_EXTENSIONS disambiguated=", checks[0], " duplicate_refusal=", checks[1],
		" mismatch_refusal=", checks[2], " exact_lookup=", lookup)
	return checks == [true, true, true] and lookup

func _p5251_named_context_extensions(editor: CodeEdit) -> bool:
	var source := """package test.project
class P5251Ticket<T>(val value: T)
class P5251Box<T>(val value: T)
fun String.p5251Ordinary(box: P5251Box<*>) = 1
context(ticket: P5251Ticket<T>)
fun <T> String.p5251Named(payload: P5251Box<T>, label: String = "sample", flag: Boolean = true): T = ticket.value
context(first: P5251Ticket<String>, second: P5251Ticket<Int>)
fun competing(box: P5251Box<String>) = "".length
context(ticket: P5251Ticket<String>)
fun unknown(box: P5251Box<String>) = "".length
"""
	var competing := 'fun competing(box: P5251Box<String>) = "".length'
	var competing_row := source.left(source.find(competing)).count("\n")
	var partial := source.replace(competing, competing.replace(".length", ".p5251(flag = false, payload = box)"))
	var inferred := await _await_compiler_options(editor, partial, competing_row, "p5251", ["p5251Named", "p5251Ordinary"])
	var unknown := 'fun unknown(box: P5251Box<String>) = "".length'
	var unknown_row := source.left(source.find(unknown)).count("\n")
	partial = source.replace(unknown, unknown.replace(".length", ".p5251(missing = box)"))
	var refused := await _await_compiler_options(editor, partial, unknown_row, "p5251", ["p5251Ordinary"])
	var invocation := 'fun competing(box: P5251Box<String>): String = "".p5251Named(flag = false, payload = box)'
	editor.text = source.replace(competing, invocation)
	editor.set_caret_line(0)
	editor.symbol_lookup.emit("p5251Named", competing_row, invocation.find("p5251Named") + 1)
	var lookup := await _until_ms(func():
		return editor.get_line(editor.get_caret_line()).contains("fun <T> String.p5251Named(")
	, COMPILER_CONTEXT_OBSERVE_MS)
	print("KOTLIN_COMPILER_NAMED_CONTEXT_EXTENSIONS reordered_and_default=", inferred,
		" unknown_refusal=", refused, " exact_lookup=", lookup)
	return inferred and refused and lookup

func _p5252_vararg_context_extensions(editor: CodeEdit) -> bool:
	var source := """package test.project
class P5252Ticket<T>(val value: T)
class P5252Box<T>(val value: T)
fun String.p5252Ordinary() = 1
context(ticket: P5252Ticket<T>)
fun <T> String.p5252Vararg(vararg payload: P5252Box<T>): T = ticket.value
context(ctxText: P5252Ticket<String>, ctxNumber: P5252Ticket<Int>)
fun eligible(first: P5252Box<String>, second: P5252Box<String>) = "".length
context(ticket: P5252Ticket<String>)
fun conflict(first: P5252Box<String>, second: P5252Box<Int>) = "".length
"""
	var eligible := 'fun eligible(first: P5252Box<String>, second: P5252Box<String>) = "".length'
	var eligible_row := source.left(source.find(eligible)).count("\n")
	var partial := source.replace(eligible, eligible.replace(".length", ".p5252(first, second)"))
	var inferred := await _await_compiler_options(editor, partial, eligible_row, "p5252", ["p5252Ordinary", "p5252Vararg"])
	var conflict := 'fun conflict(first: P5252Box<String>, second: P5252Box<Int>) = "".length'
	var conflict_row := source.left(source.find(conflict)).count("\n")
	partial = source.replace(conflict, conflict.replace(".length", ".p5252(first, second)"))
	var refused := await _await_compiler_options(editor, partial, conflict_row, "p5252", ["p5252Ordinary"])
	var invocation := eligible.replace(".length", ".p5252Vararg(first, second)")
	editor.text = source.replace(eligible, invocation)
	editor.set_caret_line(0)
	editor.symbol_lookup.emit("p5252Vararg", eligible_row, invocation.find("p5252Vararg") + 1)
	var lookup := await _until_ms(func():
		return editor.get_line(editor.get_caret_line()).contains("fun <T> String.p5252Vararg(")
	, COMPILER_CONTEXT_OBSERVE_MS)
	print("KOTLIN_COMPILER_VARARG_CONTEXT_EXTENSIONS same_type=", inferred,
		" conflicting_elements_refusal=", refused, " exact_lookup=", lookup)
	return inferred and refused and lookup

func _p5254_packed_vararg_context_extensions(editor: CodeEdit) -> bool:
	var source := """package test.project
class P5254Ticket<T>(val value: T)
class P5254Box<T>(val value: T)
fun String.p5254Ordinary() = 1
context(ticket: P5254Ticket<T>)
fun <T> String.p5254Vararg(vararg payload: P5254Box<T>): T = ticket.value
context(first: P5254Ticket<String>, second: P5254Ticket<Int>)
fun spread(array: Array<out P5254Box<String>>) = "".length
context(first: P5254Ticket<String>, second: P5254Ticket<Int>)
fun named(array: Array<P5254Box<Int>>) = "".length
context(ticket: P5254Ticket<String>)
fun incompatible(array: Array<in P5254Box<String>>) = "".length
"""
	var checks := []
	for item in [
		["spread", "*array", ["p5254Ordinary", "p5254Vararg"]],
		["named", "payload = array", ["p5254Ordinary", "p5254Vararg"]],
		["incompatible", "*array", ["p5254Ordinary"]],
	]:
		var start := source.find("fun %s(" % item[0])
		var row := source.left(start).count("\n")
		var line := source.split("\n")[row]
		var partial := source.replace(line, line.replace(".length", ".p5254(%s)" % item[1]))
		checks.append(await _await_compiler_options(editor, partial, row, "p5254", item[2], COMPILER_CONTEXT_OBSERVE_MS))
	print("KOTLIN_COMPILER_PACKED_VARARG_CONTEXT_EXTENSIONS spread_out=", checks[0],
		" named_array=", checks[1], " contravariant_refusal=", checks[2])
	return checks == [true, true, true]

func _p5258_non_tail_vararg_context_extensions(editor: CodeEdit) -> bool:
	var source := """package test.project
class P5258Ticket<T>(val value: T)
class P5258Box<T>(val value: T)
fun String.p5258Ordinary() = 1
context(ticket: P5258Ticket<T>)
fun <T> String.p5258Vararg(vararg payload: P5258Box<T>, suffix: String, flag: Boolean = true): T = ticket.value
context(ctxText: P5258Ticket<String>, ctxNumber: P5258Ticket<Int>)
fun eligible(first: P5258Box<String>, second: P5258Box<String>) = "".length
context(ctxText: P5258Ticket<String>, duplicate: P5258Ticket<String>, ctxNumber: P5258Ticket<Int>)
fun ambiguous(box: P5258Box<String>) = "".length
"""
	var eligible := 'fun eligible(first: P5258Box<String>, second: P5258Box<String>) = "".length'
	var eligible_row := source.left(source.find(eligible)).count("\n")
	var partial := source.replace(eligible, eligible.replace(".length", '.p5258(first, second, suffix = "ok")'))
	var inferred := await _await_compiler_options(editor, partial, eligible_row, "p5258", ["p5258Ordinary", "p5258Vararg"])
	var ambiguous := 'fun ambiguous(box: P5258Box<String>) = "".length'
	var ambiguous_row := source.left(source.find(ambiguous)).count("\n")
	partial = source.replace(ambiguous, ambiguous.replace(".length", '.p5258(box, suffix = "ok")'))
	var refused := await _await_compiler_options(editor, partial, ambiguous_row, "p5258", ["p5258Ordinary"])
	var invocation := eligible.replace(".length", '.p5258Vararg(first, second, suffix = "ok")')
	editor.text = source.replace(eligible, invocation)
	editor.set_caret_line(0)
	editor.symbol_lookup.emit("p5258Vararg", eligible_row, invocation.find("p5258Vararg") + 1)
	var lookup := await _until_ms(func():
		return editor.get_line(editor.get_caret_line()).contains("fun <T> String.p5258Vararg(")
	, COMPILER_CONTEXT_OBSERVE_MS)
	print("KOTLIN_COMPILER_NON_TAIL_VARARG_CONTEXT_EXTENSIONS named_tail=", inferred,
		" ambiguous_refusal=", refused, " exact_lookup=", lookup)
	return inferred and refused and lookup

func _p5259_trailing_lambda_context_extensions(editor: CodeEdit) -> bool:
	var source := """package test.project
class P5259Ticket<T>(val value: T)
class P5259Box<T>(val value: T)
class P5259Subject<T>
fun P5259Subject<String>.p5259Ordinary() = 1
context(ticket: P5259Ticket<T>)
fun <T> P5259Subject<*>.p5259Vararg(vararg payload: P5259Box<T>, finish: (T) -> String): String = finish(ticket.value)
context(ticket: P5259Ticket<T>)
fun <T> P5259Subject<T>.p5259Receiver(vararg payload: P5259Box<out T>, label: String = "default", finish: (T) -> String): String =
    label + finish(ticket.value)
context(ctxText: P5259Ticket<String>, ctxNumber: P5259Ticket<Int>)
fun use(subject: P5259Subject<String>, box: P5259Box<String>) = subject.p5259Ordinary()
"""
	var row := source.left(source.find("fun use(")).count("\n")
	var usage := source.split("\n")[row]
	var correct := usage.replace(".p5259Ordinary()", ".p5259(box) { value: String -> value }")
	var wrong := usage.replace(".p5259Ordinary()", ".p5259(box) { value: Int -> value.toString() }")
	var inferred := await _await_compiler_options(editor, source.replace(usage, correct), row,
		"p5259", ["p5259Ordinary", "p5259Receiver", "p5259Vararg"])
	var refused := await _await_compiler_options(editor, source.replace(usage, wrong), row,
		"p5259", ["p5259Ordinary"])
	var invocation := correct.replace(".p5259(", ".p5259Vararg(")
	editor.text = source.replace(usage, invocation)
	editor.set_caret_line(0)
	editor.symbol_lookup.emit("p5259Vararg", row, invocation.find("p5259Vararg") + 1)
	var lookup := await _until_ms(func():
		return editor.get_line(editor.get_caret_line()).contains("fun <T> P5259Subject<*>.p5259Vararg(")
	, COMPILER_CONTEXT_OBSERVE_MS)
	print("KOTLIN_COMPILER_TRAILING_LAMBDA_CONTEXT_EXTENSIONS vararg_then_lambda=", inferred,
		" wrong_type_refusal=", refused, " exact_lookup=", lookup, " receiver_fixed_candidate=", inferred)
	return inferred and refused and lookup

func _p5260_prefix_budget(editor: CodeEdit) -> bool:
	var source := """package p5234.budget
fun inspectP5260() {
    val chosen = createP5260Subject()
    chosen.p5260Pick
}
"""
	var completed := await _await_compiler_options(editor, source, 3, "p5260Pick", ["p5260PickExact"], COMPILER_CONTEXT_OBSERVE_MS)
	print("KOTLIN_COMPILER_PREFIX_BUDGET receiver_dependency=", completed)
	return completed

func _p5261_late_buffer_reference(editor: CodeEdit) -> bool:
	var decoys := PackedStringArray()
	for index in range(800):
		decoys.append("p5260PickNoise%03d" % index)
	var source := "package p5234.budget\n/*\n" + " ".join(decoys) + "\n" + "x".repeat(17000) + "\n*/\n"
	source += "fun inspectP5261() {\n    val chosen = createP5260Subject()\n    chosen.p5260Pick\n}\n"
	var row := source.left(source.find("    chosen.p5260Pick")).count("\n")
	var completed := await _await_compiler_options(editor, source, row, "p5260Pick", ["p5260PickExact"], COMPILER_CONTEXT_OBSERVE_MS)
	editor.text = source.replace("chosen.p5260Pick", "chosen.p5260PickExact()")
	editor.symbol_lookup.emit("p5260PickExact", row, "    chosen.".length() + 1)
	var base := get_editor_interface().get_base_control()
	var lookup := await _until_ms(func():
		var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
		if dialog == null or not dialog.visible or not dialog.title.ends_with("/ZZIndexReceiver.kt"):
			return false
		var code := dialog.get_node_or_null("KotlinSourceCode") as CodeEdit
		return code != null and not code.editable and code.get_line(code.get_caret_line()).contains("fun p5260PickExact(")
	, COMPILER_CONTEXT_OBSERVE_MS)
	var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
	if dialog != null:
		dialog.hide()
	print("KOTLIN_COMPILER_LATE_BUFFER_REFERENCE receiver_dependency=", completed, " exact_lookup=", lookup)
	return completed and lookup

func _p5295_caret_index_budget_focus() -> void:
	# Focused entry for the caret selection budget, so the case can be re-run on its own against the
	# same Gradle-discovered fixture without the rest of the compiler session.
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	get_editor_interface().edit_script(load("res://scripts/debug_store.kt"), 1, 0, false)
	await _frames(10)
	var tab := get_editor_interface().get_script_editor().get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "caret budget CodeEdit unavailable")
	if editor == null:
		get_tree().quit(failures)
		return
	var original := editor.text
	_check(await _p5295_caret_index_budget(editor),
		"an over-budget jump lost the declaration under the caret or accepted a refused name")
	editor.text = original
	editor.tag_saved_version()
	_check(get_editor_interface().get_script_editor().close_file("res://scripts/debug_store.kt") == OK,
		"failed to close caret budget probe")
	await _frames(3)
	print("KOTLIN_COMPILER_COMPLETION_RESULT failures=", failures)
	get_tree().quit(failures)

func _p5295_caret_index_budget(editor: CodeEdit) -> bool:
	# The named calls reach more files than the 768-file budget, and the caret's declaration
	# sorts last. Scan order alone must not decide whether the jump can resolve.
	var lines: Array[String] = [
		"package test.project",
		"import godot.scripting.GodotScript",
		"import p5234.budget.*",
		"class DebugStore : GodotScript() {",
		"    fun inspect() {",
	]
	for index in range(280):
		lines.append("        budget%03d()" % index)
	for index in range(800):
		lines.append("        p5260PickNoise%03d()" % index)
	var caret_row := lines.size()
	lines.append("        val subject = createP5260Subject()")
	var hidden_row := lines.size()
	lines.append("        p5295HiddenTarget()")
	var absent_row := lines.size()
	lines.append("        p5295AbsentTarget()")
	lines.append("        subject.p5260PickExact()")
	lines.append("    }")
	lines.append("}")
	var source := "\n".join(lines)
	var named_calls := 0
	for line in lines:
		if line.ends_with("()"):
			named_calls += 1
	editor.set_caret_line(0)
	editor.set_v_scroll(0)
	editor.text = source
	await _frames(3)
	var base := get_editor_interface().get_base_control()
	editor.symbol_lookup.emit("createP5260Subject", caret_row, lines[caret_row].find("createP5260Subject") + 1)
	var opened := await _until_ms(func():
		var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
		if dialog == null or not dialog.visible or not dialog.title.ends_with("/ZZIndexReceiver.kt"):
			return false
		var code := dialog.get_node_or_null("KotlinSourceCode") as CodeEdit
		return code != null and not code.editable and code.get_line(code.get_caret_line()).contains("fun createP5260Subject(")
	, COMPILER_CONTEXT_OBSERVE_MS)
	var preview := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
	if preview != null:
		preview.hide()
	await _frames(3)
	var hidden_refused := await _p5295_lookup_refused(editor, base, "p5295HiddenTarget", hidden_row,
		lines[hidden_row].find("p5295HiddenTarget") + 1)
	var absent_refused := await _p5295_lookup_refused(editor, base, "p5295AbsentTarget", absent_row,
		lines[absent_row].find("p5295AbsentTarget") + 1)
	var package_names: Array[String] = []
	var package_dir := DirAccess.open("res://gradle-custom/native-kotlin/zz-budget")
	if package_dir != null:
		for file in package_dir.get_files():
			if file.ends_with(".kt"):
				package_names.append(file)
	package_names.sort()
	print("KOTLIN_COMPILER_CARET_INDEX_BUDGET exact_lookup=", opened, " private_refusal=", hidden_refused,
		" absent_refusal=", absent_refused, " named_calls=", named_calls, " file_budget=768 caret_file_sorts_last=",
		package_names.size() > 0 and package_names[-1] == "ZZIndexReceiver.kt",
		" package_files=", package_names.size())
	return opened and hidden_refused and absent_refused

func _p5295_lookup_refused(editor: CodeEdit, base: Control, symbol: String, row: int, column: int) -> bool:
	# The coordinator stops waiting for the host after 30 seconds in the expanded profile, so waiting past
	# that covers every answer it can still deliver. A wrong jump opens its preview well inside the window.
	var deadline := 31000 if OS.get_environment("GODOT_KOTLIN_COMPLETION_LARGE_INDEX") == "1" else 21000
	var scripts := get_editor_interface().get_script_editor()
	var path := scripts.get_current_script().resource_path
	var source := editor.text
	editor.set_caret_line(0)
	editor.symbol_lookup.emit(symbol, row, column)
	var previewed := await _until_ms(func():
		var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
		return dialog != null and dialog.visible
	, deadline)
	var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
	if dialog != null:
		dialog.hide()
	var unchanged := editor.text == source and editor.get_caret_line() == 0
	return not previewed and unchanged and scripts.get_current_script().resource_path == path

func _p5295_overload_jump_focus() -> void:
	# One corpus per engine launch: a file or byte budget is global to a request, so the two sides of the
	# same budget cannot share a project. The runner names the cases this launch is allowed to ask about.
	await _frames(15)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	get_editor_interface().edit_script(load("res://scripts/debug_store.kt"), 1, 0, false)
	await _frames(10)
	var tab := get_editor_interface().get_script_editor().get_current_editor()
	var editor := tab.get_base_editor() as CodeEdit if tab != null else null
	_check(editor != null and DisplayServer.get_name() == "headless", "overload jump CodeEdit unavailable")
	if editor == null:
		print("KOTLIN_OVERLOAD_JUMP_RESULT failures=", failures)
		get_tree().quit(failures)
		return
	var original := editor.text
	for case in OS.get_environment("GODOT_KOTLIN_OVERLOAD_CASES").split(",", false):
		await _p5295_overload_jump(editor, case)
	editor.text = original
	editor.tag_saved_version()
	_check(get_editor_interface().get_script_editor().close_file("res://scripts/debug_store.kt") == OK,
		"failed to close overload jump probe")
	await _frames(3)
	print("KOTLIN_OVERLOAD_JUMP_RESULT failures=", failures)
	get_tree().quit(failures)

func _p5295_overload_buffer(symbol: String, imports: Array[String], arguments: String = "1") -> Dictionary:
	var lines: Array[String] = ["package test.project", "import godot.scripting.GodotScript"]
	lines.append_array(imports)
	lines.append("class DebugStore : GodotScript() {")
	lines.append("    fun inspect() {")
	var row := lines.size()
	lines.append("        %s(%s)" % [symbol, arguments])
	lines.append("    }")
	lines.append("}")
	return {"source": "\n".join(lines), "row": row, "column": lines[row].find(symbol) + 1}

func _p5295_overload_jump(editor: CodeEdit, case: String) -> void:
	# A unique FIR answer out of a truncated corpus is a wrong coordinate, so the over-budget sides must
	# refuse here exactly as they do in the headless compiler control. The reported location is measured,
	# never assumed: a refusal has to leave the buffer, the caret and the open script alone.
	var scripts := get_editor_interface().get_script_editor()
	var base := get_editor_interface().get_base_control()
	var buffer_path := "res://scripts/debug_store.kt"
	var overlay_path := "res://scripts/chain_middle.kt"
	var symbol := "reviewPick"
	var imports: Array[String] = ["import p5295.overload.*"]
	var expect := "refused"
	var target := ""
	var declaration := ""
	var dirty := false
	var arguments := "1"
	var measure_only := OS.get_environment("GODOT_KOTLIN_OVERLOAD_MEASURE_ONLY") == "1"
	match case:
		"guard-else", "guard-throw", "guard-value-return", "guard-dropped", "guard-ambiguous":
			if case in ["guard-else", "guard-throw", "guard-value-return"]:
				expect = "preview"
				target = "res://p5295-overload-sources/ZExact.kt"
				declaration = "fun P5295GuardDerived.reviewPick(x: Int) = 2"
		"early-return-parameter", "early-return-local", "early-return-dropped":
			if case != "early-return-dropped":
				expect = "preview"
				target = "res://p5295-overload-sources/ZExact.kt"
				declaration = "fun P5295GuardDerived.reviewPick(x: Int) = 2"
		"smart-receiver-parameter", "smart-receiver-local", "smart-receiver-dropped":
			if case != "smart-receiver-dropped":
				expect = "preview"
				target = "res://p5295-overload-sources/ZExact.kt"
				declaration = "fun P5295GuardDerived.reviewPick(x: Int) = 2"
		"parameter-receiver-safe", "parameter-receiver-plain", "parameter-receiver-dropped":
			arguments = "count"
			if case != "parameter-receiver-dropped":
				expect = "preview"
				target = "res://p5295-overload-sources/ZExact.kt"
				declaration = "fun P5295NullableSubject.reviewPick(x: Int) = 2"
		"safe-receiver-present", "safe-receiver-dropped":
			if case == "safe-receiver-present":
				expect = "preview"
				target = "res://p5295-overload-sources/ZExact.kt"
				declaration = "fun P5295NullableSubject.reviewPick(x: Int) = 2"
		"quoted-active-present", "quoted-active-dropped":
			arguments = "`val input`"
			if case == "quoted-active-present":
				expect = "preview"
				target = "res://p5295-overload-sources/ZExact.kt"
				declaration = "fun reviewPick(x: `Quoted fun Input`) = 2"
		"file-within", "byte-within", "long-buffer-preamble", "long-buffer-import":
			expect = "preview"
			target = "res://p5295-overload-sources/ZExact.kt"
			declaration = "fun reviewPick(x: Int) = 2"
		"dirty-dependency-present", "dirty-dependency-dropped", "dirty-dependency-unrelated":
			dirty = true
			if case != "dirty-dependency-unrelated":
				arguments = "fromDirtyTab()"
			if case != "dirty-dependency-dropped":
				expect = "preview"
				target = "res://p5295-overload-sources/ZExact.kt"
				declaration = "fun reviewPick(x: Int) = 2"
		"qualified-present":
			expect = "preview"
			target = "res://p5295-overload-sources/ZExact.kt"
			declaration = "fun reviewPick(x: Int): Int ="
		"file-over", "byte-over":
			pass
		# The Int overload's type parameter list wraps onto its own line, so the call needs both arguments.
		# An annotation inside that list does not change the call, only what the declaration reader sees.
		"multiline-over", "multiline-unenumerable", "annotated-over", "annotated-single-over", "annotated-unenumerable":
			arguments = "1, \"text\""
		"multiline-enumerable", "annotated-within", "annotated-enumerable":
			arguments = "1, \"text\""
			expect = "preview"
			target = "res://p5295-overload-sources/ZExact.kt"
			declaration = "reviewPick(x: Int, y: T) = 2"
		# On one line the preview shows the whole declaration, annotation included.
		"annotated-single-within":
			arguments = "1, \"text\""
			expect = "preview"
			target = "res://p5295-overload-sources/ZExact.kt"
			declaration = "fun <@ReviewMark(\"x\") T> reviewPick(x: Int, y: T) = 2"
		"overlay-count-within", "overlay-size-within", "overlay-unpaired", "overlay-text-before-dirty":
			imports = []
			expect = "tab"
			target = overlay_path
			declaration = "fun reviewPick(x: Int) = 295"
			dirty = true
		"overlay-count-over", "overlay-size-over", "overlay-marker":
			imports = []
			dirty = true
		"overlay-over":
			dirty = true
		"ambiguous":
			symbol = "p5295Ambig"
			imports = ["import p5295.left.*", "import p5295.right.*"]
		"private", "long-buffer-private":
			symbol = "p5295Private"
		"absent":
			symbol = "p5295Absent"
		"overlay":
			imports = []
			expect = "tab"
			target = overlay_path
			declaration = "fun reviewPick(x: Int) = 295"
			dirty = true
		_:
			_check(false, "unknown overload jump case " + case)
			return
	var overlay: CodeEdit = null
	var overlay_original := ""
	var extra_overlays: Array[Dictionary] = []
	if case.begins_with("overlay-count-"):
		var extra_paths: Array[String] = ["chain_base.kt", "chain_child.kt", "enemy.kt", "player.kt", "arity_store.kt", "bind_store.kt", "math_store.kt", "query_store.kt"]
		var count := 7 if case == "overlay-count-within" else 8
		for index in count:
			var extra_path: String = "res://scripts/" + extra_paths[index]
			get_editor_interface().edit_script(load(extra_path), 1, 0, false)
			var selected := await _until_ms(func():
				var current := scripts.get_current_script()
				var tab := scripts.get_current_editor()
				return current != null and current.resource_path == extra_path and tab != null and tab.get_base_editor() is CodeEdit
			, 2500)
			_check(selected, case + ": extra Kotlin overlay unavailable at " + extra_path)
			if not selected:
				return
			var extra_code := scripts.get_current_editor().get_base_editor() as CodeEdit
			extra_overlays.append({"path": extra_path, "editor": extra_code, "original": extra_code.text})
			extra_code.tag_saved_version()
			extra_code.text += "\n// unsaved overlay boundary\n"
			var marked := await _until_ms(func(): return scripts.get_unsaved_files().has(extra_path), 2500)
			_check(marked, case + ": editor did not mark the expected tab dirty at " + extra_path)
			if not marked:
				return
	var text_tab := case == "overlay-unpaired" or case == "overlay-text-before-dirty"
	if dirty:
		get_editor_interface().edit_script(load(overlay_path), 1, 0, false)
		var disk_text := FileAccess.get_file_as_string(overlay_path).replace("\r\n", "\n")
		var overlay_ready := await _until_ms(func():
			var script := scripts.get_current_script()
			var tab := scripts.get_current_editor()
			if script == null or script.resource_path != overlay_path or tab == null:
				return false
			var code := tab.get_base_editor() as CodeEdit
			return code != null and code.text == disk_text
		, 2500)
		_check(overlay_ready, case + ": primary Kotlin overlay unavailable at " + overlay_path)
		if not overlay_ready:
			return
		overlay = scripts.get_current_editor().get_base_editor() as CodeEdit
		overlay_original = overlay.text
		overlay.tag_saved_version()
		if case.begins_with("dirty-dependency-"):
			overlay.text = "package test.project\nfun fromDirtyTab(): Int = review.external.makeValue()\n"
		else:
			overlay.text = overlay_original + "\nfun reviewPick(x: Int) = 295\n"
		var overlay_dirty := await _until_ms(func(): return scripts.get_unsaved_files().has(overlay_path), 2500)
		_check(overlay_dirty, case + ": editor did not mark the overlay tab dirty at " + overlay_path)
		if not overlay_dirty:
			return
		if text_tab:
			var text_resource := load("res://overlay-pairing.json")
			_check(text_resource != null, case + ": JSON text resource unavailable")
			if text_resource != null:
				EditorInterface.edit_resource(text_resource)
				await _frames(3)
		get_editor_interface().edit_script(load(buffer_path), 1, 0, false)
		var buffer_ready := await _until_ms(func():
			var script := scripts.get_current_script()
			var tab := scripts.get_current_editor()
			return script != null and script.resource_path == buffer_path and tab != null and tab.get_base_editor() == editor
		, 2500)
		_check(buffer_ready, case + ": active Kotlin buffer unavailable at " + buffer_path)
		if not buffer_ready:
			return
	if text_tab:
		var resource_count := scripts.get_open_scripts().size()
		var open_editors := scripts.get_open_script_editors()
		if case == "overlay-text-before-dirty":
			var tab_classes := open_editors.map(func(tab): return tab.get_class())
			var text_editor := open_editors[tab_classes.find("TextEditor")] if tab_classes.has("TextEditor") else null
			var target_editor: ScriptEditorBase
			for tab in open_editors:
				if tab.get_base_editor() == overlay:
					target_editor = tab
					break
			if text_editor != null and target_editor != null and text_editor.get_parent() == target_editor.get_parent():
				var container := target_editor.get_parent()
				container.move_child(text_editor, target_editor.get_index())
				open_editors = scripts.get_open_script_editors()
		var editor_count := open_editors.size()
		var unsaved := scripts.get_unsaved_files().has(overlay_path)
		var tab_classes := open_editors.map(func(tab): return tab.get_class())
		var text_index := tab_classes.find("TextEditor")
		var target_index := -1
		for index in open_editors.size():
			if open_editors[index].get_base_editor() == overlay:
				target_index = index
				break
		var before_target := text_index < target_index
		print("KOTLIN_OVERLAY_BOUNDARY case=", case, " scripts=", resource_count, " editors=", editor_count,
			" dirty=", unsaved, " text_before_target=", before_target)
		var paired := text_index >= 0 and target_index >= 0 and text_index != target_index
		_check(resource_count == 2 and editor_count == 3 and unsaved and paired
			and before_target == (case == "overlay-text-before-dirty"),
			case + ": unexpected resource and editor tab order " + str(tab_classes))
	var buffer := _p5295_overload_buffer(symbol, imports, arguments)
	var source: String = buffer["source"]
	var row: int = buffer["row"]
	var column: int = buffer["column"]
	if case.begins_with("guard-"):
		var lines := source.split("\n")
		if case == "guard-throw":
			lines[row - 1] = "    fun inspect(seed: P5295GuardBase?) {"
			lines.insert(row, "        val subject = seed")
			row += 1
		else:
			var result := ": Int" if case == "guard-value-return" else ""
			lines[row - 1] = "    fun inspect(subject: P5295GuardBase?)%s {" % result
		if case == "guard-throw" or case == "guard-value-return":
			lines[row] = "        subject." + lines[row].strip_edges()
			var exit_statement := 'throw IllegalArgumentException("wrong receiver")' if case == "guard-throw" else "return 0"
			lines.insert(row, "        if (subject !is P5295GuardDerived) { %s }" % exit_statement)
			row += 1
			if case == "guard-value-return":
				lines.insert(row + 1, "        return 1")
		else:
			lines[row] = "            subject." + lines[row].strip_edges()
			lines.insert(row, "        if (subject !is P5295GuardDerived) { subject.toString() } else {")
			row += 1
			lines.insert(row + 1, "        }")
		source = "\n".join(lines)
		column = lines[row].find(symbol) + 1
	if case.begins_with("smart-receiver-") or case.begins_with("early-return-"):
		var lines := source.split("\n")
		if case.ends_with("-local"):
			lines[row - 1] = "    fun inspect(seed: P5295GuardBase?) {"
			lines.insert(row, "        val subject = seed")
			row += 1
		else:
			lines[row - 1] = "    fun inspect(subject: P5295GuardBase?) {"
		if case.begins_with("early-return-"):
			lines[row] = "        subject." + lines[row].strip_edges()
			lines.insert(row, "        if (subject !is P5295GuardDerived) {")
			lines.insert(row + 1, "            return")
			lines.insert(row + 2, "        }")
			row += 3
		else:
			lines[row] = "            subject." + lines[row].strip_edges()
			lines.insert(row, "        if (subject is P5295GuardDerived) {")
			row += 1
			lines.insert(row + 1, "        }")
		source = "\n".join(lines)
		column = lines[row].find(symbol) + 1
	if case.begins_with("parameter-receiver-"):
		var lines := source.split("\n")
		var nullable := case != "parameter-receiver-plain"
		lines[row - 1] = "    fun inspect(count: Int, subject: P5295NullableSubject%s) {" % ("?" if nullable else "")
		lines[row] = "        subject" + ("?." if nullable else ".") + lines[row].strip_edges()
		source = "\n".join(lines)
		column = lines[row].find(symbol) + 1
	if case.begins_with("safe-receiver-"):
		var lines := source.split("\n")
		lines[row - 1] = "    fun inspect(seed: P5295NullableSubject?) {"
		lines[row] = "        safeSubject?." + lines[row].strip_edges()
		lines.insert(row, "        val safeSubject = seed")
		source = "\n".join(lines)
		row += 1
		column = lines[row].find(symbol) + 1
	if case.begins_with("quoted-active-"):
		var lines := source.split("\n")
		lines[row - 1] = "    fun inspect(value: `Quoted fun Input`) {"
		lines.insert(row, "        val `val input`: `Quoted fun Input` = value")
		source = "\n".join(lines)
		row += 1
	if case.begins_with("long-buffer-"):
		var lines := source.split("\n")
		var comment_row := 2 if case == "long-buffer-import" else 0
		lines.insert(comment_row, "/*" + "x".repeat(17000) + "*/")
		source = "\n".join(lines)
		row += 1
	if case.begins_with("overlay-size-"):
		var total := 256000 if case == "overlay-size-within" else 256001
		var padding := total - source.length() - overlay.text.length() - 5
		overlay.text += "\n/*" + " ".repeat(padding) + "*/"
		_check(source.length() + overlay.text.length() == total, case + ": incorrect combined buffer size")
	elif case == "overlay-marker":
		overlay.text += "\n// __godot_kotlin_editor_receiver_42\n"
	if case.begins_with("overlay-count-") or case.begins_with("overlay-size-") or case == "overlay-marker":
		await _frames(3)
		var dirty_count := 0
		for unsaved in scripts.get_unsaved_files():
			if unsaved != buffer_path and unsaved.ends_with(".kt"):
				dirty_count += 1
		print("KOTLIN_OVERLAY_BOUNDARY case=", case, " dirty=", dirty_count, " active_chars=", source.length(),
			" primary_overlay_chars=", overlay.text.length())
		_check(dirty_count == extra_overlays.size() + 1, case + ": incorrect unsaved tab count")
	editor.set_caret_line(0)
	editor.set_v_scroll(0)
	editor.text = source
	await _frames(3)
	# The coordinator stops waiting for the host after 30 seconds in the expanded profile, so a refusal
	# waits the whole window: a wrong jump opens its preview well inside it.
	var deadline := 31000 if OS.get_environment("GODOT_KOTLIN_COMPLETION_LARGE_INDEX") == "1" else 21000
	editor.symbol_lookup.emit(symbol, row, column)
	var arrived := await _until_ms(func():
		var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
		if dialog != null and dialog.visible:
			return true
		var current := scripts.get_current_script()
		return current != null and current.resource_path != buffer_path
	, deadline)
	var location := ""
	var line := 0
	var found := ""
	var readonly := false
	var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
	if dialog != null and dialog.visible:
		location = dialog.title
		var code := dialog.get_node_or_null("KotlinSourceCode") as CodeEdit
		if code != null:
			line = code.get_caret_line() + 1
			found = code.get_line(code.get_caret_line()).strip_edges()
			readonly = not code.editable
		dialog.hide()
	else:
		var current := scripts.get_current_script()
		if current != null and current.resource_path != buffer_path:
			location = current.resource_path
			var landed := scripts.get_current_editor()
			var code := landed.get_base_editor() as CodeEdit if landed != null else null
			if code != null:
				line = code.get_caret_line() + 1
				found = code.get_line(code.get_caret_line()).strip_edges()
	var actual := "refused"
	if location != "":
		actual = "tab" if location == overlay_path else "preview"
	var unchanged := editor.text == source and editor.get_caret_line() == 0
	var stayed := unchanged and scripts.get_current_script() != null \
		and scripts.get_current_script().resource_path == buffer_path
	if actual == "tab":
		# Navigation legitimately leaves the buffer tab, so read the buffer back from its own tab
		# instead of trusting the widget the request started in.
		var widget_text := editor.text == source
		var widget_caret := editor.get_caret_line()
		get_editor_interface().edit_script(load(buffer_path), 1, 0, false)
		await _frames(3)
		var back := scripts.get_current_editor()
		var code := back.get_base_editor() as CodeEdit if back != null else null
		var back_text := code.text if code != null else ""
		var back_caret := code.get_caret_line() if code != null else -1
		unchanged = back_text == source and back_caret == 0
		if not unchanged:
			print("KOTLIN_OVERLOAD_JUMP_BUFFER case=", case, " widget_text=", widget_text,
				" widget_caret=", widget_caret, " buffer_text=", back_text == source, " buffer_caret=", back_caret)
	if not measure_only:
		_check(arrived == (expect != "refused"), case + ": arrival disagreed with the expectation")
		_check(actual == expect, case + ": expected " + expect + " got " + actual)
		_check(location == target and found == declaration,
			case + ": wrong declaration at " + location + ":" + str(line) + " " + found)
		if expect == "preview":
			_check(readonly, case + ": the source preview was editable")
	_check(unchanged if actual == "tab" else stayed, case + ": the request changed the buffer")
	print("KOTLIN_OVERLOAD_JUMP case=", case, " expect=", "measure" if measure_only else expect,
		" actual=", actual,
		" location=", location if location != "" else "-", " line=", line,
		" declaration=", found if found != "" else "-", " buffer_unchanged=", unchanged, " readonly=", readonly)
	if text_tab:
		_check(scripts.close_file("res://overlay-pairing.json") == OK, case + ": could not close the JSON tab")
	if dirty:
		get_editor_interface().edit_script(load(overlay_path), 1, 0, false)
		await _frames(3)
		overlay.text = overlay_original
		overlay.tag_saved_version()
		_check(scripts.close_file(overlay_path) == OK, case + ": failed to close the overlay tab")
		await _frames(3)
	for extra in extra_overlays:
		var extra_code: CodeEdit = extra["editor"]
		extra_code.text = extra["original"]
		extra_code.tag_saved_version()
		_check(scripts.close_file(extra["path"]) == OK, case + ": failed to close extra overlay")
	await _frames(2)
	var current := scripts.get_current_script()
	if current == null or current.resource_path != buffer_path:
		get_editor_interface().edit_script(load(buffer_path), 1, 0, false)
		await _frames(3)

func _p5262_projected_context_arguments(editor: CodeEdit) -> bool:
	var source := """package test.project
class P5262Ticket<T>(val value: T)
class P5262Box<T>
fun String.p5262Ordinary() = 1
context(ticket: P5262Ticket<T>)
fun <T> String.p5262Projected(produce: P5262Box<out T>, anchor: P5262Box<T>, consume: P5262Box<in T>): T = ticket.value
context(ticket: P5262Ticket<T>)
fun <T> String.p5262Nullable(produce: P5262Box<out T>, anchor: P5262Box<T>?, consume: P5262Box<in T>): T = ticket.value
context(text: P5262Ticket<String>, number: P5262Ticket<Int>)
fun use(anchor: P5262Box<String>, producer: P5262Box<String>, consumer: P5262Box<Any>, wrong: P5262Box<Int>) = "".length
"""
	var usage := 'fun use(anchor: P5262Box<String>, producer: P5262Box<String>, consumer: P5262Box<Any>, wrong: P5262Box<Int>) = "".length'
	var row := source.left(source.find(usage)).count("\n")
	var valid := usage.replace(".length", ".p5262(producer, anchor, consumer)")
	var positive := await _await_compiler_options(editor, source.replace(usage, valid), row,
		"p5262", ["p5262Nullable", "p5262Ordinary", "p5262Projected"])
	var wrong_out := valid.replace("p5262(producer,", "p5262(wrong,")
	var refused_out := await _await_compiler_options(editor, source.replace(usage, wrong_out), row,
		"p5262", ["p5262Ordinary"])
	var wrong_in := valid.replace("anchor, consumer)", "anchor, wrong)")
	var refused_in := await _await_compiler_options(editor, source.replace(usage, wrong_in), row,
		"p5262", ["p5262Ordinary"])
	var invocation := valid.replace(".p5262(", ".p5262Projected(")
	editor.text = source.replace(usage, invocation)
	editor.set_caret_line(0)
	editor.symbol_lookup.emit("p5262Projected", row, invocation.find("p5262Projected") + 1)
	var lookup := await _until_ms(func():
		return editor.get_line(editor.get_caret_line()).contains("fun <T> String.p5262Projected(")
	, COMPILER_CONTEXT_OBSERVE_MS)
	print("KOTLIN_COMPILER_PROJECTED_CONTEXT_ARGUMENTS mixed_variance=", positive,
		" wrong_out_refusal=", refused_out, " wrong_in_refusal=", refused_in, " exact_lookup=", lookup,
		" nullable_anchor_candidate=", positive)
	return positive and refused_out and refused_in and lookup

func _p5263_nested_projection_arguments(editor: CodeEdit) -> bool:
	var source := """package test.project
class P5263Ticket<T>(val value: T)
class P5263Anchor<T>
class P5263Envelope<P, A, C>
fun String.p5263Ordinary() = 1
context(ticket: P5263Ticket<T>)
fun <T> String.p5263Projected(value: P5263Envelope<out T, P5263Anchor<T>, in T>): T = ticket.value
context(text: P5263Ticket<String>, number: P5263Ticket<Int>)
fun use(mixed: P5263Envelope<out String, P5263Anchor<String>, in Any>, star: P5263Envelope<*, P5263Anchor<String>, Any>, wrong: P5263Envelope<String, P5263Anchor<String>, Int>) = "".length
"""
	var row := source.left(source.find("fun use(")).count("\n")
	var usage := source.split("\n")[row]
	var valid := usage.replace(".length", ".p5263(mixed)")
	var positive := await _await_compiler_options(editor, source.replace(usage, valid), row,
		"p5263", ["p5263Ordinary", "p5263Projected"])
	var star := valid.replace(".p5263(mixed)", ".p5263(star)")
	var refused_star := await _await_compiler_options(editor, source.replace(usage, star), row,
		"p5263", ["p5263Ordinary"])
	var wrong := valid.replace(".p5263(mixed)", ".p5263(wrong)")
	var refused_wrong := await _await_compiler_options(editor, source.replace(usage, wrong), row,
		"p5263", ["p5263Ordinary"])
	var invocation := valid.replace(".p5263(", ".p5263Projected(")
	editor.text = source.replace(usage, invocation)
	editor.set_caret_line(0)
	editor.symbol_lookup.emit("p5263Projected", row, invocation.find("p5263Projected") + 1)
	var lookup := await _until_ms(func():
		return editor.get_line(editor.get_caret_line()).contains("fun <T> String.p5263Projected(")
	, COMPILER_CONTEXT_OBSERVE_MS)
	print("KOTLIN_COMPILER_NESTED_PROJECTION_ARGUMENTS nested_invariant=", positive,
		" star_refusal=", refused_star, " wrong_consumer_refusal=", refused_wrong, " exact_lookup=", lookup)
	return positive and refused_star and refused_wrong and lookup

func _p5268_mirror_dependency_budget(editor: CodeEdit) -> bool:
	var hidden := ProjectSettings.globalize_path("res://.p5268-index-mirrors")
	var exposed := ProjectSettings.globalize_path("res://scripts/p5268-index-mirrors")
	if DirAccess.rename_absolute(hidden, exposed) != OK:
		print("KOTLIN_COMPILER_MIRROR_DEPENDENCY_BUDGET fixture unavailable")
		return false
	var source := """package p5268.entry
import p5268.layer.makeP5268Receiver
fun inspect() {
    val chosen = makeP5268Receiver("chosen")
    chosen.p5268Pick
}
"""
	var selected := await _await_compiler_options(editor, source, 4, "p5268Pick", ["p5268PickExact"], COMPILER_CONTEXT_OBSERVE_MS)
	var restored := DirAccess.rename_absolute(exposed, hidden) == OK
	print("KOTLIN_COMPILER_MIRROR_DEPENDENCY_BUDGET string_overload=", selected,
		" fixture_restored=", restored, " mirrors=800 file_budget=768 dependency_form=qualified inherited_layers=90")
	return selected and restored

# The large-index compiler has a 30-second request budget. Let the editor observe
# its result while keeping the full session watchdog and exact-result checks.
const COMPILER_CONTEXT_OBSERVE_MS := 35000

func _compiler_symbol_at(scripts: ScriptEditor, path: String, declaration: String) -> bool:
	var resource := scripts.get_current_script()
	if resource == null or resource.resource_path != path:
		return false
	var current := scripts.get_current_editor()
	var code := current.get_base_editor() as CodeEdit if current != null else null
	return code != null and code.get_line(code.get_caret_line()).contains(declaration)

func _await_compiler_options(editor: CodeEdit, source: String, row: int, prefix: String, expected: Array, timeout := COMPILER_CONTEXT_OBSERVE_MS) -> bool:
	editor.cancel_code_completion()
	editor.text = source
	editor.set_caret_line(row)
	editor.set_caret_column(source.split("\n")[row].find(prefix) + prefix.length())
	editor.request_code_completion(true)
	var names: Array[String] = []
	var matched := await _until_ms(func():
		names.clear()
		for option in editor.get_code_completion_options():
			names.append(str(option.get("insert_text", "")))
		return names == expected, timeout)
	if not matched:
		print("KOTLIN_COMPILER_OPTIONS_TIMEOUT prefix=", prefix, " row=", row, " expected=", expected, " actual=", names)
	return matched

func _mixed_error_rows() -> Array[String]:
	for tree in get_editor_interface().get_base_control().find_children("*", "Tree", true, false):
		if tree.get_columns() != 2 or tree.get_root() == null:
			continue
		for item in _tree_items(tree.get_root(), []):
			if not item.get_text(1).contains("debugger_probe: deliberate engine error inside a Kotlin frame"):
				continue
			var rows: Array[String] = []
			for child in item.get_children():
				rows.append(child.get_text(1))
			return rows
	return []

func _kotlin_mixed_errors() -> void:
	await _frames(20)
	get_editor_interface().play_custom_scene("res://scene/debugger_probe.tscn")
	var rows := _mixed_error_rows()
	for _frame in range(360):
		if not rows.is_empty():
			break
		await get_tree().process_frame
		rows = _mixed_error_rows()
	var joined := "\n".join(rows)
	_check(joined.contains("debugger_probe.gd:") and joined.contains("gd_error"), "GDScript stack is missing")
	_check(joined.contains("debug_store.kt:") and joined.contains("debug_capture"), "Kotlin stack is missing")
	get_editor_interface().stop_playing_scene()
	await _frames(10)
	print("KOTLIN_MIXED_ERRORS_ROWS ", rows)
	print("KOTLIN_MIXED_ERRORS_RESULT failures=", failures)
	get_tree().quit(failures)

func _kotlin_native_highlighter() -> void:
	await _frames(20)
	var script_editor := EditorInterface.get_script_editor()
	var prototype := GDScriptSyntaxHighlighter.new()
	prototype.set_script(load("res://scripts/kotlin_syntax_highlighter.kt"))
	script_editor.register_syntax_highlighter(prototype)
	var tab := await _syntax_open("res://native_highlight_probe.gd")
	if not tab.is_empty():
		var menu: PopupMenu = tab.menu
		var names := _syntax_menu_items(menu)
		var registered := names.rfind("GDScript")
		_check(names.count("GDScript") == 2, "registered native prototype missing from highlighter menu")
		if registered >= 0:
			menu.id_pressed.emit(menu.get_item_id(registered))
			var code: CodeEdit = tab.code
			var clone := code.syntax_highlighter
			_check(clone is GDScriptSyntaxHighlighter and clone != prototype, "expected a distinct native clone")
			_check(clone.get_script() == prototype.get_script(), "native clone lost the Kotlin script")
			var colors := clone.get_line_syntax_highlighting(0)
			_check(colors == {0: {"color": Color(1.0, 0.5, 0.0)}, 4: {"color": Color.BLUE}},
				"Kotlin colors from native clone: " + str(colors))
	script_editor.unregister_syntax_highlighter(prototype)
	print("KOTLIN_NATIVE_HIGHLIGHT_RESULT failures=", failures)
	get_tree().quit(failures)
