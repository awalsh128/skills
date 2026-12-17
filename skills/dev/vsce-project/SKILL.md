---
name: vsce-project
description:
  Use only when the user says "vsce-project" or explicitly asks for it, to create, change or review the parts
  of a VS Code extension project that are unique to publishing it - package.json manifest identity and listing
  requirements, the Visual Studio Marketplace and Open VSX Registry, the publish job and its credentials, and
  versioning with pre-releases. Not for the extension's own TypeScript (use typescript alongside), general CI
  (use github-cicd alongside), the wording of the README (use create-readme) or editor setup (use
  project-setup).
---

# vsce-project

Keep a VS Code extension publishable to both registries. The extension is an ordinary TypeScript project; this
skill covers only what differs because it ships through `@vscode/vsce` (the `vsce` command) to the Visual
Studio Marketplace and through `ovsx` to the Open VSX Registry (the registry Cursor, VSCodium and other forks
read). Registry rules change, so when a command or limit matters to the task, confirm it against the tool's
`--help` or the publishing docs instead of relying on this file.

Use typescript for the extension code and github-cicd alongside this one for workflow files. Use vsce-demo for
the demo GIFs the listing shows; they must stay out of the `.vsix`.

## Identity

Both registries key an extension on `publisher.name` from `package.json`. The Marketplace adds constraints
that fail late, at publish time, so check them when the manifest is written.

- **`name`**: lowercase, no spaces, unique under the publisher. With `publisher` it forms the extension ID.
- **`displayName`**: unique across the whole Marketplace, even when the ID is unique. Before choosing or
  changing one, search the Marketplace for the exact name and report any collision. If the search fails, say
  the name is unchecked; never assume it is free.
- **`publisher`**: created in the Marketplace management portal and, separately, as a namespace in Open VSX.
  The Marketplace publisher ID cannot be changed after creation. Confirm both exist.
- **Open VSX namespace**: `ovsx create-namespace <publisher>` only makes you a contributor. Ownership needs a
  signed Eclipse publisher agreement (the Eclipse account must list your GitHub username) and a public issue
  in the `EclipseFdn/open-vsx.org` repo. This is a manual one-time step: give the user the checklist and never
  open the issue for them.

## Marketplace requirements

Check these before packaging; the Marketplace rejects or breaks the listing otherwise.

- `icon` is a PNG of at least 128x128 pixels, not an SVG.
- `repository` points at a public repo. `vsce` uses it to rewrite relative README links, and `ovsx` requires
  it unless `--allow-missing-repository` is passed.
- README images use `https` URLs.
- `engines.vscode` is set and matches the APIs the code uses.
- `categories`, `keywords`, `license` and `galleryBanner` are the listing's wording and belong to
  create-readme, not this skill.

## Package contents

A published version cannot be reused, so inspect the `.vsix` before it ships, not after.

- Ship a bundle (esbuild or rollup) rather than `node_modules`, and keep `.vscodeignore` to what the bundle
  needs.
- Run `vsce ls` and check it against an allowlist: the bundle directory, `package.json`, `README`, `LICENSE`,
  `CHANGELOG` and the icon. Fail the job on any other path (tests, source maps, `src`, `node_modules`).

## Versioning

- semantic-release owns the version. Never bump `package.json` by hand: both registries refuse a version that
  exists, so a wrong hand bump blocks the release.
- The Marketplace accepts only `major.minor.patch`. A semver tag such as `1.2.0-rc.1` is rejected.
- Pre-release and release versions must differ, and auto-update installs the highest version, so a pre-release
  must not outrank the next stable. Microsoft's convention is an even minor for releases and an odd minor for
  pre-releases.
- Stable releases come from `main` as usual. A nightly candidate gets a separate `.vsix` version,
  `major.<odd minor>.<run number>`, applied to the package only and never committed:
  `vsce package <version> --no-update-package-json --no-git-tag-version --pre-release`. The `.vsix` carries
  the pre-release flag, so the publish job publishes it unchanged. Its git tag (`v1.2.0-rc.1`) then differs
  from its `.vsix` version, so the GitHub prerelease notes state the mapping.
- If a stable release would land on an odd minor it collides with the candidate line; skip to the next even
  minor.

## Deployment

Release and publish are two jobs in one workflow, github-cicd's `publish.yml`, not two workflows. A release
created with `GITHUB_TOKEN` does not start another workflow, so a separate `on: release` workflow would
silently never run. This fits github-cicd's rule that `publish.yml` is started on its own and never called
from another workflow, because both jobs run inside it. How it starts, the CI gate, tokens, permissions and
action pinning all come from github-cicd. The one exception is the `release` environment: github-cicd's npm
release job runs in it, but here only the publish job does, for the reason under Credentials.

1. **Release job** (semantic-release), with no environment: after the version is known, run `vsce package`
   once and attach the single `.vsix` to the GitHub release as an asset (a GitHub prerelease for a candidate).
   Output the release tag, empty when nothing was released.
2. **Publish job**: `needs` the release job, runs only when the tag is set, and uses the `release` environment
   with `contents: read` and `id-token: write`. It checks out and installs nothing, so no repository code runs
   next to the OIDC token. It downloads the release's `.vsix` with `gh release download`, fails unless there
   is exactly one, and publishes that file, so the release asset and both registry copies are identical.
   Publish with `HaaLeo/publish-vscode-extension`, pinned `f72f8a435f000ee1119a21d8344a492cb3f116e7 # v2.2.0`,
   in two steps, both with `trustedPublishing: true`, `extensionFile` set to the downloaded path and
   `skipDuplicate: true`:
   - Open VSX first, with the action's default registry.
   - Then the Marketplace, with `registryUrl: https://marketplace.visualstudio.com` and
     `if: ${{ !cancelled() && steps.vsix.outcome == 'success' }}`, so an Open VSX rejection doesn't skip it.
3. **Credentials**: github-cicd's no-stored-secrets rule applies, through each registry's trusted publishing;
   register this workflow file and the `release` environment as a trusted publisher on the Marketplace and on
   Open VSX, and limit the environment to the release branches. Keeping semantic-release in a job without the
   environment means its plugins never run where a registry would accept the token.

A half-publish (one registry accepted, the other rejected) has used the version on that registry. Fix the
cause and use "Re-run failed jobs": `skipDuplicate` skips the registry that already has the version and
publishes to the other. If the `.vsix` itself is wrong, land a releasable commit (`fix` or `feat`) so
semantic-release produces the next version; without one it releases nothing.

## Update notice

To tell users when a newer version is published, add the small module in `references/update-notice.md`: one
toast with Update, Dismiss and Never buttons, where Never is stored in a setting. Read it when the user asks
for update messages.
