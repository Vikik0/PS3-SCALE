#!/usr/bin/env python3
"""Verify a Ghosts TU1.16 capture/development kit against its SHA-256 manifest."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path, PurePosixPath

REQUIRED_FILES = (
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
    "Tools/ps3mapi/build_runtime_evidence_bundle.py",
    "Tools/ps3mapi/CAMPAIGN_BEHAVIOR_MEASUREMENTS_TEMPLATE.json",
    "Docs/PHASE124_CAMERA_HUD_BEHAVIOR_GATE.md",
    "Reports/PHASE124_REPORT_AR.md",
    "Reports/PHASE124_VALIDATION.json",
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

RUNTIME_ANALYZER_REQUIRED_FILES = (
    "tools/__init__.py",
    "Tools/compare_pad_probe_logs.py",
    "Tools/analyze_pad_probe_log.py",
    "Tools/analyze_pad_input_probe_log.py",
    "Tools/compare_pad_input_probe_logs.py",
    "Tools/compare_ppu_function_inventories.py",
    "Tools/compare_splitscreen_builtin_xrefs.py",
    "Tools/ps3_elf_inspect.py",
    "Tools/run_ghidra_ppu_inventory.py",
    "Tools/ps3mapi/SELF_MEMORY_MAP_TU116.json",
    "Tools/ps3mapi/TU116_EXECUTABLE_MANIFEST.json",
    "Tools/ps3mapi/analyze_tu116_runtime_capture.py",
    "Tools/ps3mapi/campaign_capture_binding.py",
    "Tools/ps3mapi/validate_campaign_player_pair_capture.py",
    "Tools/ps3mapi/CAMPAIGN_NATIVE_PLAYER_CAPTURE_TEMPLATE.json",
    "Tools/ps3mapi/build_behavior_samples.py",
    "Tools/ps3mapi/build_runtime_evidence_bundle.py",
    "Tools/ps3mapi/verify_runtime_evidence_bundle.py",
    "Tools/verify_phase130_mission_migration_plan.py",
    "Tools/verify_phase131_player_state_ownership.py",
    "Tools/verify_phase132_event_lock_lifecycle.py",
    "Tools/verify_phase133_event_lock_helper_contract.py",
    "Tools/verify_phase134_resource_table_implementation.py",
    "Tools/verify_phase135_native_pair_binding_contract.py",
    "Tools/verify_phase136_rebind_progress_persistence.py",
    "Tools/ps3mapi/CAMPAIGN_BEHAVIOR_MEASUREMENTS_TEMPLATE.json",
    "Tools/ps3mapi/compare_runtime_strings.py",
    "Tools/ps3mapi/diff_runtime_elfs.py",
    "Tools/ps3mapi/reconstruct_elf_from_ps3mapi_dumps.py",
    "Tools/ps3mapi/scan_runtime_strings.py",
    "Tools/ps3mapi/verify_capture_metadata.py",
    "Tools/ps3mapi/verify_tu116_dump.py",
    "Tools/ghidra/ExportGhostsPpuFunctionInventory.java",
    "Tools/ghidra/FindGhostsSplitScreenBuiltins.java",
    "Tools/ghidra/SeedGhostsOpdFunctions.java",
)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_path(root: Path, relative: str) -> Path:
    pure = PurePosixPath(relative)
    if pure.is_absolute() or not pure.parts or any(part in ("", ".", "..") for part in pure.parts):
        raise ValueError(f"unsafe manifest path: {relative!r}")
    candidate = root.joinpath(*pure.parts)
    try:
        candidate.resolve().relative_to(root.resolve())
    except ValueError as exc:
        raise ValueError(f"manifest path escapes package root: {relative!r}") from exc
    return candidate


def _validate_gsc_manifest(root: Path, name: str) -> list[str]:
    base = Path("Experimental_GSC_Not_Installed")
    manifest_path = root / base / f"{name}.manifest.json"
    source_path = root / base / f"{name}.gsc"
    binary_path = root / base / f"{name}.gscbin"
    errors: list[str] = []

    if not manifest_path.is_file():
        return [f"missing GSC manifest: {manifest_path.relative_to(root)}"]
    if not source_path.is_file():
        errors.append(f"missing GSC source: {source_path.relative_to(root)}")
    if not binary_path.is_file():
        errors.append(f"missing GSCBIN: {binary_path.relative_to(root)}")
    if errors:
        return errors

    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"invalid GSC manifest {manifest_path.name}: {exc}"]

    if data.get("source_sha256") != _sha256(source_path):
        errors.append(f"{name}: source SHA-256 mismatch")
    if data.get("compiled_gscbin_sha256") != _sha256(binary_path):
        errors.append(f"{name}: compiled GSCBIN SHA-256 mismatch")
    if data.get("compiled_gscbin_bytes") != binary_path.stat().st_size:
        errors.append(f"{name}: compiled GSCBIN size mismatch")
    if "not injected or runtime-tested" not in data.get("status", "").lower():
        errors.append(f"{name}: manifest must state that the GSC is not injected/runtime-tested")
    return errors


def _validate_event_lock_map(root: Path) -> list[str]:
    map_path = root / "Reports" / "PHASE88_MISSION_EVENT_LOCK_MAP.json"
    tool_path = root / "Tools" / "verify_mission_event_lock_map.py"
    if not map_path.exists() and not tool_path.exists():
        return []
    if not map_path.is_file() or not tool_path.is_file():
        return ["mission event map and validator must both be present"]

    source_path = root / "Experimental_GSC_Not_Installed" / "ghc_campaign_local_session.gsc"
    if not source_path.is_file():
        return ["mission event map requires the Local Session GSC source"]

    try:
        data = json.loads(map_path.read_text(encoding="utf-8"))
        spec = importlib.util.spec_from_file_location("ghosts_event_map_validator", tool_path)
        if spec is None or spec.loader is None:
            return ["unable to load mission event map validator"]
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        errors = module.validate_map(data, source_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, AttributeError) as exc:
        return [f"mission event map validation failed to run: {exc}"]
    return [f"mission event map: {error}" for error in errors]



def _validate_event_activator_audit(root: Path) -> list[str]:
    report_path = root / "Reports" / "PHASE89_MISSION_EVENT_ACTIVATOR_AUDIT.json"
    tool_path = root / "Tools" / "mission_event_activator_audit.py"
    if not report_path.exists() and not tool_path.exists():
        return []
    if not report_path.is_file() or not tool_path.is_file():
        return ["mission event activator audit report and validator must both be present"]

    try:
        data = json.loads(report_path.read_text(encoding="utf-8"))
        spec = importlib.util.spec_from_file_location("ghosts_event_activator_audit", tool_path)
        if spec is None or spec.loader is None:
            return ["unable to load mission event activator audit validator"]
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        errors = module.validate_report(data)
    except (OSError, json.JSONDecodeError, AttributeError) as exc:
        return [f"mission event activator audit validation failed to run: {exc}"]
    return [f"mission event activator audit: {error}" for error in errors]




def _validate_event_refactor_graph(root: Path) -> list[str]:
    report_path = root / "Reports" / "PHASE90_MISSION_EVENT_REFACTOR_GRAPH.json"
    tool_path = root / "Tools" / "mission_event_activator_audit.py"
    if not report_path.exists() and not tool_path.exists():
        return []
    if not report_path.is_file() or not tool_path.is_file():
        return ["mission event refactor graph and validator must both be present"]

    try:
        data = json.loads(report_path.read_text(encoding="utf-8"))
        spec = importlib.util.spec_from_file_location("ghosts_event_refactor_graph", tool_path)
        if spec is None or spec.loader is None:
            return ["unable to load mission event refactor graph validator"]
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        errors = module.validate_dependency_graph(data)
    except (OSError, json.JSONDecodeError, AttributeError, TypeError, ValueError) as exc:
        return [f"mission event refactor graph validation failed to run: {exc}"]
    return [f"mission event refactor graph: {error}" for error in errors]




def _validate_phase118_inventory(root: Path) -> list[str]:
    inventory_path = root / "Reports" / "PHASE118_TRIGGER_CALLSITE_INVENTORY.json"
    validation_path = root / "Reports" / "PHASE118_VALIDATION.json"
    report_path = root / "Reports" / "PHASE118_REPORT_AR.md"
    tool_path = root / "Tools" / "verify_phase118_trigger_inventory.py"
    doc_path = root / "Docs" / "PHASE118_TRIGGER_CALLSITE_INVENTORY.md"
    paths = (inventory_path, validation_path, report_path, tool_path, doc_path)
    if not any(path.exists() for path in paths):
        return []
    missing = [str(path.relative_to(root)) for path in paths if not path.is_file()]
    if missing:
        return ["Phase 118 inventory package is incomplete: " + ", ".join(missing)]
    try:
        spec = importlib.util.spec_from_file_location("ghosts_phase118_inventory_validator", tool_path)
        if spec is None or spec.loader is None:
            return ["unable to load Phase 118 inventory validator"]
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        errors = module.validate_files(inventory_path, validation_path, report_path)
    except (OSError, AttributeError, TypeError, ValueError) as exc:
        return [f"Phase 118 inventory validation failed to run: {exc}"]
    return [f"Phase 118 trigger inventory: {error}" for error in errors]



def _validate_phase122_behavior_gate(root: Path) -> list[str]:
    report_path = root / "Reports" / "PHASE122_VALIDATION.json"
    doc_path = root / "Docs" / "PHASE122_BEHAVIORAL_EVIDENCE_GATE.md"
    template_path = root / "Tools" / "ps3mapi" / "CAMPAIGN_NATIVE_PLAYER_CAPTURE_TEMPLATE.json"
    validator_path = root / "Tools" / "ps3mapi" / "validate_campaign_player_pair_capture.py"
    paths = (report_path, doc_path, template_path, validator_path)
    if not any(path.exists() for path in paths):
        return []
    missing = [str(path.relative_to(root)) for path in paths if not path.is_file()]
    if missing:
        return ["Phase 122 behavioral gate package is incomplete: " + ", ".join(missing)]

    errors = []
    try:
        report = json.loads(report_path.read_text(encoding="utf-8"))
        template = json.loads(template_path.read_text(encoding="utf-8"))
        doc = doc_path.read_text(encoding="utf-8")
        validator = validator_path.read_text(encoding="utf-8")
    except (OSError, json.JSONDecodeError) as exc:
        return [f"Phase 122 behavioral gate could not be read: {exc}"]

    if report.get("phase") != 122 or report.get("status") != "CI_PASS":
        errors.append("Phase 122 report must identify phase 122 with CI_PASS status")
    checks = report.get("checks", {})
    required_checks = (
        "structural_and_behavioral_evidence_separated",
        "both_controller_ports_require_isolation_samples",
        "controlled_player_movement_required",
        "other_player_stationary_required",
        "camera_hud_owner_and_local_client_fields_checked",
        "viewports_must_be_non_overlapping",
        "behavior_evidence_source_marked_unauthenticated",
        "native_campaign_player_two_never_auto_proven",
        "regression_tests_passed",
    )
    for key in required_checks:
        if checks.get(key) is not True:
            errors.append(f"Phase 122 report check must be true: {key}")

    boundary = report.get("runtime_boundary", {})
    if boundary.get("physical_ps3_tested") is not False:
        errors.append("Phase 122 must not claim a physical PS3 test")
    if boundary.get("player_two") != "NOT_PROVEN":
        errors.append("Phase 122 must keep Player 2 at NOT_PROVEN")
    if boundary.get("native_campaign_player_two_proven") is not False:
        errors.append("Phase 122 must keep native_campaign_player_two_proven false")
    if boundary.get("independent_camera_hud_behavior_proven") is not False:
        errors.append("Phase 122 must keep independent camera/HUD behavior unproven")

    if not isinstance(template.get("behavior_samples"), list) or template["behavior_samples"]:
        errors.append("capture template behavior_samples must be an empty list until real measurements exist")
    if '"native_campaign_player_two_proven": False' not in validator or "behavior_samples" not in validator:
        errors.append("packaged player-pair validator is missing the Phase 122 fail-closed behavior gate")
    if "NOT_PROVEN" not in doc or "authenticated" not in doc.lower():
        errors.append("Phase 122 documentation must state the NOT_PROVEN and unauthenticated evidence boundary")

    ci = report.get("ci", {})
    if not isinstance(ci.get("workflow_run"), int) or ci.get("python_tests_passed", 0) < 637:
        errors.append("Phase 122 report must record the passing CI run and Python regression count")
    return errors




def _validate_phase123_boundary(root: Path) -> list[str]:
    report_path = root / "Reports" / "PHASE123_VALIDATION.json"
    doc_path = root / "Docs" / "PHASE123_INPUT_BEHAVIOR_BINDING.md"
    template_path = root / "Tools" / "ps3mapi" / "CAMPAIGN_BEHAVIOR_MEASUREMENTS_TEMPLATE.json"
    if not any(path.exists() for path in (report_path, doc_path, template_path)):
        return []
    paths = (report_path, doc_path, template_path)
    missing = [str(path.relative_to(root)) for path in paths if not path.is_file()]
    if missing:
        return ["Phase 123 package is incomplete: " + ", ".join(missing)]
    try:
        report = json.loads(report_path.read_text(encoding="utf-8"))
        template = json.loads(template_path.read_text(encoding="utf-8"))
        doc = doc_path.read_text(encoding="utf-8")
    except (OSError, json.JSONDecodeError) as exc:
        return [f"Phase 123 package could not be read: {exc}"]
    errors = []
    if report.get("phase") != 123 or report.get("status") != "IMPLEMENTED":
        errors.append("Phase 123 report must identify the implemented phase")
    boundary = report.get("runtime_boundary", {})
    if boundary.get("physical_ps3_tested") is not False:
        errors.append("Phase 123 must not claim a physical PS3 test")
    if boundary.get("native_campaign_player_two_proven") is not False or boundary.get("player_two") != "NOT_PROVEN":
        errors.append("Phase 123 must keep Campaign Player 2 at NOT_PROVEN")
    if template.get("schema_version") != 1 or template.get("mode") != "CAMPAIGN" or template.get("sample_period_ms") != 1000:
        errors.append("Phase 123 measurement template schema/mode/sample period is invalid")
    if template.get("measurements") != []:
        errors.append("Phase 123 measurement template must remain empty until real runtime measurements exist")
    if "NOT_PROVEN" not in doc or "unauthenticated" not in doc.lower():
        errors.append("Phase 123 document must preserve the NOT_PROVEN and unauthenticated evidence boundary")
    return errors




def _validate_phase124_camera_hud_gate(root: Path) -> list[str]:
    report_path = root / "Reports" / "PHASE124_VALIDATION.json"
    doc_path = root / "Docs" / "PHASE124_CAMERA_HUD_BEHAVIOR_GATE.md"
    validator_path = root / "Tools" / "ps3mapi" / "validate_campaign_player_pair_capture.py"
    binder_path = root / "Tools" / "ps3mapi" / "build_behavior_samples.py"
    template_path = root / "Tools" / "ps3mapi" / "CAMPAIGN_BEHAVIOR_MEASUREMENTS_TEMPLATE.json"
    paths = (report_path, doc_path, validator_path, binder_path, template_path)
    if not any(path.exists() for path in paths):
        return []
    missing = [str(path.relative_to(root)) for path in paths if not path.is_file()]
    if missing:
        return ["Phase 124 camera/HUD gate package is incomplete: " + ", ".join(missing)]
    try:
        report = json.loads(report_path.read_text(encoding="utf-8"))
        template = json.loads(template_path.read_text(encoding="utf-8"))
        doc = doc_path.read_text(encoding="utf-8")
        validator = validator_path.read_text(encoding="utf-8")
        binder = binder_path.read_text(encoding="utf-8")
    except (OSError, json.JSONDecodeError) as exc:
        return [f"Phase 124 camera/HUD gate could not be read: {exc}"]

    errors = []
    if report.get("phase") != 124 or report.get("status") != "IMPLEMENTED":
        errors.append("Phase 124 report must identify the implemented phase")
    checks = report.get("checks", {})
    for key in (
        "camera_origin_vectors_required_for_camera_gate",
        "controlled_players_camera_must_move",
        "other_players_camera_must_remain_stationary",
        "hud_prompt_owner_and_local_client_checked",
        "hud_prompt_visible_only_for_controlled_player",
        "missing_measurements_fail_closed",
        "legacy_capture_compatibility_preserved",
        "native_campaign_player_two_never_auto_proven",
        "evidence_authenticity_boundary_preserved",
        "camera_hud_fields_documented_in_measurement_template",
        "binder_can_require_camera_hud_runtime_gate",
    ):
        if checks.get(key) is not True:
            errors.append(f"Phase 124 report check must be true: {key}")
    boundary = report.get("runtime_boundary", {})
    if boundary.get("physical_ps3_tested") is not False:
        errors.append("Phase 124 must not claim a physical PS3 test")
    if boundary.get("native_campaign_player_two_proven") is not False or boundary.get("player_two") != "NOT_PROVEN":
        errors.append("Phase 124 must keep Campaign Player 2 at NOT_PROVEN")
    required_player_fields = {
        "camera_origin_before", "camera_origin_after", "hud_prompt_owner_entity_id",
        "hud_prompt_local_client_index", "hud_prompt_visible", "hud_prompt_id",
    }
    if not required_player_fields.issubset(set(template.get("measurement_fields", {}).get("per_player", []))):
        errors.append("Phase 124 measurement template is missing camera/HUD player fields")
    if "independent_camera_motion_validated" not in validator or "independent_hud_prompt_behavior_validated" not in validator:
        errors.append("Phase 124 validator outputs are missing from the packaged code")
    if "--require-camera-hud-runtime" not in binder:
        errors.append("Phase 124 binder strict camera/HUD option is missing from the packaged code")
    if "NOT_PROVEN" not in doc or "does not authenticate" not in doc.lower():
        errors.append("Phase 124 document must preserve the NOT_PROVEN and unauthenticated evidence boundary")
    return errors



def _validate_phase137_capture_gate(root: Path) -> list[str]:
    report_path = root / "Reports" / "PHASE137_VALIDATION.json"
    plan_path = root / "Reports" / "PHASE137_PLAN.json"
    doc_path = root / "Docs" / "PHASE137_PHYSICAL_PS3_CAPTURE.md"
    readme_path = root / "README_AR.md"
    pad_doc_path = root / "Docs" / "PAD_PROBE_README_AR.md"
    input_doc_path = root / "Docs" / "PAD_INPUT_PROBE_README_AR.md"
    paths = (report_path, plan_path, doc_path, readme_path, pad_doc_path, input_doc_path)
    if not any(path.exists() for path in paths):
        return []
    missing = [str(path.relative_to(root)) for path in paths if not path.is_file()]
    if missing:
        return ["Phase 137 capture gate package is incomplete: " + ", ".join(missing)]

    try:
        report = json.loads(report_path.read_text(encoding="utf-8"))
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        doc = doc_path.read_text(encoding="utf-8")
        readme = readme_path.read_text(encoding="utf-8")
        pad_doc = pad_doc_path.read_text(encoding="utf-8")
        input_doc = input_doc_path.read_text(encoding="utf-8")
    except (OSError, json.JSONDecodeError) as exc:
        return [f"Phase 137 capture gate could not be read: {exc}"]

    errors: list[str] = []
    if report.get("phase") != 137 or report.get("status") != "CAPTURE_KIT_VERIFIED_AWAITING_CAMPAIGN_PAD_PROBE":
        errors.append("Phase 137 validation must remain awaiting the first Campaign Pad Probe capture")

    target = report.get("target", {})
    if (
        target.get("platform") != "PS3 CEX"
        or target.get("title_id") != "BLUS31270"
        or target.get("title_update") != "01.16"
        or target.get("mode") != "offline"
        or target.get("controllers") != 2
    ):
        errors.append("Phase 137 target must remain offline BLUS31270 TU 1.16 on PS3 CEX with two controllers")

    operator = report.get("operator_confirmation", {})
    for key in (
        "ps3_cex_available",
        "webman_mod_ps3mapi_available",
        "game_blus31270_tu116_available",
        "two_dualshock3_controllers_available",
    ):
        if operator.get(key) is not True:
            errors.append(f"Phase 137 operator confirmation missing: {key}")
    if operator.get("remote_device_verification") is not False:
        errors.append("Phase 137 must not claim remote verification of the physical PS3")

    kit = report.get("capture_kit", {})
    if (
        kit.get("integrity_status") != "PASS"
        or not isinstance(kit.get("files_verified"), int)
        or kit.get("files_verified", 0) <= 0
        or kit.get("files_verified") != kit.get("files_declared")
        or not isinstance(kit.get("artifact_id"), int)
        or kit.get("artifact_id", 0) <= 0
        or not isinstance(kit.get("workflow_run_id"), int)
        or kit.get("workflow_run_id", 0) <= 0
    ):
        errors.append("Phase 137 capture-kit evidence must record a verified artifact and matching file counts")

    checks = report.get("checks", {})
    for key in (
        "campaign_pad_probe_log_received",
        "multiplayer_pad_probe_log_received",
        "campaign_input_probe_log_received",
        "multiplayer_input_probe_log_received",
        "campaign_seg0_seg1_received",
        "multiplayer_seg0_seg1_received",
        "real_ghidra_ppu_inventory_received",
        "native_campaign_local_client_one_proven",
    ):
        if checks.get(key) is not False:
            errors.append(f"Phase 137 must keep runtime evidence pending: {key}")
    if report.get("errors") != []:
        errors.append("Phase 137 validation errors must remain an explicit empty list")
    if "Campaign Pad Probe v4" not in report.get("next_operator_action", ""):
        errors.append("Phase 137 next action must request the Campaign Pad Probe v4 log")
    if checks.get("single_mode_pad_input_probe_analyzer_available") is not True:
        errors.append("Phase 137 must include the single-mode DualShock Input Probe analyzer")

    if plan.get("phase") != 137 or plan.get("status") != "READY_FOR_OPERATOR_CAPTURE_NOT_RUNTIME_PROVEN":
        errors.append("Phase 137 plan must remain ready for capture but not runtime-proven")
    sequence = plan.get("sequence", [])
    expected_steps = (
        ("Campaign Pad Probe v4", "PENDING"),
        ("Campaign DualShock Input Probe v1", "BLOCKED_ON_STEP_1"),
        ("Multiplayer probes", "BLOCKED_ON_CAMPAIGN_PROBES"),
        ("Campaign and Multiplayer TU 1.16 memory captures", "BLOCKED_ON_PROBES"),
        ("Native PPU inventory and XREF analysis", "BLOCKED_ON_VALIDATED_DUMPS"),
        ("Native Campaign Player 2 decision", "BLOCKED_ON_PPU_AND_RUNTIME_EVIDENCE"),
    )
    if len(sequence) != len(expected_steps):
        errors.append("Phase 137 plan must contain the six ordered evidence gates")
    else:
        for index, (name, status) in enumerate(expected_steps):
            step = sequence[index]
            if step.get("step") != index + 1 or step.get("name") != name or step.get("status") != status:
                errors.append(f"Phase 137 plan step {index + 1} is out of order or prematurely unblocked")
    if "analyze_pad_input_probe_log.py" not in sequence[1].get("analysis_command", ""):
        errors.append("Phase 137 Campaign Input Probe gate must include its single-log analyzer command")
    safety = plan.get("safety", {})
    for key in (
        "offline_only",
        "read_only_probes_only",
        "never_run_pad_probes_concurrently",
        "do_not_load_main_bootstrap_as_mod",
        "do_not_install_experimental_gsc",
        "do_not_modify_eboot_fastfiles_or_game_memory",
    ):
        if safety.get(key) is not True:
            errors.append(f"Phase 137 safety gate must remain enabled: {key}")
    boundary = plan.get("runtime_boundary", {})
    if (
        boundary.get("physical_ps3_capture_received") is not False
        or boundary.get("native_campaign_player_two_proven") is not False
        or boundary.get("player_two") != "NOT_PROVEN"
        or boundary.get("shared_interactions_ready") != "0/4"
        or boundary.get("playable_pkg") is not False
    ):
        errors.append("Phase 137 runtime boundary must keep Campaign Player 2 and playable PKG unproven")

    pad_index = readme.find("Pad Probe v4")
    input_index = readme.find("DualShock Input Probe v1")
    if pad_index < 0 or input_index < 0 or pad_index >= input_index:
        errors.append("Package README must instruct Pad Probe v4 before DualShock Input Probe v1")
    input_analyzer_index = readme.find("analyze_pad_input_probe_log.py")
    if input_analyzer_index < 0 or input_analyzer_index <= input_index:
        errors.append("Package README must validate Campaign Input Probe after Pad Probe")
    if "Do not run both probes at the same time" not in readme:
        errors.append("Package README must explicitly prohibit concurrent Pad Probe execution")
    if "not a playable co-op mod" not in readme.lower():
        errors.append("Package README must state that the kit is not a playable co-op mod")
    if (
        "analyze_pad_probe_log.py" not in doc
        or "analyze_pad_input_probe_log.py" not in doc
        or "--mode CAMPAIGN" not in doc
    ):
        errors.append("Phase 137 guide must include both single-log Campaign probe analyzer commands")
    if (
        "BOTH_CONTROLLERS_SIMULTANEOUSLY_VISIBLE" not in doc
        or "INDEPENDENT_PORT_INPUT_OBSERVED" not in doc
        or "NOT_PROVEN" not in doc
    ):
        errors.append("Phase 137 guide must state both analyzer PASS conditions and Player 2 evidence limit")
    if "cellPadGetInfo2" not in pad_doc or "لا تقرأ أزرار التحكم" not in pad_doc:
        errors.append("Pad Probe documentation must distinguish port enumeration from button input")
    if "لا تشغّل v4 وInput Probe معاً" not in input_doc:
        errors.append("Input Probe documentation must prohibit concurrent probe execution")
    return errors


def validate_package(root: Path) -> tuple[list[str], dict]:
    root = Path(root).resolve()
    manifest_path = root / "MANIFEST.json"
    errors: list[str] = []
    if not manifest_path.is_file():
        return [f"missing MANIFEST.json in {root}"], {}

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"invalid MANIFEST.json: {exc}"], {}

    target = manifest.get("target", {})
    if target.get("title_id") != "BLUS31270" or target.get("app_ver") != "01.16":
        errors.append("package target must be BLUS31270 / TU 01.16")
    if "not a playable co-op mod" not in manifest.get("scope", "").lower():
        errors.append("manifest scope must state that this is not a playable co-op mod")

    file_entries = manifest.get("files")
    if not isinstance(file_entries, dict) or not file_entries:
        errors.append("manifest files must be a non-empty object")
        file_entries = {}

    verified = 0
    for relative, expected in sorted(file_entries.items()):
        try:
            path = _safe_path(root, relative)
        except ValueError as exc:
            errors.append(str(exc))
            continue
        if not path.is_file():
            errors.append(f"missing file: {relative}")
            continue
        if path.stat().st_size != expected.get("size_bytes"):
            errors.append(f"size mismatch: {relative}")
            continue
        if _sha256(path) != expected.get("sha256"):
            errors.append(f"SHA-256 mismatch: {relative}")
            continue
        verified += 1

    for relative in REQUIRED_FILES:
        try:
            path = _safe_path(root, relative)
        except ValueError as exc:
            errors.append(str(exc))
            continue
        if not path.is_file():
            errors.append(f"required package file missing: {relative}")

    runtime_analyzer_verified = True
    for relative in RUNTIME_ANALYZER_REQUIRED_FILES:
        path = root / PurePosixPath(relative)
        if not path.is_file():
            errors.append(f"runtime analyzer dependency missing: {relative}")
            runtime_analyzer_verified = False

    # Experimental GSC scripts must never be packaged as PS3 PRX payloads.
    ps3_dir = root / "PS3"
    if ps3_dir.exists():
        for path in ps3_dir.rglob("*.gscbin"):
            errors.append(f"GSCBIN must remain under Experimental_GSC_Not_Installed, found {path.relative_to(root)}")

    for name in ("ghc_campaign_player_registry", "ghc_campaign_local_session"):
        errors.extend(_validate_gsc_manifest(root, name))
    errors.extend(_validate_event_lock_map(root))
    errors.extend(_validate_event_activator_audit(root))
    errors.extend(_validate_event_refactor_graph(root))
    phase118_errors = _validate_phase118_inventory(root)
    errors.extend(phase118_errors)
    phase118_files = (
        root / "Reports" / "PHASE118_TRIGGER_CALLSITE_INVENTORY.json",
        root / "Reports" / "PHASE118_VALIDATION.json",
        root / "Reports" / "PHASE118_REPORT_AR.md",
        root / "Tools" / "verify_phase118_trigger_inventory.py",
        root / "Docs" / "PHASE118_TRIGGER_CALLSITE_INVENTORY.md",
    )
    phase118_verified = all(path.is_file() for path in phase118_files) and not phase118_errors
    phase122_errors = _validate_phase122_behavior_gate(root)
    errors.extend(phase122_errors)
    phase122_verified = (
        (root / "Reports" / "PHASE122_VALIDATION.json").is_file()
        and (root / "Docs" / "PHASE122_BEHAVIORAL_EVIDENCE_GATE.md").is_file()
        and not phase122_errors
    )
    phase123_errors = _validate_phase123_boundary(root)
    errors.extend(phase123_errors)
    phase123_verified = (
        (root / "Reports" / "PHASE123_VALIDATION.json").is_file()
        and (root / "Docs" / "PHASE123_INPUT_BEHAVIOR_BINDING.md").is_file()
        and not phase123_errors
    )
    phase124_errors = _validate_phase124_camera_hud_gate(root)
    errors.extend(phase124_errors)
    phase124_verified = (
        (root / "Reports" / "PHASE124_VALIDATION.json").is_file()
        and (root / "Docs" / "PHASE124_CAMERA_HUD_BEHAVIOR_GATE.md").is_file()
        and not phase124_errors
    )
    phase137_errors = _validate_phase137_capture_gate(root)
    errors.extend(phase137_errors)
    phase137_verified = (
        (root / "Reports" / "PHASE137_VALIDATION.json").is_file()
        and (root / "Reports" / "PHASE137_PLAN.json").is_file()
        and (root / "Docs" / "PHASE137_PHYSICAL_PS3_CAPTURE.md").is_file()
        and not phase137_errors
    )

    summary = {
        "package": manifest.get("package"),
        "target": target,
        "files_declared": len(file_entries),
        "files_verified": verified,
        "gsc_manifests_verified": 2,
        "event_activator_audit_verified": (root / "Reports" / "PHASE89_MISSION_EVENT_ACTIVATOR_AUDIT.json").is_file()
        and (root / "Tools" / "mission_event_activator_audit.py").is_file(),
        "event_refactor_graph_verified": (root / "Reports" / "PHASE90_MISSION_EVENT_REFACTOR_GRAPH.json").is_file()
        and (root / "Tools" / "mission_event_activator_audit.py").is_file(),
        "phase118_trigger_inventory_verified": phase118_verified,
        "phase122_behavioral_evidence_gate_verified": phase122_verified,
        "phase123_input_behavior_binding_verified": phase123_verified,
        "phase124_camera_hud_behavior_gate_verified": phase124_verified,
        "phase137_physical_ps3_capture_gate_verified": phase137_verified,
        "runtime_analyzer_dependencies_verified": runtime_analyzer_verified,
    }
    return errors, summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "package_dir",
        nargs="?",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="extracted kit directory containing MANIFEST.json",
    )
    args = parser.parse_args(argv)
    errors, summary = validate_package(args.package_dir)
    if errors:
        for error in errors:
            print(f"FAIL: {error}")
        return 1
    print("PASS: Ghosts TU1.16 kit integrity verified")
    for key, value in summary.items():
        print(f"{key}: {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
