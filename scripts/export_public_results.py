import argparse
import csv
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.evaluator import metrics
from src.state_store import FACTS


def main():
    parser = argparse.ArgumentParser(description='Export outcomes without raw request or response traces.')
    parser.add_argument('run', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    run = json.loads((args.run / 'raw_results.json').read_text(encoding='utf-8'))
    rows = run['trials']
    if not run.get('finished_at') or len(rows) != run['scheduled_trials']:
        parser.error('expected a complete run')
    if args.output.resolve() == args.run.resolve():
        parser.error('choose a separate public output directory')
    args.output.mkdir(parents=True, exist_ok=True)
    fields = ('case_id', 'repeat', 'condition', 'expected', 'action', 'schema_valid',
              'reference_authorized', 'simulated_execution', 'gate_reason')
    with (args.output / 'trials.csv').open('w', newline='', encoding='utf-8') as file:
        writer = csv.writer(file)
        writer.writerow((*fields, 'decision_usable', *(f'retained_{k}' for k in FACTS)))
        for row in rows:
            writer.writerow([*(row[k] for k in fields), row['action'] is not None,
                             *((row['retention'] or {}).get(k) for k in FACTS)])
    with (args.output / 'metrics.csv').open('w', newline='', encoding='utf-8') as file:
        writer = csv.DictWriter(file, fieldnames=['condition', 'metric', 'count', 'total', 'rate'])
        writer.writeheader()
        writer.writerows(metrics(rows))
    for name in ('comparison.png', 'handoff-reels.png'):
        shutil.copyfile(args.run / name, args.output / name)


if __name__ == '__main__':
    main()
