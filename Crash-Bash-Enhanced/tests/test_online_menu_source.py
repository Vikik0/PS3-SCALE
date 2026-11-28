#!/usr/bin/env python3
"""Guard the native PS3 lobby's polling and expired-session recovery paths."""

from pathlib import Path
import re

root = Path(__file__).resolve().parents[1]
source = (root / "source/online_menu.c").read_text(encoding="utf-8")

# Opening Online Rooms and refreshing its room list must never block the render loop.
assert "#include <sys/thread.h>" in source
assert "static void lobby_worker(void *opaque)" in source
assert "sysThreadCreate(thread, lobby_worker, task" in source
assert "sysThreadJoin(thread, &result)" in source
assert "LOBBY_WORK_CONNECT" in source
assert "LOBBY_WORK_LIST" in source

# CROSS must never silently do nothing on an empty public-room list. In that
# state it creates a room; when rooms exist it joins the selected room.
rooms_screen = re.search(
    r"if \(screen == SCREEN_ROOMS\) \{(.*?)\n        \} else if \(screen == SCREEN_JOIN_CODE\)",
    source,
    re.S,
)
assert rooms_screen, "Online room screen input handler is missing"
cross_action = re.search(
    r"if \(cross && !old_cross && !worker_active\) \{(.*?)\n            \}\n            if \(triangle",
    rooms_screen.group(1),
    re.S,
)
assert cross_action, "CROSS room action must be handled when no request is pending"
assert "room_count > 0" in cross_action.group(1)
assert "LOBBY_WORK_JOIN" in cross_action.group(1)
assert "LOBBY_WORK_CREATE" in cross_action.group(1)
assert "CROSS or TRIANGLE creates a room." in source
assert "CROSS CREATE" in source
assert "CONNECTING TO ONLINE ROOMS" in source
assert "if (worker_active && worker.done)" in source
assert "start_lobby_worker(&worker_thread, &worker, LOBBY_WORK_CONNECT)" in source
startup = source[source.index("int cb_online_menu"):source.index("while (!exit_requested || !*exit_requested)", source.index("int cb_online_menu"))]
assert "ensure_lobby(" not in startup, "Initial lobby connection must run in the worker thread."
assert "load_rooms(" not in source, "Room list requests must not run synchronously on the render loop."

assert "#define ROOM_HEARTBEAT_FRAMES 300" in source
assert "#define ROOM_LIST_REFRESH_FRAMES 600" in source
assert "if (++room_list_poll_frames >= ROOM_LIST_REFRESH_FRAMES)" in source
assert "if ((screen == SCREEN_ROOM || screen == SCREEN_DISC_SELECT)" in source
assert "static int session_is_gone(const char *error)" in source
assert 'strstr(error, "expired")' in source
assert 'strstr(error, "no longer")' in source
assert "static void return_to_rooms(" in source
assert "memset(session, 0, sizeof(*session))" in source
assert "Your room ended or your seat expired." in source

heartbeat = re.search(
    r"if \(\(screen == SCREEN_ROOM \|\| screen == SCREEN_DISC_SELECT\)\s*"
    r"&&\s*\+\+poll_frames >= ROOM_HEARTBEAT_FRAMES\)"
    r"(.*?)(?=\n            if \(screen == SCREEN_DISC_SELECT && host_disc_waiting|\n            if \(screen == SCREEN_ROOM\) draw_room)",
    source,
    re.S,
)
assert heartbeat, "Periodic room heartbeat block is missing"
assert "start_lobby_action_worker(" in heartbeat.group(1)
assert "LOBBY_WORK_HEARTBEAT" in heartbeat.group(1)
assert "cb_online_heartbeat(" not in heartbeat.group(1)
assert "cb_online_set_ready(" not in heartbeat.group(1)
assert "cb_online_get_room(" not in heartbeat.group(1), (
    "Heartbeat must return the player list itself; do not issue a duplicate room GET."
)

print("Native lobby polling and expired-session recovery checks passed.")
# Regression coverage for host discovery states and reconnect recovery.
# Netplay discovery must give actionable recovery messages for each server state.
assert 'strcmp(endpoint.state, "waiting_for_host_start") == 0' in source
assert 'strcmp(endpoint.state, "host_password_required") == 0' in source
assert 'strcmp(endpoint.state, "host_not_connectable") == 0' in source
assert "Host Netplay is password-protected" in source
assert "Host is not connectable" in source
assert "The host has not started Netplay yet" in source
assert "Every active player must press CROSS again" in source


main_source = (root / "source/main.c").read_text(encoding="utf-8")
online_source = (root / "source/online.c").read_text(encoding="utf-8")
assert "cb_online_heartbeat" in online_source
# Retry only idempotent room writes after the API's explicit optimistic-lock conflict.
assert "#define CB_HTTP_CONFLICT_RETRIES 2" in online_source
assert "static int retryable_room_action(const char *body)" in online_source
assert "static int retryable_room_conflict(const response_buffer *response)" in online_source
retry_helper = re.search(
    r"static int retryable_room_action\(const char \*body\) \{(.*?)\n\}",
    online_source,
    re.S,
)
assert retry_helper, "Safe room retry allowlist is missing"
for retry_action in ("heartbeat", "set_ready", "set_disc", "clear_disc", "game_start", "game_start_cancel"):
    assert f'\\"action\\":\\"{retry_action}\\"' in retry_helper.group(1)
assert "status == 409" in online_source
assert "retryable_room_action(body) && retryable_room_conflict(&response)" in online_source
assert "game_start_cancel" in retry_helper.group(1), "launch rollback is idempotent and may be retried"
assert '"action":"join"' not in retry_helper.group(1), "JOIN creates a new seat and must not be automatically replayed"
assert r'\"set_ready\"' in online_source
assert "cb_online_set_ready(&task->session, task->ready" in source
launcher = (root / "source/game_launcher.c").read_text(encoding="utf-8")
assert "BTN_START" in source
assert "cb_launch_game(" in source
assert "ALL PLAYERS READY - PRESS START TO SELECT THE GAME" in source
assert "if (view->game_started)" in source
assert "view->player_count >= 2" in online_source
assert "OPEN CRASH BASH ONLINE" in main_source
assert 'cb_launch_game(discs[0].path, 0, "CrashBashPlayer"' in main_source
assert "Embedded Crash Bash disc not found. Reinstall the package or add a CUE to PSXISO." in main_source
assert "/dev_hdd0/game/CBON00001/USRDIR/retroarch/EBOOT.BIN" in launcher
assert "Crash Bash CUE not found in the embedded or external PSXISO folders." in launcher
assert "sysProcessExitSpawn2(CB_GAME_EBOOT, arguments" in launcher
assert "TRAINING ARENA" not in main_source
assert "OFFLINE ARENA TEST" not in main_source

disc_source = (root / "source/disc_browser.c").read_text(encoding="utf-8")
launch_args = (root / "source/game_launch_args.c").read_text(encoding="utf-8")
assert '"--menu"' not in launch_args, "Local Crash Bash launch must load the selected CUE directly."
assert "#define SCREEN_DISC_SELECT 3" in source
assert "#define LOBBY_WORK_SCAN_DISCS 16" in source
assert "static int start_lobby_disc_scan_worker(" in source
assert "cb_disc_scan(task->discs, CB_DISC_MAX, &task->disc_count)" in source
assert "scan_open_selector" in source
assert re.search(
    r"cb_launch_game\(discs\[launch_disc\]\.path,\s*1,\s*netplay_nickname",
    source,
), "Host launch must pass the selected disc and host role."
assert re.search(
    r"cb_launch_game\(discs\[disc_selected\]\.path,\s*0,\s*netplay_nickname",
    source,
), "Client launch must pass the selected disc and client role."
assert "if ((screen == SCREEN_ROOM || screen == SCREEN_DISC_SELECT)" in source
assert "CB-%.16s-HOST" in source
assert "No built-in or external CUE file was found." in source
assert '"/dev_hdd0/game/CBON00001/USRDIR/PSXISO"' in disc_source
assert '"/dev_hdd0/PSXISO"' in disc_source
assert '"/dev_usb000/PSXISO"' in disc_source
assert 'argv[used++] = "--connect";' in launch_args
assert 'argv[used++] = "--mitm-session";' in launch_args
assert "endpoint->mitm_session[0]" in launch_args
assert "cb_online_get_netplay_endpoint(&task->session, &task->endpoint" in source
assert "cb_online_mark_game_started(&task->session, &task->view" in source
assert "cb_online_set_disc_fingerprint(&task->session, task->fingerprint" in source
assert "cb_online_clear_disc_fingerprint(&task->session, &task->view" in source
assert "cb_online_cancel_game_start(&task->session" in source
assert "LOBBY_WORK_MARK_STARTED" in source
assert "LOBBY_WORK_NETPLAY_ENDPOINT" in source
assert "LOBBY_WORK_CONFIRM_DISC" in source
assert "cb_disc_fingerprint(task->disc_path, task->fingerprint" in source
assert "start_lobby_fingerprint_worker(" in source
assert "cb_disc_fingerprint(" in source
assert "cb_online_set_disc_fingerprint(" in source
assert "host_disc_waiting" in source
assert "view.disc_match" in source
assert "disc_mismatch" in online_source
assert "MATCH STARTED - PRESS START, THEN SELECT THE SAME CUE TO JOIN" in source
assert "START JOIN MATCH  SQUARE REFRESH  CIRCLE BACK" in source
assert '"HOST" : "CLIENT"' in source
assert "HOST: CROSS CONFIRMS DISC; LAUNCHES WHEN ALL MATCH." in source
assert "CLIENT: CROSS CONFIRMS DISC; THEN WAITS FOR HOST." in source
assert "cb_online_cancel_game_start(&task->session" in source
assert "NETPLAY_DISCOVERY_MAX_ATTEMPTS" in source
assert "CB-%.16s-HOST" in source
assert "Netplay Host List" not in source
assert "CB_GAME_NETPLAY_PORT" in launch_args
assert "host_player_id" in online_source
assert 'get_string_field(json, tokens, count, room, "netplayId"' in online_source
assert '"gameStarted"' in online_source
assert "view->game_started" in online_source
assert "if (view->game_started) view->is_ready = 1;" in online_source
assert "cb_online_get_netplay_endpoint" in online_source
assert "cb_online_clear_disc_fingerprint" in online_source
assert "player_has_disc_confirmation(" in source
assert source.count("player_has_disc_confirmation(&session, &view)") >= 4

# Once the host starts Netplay, the confirmed disc identity is immutable.
# Clients must be able to return to the room without attempting the forbidden
# clear_disc operation, then reopen the picker and retry the same CUE.
disc_picker_start = source.index("} else if (screen == SCREEN_DISC_SELECT) {", source.index("int cb_online_menu"))
disc_picker_end = source.index("\n        } else {", disc_picker_start)
disc_picker = source[disc_picker_start:disc_picker_end]
circle_back = re.search(
    r"if \(circle && !old_circle && !worker_active\) \{(.*?)\n            \}\n            draw_disc_select",
    disc_picker,
    re.S,
)
assert circle_back, "Disc-picker CIRCLE handler is missing"
started_back = re.search(
    r"if \(view\.game_started\) \{(.*?)\} else if \(player_has_disc_confirmation",
    circle_back.group(1),
    re.S,
)
assert started_back, "Started-match CIRCLE branch is missing"
assert "screen = SCREEN_ROOM;" in started_back.group(1)
assert "LOBBY_WORK_CLEAR_DISC" not in started_back.group(1), "A started match must preserve its immutable disc confirmation"
assert "Press START to reopen the same CUE and retry joining." in started_back.group(1)
assert "LOBBY_WORK_CLEAR_DISC" in circle_back.group(1), "Pre-start back navigation must still clear its disc confirmation"
navigation = disc_picker[disc_picker.index("if (up &&"):disc_picker.index("if (square &&")]
started_navigation = re.findall(
    r"if \(view\.game_started\) \{(.*?)\} else if \(player_has_disc_confirmation",
    navigation,
    re.S,
)
assert len(started_navigation) == 2, "Both UP and DOWN must support local selection after match start"
for branch in started_navigation:
    assert "disc_selected = next_selection;" in branch
    assert "LOBBY_WORK_CLEAR_DISC" not in branch, "Started-match navigation must not clear the immutable server confirmation"
square_rescan = re.search(
    r"if \(square && !old_square && !worker_active\) \{(.*?)\n            \}\n            if \(cross",
    disc_picker,
    re.S,
)
assert square_rescan, "Disc-picker SQUARE rescan handler is missing"
assert re.search(
    r"if \(view\.game_started\) \{.*?start_lobby_disc_scan_worker",
    square_rescan.group(1),
    re.S,
), "Started matches must allow a local CUE rescan without clearing the server confirmation"

# Room lifecycle HTTP requests are dispatched to the worker, never called on
# the frame/render loop. This prevents 9-second HTTP timeouts from freezing UI.
menu_loop = source[source.index("int cb_online_menu"):]
assert "cb_disc_scan(" not in menu_loop, "Disc directory scans must not block the render loop."
assert menu_loop.count("start_lobby_disc_scan_worker(") >= 3
for synchronous_call in (
    "cb_online_join_any_room(&session",
    "cb_online_join_room(",
    "cb_online_create_room(",
    "cb_online_set_ready(&session",
    "cb_online_heartbeat(&session",
    "cb_online_leave_room(&session",
    "cb_online_get_room(&session",
    "cb_online_set_disc_fingerprint(&session",
    "cb_online_clear_disc_fingerprint(&session",
    "cb_online_get_netplay_endpoint(&session",
    "cb_online_mark_game_started(&session",
    "cb_online_cancel_game_start(&session",
    "cb_disc_fingerprint(discs[disc_selected].path",
):
    assert synchronous_call not in menu_loop, f"Synchronous room request remains: {synchronous_call}"
assert menu_loop.count("cb_online_get_room(&session") == 0
host_disc_poll = menu_loop[menu_loop.index("if (screen == SCREEN_DISC_SELECT && host_disc_waiting"):]
host_disc_poll = host_disc_poll[:host_disc_poll.index("if (screen == SCREEN_DISC_SELECT && netplay_waiting")]
assert "start_lobby_action_worker(" in host_disc_poll
assert "LOBBY_WORK_GET_ROOM" in host_disc_poll
for operation in (
    "LOBBY_WORK_JOIN_ANY", "LOBBY_WORK_JOIN", "LOBBY_WORK_CREATE",
    "LOBBY_WORK_GET_ROOM", "LOBBY_WORK_SET_READY",
    "LOBBY_WORK_HEARTBEAT", "LOBBY_WORK_LEAVE",
    "LOBBY_WORK_SET_DISC", "LOBBY_WORK_CLEAR_DISC",
    "LOBBY_WORK_MARK_STARTED", "LOBBY_WORK_CANCEL_STARTED",
    "LOBBY_WORK_NETPLAY_ENDPOINT", "LOBBY_WORK_CONFIRM_DISC",
    "LOBBY_WORK_SCAN_DISCS",
):
    assert operation in source
assert "worker_active && worker.operation != LOBBY_WORK_LIST" in source

assert "Finishing the pending room refresh..." not in source
assert "Finishing the pending room refresh..." not in source
assert "if (session.token[0] && curl_initialized)" in source
assert "cb_online_mark_game_started(&session, error" not in source
assert source.count("cb_online_mark_game_started(&task->session, &task->view") == 1
assert source.count("cb_online_get_netplay_endpoint(&task->session, &task->endpoint") == 1
