Two designers answered the same client request. Decide which page the client would accept. Read: {REQ} (request, facts, the person's task, what the client cares about).

Pages: X = {X} and Y = {Y} . Open both with the pre-installed Playwright (node, `require('playwright')`, `chromium.launch()` needs no options) at {SIZE} first, then look at the other size. On each page do the person's task for real: click, type, make a mistake, go back. Look at screenshots of the first view and of the states you reach. Write your scripts and pictures only in {TMP}/ . Read no other files or folders, and don't use skills, plugins or UX tools. Don't look for comments in the source about how a page was made.

For each page list the send-backs: problems that would make this client send the design back for changes. Each needs what you did and what you saw. Leave out taste, tiny details, and the fact that it is a prototype without a real server. Be equally hard on both. Then pick the one page the client would accept. No ties.

Write {TMP}/verdict.json: {"X":["..."],"Y":["..."],"pick":"X" or "Y","why":"at most 40 words"} and check that it parses. Reply only "done".
