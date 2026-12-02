package proof.callbacks
class Input
class Output
interface LeftMarker
interface RightMarker
class BothMarkers : LeftMarker, RightMarker
fun ambiguous(step: (Input) -> Output, marker: LeftMarker): Int = 1
fun ambiguous(step: (Input) -> Output, marker: RightMarker): Int = 2
fun inspect(step: (Input) -> Output, marker: BothMarkers): Int = ambiguous(step, marker)
