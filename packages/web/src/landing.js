import { shell } from "./chrome.js";
import { hrefId } from "./catalog-model.js";
import { PIP_LOOK } from "./errors.js";
import { CARD_TITLES, JOBS, REQUESTS } from "./landing-data.js";
import { escapeHtml, setTitle, ssr } from "./util.js";

const TITLE = "Open UX — Cited UX rules agents audit against";
const DESCRIPTION =
  "Stop inventing UX rules from memory. Open UX is a shared, cited catalog agents list, fetch, and audit against.";

const TOTAL = JOBS.reduce((sum, job) => sum + job.count, 0);
const DEEPEST = Math.max(...JOBS.map((job) => job.count));

function ruleHtml(rule) {
  return `<li class="answer-rule">${escapeHtml(rule.text)} <a class="answer-source" href="${hrefId(rule.id)}">${escapeHtml(rule.source)}</a></li>`;
}

function answerHtml({ container, card, rules, reason, judgment }) {
  const place = JOBS.find((job) => job.id === container).title;
  const cited = rules.length
    ? `<ul class="answer-rules">${rules.map(ruleHtml).join("")}</ul>`
    : `<p class="answer-text">No rule in the catalog covers this yet, so nothing is cited here.</p>`;
  return `
    <p class="answer-path">${escapeHtml(place)} <span aria-hidden="true">→</span> <strong>${escapeHtml(CARD_TITLES[card])}</strong></p>
    <div class="answer-part${rules.length ? "" : " answer-gap"}">
      <h3 class="answer-label">Who says so</h3>
      ${cited}
    </div>
    <div class="answer-part">
      <h3 class="answer-label">Why it works <span class="answer-draft">Draft, not in the tools yet</span></h3>
      <p class="answer-text"><strong>${escapeHtml(reason.title)}.</strong> ${escapeHtml(reason.text)} <a class="answer-source" href="${escapeHtml(reason.url)}">${escapeHtml(reason.source)}</a></p>
    </div>
    <div class="answer-part answer-judgment">
      <h3 class="answer-label">Left to your agent</h3>
      <p class="answer-text">${escapeHtml(judgment)}</p>
    </div>`;
}

function jobHtml({ id, title, count, cards }) {
  return `
      <li><a class="job" href="/catalog?container=${id}">
        <span class="job-title">${escapeHtml(title)}</span>
        <span class="job-cards">${cards.map(escapeHtml).join(", ")}</span>
        <span class="job-depth" aria-hidden="true"><span class="job-bar" style="width:${Math.max(4, Math.round((count / DEEPEST) * 100))}%"></span></span>
        <span class="job-count">${count} rules</span>
      </a></li>`;
}

function bindRequests(root) {
  const answer = root.querySelector("#answer");
  const options = [...root.querySelectorAll("[data-request]")];
  for (const option of options) {
    option.addEventListener("click", () => {
      for (const other of options) other.setAttribute("aria-pressed", String(other === option));
      answer.innerHTML = answerHtml(REQUESTS.find((request) => request.id === option.dataset.request));
    });
  }
}

export function landingPage() {
  return {
    title: TITLE,
    description: DESCRIPTION,
    path: "/",
    body: ssr(
      "landing",
      shell(
    `
  <main>
  <section class="hero">
    <div class="hero-copy">
      <p class="kicker"><span class="pip" aria-hidden="true"></span>UX data for agents that build UI</p>
      <h1 class="hero-title">Cited UX data, not invented reasons</h1>
      <p class="hero-lede">Your agent brings a request. Open UX finds the job and returns rules with their sources. What to do with them stays the agent’s call.</p>
      <div class="flex flex-wrap items-center gap-3">
        <a class="btn btn-primary h-[38px]" href="/catalog">Browse catalog</a>
        <a class="btn btn-secondary h-[38px]" href="/invite">Request access</a>
      </div>
    </div>
    <div class="ask">
      <div class="ask-pip">${PIP_LOOK}</div>
      <p class="ask-prompt" id="ask-label">Try a request</p>
      <div class="ask-options" role="group" aria-labelledby="ask-label">
        ${REQUESTS.map((request, i) => `<button type="button" class="ask-option" data-request="${request.id}" aria-pressed="${i === 0}" aria-controls="answer">${escapeHtml(request.ask)}</button>`).join("")}
      </div>
      <div class="answer" id="answer" aria-live="polite">${answerHtml(REQUESTS[0])}</div>
    </div>
  </section>
  <section class="flex w-full flex-col items-start gap-4 px-5 py-4 pb-8 md:px-12">
    <h2 class="m-0 text-xl font-semibold leading-6 text-ink">How it works</h2>
    <div class="flex w-full flex-col items-stretch gap-4 md:flex-row">
      <article class="flex h-auto flex-1 flex-col gap-2.5 overflow-hidden rounded-sm border border-line bg-card p-4 md:h-[143px]">
        <div class="flex h-2.5 gap-1" aria-hidden="true"><span class="block h-2.5 w-7 rounded bg-clay"></span><span class="block h-2.5 w-[18px] rounded bg-clay-back"></span></div>
        <p class="m-0 font-mono text-[11px] font-medium text-pip">01</p>
        <h3 class="m-0 text-base font-semibold text-ink">Connect</h3>
        <p class="m-0 text-[14px] leading-[18px] text-muted">Install the plugin and configure your key.</p>
      </article>
      <article class="flex h-auto flex-1 flex-col gap-2.5 overflow-hidden rounded-sm border border-line bg-card p-4 md:h-[143px]">
        <div class="flex h-2.5 gap-1" aria-hidden="true"><span class="block h-2.5 w-[22px] rounded bg-clay"></span><span class="block h-2.5 w-[26px] rounded bg-clay-back"></span></div>
        <p class="m-0 font-mono text-[11px] font-medium text-pip">02</p>
        <h3 class="m-0 text-base font-semibold text-ink">Map the job</h3>
        <p class="m-0 text-[14px] leading-[18px] text-muted">Pick a situation, from the whole surface down to a small piece.</p>
      </article>
      <article class="flex h-auto flex-1 flex-col gap-2.5 overflow-hidden rounded-sm border border-line bg-card p-4 md:h-[143px]">
        <div class="flex h-2.5 gap-1" aria-hidden="true"><span class="block h-2.5 w-4 rounded bg-clay-back"></span><span class="block h-2.5 w-[30px] rounded bg-clay"></span></div>
        <p class="m-0 font-mono text-[11px] font-medium text-pip">03</p>
        <h3 class="m-0 text-base font-semibold text-ink">Get guidelines</h3>
        <p class="m-0 text-[14px] leading-[18px] text-muted">Open UX gives cited rules with examples. The LLM judges the UI.</p>
      </article>
    </div>
  </section>
  <section class="jobs">
    <div class="jobs-intro">
      <h2 class="m-0 text-xl font-semibold leading-6 text-ink">Start from the job</h2>
      <p class="m-0 text-[15px] leading-[22px] text-muted">${TOTAL} rules, sorted by what people are trying to do. The bars show where the catalog is deep and where it is still thin.</p>
    </div>
    <ul class="jobs-list">
      ${JOBS.map(jobHtml).join("")}
    </ul>
  </section>
  </main>
  <section class="flex w-full flex-wrap items-center justify-between gap-4 border-y border-line bg-card px-5 py-5 md:px-12">
    <div>
      <h2 class="mb-1 mt-0 text-lg font-semibold text-ink">Join the community</h2>
      <p class="m-0 text-sm font-normal text-muted">Open UX is a shared idea — cited rules anyone can fork, cite, and improve together.</p>
    </div>
    <a class="text-sm font-medium text-pip no-underline" href="https://github.com/3dyonic/open-ux">View repo →</a>
  </section>`,
    {},
      ),
    ),
  };
}

export function renderLanding(root) {
  if (location.hash === "#register") {
    location.replace("/invite");
    return;
  }
  const page = landingPage();
  setTitle(page.title);
  if (!root.querySelector('[data-ssr-page="landing"]')) root.innerHTML = page.body;
  bindRequests(root);
}
