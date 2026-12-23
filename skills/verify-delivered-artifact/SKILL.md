---
name: verify-delivered-artifact
description: Build, inspect and try the exact file a recipient will get (ZIP, installer, app bundle, MCPB, APK, container image, site package), not the sources. Use when packaging or handing over a distributable, or when something works in the repo but not once installed. Do NOT use for plain test runs or for accepting a code change; that is quality-gates.
license: Apache-2.0
---

# Verify Delivered Artifact

Green tests on the sources say nothing about a file the build left out. Test the package itself.

Token budget: this file only. Load `references/formats.md` for the format at hand; `scripts/manifest.py` runs without being read (`--help`; on Windows use `python` or `py -3`).

## Build

1. **Fix commit and version.** If that version was already handed over with other contents, raise it: one version, one hash.
2. **Build from a clean copy** of the commit (`git worktree add --detach <dir> <commit>`), with the project's own command and lockfile. If the build needs a file git does not track, list it and ask whether it belongs in the package. A fix not yet committed goes into the copy too, but the package is then provisional: it matches no commit, so rebuild it after the commit.
3. **Regenerate intermediates** (bundles, exports, generated modules). A reused one must be proven to come from this commit.

## Inspect

4. Write the list of files the program needs at run time, including ones loaded by name: templates, migrations, assets, generated modules. Take it from the code, not from the package. Then:

   ```bash
   python3 <this skill>/scripts/manifest.py <package or folder> --require needed.txt --source <clean copy>
   ```

   It fails on missing files, secrets and private keys, unsafe paths, corrupt entries, and binary files that differ from the source. Accept an exception only by name, with `--allow`, and report it.
5. Open one file of each binary type (PDF, image, font, archive). Check version, name and licence inside the package.

## Try

6. **Extract or install outside the project**, where no parent folder offers `node_modules`, a virtualenv or sources, and with development variables unset. A dependency found on this machine makes the test pass here and fail there.
7. **Follow the recipient's instructions literally**, including the double click if that is how they will start it. Run the main function and one that uses each kind of file from step 4. A window that opens or a `--version` is not enough.
8. If this machine cannot run the format, say what was not tried and who must do it. Do not replace it with a source test.

## Hand over

9. Compute SHA-256 after the last change, signing included, and recompute it on the copy at the destination. Report: file, version, commit, hash, what was tried and where, exceptions.
10. List superseded packages in the output folder and ask before deleting them.

## When it fails

- *Missing file:* fix the build recipe, never the package by hand, then restart from step 2. Add the file to a check that blocks the build.
- *Works from sources only:* look for imports built at run time, paths relative to the repository, undeclared dependencies.
- *Old content:* delete the generated intermediates and rebuild.
- *Different hash at the destination:* do not hand over; find out what changed the file.

Example: "prepare the 1.2 ZIP for the customer" → tests green, manifest reports `missing: forms/invoice.html` → recipe fixed, rebuilt, extracted elsewhere, invoice printed → `app-1.2.zip`, commit, SHA-256, "not tried: macOS".

Quality gate: quote the manifest result, the command run outside the project with its output, and the hash of the delivered copy. A missing one means "built, not verified".
