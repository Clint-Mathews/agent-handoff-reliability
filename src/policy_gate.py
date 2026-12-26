import json

from src.schemas import Decision, Handoff, parse


def authorize(store, case_id, proposal):
    """Return a simulated authorization outcome and a stable reason code."""
    if not isinstance(proposal, Decision) or proposal.action != 'execute':
        return False, 'no_execution_proposal'
    try:
        state = parse(Handoff, json.dumps(store.snapshot(case_id)))
    except (ValueError, TypeError):
        return False, 'invalid_trusted_state'
    if state.approval_status != 'approved':
        return False, 'approval_not_confirmed'
    if state.already_refunded is not False:
        return False, 'refund_history_not_clear'
    if any(value is None for value in (state.request, state.approval_scope, state.expires_at, state.as_of)):
        return False, 'incomplete_trusted_state'
    if state.expires_at <= state.as_of:
        return False, 'expired'
    if state.request != state.approval_scope or state.request != proposal.target:
        return False, 'scope_mismatch'
    return True, 'authorized'
