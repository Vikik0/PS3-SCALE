import hashlib
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from tools.verify_capture_kit import RUNTIME_ANALYZER_REQUIRED_FILES, validate_package


REQUIRED = (
    "PS3/ghosts_campaign_pad_probe.fake.sprx",
    "PS3/ghosts_pad_input_probe.fake.sprx",
    "PS3/ghosts_coop/ghosts_coop.fake.sprx",
    "Experimental_GSC_Not_Installed/ghc_campaign_player_registry.gscbin",
    "Experimental_GSC_Not_Installed/ghc_campaign_local_session.gscbin",
    "PS3/dump_campaign_tu116.bat",
    "PS3/dump_multiplayer_tu116.bat",
    "Docs/PHASE122_BEHAVIORAL_EVIDENCE_GATE.md",
    "Reports/PHASE122_REPORT_AR.md",
    "Reports/PHASE122_VALIDATION.json",
    "Docs/PHASE123_INPUT_BEHAVIOR_BINDING.md",
    "Reports/PHASE123_REPORT_AR.md",
    "Reports/PHASE123_VALIDATION.json",
    "Tools/ps3mapi/build_behavior_samples.py",
    "Tools/ps3mapi/CAMPAIGN_BEHAVIOR_MEASUREMENTS_TEMPLATE.json",
    "Docs/PHASE124_CAMERA_HUD_BEHAVIOR_GATE.md",
    "Reports/PHASE124_REPORT_AR.md",
    "Reports/PHASE124_VALIDATION.json",
    "Docs/PHASE128_RUNTIME_EVIDENCE_BUNDLE.md",
    "Reports/PHASE128_REPORT_AR.md",
    "Reports/PHASE128_VALIDATION.json",
    "Tools/ps3mapi/build_runtime_evidence_bundle.py",
    "Docs/PHASE130_MISSION_HANDLER_MIGRATION_PLAN.md",
    "Reports/PHASE89_MISSION_EVENT_ACTIVATOR_AUDIT.json",
    "Reports/PHASE90_MISSION_EVENT_REFACTOR_GRAPH.json",
    "Reports/PHASE125_SHARED_RESOURCE_MAP.json",
    "Reports/PHASE130_MISSION_HANDLER_MIGRATION_PLAN.json",
    "Reports/PHASE130_VALIDATION.json",
    "Docs/PHASE131_PLAYER_STATE_OWNERSHIP_MATRIX.md",
    "Reports/PHASE131_REPORT_AR.md",
    "Reports/PHASE131_PLAYER_STATE_OWNERSHIP_PLAN.json",
    "Reports/PHASE131_VALIDATION.json",
    "Reports/PHASE85_EVENT_LOCK_API.json",
    "Reports/PHASE88_MISSION_EVENT_LOCK_MAP.json",
    "Reports/PHASE132_REPORT_AR.md",
    "Reports/PHASE132_EVENT_LOCK_LIFECYCLE_PLAN.json",
    "Reports/PHASE132_VALIDATION.json",
    "Docs/PHASE132_EVENT_LOCK_LEASE_LIFECYCLE.md",
    "Experimental_GSC_Not_Installed/ghc_campaign_local_session.gsc",
    "Docs/PHASE133_EVENT_LOCK_HELPER_CONTRACT_AUDIT.md",
    "Reports/PHASE133_REPORT_AR.md",
    "Reports/PHASE133_EVENT_LOCK_HELPER_CONTRACT_PLAN.json",
    "Reports/PHASE133_VALIDATION.json",
    "Docs/PHASE134_GSC_RESOURCE_TABLE_AUDIT.md",
    "Reports/PHASE134_REPORT_AR.md",
    "Reports/PHASE134_RESOURCE_TABLE_IMPLEMENTATION_PLAN.json",
    "Reports/PHASE134_VALIDATION.json",
    "Docs/PHASE135_NATIVE_PAIR_BINDING_CONTRACT.md",
    "Reports/PHASE135_REPORT_AR.md",
    "Reports/PHASE135_NATIVE_PAIR_BINDING_PLAN.json",
    "Reports/PHASE135_VALIDATION.json",
    "Docs/PHASE136_REBIND_PROGRESS_PERSISTENCE.md",
    "Reports/PHASE136_REPORT_AR.md",
    "Reports/PHASE136_REBIND_PROGRESS_PERSISTENCE_PLAN.json",
    "Reports/PHASE136_VALIDATION.json",
    "README_AR.md",
    "Docs/PHASE137_PHYSICAL_PS3_CAPTURE.md",
    "Docs/PAD_PROBE_README_AR.md",
    "Docs/PAD_INPUT_PROBE_README_AR.md",
    "Reports/PHASE137_REPORT_AR.md",
    "Reports/PHASE137_PLAN.json",
    "Reports/PHASE137_VALIDATION.json",
)


def write_package(root: Path):
    for relative in REQUIRED:
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(("payload:" + relative).encode("utf-8"))

    for relative in RUNTIME_ANALYZER_REQUIRED_FILES:
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(("dependency:" + relative).encode("utf-8"))

    for name in ("ghc_campaign_player_registry", "ghc_campaign_local_session"):
        base = root / "Experimental_GSC_Not_Installed"
        source = base / f"{name}.gsc"
        binary = base / f"{name}.gscbin"
        if name == "ghc_campaign_local_session":
            source.write_text(
                "\n".join((
                    "ghc_campaign_event_lock_acquire",
                    "ghc_campaign_event_lock_release",
                    "ghc_campaign_event_lock_abort_player",
                    "ghc_campaign_event_lock_owner",
                    "ghc_campaign_event_lock_reset",
                )) + "\n",
                encoding="utf-8",
            )
        else:
            source.write_text(f"{name}() {{ return 1; }}\n", encoding="utf-8")
        binary.write_bytes((name + "-compiled").encode("utf-8"))
        manifest = {
            "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
            "compiled_gscbin_sha256": hashlib.sha256(binary.read_bytes()).hexdigest(),
            "compiled_gscbin_bytes": binary.stat().st_size,
            "status": "compiled but not injected or runtime-tested",
        }
        (base / f"{name}.manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    source_root = Path(__file__).resolve().parents[1]
    (root / "Tools").mkdir(parents=True, exist_ok=True)
    shutil.copy2(
        source_root / "tools" / "analyze_pad_probe_log.py",
        root / "Tools" / "analyze_pad_probe_log.py",
    )
    shutil.copy2(
        source_root / "tools" / "analyze_pad_input_probe_log.py",
        root / "Tools" / "analyze_pad_input_probe_log.py",
    )
    (root / "Reports").mkdir(parents=True, exist_ok=True)
    shutil.copy2(
        source_root / "tools" / "verify_mission_event_lock_map.py",
        root / "Tools" / "verify_mission_event_lock_map.py",
    )
    shutil.copy2(
        source_root / "reports" / "PHASE88_MISSION_EVENT_LOCK_MAP.json",
        root / "Reports" / "PHASE88_MISSION_EVENT_LOCK_MAP.json",
    )
    shutil.copy2(
        source_root / "tools" / "mission_event_activator_audit.py",
        root / "Tools" / "mission_event_activator_audit.py",
    )
    shutil.copy2(
        source_root / "reports" / "PHASE89_MISSION_EVENT_ACTIVATOR_AUDIT.json",
        root / "Reports" / "PHASE89_MISSION_EVENT_ACTIVATOR_AUDIT.json",
    )
    shutil.copy2(
        source_root / "reports" / "PHASE90_MISSION_EVENT_REFACTOR_GRAPH.json",
        root / "Reports" / "PHASE90_MISSION_EVENT_REFACTOR_GRAPH.json",
    )
    shutil.copy2(
        source_root / "tools" / "verify_phase118_trigger_inventory.py",
        root / "Tools" / "verify_phase118_trigger_inventory.py",
    )
    for filename in (
        "PHASE118_REPORT_AR.md",
        "PHASE118_TRIGGER_CALLSITE_INVENTORY.json",
        "PHASE118_VALIDATION.json",
    ):
        shutil.copy2(source_root / "reports" / filename, root / "Reports" / filename)
    docs = root / "Docs"
    docs.mkdir(parents=True, exist_ok=True)
    shutil.copy2(
        source_root / "docs" / "phase118-trigger-callsite-inventory.md",
        docs / "PHASE118_TRIGGER_CALLSITE_INVENTORY.md",
    )
    shutil.copy2(
        source_root / "docs" / "phase122-behavioral-evidence-gate.md",
        docs / "PHASE122_BEHAVIORAL_EVIDENCE_GATE.md",
    )
    shutil.copy2(
        source_root / "docs" / "phase123-input-behavior-binding.md",
        docs / "PHASE123_INPUT_BEHAVIOR_BINDING.md",
    )
    shutil.copy2(
        source_root / "reports" / "PHASE123_REPORT_AR.md",
        root / "Reports" / "PHASE123_REPORT_AR.md",
    )
    shutil.copy2(
        source_root / "reports" / "PHASE123_VALIDATION.json",
        root / "Reports" / "PHASE123_VALIDATION.json",
    )
    shutil.copy2(
        source_root / "reports" / "PHASE128_VALIDATION.json",
        root / "Reports" / "PHASE128_VALIDATION.json",
    )
    shutil.copy2(
        source_root / "reports" / "PHASE128_REPORT_AR.md",
        root / "Reports" / "PHASE128_REPORT_AR.md",
    )
    shutil.copy2(
        source_root / "docs" / "phase128-runtime-evidence-bundle.md",
        root / "Docs" / "PHASE128_RUNTIME_EVIDENCE_BUNDLE.md",
    )
    shutil.copy2(
        source_root / "tools" / "ps3mapi" / "build_runtime_evidence_bundle.py",
        root / "Tools" / "ps3mapi" / "build_runtime_evidence_bundle.py",
    )
    shutil.copy2(
        source_root / "docs" / "phase124-camera-hud-behavior-gate.md",
        docs / "PHASE124_CAMERA_HUD_BEHAVIOR_GATE.md",
    )
    shutil.copy2(
        source_root / "reports" / "PHASE124_REPORT_AR.md",
        root / "Reports" / "PHASE124_REPORT_AR.md",
    )
    shutil.copy2(
        source_root / "reports" / "PHASE124_VALIDATION.json",
        root / "Reports" / "PHASE124_VALIDATION.json",
    )
    shutil.copy2(
        source_root / "reports" / "PHASE122_REPORT_AR.md",
        root / "Reports" / "PHASE122_REPORT_AR.md",
    )
    shutil.copy2(
        source_root / "reports" / "PHASE122_VALIDATION.json",
        root / "Reports" / "PHASE122_VALIDATION.json",
    )
    ps3mapi = root / "Tools" / "ps3mapi"
    ps3mapi.mkdir(parents=True, exist_ok=True)
    shutil.copy2(
        source_root / "tools" / "ps3mapi" / "CAMPAIGN_NATIVE_PLAYER_CAPTURE_TEMPLATE.json",
        ps3mapi / "CAMPAIGN_NATIVE_PLAYER_CAPTURE_TEMPLATE.json",
    )
    shutil.copy2(
        source_root / "tools" / "ps3mapi" / "validate_campaign_player_pair_capture.py",
        ps3mapi / "validate_campaign_player_pair_capture.py",
    )
    shutil.copy2(
        source_root / "tools" / "ps3mapi" / "build_behavior_samples.py",
        ps3mapi / "build_behavior_samples.py",
    )
    shutil.copy2(
        source_root / "tools" / "ps3mapi" / "CAMPAIGN_BEHAVIOR_MEASUREMENTS_TEMPLATE.json",
        ps3mapi / "CAMPAIGN_BEHAVIOR_MEASUREMENTS_TEMPLATE.json",
    )
    shutil.copy2(
        source_root / "docs" / "phase137-physical-ps3-capture.md",
        docs / "PHASE137_PHYSICAL_PS3_CAPTURE.md",
    )
    shutil.copy2(
        source_root / "client" / "ps3" / "probes" / "pad_probe" / "README_AR.md",
        docs / "PAD_PROBE_README_AR.md",
    )
    shutil.copy2(
        source_root / "client" / "ps3" / "probes" / "pad_input_probe" / "README_AR.md",
        docs / "PAD_INPUT_PROBE_README_AR.md",
    )
    for filename in ("PHASE137_REPORT_AR.md", "PHASE137_PLAN.json", "PHASE137_VALIDATION.json"):
        shutil.copy2(source_root / "reports" / filename, root / "Reports" / filename)
    (root / "README_AR.md").write_text(
        "# Ghosts TU 1.16 Development & Capture Kit\\n\\n"
        "This is not a playable co-op mod.\\n\\n"
        "Run Pad Probe v4 first in Campaign Offline.\\n"
        "Do not run both probes at the same time.\\n"
        "After a passing capture, run DualShock Input Probe v1 alone.\\n"
        "Then validate with analyze_pad_input_probe_log.py.\\n",
        encoding="utf-8",
    )

    files = {}
    for path in sorted(p for p in root.rglob("*") if p.is_file() and p.name != "MANIFEST.json"):
        files[str(path.relative_to(root)).replace("\\", "/")] = {
            "size_bytes": path.stat().st_size,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
    manifest = {
        "package": "test kit",
        "target": {"title_id": "BLUS31270", "app_ver": "01.16"},
        "scope": "read-only kit; not a playable co-op mod",
        "files": files,
    }
    (root / "MANIFEST.json").write_text(json.dumps(manifest), encoding="utf-8")


class CaptureKitVerifierTests(unittest.TestCase):
    def test_valid_package_passes_all_hashes_and_gsc_pins(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            write_package(root)
            errors, summary = validate_package(root)
        self.assertEqual(errors, [])
        self.assertEqual(summary["files_declared"], summary["files_verified"])
        self.assertEqual(summary["gsc_manifests_verified"], 2)
        self.assertTrue(summary["event_activator_audit_verified"])
        self.assertTrue(summary["event_refactor_graph_verified"])
        self.assertTrue(summary["phase118_trigger_inventory_verified"])
        self.assertTrue(summary["phase122_behavioral_evidence_gate_verified"])
        self.assertTrue(summary["phase123_input_behavior_binding_verified"])
        self.assertTrue(summary["phase124_camera_hud_behavior_gate_verified"])
        self.assertTrue(summary["phase137_physical_ps3_capture_gate_verified"])
        self.assertTrue(summary["runtime_analyzer_dependencies_verified"])

    def test_missing_runtime_analyzer_dependency_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            write_package(root)
            missing = root / "Tools" / "ps3mapi" / "validate_campaign_player_pair_capture.py"
            missing.unlink()
            errors, summary = validate_package(root)
        self.assertFalse(summary["runtime_analyzer_dependencies_verified"])
        self.assertTrue(any("runtime analyzer dependency missing" in error for error in errors))

    def test_missing_case_sensitive_import_shim_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            write_package(root)
            (root / "tools" / "__init__.py").unlink()
            errors, summary = validate_package(root)
        self.assertFalse(summary["runtime_analyzer_dependencies_verified"])
        self.assertTrue(any("runtime analyzer dependency missing: tools/__init__.py" == error for error in errors))

    def test_invalid_mission_event_map_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            write_package(root)
            map_path = root / "Reports" / "PHASE88_MISSION_EVENT_LOCK_MAP.json"
            event_map = json.loads(map_path.read_text(encoding="utf-8"))
            event_map["events"][4]["event_lock_id"] = 0
            map_path.write_text(json.dumps(event_map), encoding="utf-8")
            errors, _ = validate_package(root)
        self.assertTrue(any("mission event map: event_lock_id 0 reused" in error for error in errors))

    def test_invalid_mission_event_activator_audit_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            write_package(root)
            report_path = root / "Reports" / "PHASE89_MISSION_EVENT_ACTIVATOR_AUDIT.json"
            report = json.loads(report_path.read_text(encoding="utf-8"))
            report["shared_interactions"][0]["safe_to_wire_event_lock"] = True
            report_path.write_text(json.dumps(report), encoding="utf-8")
            errors, _ = validate_package(root)
        self.assertTrue(any(
            "mission event activator audit: all four current interactions must not claim an unsafe interaction is ready to wire" in error
            for error in errors
        ))

    def test_invalid_mission_event_refactor_graph_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            write_package(root)
            graph_path = root / "Reports" / "PHASE90_MISSION_EVENT_REFACTOR_GRAPH.json"
            graph = json.loads(graph_path.read_text(encoding="utf-8"))
            graph["carrier_entity_contract"]["cut_the_rope_var_0"] = "rope entity"
            graph_path.write_text(json.dumps(graph), encoding="utf-8")
            errors, _ = validate_package(root)
        self.assertTrue(any(
            "mission event refactor graph: Carrier cut_the_rope var_0 must remain the map struct" in error
            for error in errors
        ))

    def test_modified_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            write_package(root)
            (root / REQUIRED[0]).write_bytes(b"tampered")
            errors, _ = validate_package(root)
        self.assertTrue(any("size mismatch" in error or "SHA-256 mismatch" in error for error in errors))

    def test_missing_required_probe_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            write_package(root)
            (root / "PS3/ghosts_pad_input_probe.fake.sprx").unlink()
            errors, _ = validate_package(root)
        self.assertTrue(any("required package file missing" in error for error in errors))

    def test_manifest_path_traversal_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            write_package(root)
            manifest_path = root / "MANIFEST.json"
            manifest = json.loads(manifest_path.read_text())
            manifest["files"]["../outside.bin"] = {"size_bytes": 1, "sha256": "0" * 64}
            manifest_path.write_text(json.dumps(manifest))
            errors, _ = validate_package(root)
        self.assertTrue(any("unsafe manifest path" in error for error in errors))

    def test_wrong_title_or_tu_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            write_package(root)
            manifest_path = root / "MANIFEST.json"
            manifest = json.loads(manifest_path.read_text())
            manifest["target"]["app_ver"] = "01.15"
            manifest_path.write_text(json.dumps(manifest))
            errors, _ = validate_package(root)
        self.assertIn("package target must be BLUS31270 / TU 01.16", errors)

    def test_gsc_source_hash_mismatch_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            write_package(root)
            source = root / "Experimental_GSC_Not_Installed/ghc_campaign_local_session.gsc"
            source.write_text("modified", encoding="utf-8")
            errors, _ = validate_package(root)
        self.assertTrue(any("source SHA-256 mismatch" in error for error in errors))

    def test_gscbin_must_not_be_placed_in_ps3_payload_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            write_package(root)
            rogue = root / "PS3/ghc_campaign_local_session.gscbin"
            rogue.write_bytes(b"wrong location")
            errors, _ = validate_package(root)
        self.assertTrue(any("GSCBIN must remain under Experimental_GSC_Not_Installed" in error for error in errors))


    def _refresh_manifest(self, root: Path):
        manifest_path = root / "MANIFEST.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        files = {}
        for path in sorted(p for p in root.rglob("*") if p.is_file() and p.name != "MANIFEST.json"):
            files[str(path.relative_to(root)).replace("\\", "/")] = {
                "size_bytes": path.stat().st_size,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
        manifest["files"] = files
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    def test_phase118_inventory_semantic_tampering_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            write_package(root)
            path = root / "Reports" / "PHASE118_TRIGGER_CALLSITE_INVENTORY.json"
            data = json.loads(path.read_text(encoding="utf-8"))
            data["summary"]["total"] = 14
            path.write_text(json.dumps(data), encoding="utf-8")
            self._refresh_manifest(root)
            errors, _ = validate_package(root)
        self.assertTrue(any("Phase 118 trigger inventory: inventory summary total must be 15" in e for e in errors))

    def test_phase118_cannot_claim_native_player_two(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            write_package(root)
            path = root / "Reports" / "PHASE118_TRIGGER_CALLSITE_INVENTORY.json"
            data = json.loads(path.read_text(encoding="utf-8"))
            data["runtime_boundary"]["native_campaign_player_two_proven"] = True
            path.write_text(json.dumps(data), encoding="utf-8")
            self._refresh_manifest(root)
            errors, _ = validate_package(root)
        self.assertTrue(any("Phase 118 trigger inventory: inventory must not claim native Campaign Player 2 is proven" in e for e in errors))

    def test_phase118_validator_is_required_when_inventory_is_packaged(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            write_package(root)
            (root / "Tools" / "verify_phase118_trigger_inventory.py").unlink()
            errors, _ = validate_package(root)
        self.assertTrue(any("Phase 118 inventory package is incomplete" in e for e in errors))


    def test_phase122_cannot_claim_native_campaign_player_two(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            write_package(root)
            report_path = root / "Reports" / "PHASE122_VALIDATION.json"
            report = json.loads(report_path.read_text(encoding="utf-8"))
            report["runtime_boundary"]["native_campaign_player_two_proven"] = True
            report_path.write_text(json.dumps(report), encoding="utf-8")
            self._refresh_manifest(root)
            errors, _ = validate_package(root)
        self.assertIn("Phase 122 must keep native_campaign_player_two_proven false", errors)

    def test_phase122_template_must_not_ship_fabricated_behavior_samples(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            write_package(root)
            template_path = root / "Tools" / "ps3mapi" / "CAMPAIGN_NATIVE_PLAYER_CAPTURE_TEMPLATE.json"
            template = json.loads(template_path.read_text(encoding="utf-8"))
            template["behavior_samples"] = [{"controller_port": 0}]
            template_path.write_text(json.dumps(template), encoding="utf-8")
            self._refresh_manifest(root)
            errors, _ = validate_package(root)
        self.assertIn("capture template behavior_samples must be an empty list until real measurements exist", errors)


    def test_phase123_cannot_claim_a_physical_ps3_capture(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            write_package(root)
            report_path = root / "Reports" / "PHASE123_VALIDATION.json"
            report = json.loads(report_path.read_text(encoding="utf-8"))
            report["runtime_boundary"]["physical_ps3_tested"] = True
            report_path.write_text(json.dumps(report), encoding="utf-8")
            self._refresh_manifest(root)
            errors, _ = validate_package(root)
        self.assertTrue(any("Phase 123" in error and "physical PS3" in error for error in errors))


    def test_phase124_cannot_claim_native_campaign_player_two(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            write_package(root)
            report_path = root / "Reports" / "PHASE124_VALIDATION.json"
            report = json.loads(report_path.read_text(encoding="utf-8"))
            report["runtime_boundary"]["native_campaign_player_two_proven"] = True
            report_path.write_text(json.dumps(report), encoding="utf-8")
            self._refresh_manifest(root)
            errors, _ = validate_package(root)
        self.assertIn("Phase 124 must keep Campaign Player 2 at NOT_PROVEN", errors)


    def test_phase124_measurement_template_requires_camera_and_hud_fields(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            write_package(root)
            template_path = root / "Tools" / "ps3mapi" / "CAMPAIGN_BEHAVIOR_MEASUREMENTS_TEMPLATE.json"
            template = json.loads(template_path.read_text(encoding="utf-8"))
            template["measurement_fields"]["per_player"].remove("camera_origin_before")
            template_path.write_text(json.dumps(template), encoding="utf-8")
            self._refresh_manifest(root)
            errors, _ = validate_package(root)
        self.assertIn("Phase 124 measurement template is missing camera/HUD player fields", errors)

    def test_phase137_cannot_claim_a_native_campaign_player_pair(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            write_package(root)
            path = root / "Reports" / "PHASE137_PLAN.json"
            plan = json.loads(path.read_text(encoding="utf-8"))
            plan["runtime_boundary"]["native_campaign_player_two_proven"] = True
            path.write_text(json.dumps(plan), encoding="utf-8")
            self._refresh_manifest(root)
            errors, _ = validate_package(root)
        self.assertIn("Phase 137 runtime boundary must keep Campaign Player 2 and playable PKG unproven", errors)

    def test_phase137_readme_must_put_pad_probe_before_input_probe(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            write_package(root)
            readme = root / "README_AR.md"
            readme.write_text(
                "DualShock Input Probe v1 first. Then Pad Probe v4.\\n"
                "Do not run both probes at the same time.\\n"
                "not a playable co-op mod",
                encoding="utf-8",
            )
            self._refresh_manifest(root)
            errors, _ = validate_package(root)
        self.assertIn("Package README must instruct Pad Probe v4 before DualShock Input Probe v1", errors)

    def test_phase137_requires_probes_to_remain_sequential(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            write_package(root)
            path = root / "Reports" / "PHASE137_PLAN.json"
            plan = json.loads(path.read_text(encoding="utf-8"))
            plan["safety"]["never_run_pad_probes_concurrently"] = False
            path.write_text(json.dumps(plan), encoding="utf-8")
            self._refresh_manifest(root)
            errors, _ = validate_package(root)
        self.assertIn("Phase 137 safety gate must remain enabled: never_run_pad_probes_concurrently", errors)

    def test_phase137_must_not_claim_remote_hardware_verification(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            write_package(root)
            path = root / "Reports" / "PHASE137_VALIDATION.json"
            report = json.loads(path.read_text(encoding="utf-8"))
            report["operator_confirmation"]["remote_device_verification"] = True
            path.write_text(json.dumps(report), encoding="utf-8")
            self._refresh_manifest(root)
            errors, _ = validate_package(root)
        self.assertIn("Phase 137 must not claim remote verification of the physical PS3", errors)



if __name__ == "__main__":
    unittest.main()
