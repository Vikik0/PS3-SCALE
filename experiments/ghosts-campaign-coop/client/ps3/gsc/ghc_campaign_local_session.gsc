/*
 * Ghosts Campaign local-session bridge for IW6 / PS3.
 *
 * Reuses the engine-created local split-screen players from the native
 * Multiplayer path. It does not create clients, clone actors, poll pads,
 * write game memory, or alter the EBOOT.
 *
 * Run only after the engine has entered a real two-player split-screen
 * session. On success, Campaign's shared aliases are bound by native
 * primary/secondary identity rather than getentarray order.
 */

main()
{
    /*
     * The active watcher remains the sole lifecycle owner. If shutdown is
     * pending, wait for its exit before touching aliases or starting a new
     * monitor. A bounded timeout fails closed instead of racing two threads.
     */
    if ( isdefined( level.ghc_campaign_session_monitor_active )
        && level.ghc_campaign_session_monitor_active )
    {
        if ( !isdefined( level.ghc_campaign_session_monitor_stop )
            || !level.ghc_campaign_session_monitor_stop )
            return 1;

        for ( var_0 = 0; var_0 < 40; var_0++ )
        {
            if ( !isdefined( level.ghc_campaign_session_monitor_active )
                || !level.ghc_campaign_session_monitor_active )
                break;

            wait 0.05;
        }

        if ( isdefined( level.ghc_campaign_session_monitor_active )
            && level.ghc_campaign_session_monitor_active )
            return 0;
    }

    /*
     * Idempotent only while the exact same native primary/secondary pair
     * is still alive. If a controller disconnects or the native pair is
     * replaced, fall through to cleanup and a bounded rebind.
     */
    if ( isdefined( level.ghc_campaign_session_ready )
        && level.ghc_campaign_session_ready
        && issplitscreen()
        && isdefined( level.ghc_campaign_player_0 )
        && level.ghc_campaign_player_0 issplitscreenplayer()
        && level.ghc_campaign_player_0 issplitscreenplayerprimary()
        && isdefined( level.ghc_campaign_player_1 )
        && level.ghc_campaign_player_1 issplitscreenplayer()
        && !level.ghc_campaign_player_1 issplitscreenplayerprimary()
        && ghc_campaign_native_pair_is_current()
        && level.player == level.ghc_campaign_player_0
        && level.playengineeffects == level.ghc_campaign_player_1 )
    {
        ghc_campaign_start_session_monitor();
        return 1;
    }

    if ( isdefined( level.ghc_campaign_event_lock_initialized )
        && level.ghc_campaign_event_lock_initialized )
        ghc_campaign_event_lock_clear_active();

    if ( isdefined( level.ghc_campaign_drill_state_initialized )
        && level.ghc_campaign_drill_state_initialized )
    {
        ghc_campaign_drill_abort_slot( 0 );
        ghc_campaign_drill_abort_slot( 1 );
    }

    if ( isdefined( level.ghc_campaign_session_ready )
        && level.ghc_campaign_session_ready )
        ghc_campaign_clear_session_aliases();

    level.ghc_campaign_session_ready = 0;
    level.ghc_campaign_session_status = 0;
    level.ghc_campaign_player_0 = undefined;
    level.ghc_campaign_player_1 = undefined;

    /*
     * The second native entity can appear before its split-screen identity
     * flags are ready. Retry the full identity bind, not just the entity
     * count, for a bounded period. Never return early on an unready pair.
     */
    for ( var_0 = 0; var_0 < 200; var_0++ )
    {
        var_1 = getentarray( "player", "classname" );

        if ( isdefined( var_1 ) )
            level.playerpiggyback = var_1;

        if ( issplitscreen() && isdefined( var_1 ) && var_1.size >= 2 )
        {
            if ( ghc_campaign_bind_native_local_pair() )
            {
                ghc_campaign_start_session_monitor();
                return 1;
            }
        }

        wait 0.05;
    }

    var_1 = getentarray( "player", "classname" );
    if ( !isdefined( var_1 ) )
    {
        /*
         * Keep the last engine-owned player array available to original
         * Campaign scripts, but never bind against it when the fresh query
         * says no live player array exists.
         */
        level.ghc_campaign_session_status = 2;
        ghc_campaign_start_session_monitor();
        return 0;
    }

    level.playerpiggyback = var_1;

    if ( ghc_campaign_bind_native_local_pair() )
    {
        ghc_campaign_start_session_monitor();
        return 1;
    }

    /* Keep waiting for a native pair that may appear after initial startup. */
    ghc_campaign_start_session_monitor();
    return 0;
}
ghc_campaign_start_session_monitor()
{
    if ( isdefined( level.ghc_campaign_session_monitor_active )
        && level.ghc_campaign_session_monitor_active )
    {
        /* Never start a replacement while the previous owner is exiting. */
        if ( isdefined( level.ghc_campaign_session_monitor_stop )
            && level.ghc_campaign_session_monitor_stop )
            return 0;

        return 1;
    }

    level.ghc_campaign_session_monitor_stop = 0;
    level.ghc_campaign_session_monitor_active = 1;
    thread ghc_campaign_watch_native_session();
    return 1;
}

ghc_campaign_stop_session_monitor()
{
    if ( !isdefined( level.ghc_campaign_session_monitor_active )
        || !level.ghc_campaign_session_monitor_active )
        return 0;

    level.ghc_campaign_session_monitor_stop = 1;
    return 1;
}

/*
 * Watch the exact engine-owned primary/secondary pair after binding.
 * Eight consecutive failed checks (2 seconds at 250 ms) are required
 * before invalidating the session, avoiding a one-frame entity-array
 * transition from clearing valid Campaign aliases.
 *
 * This monitor never creates or clones a player. After status 8 it
 * stays alive and automatically retries binding an already-existing native
 * pair from a fresh engine player array every 250 ms.
 */
ghc_campaign_watch_native_session()
{
    var_0 = 0;

    while ( !isdefined( level.ghc_campaign_session_monitor_stop )
        || !level.ghc_campaign_session_monitor_stop )
    {
        if ( isdefined( level.ghc_campaign_session_ready )
            && level.ghc_campaign_session_ready )
        {
            if ( ghc_campaign_native_pair_is_current()
                && level.player == level.ghc_campaign_player_0
                && level.playengineeffects == level.ghc_campaign_player_1 )
                var_0 = 0;
            else
            {
                var_0++;

                if ( var_0 >= 8 )
                {
                    ghc_campaign_invalidate_local_session();
                    var_0 = 0;
                }
            }
        }
        else
        {
            /*
             * Keep the watcher alive after invalidation. Rebind only when
             * the engine exposes a fresh player array and split-screen is
             * active; the bind helper still validates both native identities.
             */
            var_1 = getentarray( "player", "classname" );

            if ( isdefined( var_1 ) )
                level.playerpiggyback = var_1;

            if ( issplitscreen() && isdefined( var_1 ) && var_1.size >= 2 )
            {
                if ( ghc_campaign_bind_native_local_pair() )
                    var_0 = 0;
            }
        }

        wait 0.25;
    }

    /*
     * Explicit shutdown is fail-closed. Do not leave a ready Campaign alias
     * set behind after its only lifecycle validator has stopped.
     */
    if ( isdefined( level.ghc_campaign_session_ready )
        && level.ghc_campaign_session_ready )
        ghc_campaign_invalidate_local_session();

    level.ghc_campaign_session_monitor_active = undefined;
    level.ghc_campaign_session_monitor_stop = undefined;
}

ghc_campaign_bind_native_local_pair()
{
    level.ghc_campaign_session_ready = 0;
    level.ghc_campaign_session_status = 0;
    level.ghc_campaign_player_0 = undefined;
    level.ghc_campaign_player_1 = undefined;

    /*
     * Status:
     * 0 = not checked, 1 = ready, 2 = player array missing,
     * 3 = native split-screen inactive, 4 = duplicate primary,
     * 5 = duplicate secondary, 6 = not exactly two native players,
     * 7 = one of the two native identities is missing,
     * 8 = a previously ready native pair is no longer current.
     */
    if ( !isdefined( level.playerpiggyback ) )
    {
        level.ghc_campaign_session_status = 2;
        return 0;
    }

    if ( !issplitscreen() )
    {
        level.ghc_campaign_session_status = 3;
        return 0;
    }

    var_0 = 0;
    for ( var_1 = 0; var_1 < level.playerpiggyback.size; var_1++ )
    {
        var_2 = level.playerpiggyback[var_1];

        if ( !isdefined( var_2 ) || !var_2 issplitscreenplayer() )
            continue;

        var_0++;

        if ( var_2 issplitscreenplayerprimary() )
        {
            if ( isdefined( level.ghc_campaign_player_0 ) )
            {
                level.ghc_campaign_session_status = 4;
                return 0;
            }

            level.ghc_campaign_player_0 = var_2;
        }
        else
        {
            if ( isdefined( level.ghc_campaign_player_1 ) )
            {
                level.ghc_campaign_session_status = 5;
                return 0;
            }

            level.ghc_campaign_player_1 = var_2;
        }
    }

    if ( var_0 != 2 )
    {
        level.ghc_campaign_session_status = 6;
        return 0;
    }

    if ( !isdefined( level.ghc_campaign_player_0 )
        || !isdefined( level.ghc_campaign_player_1 ) )
    {
        level.ghc_campaign_session_status = 7;
        return 0;
    }

    /*
     * This is the actual Campaign-side reuse point:
     * preserve the native primary/secondary players and bind the shared
     * Campaign aliases to those exact engine-owned entities.
     */
    level.player = level.ghc_campaign_player_0;
    level.playengineeffects = level.ghc_campaign_player_1;
    level.ghc_campaign_player_0.unique_id = "player0";
    level.ghc_campaign_player_1.unique_id = "player1";

    if ( !ghc_campaign_event_lock_init() )
    {
        ghc_campaign_clear_session_aliases();
        level.ghc_campaign_session_status = 9;
        return 0;
    }

    ghc_campaign_drill_state_init();

    /*
     * A new native secondary entity needs its own Clockwork loadout.
     * Do not carry the previous pair's one-time guard across a rebind.
     */
    level.ghc_campaign_clockwork_p2_loadout_applied = 0;

    level.ghc_campaign_session_ready = 1;
    level.ghc_campaign_session_status = 1;
    level notify( "ghc_campaign_players_ready" );
    return 1;
}

ghc_campaign_clear_session_aliases()
{
    /*
     * playerpiggyback is an original Campaign player array, not a private
     * co-op alias. Rebuild it from live player entities instead of clearing
     * it, so unrelated mission scripts can continue to enumerate players
     * after a secondary-client/session invalidation.
     */
    var_0 = getentarray( "player", "classname" );
    if ( !isdefined( var_0 ) )
        var_0 = [];

    level.playerpiggyback = var_0;

    var_1 = undefined;
    var_2 = undefined;

    if ( isdefined( level.ghc_campaign_player_0 ) )
    {
        for ( var_3 = 0; var_3 < var_0.size; var_3++ )
        {
            if ( isdefined( var_0[var_3] )
                && var_0[var_3] == level.ghc_campaign_player_0 )
            {
                var_1 = var_0[var_3];
                break;
            }
        }
    }

    if ( !isdefined( var_1 ) )
    {
        for ( var_3 = 0; var_3 < var_0.size; var_3++ )
        {
            if ( isdefined( var_0[var_3] ) )
            {
                var_2 = var_0[var_3];
                break;
            }
        }
    }

    if ( isdefined( var_1 ) )
        level.player = var_1;
    else if ( isdefined( var_2 ) )
        level.player = var_2;
    else
        level.player = undefined;

    level.playengineeffects = undefined;
    level.ghc_campaign_player_0 = undefined;
    level.ghc_campaign_player_1 = undefined;
}

ghc_campaign_invalidate_local_session()
{
    /* Wake suspended trigger/command watchers before tearing down aliases. */
    level notify( "ghc_campaign_session_invalidated" );

    if ( isdefined( level.ghc_campaign_event_lock_initialized )
        && level.ghc_campaign_event_lock_initialized )
        ghc_campaign_event_lock_clear_active();

    ghc_campaign_drill_abort_slot( 0 );
    ghc_campaign_drill_abort_slot( 1 );
    ghc_campaign_clear_session_aliases();
    level.ghc_campaign_session_ready = 0;
    level.ghc_campaign_session_status = 8;
    return 0;
}

ghc_campaign_native_pair_is_current()
{
    if ( !issplitscreen()
        || !isdefined( level.ghc_campaign_player_0 )
        || !isdefined( level.ghc_campaign_player_1 )
        || !level.ghc_campaign_player_0 issplitscreenplayer()
        || !level.ghc_campaign_player_0 issplitscreenplayerprimary()
        || !level.ghc_campaign_player_1 issplitscreenplayer()
        || level.ghc_campaign_player_1 issplitscreenplayerprimary() )
        return 0;

    var_0 = getentarray( "player", "classname" );
    if ( !isdefined( var_0 ) )
        return 0;

    level.playerpiggyback = var_0;
    var_1 = 0;
    var_2 = 0;
    var_3 = 0;

    for ( var_4 = 0; var_4 < var_0.size; var_4++ )
    {
        var_5 = var_0[var_4];
        if ( !isdefined( var_5 ) || !var_5 issplitscreenplayer() )
            continue;

        var_1++;

        if ( var_5 == level.ghc_campaign_player_0 )
            var_2 = 1;
        else if ( var_5 == level.ghc_campaign_player_1 )
            var_3 = 1;
        else
            return 0;
    }

    if ( var_1 != 2 || !var_2 || !var_3 )
        return 0;

    return 1;
}

ghc_campaign_player_for_slot( var_0 )
{
    if ( !isdefined( level.ghc_campaign_session_ready )
        || !level.ghc_campaign_session_ready )
        return undefined;

    if ( var_0 == 0 )
        return level.ghc_campaign_player_0;

    if ( var_0 == 1 )
        return level.ghc_campaign_player_1;

    return undefined;
}

/*
 * Clockwork's original setup_combat() equips Logan with this exact kit.
 * Call this helper immediately after the original P1 setup_combat() hook.
 * P1's original function is left untouched; only the validated P2 entity
 * receives the matching campaign loadout.
 */
ghc_campaign_apply_clockwork_player_two_loadout()
{
    if ( !isdefined( level.ghc_campaign_session_ready )
        || !level.ghc_campaign_session_ready )
        return 0;

    if ( !ghc_campaign_native_pair_is_current() )
        return ghc_campaign_invalidate_local_session();

    if ( isdefined( level.ghc_campaign_clockwork_p2_loadout_applied )
        && level.ghc_campaign_clockwork_p2_loadout_applied )
        return 1;

    var_0 = ghc_campaign_player_for_slot( 1 );
    if ( !isdefined( var_0 )
        || !var_0 issplitscreenplayer()
        || var_0 issplitscreenplayerprimary() )
        return 0;

    var_0 setviewmodel( "viewhands_fed_army_arctic" );
    var_0 takeallweapons();
    var_0 giveweapon( "gm6+scopegm6_sp+silencer03_sp" );
    var_0 giveweapon( "cz805bren+reflex_sp+silencer_sp" );
    var_0 switchtoweaponimmediate( "cz805bren+reflex_sp+silencer_sp" );
    var_0 setoffhandprimaryclass( "frag" );
    var_0 setoffhandsecondaryclass( "flash" );

    level.ghc_campaign_clockwork_p2_loadout_applied = 1;
    return 1;
}

/*
 * Clockwork's first vertical slice has two drill spots. This ownership
 * state is shared by the mission, while weapon/input/animation/control
 * operations must always use the player argument passed by the caller.
 *
 * GSC script execution is serialized between waits. begin/finish contain
 * no wait/yield between checking and assigning ownership.
 */
ghc_campaign_drill_state_init()
{
    if ( isdefined( level.ghc_campaign_drill_state_initialized )
        && level.ghc_campaign_drill_state_initialized )
        return;

    level.ghc_campaign_drill_owner_0 = -1;
    level.ghc_campaign_drill_owner_1 = -1;
    level.ghc_campaign_drill_active_player_0 = -1;
    level.ghc_campaign_drill_active_player_1 = -1;
    level.ghc_campaign_drill_complete_0 = 0;
    level.ghc_campaign_drill_complete_1 = 0;
    level.ghc_campaign_drill_state_initialized = 1;
}

ghc_campaign_drill_player_slot( var_0 )
{
    if ( !isdefined( var_0 )
        || !isdefined( level.ghc_campaign_player_0 )
        || !isdefined( level.ghc_campaign_player_1 ) )
        return -1;

    if ( var_0 == level.ghc_campaign_player_0 )
        return 0;

    if ( var_0 == level.ghc_campaign_player_1 )
        return 1;

    return -1;
}

ghc_campaign_drill_owner_for_spot( var_0 )
{
    if ( !isdefined( level.ghc_campaign_drill_state_initialized )
        || !level.ghc_campaign_drill_state_initialized
        || !isdefined( var_0 )
        || ( var_0 != 0 && var_0 != 1 ) )
        return -2;

    if ( var_0 == 0 )
    {
        if ( !isdefined( level.ghc_campaign_drill_owner_0 )
            || ( level.ghc_campaign_drill_owner_0 != -1
                && level.ghc_campaign_drill_owner_0 != 0
                && level.ghc_campaign_drill_owner_0 != 1 ) )
            return -2;

        return level.ghc_campaign_drill_owner_0;
    }

    if ( var_0 == 1 )
    {
        if ( !isdefined( level.ghc_campaign_drill_owner_1 )
            || ( level.ghc_campaign_drill_owner_1 != -1
                && level.ghc_campaign_drill_owner_1 != 0
                && level.ghc_campaign_drill_owner_1 != 1 ) )
            return -2;

        return level.ghc_campaign_drill_owner_1;
    }

    return -2;
}

ghc_campaign_drill_is_complete( var_0 )
{
    if ( !isdefined( level.ghc_campaign_drill_state_initialized )
        || !level.ghc_campaign_drill_state_initialized
        || !isdefined( var_0 )
        || ( var_0 != 0 && var_0 != 1 ) )
        return -1;

    if ( var_0 == 0 )
    {
        if ( !isdefined( level.ghc_campaign_drill_complete_0 )
            || ( level.ghc_campaign_drill_complete_0 != 0
                && level.ghc_campaign_drill_complete_0 != 1 ) )
            return -1;

        return level.ghc_campaign_drill_complete_0;
    }

    if ( var_0 == 1 )
    {
        if ( !isdefined( level.ghc_campaign_drill_complete_1 )
            || ( level.ghc_campaign_drill_complete_1 != 0
                && level.ghc_campaign_drill_complete_1 != 1 ) )
            return -1;

        return level.ghc_campaign_drill_complete_1;
    }

    return -1;
}

ghc_campaign_drill_active_spot_for_player( var_0 )
{
    if ( !isdefined( level.ghc_campaign_drill_state_initialized )
        || !level.ghc_campaign_drill_state_initialized
        || !isdefined( var_0 )
        || ( var_0 != 0 && var_0 != 1 ) )
        return -2;

    if ( var_0 == 0 )
    {
        if ( !isdefined( level.ghc_campaign_drill_active_player_0 )
            || ( level.ghc_campaign_drill_active_player_0 != -1
                && level.ghc_campaign_drill_active_player_0 != 0
                && level.ghc_campaign_drill_active_player_0 != 1 ) )
            return -2;

        return level.ghc_campaign_drill_active_player_0;
    }

    if ( var_0 == 1 )
    {
        if ( !isdefined( level.ghc_campaign_drill_active_player_1 )
            || ( level.ghc_campaign_drill_active_player_1 != -1
                && level.ghc_campaign_drill_active_player_1 != 0
                && level.ghc_campaign_drill_active_player_1 != 1 ) )
            return -2;

        return level.ghc_campaign_drill_active_player_1;
    }

    return -2;
}

ghc_campaign_drill_set_active_spot_for_player( var_0, var_1 )
{
    if ( !isdefined( level.ghc_campaign_drill_state_initialized )
        || !level.ghc_campaign_drill_state_initialized
        || !isdefined( var_0 ) || ( var_0 != 0 && var_0 != 1 )
        || !isdefined( var_1 )
        || ( var_1 != -1 && var_1 != 0 && var_1 != 1 ) )
        return 0;

    if ( var_0 == 0 )
    {
        level.ghc_campaign_drill_active_player_0 = var_1;
        return 1;
    }

    if ( var_0 == 1 )
    {
        level.ghc_campaign_drill_active_player_1 = var_1;
        return 1;
    }

    return 0;
}

ghc_campaign_drill_set_owner_for_spot( var_0, var_1 )
{
    if ( !isdefined( level.ghc_campaign_drill_state_initialized )
        || !level.ghc_campaign_drill_state_initialized
        || !isdefined( var_0 ) || ( var_0 != 0 && var_0 != 1 )
        || !isdefined( var_1 )
        || ( var_1 != -1 && var_1 != 0 && var_1 != 1 ) )
        return 0;

    if ( var_0 == 0 )
    {
        level.ghc_campaign_drill_owner_0 = var_1;
        return 1;
    }

    if ( var_0 == 1 )
    {
        level.ghc_campaign_drill_owner_1 = var_1;
        return 1;
    }

    return 0;
}

ghc_campaign_drill_set_complete_for_spot( var_0, var_1 )
{
    if ( !isdefined( level.ghc_campaign_drill_state_initialized )
        || !level.ghc_campaign_drill_state_initialized
        || !isdefined( var_0 ) || ( var_0 != 0 && var_0 != 1 )
        || !isdefined( var_1 ) || ( var_1 != 0 && var_1 != 1 ) )
        return 0;

    if ( var_0 == 0 )
    {
        level.ghc_campaign_drill_complete_0 = var_1;
        return 1;
    }

    if ( var_0 == 1 )
    {
        level.ghc_campaign_drill_complete_1 = var_1;
        return 1;
    }

    return 0;
}

ghc_campaign_drill_begin( var_0, var_1 )
{
    if ( !isdefined( level.ghc_campaign_session_ready )
        || !level.ghc_campaign_session_ready )
        return 0;

    if ( !ghc_campaign_native_pair_is_current() )
        return ghc_campaign_invalidate_local_session();

    var_2 = ghc_campaign_drill_player_slot( var_0 );
    if ( ( var_2 != 0 && var_2 != 1 )
        || !isdefined( var_1 ) || ( var_1 != 0 && var_1 != 1 ) )
        return 0;

    if ( ghc_campaign_drill_active_spot_for_player( var_2 ) != -1 )
        return 0;

    /* The retail Clockwork flow reuses shared drill flags and one vault rig.
     * Its two drill spots are sequential stages, never concurrent sessions. */
    if ( ghc_campaign_drill_active_spot_for_player( 0 ) != -1
        || ghc_campaign_drill_active_spot_for_player( 1 ) != -1 )
        return 0;

    if ( var_1 == 1 && ghc_campaign_drill_is_complete( 0 ) != 1 )
        return 0;

    if ( ghc_campaign_drill_is_complete( var_1 ) != 0 )
        return 0;

    if ( ghc_campaign_drill_owner_for_spot( var_1 ) != -1 )
        return 0;

    if ( !ghc_campaign_drill_set_owner_for_spot( var_1, var_2 ) )
        return 0;

    if ( !ghc_campaign_drill_set_active_spot_for_player( var_2, var_1 ) )
    {
        ghc_campaign_drill_set_owner_for_spot( var_1, -1 );
        return 0;
    }

    return 1;
}

ghc_campaign_drill_finish( var_0, var_1, var_2 )
{
    /* Completion must be an explicit numeric boolean, never GSC truthiness. */
    if ( !isdefined( var_2 )
        || ( var_2 != 0 && var_2 != 1 ) )
        return 0;

    if ( !isdefined( level.ghc_campaign_session_ready )
        || !level.ghc_campaign_session_ready )
        return 0;

    if ( !ghc_campaign_native_pair_is_current() )
        return ghc_campaign_invalidate_local_session();

    var_3 = ghc_campaign_drill_player_slot( var_0 );
    if ( ( var_3 != 0 && var_3 != 1 )
        || !isdefined( var_1 ) || ( var_1 != 0 && var_1 != 1 ) )
        return 0;

    if ( ghc_campaign_drill_owner_for_spot( var_1 ) != var_3 )
        return 0;

    if ( ghc_campaign_drill_active_spot_for_player( var_3 ) != var_1 )
        return 0;

    if ( var_2 && !ghc_campaign_drill_set_complete_for_spot( var_1, 1 ) )
        return 0;

    if ( !ghc_campaign_drill_set_owner_for_spot( var_1, -1 ) )
    {
        if ( var_2 )
            ghc_campaign_drill_set_complete_for_spot( var_1, 0 );

        return 0;
    }

    if ( !ghc_campaign_drill_set_active_spot_for_player( var_3, -1 ) )
    {
        ghc_campaign_drill_set_owner_for_spot( var_1, var_3 );

        if ( var_2 )
            ghc_campaign_drill_set_complete_for_spot( var_1, 0 );

        return 0;
    }

    return 1;
}

ghc_campaign_drill_complete( var_0, var_1 )
{
    return ghc_campaign_drill_finish( var_0, var_1, 1 );
}

ghc_campaign_drill_cancel( var_0, var_1 )
{
    return ghc_campaign_drill_finish( var_0, var_1, 0 );
}

ghc_campaign_drill_abort_slot( var_0 )
{
    if ( !isdefined( level.ghc_campaign_drill_state_initialized )
        || !level.ghc_campaign_drill_state_initialized
        || !isdefined( var_0 )
        || ( var_0 != 0 && var_0 != 1 ) )
        return 0;

    var_1 = ghc_campaign_drill_active_spot_for_player( var_0 );
    if ( var_1 != 0 && var_1 != 1 )
        return 0;

    if ( ghc_campaign_drill_owner_for_spot( var_1 ) != var_0 )
        return 0;

    if ( !ghc_campaign_drill_set_owner_for_spot( var_1, -1 ) )
        return 0;

    if ( !ghc_campaign_drill_set_active_spot_for_player( var_0, -1 ) )
    {
        ghc_campaign_drill_set_owner_for_spot( var_1, var_0 );
        return 0;
    }

    return 1;
}

ghc_campaign_drill_abort_player( var_0 )
{
    var_1 = ghc_campaign_drill_player_slot( var_0 );
    if ( var_1 < 0 )
        return 0;

    return ghc_campaign_drill_abort_slot( var_1 );
}

/* Reusable single-owner lock for shared Campaign mission interactions. */
ghc_campaign_event_lock_event_id_is_valid( event_id )
{
    if ( !isdefined( event_id ) )
        return 0;

    if ( event_id == 0 || event_id == 1 || event_id == 2 || event_id == 3
        || event_id == 4 || event_id == 5 || event_id == 6 || event_id == 7
        || event_id == 8 || event_id == 9 || event_id == 10 || event_id == 11
        || event_id == 12 || event_id == 13 || event_id == 14 || event_id == 15 )
        return 1;

    return 0;
}

ghc_campaign_event_lock_slot_is_valid( slot )
{
    if ( !isdefined( slot ) )
        return 0;

    if ( slot == 0 || slot == 1 )
        return 1;

    return 0;
}

/*
 * Shared resource IDs:
 * 0 ammoCounterHide, 1 level.allow_fire,
 * 2 Cornered weapon-hide bundle (hidden-weapon/gun-down flags and aim-assist dvar),
 * 3 Cornered virus-upload bundle (device, animations, DOF, phone and upload flags),
 * 4 flare-stack timeline, 5 Carrier rope animation/hint state.
 */
ghc_campaign_event_lock_resource_id_is_valid( resource_id )
{
    if ( !isdefined( resource_id ) )
        return 0;

    if ( resource_id == 0 || resource_id == 1 || resource_id == 2
        || resource_id == 3 || resource_id == 4 || resource_id == 5 )
        return 1;

    return 0;
}

ghc_campaign_event_lock_event_allows_resource( event_id, resource_id )
{
    if ( !ghc_campaign_event_lock_event_id_is_valid( event_id )
        || !ghc_campaign_event_lock_resource_id_is_valid( resource_id ) )
        return 0;

    if ( event_id == 0 && resource_id == 4 )
        return 1;

    if ( event_id == 1 && resource_id == 5 )
        return 1;

    if ( event_id == 2
        && ( resource_id == 0 || resource_id == 1 || resource_id == 2 ) )
        return 1;

    if ( event_id == 3
        && ( resource_id == 0 || resource_id == 1 || resource_id == 3 ) )
        return 1;

    return 0;
}

ghc_campaign_event_lock_resource_release_all_for_slot( slot )
{
    if ( !ghc_campaign_event_lock_slot_is_valid( slot )
        || !isdefined( level.ghc_campaign_event_lock_resource_owner )
        || !isdefined( level.ghc_campaign_event_lock_resource_event )
        || level.ghc_campaign_event_lock_resource_owner.size != 6
        || level.ghc_campaign_event_lock_resource_event.size != 6 )
        return 0;

    for ( var_0 = 0; var_0 < 6; var_0++ )
    {
        if ( level.ghc_campaign_event_lock_resource_owner[var_0] == slot )
        {
            level.ghc_campaign_event_lock_resource_owner[var_0] = -1;
            level.ghc_campaign_event_lock_resource_event[var_0] = -1;
        }
    }

    return 1;
}

ghc_campaign_event_lock_resource_slot_has_active_for_event( slot, event_id )
{
    if ( !ghc_campaign_event_lock_slot_is_valid( slot )
        || !ghc_campaign_event_lock_event_id_is_valid( event_id )
        || !isdefined( level.ghc_campaign_event_lock_resource_owner )
        || !isdefined( level.ghc_campaign_event_lock_resource_event )
        || level.ghc_campaign_event_lock_resource_owner.size != 6
        || level.ghc_campaign_event_lock_resource_event.size != 6 )
        return 1;

    for ( var_0 = 0; var_0 < 6; var_0++ )
    {
        if ( level.ghc_campaign_event_lock_resource_owner[var_0] == slot
            && level.ghc_campaign_event_lock_resource_event[var_0] == event_id )
            return 1;
    }

    return 0;
}

ghc_campaign_event_lock_state_is_valid()
{
    if ( !isdefined( level.ghc_campaign_event_lock_initialized )
        || !level.ghc_campaign_event_lock_initialized
        || !isdefined( level.ghc_campaign_event_lock_owner )
        || !isdefined( level.ghc_campaign_event_lock_active )
        || !isdefined( level.ghc_campaign_event_lock_complete )
        || !isdefined( level.ghc_campaign_event_lock_resource_owner )
        || !isdefined( level.ghc_campaign_event_lock_resource_event ) )
        return 0;

    if ( level.ghc_campaign_event_lock_owner.size != 16
        || level.ghc_campaign_event_lock_active.size != 2
        || level.ghc_campaign_event_lock_complete.size != 16
        || level.ghc_campaign_event_lock_resource_owner.size != 6
        || level.ghc_campaign_event_lock_resource_event.size != 6 )
        return 0;

    if ( !isdefined( level.ghc_campaign_event_lock_active[0] )
        || !isdefined( level.ghc_campaign_event_lock_active[1] ) )
        return 0;

    for ( var_0 = 0; var_0 < 16; var_0++ )
    {
        if ( !isdefined( level.ghc_campaign_event_lock_owner[var_0] )
            || ( level.ghc_campaign_event_lock_owner[var_0] != -1
                && level.ghc_campaign_event_lock_owner[var_0] != 0
                && level.ghc_campaign_event_lock_owner[var_0] != 1 ) )
            return 0;

        if ( !isdefined( level.ghc_campaign_event_lock_complete[var_0] )
            || ( level.ghc_campaign_event_lock_complete[var_0] != 0
                && level.ghc_campaign_event_lock_complete[var_0] != 1 ) )
            return 0;

        if ( level.ghc_campaign_event_lock_owner[var_0] == 0
            && level.ghc_campaign_event_lock_active[0] != var_0 )
            return 0;

        if ( level.ghc_campaign_event_lock_owner[var_0] == 1
            && level.ghc_campaign_event_lock_active[1] != var_0 )
            return 0;

        if ( level.ghc_campaign_event_lock_complete[var_0]
            && level.ghc_campaign_event_lock_owner[var_0] != -1 )
            return 0;
    }

    for ( var_3 = 0; var_3 < 6; var_3++ )
    {
        var_4 = level.ghc_campaign_event_lock_resource_owner[var_3];
        var_5 = level.ghc_campaign_event_lock_resource_event[var_3];

        if ( var_4 != -1 && var_4 != 0 && var_4 != 1 )
            return 0;

        if ( var_4 == -1 )
        {
            if ( var_5 != -1 )
                return 0;
        }
        else
        {
            if ( !ghc_campaign_event_lock_event_id_is_valid( var_5 )
                || !ghc_campaign_event_lock_event_allows_resource( var_5, var_3 ) )
                return 0;

            if ( level.ghc_campaign_event_lock_owner[var_5] != var_4
                || level.ghc_campaign_event_lock_active[var_4] != var_5 )
                return 0;
        }
    }

    for ( var_1 = 0; var_1 < 2; var_1++ )
    {
        var_2 = level.ghc_campaign_event_lock_active[var_1];

        if ( var_2 != -1 )
        {
            if ( !ghc_campaign_event_lock_event_id_is_valid( var_2 ) )
                return 0;

            if ( level.ghc_campaign_event_lock_owner[var_2] != var_1 )
                return 0;
        }
    }

    return 1;
}

ghc_campaign_event_lock_complete_table_is_valid()
{
    if ( !isdefined( level.ghc_campaign_event_lock_complete )
        || level.ghc_campaign_event_lock_complete.size != 16 )
        return 0;

    for ( var_0 = 0; var_0 < 16; var_0++ )
    {
        if ( !isdefined( level.ghc_campaign_event_lock_complete[var_0] )
            || ( level.ghc_campaign_event_lock_complete[var_0] != 0
                && level.ghc_campaign_event_lock_complete[var_0] != 1 ) )
            return 0;
    }

    return 1;
}

/* Recover only transient lock ownership; preserve the durable completion table. */
ghc_campaign_event_lock_recover_transient_state()
{
    if ( !ghc_campaign_event_lock_complete_table_is_valid() )
        return 0;

    level.ghc_campaign_event_lock_owner = [];
    level.ghc_campaign_event_lock_active = [];
    level.ghc_campaign_event_lock_resource_owner = [];
    level.ghc_campaign_event_lock_resource_event = [];

    for ( var_0 = 0; var_0 < 16; var_0++ )
        level.ghc_campaign_event_lock_owner[var_0] = -1;

    for ( var_1 = 0; var_1 < 2; var_1++ )
        level.ghc_campaign_event_lock_active[var_1] = -1;

    for ( var_2 = 0; var_2 < 6; var_2++ )
    {
        level.ghc_campaign_event_lock_resource_owner[var_2] = -1;
        level.ghc_campaign_event_lock_resource_event[var_2] = -1;
    }

    level.ghc_campaign_event_lock_initialized = 1;
    return ghc_campaign_event_lock_state_is_valid();
}

ghc_campaign_event_lock_init()
{
    if ( isdefined( level.ghc_campaign_event_lock_initialized )
        && level.ghc_campaign_event_lock_initialized )
    {
        if ( ghc_campaign_event_lock_state_is_valid() )
            return ghc_campaign_event_lock_state_is_valid();

        return ghc_campaign_event_lock_recover_transient_state();
    }

    /* Create a fresh completion table only when no prior table exists. */
    if ( !isdefined( level.ghc_campaign_event_lock_complete ) )
    {
        level.ghc_campaign_event_lock_complete = [];
        for ( var_0 = 0; var_0 < 16; var_0++ )
            level.ghc_campaign_event_lock_complete[var_0] = 0;
    }

    if ( !ghc_campaign_event_lock_complete_table_is_valid() )
        return 0;

    return ghc_campaign_event_lock_recover_transient_state();
}

ghc_campaign_event_lock_player_slot( player )
{
    if ( !isdefined( player )
        || !isdefined( level.ghc_campaign_player_0 )
        || !isdefined( level.ghc_campaign_player_1 ) )
        return -1;

    if ( player == level.ghc_campaign_player_0 )
        return 0;

    if ( player == level.ghc_campaign_player_1 )
        return 1;

    return -1;
}

/*
 * Resource leases are short, non-yielding critical sections. Callers acquire
 * resource IDs in ascending order, release them before any wait/thread, and
 * release all leases before completing an event. Abort clears every lease
 * owned by the player slot.
 */
ghc_campaign_event_lock_resource_acquire( player, event_id, resource_id )
{
    if ( !isdefined( level.ghc_campaign_session_ready )
        || !level.ghc_campaign_session_ready )
        return 0;

    if ( !ghc_campaign_native_pair_is_current() )
        return ghc_campaign_invalidate_local_session();

    if ( !isdefined( level.ghc_campaign_event_lock_initialized )
        || !level.ghc_campaign_event_lock_initialized )
        return 0;

    if ( !ghc_campaign_event_lock_state_is_valid() )
        return 0;

    var_0 = ghc_campaign_event_lock_player_slot( player );
    if ( !ghc_campaign_event_lock_slot_is_valid( var_0 )
        || !ghc_campaign_event_lock_event_id_is_valid( event_id )
        || !ghc_campaign_event_lock_resource_id_is_valid( resource_id )
        || !ghc_campaign_event_lock_event_allows_resource( event_id, resource_id ) )
        return 0;

    if ( level.ghc_campaign_event_lock_owner[event_id] != var_0
        || level.ghc_campaign_event_lock_active[var_0] != event_id )
        return 0;

    for ( var_1 = 0; var_1 < 6; var_1++ )
    {
        if ( level.ghc_campaign_event_lock_resource_owner[var_1] == var_0
            && level.ghc_campaign_event_lock_resource_event[var_1] == event_id
            && var_1 > resource_id )
            return 0;
    }

    if ( level.ghc_campaign_event_lock_resource_owner[resource_id] != -1 )
        return 0;

    /* Critical section: no scheduler yield between validation and assignment. */
    level.ghc_campaign_event_lock_resource_owner[resource_id] = var_0;
    level.ghc_campaign_event_lock_resource_event[resource_id] = event_id;
    return 1;
}

ghc_campaign_event_lock_resource_release( player, event_id, resource_id )
{
    if ( !isdefined( level.ghc_campaign_session_ready )
        || !level.ghc_campaign_session_ready )
        return 0;

    if ( !ghc_campaign_native_pair_is_current() )
        return ghc_campaign_invalidate_local_session();

    if ( !isdefined( level.ghc_campaign_event_lock_initialized )
        || !level.ghc_campaign_event_lock_initialized
        || !ghc_campaign_event_lock_state_is_valid() )
        return 0;

    var_0 = ghc_campaign_event_lock_player_slot( player );
    if ( !ghc_campaign_event_lock_slot_is_valid( var_0 )
        || !ghc_campaign_event_lock_event_id_is_valid( event_id )
        || !ghc_campaign_event_lock_resource_id_is_valid( resource_id ) )
        return 0;

    if ( level.ghc_campaign_event_lock_owner[event_id] != var_0
        || level.ghc_campaign_event_lock_active[var_0] != event_id
        || level.ghc_campaign_event_lock_resource_owner[resource_id] != var_0
        || level.ghc_campaign_event_lock_resource_event[resource_id] != event_id )
        return 0;

    level.ghc_campaign_event_lock_resource_owner[resource_id] = -1;
    level.ghc_campaign_event_lock_resource_event[resource_id] = -1;
    return 1;
}

/*
 * Atomic resource-set operations validate the complete sorted set before
 * mutating any owner slot. Arrays must be strictly ascending and unique.
 */
ghc_campaign_event_lock_resource_set_acquire( player, event_id, resource_ids )
{
    if ( !isdefined( level.ghc_campaign_session_ready )
        || !level.ghc_campaign_session_ready )
        return 0;

    if ( !ghc_campaign_native_pair_is_current() )
        return ghc_campaign_invalidate_local_session();

    if ( !isdefined( level.ghc_campaign_event_lock_initialized )
        || !level.ghc_campaign_event_lock_initialized
        || !ghc_campaign_event_lock_state_is_valid() )
        return 0;

    var_0 = ghc_campaign_event_lock_player_slot( player );
    if ( !ghc_campaign_event_lock_slot_is_valid( var_0 )
        || !ghc_campaign_event_lock_event_id_is_valid( event_id )
        || !isdefined( resource_ids )
        || resource_ids.size < 1 || resource_ids.size > 6 )
        return 0;

    if ( level.ghc_campaign_event_lock_owner[event_id] != var_0
        || level.ghc_campaign_event_lock_active[var_0] != event_id )
        return 0;

    var_3 = -1;
    for ( var_1 = 0; var_1 < resource_ids.size; var_1++ )
    {
        var_2 = resource_ids[var_1];
        if ( !ghc_campaign_event_lock_resource_id_is_valid( var_2 )
            || !ghc_campaign_event_lock_event_allows_resource( event_id, var_2 )
            || var_2 <= var_3 )
            return 0;

        if ( level.ghc_campaign_event_lock_resource_owner[var_2] != -1 )
            return 0;

        for ( var_4 = 0; var_4 < 6; var_4++ )
        {
            if ( level.ghc_campaign_event_lock_resource_owner[var_4] == var_0
                && level.ghc_campaign_event_lock_resource_event[var_4] == event_id
                && var_4 > var_2 )
                return 0;
        }

        var_3 = var_2;
    }

    /* All checks passed: commit the complete set without yielding. */
    for ( var_5 = 0; var_5 < resource_ids.size; var_5++ )
    {
        var_2 = resource_ids[var_5];
        level.ghc_campaign_event_lock_resource_owner[var_2] = var_0;
        level.ghc_campaign_event_lock_resource_event[var_2] = event_id;
    }

    return 1;
}

ghc_campaign_event_lock_resource_set_release( player, event_id, resource_ids )
{
    if ( !isdefined( level.ghc_campaign_session_ready )
        || !level.ghc_campaign_session_ready )
        return 0;

    if ( !ghc_campaign_native_pair_is_current() )
        return ghc_campaign_invalidate_local_session();

    if ( !isdefined( level.ghc_campaign_event_lock_initialized )
        || !level.ghc_campaign_event_lock_initialized
        || !ghc_campaign_event_lock_state_is_valid() )
        return 0;

    var_0 = ghc_campaign_event_lock_player_slot( player );
    if ( !ghc_campaign_event_lock_slot_is_valid( var_0 )
        || !ghc_campaign_event_lock_event_id_is_valid( event_id )
        || !isdefined( resource_ids )
        || resource_ids.size < 1 || resource_ids.size > 6 )
        return 0;

    if ( level.ghc_campaign_event_lock_owner[event_id] != var_0
        || level.ghc_campaign_event_lock_active[var_0] != event_id )
        return 0;

    var_3 = -1;
    for ( var_1 = 0; var_1 < resource_ids.size; var_1++ )
    {
        var_2 = resource_ids[var_1];
        if ( !ghc_campaign_event_lock_resource_id_is_valid( var_2 )
            || !ghc_campaign_event_lock_event_allows_resource( event_id, var_2 )
            || var_2 <= var_3 )
            return 0;

        if ( level.ghc_campaign_event_lock_resource_owner[var_2] != var_0
            || level.ghc_campaign_event_lock_resource_event[var_2] != event_id )
            return 0;

        var_3 = var_2;
    }

    /* Validate first, then release all entries together. */
    for ( var_5 = 0; var_5 < resource_ids.size; var_5++ )
    {
        var_2 = resource_ids[var_5];
        level.ghc_campaign_event_lock_resource_owner[var_2] = -1;
        level.ghc_campaign_event_lock_resource_event[var_2] = -1;
    }

    return 1;
}

ghc_campaign_event_lock_acquire( player, event_id )
{
    if ( !isdefined( level.ghc_campaign_session_ready )
        || !level.ghc_campaign_session_ready )
        return 0;

    if ( !ghc_campaign_native_pair_is_current() )
        return ghc_campaign_invalidate_local_session();

    if ( !isdefined( level.ghc_campaign_event_lock_initialized )
        || !level.ghc_campaign_event_lock_initialized )
    {
        if ( !ghc_campaign_event_lock_init() )
            return 0;
    }

    if ( !ghc_campaign_event_lock_state_is_valid() )
        return 0;

    var_0 = ghc_campaign_event_lock_player_slot( player );
    if ( !ghc_campaign_event_lock_slot_is_valid( var_0 )
        || !ghc_campaign_event_lock_event_id_is_valid( event_id ) )
        return 0;

    if ( level.ghc_campaign_event_lock_owner[event_id] != -1
        || level.ghc_campaign_event_lock_active[var_0] != -1
        || level.ghc_campaign_event_lock_complete[event_id] )
        return 0;

    /* Critical section: no scheduler yield between validation and ownership assignment. */
    level.ghc_campaign_event_lock_owner[event_id] = var_0;
    level.ghc_campaign_event_lock_active[var_0] = event_id;
    return 1;
}

ghc_campaign_event_lock_release( player, event_id, completed )
{
    if ( !isdefined( completed )
        || ( completed != 0 && completed != 1 ) )
        return 0;

    if ( !isdefined( level.ghc_campaign_event_lock_initialized )
        || !level.ghc_campaign_event_lock_initialized )
        return 0;

    if ( !isdefined( level.ghc_campaign_session_ready )
        || !level.ghc_campaign_session_ready )
        return 0;

    if ( !ghc_campaign_native_pair_is_current() )
        return ghc_campaign_invalidate_local_session();

    if ( !ghc_campaign_event_lock_state_is_valid() )
        return 0;

    var_0 = ghc_campaign_event_lock_player_slot( player );
    if ( !ghc_campaign_event_lock_slot_is_valid( var_0 )
        || !ghc_campaign_event_lock_event_id_is_valid( event_id ) )
        return 0;

    if ( level.ghc_campaign_event_lock_owner[event_id] != var_0
        || level.ghc_campaign_event_lock_active[var_0] != event_id )
        return 0;

    if ( ghc_campaign_event_lock_resource_slot_has_active_for_event( var_0, event_id ) )
        return 0;

    if ( completed )
        level.ghc_campaign_event_lock_complete[event_id] = 1;

    level.ghc_campaign_event_lock_owner[event_id] = -1;
    level.ghc_campaign_event_lock_active[var_0] = -1;
    return 1;
}

ghc_campaign_event_lock_abort_slot( slot )
{
    if ( !isdefined( level.ghc_campaign_event_lock_initialized )
        || !level.ghc_campaign_event_lock_initialized
        || !ghc_campaign_event_lock_state_is_valid()
        || !ghc_campaign_event_lock_slot_is_valid( slot ) )
        return 0;

    var_0 = level.ghc_campaign_event_lock_active[slot];
    if ( !ghc_campaign_event_lock_event_id_is_valid( var_0 ) )
        return 0;

    if ( level.ghc_campaign_event_lock_owner[var_0] != slot )
        return 0;

    /* Abort releases every resource lease and never marks the event complete. */
    if ( !ghc_campaign_event_lock_resource_release_all_for_slot( slot ) )
        return 0;

    level.ghc_campaign_event_lock_owner[var_0] = -1;
    level.ghc_campaign_event_lock_active[slot] = -1;
    return 1;
}

ghc_campaign_event_lock_abort_player( player )
{
    var_0 = ghc_campaign_event_lock_player_slot( player );
    if ( var_0 < 0 )
        return 0;

    return ghc_campaign_event_lock_abort_slot( var_0 );
}


/*
 * Wait for one real trigger activator, validate that it is one of the two
 * current native Campaign players, and acquire the shared event lock for
 * that exact player. The caller is the single mission coordinator for this
 * interaction and must release or abort the returned player on every exit.
 */
ghc_campaign_wait_for_owned_trigger( trigger_ent, event_id )
{
    if ( !isdefined( trigger_ent )
        || !isdefined( level.ghc_campaign_session_ready )
        || !level.ghc_campaign_session_ready
        || !ghc_campaign_event_lock_event_id_is_valid( event_id ) )
        return undefined;

    if ( !ghc_campaign_native_pair_is_current() )
    {
        ghc_campaign_invalidate_local_session();
        return undefined;
    }

    /* Session invalidation must cancel a suspended trigger wait. */
    level endon( "ghc_campaign_session_invalidated" );

    /* IW6 trigger events pass the actual activating entity as the first argument. */
    trigger_ent waittill( "trigger", activator );

    if ( !isdefined( trigger_ent ) || !isdefined( activator ) )
        return undefined;

    /* Revalidate after the wait: a controller or local-client pair can change while suspended. */
    if ( !ghc_campaign_native_pair_is_current() )
    {
        ghc_campaign_invalidate_local_session();
        return undefined;
    }

    if ( ghc_campaign_event_lock_player_slot( activator ) < 0 )
        return undefined;

    if ( !ghc_campaign_event_lock_acquire( activator, event_id ) )
        return undefined;

    return activator;
}


/*
 * Wait for a player-scoped command notification such as "cut". The adapter
 * registers notifyonplayercommand on the explicit player before waiting.
 * The native pair and player slot are checked both before and after waittill.
 */
ghc_campaign_wait_for_owned_player_command( player, notify_name, command_string, event_id )
{
    if ( !isdefined( player )
        || !isdefined( notify_name )
        || !isdefined( command_string )
        || !isdefined( level.ghc_campaign_session_ready )
        || !level.ghc_campaign_session_ready
        || !ghc_campaign_event_lock_event_id_is_valid( event_id ) )
        return undefined;

    if ( !ghc_campaign_native_pair_is_current() )
    {
        ghc_campaign_invalidate_local_session();
        return undefined;
    }

    if ( ghc_campaign_event_lock_player_slot( player ) < 0 )
        return undefined;

    /* Cancel this wait if the native pair or this player disappears while suspended. */
    level endon( "ghc_campaign_session_invalidated" );
    player endon( "disconnect" );
    player endon( "death" );
    player endon( "ghc_campaign_owned_command_watch_cancel" );
    player notifyonplayercommand( notify_name, command_string );
    player waittill( notify_name );

    if ( !isdefined( player ) )
        return undefined;

    if ( !ghc_campaign_native_pair_is_current() )
    {
        ghc_campaign_invalidate_local_session();
        return undefined;
    }

    if ( ghc_campaign_event_lock_player_slot( player ) < 0 )
        return undefined;

    if ( !ghc_campaign_event_lock_acquire( player, event_id ) )
        return undefined;

    /* A coordinator listener must be armed before it starts candidate watchers. */
    level notify( "ghc_campaign_owned_player_command_ready", player, event_id );
    return player;
}

ghc_campaign_cancel_owned_player_command_watch( player )
{
    if ( !isdefined( player ) )
        return 0;

    player notify( "ghc_campaign_owned_command_watch_cancel" );
    return 1;
}

ghc_campaign_release_owned_trigger( player, event_id, completed )
{
    if ( !isdefined( player )
        || !ghc_campaign_event_lock_event_id_is_valid( event_id )
        || !isdefined( completed )
        || ( completed != 0 && completed != 1 ) )
        return 0;

    return ghc_campaign_event_lock_release( player, event_id, completed );
}

ghc_campaign_abort_owned_trigger( player )
{
    if ( !isdefined( player ) )
        return 0;

    return ghc_campaign_event_lock_abort_player( player );
}

ghc_campaign_event_lock_clear_active()
{
    if ( !isdefined( level.ghc_campaign_event_lock_initialized )
        || !level.ghc_campaign_event_lock_initialized
        || !ghc_campaign_event_lock_complete_table_is_valid() )
        return 0;

    if ( !ghc_campaign_event_lock_state_is_valid() )
        return ghc_campaign_event_lock_recover_transient_state();

    ghc_campaign_event_lock_abort_slot( 0 );
    ghc_campaign_event_lock_abort_slot( 1 );
    return ghc_campaign_event_lock_state_is_valid();
}

ghc_campaign_event_lock_owner( event_id )
{
    if ( !isdefined( level.ghc_campaign_event_lock_initialized )
        || !level.ghc_campaign_event_lock_initialized
        || !ghc_campaign_event_lock_state_is_valid()
        || !ghc_campaign_event_lock_event_id_is_valid( event_id ) )
        return -2;

    return level.ghc_campaign_event_lock_owner[event_id];
}

ghc_campaign_event_lock_active_for_player( slot )
{
    if ( !isdefined( level.ghc_campaign_event_lock_initialized )
        || !level.ghc_campaign_event_lock_initialized
        || slot < 0 || slot > 1 )
        return -1;

    return level.ghc_campaign_event_lock_active[slot];
}

ghc_campaign_event_lock_is_complete( event_id )
{
    if ( !isdefined( level.ghc_campaign_event_lock_initialized )
        || !level.ghc_campaign_event_lock_initialized
        || !ghc_campaign_event_lock_state_is_valid()
        || !ghc_campaign_event_lock_event_id_is_valid( event_id ) )
        return -1;

    return level.ghc_campaign_event_lock_complete[event_id];
}

ghc_campaign_event_lock_is_owner( player, event_id )
{
    if ( !isdefined( level.ghc_campaign_event_lock_initialized )
        || !level.ghc_campaign_event_lock_initialized )
        return 0;

    if ( !isdefined( level.ghc_campaign_session_ready )
        || !level.ghc_campaign_session_ready )
        return 0;

    if ( !ghc_campaign_native_pair_is_current() )
        return 0;

    if ( !ghc_campaign_event_lock_state_is_valid() )
        return 0;

    var_0 = ghc_campaign_event_lock_player_slot( player );
    if ( !ghc_campaign_event_lock_slot_is_valid( var_0 )
        || !ghc_campaign_event_lock_event_id_is_valid( event_id ) )
        return 0;

    return level.ghc_campaign_event_lock_owner[event_id] == var_0
        && level.ghc_campaign_event_lock_active[var_0] == event_id;
}

ghc_campaign_event_lock_reset( event_id )
{
    if ( !isdefined( level.ghc_campaign_event_lock_initialized )
        || !level.ghc_campaign_event_lock_initialized
        || !ghc_campaign_event_lock_state_is_valid()
        || !ghc_campaign_event_lock_event_id_is_valid( event_id ) )
        return 0;

    if ( level.ghc_campaign_event_lock_owner[event_id] != -1
        || level.ghc_campaign_event_lock_active[0] == event_id
        || level.ghc_campaign_event_lock_active[1] == event_id )
        return 0;

    level.ghc_campaign_event_lock_complete[event_id] = 0;
    return 1;
}
