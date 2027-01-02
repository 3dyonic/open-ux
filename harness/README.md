# Harness: does Open UX give a better design than the LLM alone?

Written before the thing it tests. The criteria do not change after a run. If one has to, the
change and its reason go in the log at the end, and the runs before it don't count.

## What is compared

| | Plain | With us |
|---|---|---|
| Model | same | same |
| Request and facts | same | same |
| Output | one HTML page, phone and desktop | same |
| Told to open the page, look and fix | yes | yes |
| Open UX | no | yes |

One builder per side and request. Nobody helps a builder, and no run is thrown away because of its
result. A run counts again only if it broke (no page, or a tool that did not answer).

## Requests

- **Practice (3):** the plant shop checkout, the AI bookkeeping screen, and a dashboard. We may
  look at these and tune on them as often as we like.
- **Sealed (3 sets of 6):** written by a separate agent. Each has a request, facts, and a private
  brief: what the person who asked cares about. Builders never see the brief. We don't read a set
  before it is used. A set is used once. After that it becomes practice.

## Judging

Two judges per pair, on their own. They get the request, the facts, the private brief, and the two
pages as X and Y in a random order. They don't know that Open UX exists. Each judge:

1. Opens both pages in a browser, at the size the request is about, and does the person's task.
2. Lists the **send-backs**: problems that would make the person who asked send the design back.
   Each needs what was done and what was seen. Taste doesn't count.
3. Picks the page they would accept. No ties.

If the two disagree on the pick, a third judge decides. Send-backs are averaged over the judges.

## Success criteria

A set **passes** when all six hold.

| # | Goal | Measure | Pass |
|---|---|---|---|
| 1 | Fewer iterations | Send-backs on the first version, whole set | At least 30% fewer than plain |
| 2 | Better design | Pairs where ours is picked | At least 5 of 6 |
| 3 | Evidence based | Sourced lines in the note that don't match the catalog, checked by code | 0 |
| 4 | Real principles | Checks on the finished screen that still fail and aren't explained in the note | 0 |
| 5 | Better workflow | Builder tokens above what an idle agent uses (93,000 here), whole set | At most 1.5 times plain |
| 6 | Visible to the user | Notes that say what was decided, where it comes from, and what is still open | 6 of 6, at most 150 words each |

**Done** means two sets in a row pass, with ours picked in at least 10 of 12. One set is not enough:
5 of 6 happens by pure chance about one time in nine. 10 of 12 happens about one time in fifty.

**Stop** after the third set without success, and say so. Then the method is wrong, not the tuning.

What this does not prove: how real people do on these pages. The judges are LLMs. The person who
owns Open UX can pick from the same blind pairs, and their pick replaces the judges'.

## Loop

1. Change one thing. Run it on practice.
2. Look at the send-backs that are left. Trace each to a cause: not known, known but not sent,
   sent but ignored, or not seen on the screen.
3. Fix the biggest cause. Go to 1.
4. When practice has clearly fewer send-backs than plain, use one sealed set.

## Log

| Date | Run | 1 | 2 | 3 | 4 | 5 | 6 | Result |
|---|---|---|---|---|---|---|---|---|
