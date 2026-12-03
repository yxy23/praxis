# Orca extension

Optional. Praxis is whole without it: terminal commands are core (`bots/terminal.yaml`), and the workflow engine's
Orca terminal routes are the engine's own. This extension keeps the Orca bots a home expects in step with their roles,
and lists every change only the owner can make.

## What Orca allows a program (1.4.273, read from its help)

| A program can | Only the owner's click can | Nothing from outside can |
|---|---|---|
| read bots (`orca bot list --json`), a bot's chats, automations | create a bot (`bot create --offer` puts a card in a chat; it is created only when the owner presses Create bot) | set a bot's account (the only command is machine-wide) |
| write a bot's page, `SOUL.md` in the bot's folder under `~/.orca/bots` (the folder whose `bot.json` holds the id Orca lists; its name is Orca's choice, not the bot's display name) (documented as a file, not as an interface for outside writers) | remove, pause or rename a bot; set its agent, model or effort | set a bot's working folder (a bot runs in its own folder) |
| | make a group room and add its members | read a bot's model; create a room or read who is in one |

## What it writes, and when

- **Each existing bot's page**, in Orca's shape: a first paragraph (the role and one sentence of its
  Responsibility, nothing private: Orca shows it on every client), `## How I work` (read the home's `ENTRY.md` and the
  role's files by absolute path), a Model line from `models.yaml`, one paragraph per room the bot is listed in, and
  the generated mark as the last line. Written only by `px sync` (the step "Orca bots"), only for a bot on this
  computer, only once its first turn has ended, only while Orca is the version `px connect orca` last saw, and only
  over a page this extension wrote (the hash of its whole bytes in `<home>/state/orca/record.json`) or one the owner
  adopted (`px connect orca --adopt NAME`). A page changed since is named and left. Each write is read back through
  `orca bot list`.
- **`<home>/state/orca/pending.md`**, one line per click only the owner can make: Create (the exact offer line, and
  from which kind of bot's chat), Remove (with automations still bound), Agent, Model: confirm (until
  `px connect orca --confirmed NAME`), Room, Adopt, Set up (a mapped bot its owner has not set up yet in Orca; nothing
  is written to it; one not in the map is left alone). `px status` shows the count and names each bot not set up yet.

It makes no call but `status`, `bot list`, `bot chats` and `automations list`. It creates, removes and changes no bot,
room, automation, tool or account, and posts nothing. The room doorway below, when the home uses one, also hands the
engine's notices to the doorway bot in its room (`orchestration send`), and nothing else.

## The map

`bots/orca.yaml`, written by `px connect orca --roles ID,...` (or by hand):

    extension: orca
    bots:
      - role: coordinator
        name: Alex
        route: frontier          # a routing class from models.yaml
        provider: anthropic      # optional: a pin; a bot on the other agent gets an Agent click and refuses work
    rooms:
      - {name: Desk, members: [Alex], purpose: the weekly plan}

A 5.0 entry whose `channels:` leave out `chat` is a terminal command only, not a bot. A retired bot is one the role
registry lists under a role's `formerly`: its page says who took over, and it gets a Remove click.

`px disconnect orca` rewrites each page this extension wrote to a short "not connected to Praxis" page, removes the
map it wrote (keeping its terminal commands in `bots/terminal.yaml` when there is none), and names the bots to
remove by hand. It deletes nothing in Orca.

## The workflow command, and the room doorway (optional)

The owner starts and steers a workflow job from any bot, in a group or in the bot's own chat, by calling the command
(the public skill `workflow`): `/workflow plan: <request>`, then `/workflow approve`, `/workflow send back <words>`,
`/workflow stop` or `/workflow status` (`workflow:` works as well as `/workflow`; `<job> vN` goes before the word
when more than one of that chat's checkpoints waits). The bot runs `px job take` (with the room message id in a
group) and posts exactly what it prints. The engine stays the record; the chat is a way in. Without it everything
works by typed `px job` commands.

- **What counts as his:** only the turn calling now, in the record of the session running the command (Claude
  Code's transcript or Codex's session record, the session named by the agent itself), and only when Orca's own
  record of the calling chat names that session; otherwise nothing is taken and the typed `px job` commands stay the
  way. In a group, the turn Orca delivers as "Original human instruction (room message <id>)". In the bot's own chat,
  his turn, with Orca's context blocks set aside; mail from bots and workers, item mail, notices, memory tidy-ups and
  a turn with a part not read (an image) are refused, and no older message is taken instead. Each message counts
  once. Ordinary talk is never an answer: a message counts only when it calls the command.
- **A job belongs to the bot and chat it was started in:** answers, the bare words and `status` count only there, a
  job of another chat is refused, naming both, and every notice goes back there.
- **A terminal session:** a plan may start there, bound to the session; answers stay his own typed `px job answer`,
  because what reaches a terminal is recorded like his keys whoever sent it, and notices are named as not told.
- **The engine's word decides:** the chat is told what the engine recorded, never only what a command printed (a
  busy engine records nothing, and the chat is told so). A stop from a chat answers only a version still waiting.
- **The engine's notices:** the home's `engine.json` names the notifier, `"notifier": ["python3", "<tree>/extensions/
  orca/room.py", "notify", "--home", "<home>"]`. A checkpoint shown, a run ended or a plan not made is handed to the
  bot in the chat the job came from (`orca orchestration send --to bot:<bot> --chat <chat>`); one that could not be
  delivered is named by `px job status`.
- **Rooms the map names** (`rooms:` in `bots/orca.yaml`, `doorway: <bot>`) keep working as before, with no command
  word needed there; the doorway bot's page tells it, and one doorway may stand in several rooms, each its own.
- Only Claude and Codex agents are read; another kind of agent is refused until its record has been read and found
  as strict.

What is recorded, and the limits, are in `room.py`.
