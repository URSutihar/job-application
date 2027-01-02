#!/usr/bin/env python3
"""Reach the owner through their own Telegram bot when they are away from the screen.

  python3 tools/tg.py connect                 the owner runs this once: links their bot to their Telegram account
  python3 tools/tg.py where                   prints "telegram" if the owner is away, else "screen"
  python3 tools/tg.py away on|off             the owner is leaving or is back
  python3 tools/tg.py ask "question" [--options Submit Hold] [--wait 120] [--after 5]
                                              prints the answer. The question stays open for --wait minutes.
                                              --after 5: you also asked in the chat; send it to Telegram only if 5 minutes pass. Run in the background
                                              --keep: stays open for all of --wait, so they can answer late while you work on something else. Run in the background
  python3 tools/tg.py answered                the owner answered in the chat: cancels what is waiting
  python3 tools/tg.py wait <id>               keep waiting for a question that is still open
  python3 tools/tg.py send "text"             a message that needs no answer
  python3 tools/tg.py file <path> ["text"]    sends a resume, cover letter, or picture of a filled-in form (from documents/<company>/review)
  python3 tools/tg.py inbox [--wait]          prints what the owner sent on their own, if anything. --wait: until a message comes. Run that in the background
                                              In Codex it keeps running and posts each message into the chat that started it, because Codex doesn't notice when a command ends
  python3 tools/tg.py off                     forget the bot

ask and wait return after 9 minutes at most, so give the command a 10 minute limit (with --after or --keep they run until it is over). Exit 3: no answer yet, run wait. Exit 2: the question closed
without an answer. Exit 4: answered in the chat. With --options only one of those answers counts.
Only the linked Telegram account is listened to; anyone else is ignored.
"""
import argparse, contextlib, getpass, io, json, os, pathlib, re, secrets, shutil, subprocess, sys, time, urllib.error, urllib.request

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import track as T  # noqa: E402
import connections  # noqa: E402

DIR = T.BUILD / 'telegram'          # open questions and unread messages
AWAY, OFFSET, LOCK, ANSWERED, LISTENER, BUSY = (DIR / n for n in ('away', 'offset', 'lock', 'answered', 'listener', 'busy'))
CODEX_CHAT = None if os.environ.get('CLAUDECODE') else os.environ.get('CODEX_THREAD_ID')    # Codex sets this for every command it runs
HOLD_MINUTES = 9                    # agents can't keep one command running much longer
API = 'https://api.telegram.org'


class TelegramError(Exception):
    pass


def api(method, token=None, file=None, **params):
    body, kind = json.dumps(params).encode(), 'application/json'
    if file:
        edge = secrets.token_hex(16)
        parts = [f'--{edge}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in params.items()]
        field = 'photo' if method == 'sendPhoto' else 'document'
        parts.append(f'--{edge}\r\nContent-Disposition: form-data; name="{field}"; filename="{file.name}"\r\nContent-Type: application/octet-stream\r\n\r\n'.encode())
        body, kind = b''.join(parts) + file.read_bytes() + f'\r\n--{edge}--\r\n'.encode(), f'multipart/form-data; boundary={edge}'
    token = token or (connections.read('telegram') or sys.exit('Telegram is not connected: the owner runs "python3 tools/tg.py connect" once'))['token']
    req = urllib.request.Request(f'{API}/bot{token}/{method}', data=body, headers={'Content-Type': kind})
    try:
        with urllib.request.urlopen(req, timeout=params.get('timeout', 0) + 20) as r:
            return json.load(r)['result']
    except urllib.error.HTTPError as e:  # never show the address: it contains the token
        try:
            raise TelegramError(json.load(e).get('description')) from None
        except ValueError:
            raise TelegramError(f'error {e.code}') from None
    except OSError as e:
        raise TelegramError(type(e).__name__) from None


def say(text, **extra):
    me = connections.read('telegram')
    text = text.strip() or '(empty)'
    parts = [text[i:i + 4000] for i in range(0, len(text), 4000)]
    for p in parts[:-1]:
        api('sendMessage', chat_id=me.get('user'), text=p)
    return api('sendMessage', chat_id=me.get('user'), text=parts[-1], **extra)


def save(path, data):
    DIR.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(f'.{os.getpid()}.tmp')
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
    tmp.replace(path)


def questions():
    out = []
    for p in sorted(DIR.glob('q-*.json')):
        q = json.loads(p.read_text(encoding='utf-8'))
        if q['until'] < time.time() - (86400 if q.get('answer') is not None else 0):
            p.unlink(missing_ok=True)
        elif q.get('answer') is None:
            out.append((p, q))
    return out


def poll(wait):
    """Fetch new messages once and file them: an answer goes to its question, anything else goes to the inbox.
    Only one process may fetch at a time; the others find their answer in the files. False if someone else is fetching."""
    DIR.mkdir(parents=True, exist_ok=True)
    with open(LOCK, 'w') as lock:
        if fcntl:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                return False
        offset = int(OFFSET.read_text()) if OFFSET.exists() else 0
        for u in api('getUpdates', offset=offset, timeout=wait, allowed_updates=['message', 'callback_query']) if wait else []:
            OFFSET.write_text(str(u['update_id'] + 1))
            with contextlib.suppress(TelegramError):
                handle(u)
    return True


def handle(u):
    owner = connections.read('telegram').get('user')
    tap = u.get('callback_query')
    msg = tap.get('message') if tap else u.get('message')
    if not msg or (tap or msg).get('from', {}).get('id') != owner or msg['chat']['id'] != owner:
        return
    # a message sent before the question was asked can't be its answer
    waiting = [(p, q) for p, q in questions() if tap or q['message'] < msg['message_id']]
    if tap:
        api('answerCallbackQuery', callback_query_id=tap['id'])
        hit = next(((p, q) for p, q in waiting if q['message'] == msg['message_id']), None)
        if not hit:
            return say('That question is closed, so nothing was done.')
        return answer(*hit, hit[1]['options'][int(tap['data'])])
    text = (msg.get('text') or '').strip()
    if not text:
        return say('I can only read text.')
    if text in ('/away', '/back'):
        set_away(text == '/away')
        return say('I\'ll ask you here.' if text == '/away' else 'I\'ll ask on the screen.')
    if text in ('/start', '/help'):
        return say('Answer my questions here, or send a message to the session that is running on your computer. It can\'t start a new one. '
                   '/away and /back say where to ask you. Never send passwords or codes here.')
    replied = (msg.get('reply_to_message') or {}).get('message_id')
    if replied or len(waiting) == 1 and not text.startswith('/'):
        hit = next(((p, q) for p, q in waiting if q['message'] == replied), None) if replied else waiting[0]
        if hit:
            p, q = hit
            if q['options']:
                text = next((o for o in q['options'] if o.lower() == text.lower()), None)
                if not text:
                    return say('Please tap one of the buttons under the question.')
            return answer(p, q, text)
        text = f'(replying to: "{quoted(msg)}") {text}'
    elif len(waiting) > 1 and not text.startswith('/'):
        return say('I have more than one question open. Reply to the one you mean.')
    save(DIR / f't-{u["update_id"]:015d}.json', text)


def quoted(msg):
    """The start of the message the owner replied to, or the part of it they selected."""
    old = msg['reply_to_message']
    return ' '.join(((msg.get('quote') or {}).get('text') or old.get('text') or old.get('caption') or 'a file').split())[:300]


def answer(path, q, text):
    save(path, dict(q, answer=text))
    with contextlib.suppress(TelegramError):
        api('editMessageReplyMarkup', chat_id=connections.read('telegram')['user'], message_id=q['message'])
    say(f'Got it: {text[:200]}')


def set_away(on):
    DIR.mkdir(parents=True, exist_ok=True)
    AWAY.write_text('') if on else AWAY.unlink(missing_ok=True)


def cmd_where(a):
    print('telegram' if AWAY.exists() and connections.read('telegram') else 'screen')


def cmd_ask(a):
    connections.read('telegram') or sys.exit('Telegram is not connected')
    began = time.time()
    while time.time() < began + a.after * 60:   # the owner may still answer in the chat
        stop_if_answered(began)
        time.sleep(1)
    opts = a.options or []
    markup = dict(reply_markup=dict(inline_keyboard=[[dict(text=o, callback_data=str(i))] for i, o in enumerate(opts)])) if opts else {}
    mid = say(a.question, **markup)['message_id']
    save(DIR / f'q-{mid}.json', dict(message=mid, options=opts, until=time.time() + a.wait * 60, answer=None))
    print(f'asked; id {mid}', file=sys.stderr, flush=True)
    wait_for(mid, began, hold=not (a.after or a.keep), quiet=a.keep, label=a.question if a.keep else None)


def stop_if_answered(began, mid=None):
    if ANSWERED.exists() and ANSWERED.stat().st_mtime > began:
        if mid:
            (DIR / f'q-{mid}.json').unlink(missing_ok=True)
            with contextlib.suppress(TelegramError):
                say('Answered on the computer, so this one is closed.', reply_parameters=dict(message_id=mid, allow_sending_without_reply=True))
        print('answered in the chat', file=sys.stderr)
        sys.exit(4)


def cmd_answered(a):
    DIR.mkdir(parents=True, exist_ok=True)
    ANSWERED.touch()


def wait_for(mid, began=None, hold=True, quiet=False, label=None):
    path, began = DIR / f'q-{mid}.json', began or time.time()
    limit = time.time() + HOLD_MINUTES * 60 if hold else float('inf')
    while path.exists():
        q = json.loads(path.read_text(encoding='utf-8'))
        if q.get('answer') is not None:
            path.unlink()
            return print(f'Question: {label}\nAnswer: {q["answer"]}' if label else q['answer'])
        stop_if_answered(began, mid)
        now = time.time()
        if now >= q['until']:
            path.unlink(missing_ok=True)
            if not quiet:
                with contextlib.suppress(TelegramError):
                    say('No answer came, so that question is closed and I stopped there.', reply_parameters=dict(message_id=mid, allow_sending_without_reply=True))
            break
        if now >= limit:
            print(f'no answer yet; run: python3 tools/tg.py wait {mid}', file=sys.stderr)
            sys.exit(3)
        try:
            if not poll(max(1, min(5, int(min(q['until'], limit) - now)))):
                time.sleep(1)
        except TelegramError as e:
            print(f'Telegram: {e}; trying again', file=sys.stderr)
            time.sleep(10)
    print('closed without an answer', file=sys.stderr)
    sys.exit(2)


def cmd_inbox(a):
    if a.wait and CODEX_CHAT:
        return listen_for_codex()
    started_by = parents()
    while all(map(alive, started_by)):
        try:
            if not poll(25 if a.wait else 1):
                time.sleep(1)
        except TelegramError as e:
            if not a.wait:
                raise
            print(f'Telegram: {e}; trying again', file=sys.stderr)
            time.sleep(10)
        if show_new(posted=not a.wait) or not a.wait:
            return


def show_new(posted):
    """Print unread messages. posted: also those already posted into a Codex chat, in case it was too busy to see them."""
    found = sorted([*DIR.glob('t-*.json'), *(DIR.glob('p-*.json') if posted else [])], key=lambda p: p.name[2:])
    for p in found:
        with contextlib.suppress(FileNotFoundError):  # another command just showed it
            text, at = json.loads(p.read_text(encoding='utf-8')), time.strftime('%H:%M', time.localtime(p.stat().st_mtime))
            p.unlink()
            print(f'[already posted into the chat at {at}] {text}' if p.name.startswith('p-') else text, flush=True)
    return found


def codex():
    """The Codex program, to post into a chat with "codex queue": the one running this, else the installed one."""
    names = []
    if os.name == 'posix':
        names = [subprocess.run(['ps', '-o', 'comm=', '-p', str(p)], capture_output=True, text=True).stdout.strip() for p in parents()]
        names = [n for n in names if os.path.basename(n) == 'codex' and os.path.isabs(n)]
    for path in [*names, shutil.which('codex')]:
        if path and not path.lower().endswith(('.cmd', '.bat')):  # those can garble a message
            with contextlib.suppress(OSError, subprocess.TimeoutExpired):
                if subprocess.run([path, 'queue', '--help'], capture_output=True, timeout=30).returncode == 0:
                    return path
    sys.exit('can\'t post into this Codex chat: "codex queue" was not found. Update Codex, or see "In Codex" in workflow/11-telegram.md')


def listening(chat):
    """Whether a listener is running for this Codex chat."""
    pid, _, its_chat = (LISTENER.read_text() if LISTENER.exists() else '').partition(' ')
    return pid.isdigit() and its_chat == chat and alive(int(pid))


def busy(chat):
    """Whether Codex is in the middle of a turn in this chat, so that its next step will pick the message up (cmd_hook)."""
    with contextlib.suppress(OSError):
        return listening(chat) and BUSY.read_text() == chat and time.time() - BUSY.stat().st_mtime < 300
    return False


def cmd_hook(a):
    """Run by Codex itself (.codex/hooks.json): hands over unread messages between two steps, without waiting for the turn to end."""
    try:
        d = json.load(sys.stdin)
        event, chat = d.get('hook_event_name'), d.get('session_id')
        if not chat or d.get('agent_id') or not listening(chat):    # another chat, or a subagent
            return
        if event in ('Stop', 'Interrupt'):
            return BUSY.unlink(missing_ok=True)
        BUSY.write_text(chat)
        new = []
        for p in sorted(DIR.glob('t-*.json')):
            with contextlib.suppress(FileNotFoundError):
                text = json.loads(p.read_text(encoding='utf-8'))
                p.replace(p.with_name('p' + p.name[1:]))
                new.append(text)
        if new:
            print(json.dumps({'hookSpecificOutput': {'hookEventName': event, 'additionalContext':
                              'From the owner, on Telegram, while you work. Acknowledge with tg.py send before your next step, then act on it:\n' + '\n'.join(map(str, new))}}))
    except (ValueError, OSError):
        pass    # never get in the way of Codex's own work


def post_to_codex(path):
    """Post unread messages into the chat, which starts Codex if it is idle. What went wrong, or None."""
    if busy(CODEX_CHAT):
        return None
    for p in sorted(DIR.glob('t-*.json')):
        text = json.loads(p.read_text(encoding='utf-8'))
        try:
            r = subprocess.run([path, 'queue', '--thread', CODEX_CHAT, f'--message=From the owner, on Telegram: {text}'], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired) as e:
            return type(e).__name__
        if r.returncode:
            return (r.stderr.strip().splitlines() or ['error'])[-1][:300]
        p.replace(p.with_name('p' + p.name[1:]))
        print('posted a message into the chat', flush=True)
    return None


def listen_for_codex():
    path, started_by, told, me = codex(), parents(), False, f'{os.getpid()} {CODEX_CHAT}'
    try:
        poll(1)
    except TelegramError as e:
        sys.exit(f'Telegram: {e}. Codex may be blocking the internet: run this command again outside the sandbox, with the owner\'s approval')
    LISTENER.write_text(me)    # the newest one listens; older ones stop
    print('listening; messages will be posted into this chat', flush=True)
    while all(map(alive, started_by)) and LISTENER.exists() and LISTENER.read_text() == me:
        for p in DIR.glob('p-*.json'):
            if p.stat().st_mtime < time.time() - 86400:
                p.unlink(missing_ok=True)
        bad = post_to_codex(path)
        try:
            if bad and not told:
                say('Your message arrived, but I couldn\'t post it into the Codex chat. I\'ll keep trying.')
            if bad:
                print(f'not posted: {bad}', file=sys.stderr, flush=True)
                time.sleep(10)
            told = bool(bad)
            if not poll(25):
                time.sleep(1)
        except TelegramError as e:
            print(f'Telegram: {e}; trying again', file=sys.stderr)
            time.sleep(10)


def ask_for_codex(a):
    """ask --after in Codex: post how it ended into the chat, since Codex doesn't notice when the command ends."""
    path, out, code = codex(), io.StringIO(), 0
    try:
        with contextlib.redirect_stdout(out):
            cmd_ask(a)
    except SystemExit as e:
        code = e.code
    if code not in (0, 2):
        sys.exit(code)
    text = f'the answer to "{a.question}" is: {out.getvalue().strip()}' if not code else f'no answer came to "{a.question}", so it is closed'
    save(DIR / f't-{int(time.time() * 1000):015d}.json', text)    # if it can't be posted now, the inbox still has it
    bad = post_to_codex(path)
    print(text if not bad else f'{text} (not posted: {bad})')


def parents():
    """The processes that started this one. When one is gone, so is the session."""
    if os.name != 'posix':
        return []
    out, pid = [], os.getppid()
    while pid > 1:
        out.append(pid)
        r = subprocess.run(['ps', '-o', 'ppid=', '-p', str(pid)], capture_output=True, text=True)
        pid = int(r.stdout.strip() or 0)
    return out


def alive(pid):
    if os.name != 'posix':    # there, asking would end the process
        return True
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass
    return True


def cmd_file(a):
    path, allowed = pathlib.Path(a.path).resolve(), (T.ROOT / 'documents').resolve()
    kinds = {'resumes': ('.pdf', '.docx'), 'cover-letters': ('.pdf', '.docx'), 'review': ('.jpg', '.png')}
    if allowed not in path.parents or path.suffix not in kinds.get(path.parent.name, ()) or not path.is_file():
        sys.exit('only a PDF or Word file in documents/<company>/resumes or cover-letters, or a picture in documents/<company>/review, can be sent')
    api('sendPhoto' if path.parent.name == 'review' else 'sendDocument', file=path, chat_id=connections.read('telegram').get('user'), caption=a.text)
    print('sent')


def cmd_connect(a):
    print('In Telegram, open @BotFather, send /newbot and follow it. It gives you a token.')
    token = getpass.getpass('Paste the token (it stays hidden): ').strip()
    try:
        bot = api('getMe', token)
        if api('getWebhookInfo', token).get('url'):
            sys.exit('this bot is already used by something else; make a new one')
        code = secrets.token_hex(4)
        print(f'Now open https://t.me/{bot["username"]} and send it this code: {code}')
        offset, until = 0, time.time() + 600
        while time.time() < until:
            for u in api('getUpdates', token, offset=offset, timeout=20, allowed_updates=['message'], ) or []:
                offset = u['update_id'] + 1
                m = u.get('message') or {}
                if (m.get('text') or '').strip() == code and m['chat']['type'] == 'private':
                    connections.write('telegram', dict(token=token, user=m['from']['id']))
                    DIR.mkdir(parents=True, exist_ok=True)
                    OFFSET.write_text(str(offset))
                    say('Connected. I\'ll ask you here when you\'re away from the screen. Never send passwords or codes here.')
                    return print('connected')
    except TelegramError as e:
        sys.exit(f'not connected: {e}')
    sys.exit('no code arrived in 10 minutes; run connect again')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest='cmd', required=True)
    for n in ('connect', 'where', 'answered', 'off', 'hook'):
        sp.add_parser(n)
    sp.add_parser('away').add_argument('state', choices=('on', 'off'))
    sp.add_parser('wait').add_argument('id', type=int)
    sp.add_parser('inbox').add_argument('--wait', action='store_true')
    sp.add_parser('send').add_argument('text')
    x = sp.add_parser('file')
    x.add_argument('path'); x.add_argument('text', nargs='?', default='')
    x = sp.add_parser('ask')
    x.add_argument('question'); x.add_argument('--options', nargs='+'); x.add_argument('--wait', type=float, default=120); x.add_argument('--after', type=float, default=0); x.add_argument('--keep', action='store_true')
    args = ap.parse_args()
    try:
        {'connect': cmd_connect, 'where': cmd_where, 'answered': cmd_answered, 'ask': lambda a: ask_for_codex(a) if a.after and CODEX_CHAT else cmd_ask(a), 'wait': lambda a: wait_for(a.id), 'inbox': cmd_inbox, 'hook': cmd_hook, 'file': cmd_file, 'send': lambda a: say(a.text) and print('sent'),
         'away': lambda a: set_away(a.state == 'on'), 'off': lambda a: connections.write('telegram', None)}[args.cmd](args)
    except TelegramError as e:
        sys.exit(f'Telegram: {e}')
