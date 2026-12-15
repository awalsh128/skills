# Rules detail

Read a section when the work reaches it. Each command is an example; use the repo's own tool names.

## Waiting for a heavy run

Start a run only when no other one of the same kind is running on the machine.

Do not match the tool's name with `pgrep -x`. It misses a tool that runs inside another program (a JVM build
shows as `java`, a Node test runner as `node`), and process names are cut at 15 characters. Instead, find a
string that only the real running process has, such as the build tool's main class, and match it with
`pgrep -f`. Bracket one letter so the wait loop's own command line does not match its own pattern:

```bash
timeout 1800 sh -c 'while pgrep -f "[m]ybuild.MainKt" >/dev/null; do sleep 30; done'
```

Test the pattern twice before you rely on it. Once on an idle machine, where it must match nothing. Once
during a real run, where it must match that run. A pattern that fails either test is wrong.

Loose patterns fail. A word such as `mybuild` also matches another waiter's command line, an editor's language
server with the project's name in its path, or an idle watcher. The wait then never ends. Skip idle watchers
entirely: they run forever and are not a build. Repeat the test for each kind of run, such as build and test.

A wait that reaches its deadline is a result to report, not a reason to start anyway.

## Pausing long work

Once a worker has run for about an hour, or any heavy process has, the check set at dispatch fires:

1. Stop the worker's turn, so it does no more work on its own.
2. List the heavy processes by name, and their process ids, and stop each with `kill -STOP <pid>`. A stopped
   process keeps its state and resumes with `kill -CONT <pid>`. Do not use `kill` without a signal: it ends
   the process and its work.
3. Write the process ids and the worker's name into the state file, so a later resume knows what to continue.
4. Tell the person, with a card or in chat, and ask whether to resume. Wait for the answer.
5. The one-hour check was scheduled at dispatch (`SKILL.md` section 2). Cancel it when the work ends.

## Backups before erasing

Before any step that erases data, such as clearing an app's stored data, dropping a table, or wiping a folder:

1. Copy the data to a dated folder outside the repo.
2. List the copy and confirm it is not empty and holds the files you expect.
3. Get the person's approval for the erase, given now or as a standing rule in the repo's CLAUDE.md or the
   request. A good backup does not authorize the erase on its own.
4. Run the erase only after steps 2 and 3 pass.
5. Name the backup path in the report.

If a backup fails, stop. The erase is the person's decision after they see the failure.

## Stamps for a commit

A stamp is a record that the full check passed on one commit. The check writes it under the commit's own id.

- Read the head: `git rev-parse HEAD`. Read the tree state: `git status --porcelain --untracked-files=all`.
  The tree must be clean, with no output.
- A stamp for this head counts. A stamp for an earlier commit does not, and nor does a passing run on a dirty
  tree.
- If the head moves after a stamp, the stamp is stale. Run the full check again.

## Checking a report

For each number in a report, find where it came from:

- Test counts: the test runner's summary line, from a log the worker kept. Count again if the log is missing.
- Files changed: `git diff --name-only <base>` plus any untracked files. Compare the list, not the count
  alone.
- Line counts: `wc -l` on the files named. A stated count that differs by a few lines usually means an edit
  landed after the report.
- Timings and sizes: re-measure if they matter to the decision.

Record each mismatch with the value in the report, the value you found, and where you found it. Send the work
back with that list.

## Decision log

Keep one line per decision in the file the repo or the session names: the date, the question, the answer, and
who decided. Before asking the person something, search that file for the topic. An earlier decision is the
answer unless the person reopens it.
