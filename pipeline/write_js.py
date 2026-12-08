"""Serialise a season record as src/data/season-YYYY.js."""
import json

WRAPPER = """(function (root) {{
  var BK = root.BK = root.BK || {{}};
  BK.seasons = BK.seasons || {{}};
  BK.seasons[{year}] = {{
{body}
  }};
}})(typeof window !== 'undefined' ? window : globalThis);
"""


def _dumps(value):
    # ensure_ascii escapes non-ASCII (incl. U+2028) so the output is plain, valid JS.
    return json.dumps(value, ensure_ascii=True, separators=(', ', ': '))


def to_js(record):
    lines = []
    for key, value in record.items():
        if key == 'players':
            players = ',\n'.join('      ' + _dumps(p) for p in value)
            lines.append('    players: [\n' + players + '\n    ]')
        else:
            lines.append(f'    {key}: {_dumps(value)}')
    return WRAPPER.format(year=int(record['year']), body=',\n'.join(lines))
