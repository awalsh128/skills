# Google Play: steps in Play Console

Every cited page was read on 2027-01-01. The person does these steps; you prepare the values. Copy the steps
that apply into the checklist from `play-handover.md` with the real values filled in. Menu names change: when
a path is missing, search Play Console for the page's name and tell the agent what the screen shows.

**Fastest way to testers:** an internal test needs no finished setup [14151465], so steps 1, 2 and 5 are
enough, apart from sensitive permissions (`play-artifacts.md`). Do steps 3 and 4 while the first testers try
the app.

## Contents

1. [Account](#1-account)
2. [Create the app](#2-create-the-app)
3. [App content](#3-app-content)
4. [Store listing](#4-store-listing)
5. [Internal testing](#5-internal-testing)
6. [Closed testing](#6-closed-testing)
7. [Production access](#7-production-access)
8. [Open testing](#8-open-testing)
9. [Production](#9-production)
10. [Updates](#10-updates)

## 1. Account

- **Open:** the sign-up page linked from [6112435]. Check first that the country is supported [9306917].
- **Enter:** account type; developer name (public); contact email and phone (only for Google); developer email
  (public). Link a Google payments profile: Google takes the legal name and address from it, so they must
  match the documents exactly [13628312] [10841920]. An organization adds its D-U-N-S number, phone and
  website, a contact name and a public developer phone [13628312]. Write phone numbers as `+14155552671`
  [10841920]. Some countries need more: a personal account in Korea needs a developer phone too [10841920].
- **Accept and pay:** the Developer Distribution Agreement, and the one-time US$25 with a card in the person's
  legal name. Prepaid cards are refused, and an invalid ID or card loses the fee. Minimum age is 18 [6112435].
- **Declare:** trader or non-trader, at once [17594752].
- **Have ready:** a valid government ID, in color, not a photocopy. Often a proof of address too; in the US it
  is at most 90 days old. The list for each country is on [15633622]. An organization also needs registration
  papers, its representative's photo ID [15633622], and a D-U-N-S number, which can take up to 30 days. The
  payments profile must match the Dun & Bradstreet name and address exactly. Government bodies, and regions
  Dun & Bradstreet does not serve, have other routes: read [13628312] before sign-up.
- **Then verify,** in this order, because the phone waits for 1 and 2 [10841920]:
  1. Identity: upload the documents.
  2. New organization account: the website, through Google Search Console. A social media page is refused
     [13205715]. New personal account: a real phone. Install the Play Console app on it (Android 10 or later,
     not rooted), then as the account owner open, on the web, **Home > Verify that you have access to an
     Android mobile device > View details**, scan the code and tap **Verify** in the app [14316361].
  3. Contact phone: the 6-digit code by text or call.

  Verify the contact and developer emails with their codes too; all three must keep working [13628312].

- **Paid app or in-app purchases:** set up the payments profile for selling [6334373] [13634885]: **Manage
  account > Play apps settings**, then **Payments profile** under "Monetization settings" [13628312]. Check
  that the country is supported for merchants too [9306917]. Whether the profile linked at sign-up is already
  enough is not confirmed; this page shows what is missing.
- **Account already open:** finish any verification task on Home, declare trader status by February 1, 2027
  [17594752], and check the package registration notice above the app list [16984799].
- **Advise:** turn on 2-Step Verification; Google recommends it [2543765].
- **Worked when:** Home shows no pending verification task and, for a paid app, the payments profile is set
  up.
- **Wait for:** the identity check. Google's pages give no time for it. Apps cannot be submitted before it is
  done [10841920]. An account with no app sent for review within a year is closed, without a refund
  [11605267].

## 2. Create the app

- **Open:** **Home > Create app** [9859152].
- **Enter:** app name; package name, which is the application ID and permanent; default language; app or game;
  free or paid; public contact email. Accept the Developer Program Policies, US export laws and Play App
  Signing terms [9859152].
- **Check before clicking:** the package name, letter by letter, against the bundle script's `package` line.
- **Paid app:** choose Paid here, since an app once offered for free can never be paid. Then set the price:
  **Monetize with Play > Products > App pricing** [6334373]. It needs the payments profile from step 1. Set it
  before closed testing, where testers buy the app; whether an internal test needs it is not confirmed.
- **Worked when:** the app's Dashboard opens with its list of setup tasks, and App pricing shows the price of
  a paid app.
- **Wait for:** nothing. If Play Console says the package name is taken, stop and agree on a new one before
  any upload. Play registers the name to the account by itself
  ([Play Console guide](https://developer.android.com/developer-verification/guides/google-play-console)). If
  it asks for a manual registration instead, you add its snippet to an APK's assets and the person signs and
  uploads that APK [16984799].

## 3. App content

- **Open:** **Monitor and improve > Policy and programs > App content**, tab **Needs attention** [9859455].
- **Enter:** the drafts from `app-content.md`, in this order, since Target audience needs the first three
  [9867159]: privacy policy address, Ads, Sign-in details, Target audience, Content rating, Data safety,
  Financial features, Health apps, Trader status (traders only, per app [17594752]), then whatever else the
  tab shows. Read each question; stop if it differs from the draft.
- **Content rating:** enter an email for IARC, pick a category, answer, review, **Submit** [9859655].
- **Worked when:** Needs attention is empty and each item is under **Actioned**.
- **Wait for:** nothing, unless a sensitive permission needs approval, which can take several weeks. Its form
  appears while the release is created [9214102].

## 4. Store listing

- **Open:** **Grow users > Store presence > Store listings** (some pages call it "Main store listing") for
  texts and graphics, and **Store settings** beside it for category, tags and contact details [9859152]
  [9859673].
- **Enter:** the texts, graphics and alt text from `listing.md`.
- **Conflict:** [9859152] puts the contact details under Store listings, [9859673] under Store settings. Use
  the page that shows the email field.
- **Worked when:** the page saves without errors, and the Dashboard task is ticked.
- **Wait for:** nothing. The listing shows on all test tracks too [9866151].

## 5. Internal testing

Up to 100 invited testers, in any country [9845334].

- **Open:** **Test and release > Testing > Internal testing** [9859348].
- **Enter:**
  1. Tab **Testers**: create an email list, or upload the CSV. An upload replaces addresses typed before. Tick
     the list, add a feedback email or address, save [9845334].
  2. **Create new release**: upload the signed `.aab` by its full path, keep the release name, paste the
     release notes, **Next**.
  3. Read the errors and warnings, and give any to the agent. Errors block the release [9859348].
  4. Confirm the rollout. If changes wait on **Publishing overview**, click **Send for review** there
     [9859654].
  5. Back on **Testers**, copy the link and send the invitation.
- **Worked when:** the link shows on the Testers tab, which needs the status Published [9845334], and the
  person installed the app from it on their own phone.
- **Cost to testers:** a paid app is free for internal testers. In-app purchases are charged unless the tester
  is on a license testers list [9845334].
- **Wait for:** a build takes minutes [9845334] or seconds [14151465]; Google's pages differ, so plan for
  minutes. The link can take several hours after the first publish. A temporary app name can show for up to 48
  hours [9845334]. If the app setup is already complete, the first release is reviewed before it goes out
  [9859654].
- **Then:** read **Test and release > Testing > Pre-launch report > Overview**, usually ready within an hour
  of an upload [9842757].

On any track, if **Create new release** is greyed out, finish the setup tasks listed on the Dashboard
[9859348]. A new release also cannot be created while an earlier one is outstanding: roll a staged release out
to 100%, or remove the changes on the **Publishing overview** page and discard unpublished releases first
[9859348].

**Reuse the tested bundle:** on every later track, click **Add from library** in the new release and pick the
tested version code [9859348]. Do not upload the file again or rebuild it: a used version code is refused
(`play-bundle.md`). Only a changed app needs a new bundle, with a higher version code.

Exception: after the app signing key is changed, bundles already uploaded cannot be used and must be uploaded
again [9859348] (`play-overview.md`, Play App Signing). Google's pages do not say whether the same version
code is accepted then, so build with a higher one to be safe.

## 6. Closed testing

- **Needs:** steps 3 and 4 complete [14151465], and the price of a paid app set (step 2).
- **Cost to testers:** closed and open testers must buy a paid app [9845334]. Tell them the price in the
  invitation.
- **Open:** **Test and release > Testing > Closed testing > Manage track** [9859348].
- **Enter:** testers as an email list (up to 2,000 each) or a Google Group, which testers join before opting
  in; countries on **Countries / regions**, where **Unsync** separates them from production's [9845334]
  [7550024]. Then **Create new release > Add from library**, pick the tested version code [9859348], and go on
  as in step 5 from the release name.
- **Internal testers:** they leave the internal test, then join this one. Until then they get no closed build
  [9845334].
- **Worked when:** the link shows, and testers confirm that they installed from it.
- **Wait for:** review, from a few hours to seven days, sometimes longer [9859654]. Then, for a personal
  account created after November 13, 2023: at least 12 testers opted in for 14 days in a row. Someone who
  leaves starts again at zero on return [14151465]. Invite more than 12, and ask them to use the app: too
  little engagement can also get the application refused [14151465].
- **Meanwhile:** keep notes of the feedback, how it arrived, and what changed because of it. Step 7 asks.

Internal testers do not appear to count towards the 12; Google names only the closed test.

## 7. Production access

Only for accounts under the 12-tester rule. For others, the Dashboard shows whether an application is asked.

- **Open:** **Dashboard > Apply for production** [14151465].
- **Enter:** three parts, drafted by the agent from the notes [14151465]:
  1. About your closed test: how easy it was to find testers, how they used the app, their feedback and how it
     was collected.
  2. About your app or game: who it is for, its value, expected installs in the first year.
  3. About your production readiness: what changed because of the test, and how you decided it is ready.

  Keep the answers in a file first: leaving a page without **Next** loses them.

- **Check before clicking:** 12 testers are opted in today, and were for the last 14 days.
- **Worked when:** the account owner gets the approval by email, and the Production page opens.
- **Wait for:** usually seven days or less [14151465].

## 8. Open testing

Optional. Anyone can find and join it, so the app is now public.

- **Open:** **Test and release > Testing > Open testing** [9859348]. A new personal account gets it only with
  production access [14151465].
- **Enter:** countries, an optional tester limit of at least 1,000 [9845334], then **Create new release > Add
  from library** with the tested version code [9859348], and go on as in step 5 from the release name.
- **Cost to testers:** they must buy a paid app [9845334].
- **Check before clicking:** what is public about the developer (`play-overview.md`), and the signing choice,
  which is fixed from here on [9842756].
- **Worked when:** the store page opens in a browser that is signed out.
- **Wait for:** review, as in step 6.

## 9. Production

- **Open:** **Test and release > Production** [9859348].
- **Enter:** countries on **Countries / regions**, then **Create new release > Add from library** with the
  tested version code, release notes, **Next**, start the rollout, and **Publishing overview > Send for
  review** [9859348] [9859654].
- **Check before clicking:** the first production release goes to everyone in the chosen countries. It cannot
  be staged [6346149] or halted [16285429], and managed publishing cannot hold it back [9859654]. It goes live
  when Google approves it, so the person clicks only when ready for that.
- **Worked when:** the store page opens signed out, and the app installs on a phone that was never a tester.
- **Wait for:** pre-review checks, up to 15 minutes [14807773], then review. Plan at least a week before a
  launch date, and send nothing else meanwhile, since it can restart the wait [9859654].
- **If rejected:** read **Monitor and improve > Policy and programs > Policy status** [13849271], give the
  text to the agent, fix and resubmit, or appeal [9859751].

## 10. Updates

Same application ID, same upload key, higher version code [9859350]. Run `play-bundle.md` again and compare
the permissions and SDKs with `app-content.md`; redo each answer that changed. Updates can go out in stages;
the share never rises by itself, and halting leaves the version on phones that have it [6346149].

[2543765]: https://support.google.com/googleplay/android-developer/answer/2543765
[6112435]: https://support.google.com/googleplay/android-developer/answer/6112435
[6334373]: https://support.google.com/googleplay/android-developer/answer/6334373
[6346149]: https://support.google.com/googleplay/android-developer/answer/6346149
[7550024]: https://support.google.com/googleplay/android-developer/answer/7550024
[9214102]: https://support.google.com/googleplay/android-developer/answer/9214102
[9306917]: https://support.google.com/googleplay/android-developer/answer/9306917
[9842756]: https://support.google.com/googleplay/android-developer/answer/9842756
[9842757]: https://support.google.com/googleplay/android-developer/answer/9842757
[9845334]: https://support.google.com/googleplay/android-developer/answer/9845334
[9859152]: https://support.google.com/googleplay/android-developer/answer/9859152
[9859348]: https://support.google.com/googleplay/android-developer/answer/9859348
[9859350]: https://support.google.com/googleplay/android-developer/answer/9859350
[9859455]: https://support.google.com/googleplay/android-developer/answer/9859455
[9859654]: https://support.google.com/googleplay/android-developer/answer/9859654
[9859655]: https://support.google.com/googleplay/android-developer/answer/9859655
[9859673]: https://support.google.com/googleplay/android-developer/answer/9859673
[9859751]: https://support.google.com/googleplay/android-developer/answer/9859751
[9866151]: https://support.google.com/googleplay/android-developer/answer/9866151
[9867159]: https://support.google.com/googleplay/android-developer/answer/9867159
[10841920]: https://support.google.com/googleplay/android-developer/answer/10841920
[11605267]: https://support.google.com/googleplay/android-developer/answer/11605267
[13205715]: https://support.google.com/googleplay/android-developer/answer/13205715
[13628312]: https://support.google.com/googleplay/android-developer/answer/13628312
[13634885]: https://support.google.com/googleplay/android-developer/answer/13634885
[13849271]: https://support.google.com/googleplay/android-developer/answer/13849271
[14151465]: https://support.google.com/googleplay/android-developer/answer/14151465
[14316361]: https://support.google.com/googleplay/android-developer/answer/14316361
[14807773]: https://support.google.com/googleplay/android-developer/answer/14807773
[15633622]: https://support.google.com/googleplay/android-developer/answer/15633622
[16285429]: https://support.google.com/googleplay/android-developer/answer/16285429
[16984799]: https://support.google.com/googleplay/android-developer/answer/16984799
[17594752]: https://support.google.com/googleplay/android-developer/answer/17594752
