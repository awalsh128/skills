# Google Play: the upload key

Every cited page was read on 2027-01-01, except [7384423], which is unread.

## Two keys

- **Upload key:** the person's. It signs each bundle they upload. Make it once per app and use it for every
  version. Google can reset it if it is lost or stolen [9842756].
- **App signing key:** signs the copies users install. By default Google makes and holds it, and nobody can
  get a copy back ([app signing](https://developer.android.com/studio/publish/app-signing)). The default needs
  no action: the key that signs the first release becomes the upload key (same page).

The person runs every command below that touches the key, alone, in their own terminal: not through you, not
in a shell you can read, and not with a `!` prefix in an agent's chat. Fill in the names and paths, hand over
the commands, and check only the results named under "Done when".

## Make the key

Both commands prompt for the password, so it is never on the command line. Google asks for RSA of at least
2048 bits [9842756] and a validity that ends after October 22, 2033
([app signing](https://developer.android.com/studio/publish/app-signing)).

```bash
umask 077 && mkdir -p ~/keys
keytool -genkeypair -v -keystore ~/keys/com.example.app-upload.jks -alias upload \
  -keyalg RSA -keysize 4096 -validity 10000 -dname "CN=Example App"
keytool -list -keystore ~/keys/com.example.app-upload.jks -alias upload   # prints PrivateKeyEntry
```

- Keep `-dname` to the app's name. The certificate is readable in every file signed with this key.
- Keep the file outside every git repository.
- **Back up now:** the file and its password, in a password manager. Then download the file from there to
  another path and run the `-list` command on that copy. A CI secret is not a backup, since CI never shows it
  again.

Done when the person says the `-list` command on the backup copy printed `PrivateKeyEntry`. Do not ask for the
output itself.

## Sign a bundle

Build the bundle unsigned (`play-bundle.md`), then the person signs it in place:

```bash
jarsigner -sigalg SHA256withRSA -digestalg SHA-256 \
  -keystore ~/keys/com.example.app-upload.jks /path/to/app-release.aab upload
```

It prompts for the password and prints `jar signed.` A warning that the certificate is self-signed is
expected. `apksigner` cannot sign a bundle
([command line builds](https://developer.android.com/build/building-cmdline)).

This way no Gradle plugin ever sees the key. If the repo already signs in Gradle, keep that, but check that:

- the values come from environment variables or an untracked `keystore.properties`, never from build files
- a missing key leaves the release unsigned; it must not fall back to `signingConfigs.getByName("debug")`
- `git ls-files | grep -iE '\.(jks|keystore|p12)$|keystore\.properties'` prints nothing. If it prints a real
  key, stop and tell the person: treat the key as exposed and reset it

## Put the key in CI

Only when the person wants CI to sign. They run this in their own terminal; the values go through a pipe or a
prompt, so nothing is printed or pasted
([using secrets](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets)).

```bash
gh secret set UPLOAD_KEYSTORE_PASSWORD --repo OWNER/REPO    # answer the prompt
base64 -w 0 ~/keys/com.example.app-upload.jks | gh secret set UPLOAD_KEYSTORE_BASE64 --repo OWNER/REPO
gh secret list --repo OWNER/REPO                            # names only
```

On macOS, write `base64 -i <file>` in place of `base64 -w 0 <file>`. Base64 is not encryption, so the encoded
text is as secret as the key. A secret holds at most 48 KB
([limits](https://docs.github.com/en/actions/reference/security/secrets)).

The workflow belongs to [github-cicd](../../../github/github-cicd/SKILL.md). Ask it for a build job without
secrets and a separate signing job, so that Gradle plugins never run beside the key.

Done when `gh secret list` shows both names; you may run that one.

## Fingerprints for other services

Maps, Google sign-in, Facebook Login and `assetlinks.json` need the fingerprint of the app signing key, not
only the upload key. The person copies it from the Play app signing page. New apps get hybrid signing, which
has three app keys; register all three [9842756].

Menu conflict: [9842756] gives **Protected with Play > Play Store protection > Manage Play app signing**,
while the developer site still says **Release > Setup > App signing**. Try the first; the page with "App
signing key" and "Upload key certificate" on it is the right one.

## Lost or stolen upload key

Users are not affected, since Google's key signs their copies. The person:

1. makes a new key as above, under a new file name
2. exports its certificate, which is not secret:

   ```bash
   keytool -export -rfc -keystore ~/keys/com.example.app-upload-2.jks -alias upload \
     -file upload_certificate.pem
   ```

3. opens the Play app signing page, and under "Upload key certificate" clicks **Request upload key reset**,
   gives the reason, uploads `upload_certificate.pem` and clicks **Request** [9842756]
4. replaces the backup and the CI secrets

Who may ask and how long it takes are not confirmed; the person opens [7384423], which was not read for this
guide. An app signing key that the person manages alone and loses cannot be reset [9842756].

[7384423]: https://support.google.com/googleplay/android-developer/answer/7384423
[9842756]: https://support.google.com/googleplay/android-developer/answer/9842756
