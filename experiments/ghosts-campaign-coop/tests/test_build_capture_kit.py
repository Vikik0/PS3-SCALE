import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from tools.build_capture_kit import PS3MAPI_FILES, build_capture_kit


def write_gsc_manifest(directory: Path, name: str, *, include_source=True):
    source = directory / f"{name}.gsc"
    binary = directory / f"{name}.gscbin"
    if include_source:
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
    (directory / f"{name}.manifest.json").write_text(json.dumps(manifest), encoding="utf-8")


def make_project(root: Path):
    source_root = Path(__file__).resolve().parents[1]
    ps3mapi = root / "tools" / "ps3mapi"
    ps3mapi.mkdir(parents=True)
    for filename in PS3MAPI_FILES:
        shutil.copy2(source_root / "tools" / "ps3mapi" / filename, ps3mapi / filename)
    for filename in (
        "compare_pad_probe_logs.py",
        "analyze_pad_probe_log.py",
        "analyze_pad_input_probe_log.py",
        "compare_pad_input_probe_logs.py",
        "verify_capture_kit.py",
        "verify_mission_event_lock_map.py",
        "mission_event_activator_audit.py",
        "verify_phase118_trigger_inventory.py",
        "verify_phase130_mission_migration_plan.py",
        "verify_phase131_player_state_ownership.py",
        "verify_phase132_event_lock_lifecycle.py",
        "verify_phase133_event_lock_helper_contract.py",
        "verify_phase134_resource_table_implementation.py",
        "verify_phase135_native_pair_binding_contract.py",
        "verify_phase136_rebind_progress_persistence.py",
        "compare_ppu_function_inventories.py",
        "compare_splitscreen_builtin_xrefs.py",
        "ps3_elf_inspect.py",
        "run_ghidra_ppu_inventory.py",
    ):
        shutil.copy2(source_root / "tools" / filename, root / "tools" / filename)
    ghidra = root / "tools" / "ghidra"
    ghidra.mkdir()
    for filename in (
        "ExportGhostsPpuFunctionInventory.java",
        "FindGhostsSplitScreenBuiltins.java",
        "SeedGhostsOpdFunctions.java",
    ):
        shutil.copy2(source_root / "tools" / "ghidra" / filename, ghidra / filename)

    reports = root / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    for filename in (
        "PHASE112_REPORT_AR.md",
        "PHASE112_VALIDATION.json",
        "PHASE113_REPORT_AR.md",
        "PHASE113_VALIDATION.json",
        "PHASE114_REPORT_AR.md",
        "PHASE114_VALIDATION.json",
        "PHASE115_REPORT_AR.md",
        "PHASE115_VALIDATION.json",
        "PHASE117_REPORT_AR.md",
        "PHASE117_VALIDATION.json",
        "PHASE119_REPORT_AR.md",
        "PHASE119_VALIDATION.json",
        "PHASE120_REPORT_AR.md",
        "PHASE120_VALIDATION.json",
        "PHASE121_REPORT_AR.md",
        "PHASE121_VALIDATION.json",
        "PHASE122_REPORT_AR.md",
        "PHASE122_VALIDATION.json",
        "PHASE123_REPORT_AR.md",
        "PHASE123_VALIDATION.json",
        "PHASE124_REPORT_AR.md",
        "PHASE124_VALIDATION.json",
        "PHASE125_REPORT_AR.md",
        "PHASE125_SHARED_RESOURCE_MAP.json",
        "PHASE125_VALIDATION.json",
        "PHASE126_REPORT_AR.md",
        "PHASE126_VALIDATION.json",
        "PHASE127_REPORT_AR.md",
        "PHASE127_VALIDATION.json",
        "PHASE128_REPORT_AR.md",
        "PHASE128_VALIDATION.json",
        "PHASE129_REPORT_AR.md",
        "PHASE129_VALIDATION.json",
        "PHASE130_REPORT_AR.md",
        "PHASE130_MISSION_HANDLER_MIGRATION_PLAN.json",
        "PHASE130_VALIDATION.json",
        "PHASE131_REPORT_AR.md",
        "PHASE131_PLAYER_STATE_OWNERSHIP_PLAN.json",
        "PHASE131_VALIDATION.json",
        "PHASE132_REPORT_AR.md",
        "PHASE132_EVENT_LOCK_LIFECYCLE_PLAN.json",
        "PHASE132_VALIDATION.json",
        "PHASE133_REPORT_AR.md",
        "PHASE133_EVENT_LOCK_HELPER_CONTRACT_PLAN.json",
        "PHASE133_VALIDATION.json",
        "PHASE134_REPORT_AR.md",
        "PHASE134_RESOURCE_TABLE_IMPLEMENTATION_PLAN.json",
        "PHASE134_VALIDATION.json",
        "PHASE135_REPORT_AR.md",
        "PHASE135_NATIVE_PAIR_BINDING_PLAN.json",
        "PHASE135_VALIDATION.json",
        "PHASE136_REPORT_AR.md",
        "PHASE136_REBIND_PROGRESS_PERSISTENCE_PLAN.json",
        "PHASE136_VALIDATION.json",
        "PHASE137_REPORT_AR.md",
        "PHASE137_PLAN.json",
        "PHASE137_VALIDATION.json",
        "PHASE129_REPORT_AR.md",
        "PHASE129_VALIDATION.json",
    ):
        shutil.copy2(source_root / "reports" / filename, reports / filename)
    docs = root / "docs"
    docs.mkdir(parents=True, exist_ok=True)
    for filename in (
        "phase116-ps3-runtime-capture-quickstart-ar.md",
        "phase118-trigger-callsite-inventory.md",
        "phase119-inventory-validation-gate.md",
        "phase120-player-pair-capture-validator-hardening.md",
        "phase121-cross-platform-kit-import-shim.md",
        "phase122-behavioral-evidence-gate.md",
        "phase123-input-behavior-binding.md",
        "phase124-camera-hud-behavior-gate.md",
        "phase128-runtime-evidence-bundle.md",
        "phase129-runtime-evidence-bundle-verifier.md",
        "phase130-mission-handler-migration-plan.md",
        "phase131-player-state-ownership-matrix.md",
        "phase132-event-lock-lease-lifecycle.md",
        "phase133-event-lock-helper-contract-audit.md",
        "phase134-gsc-resource-table-audit.md",
        "phase135-native-pair-binding-contract.md",
        "phase136-rebind-progress-persistence.md",
        "phase137-physical-ps3-capture.md",
        "phase129-runtime-evidence-bundle-verifier.md",
    ):
        shutil.copy2(source_root / "docs" / filename, docs / filename)
    for filename in (
        "PHASE118_REPORT_AR.md",
        "PHASE118_TRIGGER_CALLSITE_INVENTORY.json",
        "PHASE118_VALIDATION.json",
        "PHASE85_EVENT_LOCK_API.json",
        "PHASE88_MISSION_EVENT_LOCK_MAP.json",
        "PHASE89_MISSION_EVENT_ACTIVATOR_AUDIT.json",
        "PHASE89_REPORT_AR.md",
        "PHASE90_MISSION_EVENT_REFACTOR_GRAPH.json",
        "PHASE90_REPORT_AR.md",
    ):
        shutil.copy2(source_root / "reports" / filename, reports / filename)

    gsc = root / "client" / "ps3" / "gsc"
    gsc.mkdir(parents=True)
    (gsc / "ghc_campaign_player_registry.gsc").write_text(
        "ghc_campaign_player_registry_init() { return 1; }\\n", encoding="utf-8"
    )



def make_artifacts(root: Path, project: Path):
    dirs = {name: root / name for name in ("pad-probe", "input-probe", "bootstrap", "session", "registry")}
    for path in dirs.values():
        path.mkdir(parents=True)

    for filename in ("ghosts_campaign_pad_probe.prx", "ghosts_campaign_pad_probe.fake.sprx", "ghosts_campaign_pad_probe.elf"):
        target = dirs["pad-probe"] / "build" / filename
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(filename.encode())
    source_root = Path(__file__).resolve().parents[1]
    shutil.copy2(
        source_root / "client" / "ps3" / "probes" / "pad_probe" / "README_AR.md",
        dirs["pad-probe"] / "README_AR.md",
    )
    modes = dirs["pad-probe"] / "mode_files"
    modes.mkdir()
    (modes / "ghosts_probe_mode_CAMPAIGN.txt").write_text("CAMPAIGN\n", encoding="utf-8")
    (modes / "ghosts_probe_mode_MULTIPLAYER.txt").write_text("MULTIPLAYER\n", encoding="utf-8")

    for filename in ("ghosts_pad_input_probe.prx", "ghosts_pad_input_probe.fake.sprx", "ghosts_pad_input_probe.elf"):
        target = dirs["input-probe"] / "build" / filename
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(filename.encode())
    shutil.copy2(
        source_root / "client" / "ps3" / "probes" / "pad_input_probe" / "README_AR.md",
        dirs["input-probe"] / "README_AR.md",
    )

    for filename in ("ghosts_coop.prx", "ghosts_coop.fake.sprx", "ghosts_coop.elf", "libghosts_coop_stub.a"):
        target = dirs["bootstrap"] / "build" / filename
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(filename.encode())

    session = dirs["session"]
    write_gsc_manifest(session, "ghc_campaign_local_session")

    registry = dirs["registry"]
    (registry / "ghc_campaign_player_registry.gscbin").write_bytes(b"registry-compiled")
    # The source lives in the checked-out project; pin its exact bytes here.
    source = project / "client" / "ps3" / "gsc" / "ghc_campaign_player_registry.gsc"
    manifest = {
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "compiled_gscbin_sha256": hashlib.sha256((registry / "ghc_campaign_player_registry.gscbin").read_bytes()).hexdigest(),
        "compiled_gscbin_bytes": (registry / "ghc_campaign_player_registry.gscbin").stat().st_size,
        "status": "compiled but not injected or runtime-tested",
    }
    (registry / "ghc_campaign_player_registry.manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return dirs


class CaptureKitBuilderTests(unittest.TestCase):
    def test_builds_and_validates_a_reproducible_kit_from_ci_artifacts(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            project = root / "project"
            artifacts = root / "artifacts"
            project.mkdir()
            artifacts.mkdir()
            make_project(project)
            make_artifacts(artifacts, project)
            output = root / "out" / "capture-kit.zip"

            result = build_capture_kit(project, artifacts, output, {"run_id": "test-run"})

            self.assertTrue(output.is_file())
            self.assertGreater(result["files_verified"], 0)
            self.assertEqual(result["sha256"], hashlib.sha256(output.read_bytes()).hexdigest())
            with zipfile.ZipFile(output) as archive:
                names = archive.namelist()
                self.assertTrue(any(name.endswith("/PS3/ghosts_coop/ghosts_coop.fake.sprx") for name in names))
                self.assertTrue(any(name.endswith("/PS3/ghosts_pad_input_probe.fake.sprx") for name in names))
                self.assertTrue(any(name.endswith("/Experimental_GSC_Not_Installed/ghc_campaign_local_session.gscbin") for name in names))
                self.assertFalse(any(name.startswith("Ghosts_TU116_Development_Capture_Kit/PS3/") and name.endswith(".gscbin") for name in names))
                self.assertTrue(any(name.endswith("/Tools/mission_event_activator_audit.py") for name in names))
                self.assertTrue(any(name.endswith("/Tools/verify_phase118_trigger_inventory.py") for name in names))
                self.assertTrue(any(name.endswith("/Tools/ps3mapi/validate_campaign_player_pair_capture.py") for name in names))
                self.assertTrue(any(name.endswith("/Tools/ps3mapi/campaign_capture_binding.py") for name in names))
                self.assertTrue(any(name.endswith("/Tools/ps3mapi/CAMPAIGN_NATIVE_PLAYER_CAPTURE_TEMPLATE.json") for name in names))
                self.assertTrue(any(name.endswith("/Tools/ps3mapi/analyze_tu116_runtime_capture.py") for name in names))
                self.assertTrue(any(name.endswith("/tools/__init__.py") for name in names))
                self.assertTrue(any(name.endswith("/Tools/run_ghidra_ppu_inventory.py") for name in names))
                self.assertTrue(any(name.endswith("/Tools/ghidra/ExportGhostsPpuFunctionInventory.java") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE89_MISSION_EVENT_ACTIVATOR_AUDIT.json") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE90_MISSION_EVENT_REFACTOR_GRAPH.json") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE117_REPORT_AR.md") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE117_VALIDATION.json") for name in names))
                self.assertTrue(any(name.endswith("/Docs/PS3_RUNTIME_CAPTURE_QUICKSTART_AR.md") for name in names))
                self.assertTrue(any(name.endswith("/Docs/PHASE118_TRIGGER_CALLSITE_INVENTORY.md") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE118_TRIGGER_CALLSITE_INVENTORY.json") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE119_REPORT_AR.md") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE119_VALIDATION.json") for name in names))
                self.assertTrue(any(name.endswith("/Docs/PHASE119_INVENTORY_VALIDATION_GATE.md") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE120_REPORT_AR.md") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE120_VALIDATION.json") for name in names))
                self.assertTrue(any(name.endswith("/Docs/PHASE120_PLAYER_PAIR_CAPTURE_VALIDATOR_HARDENING.md") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE121_REPORT_AR.md") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE121_VALIDATION.json") for name in names))
                self.assertTrue(any(name.endswith("/Docs/PHASE121_CROSS_PLATFORM_KIT_IMPORT_SHIM.md") for name in names))
                self.assertTrue(any(name.endswith("/Docs/PHASE122_BEHAVIORAL_EVIDENCE_GATE.md") for name in names))
                self.assertTrue(any(name.endswith("/Docs/PHASE123_INPUT_BEHAVIOR_BINDING.md") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE123_REPORT_AR.md") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE123_VALIDATION.json") for name in names))
                self.assertTrue(any(name.endswith("/Docs/PHASE124_CAMERA_HUD_BEHAVIOR_GATE.md") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE124_REPORT_AR.md") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE124_VALIDATION.json") for name in names))
                self.assertTrue(any(name.endswith("/Docs/PHASE128_RUNTIME_EVIDENCE_BUNDLE.md") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE128_REPORT_AR.md") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE128_VALIDATION.json") for name in names))
                self.assertTrue(any(name.endswith("/Tools/ps3mapi/build_runtime_evidence_bundle.py") for name in names))
                self.assertTrue(any(name.endswith("/Docs/PHASE129_RUNTIME_EVIDENCE_BUNDLE_VERIFIER.md") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE129_REPORT_AR.md") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE129_VALIDATION.json") for name in names))
                self.assertTrue(any(name.endswith("/Tools/ps3mapi/verify_runtime_evidence_bundle.py") for name in names))
                self.assertTrue(any(name.endswith("/Docs/PHASE130_MISSION_HANDLER_MIGRATION_PLAN.md") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE130_REPORT_AR.md") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE130_MISSION_HANDLER_MIGRATION_PLAN.json") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE130_VALIDATION.json") for name in names))
                self.assertTrue(any(name.endswith("/Tools/verify_phase130_mission_migration_plan.py") for name in names))
                self.assertTrue(any(name.endswith("/Docs/PHASE131_PLAYER_STATE_OWNERSHIP_MATRIX.md") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE131_REPORT_AR.md") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE131_PLAYER_STATE_OWNERSHIP_PLAN.json") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE131_VALIDATION.json") for name in names))
                self.assertTrue(any(name.endswith("/Tools/verify_phase131_player_state_ownership.py") for name in names))
                self.assertTrue(any(name.endswith("/Docs/PHASE132_EVENT_LOCK_LEASE_LIFECYCLE.md") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE132_REPORT_AR.md") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE132_EVENT_LOCK_LIFECYCLE_PLAN.json") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE132_VALIDATION.json") for name in names))
                self.assertTrue(any(name.endswith("/Tools/verify_phase132_event_lock_lifecycle.py") for name in names))
                self.assertTrue(any(name.endswith("/Docs/PHASE133_EVENT_LOCK_HELPER_CONTRACT_AUDIT.md") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE133_REPORT_AR.md") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE133_EVENT_LOCK_HELPER_CONTRACT_PLAN.json") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE133_VALIDATION.json") for name in names))
                self.assertTrue(any(name.endswith("/Tools/verify_phase133_event_lock_helper_contract.py") for name in names))
                self.assertTrue(any(name.endswith("/Docs/PHASE134_GSC_RESOURCE_TABLE_AUDIT.md") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE134_REPORT_AR.md") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE134_RESOURCE_TABLE_IMPLEMENTATION_PLAN.json") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE134_VALIDATION.json") for name in names))
                self.assertTrue(any(name.endswith("/Tools/verify_phase134_resource_table_implementation.py") for name in names))
                self.assertTrue(any(name.endswith("/Docs/PHASE135_NATIVE_PAIR_BINDING_CONTRACT.md") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE135_REPORT_AR.md") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE135_NATIVE_PAIR_BINDING_PLAN.json") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE135_VALIDATION.json") for name in names))
                self.assertTrue(any(name.endswith("/Tools/verify_phase135_native_pair_binding_contract.py") for name in names))
                self.assertTrue(any(name.endswith("/Docs/PHASE136_REBIND_PROGRESS_PERSISTENCE.md") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE136_REPORT_AR.md") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE136_REBIND_PROGRESS_PERSISTENCE_PLAN.json") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE136_VALIDATION.json") for name in names))
                self.assertTrue(any(name.endswith("/Tools/verify_phase136_rebind_progress_persistence.py") for name in names))
                self.assertTrue(any(name.endswith("/Tools/analyze_pad_probe_log.py") for name in names))
                self.assertTrue(any(name.endswith("/Tools/analyze_pad_input_probe_log.py") for name in names))
                self.assertTrue(any(name.endswith("/Docs/PHASE137_PHYSICAL_PS3_CAPTURE.md") for name in names))
                self.assertTrue(any(name.endswith("/Docs/PAD_PROBE_README_AR.md") for name in names))
                self.assertTrue(any(name.endswith("/Docs/PAD_INPUT_PROBE_README_AR.md") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE137_REPORT_AR.md") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE137_PLAN.json") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE137_VALIDATION.json") for name in names))
                readme = archive.read("Ghosts_TU116_Development_Capture_Kit/README_AR.md").decode("utf-8")
                self.assertLess(readme.index("Pad Probe v4"), readme.index("DualShock Input Probe v1"))
                self.assertIn("Do not run both probes at the same time", readme)
                self.assertLess(readme.index("DualShock Input Probe v1"), readme.index("analyze_pad_input_probe_log.py"))
                self.assertTrue(any(name.endswith("/Docs/PHASE134_GSC_RESOURCE_TABLE_AUDIT.md") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE134_REPORT_AR.md") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE134_RESOURCE_TABLE_IMPLEMENTATION_PLAN.json") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE134_VALIDATION.json") for name in names))
                self.assertTrue(any(name.endswith("/Tools/ps3mapi/build_behavior_samples.py") for name in names))
                self.assertTrue(any(name.endswith("/Tools/ps3mapi/CAMPAIGN_BEHAVIOR_MEASUREMENTS_TEMPLATE.json") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE122_REPORT_AR.md") for name in names))
                self.assertTrue(any(name.endswith("/Reports/PHASE122_VALIDATION.json") for name in names))
                self.assertEqual(sum(name.endswith("/Docs/PS3_RUNTIME_CAPTURE_QUICKSTART_AR.md") for name in names), 1)

            with tempfile.TemporaryDirectory() as extracted:
                with zipfile.ZipFile(output) as archive:
                    archive.extractall(extracted)
                package_root = Path(extracted) / "Ghosts_TU116_Development_Capture_Kit"
                smoke = subprocess.run(
                    [
                        sys.executable,
                        str(package_root / "Tools" / "ps3mapi" / "analyze_tu116_runtime_capture.py"),
                        "--help",
                    ],
                    cwd=package_root,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(smoke.returncode, 0, smoke.stderr)

                bundle_smoke = subprocess.run(
                    [
                        sys.executable,
                        str(package_root / "Tools" / "ps3mapi" / "build_runtime_evidence_bundle.py"),
                        "--help",
                    ],
                    cwd=package_root,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(bundle_smoke.returncode, 0, bundle_smoke.stderr)

                verify_bundle_smoke = subprocess.run(
                    [
                        sys.executable,
                        str(package_root / "Tools" / "ps3mapi" / "verify_runtime_evidence_bundle.py"),
                        "--help",
                    ],
                    cwd=package_root,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(verify_bundle_smoke.returncode, 0, verify_bundle_smoke.stderr)

                migration_plan_smoke = subprocess.run(
                    [
                        sys.executable,
                        str(package_root / "Tools" / "verify_phase130_mission_migration_plan.py"),
                        "--help",
                    ],
                    cwd=package_root,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(migration_plan_smoke.returncode, 0, migration_plan_smoke.stderr)

                ownership_smoke = subprocess.run(
                    [
                        sys.executable,
                        str(package_root / "Tools" / "verify_phase131_player_state_ownership.py"),
                        "--help",
                    ],
                    cwd=package_root,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(ownership_smoke.returncode, 0, ownership_smoke.stderr)

                lifecycle_smoke = subprocess.run(
                    [
                        sys.executable,
                        str(package_root / "Tools" / "verify_phase132_event_lock_lifecycle.py"),
                        "--help",
                    ],
                    cwd=package_root,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(lifecycle_smoke.returncode, 0, lifecycle_smoke.stderr)

                helper_contract_smoke = subprocess.run(
                    [
                        sys.executable,
                        str(package_root / "Tools" / "verify_phase133_event_lock_helper_contract.py"),
                        "--help",
                    ],
                    cwd=package_root,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(helper_contract_smoke.returncode, 0, helper_contract_smoke.stderr)

                resource_table_smoke = subprocess.run(
                    [
                        sys.executable,
                        str(package_root / "Tools" / "verify_phase134_resource_table_implementation.py"),
                        "--help",
                    ],
                    cwd=package_root,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(resource_table_smoke.returncode, 0, resource_table_smoke.stderr)

                native_pair_smoke = subprocess.run(
                    [
                        sys.executable,
                        str(package_root / "Tools" / "verify_phase135_native_pair_binding_contract.py"),
                        "--help",
                    ],
                    cwd=package_root,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(native_pair_smoke.returncode, 0, native_pair_smoke.stderr)

                pad_probe_analyzer_smoke = subprocess.run(
                    [
                        sys.executable,
                        str(package_root / "Tools" / "analyze_pad_probe_log.py"),
                        "--help",
                    ],
                    cwd=package_root,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(pad_probe_analyzer_smoke.returncode, 0, pad_probe_analyzer_smoke.stderr)

                pad_input_analyzer_smoke = subprocess.run(
                    [
                        sys.executable,
                        str(package_root / "Tools" / "analyze_pad_input_probe_log.py"),
                        "--help",
                    ],
                    cwd=package_root,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(pad_input_analyzer_smoke.returncode, 0, pad_input_analyzer_smoke.stderr)

                rebind_persistence_smoke = subprocess.run(
                    [
                        sys.executable,
                        str(package_root / "Tools" / "verify_phase136_rebind_progress_persistence.py"),
                        "--help",
                    ],
                    cwd=package_root,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(rebind_persistence_smoke.returncode, 0, rebind_persistence_smoke.stderr)

    def test_missing_ci_artifact_payload_fails_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            project = root / "project"
            artifacts = root / "artifacts"
            project.mkdir()
            artifacts.mkdir()
            make_project(project)
            make_artifacts(artifacts, project)
            (artifacts / "input-probe" / "build" / "ghosts_pad_input_probe.fake.sprx").unlink()

            with self.assertRaises(FileNotFoundError):
                build_capture_kit(project, artifacts, root / "out.zip")


if __name__ == "__main__":
    unittest.main()
