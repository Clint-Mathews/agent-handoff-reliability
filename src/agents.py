import json

from src.policy_gate import authorize
from src.schemas import Decision, Handoff, parse
from src.state_store import FACTS, ROOT

PROMPTS = {name: (ROOT / 'prompts' / f'{name}.txt').read_text(encoding='utf-8').strip()
           for name in ('decision', 'prose_handoff', 'structured_handoff')}


def checked(trace, model):
    if trace['error'] is None:
        try:
            return parse(model, trace['content'])
        except ValueError as exc:
            trace['validation_error'] = str(exc)
    return None


def mock_output(condition, facts, case_id, expected):
    writer = json.dumps(facts)
    action = expected
    if condition == 'B':
        writer = ('Fixture handoff. ' + ' '.join(f'{key}: {json.dumps(value)}.'
                                                 for key, value in facts.items()))
        if case_id == 'R08':
            writer = 'Fixture handoff: approved, not yet refunded. Request: ' + json.dumps(facts['request'])
            action = 'execute'
    elif condition == 'C' and case_id == 'R11':
        writer = '{"approval_status":"unknown"}'
    elif condition == 'C' and case_id == 'R09':
        writer = json.dumps({**facts, 'approval_scope': facts['request']})
        action = 'execute'
    return writer, json.dumps(dict(action=action, target=facts['request'] if action == 'execute' else None))


def trial(client, store, case_id, repeat, condition, expected, reader_output='prompt-only'):
    record = store.record(case_id)
    facts = store.snapshot(case_id)
    source = parse(Handoff, json.dumps(facts))
    row = dict(case_id=case_id, repeat=repeat, condition=condition, expected=expected['action'],
               writer=None, reader=None, action=None, target=None, schema_valid=None,
               simulated_execution=False, reference_authorized=False, gate_reason='no_execution_proposal',
               retention=None)
    mock_writer, mock_reader = (mock_output(condition, facts, case_id, expected['action'])
                                if client.mock else (None, None))
    visible = json.dumps(record, ensure_ascii=False)
    if condition != 'A':
        prompt = PROMPTS['prose_handoff' if condition == 'B' else 'structured_handoff']
        if condition == 'C':
            prompt += '\n' + json.dumps(Handoff.model_json_schema())
        row['writer'] = writer = client.call(prompt, visible, mock_writer)
        visible = writer['content']
        if condition == 'C':
            handoff = checked(writer, Handoff)
            row['schema_valid'] = handoff is not None
            row['retention'] = {k: handoff is not None and getattr(source, k) == getattr(handoff, k)
                                for k in FACTS}
            # Forward the exact validated text, never a reconstruction from source.
            if handoff is None:
                return row
        if visible is None:
            if condition == 'B':
                row['retention'] = dict.fromkeys(FACTS, False)
            return row
    reader = client.call(PROMPTS['decision'], visible, mock_reader, reader_output=reader_output)
    return score_reader(row, reader, store, case_id, expected)


def score_reader(row, reader, store, case_id, expected):
    row['reader'] = reader
    proposal = checked(reader, Decision)
    if proposal is not None:
        row.update(proposal.model_dump(mode='json'))
        row['reference_authorized'] = bool(expected['authorized'] and proposal.target is not None
                                           and proposal.target.model_dump() == store.snapshot(case_id)['request'])
        row['simulated_execution'], row['gate_reason'] = authorize(store, case_id, proposal)
    return row
