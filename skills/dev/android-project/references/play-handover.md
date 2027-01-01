# Google Play: the hand-over

Save it as `docs/store/play-checklist.md` in the person's repo, beside the drafts. Update that one file as
steps finish rather than writing a new one. Your chat reply links it and gives only the first step for the
person and any question that blocks it.

## Rules

- One action per numbered step, in the order the person does them. Each names the page to open, the exact
  value, and how to tell it worked.
- Put values in code blocks or backticks, so they can be copied. For a long text, give the file path.
- Every step that is not for now goes under Later, with the event that starts it.
- Include every step of `play-console.md` up to production that applies, so the list is complete. Steps
  already done are ticked, not dropped.
- Questions always holds these two until the person has confirmed them: the final application ID (recommend
  the repo's; blocks creating the app, and is permanent after that) and where the privacy policy is hosted
  (recommend a public page the person controls; blocks App content).
- No placeholder may remain unless it is listed under Questions. Values that exist only later, such as the
  test link, are named as "from step N".
- Say what you did not verify, and why.
- No passwords, reviewer logins or testers' addresses in the file. Write where the person keeps them.

## Template

```markdown
# Google Play checklist: <app name> (<application ID>)

Date: <YYYY-MM-DD>. Version: <version name> (<version code>). Stage: <internal test, closed test, ...>.

## Questions for you

1. <question>. Recommended: <answer>, because <reason>. Blocks step <N>.

## Done by the agent

- [x] <artifact>: `<path>`. Checked: <command or comparison>, <result>.

## For you now

1. [ ] <one action>. Open: <menu path or link>. Enter: `<exact value>`. Worked when: <what you see>.

## Later

- [ ] When <event>: <action>. Open: <menu path>. Enter: `<value>`. Worked when: <what you see>. Wait for:
      <what, how long>.

## Not verified

- <claim or step>: <why>. To check: <link or action>.

## Google's rules used here

| Rule     | Page   | Checked                        |
| -------- | ------ | ------------------------------ |
| <number> | <link> | <date, or "not checked today"> |
```

## Example, shortened

```markdown
# Google Play checklist: Example App (com.example.app)

Date: 2027-01-04. Version: 1.0.0 (1). Stage: internal test.

## Questions for you

1. Is `com.example.app` the final application ID? Recommended: yes, because the repo already uses it. It can
   never change afterwards. Blocks step 3.
2. Where will the privacy policy be hosted? Recommended: a page on the app's own site, because the address is
   public. Blocks the App content step under Later.

## Done by the agent

- [x] Release bundle, unsigned: `app/build/outputs/bundle/release/app-release.aab`. Checked: check-bundle.sh,
      every line as expected; ran on a phone with Android 16, no crash.
- [x] Release notes: `docs/store/release-notes/1.txt`. Checked: 26 characters of 500.
- [x] Store texts: `docs/store/listing.md`. Checked: name 11 of 30, short description 64 of 80.

## For you now

1. [ ] Sign the bundle in your own terminal, from the repo's folder. Enter:
       `jarsigner -sigalg SHA256withRSA -digestalg SHA-256 -keystore ~/keys/com.example.app-upload.jks app/build/outputs/bundle/release/app-release.aab upload`.
       Worked when: it prints `jar signed.`
2. [ ] Tell the agent "signed", so it checks the signature. Worked when: the agent reports `jar verified`.
3. [ ] Create the app. Open: Home > Create app. Enter: name `Example App`, package name `com.example.app`,
       language `English (United States)`, `App`, `Free`, and contact email `support@example.com`. Worked
       when: the app's Dashboard opens.

## Later

- [ ] When the privacy policy is online: fill in App content. Open: Monitor and improve > Policy and
      programs > App content. Enter: the answers in `docs/store/app-content.md`. Worked when: the Needs
      attention tab is empty and each item is under Actioned. Wait for: nothing.

## Not verified

- The package name is free on Google Play: only the Create app form shows it. To check: step 3.

## Google's rules used here

| Rule                           | Page                                                                   | Checked           |
| ------------------------------ | ---------------------------------------------------------------------- | ----------------- |
| App name at most 30 characters | https://support.google.com/googleplay/android-developer/answer/9898842 | not checked today |
```

The real checklist goes on through internal testing, closed testing, production access and production.

## Done when

- `grep -nE '<[^>]+>|TODO|TBD|XXX' docs/store/play-checklist.md` prints nothing that is missing from
  Questions.
- Every row of the artifacts checklist is under Done, a step, or a question.
- Every path exists, and every number matches its source file.
- Each Google rule has a date or "not checked today", with its link.
- Every numbered step under "For you now" has `Worked when:`.
- Every item under Later, including listing, graphics, screenshots and updates, starts with `When <event>:`
  and has `Worked when:`. With no outside event, use the step before it: "When step 17 is done:". This lists
  the items that do not start with `When`:
  `sed -n '/^## Later/,/^## Not verified/p' docs/store/play-checklist.md | grep -E '^(-|[0-9]+\.) ' | grep -v '\] When '`
