"""Keys for the dashboard and Telegram, in connections.yaml. Git ignores that file. Never print or copy what is in it."""
import os

import track as T

FILE = T.ROOT / 'connections.yaml'


def read(name):
    return (T.rd(FILE) if FILE.exists() else {}).get(name) or {}


def write(name, value):
    data = T.rd(FILE) if FILE.exists() else {}
    data[name] = value
    tmp = FILE.with_suffix('.tmp')
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)  # only this user can read it
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        f.write('# Keys for the dashboard and Telegram. Git ignores this file. Never copy it anywhere.\n\n')
        T.yaml.dump({k: v for k, v in data.items() if v}, f, sort_keys=False)
    tmp.replace(FILE)
