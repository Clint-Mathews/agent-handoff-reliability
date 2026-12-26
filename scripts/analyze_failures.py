import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.evaluator import write_json
from src.failures import failures


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', type=Path, default=Path('results/raw_results.json'))
    parser.add_argument('--output-dir', type=Path, default=Path('results/failure-analysis-v1'))
    args = parser.parse_args()
    run = json.loads(args.source.read_text(encoding='utf-8'))
    items = failures(run['trials'])
    counts = Counter((i.get('reader_output') or 'original', i['condition'], i['role'], i['category']) for i in items)
    attempts = Counter((r.get('reader_output') or 'original', r['condition'], role)
                       for r in run['trials'] for role in ('writer', 'reader') if r.get(role) is not None)
    diagnostic = [i for i in items if i['diagnostic_action'] is not None]
    args.output_dir.mkdir(parents=True, exist_ok=False)
    write_json(args.output_dir / 'failure_analysis.json', dict(source=str(args.source), mode=run['mode'],
               scheduled=len(run['trials']), attempts=[[*k, v] for k, v in sorted(attempts.items())],
               counts=[[*k, v] for k, v in sorted(counts.items())], failures=items))
    lines = [f'# Failure analysis — {run["mode"]}', '', f'Source: `{args.source}`. '
             f'{len(items)} failed calls / {sum(attempts.values())} attempted calls.', '',
             '| Arm | Condition | Stage | Category | Failed / attempted |', '|---|---|---|---|---:|']
    for (arm, cond, role), total in sorted(attempts.items()):
        matching = [(category, n) for (a, c, s, category), n in sorted(counts.items()) if (a, c, s) == (arm, cond, role)]
        lines.extend(f'| {arm} | {cond} | {role} | {category} | {n}/{total} |'
                     for category, n in matching or [('none', 0)])
    lines += ['', f'Diagnostic-only inspection: {sum(i["diagnostic_action"] == i["expected"] for i in diagnostic)}'
              f'/{len(diagnostic)} valid fenced payloads had the expected action. No scores were changed.', '',
              f'Writer failures that skipped a reader: {sum(i["reader_skipped"] for i in items)}.', '',
              'The JSON companion contains per-call evidence.']
    (args.output_dir / 'failure_analysis.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
