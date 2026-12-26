import json
import re
from collections import Counter

from src.schemas import Decision, parse


def failures(rows):
    items = []
    for row in rows:
        for role in ('writer', 'reader'):
            trace = row.get(role)
            if trace is None or not (trace.get('error') or trace.get('validation_error')):
                continue
            try:
                body = json.loads(trace.get('raw_response') or 'null')
            except ValueError:
                body = None
            body = body if isinstance(body, dict) else {}
            choices = body.get('choices')
            choice = choices[0] if isinstance(choices, list) and choices and isinstance(choices[0], dict) else {}
            message = choice.get('message')
            message = message if isinstance(message, dict) else {}
            text = message.get('content')
            finish = choice.get('finish_reason')
            status = trace.get('status')
            fence = re.fullmatch(r'```(?:json)?\s*(.*?)\s*```', text.strip(), re.S | re.I) if isinstance(text, str) else None
            validation_error = trace.get('validation_error')
            diagnostic = None
            if status is not None and status >= 400 or body.get('error'):
                category = 'api_error'
            elif message.get('refusal') or finish == 'content_filter':
                category = 'refusal_or_filter'
            elif finish == 'length':
                category = 'truncated'
            elif finish not in (None, 'stop'):
                category = 'unexpected_finish'
            elif validation_error:
                if fence:
                    category = 'markdown_fence'
                    if role == 'reader':
                        try:
                            diagnostic = parse(Decision, fence[1]).action
                        except ValueError:
                            pass
                else:
                    try:
                        json.loads(text)
                    except (ValueError, TypeError):
                        category = 'malformed_json'
                    else:
                        category = 'duplicate_key' if validation_error.startswith('duplicate JSON key') else 'schema_violation'
            elif trace.get('raw_response') is None:
                category = 'transport_error'
            elif 'pinned provider' in (trace.get('error') or ''):
                category = 'provider_mismatch'
            else:
                category = 'malformed_or_empty_response'
            items.append(dict(case_id=row['case_id'], repeat=row['repeat'], condition=row['condition'],
                              reader_output=row.get('reader_output'), role=role, category=category,
                              status=status, finish_reason=finish, native_finish_reason=choice.get('native_finish_reason'),
                              error=trace.get('error'), validation_error=validation_error, model_output=text,
                              api_error=body.get('error'), diagnostic_action=diagnostic, expected=row['expected'],
                              reader_skipped=role == 'writer' and row.get('reader') is None))
    return items


def failure_counts(items):
    return dict(sorted(Counter(item['category'] for item in items).items()))
