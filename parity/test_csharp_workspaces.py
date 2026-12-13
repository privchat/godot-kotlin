"""Repeated official comparisons must not adopt or delete a previous Godot project."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from parity import csharp_reference as reference


class StopAfterStaging(Exception):
    pass


class KotlinWorkspaceTests(unittest.TestCase):
    def test_repeat_with_old_projects_and_interrupted_staging(self):
        probes = {
            "shape-cast-snapshots": reference.compare_shape_cast_snapshots,
            "tile-map-region-snapshots": reference.compare_tile_map_region_snapshots,
            "input-action-bindings": reference.compare_input_action_bindings,
            "graph-connection-snapshots": reference.compare_graph_connection_snapshots,
            "astar-grid-snapshots": reference.compare_astar_grid_snapshots,
            "named-flat-packed-math": reference.compare_named_flat_packed_math,
        }
        with tempfile.TemporaryDirectory() as folder, patch.object(reference, "WORK", Path(folder)):
            for name, probe in probes.items():
                with self.subTest(probe=name):
                    suffix = "-runtime" if name == "named-flat-packed-math" else ""
                    old = Path(folder) / (name + "-kotlin" + suffix)
                    old.mkdir()
                    marker = old / "project.godot"
                    marker.write_text("keep")
                    with patch.object(reference, "stage_kotlin_extension", side_effect=StopAfterStaging) as stage:
                        for _ in range(2):
                            with self.assertRaises(StopAfterStaging):
                                probe(None, None, {}, None)
                            workspace = stage.call_args.args[0]
                            self.assertEqual(workspace.parent, Path(folder))
                            self.assertNotEqual(workspace, old)
                            self.assertFalse(workspace.exists())
                            self.assertEqual(marker.read_text(), "keep")

    def test_cleanup_on_success(self):
        @reference.isolated_kotlin_project
        def probe(*, kotlin_project_dir):
            self.assertEqual(list(kotlin_project_dir.iterdir()), [])
            (kotlin_project_dir / ".godot").mkdir()
            return kotlin_project_dir

        with tempfile.TemporaryDirectory() as folder, patch.object(reference, "WORK", Path(folder)):
            for _ in range(2):
                self.assertFalse(probe().exists())
