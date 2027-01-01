# Google Play: artifacts

Every cited page was read on 2027-01-01. Put the drafts in the repo, in `docs/store/` unless the repo already
has a place:

- `listing.md`: the store texts, category, tags, graphics and alt text.
- `app-content.md`: one heading per declaration, with the draft answer, the reason, and the file or command
  that proves it.
- `privacy-policy.md` (or the site's own page), `release-notes/<version code>.txt`, `tester-invitation.md`,
  and `graphics/`.

Keep out of the repo: testers' addresses, reviewer logins, keys and passwords.

## Contents

- [Checklist](#checklist)
- [Store texts](#store-texts)
- [Graphics](#graphics)
- [App content answers](#app-content-answers)
- [Data safety](#data-safety)
- [Privacy policy](#privacy-policy)
- [Tester invitation](#tester-invitation)

## Checklist

"Store listings" is **Grow users > Store presence > Store listings**. "App content" is **Monitor and improve >
Policy and programs > App content**.

| Artifact           | Google's limit                                                                                                                          | Goes in                                      | Made by                              |
| ------------------ | --------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------- | ------------------------------------ |
| Signed `.aab`      | Bundle required for new apps; base module at most 500 MB compressed download [9859372]                                                  | the release on a testing track               | you build, the person signs          |
| App icon           | Required. 512 x 512 px, 32-bit PNG with alpha, at most 1024 KB [9866151]                                                                | Store listings                               | you                                  |
| Feature graphic    | Required. 1024 x 500 px, JPEG or 24-bit PNG without alpha [9866151]                                                                     | Store listings                               | you                                  |
| Phone screenshots  | 2 to 8. JPEG or 24-bit PNG without alpha, at most 8 MB each, sides 320 to 3840 px, long side at most 2.3 times the short side [9866151] | Store listings                               | you                                  |
| Tablet screenshots | If the app supports tablets: 4 to 8, sides 1080 px or more, 16:9 or 9:16 [9866151]. Whether they are mandatory is not confirmed         | Store listings                               | you                                  |
| App name           | 30 characters [9898842]                                                                                                                 | Create app form, Store listings              | you draft                            |
| Short description  | 80 characters, required [9866151]                                                                                                       | Store listings                               | you draft                            |
| Full description   | 4,000 characters [9859152]                                                                                                              | Store listings                               | you draft                            |
| Category, tags     | One category, at most five tags [9859673]                                                                                               | Grow users > Store presence > Store settings | you propose                          |
| Contact details    | Email required, website recommended, phone optional; all public [9859152]                                                               | Store settings                               | the person                           |
| Privacy policy     | Public web page, required even when nothing is collected [10144311]                                                                     | App content, and inside the app              | you draft, the person hosts          |
| Ads                | Every app answers [9859455]                                                                                                             | App content                                  | you draft                            |
| Sign-in details    | Formerly "App access". At most five sets of instructions [9859455]                                                                      | App content                                  | you draft, the person adds the login |
| Content rating     | Questionnaire; no app without a rating [9898843]                                                                                        | App content                                  | you draft                            |
| Target audience    | Age groups [9867159]                                                                                                                    | App content                                  | you draft                            |
| Data safety        | Required from closed testing on, even with no data [10787469]                                                                           | App content                                  | you draft                            |
| Other declarations | See [App content answers](#app-content-answers)                                                                                         | App content                                  | you draft                            |
| Release notes      | 500 characters per language [9859348]                                                                                                   | the release                                  | you                                  |
| Tester list        | Internal testing: at most 100 testers; CSV with one address per line, no commas, UTF-8 without BOM [9845334]                            | Testers tab of the track                     | the person                           |
| Mapping file (R8)  | Carried inside the `.aab`; nothing to upload by hand [9848633]                                                                          | nowhere                                      | the build                            |
| Native symbols     | Included when `ndk.debugSymbolLevel` is set; stay under 800 MB [9848633]                                                                | nowhere                                      | the build                            |

Google's developer site says 1.6 GB for native symbols; the upload's own error or warning settles it.

Done when each row has a file path, a value, or "not needed" with the reason.

## Store texts

Write the texts from what the release build does. A feature in the listing that the app lacks can get it
rejected [15191715].

- No emoji, repeated symbols, or all caps (unless it is the brand) in the name, icon or developer name. No
  ranking, price, promotion or Play program claims there either [9898842].
- No anonymous testimonials, word lists, stuffed keywords or brand comparisons [9898842].
- Release notes go between language tags, each on its own line [9859348]:

  ```text
  <en-US>
  First version for testers.
  </en-US>
  ```

Count each text before you hand it over:

```bash
python3 -c 'import sys; print(len(sys.stdin.read().rstrip("\n")))' < short-description.txt   # 80 or less
```

## Graphics

- **Icon:** a full square, sRGB, without rounded corners or shadow; Play adds both
  ([icon specification](https://developer.android.com/distribute/google-play/resources/icon-design-specifications)).
- **Feature graphic:** keep the subject near the center, since the edges may be cropped [9866151].
- **Screenshots:** real screens of the release build, with made-up data and a clean status bar. Any tagline
  takes at most 20% of the image, without "Best", "#1", "New" or "Download now" [9866151]. To be eligible for
  recommendations, an app needs four of at least 1080 x 1920 px (or 1920 x 1080), and a game three [9866151].
- **Tablet size conflict:** the same page gives 3840 px as the general maximum and 7680 px for tablets. Stay
  at or under 3840 px to meet both.
- **Alt text:** recommended for each graphic, at most 140 characters [9866151].
- **Video:** optional. One YouTube address, public or unlisted, without ads or an age limit [9866151].

Check the files:

```bash
file docs/store/graphics/*     # size and color type of each
ls -l docs/store/graphics/     # bytes
```

Expected: the icon shows `512 x 512, 8-bit/color RGBA`; the feature graphic shows `1024 x 500` and every PNG
apart from the icon shows `8-bit/color RGB`. `RGBA` there means an alpha channel, which Play refuses. With
ImageMagick, `magick in.png -alpha off PNG24:out.png` removes it.

## App content answers

App content shows only the declarations that apply [15644220], and missing ones block publishing [14807773].
Forms change, so the person compares each draft with the question on screen and stops when they differ.

| Declaration        | How to work out the draft                                                                                                                                                                                                         |
| ------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Ads                | Yes if any SDK or the app itself shows ads, house ads included. A plain "More apps" menu entry is not an ad [9859455].                                                                                                            |
| Sign-in details    | Needed when any part is behind a login, membership, location or paywall. Instructions in English; a reusable login that works from anywhere without a one-time code [15748846].                                                   |
| Content rating     | List what the code and assets hold: violence, sexual content, language, drugs, gambling, user chat, sharing location, purchases. The person answers the questionnaire from that list; its exact questions are not confirmed here. |
| Target audience    | Only the age groups the app was designed for. The groups are 5 and under, 6-8, 9-12, 13-15, 16-17, 18 and over. Any child group brings in the Families policy [9867159].                                                          |
| Government apps    | Whether an app with no government link must answer is not confirmed. If it appears, say whether the app acts for a government [9514050].                                                                                          |
| Financial features | Everyone answers. With none: "My app doesn't provide any financial features" [13849271].                                                                                                                                          |
| Health apps        | Everyone answers. With none: "My app doesn't provide any health features". Step, workout, food, sleep, period and stress tracking all count [14738291].                                                                           |
| News               | Only for news and magazine apps [10523915].                                                                                                                                                                                       |
| Advertising ID     | What the form asks is not confirmed. If it appears, answer from the bundle: `AD_ID` in the permissions means an SDK may use it [6048248]. Remove the permission if nothing needs it.                                              |
| Child safety       | Social, dating, anonymous and random chat apps: a public standards page, an in-app report route and a named contact [14747720].                                                                                                   |
| Trader status      | Only for accounts declared as traders, per app [17594752]. The person decides.                                                                                                                                                    |

Permissions that need a declaration, a video or an approval. Look for each in the bundle's permissions, and
first ask whether the app can do without it. Review can take several weeks, and until it is settled nothing
else about the app can be published. This holds for a bundle on the internal track too [9214102].

| Permission or feature                                              | Needs                                                                             |
| ------------------------------------------------------------------ | --------------------------------------------------------------------------------- |
| SMS and call log                                                   | being the default SMS, phone or assistant app, and a declaration [16558241]       |
| Background location                                                | declaration, video, in-app disclosure, privacy policy [16558241]                  |
| `READ_MEDIA_IMAGES`, `READ_MEDIA_VIDEO`                            | declaration of why the photo picker is not enough [16558241]                      |
| `MANAGE_EXTERNAL_STORAGE`, `QUERY_ALL_PACKAGES`, accessibility API | declaration [16558241]                                                            |
| `USE_EXACT_ALARM`                                                  | being an alarm, timer or calendar app, and a declaration [16558241]               |
| `USE_FULL_SCREEN_INTENT`                                           | declaration when targeting Android 14 or higher [13392821]                        |
| Foreground services, targeting Android 14 or higher                | per type: description, effect of an interruption, video link, use case [13392821] |

## Data safety

"Collect" means the app or an SDK sends data off the device. Data handled only on the phone is not collected,
and neither is end-to-end encrypted data that you cannot read. "Share" means passing collected data to a third
party; a service provider that works only for the developer does not count, an ad SDK that builds profiles
does [10787469].

Draft it from the code:

1. List every way data leaves the phone: HTTP clients, WebViews, SDKs, analytics, crash reports, cloud backup
   features the app wrote itself. If the merged permissions lack `android.permission.INTERNET`, say so; it is
   the strongest evidence for "no data collected".
2. For each, list the data sent and match it to Google's data types
   ([declare your app's data use](https://developer.android.com/privacy-and-security/declare-data-use) lists
   the types, with examples of permissions and APIs that point to each; the examples are not complete). IDs
   count, also pseudonymous ones [10787469].
3. For each SDK, read its own data safety guidance; the Google Play SDK Index links to it [10787469]. Without
   guidance, write "unknown" and make it a question.
4. Fill one row per data type:

   | Data type | Sent to | Collected | Shared | Only in memory | User can refuse | Why the app needs it | Evidence |
   | --------- | ------- | --------- | ------ | -------------- | --------------- | -------------------- | -------- |

   "Only in memory" (ephemeral) data is a conflict inside [10787469]: the main guidance says it must go in the
   form, where users do not see it, while an FAQ says it need not be included. Propose declaring it, which
   satisfies both, and tell the person about the conflict. "User can refuse" is yes only if it holds for every
   user everywhere [10787469].

5. Answer the two general questions. Encrypted in transit: yes only if it holds for everything the app and its
   SDKs send. Deletion: whether users can ask for it, or data is deleted within 90 days [10787469].
6. If users can create an account, the app needs a way to delete it inside the app and a working web page for
   the same [13327111]. If either is missing, that is work to do before closed testing.

Done when every network call and every SDK in the release dependencies appears in a row or is listed as
sending nothing, each with evidence. An app that is only on internal testing is exempt from the form
[10787469].

## Privacy policy

Every app needs one, linked in Play Console and also in the app itself [10144311]. Add the in-app link if the
code lacks it. It must contain [10144311]:

- the words "privacy policy" in its title
- the app's name, or the developer's name as on the store listing
- a privacy contact, such as an email address or form
- the personal and sensitive data the app accesses, collects, uses and shares, and with whom
- how that data is handled securely
- how long it is kept, and how it is deleted

Make it agree with the Data safety rows line by line. Host it as a normal web page: public, no login, no
country block, valid certificate, not a PDF and not editable by visitors [9859455]. Check it, signed out:

```bash
curl -sSL -o /dev/null -w '%{http_code} %{content_type}\n' https://example.com/privacy   # 200 text/html
```

## Tester invitation

Write it with the link as a named gap the person fills after the release is published. Say:

1. Open the link while signed in to the Google Account whose address was given, and accept the test. Being on
   the list is not enough, and searching on Google Play does not find the app [9845334].
2. If a copy from elsewhere is installed, save its data first; it must be uninstalled, which erases the data
   ([app updates](https://developer.android.com/google/play/app-updates)).
3. Install from Google Play. What to try, and where to send feedback.
4. For a closed test: stay in the test and use the app for at least 14 days. Anyone in the internal test
   leaves it first, or they get no closed build [9845334].
5. For a paid app in a closed or open test: the price, since these testers must buy it. Internal testers
   install it for free [9845334].

[6048248]: https://support.google.com/googleplay/android-developer/answer/6048248
[9214102]: https://support.google.com/googleplay/android-developer/answer/9214102
[9514050]: https://support.google.com/googleplay/android-developer/answer/9514050
[9845334]: https://support.google.com/googleplay/android-developer/answer/9845334
[9848633]: https://support.google.com/googleplay/android-developer/answer/9848633
[9859152]: https://support.google.com/googleplay/android-developer/answer/9859152
[9859348]: https://support.google.com/googleplay/android-developer/answer/9859348
[9859372]: https://support.google.com/googleplay/android-developer/answer/9859372
[9859455]: https://support.google.com/googleplay/android-developer/answer/9859455
[9859673]: https://support.google.com/googleplay/android-developer/answer/9859673
[9866151]: https://support.google.com/googleplay/android-developer/answer/9866151
[9867159]: https://support.google.com/googleplay/android-developer/answer/9867159
[9898842]: https://support.google.com/googleplay/android-developer/answer/9898842
[9898843]: https://support.google.com/googleplay/android-developer/answer/9898843
[10144311]: https://support.google.com/googleplay/android-developer/answer/10144311
[10523915]: https://support.google.com/googleplay/android-developer/answer/10523915
[10787469]: https://support.google.com/googleplay/android-developer/answer/10787469
[13327111]: https://support.google.com/googleplay/android-developer/answer/13327111
[13392821]: https://support.google.com/googleplay/android-developer/answer/13392821
[13849271]: https://support.google.com/googleplay/android-developer/answer/13849271
[14738291]: https://support.google.com/googleplay/android-developer/answer/14738291
[14747720]: https://support.google.com/googleplay/android-developer/answer/14747720
[14807773]: https://support.google.com/googleplay/android-developer/answer/14807773
[15191715]: https://support.google.com/googleplay/android-developer/answer/15191715
[15644220]: https://support.google.com/googleplay/android-developer/answer/15644220
[15748846]: https://support.google.com/googleplay/android-developer/answer/15748846
[16558241]: https://support.google.com/googleplay/android-developer/answer/16558241
[17594752]: https://support.google.com/googleplay/android-developer/answer/17594752
