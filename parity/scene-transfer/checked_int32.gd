extends RefCounted

# Apply before calling Object.set or passing an Int32 argument to a managed script.
static func accepts(value: Variant) -> bool:
	return value is int and value >= -2147483648 and value <= 2147483647

static func try_set(target: Object, property: StringName, value: Variant) -> bool:
	if not accepts(value) or not is_instance_valid(target):
		return false
	for info in target.get_property_list():
		if info.name == property and info.type == TYPE_INT and not (info.usage & PROPERTY_USAGE_READ_ONLY):
			target.set(property, value)
			return target.get(property) == value
	return false
