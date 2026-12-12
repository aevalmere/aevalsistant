# How Aevalsistant works

For anyone changing the code. The [README](../README.md) covers what the app does from the user's
side; this covers how. The exe is about 600 KB with no dependencies, and the built-in updater reads
releases of `aevalmere/aevalsistant`.

## What it is

A Windows tray app, and a macOS menu bar app (see "The Mac app" below), for people running several
AI agents at once: Claude Code, Codex, Gemini CLI, Copilot CLI, Cursor, Windsurf, OpenCode, and the
Claude and ChatGPT desktop chats. It does two things:

1. Keeps the PC awake while any agent is working, so sleep does not cut off a long run.
2. Drops a notification card from the top center of the screen when an agent finishes or needs
   input. The top row is the session whose status just changed. Under it, every other known session
   is listed with its state ("needs you", "done 3m ago", "working 12m", "2 subagents running").
   Clicking a row focuses that session's window. Pressing Alt+Tab while the card is showing focuses
   the top session's window.

The card is excluded from screenshots and screen sharing, never takes keyboard focus, and its
auto-hide countdown only runs while the user is at the keyboard. Visual style comes from the
owner's profile picture (warm cream, slate, blush); see DESIGN.md.

## Where it tracks sessions

| Agent | Mechanism | File the app edits or owns | One-time step for the user |
|---|---|---|---|
| Claude Code (terminal, VS Code, JetBrains IDEs, desktop app Code tab) | Hooks | `~/.claude/settings.json` | Restart open sessions |
| Codex CLI and IDE extension | Hooks | `~/.codex/hooks.json` | Run `/hooks` in Codex to trust them |
| Gemini CLI | Hooks (synchronous, timeout in ms) | `~/.gemini/settings.json` | Restart open sessions |
| Copilot CLI | Hooks, camelCase events; the event name is passed on the command line because the payload lacks it | `~/.copilot/hooks/aevalsistant.json` (owned) | Restart open sessions |
| Cursor | Hooks, flat format; must answer `{"continue":true}` on stdout | `~/.cursor/hooks.json` | None |
| Windsurf Cascade | Hooks, flat format with a `powershell` command | `~/.codeium/windsurf/hooks.json` | None |
| OpenCode | JS plugin that spawns the exe with Bun.spawn | `~/.config/opencode/plugins/aevalsistant.js` (owned) | Restart OpenCode |
| Claude desktop chat, ChatGPT desktop | UI Automation: looks for a Stop button | none | None |

Hooks are added only for agents whose config folder exists. The app checks again every 10 minutes.
Claude Code is the exception: its folder is created if missing.

Not tracked: cloud sessions of any agent, browser tabs (a browser extension was built and then
dropped at the owner's request), background shell commands, Aider (it has only a "waiting for
input" command, with no start signal), and Cline (its hook format could not be confirmed).

## How it works

- **Hooks.** Each agent gets one entry per lifecycle event that runs
  `Aevalsistant.exe --hook <agent> [event]`. Claude Code keeps the bare `--hook` form. Claude Code
  gets UserPromptSubmit, Stop, StopFailure, Notification, SubagentStart, SubagentStop, and
  SessionEnd, all async except SessionEnd. Existing hooks are kept, and every edited file is backed
  up once as `<name>.aevalsistant.bak`. The specs for all agents live in `src/Agents.cs`.
- **Adapters.** `Agents.Normalize` maps each agent's payload onto Claude Code's event names, plus two
  additions: Interrupt (stopped by the user, no notification) and AgentText (reply text that arrives
  before Stop, used by Cursor). Session ids are prefixed with the agent ("codex:…"). When a payload
  has no folder, the hook process's working folder is used, but never over a folder the session
  already has.
- **Hook client.** The `--hook` process reads the hook JSON from stdin. It walks its parent process
  chain to find two things: the agent's own long-lived process, used to notice when the agent exits,
  and the window hosting it. Cursor and Windsurf get no process, because their helpers can be
  short-lived, and rely on the timeout instead. It labels the host app and sends everything to the
  tray app over a named pipe. It exits immediately when the tray app is
  not running, and always exits 0 so Claude Code is never blocked.
- **Finding the window.** First the console route: a classic console window, or the Windows
  Terminal window that owns the pseudo console. Otherwise, the nearest ancestor process with visible
  windows (Code.exe, studio64.exe, Claude.exe). If that process has several windows, it picks the one
  whose title contains the project folder name.
- **Session states.** Working from UserPromptSubmit until Stop or StopFailure. A permission prompt
  marks the session "needs you" but keeps it working. Subagents are tracked by agent id from
  SubagentStart to SubagentStop; a background subagent keeps the session busy after the parent's turn
  ends. Async hooks can arrive out of order, so prompt and stop events are ordered by the hook
  process start time.
- **Hierarchy.** The hook client also records the next agent process above the session's own one
  in the process tree. When that matches another session's agent process, the new session is that
  one's child: `claude -p` or `codex exec` run from a Claude Code session's shell. `SessionBook.Tree`
  orders sessions (needs you, done, working) and puts each one's subagents and child sessions one
  level under it; the card and the tray menu both draw from it.
- **Background notifications.** A `ToastRequest` is marked `Background` when it comes from a child
  session, from a second Stop with no prompt in between (the agent took a turn on its own, usually
  because a background subagent reported back), or from the last background subagent finishing
  after the turn ended. `Settings.Wants` drops background finishes by default and keeps background
  "needs you" cards. Each background setting also needs its parent setting on.
- **Cleanup sweep, every 5 seconds.** It drops a session when its Claude process has exited. It
  marks a session idle when the transcript ends in "[Request interrupted by user]" (Esc skips the
  Stop hook). It also marks a session idle after 45 minutes with no hook event and no transcript
  write. Subagents get the same 45-minute rule, checked against their own transcript at
  `<session>/subagents/agent-<id>.jsonl`.
- **Chat apps.** `src/Chats.cs`. A WinEvent hook notices when Claude.exe or ChatGPT.exe loses the
  foreground. A worker thread then looks in that window's UI Automation tree for a button named
  "Stop response", "Stop streaming", "Stop generating", or "Stop". If it finds one, it starts a
  "Chat" session and rechecks every 2.5 seconds. Two misses in a row end the session: a notification
  if the app is in the background, a quiet stop if it is in front. Windows that already have a busy
  hook session are skipped, so the desktop app's Code tab is not counted twice. If UI Automation
  fails to load, or anything else goes wrong on the watcher thread, chat watching turns itself off
  and says why in the menu and in Settings.
- **Keep-awake.** A named power request ("Aevalsistant: AI agents are running", visible in
  `powercfg /requests`) while any session is busy, unless the main keep-awake setting is off. Under
  it: keep the screen on, and, on PCs with a lid, set the lid action to "Do nothing" while agents
  run. The lid change is restored afterwards, and also on the next launch after a crash. Windows
  only applies a lid action when the lid moves, so `LidWatcher` follows the lid switch: if it is
  still shut a minute after the agents finish, the app runs the saved action itself (sleep or
  hibernate).
- **Settings.** `src/SettingsWindow.cs` is a themed page of toggles, choices, buttons, and notes;
  a row added with a parent toggle is indented under it and shown only while it is on. Toggles can
  also be inserted after another row and removed while the window is open, for the watched-app
  list. `TrayApp` fills it in and applies each change at once; `settings.ini` stores it.
- **Watched apps.** `Settings.WatchApps` holds process names with a label and a switch (`blender`
  by default). Each sweep lists running process names and matches them with `WatchMatch`, which
  accepts the name itself, `.exe`/`.app` suffixes, and names that continue with `-`, `_`, `.` or a
  space (`blender-launcher`). An open watched app counts like a busy session for the power request,
  the screen and lid options, and the lid sleep timer, but not for the updater, which still waits
  for agents only. `src/AppPicker.cs` lists running apps (windowed first; typing also matches
  background processes) and adds or removes them.
- **Time.** Each sweep, `TimeLog.Tick` credits the time since the last sweep, capped at a minute so
  sleep does not count, to `agent:<id>` for each busy session's agent and `app:<name>` for each open
  watched app, today and in total. `SessionBook.Credit` adds the same step to each busy session's
  `Worked`. `time.ini` stores the totals, saved every minute and on quit.
- **Agent commands.** `Aevalsistant.exe --awake|--sleep|--restart|--shutdown|--notify|--status`
  is parsed by `AgentRequest.Parse` (Core), filled in with the same process walk as `--hook` (so
  the tray app can tell which session is asking), and sent over a second pipe,
  `aevalsistant.<user>.cmd`, in message mode so the tray app can answer on it (`CommandPipe`). The
  hook pipe stays one-way. `TrayApp.HandleAgent` answers in one line. `AwakeHolds` keeps one hold
  per asking agent process; an open hold counts like a busy session for keep-awake and ends when
  its time runs out, after a day, or when that process exits. Sleep, restart and shutdown check
  `SessionBook.BusyBlockers` (every busy session except the asking one), open watched apps and other
  holds, start a 15 or 60 second countdown card that cancels on click, and check again before
  `SetSuspendState` or `shutdown.exe /r|/s /t 0`. On the Mac the socket already answers, and
  restart and shutdown go through System Events, which asks for Automation permission the first time. `AgentGuide` writes the matching section of
  `~/.claude/CLAUDE.md` between marker comments, rebuilt whenever an agent setting or the Notify
  choice changes, and removed on uninstall.
- **Notification filters.** `Settings.Wants` also drops finish cards for turns shorter than the
  chosen minimum (`ToastRequest.TurnSeconds`, set on Stop and idle). "Only when I'm not looking"
  is checked in `TrayApp.Enqueue` against the foreground window. `SessionBook.Reminders` returns a
  "still needs you" card per blocked session once per interval, timed from `BlockedSince`.
- **Sound.** `src/Sound.cs` plays an embedded WAV when a card appears, skipped when Windows
  reports presentation mode or a full-screen app. `Settings.SoundStyle` picks one of five pairs
  ("finished" and "needs you"), and `Settings.Volume` picks a gain from -12 to +11 dB that
  `Sound.Scaled` applies to the samples before they are played, because `PlaySound` has no volume
  of its own. `tools/make-sounds.py` synthesizes every file, so they carry no license of their
  own. The Mac app still has the first pair only, at one level.
- **Updates.** `src/Updater.cs` reads `api.github.com/repos/aevalmere/aevalsistant/releases/latest`
  two minutes after start and every six hours. It downloads the `Aevalsistant.exe` asset and checks
  it against the asset's SHA-256 `digest`, which GitHub computes on upload; a release without one is
  refused. It then confirms with `AssemblyName` that the file is Aevalsistant at the claimed
  version, and runs it once no session is busy. The usual hand-off then replaces the installed copy,
  and a card reports the new version. Releases come from `.github/workflows/build.yml` on a `v*`
  tag: it builds and tests on a Windows runner, then publishes that exe as the release's only asset.
- **Install and update.** Double-clicking the exe from anywhere copies it to
  `%LOCALAPPDATA%\Aevalsistant\`, asks a running older copy to quit, and starts the installed copy.
  Windows will not overwrite an exe that is still running (the old copy may still be exiting, or a
  `--hook` call may be using it), so the old file is renamed to `Aevalsistant.exe.<ticks>.old`
  first and deleted on a later start. The browser's download mark is removed from the copy so
  SmartScreen does not ask again at sign-in. An elevated start ("Run as administrator") is refused,
  because hook calls from agents running normally cannot reach an elevated tray app.
  "Start with Windows" writes an HKCU Run key. "Remove from this PC" in the tray menu removes the
  hooks, the Run key, and the folder.

## Code map

Stack: C# on .NET Framework 4.8 (ships with Windows 10 and 11), WinForms for the tray, raw Win32
through P/Invoke for everything else. No dependencies. Builds with the .NET SDK (8 or later) on
Windows, or on Linux through the .NET Framework reference assemblies package.

| File | Contents |
|---|---|
| `src/Program.cs` | Entry point: `--hook` mode, self-install and hand-off, single instance, pipe client |
| `src/Core.cs` | Platform-free logic: session state machine, subagents, transcript parsing, settings.ini, status text |
| `src/Agents.cs` | Per-agent hook specs, installers for the grouped, flat, and owned-file layouts, payload adapters, the OpenCode plugin source |
| `src/Chats.cs` | Chat app watcher (UI Automation) and its testable `ChatTracker` state machine |
| `src/Json.cs` | Small JSON parser and writer that keeps key order and number text, so rewriting settings.json does not churn it |
| `src/Windows.cs` | Process tree walk, window lookup, host app labels, liveness checks, focus |
| `src/Toast.cs` | Card renderer (GDI+), layered window, compositor-paced drop animation, hit testing, Alt+Tab keyboard hook |
| `src/TrayApp.cs` | Tray icon and menu, pipe server, notification queue, sweep, keep-awake and lid wiring, hooks file I/O, uninstall |
| `src/Power.cs` | Power request, lid-action override, lid switch watcher, sleep |
| `src/SettingsWindow.cs` | The Settings window and its owner-drawn rows |
| `src/AppPicker.cs` | The "Add an app" window and the running-process list behind it |
| `src/Sound.cs` | Notification chimes |
| `src/Theme.cs` | Palette, fonts, tray glyph, menu renderer |
| `src/Updater.cs` | GitHub release check, download, checksum and version verification |
| `tools/make-sounds.py` | Generates `assets/sounds/*.wav` |
| `src/Native.cs` | Win32 declarations |
| `tests/` | Checks on core logic, the session tree, installers, adapters, chat tracking, sounds, and update asset selection, plus PNG renders of the card and the Settings window; `MenuPreview.cs` drives the real tray menu under Wine |
| `.github/workflows/build.yml` | Windows build and test on every push; tagged pushes publish a release |
| `docs/DESIGN.md` | Design constraints: palette with measured contrast, type, spacing, motion, states |

Build: `dotnet build -c Release` gives `bin/Release/net48/Aevalsistant.exe`. Tests:
`dotnet build -c Release tests`, then run `tests/bin/Release/net48/Aevalsistant.Tests.exe`, under
mono on Linux, with an optional output folder for preview PNGs.

## Verification so far

- The automated checks pass on Windows 11 (and in CI on every push). They cover:
  - install, re-install, and removal for all seven agents, keeping the user's own hooks
  - hook paths for user folders with spaces or shell characters, with and without 8.3 names
  - each agent's payload adapter, using the payload shapes from its documentation
  - session and subagent state, out-of-order delivery, interrupts, and staleness
  - the chat tracker
  - transcript parsing, including a real Claude Code transcript
  - toast layout, and picking the exe and its digest out of a release
- On Windows 11: the card is invisible to screen capture. With `WDA_EXCLUDEFROMCAPTURE` set, a
  capture of its area shows only what is behind it; with the flag cleared, the card appears.
- On Windows 11: the real `Updater.Check` against a local stand-in for GitHub downloads and verifies
  a 9.9.0 release, throws away a download whose digest does not match, and refuses a release with
  no digest.
- On Windows 11: a running exe cannot be overwritten (`IOException`) but can be renamed, which is
  what the hand-off relies on. Deleting the `Zone.Identifier` stream with `DeleteFileW` removes the
  download mark and leaves the file.
- Earlier, under Wine: a 9.9.0 build replaced a running 1.1.0 install through the updater, cleaned
  up the update folder, and showed "Aevalsistant updated to 9.9.0". Wine does not lock running
  exes, so this did not exercise the rename above.
- Under Wine on Linux: first-run install, including hooks written into fake Codex, Gemini, Copilot,
  Cursor, Windsurf, and OpenCode folders (the user's Gemini settings and Cursor hook were kept);
  `--hook` calls from four agents tracked at once in one card; real `--hook` calls producing cards;
  the live list updating; the drop animation recorded frame by frame, Alt+Tab switching foreground from one window
  to another, row hover and click, and the styled tray menu.
- **Not yet confirmed on real Windows:**
  - A full install and update cycle with the real tray app running.
  - The lid setting can be written without admin rights.
  - Window detection is correct in Windows Terminal, VS Code, Android Studio, and the Claude desktop
    app, with several of each open.
  - Hooks still receive stdin when Claude Code uses PowerShell instead of Git Bash.
  - SmartScreen and antivirus reaction to an unsigned exe that installs a keyboard hook and a
    startup entry.
  - Each non-Claude agent with its real binary. The payload shapes come from each tool's docs, not
    from a live run, and none of their Windows hook shells has been exercised.
  - Chat watching against the real Claude and ChatGPT apps: the Stop button names are assumptions,
    and UI Automation cannot run under Wine.

## Known limits

- Focus lands on the window, not on a specific terminal tab inside VS Code or Windows Terminal, and
  not on a specific session inside the desktop app.
- Sessions that were already open when the hooks were installed or changed must be restarted once.
- Unsigned: Windows shows "Windows protected your PC" on each new download.
- Running a newer exe by hand while agents work restarts the tray app right away, so it forgets
  which sessions are busy until their next prompt. The built-in updater waits for idle instead.
- A user folder name with a shell character such as `'` or `$`, on a PC with 8.3 names turned off,
  gives a quoted hook path that bash and cmd run but some PowerShell-based hooks may not.

## The Mac app

`mac/` is a separate macOS menu bar app in Swift and AppKit, built to behave like the Windows one.
It ships as `Aevalsistant-mac.zip` in the same releases, under the same version number, which
`mac/build.sh` reads from `Aevalsistant.csproj`.

- **Shared logic.** `mac/Sources/Shared/` is a line-for-line port of `Core.cs`, `Agents.cs`, and
  `Json.cs`: the session state machine, the tree, settings.ini, the hook installers, the payload
  adapters, and the order-keeping JSON. A change to one side's rules belongs on the other side too;
  `mac/Tests/CoreTests.swift` carries the same checks as `tests/`. These files use Foundation only,
  so their tests also run under Swift on Linux.
- **Settings defaults.** The Mac defaults follow the owner's Windows settings: screen on, lid closed
  allowed, sound off. The Windows defaults are unchanged.
- **Hooks.** The same entries, with the command `<app>/Contents/MacOS/Aevalsistant --hook`. A path
  with a space or a quote is single-quoted for sh, bash, and zsh. Copilot gets a `bash` field
  instead of `powershell`, Windsurf a plain `command`. An entry written by either app counts as
  ours, so a home folder synced between a PC and a Mac does not collect two sets.
- **Hook client.** The `--hook` process walks its parents with `sysctl` and reads each one's short
  name, executable name, and argv[0]; Claude Code's native build runs from a file named after its
  version but calls itself `claude`. The nearest ancestor that is a regular app (Terminal, iTerm2,
  Code, Claude) is the host. It sends the envelope over a Unix socket at
  `~/Library/Application Support/Aevalsistant/hook.sock` (mode 0600) and exits 0, at once when
  nothing is listening.
- **Install.** Opened from anywhere else, the app copies itself into `/Applications` (or
  `~/Applications` without write access there), strips the download quarantine from the copy, asks a
  running copy to quit, and opens the installed one. macOS keeps a running app's open files, so the
  bundle is replaced in place.
- **Card.** `Toast.swift` draws the same layout as `ToastArt` with AppKit text into a bitmap at the
  screen's scale, in a borderless non-activating panel on every Space, under the menu bar of the
  screen with the pointer. The frame timer moves a layer and changes the window's alpha, so the
  drop redraws nothing. `sharingType = .none` keeps it out of captures up to macOS 14.
- **Option-Tab.** A Carbon hot key, registered only while a card with a target is up. It needs no
  permission. Alt+Tab's Mac counterpart, Command-Tab, belongs to the system switcher.
- **Focus.** `NSRunningApplication.activate`, then Launch Services if macOS 14's activation rules
  refused it. With Accessibility access, the window whose title has the project name is raised
  first.
- **Keep-awake.** `PreventUserIdleSystemSleep` and, with the screen option,
  `PreventUserIdleDisplaySleep` power assertions. Assertions do not cover the lid, so the lid option
  installs `/etc/sudoers.d/aevalsistant` once, through an administrator prompt, after `visudo -c`
  checks it. It allows only `pmset -a disablesleep 0` and `1`. Sleep is turned off while agents work,
  back on after, and on the next start after a crash; if the user had turned it off themselves, the
  app leaves it alone. A Mac whose lid is still shut a minute after the agents finish is put to
  sleep with `pmset sleepnow`.
- **Chats.** `Chats.swift` watches app switches through `NSWorkspace` and walks the Claude or
  ChatGPT app's accessibility tree for the Stop button, after setting `AXManualAccessibility` so the
  Electron app builds one. It needs Accessibility access and starts by itself once that is granted.
  `ChatTracker` is shared and keyed by pid.
- **Updates.** The same GitHub check, for `Aevalsistant-mac.zip`. The zip must match its digest, the
  unpacked bundle must have this app's bundle id and the release's version, and `codesign --verify`
  must pass. Then it is opened and the install hand-off replaces the installed copy.
- **Status.** `Aevalsistant --status` prints the running app's sessions, keep-awake state, card, and
  agent connections as JSON. `mac/smoke.sh` uses it to drive the built app in CI.
- **Not verified yet on real Macs:** the lid rule on a MacBook (CI runners have no lid), focusing
  windows in each host app, chat watching against the real Claude and ChatGPT apps, and Gatekeeper's
  first-run prompt for the downloaded zip.

| File | Contents |
|---|---|
| `mac/Sources/Shared/` | `Core.swift`, `Agents.swift`, `Json.swift`: the ported platform-free logic, plus release-asset parsing |
| `mac/Sources/App/AppController.swift` | Menu bar item and menu, socket messages, cards queue, sweep, keep-awake and lid wiring, Settings contents, hooks file I/O, uninstall |
| `mac/Sources/App/Launcher.swift` | Install into Applications, hand-off, single instance |
| `mac/Sources/App/HookClient.swift`, `Ipc.swift` | `--hook` mode and the Unix socket on both ends |
| `mac/Sources/App/Processes.swift` | Process tree walk, host app labels, liveness, focus |
| `mac/Sources/App/Toast.swift` | Card renderer, panel, animation, hover, Option-Tab hot key |
| `mac/Sources/App/SettingsWindow.swift` | The Settings window and its drawn rows |
| `mac/Sources/App/Power.swift` | Power assertions, lid rule and `pmset`, chimes |
| `mac/Sources/App/Chats.swift`, `Updater.swift`, `Theme.swift` | Chat watcher, updater, palette and menu bar glyph |
| `mac/Tests/` | The shared checks, plus card, Settings, and glyph checks and renders |
| `mac/build.sh`, `test.sh`, `smoke.sh` | Build the universal app and zip, run the checks, run the app against a scratch home |

## Next steps

1. Run it with one session in each agent and host app, and work through the open items above.
2. Sign the exe, to remove the SmartScreen prompt and reduce antivirus flags. Updates the app
   downloads itself do not get the SmartScreen prompt, because only browser downloads are marked
   as coming from the internet.
