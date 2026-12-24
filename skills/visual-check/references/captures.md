# Difficult captures

Load when a page never stands still, needs a sign-in, draws on a canvas, must match an original, or comes out blank or late.

## The picture is wrong, not the page

| Seen | Usual reason | Do |
|---|---|---|
| Blank or half-empty | Taken before the application drew | `--ready` with something only the finished page has, e.g. `"document.querySelectorAll('.row').length > 0"` |
| "never stops asking the network" | Polling, live updates | `--ready`; do not wait for silence |
| Sections missing far down | They appear when scrolled to | The script scrolls once; if still missing, the page depends on real scrolling: `--run` a jump there |
| Text transparent | An entrance animation waits for an event that never came | Often a true defect: repeat with `--reduced-motion`, then without script |
| Cookie banner over everything | Clean profile, as for a first visitor | Look at it once as it is, then close it with `--run` for the others |
| First run fails, second works | Development server still compiling | Open the page once, then capture |
| Different fonts on another machine | Font missing there, or drawn differently | Compare only pictures taken on the same machine, browser and version |
| Browser does not start in a container or CI | No sandbox | `--no-sandbox`, for your own pages only |

## Comparing with a reference

- **Same version of everything else.** Same browser, widths, data, date and theme. `--fixed` stops the clock and random numbers; it does not stop data that changes on the server.
- **Prove that the method is still:** capture the same version twice and compare. Any difference is noise of the method. Fix it first.
- **Content was added, removed or moved:** the script finds the rows that only moved and reports the others band by band. A change beside something that moved (two columns) still counts as one large band: compare that section by eye.
- **Port of an original** (another framework, a design file, an old site): identical pixels are rarely the goal. Go band by band (header, first section, table, footer): height, columns, text, colours, then details. Write down which differences are wanted and who decided it. Use the original's own content, not placeholder text: the defects are in long words and empty fields.
- A few changed pixels along the letters come from drawing; a changed block does not. Look before calling it noise.

## Canvas, 3D, video

- Wait for a frame that was drawn, not for the page to load: let the page set a flag after the first complete frame and use it in `--ready`.
- For repeatable pictures the page needs a way to stop time and advance by a fixed step in development. Without it, compare by eye.
- Without a graphics card drawing is done in software: slower, and slightly different. Say so.

## Pages behind a sign-in

Prefer a test account on a local copy, signed in by the project's own browser tests, which can also take the pictures. Do not copy the user's browser profile or cookies, and never type a real password. If neither is possible, ask the user to open the page and send the picture, and say what was not checked.

## Print and exported reports

- The emulated print picture shows colours and hidden parts; page breaks exist only in the PDF. Open the PDF too: cut rows, repeated table headers, a last sheet that is blank.
- Print rules live next to screen rules: after changing one, capture both. A rule outside `@media print` changes the normal page.
- A report generated as a file is checked by opening the file made by the real command, with real-sized data: an empty or short table hides the defect.

## Interaction

- `--press Tab` once: something visible must have focus, and it should be the skip link or the first control. Continue with `Tab,Tab,...` and check that the order follows the page and never enters something hidden.
- Open a menu or dialog with the keyboard (`Enter`), close it with `Escape`; look at both pictures.
- `--reduced-motion`: the content must still be there. It often disappears with the animation that revealed it.
- After a test that uses real windows, check that the browser it opened is closed, by the process it started, not by name: the user's browser has the same name.
