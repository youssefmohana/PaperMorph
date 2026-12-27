"""Rounds 2 and 3: what each run cost, read from the logs of the agents; the same method for both sides. usage: cost.py LOGDIR > cost.json"""
import datetime as D
import json
import pathlib
import re
import sys

PRICE = {'input_tokens': 1.25, 'cache_creation_input_tokens': 1.25, 'cache_read_input_tokens': 0.1, 'output_tokens': 5}  # in units of one input token
HELD = ('input_tokens', 'cache_creation_input_tokens', 'cache_read_input_tokens')
out = {}
for f in sorted(pathlib.Path(sys.argv[1]).glob('agent-*.jsonl')):
    times, use, tools, name = [], {}, 0, None
    for line in f.open(encoding='utf8', errors='replace'):
        try:
            j = json.loads(line)
        except ValueError:
            continue
        if name is None and (m := re.search(r'bench/R\d/runs/([\w.-]+)/prompt', line)):
            name = m[1]
        m = j.get('message') or {}
        if m.get('usage'):  # from the first to the last answer of the agent; older lines at the top of a log belong to its parent
            times.append(D.datetime.fromisoformat(j['timestamp'].replace('Z', '+00:00')))
            use[m['id']] = m['usage']
        if isinstance(m.get('content'), list):
            tools += sum(c.get('type') == 'tool_use' for c in m['content'] if isinstance(c, dict))
    if not name or not use:
        continue
    u = list(use.values())
    held = lambda x: sum(x.get(k) or 0 for k in HELD)
    end = held(u[-1]) + (u[-1].get('output_tokens') or 0)
    out[name] = {'end': end, 'net': end - held(u[0]), 'priced': round(sum((x.get(k) or 0) * w for x in u for k, w in PRICE.items())), 'output': sum(x.get('output_tokens') or 0 for x in u),
                 'minutes': round((max(times) - min(times)).total_seconds() / 60, 1), 'tools': tools}
print(json.dumps(out, indent=1))
