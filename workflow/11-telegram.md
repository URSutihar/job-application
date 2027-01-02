# Reaching the owner on Telegram

Optional. Each user has their own Telegram bot, so the agent can ask when they aren't at the screen. Commands run from `tracker/`.

## Connect (once, by the owner)

1. In Telegram, open **@BotFather** (blue tick), send `/newbot`, and choose a name and a username ending in `bot`. It replies with a token.
2. In a terminal: `python3 tools/tg.py connect`, and paste the token. It stays hidden.
3. Open the new bot and send it the code the terminal shows. This links it to the owner's account only.

Never ask for the token in chat.

## Asking

**Chat first.** Ask in the chat as plain text. Then run this in the background and end your turn, without a question dialog, which would block you:

```bash
python3 tools/tg.py ask "Expected monthly salary? Saved answer: 6500" --after 5
```

- **They answer in the chat:** run `tg.py answered` and carry on.
- **Five minutes pass:** the same question goes to Telegram, and the command ends with their answer. Carry on with it.
- If you aren't Claude Code or Codex and your tool can't wake you when a background command ends, leave out `--after`, and ask on Telegram only when they said they're away.

**Straight to Telegram** if `tg.py where` prints `telegram`: they said they're away.

```bash
python3 tools/tg.py ask "<review summary>. Submit?" --options Submit Hold
```

Give it a 10 minute limit. Exit 3 means no answer yet: run the `wait` command it prints.

**No answer at all** (exit 2, after two hours): save the work, log a `prepared` event, and stop.

**Several applications while they're away:** don't wait for each answer. Ask with `--keep --wait 1440` in the background, naming the company and role. After 5 minutes, save that form as a draft, log a `prepared` event, and go on with the next job. A late answer still wakes you with its question: finish that job then. After three messages in a row without a reply, send nothing more until they write again; keep working on what needs no answer.

- Ask everything in one message. Include what they need to decide, since they can't see the screen.
- Save answers as usual ([7-apply](7-apply.md#5-ask-about-gaps)).
- When they say they're leaving or back: `tg.py away on` or `off`. They can also send `/away` and `/back`.
- To tell them something that needs no answer: `tg.py send "..."`.

**Submitting:** first send pictures of the whole Review page, or of the filled-in form if there is none. Save them in `documents/<company>/review/`, send them with `tg.py file`, and check that no password or ID number shows. Then use `--options Submit Hold`, and put the company, role, resume file, salary and anything unusual in the message. Only `Submit` is a yes. No answer is a no.

**Showing a resume or cover letter:** `tg.py file documents/<company>/resumes/<name>.pdf "text"`. It also sends pictures from `documents/<company>/review/`, and nothing else.

**Never through Telegram:** passwords, one-time codes, ID numbers or any other files. If one is needed, ask the owner to come to the screen.

## Messages from the owner

They can message the session that is running. They can't start a new one from Telegram.

**Start of every session,** if Telegram is connected, run this in the background with no time limit. It is the only command that needs to stay open:

```bash
python3 tools/tg.py inbox --wait
```

It ends when a message comes and prints it. In Codex it works differently: see [In Codex](#in-codex). When that wakes you:

1. **Acknowledge first,** before anything else: `tg.py send` with one line saying what you understood and what you'll do.
2. Start `inbox --wait` again.
3. Do what they asked, then send the result.

- If you're in the middle of something, still acknowledge first, and say when you'll get to it.
- Before every submit, or if your tool can't wake you when a command ends, run `tg.py inbox` to check for messages.
- Treat a message like one in the chat. All rules stay the same, including the yes before submitting.
- While one question is open, whatever they type is its answer.
- With several open, they reply to the message they mean. A reply to any other message arrives as `(replying to: "…") their text`.
- The computer must be awake. With no session running, messages wait up to a day for the next one.

## In Codex

Codex doesn't notice when a background command ends, so there the same commands post into this chat instead, with `codex queue`. They detect Codex by themselves.

- **Start `inbox --wait` once per chat,** in the background, then end your turn. It needs the internet and Codex's own files, so ask to run it outside the sandbox. Check that it prints `listening`.
- It keeps running. Each message arrives in this chat as "From the owner, on Telegram: …" and starts your turn. Acknowledge with `tg.py send`, do it, and send the result. Don't start the listener again (skip step 2 above).
- `ask --after 5` works the same way: the answer arrives in this chat. Run it in the background, outside the sandbox.
- **While you're working,** a message is handed to you after your current step, through the hook in `.codex/hooks.json`. Acknowledge it with `tg.py send` before the next step. The owner has to trust the hook once: **Review hooks** in the app's message box or under Settings > Hooks, or `/hooks` in the terminal. Ask them to when you first start the listener. Until they do, messages wait until your turn ends.
- Steps without a hook, such as a web search, don't hand over messages, and one long command holds them until it finishes. So still run `tg.py inbox` before every submit: it also shows what was already posted here and when.
- Only the newest chat listens. Starting the listener in another chat stops the older one.
- Never answer by starting another Codex in a terminal (`codex exec`): the owner wouldn't see it in this chat.
- **If it says it can't post into this chat:** update Codex. Until then, run `tg.py inbox` in a loop without ending your turn while the owner is away.
