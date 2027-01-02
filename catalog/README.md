# Catalog

Cited UX guidelines. One claim per file.

```
catalog/rules/{category}/{source}/{file}.json
```

Example: `copy/polar/dont-duplicate-content.json` still has `"id": "polar.dont-duplicate-content"`. The folders are browse layout. The `id` field is the key.

- **Category** (Actions, Forms, Content, …) is the kind of problem on the rule. It is not a Situation Card and not a container. `content/` on disk is just that field.
- **Source** (Ant, Polaris, …) is who is cited. Actions is a category; Ant is a source. NN/g is not a published source until it is added back.
- **Filename** is the `id` without the harvest prefix.

`citation` is always an array of one or many `{source, url}`. Extra URLs are more sources for this one claim, not more claims.

## What’s here

| File | Role |
| --- | --- |
| `rules/` | 204 guideline files |
| `jobs.json` | 7 containers, 13 Situation Cards, Facet → Leaf map. Pointers only |
| `components.json` | Closed component registry `{id, title, path}` |
| `components/` | 38 component records (keywords, vs, variants, accessibility, keyboard) |
| `rationale.json` | Closed rationale registry `{id, title, path}` |
| `rationale/` | 15 rationale records: why a choice works. Not cited rules |
| `drafts/` | 12 draft guidelines and 1 draft Card on typography, color and hierarchy, and draft place tags for the live rules. Not loaded, not in any tool |
| `index.json` | Generated `{id,title,name,jobs,lane,container,card,facet,leaf?}` |
| `manifest.json` / `MANIFEST.md` | Generated category → source map for agents. No rule bodies |
| `schema.json` | One guideline object |

Placement on every rule: `container`, `card`, `facet`, and `leaf` when that Facet has working leaves. Cluster-only Facets omit `leaf` and list the id in that Facet’s `guideline_ids[]`. Agent-facing fields (`overview`, `apply_when`, `not_when`, `agent_hint`, `description`) are required on the rule, never in SKILL.md. `waive_reason` is the only way to omit them; published files do not use it.

## Pack row vs cite file

`Open-UX:pack` returns a **browse slice** per cite: not the full record. Rows include `overview`, `apply_when`, `not_when`, `rule`, `leaf`, `card`, `facet`, plus `hints` and `component` (arrays).

**Today:** **52** cites carry authored `hints[]` where host language diverges from skim; **151** omit the key. Pack omits `hints` when the cite omits it. `component[]` is stamped on 131 cites and all 13 Cards where the component applies; pack echoes cite ids; `get_situation`, scoped `list_situations`, and the suggest map echo Card ids (omit the key when empty).

**Do not bridge `agent_hint` → `hints`.** They are different grains:

| Field | Where | Meaning |
| --- | --- | --- |
| `overview`, `apply_when`, `not_when` | cite file; on pack row | Skim layer: what this cite is and when it fits |
| `agent_hint` | cite file only (`get_guideline`) | Short how-to while composing |
| `hints` | cite file; on pack row | Host language extras this row’s skim does not already say. Omit the key when there are none: do not ship `[]`. |
| `component` | Card in `jobs.json`; cite file; on pack row | Closed component ids. Join key only (`button`). Not a variant list. |
| `hints` on a Card | `jobs.json` | Situation-map scan today. Do not copy component `keywords` here. |

Browse works without cite-level tags: use the pack row, then `get_guideline` when you need `agent_hint` or `description`. Optional local reorder: `open-ux rank-pack` (BM25 over pack scan fields; host does not rank). See [`helpers/registry.json`](../helpers/registry.json).

**Hints pass:** add cite `hints[]` only when the row needs host words skim does not already say; omit the key when it does not. Manifest: `scripts/cite_hints.json`.

## Component (locked)

Named components (`button`) in `catalog/components/`: a context helper for Cards and jobs, joined by **`component[]`** on Cards and cites. JSON stores the id; the loader resolves the record at load time.

**Stamp `component[]` only on the Card and the cite.**

| Grain | `component[]` | Why |
| --- | --- | --- |
| Card | yes | Does this job use the component? |
| Cite | yes | Is this claim about the component? |
| Facet / Leaf | no | Inherit from the Card. Do not restamp. |
| Container | no | A union of components is not a match. |

**Wire:** Cards and cites stamp `component[]`; `pack` with `jobs=` returns cite rows that echo those ids; `Open-UX:list_components` / `Open-UX:get_component` and `helpers/get_component.py` return the component record.

Pack echoes the cite’s `component[]` (ids only). Do not put `variant`, `size`, `state`, `accessibility`, or `keyboard` on the pack row: a row can list more than one component, so those axes have no owner. Open the component record for that shape via `Open-UX:get_component` (section switches omit keys when false; `keywords` and `used_on` are opt-in). Index: `Open-UX:list_components`.

**Keywords stay on the component record.** Do not copy them into `jobs.json`. Do not echo them onto every pack row. Inside a Card page, every cite that stamped the same component would repeat the same four words; that adds no rank.

Cite `hints[]` are host words this claim needs that `overview` / `apply_when` / `rule` / `component[]` do not already say. Omit the key when you have none: `govuk.button-types-named` omits. Do not add sibling-source synonyms (`emphasis`, `loudness`). Do not ship `[]`. Do not fill from `agent_hint`. Do not fill from component `keywords`.

`lane` on the index is the harvest prefix of the `id`. It is not a folder and not a placement key.

The loader walks `catalog/rules/**/*.json`. Hard ceiling ~768 KB.

## Rationale (draft)

Citation and rationale are two verticals. A **rule** says who recommends something, for a case someone wrote about. A **rationale** says why something works, so it still helps where no rule exists.

| Field | Written by | Meaning |
| --- | --- | --- |
| `claim` | us, from the source | The mechanism in one line |
| `ask` | us | The question to put to the design, including where there is no cite |
| `used_for` / `not_for` | us | Where it fits, and the common misuse |
| `provenance.primary` | us | Where the idea started. Named for credit, not cited |
| `explainer.body` | us, from the source | Short explanation the cited paper supports |
| `explainer.limits` | us | What the source does not show, and where applying it to screens is our extension |
| `explainer.work[]` | the source | The open paper we cite, its license, and the exact `passages[]` |
| `links` | us | `job` (Card + Leaf), `rule` ids, `applies_to` component ids |

**Sources must be free to cite.** Only CC BY papers are accepted; the loader rejects any other license. Nielsen Norman Group is not a source. `python scripts/check_rationale_sources.py` checks every passage and license against the live paper.

**Not a rule.** A rationale id never appears in `rules/`, `index.json` or a pack row, and must not be quoted as a cited rule. No MCP tool returns it yet.

**Known gap:** dual-process (System 1 / System 2) has no Leaf it honestly points at, so it has no record.

## Drafts

`drafts/` holds cited guidelines, and the job for them, waiting for review. The loader only reads `rules/` and the live `jobs.json`, so no MCP tool, pack or index returns a draft.

- `drafts/rules/{category}/{source}/{file}.json`: same shape as a rule.
- `drafts/jobs.json`: thirty-six draft Cards. `set_type_and_color` (Set type and color) has three Leaves: `set_readable_text`, `keep_enough_contrast`, `back_up_color`. Five follow a shopper: `find_a_product`, `judge_a_product`, `trust_the_price`, `pay_for_an_order`, `follow_or_return_an_order`. Five follow someone in a work tool: `set_up_a_workspace`, `find_my_work`, `work_on_a_record`, `see_how_things_stand`, `run_the_account`. Eight belong to mobile apps: `start_using_an_app`, `allow_access_and_alerts`, `get_around_on_a_phone`, `tap_and_type`, `fit_the_phone`, `pay_in_the_app`, `see_it_without_opening`, `stop_and_come_back`. Eight belong to AI products: `put_ai_where_it_helps`, `ask_for_something`, `let_it_work`, `trust_the_answer`, `fix_what_it_did`, `decide_what_it_may_do`, `leave_it_running`, `control_what_it_keeps`. Eight belong to marketing sites: `arrive_on_the_page`, `understand_the_offer`, `recognise_the_brand`, `remember_the_experience`, `believe_the_claims`, `compare_plans_and_prices`, `take_the_next_step`, `say_yes_or_no`. `keep_only_what_helps` applies to every job. The two hierarchy drafts point at the live Card `compose_the_layout`.

- `drafts/questions.json`: the eight questions every topic starts from, and the answers for each shopping, SaaS, mobile, AI and marketing job. See *Start from the job*.
- `drafts/proof.json`: for each draft rule, the exact words it rests on, copied from the source, with the source's name and license. Agents get the name and the words, never the address; `url` is our own record, for re-checking and credit. Only sources with a free license count. `no_free_source` lists the rules still waiting for one, and `needs_source` the ideas we cut because no source says them.
- `drafts/user_questions.json`: what a person asks at each job, in their own words. `came_with` is the question they arrive with. `every_job` holds the ones about what they see, each tied to a rationale. They are ours, not citations.
- `drafts/focus.json`: for each draft job, `do_first` (three to five of its own rules). `every_job` lists the three rules of `keep_only_what_helps`. The order is our judgment, not a citation. A rule that isn't in `do_first` still applies when its `apply_when` fits, and a blocker is never skipped.
- `drafts/reasons.json`: one to three rationales for each draft job, each tied to one of its rules. We chose each link ourselves; no source states it. `no_fit` lists jobs with no rationale of their own. `every_job` lists the rationales about how a screen looks (grouping, hierarchy, spacing, legibility, contrast, color); any job can use them, and their `ask` is the question to put to the design. All of it is optional. A job carries only the one-line `hint`, its own and the shared one; the rationale itself is returned when an agent asks.
- `drafts/rationale/`: 15 draft rationales, same shape as a live one. The live loader doesn't read them.
- `drafts/rationale_topics.json`: ten main topics (Gestalt, hierarchy, spacing and eye illusions, reading, color, memory, choosing, acting, feedback, trusting) holding thirty sub-topics: the 15 live rationales and the 15 drafts. Each topic has one `ask`, in a person's words. A sub-topic counts only when it has its own open paper; `left_out` lists ideas that didn't make it, and why.
- `drafts/rule_reasons.json`: every rule, live and draft, judged one by one. `rules` gives the rationale that explains it. We chose each link ourselves; no source states it. Hand out the paper's own `passages` as the reason, never a reason in our words. A link stays only if it would help choose better or explain a problem in an existing design. `none` lists the rest: `not_about_people` rules (code, law, privacy, house style) need no such reason, and `missing` ones have a reason we hold no source for yet.
- `drafts/decisions.json`: the rules, live and draft, as questions with the answers their sources give. A `choice` has `options`, each with `when` if the source says when. A `rule` has one answer (`do`) and can have `unless`. Both can list what to `avoid`. Every line names one `rule` and its `sources`, each with `words`: the exact passages that together back the whole line. A line without `words` comes from a live rule and was only checked against our own summary of the source, so don't present it as a quote. `no_answer_yet` lists the questions whose answer we can't back with a source's words; don't hand those out as answers. `examples` are pages, one per situation: `hint` names the situation, `do` is the answer there, and `source` and `words` are the source's name and exact text for it. Page 1 goes out with the rule; the other pages go out as hints until asked for. An example with its own `source` and `words` is that source's; one without is ours. A page with no examples means the source gives none. We write the questions, the hints and those examples; nothing else in the file may come from our own judgment.
- `drafts/stuck_points.json`: where people get stuck at each job, in plain words, and the questions in `decisions.json` that help. Every question sits under one stuck point, and none has more than seven. An agent picks a part in `places.json`, then the stuck points that fit. We wrote them to sort the questions; they are not citations. `needs_on_screen` names the thing a screen must have before the point counts. The facets of the live Cards stay as they are.
- `drafts/effects.json`: what each shopping draft does to sales. `evidence` is `tested` (this rule), `related` (something close) or `none`. A finding is a fact with a link, never a promise of return, and it never decides a rule: full prices up front cost one site about 20% of revenue, and the rule stays. `read` says whether the paper or only its abstract was read.
- `drafts/touch_points.json`: a phone is a topic (`mobile_apps`) and a touch point. Each mobile rule is written once, under `rules/mobile`, and `also_for` names the shopping and SaaS Cards it applies to.
- `drafts/places.json`: where the live rules apply, across 16 containers and their parts, and which jobs, live and draft, happen in each part. We chose the links between parts and jobs; they are navigation, not citations. `components` on a part lists the ones worth considering there, most likely first; also our choice. Only the e-commerce parts have it so far.

The local trial reads these drafts: `python -m open_ux trial` starts a stdio server. `start` is called twice. First it gives only questions, up to forty that LLMs tend to get wrong: those of the part's jobs, and near ones from other jobs. The agent says which ones come up in this work, because words alone can't tell. Called again with those, it gives the worries to answer and the pack: the sourced decisions for at most eight of them, and nothing to fill up, each with page 1 of its `examples`, hints for the rest and the paper that explains why it works; layout rules and layout questions; and the components to consider. `component` gives a component's whole record. Components are our own guide, so they carry no source. `example` gives one of those other pages. `look` opens the finished page and tests it. `note` writes what the agent hands over. The agent first reads, then follows: before it builds, it answers for every citation and rationale it was given, with words the page will show close together, how the page does it, what it did when a page can't show it, or a reason to skip it. `look` then checks that the words stand close together on screen, and reads off the page whether the advice on layout, hierarchy and color was used. `note` refuses until each is read, and followed or skipped with a reason. That is the definition of done, and the card for the person opens with it: how many were given, read, followed and skipped, by area (content, layout, hierarchy, color, rationale). It says whether the advice was used, never whether the design is good. In a chat app that can show MCP Apps, `start` also shows the person a card with the same rules, the sources' exact words and every page; in others it writes the same card to an HTML file in the temp folder and asks the agent to send it. In Claude Code, the add-on in `clients/cards` draws both cards in the chat from that file, and tells the agent not to send it. It is separate from `stdio` and `http`, and the hosted service never loads it. It needs a clone of this repository.

Place tags work in two layers. A rule is `shared` unless its own text limits it to a kind of product or page; then it lists `places` and says `why`. Who published it is not a reason. A part lists the `jobs` that happen there, so shared rules still narrow; `any_part` jobs happen everywhere, and `any_product` jobs belong to the product, not one part. Two passes tagged the rules separately, and a rule is tied only where both agreed. Where they split, it stays shared with a `review` question.

To publish a draft rule: move it under `rules/` and add its id to its Leaf in `jobs.json`. To publish the Card: move it into `jobs.json`, and add its id and Leaves to the locked lists in `jobs.py` and `schema.json`. Then point `text_legibility`, `visual_crowding`, `text_contrast` and `color_vision_deficiency` at its Leaves: until then they link to the closest live Leaf.

The 67 shopping drafts cite one to four sources each. Companies that run or serve shops and design systems come first, then law and official guidance; a study stands alone only when it is a real authority. One good source is enough to start a rule; eleven rest on one source page and need a second. Company pages show practice, not proof of sales, and most have no open license: link to them and keep quotes short. Several drafts rest on law for the US, UK or EU: `do_not_claim` says where a rule stops.

The 44 SaaS drafts and 58 mobile drafts follow the same policy and have no sales effects. Eight SaaS and nine mobile drafts rest on one source page. The mobile drafts come from Google, Samsung, WeChat, Microsoft and W3C, with product pages from Slack, Netflix, Stripe and RevenueCat. Some are also conditions for being in Google Play, and store rules change. Apple's guidelines aren't free to cite, so habits special to the iPhone are not covered.

The 57 AI drafts cover AI products and AI inside other products. Two of them come from a data tool and a guide for all pages, and say so. Design guidance (Google, AWS Cloudscape, GitLab, IBM, Microsoft, Linear) comes first, then help pages that show one product at work, then law. Eight rest on one source page. Where sources disagree, the rule says so: one keeps earlier answers, another replaces them.

The 42 marketing drafts cover campaign pages, homepages, branding and the experience of a site. Companies that write for marketers (Mailchimp, Shopify, HubSpot, Google Ads, Wix, Alibaba.com) come first, then design systems and brand guides. They sell marketing tools, so claims, prices, reviews, cookies and email rest on advertising rules and law where there are any. GitHub's Primer Brand only backs up other sources. Nine rest on one source page.

### Start from the job

Curating a topic starts with eight questions, before any source is opened:

1. Who is this for, and what are they trying to get done?
2. Where do they get stuck or give up?
3. Where does the business want something different from them?
4. What does a mistake cost them?
5. How often do they do this?
6. Who else is affected by what they do?
7. What do they need to know before they act?
8. Where are they, and on what screen?

The answers name the jobs, the jobs become Cards, and each place people get stuck should end up as a Leaf with a rule. A job with no rule, or rules with one source, is where to look next. The answers in `drafts/questions.json` are ours, not citations.

The same questions are meant to open the MCP harness: an agent would answer them for its own task, then pull the rules for the jobs they point at. No tool returns them yet.

Three drafts give different line lengths (45–90, 65 and 75 characters). That is on purpose: each is what its source says.

## Situation Cards

The picker is a Card: one compose job. Containers are how the skill lists them. There are seven containers and thirteen Cards:

| Container | Cards |
| --- | --- |
| Forms & input | `design_a_form`, `handle_form_errors`, `compose_sign_in` |
| Actions & decisions | `design_actions_and_ctas`, `protect_destructive_and_leave` |
| Feedback & status | `compose_feedback` |
| Navigation & wayfinding | `orient_in_the_place`, `compose_search` |
| Layout & data display | `compose_a_data_display`, `compose_the_layout`, `write_the_interface` |
| Overlays & content structure | `choose_an_overlay` |
| Multi-step flows | `build_a_multi_step_flow` |

`write_the_interface` is for page voice and link destination text. Button verbs still go to `design_actions_and_ctas`; field labels still go to `design_a_form`.

## Harvest rows that are not files

The harvest had 309 rows. 200 files were published after dropping primary Apple HIG and NN/g cites. Three GOV.UK password-input claims were added later for `compose_sign_in` (OUX-25). One USWDS control-choice cite was added on `choose_control_for_choice` (#64). **204** files are on disk. The other 14 harvest rows were never files; they are listed here so a missing id is explained, not silent.

### No published file

These rows had no honest home on a working Leaf (domain specific, essay level, or no matching compose job yet):

| id | Why |
| --- | --- |
| `canada.functional-alt-140-decorative-empty` | Alt / decorative image |
| `canada.tables-no-blank-cells` | Table cell completeness |
| `nl.last-step-is-send-not-volgende` | Last-step send label |
| `nng.eas-framework` | Framework essay, not a compose rule |
| `nng.guest-checkout-prominent` | Guest checkout (ecommerce), out of v1 |
| `polar.be-consistent-no-synonyms` | Voice consistency without a Leaf |
| `uswds.search-min-27-chars-persist-query` | Search-box geometry |

### Same claim, one file

These seven rows support the same pass/fail as an existing rule. Their URLs live on the survivor `citation[]`. Survivor text is unchanged.

| Folded into | From |
| --- | --- |
| `forms.inputs.forgiving_format_autoformat` | `nl.dont-reject-valid-variants`, `nl.no-forced-input-patterns-or-masks`, `forms.inputs.allow_typos_abbreviations` |
| `forms.fields.distinguish_optional_required` | `fluent.required-asterisk-or-one-instruction`, `suomi.default-required-optional-in-parentheses`, `nl.mark-optional-niet-verplicht-above-form` |
| `ant.checkbox-vs-switch` | `suomi.toggle-button-immediate-input-submit` |

Adjacent claims (select cutoffs, date-type slices, default-when-possible) stay as their own files.
