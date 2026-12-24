---
name: visual-check
description: Checks how a web page really looks and works in a browser, and compares it with an earlier version or an original, when green tests cannot see the defect. Use when the user asks whether a page, layout, report, print view or theme looks right, wants screenshots at several widths, asks "did I break anything visually", ports or redesigns a page against a reference, or reports overlaps, cut text, missing images, a blank page or broken mobile. Do NOT use to design or restyle an interface, to judge taste, for screen-reader audits, for load speed, or for files that are not web pages.
license: Apache-2.0
---

# Visual check

A page can be broken with every test green. Measure what can be measured, then open the pictures and look: only the second step sees the rest.

**Token budget:** this file. Read `references/captures.md` only for a page that never stands still, sits behind a sign-in, draws on a canvas, must match an original pixel by pixel, or gives a blank or late picture.

## Steps

1. **List what must be right**, before looking: pages or templates (one of each kind, not only the home page), states (menu open, empty list, error, long names), widths, dark theme, reduced motion, print. Take the list from the request and the code that changed. A shared style, component or print rule touches pages nobody mentioned: include them.
2. **Find how the project runs** and use its own server and its own browser tests if it has them. Use a port that is free, never stop a process you did not start, and never point a check that submits forms at real data.
3. **Take the "before" first** when something is about to change. For a change already made, export the old version outside the project (`mkdir ../before-src && git archive HEAD~1 | tar -x -C ../before-src`) and capture that.
4. **Capture**, each time into a new folder outside the repository; the script's path is relative to this skill:

   ```bash
   node scripts/visual-check.mjs shoot --out after --media screen,print http://localhost:3000/ http://localhost:3000/orders
   node scripts/visual-check.mjs shoot --out menu --sizes 390x844 --press Tab,Enter http://localhost:3000/
   ```

   It starts its own clean browser, waits for network, fonts, images and animations, and closes it. Give `--ready "window.appReady"` when the page knows when it is done; a fixed pause is a guess. `--help` lists the rest.
5. **Settle every line.** `STOP` is a defect or a missing picture. `check` may be intended: open the picture, then say which.
6. **Open every picture of the version being judged**, and the PDF for print, at a size where text can be read (`pieces` cuts a long picture), and go through the list of step 1. Look for what no measure reports: wrong order, wrong colour, uneven spacing, a table that lost its columns, an image of the wrong thing, a page that is tidy but not what was asked.
7. **Compare**, when there is a before or an original:

   ```bash
   node scripts/visual-check.mjs compare before after --out differences
   ```

   Every difference needs a reason: asked for, consequence of what was asked, or defect. Look first at the pages that should not have changed. Text and data (prices, phone numbers, times) are not looks: follow the reference, and always name them to the user, who knows which one is true.
8. **Fix, then repeat the same captures**, all of them, in a new folder: a fix at one width often breaks another. Turn a defect that can be measured into a test of the project, and see it fail on the old code.

## Rules

- **Skipped is not passed.** A test that skips itself, a page that answered 404, a picture that is missing or blank: say "not checked".
- A picture proves one state, one width, one browser. Links, forms, keyboard and focus need to be used: press the keys, then look.
- Use the browser hidden or in the background only through a tool made for it. A hidden tab stops drawing, so its pictures are old or never arrive.
- One capture run at a time against a development server: two starve each other and look like defects.
- Measure contrast and colours after animations end; halfway, both are wrong.
- Do not hide a difference with a higher tolerance or `--hide`. Hide only what cannot stand still, and name it.
- Pictures can show personal data: keep them out of the repository and delete them when done, unless the user wants them.

## Report

What was looked at (pages, states, widths, themes, browser), defects with page, width and what is seen, differences with their reason, and what was not checked. Name the folder of the pictures. "Looks right" only for pictures you opened.

## Quality gate

- [ ] The list of pages, states and widths came before the pictures, and shared styles widened it
- [ ] Every `STOP` and `check` line has an answer
- [ ] Every picture was opened, and each difference has a reason
- [ ] After the last fix all captures were repeated, not only the broken one
- [ ] Skipped, blank and missing are reported as not checked; no browser or server of mine is left running
