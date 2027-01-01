# Google Play: start here

Bare numbers in brackets, such as [9859152], link to a Google help page; the addresses are at the end of each
file. Every cited page was read on 2027-01-01, unless its file marks it unread.

## Check the rules on the day

Play's rules change. Before you hand over the checklist, open each page cited for a number, limit or rule that
the checklist uses, and compare. Write the date beside it.

If a page does not load for you (Google's help pages may block automated requests), stop there: no retries,
mirrors, caches or copies. Write "not checked today" beside the value, with the link, and make opening it a
step for the person.

"Not confirmed" in these files means Google's pages did not say. Pass it on as an open point, never as a fact.

## Who does what

| You                                                                                 | Only the person                                                                                |
| ----------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------- |
| Build config, application ID, version, signing setup without secrets                | Open and pay for the account, prove identity, accept agreements, set up payments and the price |
| Release build and bundle checks                                                     | Make, keep and back up the upload key and its password; sign                                   |
| Drafts of store texts, App content answers, privacy policy, graphics, release notes | Confirm and submit each answer, since it is a legal statement in their name                    |
| Tester invitation text                                                              | Collect testers' addresses, send the invitation                                                |
| Read Google's current pages                                                         | Press upload, send for review, roll out, publish                                               |

With browser tools, you may open and read Play Console pages with the person's approval. The right column
stays theirs.

## Find out from the repo

Answer each of these before asking anything. Bundle values come from the script in `play-bundle.md`; source
files can differ from what ships, because the build merges every library's manifest
([merged manifests](https://developer.android.com/build/manage-manifests)).

| Find                                         | How                                                                                                                                   |
| -------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------- |
| Application ID, version, target SDK, signing | `grep -rnE 'applicationId\|namespace\|versionCode\|versionName\|targetSdk\|signingConfig' --include='*.gradle*' --include='*.toml' .` |
| The values that really ship, and permissions | the bundle script's `package`, `version code`, `target SDK` and `permissions` lines                                                   |
| Which library added a permission             | `<module>/build/outputs/logs/manifest-merger-release-report.txt`                                                                      |
| SDKs that may collect data                   | `./gradlew :app:dependencies --configuration releaseRuntimeClasspath`, then each SDK's own data safety page                           |
| Network use                                  | `android.permission.INTERNET` in the permissions, then the HTTP clients and addresses in the code                                     |
| Billing                                      | `com.android.vending.BILLING` in the permissions                                                                                      |
| Ads                                          | ad SDKs in the dependencies; `com.google.android.gms.permission.AD_ID` in the permissions                                             |
| Sign-in or accounts                          | search the code for login, sign-in and account screens                                                                                |
| WebViews, forms, analytics, crash reports    | search the code; each can send data off the phone                                                                                     |
| Was the release build ever run on a phone    | look for a record in the repo; if none, it counts as no                                                                               |
| Existing store files                         | `docs/store/`, `fastlane/`, a privacy policy                                                                                          |

Done when every row has an answer with the file, command output or "none found" behind it.

## Ask the person

Ask only these, in one message, each with your recommendation and its reason:

1. Is there a Play developer account already? Personal or organization, and created when?
2. If there is none: personal or organization (see below)?
3. Free or paid?
4. Which countries?
5. Which age groups was the app designed for?
6. Which public contact email? It is shown on Google Play, so suggest an address made for the app.

Two more are decisions the person confirms in the hand-over, each with your recommendation
(`play-handover.md`): the final application ID, and where the privacy policy is hosted.

## Decisions that are hard to undo

Have the person decide these before the first upload, and record the answers in the checklist.

**Application ID.** It is permanent, and cannot be deleted or reused [9859152]. Creating the app in Play
Console already registers it to the account, and a name another developer has is refused
([Play Console guide](https://developer.android.com/developer-verification/guides/google-play-console)). It
needs two or more dot-separated segments, each starting with a letter, with only letters, digits and `_`
([naming rules](https://developer.android.com/build/configure-app-module)). Set `applicationId` explicitly:
without it, the ID follows `namespace`, so renaming a package changes the app's identity (same page).

**Personal or organization account.**

- Personal suits students, hobbyists and amateurs, and can still earn money. Organization is for commercial,
  professional or governmental activity [13634885].
- Organization is required for financial, health, VpnService and government apps [10788890].
- An organization needs a D-U-N-S number: free, but up to 30 days to get [13628312].
- A personal account created after November 13, 2023 must run a closed test with at least 12 testers for 14
  days in a row before production [14151465]. The rule names only personal accounts; that organizations are
  exempt is not stated.
- Organization to personal is not possible [13634888]. Personal to organization is described in [16260648],
  while [14177239] (older accounts) calls the choice final. The option appears in Play Console only once the
  account is fully verified and the organization's website is verified [16260648].

**What becomes public about the developer.** Show the person this table before they pay:

| Account                                    | Shown on Google Play                                                      |
| ------------------------------------------ | ------------------------------------------------------------------------- |
| Personal, free app                         | legal name, country, developer email [13628312]                           |
| Personal, paid app or in-app purchases     | the same and the full address [13628312] [13634081]                       |
| Personal, and a trader, from March 1, 2027 | also a phone number and address, everywhere [17594752]                    |
| Organization                               | legal name, D-U-N-S number, address, developer email and phone [13628312] |

The developer name is public and can differ from the legal name [13628312]. Some countries require more, such
as a developer phone number in Korea [10841920].

**Trader status.** Every account declares whether it is a trader under EEA and UK law. New accounts do it at
sign-up; existing ones by February 1, 2027. Regular income from paid apps, purchases or ads points towards
trader [17594752]. This is the person's legal call: give them the page, not an answer.

**Free or paid.** Paid can become free. Free can never become paid; that takes a new app with a new ID
[6334373].

**Play App Signing.** Required for new apps
([app signing](https://developer.android.com/studio/publish/app-signing)). By default Google makes and holds
the key that users' copies are signed with; recommend that default. It can be changed only until the first
open testing or production release [9842756]. Changing it after an internal or closed test has a cost: bundles
already uploaded cannot be used and must be uploaded again, and testers must uninstall and reinstall to get
updates [9859348]. Details in `play-signing.md`.

## Rules about to start

Check each that touches the app:

| From              | Rule                                                                                                                                                             |
| ----------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| January 27, 2027  | Broad contacts access only where the Contact Picker is not enough; geofencing is no longer an approved foreground service use [12921780]                         |
| February 1, 2027  | Updates without 16 KB page support are blocked ([page sizes](https://developer.android.com/guide/practices/page-sizes))                                          |
| February 15, 2027 | Memory thresholds apply [17492799]. Apps with over 10 MB of DEX code (games 50 MB) need at least 25% optimization, shrinking and obfuscation coverage [12921780] |
| April 2027        | Apps with sign-in must restore it on a new device; games are out of scope for now [17492799]                                                                     |

No target API deadline after August 31, 2026 was announced; check [11926878].

[6334373]: https://support.google.com/googleplay/android-developer/answer/6334373
[9842756]: https://support.google.com/googleplay/android-developer/answer/9842756
[9859152]: https://support.google.com/googleplay/android-developer/answer/9859152
[9859348]: https://support.google.com/googleplay/android-developer/answer/9859348
[10788890]: https://support.google.com/googleplay/android-developer/answer/10788890
[10841920]: https://support.google.com/googleplay/android-developer/answer/10841920
[11926878]: https://support.google.com/googleplay/android-developer/answer/11926878
[12921780]: https://support.google.com/googleplay/android-developer/table/12921780
[13628312]: https://support.google.com/googleplay/android-developer/answer/13628312
[13634081]: https://support.google.com/googleplay/android-developer/answer/13634081
[13634885]: https://support.google.com/googleplay/android-developer/answer/13634885
[13634888]: https://support.google.com/googleplay/android-developer/answer/13634888
[14151465]: https://support.google.com/googleplay/android-developer/answer/14151465
[14177239]: https://support.google.com/googleplay/android-developer/answer/14177239
[16260648]: https://support.google.com/googleplay/android-developer/answer/16260648
[17492799]: https://support.google.com/googleplay/android-developer/answer/17492799
[17594752]: https://support.google.com/googleplay/android-developer/answer/17594752
