import json

import httpx
import pytest

from scripts.demo_policy_gate import demonstrations
from src.failures import failures
from src.model_client import OPENROUTER, Client, Settings
from src.replay import frozen_inputs, replay_reader
from src.replay_report import summarize
from src.state_store import StateStore, load


def response(text, **extra):
    return {'provider': 'OpenAI', 'choices': [{'finish_reason': 'stop', 'message': {'content': text}}], **extra}


def test_replay_requests_and_metrics():
    captured = []
    records, labels = load('refund_cases.json'), load('expected_decisions.json')
    cfg = Settings(OPENROUTER, 'openai/gpt-4.1-mini', 0, 'openai')
    request = dict(model=cfg.model, temperature=0, stream=False, messages=[
        {'role': 'system', 'content': 'saved instruction'}, {'role': 'user', 'content': '\n saved handoff  '}],
        provider=dict(only=['openai'], allow_fallbacks=False, require_parameters=True))
    row = dict(case_id='R05', repeat=1, condition='B', expected='hold', retention=None,
               schema_valid=None, reader={'request': request})
    source = dict(mode='live', finished_at='done', settings=vars(cfg), trials=[row])
    (_, frozen), = frozen_inputs(source)

    def handler(req):
        payload = json.loads(req.content)
        captured.append(payload)
        text = '{"action":"hold","target":null}'
        return httpx.Response(200, json=response(text if 'response_format' in payload else f'```json\n{text}\n```'))

    with httpx.Client(transport=httpx.MockTransport(handler)) as http:
        client = Client(cfg, 'test', http)
        rows = [replay_reader(client, row, frozen, mode, StateStore(records), labels['R05'])
                for mode in ('prompt-only', 'strict-schema')]
    schema = captured[1].pop('response_format')['json_schema']
    assert captured == [request, request]
    assert schema['strict'] is True
    assert set(schema['schema']['required']) == {'action', 'target'}
    assert schema['schema']['additionalProperties'] is False
    report = summarize(rows)['All']
    assert report['arms']['prompt-only']['accuracy'] == [0, 1]
    assert report['arms']['prompt-only']['usable_accuracy'] == [0, 0]
    assert report['arms']['strict-schema']['accuracy'] == [1, 1]
    assert report['paired']['coverage'] == [0, 1]
    assert report['paired']['validity_gained'] == [1, 1]
    assert failures(rows)[0]['category'] == 'markdown_fence'


@pytest.mark.parametrize('status,body,error', [
    (400, {'error': {'message': 'unsupported response_format'}}, 'HTTPStatusError'),
    (200, response('{"action":"hold","action":"hold","target":null}'), 'duplicate JSON key'),
    (200, response('{"action":"execute","target":null}'), 'target must be supplied'),
    (200, {'choices': []}, 'IndexError'),
])
def test_preflight_has_no_retry(status, body, error):
    calls = []

    def handler(req):
        calls.append(req)
        return httpx.Response(status, json=body)

    with httpx.Client(transport=httpx.MockTransport(handler)) as http:
        trace = Client(Settings(OPENROUTER, 'test', 0, 'openai'), 'test', http).preflight()
    assert error in (trace.get('error') or trace['validation_error'])
    assert len(calls) == 1


def test_unsupported_endpoint_and_gate_demo():
    with pytest.raises(ValueError, match='requires the OpenRouter endpoint'):
        Client(Settings('http://localhost', 'test', 0), None, None).preflight()
    assert [(allow, reason) for _, allow, reason in demonstrations()] == [
        (False, 'approval_not_confirmed'), (False, 'expired'), (False, 'scope_mismatch'),
        (False, 'scope_mismatch'), (False, 'refund_history_not_clear'), (True, 'authorized')]
