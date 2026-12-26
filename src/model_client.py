import json
from dataclasses import dataclass
from datetime import datetime, timezone
from time import perf_counter

import httpx

from src.schemas import Decision, parse

OPENROUTER = 'https://openrouter.ai/api/v1'
READER_MODES = ('prompt-only', 'strict-schema')


def schema_format(model, name):
    # Use the portable subset; bounds, patterns and cross-field rules remain local.
    def portable(node):
        if isinstance(node, list):
            return [portable(item) for item in node]
        if isinstance(node, dict):
            return {k: portable(v) for k, v in node.items()
                    if k not in {'title', 'pattern', 'exclusiveMinimum'}}
        return node

    return {'type': 'json_schema', 'json_schema': dict(
        name=name, strict=True, schema=portable(model.model_json_schema()))}


def decision_format():
    return schema_format(Decision, 'refund_decision')


def now():
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class Settings:
    endpoint: str
    model: str
    temperature: float
    provider: str | None = None
    timeout: float = 60


class Client:
    def __init__(self, settings, key, http, mock=False):
        self.settings, self.key, self.http, self.mock = settings, key, http, mock

    def call(self, system, content, mock_reply=None, *, reader_output='prompt-only'):
        cfg = self.settings
        request = dict(model=cfg.model, temperature=cfg.temperature, stream=False,
                       messages=[dict(role='system', content=system), dict(role='user', content=content)])
        if cfg.endpoint == OPENROUTER and not self.mock:
            request['provider'] = {'allow_fallbacks': False, 'require_parameters': True}
            if cfg.provider:
                request['provider']['only'] = [cfg.provider]
        return self.send(request, mock_reply, reader_output=reader_output)

    def send(self, request, mock_reply=None, *, reader_output='prompt-only'):
        cfg = self.settings
        if reader_output not in READER_MODES:
            raise ValueError(f'unsupported reader mode: {reader_output}')
        if reader_output == 'strict-schema':
            if cfg.endpoint != OPENROUTER:
                raise ValueError('strict-schema requires the OpenRouter endpoint')
            request = {**request, 'response_format': decision_format()}
        url = cfg.endpoint + '/chat/completions'
        trace = dict(request=request, url=None if self.mock else url, started_at=now(),
                     status=None, raw_response=None, usage=None, content=None, error=None)
        start = perf_counter()
        try:
            if self.mock:
                trace['raw_response'] = json.dumps({'model': 'mock-fixture', 'choices': [
                    {'message': {'content': mock_reply}, 'finish_reason': 'stop'}]})
            else:
                headers = {'Authorization': f'Bearer {self.key}'} if self.key else {}
                response = self.http.post(url, json=request, headers=headers, timeout=cfg.timeout)
                trace.update(status=response.status_code, raw_response=response.text)
                response.raise_for_status()
            body = json.loads(trace['raw_response'])
            trace.update(usage=body.get('usage'), response_model=body.get('model'), provider=body.get('provider'))
            if body.get('error'):
                raise ValueError('provider returned an error object')
            choice = body['choices'][0]
            text = choice['message']['content']
            if choice.get('finish_reason') not in (None, 'stop') or choice['message'].get('refusal'):
                raise ValueError('completion was interrupted or refused')
            if reader_output == 'strict-schema' and not self.mock and cfg.provider:
                if str(trace['provider']).casefold() != cfg.provider.casefold():
                    raise ValueError('response did not identify the pinned provider')
            if not isinstance(text, str) or not text.strip():
                raise ValueError('no non-empty assistant text')
            trace['content'] = text
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
            trace['error'] = f'{type(exc).__name__}: {exc}'
        trace.update(finished_at=now(), latency_ms=(perf_counter() - start) * 1000)
        return trace

    def preflight(self):
        trace = self.call('Return a hold decision with a null target.', 'Preflight only.',
                          '{"action":"hold","target":null}', reader_output='strict-schema')
        if trace['error'] is None:
            try:
                if parse(Decision, trace['content']).action != 'hold':
                    raise ValueError('unexpected preflight action')
            except ValueError as exc:
                trace['validation_error'] = str(exc)
        return trace
