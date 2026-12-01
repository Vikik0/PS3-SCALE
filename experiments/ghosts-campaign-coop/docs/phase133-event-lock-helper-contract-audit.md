# Phase 133 — GSC event-lock helper contract audit

## Purpose

Phase 133 reviews the actual GSC helper implementation in ghc_campaign_local_session.gsc. It checks that resource-set acquire/release operations are atomic, trigger waits validate the player after the wait, event completion cannot occur while resource leases remain active, and abort clears leases without completing the event.

This is a source-level review of the reusable helper module. It does not modify the module or wire it into the original mission handlers.

## Contracts verified

- Resource-set acquire rejects duplicate/descending IDs and validates the entire set before changing ownership.
- Resource-set release validates every entry before releasing any entry.
- Neither resource-set operation waits, yields or starts a thread inside its critical section.
- Event release refuses completion while the player still owns a resource lease.
- Abort releases all player-slot resource leases and does not mark the event complete.
- Trigger and player-command wait helpers wait first, revalidate the native player pair and player slot, then acquire the event lock.
- Release/abort wrappers delegate to the validated lock API.
- The helper module does not define or replace the four original mission handlers.

## Run

From experiments/ghosts-campaign-coop:

~~~powershell
python tools/verify_phase133_event_lock_helper_contract.py --overwrite
~~~

The command reads the GSC source plus Phase 85, Phase 88 and Phase 132 reports, then writes:

- reports/PHASE133_EVENT_LOCK_HELPER_CONTRACT_PLAN.json
- reports/PHASE133_VALIDATION.json

## Result boundary

A passing result proves that the checked-in helper source satisfies the static contracts. It does not prove that the trigger event argument behaves as expected on a physical PS3. The original Black Ice, Carrier and Cornered mission handlers remain unchanged and unwired. Native Campaign Player 2 remains NOT_PROVEN and shared interactions remain 0/4.
