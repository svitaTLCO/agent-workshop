# Package formats — load to choose how to inspect and try one specific format

`manifest.py` reads folders, tar files and anything that is a ZIP inside: `.zip`, `.whl`, `.jar`, `.apk`, `.aab`, `.mcpb`, `.nupkg`, `.vsix`, `.docx`. For the rest, install or export first and point it at the resulting folder or tar.

| Format | Inspect | Try | Typical defect |
|---|---|---|---|
| ZIP / tar | `manifest.py` | extract to a new folder outside the project, follow its README | file outside the include list; execute bit lost in a ZIP |
| Python wheel | `manifest.py`; metadata version | new virtualenv, `pip install <wheel>`, run from another folder | package data not declared, dependency present only in the dev environment |
| npm package | `npm pack`, then `manifest.py` on the `.tgz` | `npm install <tgz>` in an empty folder | `files` list too short, runtime package left in `devDependencies` |
| MCPB | `manifest.py`; `manifest.json` version higher than the installed one | extract, start the server with the bundled dependencies, send `initialize` and one tool call; optional settings both empty and filled | host keeps the old version, unresolved placeholder in an empty optional field |
| Windows installer | silent install to a folder, then `manifest.py` on it | real double click as a normal user, start, use, uninstall, check leftovers | works silently but not interactively; SmartScreen warning on unsigned files |
| Desktop bundle (Tauri, Electron, PyInstaller) | `manifest.py` on the unpacked application folder | start the packaged program, never the dev server | assets resolved by the dev server only, binary files altered by the bundler |
| Android | `apksigner verify --print-certs`, `aapt2 dump badging` | install the APK, or the APKs `bundletool` makes from an AAB, on a device or emulator | debug signature, version code not raised, wrong application id |
| Container image | `docker create`, `docker cp <id>:/app - > app.tar`, `manifest.py app.tar` | build with `--no-cache`, start on an empty throwaway database, run migration, health check and every operational command, without mounting sources | `.dockerignore` hides migrations, scripts or config from the build |
| Site package (theme, plugin) | `manifest.py` | install on an empty site with the recipient's PHP version, through the documented route | relies on content or plugins present only on the dev site |

Never run a package received from someone else as part of this check: inspect it only, unless the user trusts its origin.
