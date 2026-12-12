# Changelog

Each release's section here becomes its notes on the
[releases page](https://github.com/aevalmere/aevalsistant/releases). Versions follow
[semantic versioning](https://semver.org): the patch number for fixes, the minor number for new
features, the major number for changes that need you to do something.

## [1.6.0] - 2026-12-12

### New

- Five chime styles to pick from under "Play a sound": Glass (the one so far), Marimba, Bell, Harp
  and Blip. Each has its own "finished" and "needs you" sound.
- A volume setting for the chime, from Quiet to Max. Normal is the level it had before; Loud and
  Max are louder than that. Picking a style or a volume plays it.
- Both are in the Windows app only for now.

## [1.5.0] - 2026-11-21

### New

- Agents can control the computer from their shell: `--awake 2h "render"` keeps it awake after
  the agent's turn ends (until the time runs out, `--awake off`, or the agent exits), `--sleep`,
  `--restart` and `--shutdown` turn it off when you ask them to, and `--notify` shows a card. Sleep,
  restart and shutdown are refused while another agent or a watched app is busy, and come with a
  countdown card you can click to cancel. Each command prints what happened.
- "Agent decides", a new choice under Notify: cards for finished turns are off and the agent sends
  a card itself when there is something to look at. Permission prompts still show.
- An "Agent control" section in Settings switches each of these on or off. Restart and shutdown
  start off.
- "Teach Claude Code these commands" keeps a short section in `~/.claude/CLAUDE.md` that explains
  the commands and follows your settings. The file is backed up once before the first change, and
  the section is removed when you turn this off or remove the app.
- Holds show in the menu with their time left; click one to release it.

## [1.4.0] - 2026-11-20

### New

- A Mac version: a menu bar app for macOS 13 or later, on Apple silicon and Intel, downloaded as
  Aevalsistant-mac.zip from the same releases. It connects the same agents, keeps the Mac awake
  while they work, drops the same card when one finishes or needs you, and updates itself.
- On the Mac, Option-Tab jumps to the agent while a card is up, and "Keep working with the lid
  closed" asks for your password once so it can turn sleep off while agents work.
- The Mac app starts with the screen kept on, the lid option on, and the sound off.
- Apps can keep the computer awake too: while Blender, or any app you add, is open, it counts as an
  agent working, including the screen and lid options. **Add an app** in Settings searches the apps
  running now, and the list is saved.
- Time tracking: the menu shows how long each session has worked and today's totals per agent and
  per watched app; Settings shows today and all time, with a reset button.
- More control over cards: "Notify me" (always, when needed, never), finish cards only after turns
  longer than 1, 5, or 15 minutes, reminders every few minutes while an agent still needs you, and
  no card when you are already looking at that agent's window.
- A Settings window, opened from the tray menu. Options that only matter while another one is on
  sit under it and hide while it is off. Keep-awake now has a main switch, with "keep the screen on
  too" and "keep working with the lid closed" under it; the lid option only appears on PCs with a lid.
- Hover over a card to read the whole message. It drops down smoothly to show up to eight lines,
  and waits while the mouse is on it.
- Subagents, and agent sessions that another agent started (such as `claude -p` run from a Claude
  Code session), are listed under their session in the card and the tray menu.
- Work in the background no longer pops a card when it finishes: subagents, sessions another agent
  started, and turns an agent takes on its own after a background subagent reports back. A
  background agent that needs you still shows one. Both can be changed in Settings.
- An optional chime when a card appears, one for "finished" and one for "needs you". It stays quiet
  during presentations and full-screen games.
- New settings: which cards show, sound, hover expansion, Alt+Tab, how long cards stay up, each
  coding agent on its own, and whether to list subagents.
- With "keep working with the lid closed" on, a laptop whose lid is still shut a minute after the
  agents finish goes to sleep, instead of staying on until its sleep timer runs out.

### Changed

- The tray menu is shorter: your sessions, anything that needs attention, Settings, and Quit.

## [1.3.0] - 2026-10-08

The first public release. Earlier 1.x builds were private.

### What it does

- Keeps the PC awake while Claude Code, Codex, Gemini CLI, Copilot CLI, Cursor, Windsurf, or
  OpenCode is working, and while the Claude or ChatGPT desktop app is writing a reply.
- Drops a card from the top of the screen when a session finishes or needs you, with every other
  session listed under it. Click a row, or press Alt+Tab while the card is up, to jump to that window.
- Keeps a Claude Code session busy while its subagents run, including background subagents.
- Optionally keeps the screen on, or keeps working with the lid closed, while agents work.
- Updates itself from GitHub releases once no agent is working.

### New since the private builds

- The tray menu header shows the running version.
- Releases ship one file, `Aevalsistant.exe`. The updater checks each download against the SHA-256
  that GitHub publishes for it and refuses a release without one.

### Fixed

- Updating no longer fails with "Could not copy Aevalsistant" while the old copy is still exiting.
  If the copy fails anyway, the old version starts again instead of leaving nothing running.
- On a PC whose user folder name has a space, the app no longer adds another set of hooks to every
  agent's settings each time it syncs.
- A hook call can no longer fail or show an error in the agent that ran it.
- The app no longer quits when Claude or ChatGPT stops responding while a chat is being watched. If
  chat watching hits a problem it turns itself off and the tray menu says why.
- Alt+Tab works as usual when the card's session is already the window in front.
- Agent settings files are written to a temporary file and swapped in, so a crash mid-write cannot
  leave them half written.
- Gemini CLI errors and info notices no longer show up as "needs you"; only permission requests do.
- OpenCode permission cards say what OpenCode wants to run, and a finish is reported once.
- Copilot CLI and Windsurf hooks run from PowerShell when the app's path has to be quoted.
- Starting it with "Run as administrator" explains why that cannot work, instead of running where
  agents cannot reach it.
- The installed copy drops the browser's download mark, so SmartScreen does not ask again at sign-in.
- "Remove from this PC" keeps trying to delete its folder for 15 seconds, and its confirmation names
  every agent's hooks, not only Claude Code's.
- A failed lid-setting change no longer leaves the power plan half changed.
- A downloaded update that Windows blocks from starting is reported in the tray menu.
