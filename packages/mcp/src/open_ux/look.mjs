// Opens a finished page, walks the person's task, and measures what gets in the way.
// node look.mjs page.html [tests.json] [--shots folder]. Prints JSON; exit 1 while something fails.
import { createRequire } from "node:module";
import { existsSync, readFileSync, mkdirSync } from "node:fs";
import { createServer } from "node:http";
import { execSync } from "node:child_process";
import { basename, dirname, extname, join, resolve, sep } from "node:path";

const require = createRequire(import.meta.url);
const SIZES = { phone: { width: 390, height: 844 }, desktop: { width: 1280, height: 800 } };
const MAX_BUTTONS = 30;
const MAX_PER_PROBE = 4;
const WORKERS = 4;
const MAX_SCREENS = 7;
const MIN_TESTS = 6;
const MOMENTS = ["before", "during", "wrong", "after"];
const TYPES = { ".html": "text/html; charset=utf-8", ".css": "text/css", ".js": "text/javascript", ".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg" };
const WAIT = 350;

// Time a practised person needs, by step (keystroke-level model, seconds).
const COST = { think: 1.35, press: 1.3, key: { phone: 0.4, desktop: 0.28 }, scroll: 1.0 };

// ---- probes that read the page as it stands ----------------------------------------------------
function readPage(size) {
  const found = {};
  const add = (probe, el, saw) => (found[probe] ??= []).push({ on: name(el), saw });
  const clean = (s) => (s || "").replace(/\s+/g, " ").trim();
  const name = (el) =>
    clean(el.getAttribute?.("aria-label") || el.innerText || el.value || el.placeholder || el.id || el.tagName).slice(0, 50);
  const shown = (el) => {
    const r = el.getBoundingClientRect();
    return r.width > 1 && r.height > 1 && el.checkVisibility({ opacityProperty: true, visibilityProperty: true });
  };
  const all = [...document.querySelectorAll("body *")].filter(shown);
  const controls = all.filter((el) => el.matches("button,a[href],input:not([type=hidden]),select,textarea,[role=button],[role=tab],[role=switch]"));

  for (const el of all) {
    const own = [...el.childNodes].some((n) => n.nodeType === 3 && clean(n.data));
    if (!own || el.closest("[disabled],[aria-disabled=true]")) continue;
    const s = getComputedStyle(el);
    const px = parseFloat(s.fontSize);
    if (px < 12) add("small_text", el, `${px}px`);
    if (el.scrollWidth > el.clientWidth + 1 && s.overflowX !== "visible" && s.textOverflow === "ellipsis") add("cut_off_text", el, "ends in …");
  }
  // The same sentence on row after row tells people nothing about the row.
  const said = Map.groupBy(all.filter((el) => !el.children.length && !el.closest("button,a,option,label,select")), (el) => clean(el.innerText));
  for (const [text, els] of said)
    if (els.length >= 8 && text.split(" ").length >= 4) add("same_on_every_row", els[0], `${els.length} times`);
  for (const el of controls) {
    const label = el.labels?.[0];
    const r = el.getBoundingClientRect();
    const l = label?.getBoundingClientRect();
    const inText = el.matches("a") && getComputedStyle(el).display === "inline";
    if (!inText && Math.min(Math.max(r.width, l?.width ?? 0), Math.max(r.height, l?.height ?? 0)) < 24) add("small_target", el, `${Math.round(r.width)}×${Math.round(r.height)}px`);
    const typed = el.matches("textarea,select,input:not([type=checkbox],[type=radio],[type=range],[type=file],[type=submit],[type=button],[type=color])");
    if (size === "phone" && typed && parseFloat(getComputedStyle(el).fontSize) < 16) add("phone_zooms_in", el, getComputedStyle(el).fontSize);
    if (el.matches("input,select,textarea") && !label && !el.getAttribute("aria-label") && !el.getAttribute("aria-labelledby") && !el.title) add("field_without_label", el, el.type || el.tagName);
  }
  const wide = document.documentElement.scrollWidth - innerWidth;
  if (wide > 1) {
    const worst = all.filter((el) => el.getBoundingClientRect().right > innerWidth + 1).at(-1);
    add("wider_than_screen", worst ?? document.body, `${wide}px too wide at ${size}`);
  }
  return { found, screens: +(document.documentElement.scrollHeight / innerHeight).toFixed(1), fields: controls.filter((e) => e.matches("input,select,textarea")).length, heading: clean(document.querySelector("h1")?.innerText) };
}

// ---- was the advice used? -----------------------------------------------------------------------
// Reads off the page whether it does what a sourced rule says. No verdict on the design: one row per
// rule that applies here, from the spot furthest from the rule (score 1: as the rule says).
function readAdvice(first) {
  const clean = (s) => (s || "").replace(/\s+/g, " ").trim();
  const shown = (el) => {
    const r = el.getBoundingClientRect();
    return r.width > 1 && r.height > 1 && el.checkVisibility({ opacityProperty: true, visibilityProperty: true });
  };
  const rgba = (c) => {
    const m = c.match(/[\d.]+/g)?.map(Number);
    return m && c.startsWith("rgb") ? [m[0], m[1], m[2], m[3] ?? 1] : null;
  };
  const over = (top, under) => under.map((v, i) => top[i] * top[3] + v * (1 - top[3]));
  const lum = (c) => c.map((v) => ((v /= 255) <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)).reduce((sum, v, i) => sum + v * [0.2126, 0.7152, 0.0722][i], 0);
  const contrast = (a, b) => (Math.max(lum(a), lum(b)) + 0.05) / (Math.min(lum(a), lum(b)) + 0.05);
  const behind = (el) => {
    const stack = [];
    for (let n = el; n; n = n.parentElement) {
      const s = getComputedStyle(n);
      const c = rgba(s.backgroundColor);
      if (s.backgroundImage !== "none" || !c) return null; // a picture or gradient: not measurable here
      if (c[3] > 0) stack.push(c);
      if (c[3] === 1) break;
    }
    return stack.reverse().reduce((under, c) => over(c, under), [255, 255, 255]);
  };
  const say = (el) => `“${clean(el.innerText || el.getAttribute("aria-label")).slice(0, 40)}”`;
  const all = [...document.querySelectorAll("body *")].filter(shown);
  const texts = all.filter((el) => [...el.childNodes].some((n) => n.nodeType === 3 && clean(n.data)) && !el.closest("script,style,option"));
  const rows = {};
  // Keeps the spot furthest from each rule.
  const row = (id, score, saw) => { if (!rows[id] || score < rows[id].score) rows[id] = { score, saw }; };

  // Layout: what belongs to a heading stands closer to it than what comes before.
  const headings = all.filter((el) => /^H[1-6]$/.test(el.tagName) && clean(el.innerText));
  const pieces = [...new Set([...texts, ...all.filter((el) => el.matches("img,svg,input,select,textarea,button"))])];
  for (const h of headings) {
    let box = h.parentElement;
    while (box !== document.body) {
      const s = getComputedStyle(box);
      if ((rgba(s.backgroundColor)?.[3] ?? 1) > 0 || parseFloat(s.borderTopWidth) > 0) break;
      box = box.parentElement;
    }
    const at = h.getBoundingClientRect();
    const near = pieces.filter((el) => box.contains(el) && !h.contains(el)).map((el) => el.getBoundingClientRect()).filter((r) => r.left < at.right && r.right > at.left);
    const above = Math.min(...near.filter((r) => r.bottom <= at.top + 1).map((r) => at.top - r.bottom));
    const below = Math.min(...near.filter((r) => r.top >= at.bottom - 1).map((r) => r.top - at.bottom));
    if (Number.isFinite(above) && Number.isFinite(below)) row("compose_the_layout.much_space_goes_around_heading", (above + 1) / (1.5 * Math.max(below, 0) + 0.01), `${Math.round(above)}px above ${say(h)}, ${Math.round(Math.max(below, 0))}px below`);
  }
  for (const el of texts) {
    if (el.closest("button,a,label,h1,h2,h3,h4,h5,h6")) continue;
    const range = document.createRange();
    range.selectNodeContents(el);
    const rects = [...range.getClientRects()].filter((r) => r.width > 1);
    const lines = new Set(rects.map((r) => Math.round(r.bottom / 4))).size;
    const s = getComputedStyle(el);
    const size = parseFloat(s.fontSize);
    if (lines >= 2) {
      const wide = Math.max(...rects.map((r) => r.right)) - Math.min(...rects.map((r) => r.left));
      const chars = Math.round((clean(el.innerText).length / rects.reduce((sum, r) => sum + r.width, 0)) * wide);
      row("set_type_and_color.wide_block_text", 75.5 / chars, `the widest text has about ${chars} characters a line: ${say(el)}`);
    }
    if (lines >= 3) {
      const gap = s.lineHeight === "normal" ? 1.2 : parseFloat(s.lineHeight) / size;
      row("set_type_and_color.much_space_goes_between_lines", (gap + 0.005) / 1.5, `${gap.toFixed(2)} times the text size in ${say(el)}`);
    }
  }

  // Hierarchy: one title, one look for each level, one main button, and nothing louder than what matters.
  const titles = headings.filter((h) => h.tagName === "H1");
  row("compose_the_layout.headings_divide_page", titles.length === 1 ? 1 : 0, titles.length === 1 ? `one main heading, ${say(titles[0])}` : `${titles.length} main headings`);
  const looks = Map.groupBy(headings, (h) => h.tagName);
  for (const [level, same] of looks) {
    const kinds = Map.groupBy(same, (h) => { const s = getComputedStyle(h); return `${s.fontSize} ${s.fontWeight} ${s.fontFamily}`; });
    if (same.length > 1) row("compose_the_layout.headings_look_same_everywhere", 1 / kinds.size, kinds.size === 1 ? `all ${same.length} ${level} headings look the same` : `${level} headings come in ${kinds.size} looks: ${[...kinds.values()].map((k) => say(k[0])).join(", ")}`);
  }
  const filled = all.filter((el) => {
    if (!el.matches("button,[role=button],input[type=submit],a[href]") || el.matches("[aria-pressed],[aria-selected],[role=tab],:disabled")) return false;
    const [own, under] = [behind(el), behind(el.parentElement)];
    return own && under && contrast(own, under) >= 3;
  });
  if (filled.length) row("compose_the_layout.page_start_its_main_task", 1 / filled.length, filled.length === 1 ? `one filled button, ${say(filled[0])}` : `${filled.length} filled buttons: ${filled.slice(0, 4).map(say).join(", ")}`);
  const seen = texts.filter((el) => { const r = el.getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight; });
  if (seen.length && scrollY === 0) {
    const size = (el) => parseFloat(getComputedStyle(el).fontSize);
    const top = Math.max(...seen.map(size));
    const biggest = seen.filter((el) => size(el) === top);
    const matters = (el) => el.closest("h1") || first.some((w) => clean(el.innerText).toLowerCase().includes(w.toLowerCase()) || w.toLowerCase().includes(clean(el.innerText).toLowerCase()));
    row("visual_hierarchy", biggest.every(matters) ? 1 : 0, `the biggest words are ${say(biggest.find((el) => !matters(el)) ?? biggest[0])}, ${top}px`);
  }

  // Color: the weakest text against what is behind it.
  for (const el of texts) {
    if (el.closest("[disabled],[aria-disabled=true]")) continue;
    const s = getComputedStyle(el);
    const [fg, bg] = [rgba(s.color), behind(el)];
    if (!fg || !bg) continue;
    const px = parseFloat(s.fontSize);
    const need = px >= 24 || (px >= 18.66 && Number(s.fontWeight) >= 700) ? 3 : 4.5;
    const ratio = contrast(over(fg, bg), bg);
    row("set_type_and_color.strong_contrast_text", ratio / need, `the weakest text has ${ratio.toFixed(1)} to 1, ${say(el)}`);
  }
  return rows;
}

const NEED = {
  small_text: "12px or more",
  phone_zooms_in: "16px or more in every field: an iPhone zooms the page when you tap smaller text",
  small_target: "24×24px or more",
  same_on_every_row: "what is true for this row: its own reason, or nothing",
  cut_off_text: "the whole text, or a way to read it",
  field_without_label: "a label people and screen readers can find",
  wider_than_screen: "no sideways scrolling",
  nothing_happens: "pressing it does something people can see",
  covered: "nothing on top of it",
  page_error: "no script errors",
  moves_by_itself: "nothing jumps while people read",
  enter_does_nothing: "pressing Enter does what the button does",
  lost_on_reload: "what they typed is still there after a reload (never card details or passwords)",
  no_focus_mark: "a visible mark when reached with the keyboard",
};

// ---- finding things the way a person names them ------------------------------------------------
const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&").replace(/\s+/g, "\\s+");
async function firstShown(list) {
  for (const loc of list) {
    const n = Math.min(await loc.count(), 12);
    for (let i = 0; i < n; i++) if (await loc.nth(i).isVisible()) return loc.nth(i);
  }
  return null;
}
function control(page, text) {
  const exact = new RegExp(`^\\s*${esc(text)}\\s*$`, "i");
  const loose = new RegExp(esc(text), "i");
  const roles = ["button", "link", "radio", "checkbox", "switch", "tab", "menuitem", "option"];
  return firstShown([
    ...roles.map((r) => page.getByRole(r, { name: exact })),
    page.locator("label").filter({ hasText: exact }),
    ...roles.map((r) => page.getByRole(r, { name: loose })),
    page.locator("label,summary").filter({ hasText: loose }),
    page.getByText(loose),
  ]);
}
const field = (page, text) => {
  const t = new RegExp(esc(text), "i");
  return firstShown([page.getByLabel(t), page.getByPlaceholder(t), page.getByRole("textbox", { name: t }), page.getByRole("combobox", { name: t })]);
};

// Where is this text, and can it be seen without scrolling?
const seek = (page, text, near) =>
  page.evaluate(
    ([text, near]) => {
      const norm = (s) => (s || "").replace(/[\s\u00a0]+/g, " ").replace(/[’‘]/g, "'").trim().toLowerCase();
      const shown = (e) => e.checkVisibility({ opacityProperty: true, visibilityProperty: true }) && e.getClientRects().length;
      const holds = (e, t) => norm(e.innerText).includes(norm(t)) || norm(e.value).includes(norm(t)) || norm(e.getAttribute("aria-label")).includes(norm(t));
      const smallest = (t, root) => {
        const hits = [root, ...root.querySelectorAll("*")].filter((e) => shown(e) && holds(e, t));
        return hits.filter((e) => !hits.some((o) => o !== e && e.contains(o)));
      };
      let hits = smallest(text, document.body);
      if (near) {
        const close = [];
        for (const n of smallest(near, document.body)) {
          let box = n;
          for (let i = 0; i < 6 && box && !holds(box, text); i++) box = box.parentElement;
          if (box && holds(box, text) && box.getBoundingClientRect().height <= 320) close.push(...smallest(text, box));
        }
        hits = close;
      }
      const inView = hits.some((e) => {
        const r = e.getBoundingClientRect();
        return r.top >= 0 && r.bottom <= innerHeight && r.width > 0;
      });
      return { there: hits.length > 0, inView };
    },
    [text, near ?? null],
  );

// Facts that belong together: wherever one shows, is the other in the same block?
const apart = (page, pairs) =>
  page.evaluate((pairs) => {
    const norm = (s) => (s || "").replace(/[\s\u00a0]+/g, " ").replace(/[’‘]/g, "'").trim().toLowerCase();
    const shown = (e) => e.checkVisibility({ opacityProperty: true, visibilityProperty: true }) && e.getClientRects().length;
    const text = (e) => norm(e.matches?.("input,textarea") ? e.value : e.innerText);
    const all = [...document.querySelectorAll("body *")].filter((e) => shown(e) && !e.matches("script,style,option"));
    return pairs.flatMap(({ when, also }) => {
      const hits = all.filter((e) => text(e).includes(norm(when)));
      return hits.filter((e) => !hits.some((o) => o !== e && e.contains(o))).flatMap((e) => {
        let box = e;
        while (box.parentElement && box.parentElement !== document.body && box.parentElement.getBoundingClientRect().height <= 260) box = box.parentElement;
        const near = text(box) + [...box.querySelectorAll("input,textarea")].map((x) => norm(x.value)).join(" ");
        const words = [also].flat().map(norm);
        return words.some((w) => near.includes(w)) ? [] : [`"${when}" shows without "${[also].flat()[0]}" in: ${text(box).slice(0, 90)}`];
      });
    });
  }, pairs);

// A rule the page says it follows: do all its words show close together, as people see it? Gives those texts.
const together = (page, rules) =>
  page.evaluate((rules) => {
    const flat = (s) => (s || "").replace(/[\s\u00a0]+/g, " ").trim();
    const norm = (s) => flat(s).replace(/[’‘]/g, "'").toLowerCase();
    const shown = (e) => e.checkVisibility({ opacityProperty: true, visibilityProperty: true }) && e.getClientRects().length;
    const text = (e) => flat([e.innerText, ...[e, ...e.querySelectorAll("input,textarea")].map((x) => x.value)].filter(Boolean).join(" "));
    const all = [...document.querySelectorAll("body *")].filter((e) => shown(e) && !e.matches("script,style,option"));
    const smallest = (word) => {
      const hits = all.filter((e) => norm(text(e)).includes(norm(word)));
      return hits.filter((e) => !hits.some((o) => o !== e && e.contains(o)));
    };
    const span = (els) => {
      const at = els.map((e) => e.getBoundingClientRect());
      return Math.max(...at.map((r) => r.bottom)) - Math.min(...at.map((r) => r.top));
    };
    return rules.flatMap(([id, words]) => {
      const [first, ...rest] = words.map(smallest);
      for (const start of first) {
        // From each place the first words show, the nearest place of each of the others.
        const spot = rest.reduce((els, hits) => (els && hits.length ? [...els, hits.reduce((a, b) => (span([...els, b]) < span([...els, a]) ? b : a))] : null), [start]);
        if (!spot || span(spot) > 320) continue;
        const outer = [...new Set(spot)].filter((e, _, els) => !els.some((o) => o !== e && o.contains(e)));
        outer.sort((a, b) => (a.compareDocumentPosition(b) & 4 ? -1 : 1));
        return [[id, outer.map(text).join(" … ").slice(0, 160)]];
      }
      return [];
    });
  }, rules);

async function open(browser, url, size) {
  const page = await browser.newPage({ viewport: SIZES[size], hasTouch: size === "phone", reducedMotion: "reduce" });
  page.errors = [];
  page.on("pageerror", (e) => page.errors.push(String(e.message).slice(0, 120)));
  page.on("dialog", (d) => ((page.asked = d.message()), d.accept()));
  page.setDefaultTimeout(2500);
  await page.goto(url);
  await page.waitForTimeout(WAIT);
  return page;
}

// ---- steps: one small command each ---------------------------------------------------------------
const STEPS = {
  async see(page, s) {
    const end = Date.now() + (s.within ?? 1500);
    let hit;
    do {
      hit = await seek(page, s.see, s.near);
      if (hit.there && (!s.without_scroll || hit.inView)) return null;
      await page.waitForTimeout(100);
    } while (Date.now() < end);
    const where = s.near ? ` near "${s.near}"` : "";
    return hit.there ? `"${s.see}"${where} is there, but only after scrolling` : `"${s.see}"${where} is not on the screen`;
  },
  async not_see(page, s) {
    return (await seek(page, s.not_see)).there ? `"${s.not_see}" is on the screen` : null;
  },
  async press(page, s, cost) {
    const el = await control(page, s.press);
    if (!el) return `nothing to press called "${s.press}"`;
    const before = await page.evaluate(() => scrollY);
    try {
      await el.click();
    } catch (e) {
      return `"${s.press}" can't be pressed: ${/intercepts/.test(e.message) ? "something is on top of it" : "it is off or out of reach"}`;
    }
    const moved = Math.abs((await page.evaluate(() => scrollY)) - before) / page.viewportSize().height;
    cost.add(COST.think + COST.press + Math.ceil(moved - 0.1) * COST.scroll);
    cost.presses++;
    await page.waitForTimeout(WAIT);
    return null;
  },
  async type(page, s, cost) {
    const el = await field(page, s.in);
    if (!el) return `no field called "${s.in}"`;
    if (await el.evaluate((e) => e.tagName === "SELECT")) await el.selectOption({ label: s.type }).catch(() => el.selectOption(s.type));
    else await el.fill(s.type);
    cost.add(COST.think + COST.press + s.type.length * COST.key[cost.size]);
    cost.keys += s.type.length;
    return null;
  },
  async key(page, s) {
    await page.keyboard.press(s.key);
    await page.waitForTimeout(WAIT);
    return null;
  },
  async reload(page) {
    await page.reload();
    await page.waitForTimeout(WAIT);
    return null;
  },
  async wait(page, s) {
    await page.waitForTimeout(Math.min(s.wait, 8000));
    return null;
  },
};

async function walk(browser, url, test, size, shoot, pairs, rules, first) {
  const page = await open(browser, url, size);
  const cost = { size, seconds: 0, presses: 0, keys: 0, add(s) { this.seconds += s; } };
  const out = { test: test.say, screen: size, pictures: [], found: {} };
  const find = async () => {
    const open = rules.filter(([id]) => !(id in out.found));
    if (open.length) Object.assign(out.found, Object.fromEntries(await together(page, open).catch(() => [])));
  };
  await find();
  const keep = async (when) => out.pictures.push({ wrong: when !== "at the end", say: `${test.say} (${when})`, png: (await page.screenshot()).toString("base64") });
  for (const [i, step] of test.steps.entries()) {
    const kind = Object.keys(STEPS).find((k) => k in step);
    let wrong;
    try {
      wrong = kind ? await STEPS[kind](page, step, cost) : `unknown step ${JSON.stringify(step)}`;
    } catch (e) {
      wrong = String(e.message).split("\n")[0].slice(0, 160);
    }
    if (shoot && test.when === "wrong" && kind === "press" && !wrong && !out.pictures.length) await keep("when it goes wrong");
    if (wrong) {
      out.failed = `step ${i + 1}: ${wrong}`;
      break;
    }
    await find();
  }
  if (!out.failed && page.errors.length) out.failed = `script error: ${page.errors[0]}`;
  out.advice = await page.evaluate(readAdvice, first).catch(() => ({}));
  out.apart = await apart(page, pairs).catch(() => []);
  if (shoot && (cost.presses || cost.keys)) await keep("at the end");
  if (cost.presses || cost.keys) out.effort = { seconds: Math.round(cost.seconds), presses: cost.presses, typed: cost.keys };
  await page.close();
  return out;
}

// ---- probes that press things --------------------------------------------------------------------
const snapshot = (page) =>
  page.evaluate(() => {
    const v = [...document.querySelectorAll("input,select,textarea,details,dialog,[aria-expanded],[aria-pressed],[aria-selected]")]
      .map((e) => `${e.value}|${e.checked}|${e.open}|${e.ariaExpanded}|${e.ariaPressed}|${e.ariaSelected}`).join();
    return `${document.body.outerHTML}|${v}|${location.href}|${Math.round(scrollY)}|${document.activeElement?.id}`;
  });

async function pressEverything(browser, url, size) {
  const found = {};
  const add = (probe, on, saw) => (found[probe] ??= []).push({ on, saw });
  const first = await open(browser, url, size);
  const names = await first.evaluate(() =>
    [...document.querySelectorAll("button,[role=button],a[href='#'],a[href='']")]
      .filter((e) => e.checkVisibility() && e.getClientRects().length && !e.disabled && e.ariaDisabled !== "true")
      .map((e) => ({ text: (e.ariaLabel || e.innerText || "").replace(/\s+/g, " ").trim(), on: e.ariaPressed === "true" || e.ariaSelected === "true" || e.ariaCurrent != null })),
  );
  await first.close();
  const seen = new Set();
  const todo = names.map((n, i) => ({ ...n, i })).filter((n) => !n.on && !seen.has(n.text) && seen.add(n.text)).slice(0, MAX_BUTTONS);
  const queue = [...todo];
  const worker = async () => {
    for (let next = queue.shift(); next; next = queue.shift()) {
      const page = await open(browser, url, size);
      await pressOne(page, next, add).catch(() => {});
      await page.close();
    }
  };
  await Promise.all(Array.from({ length: WORKERS }, worker));
  return { found, pressed: todo.length, of: names.length };
}

async function pressOne(page, { text, i }, add) {
  const el = page.locator("button,[role=button],a[href='#'],a[href='']").locator("visible=true").nth(i);
  if (((await el.count()) && (await el.evaluate((e) => (e.ariaLabel || e.innerText || "").replace(/\s+/g, " ").trim()))) !== text) return;
  await el.scrollIntoViewIfNeeded().catch(() => {});
  const before = await snapshot(page);
  page.asked = null;
  try {
    await el.click({ timeout: 1500 });
  } catch (e) {
    if (/intercepts/.test(e.message)) add("covered", text, "something is on top of it");
    return;
  }
  await page.waitForTimeout(WAIT);
  if (!page.asked && (await snapshot(page)) === before) add("nothing_happens", text || "a button without a name", "pressed, and nothing changed");
  if (page.errors.length) add("page_error", text, page.errors[0]);
}

async function keyboard(browser, url) {
  const page = await open(browser, url, "desktop");
  const found = [];
  const look = () => page.evaluate(() => { const e = document.activeElement; if (!e || e === document.body) return null; const near = [e, e.parentElement, e.nextElementSibling, e.closest("label")].filter(Boolean); return { n: (e.ariaLabel || e.innerText || e.labels?.[0]?.innerText || e.id || e.tagName).trim().slice(0, 40), s: near.map((x) => { const c = getComputedStyle(x); return [c.outlineStyle === "none" ? 0 : c.outlineWidth, c.boxShadow, c.borderColor, c.backgroundColor, c.textDecorationLine].join(); }).join("|"), i: [...document.querySelectorAll("*")].indexOf(e) }; });
  for (let k = 0; k < 15; k++) {
    await page.keyboard.press("Tab");
    await page.waitForTimeout(30);
    const on = await look();
    if (!on) break;
    await page.evaluate(() => document.activeElement.blur());
    const off = await page.evaluate((i) => { const e = document.querySelectorAll("*")[i]; const near = [e, e.parentElement, e.nextElementSibling, e.closest("label")].filter(Boolean); return near.map((x) => { const c = getComputedStyle(x); return [c.outlineStyle === "none" ? 0 : c.outlineWidth, c.boxShadow, c.borderColor, c.backgroundColor, c.textDecorationLine].join(); }).join("|"); }, on.i);
    if (on.s === off) found.push({ on: on.n, saw: "no change when focused" });
    await page.evaluate((i) => document.querySelectorAll("*")[i].focus(), on.i);
  }
  await page.close();
  return found.length ? { no_focus_mark: found } : {};
}

// A field with its own button: people press Enter. One fresh page per field, so
// nothing an earlier Enter did gets in the way.
async function enterKey(browser, url, size) {
  const found = [];
  const first = await open(browser, url, size);
  const boxes = await first.evaluate(() => {
    const kind = (e) => e.matches("input") && /^(text|email|tel|number|)$/.test(e.type);
    const all = [...document.querySelectorAll("*")];
    return all.flatMap((e, i) => {
      if (!kind(e) || e.form || !e.checkVisibility() || e.disabled || e.readOnly) return [];
      let box = e.parentElement;
      while (box && !box.querySelector("button")) box = box.parentElement;
      if (!box || [...box.querySelectorAll("input,select,textarea")].filter((x) => x.checkVisibility()).length > 1) return [];
      return [{ i, name: (e.labels?.[0]?.innerText || e.ariaLabel || e.placeholder || e.id).trim().slice(0, 40) }];
    });
  });
  await first.close();
  const words = async (page) => (await snapshot(page)).split("|")[0];
  await Promise.all(boxes.slice(0, 4).map(async ({ i, name }) => {
    const page = await open(browser, url, size);
    const before = await words(page);
    await page.locator("*").nth(i).focus();
    await page.keyboard.type("Sam");
    await page.waitForTimeout(WAIT);
    const live = (await words(page)) !== before;
    await page.keyboard.press("Enter");
    await page.waitForTimeout(WAIT);
    if (!live && (await words(page)) === before) found.push({ on: name, saw: "typed, pressed Enter, and the page says the same as before (did the same key press undo it?)" });
    await page.close();
  }));
  return found.length ? { enter_does_nothing: found } : {};
}

// What has to be on the first view, at the size people mostly use.
async function firstView(browser, url, size, words) {
  const page = await open(browser, url, size);
  const missing = [];
  for (const text of words) {
    const hit = await seek(page, text);
    if (!hit.inView) missing.push(`"${text}" ${hit.there ? "needs scrolling" : "is not on the screen"}`);
  }
  await page.close();
  return missing;
}

async function shift(browser, url, size) {
  const page = await browser.newPage({ viewport: SIZES[size] });
  await page.addInitScript(() => {
    window.__s = 0;
    new PerformanceObserver((l) => l.getEntries().forEach((e) => !e.hadRecentInput && (window.__s += e.value))).observe({ type: "layout-shift", buffered: true });
  });
  await page.goto(url);
  await page.waitForTimeout(3000);
  const s = await page.evaluate(() => window.__s);
  await page.close();
  return s > 0.1 ? { moves_by_itself: [{ on: "the page", saw: `shift of ${s.toFixed(2)} in three seconds, 0.1 is the limit` }] } : {};
}

// Fills the form, reloads, and looks whether the work is still there.
async function reload(browser, url, size) {
  const page = await open(browser, url, size);
  const fill = () =>
    page.evaluate(() => {
      const secret = /cc-|password|one-time/;
      const boxes = [...document.querySelectorAll("input:not([type]),input[type=text],input[type=email],input[type=tel],textarea")].filter(
        (e) => e.checkVisibility() && !e.readOnly && !e.disabled && !secret.test(e.autocomplete) && !/card|cvc|cvv|security|expiry|search/i.test(`${e.id} ${e.name} ${e.placeholder} ${e.labels?.[0]?.innerText}`),
      );
      return boxes.map((e) => ({ i: [...document.querySelectorAll("*")].indexOf(e), long: e.tagName === "TEXTAREA", type: e.type, name: (e.labels?.[0]?.innerText || e.ariaLabel || e.placeholder || e.id).trim().slice(0, 40) }));
    });
  const boxes = await fill();
  if (!(boxes.length >= 3 || boxes.some((b) => b.long))) return page.close().then(() => ({}));
  const all = page.locator("*");
  const typed = [];
  for (const b of boxes.slice(0, 8)) {
    const say = b.type === "email" ? "sam@example.com" : b.type === "tel" ? "0612345678" : "Sam Example";
    if (await all.nth(b.i).fill(say, { timeout: 800 }).then(() => true, () => false)) typed.push({ ...b, say });
  }
  await page.keyboard.press("Tab");
  await page.waitForTimeout(900);
  await page.reload();
  await page.waitForTimeout(WAIT);
  const kept = await page.evaluate(() => [...document.querySelectorAll("input,textarea")].map((e) => e.value).join("|"));
  await page.close();
  const lost = typed.length && !/Sam Example|sam@example.com|0612345678/.test(kept);
  return lost ? { lost_on_reload: [{ on: typed.map((b) => b.name).join(", ").slice(0, 90), saw: "typed, reloaded, and all of it was gone" }] } : {};
}

// ---- put it together -------------------------------------------------------------------------------
// MCP clients start servers without NODE_PATH, so also look where global packages live.
function browserTools() {
  const roots = [undefined, process.cwd(), () => execSync("npm root -g", { encoding: "utf8" }).trim(), join(dirname(process.execPath), "..", "lib", "node_modules")];
  for (const root of roots) {
    try {
      const base = typeof root === "function" ? root() : root;
      return require(base ? require.resolve("playwright", { paths: [base, dirname(base)] }) : "playwright");
    } catch {}
  }
  throw new Error("look needs Playwright: npm install -g playwright && npx playwright install chromium");
}

// Everything worth looking at in one picture: what went wrong, where the tests ended, both screen sizes.
async function sheet(browser, [near, far], tests, size, path) {
  const seen = new Set();
  const fresh = (p) => !seen.has(p.png) && seen.add(p.png);
  const reached = tests.flatMap((t) => t.pictures);
  const wrong = reached.filter((p) => p.wrong);
  const shown = [{ say: "First view", png: near.first }, ...wrong, ...reached.filter((p) => !p.wrong)].filter(fresh).slice(0, MAX_SCREENS);
  const pictures = [...shown, { say: "Whole page", png: near.whole }, { say: `First view, ${size === "phone" ? "desktop" : "phone"}`, png: far.first }];
  const w = size === "phone" ? 300 : 620;
  const page = await browser.newPage({ viewport: { width: size === "phone" ? 1260 : 1290, height: 400 } });
  const safe = (s) => s.replace(/[&<>]/g, (c) => `&#${c.charCodeAt(0)};`);
  await page.setContent(`<body style="margin:10px;display:flex;flex-wrap:wrap;gap:10px;font:600 14px sans-serif;background:#ccc">${pictures.map((p) => `<figure style="margin:0;width:${w}px"><figcaption>${safe(p.say)}</figcaption><img style="max-width:100%;max-height:${size === "phone" ? 900 : 800}px;display:block" src="data:image/png;base64,${p.png}"></figure>`).join("")}`);
  await page.waitForTimeout(200);
  await page.screenshot({ path, fullPage: true });
  await page.close();
}

// Which people and moments no test speaks for.
function uncovered({ first, together, ask, tests }) {
  const gaps = MOMENTS.filter((m) => !tests.some((t) => t.when === m)).map((m) => `no test for the moment "${m}"`);
  const people = new Set(tests.map((t) => (t.who ?? "").trim().toLowerCase()).filter(Boolean));
  if (people.size < 2) gaps.push("only one person speaks: who else receives this, answers for it or gets told?");
  if (tests.length < MIN_TESTS) gaps.push(`${tests.length} tests, at least ${MIN_TESTS}`);
  if (!first?.length) gaps.push("first is empty: what must they see without scrolling?");
  const plain = (s) => String(s ?? "").replace(/\s+/g, " ").trim().toLowerCase();
  const seen = tests.flatMap((t) => t.steps.map((s) => plain(s.see))).filter(Boolean);
  if (!(ask?.length >= 2)) gaps.push("ask has fewer than two: what would people worry about that the facts don't say?");
  for (const { ask: what, page_says } of ask ?? []) {
    const says = plain(page_says);
    if (!says || !seen.some((s) => says.includes(s) || s.includes(says))) gaps.push(`no test sees what the page says for now about: ${what}`);
  }
  if (!together) gaps.push("together is missing: which facts mislead when they stand alone? [] if none do");
  return gaps;
}

async function main(args) {
  const shots = args.includes("--shots") ? args.splice(args.indexOf("--shots"), 2)[1] : null;
  const [file, testFile] = args;
  const plan = testFile ? JSON.parse(readFileSync(testFile, "utf8")) : { tests: [] };
  const rules = Object.entries(plan.rules ?? {}).filter(([, r]) => r?.shows?.length).map(([id, r]) => [id, [r.shows].flat()]);
  const main = plan.screen === "desktop" ? "desktop" : "phone";
  // Over http, not file://, so that saving in the browser behaves as it will for people.
  const root = dirname(resolve(file));
  const server = createServer((ask, answer) => {
    const path = resolve(root, `.${decodeURIComponent(new URL(ask.url, "http://x").pathname)}`);
    if (!path.startsWith(root + sep) || !existsSync(path)) return answer.writeHead(404).end();
    answer.writeHead(200, { "content-type": TYPES[extname(path)] ?? "application/octet-stream" }).end(readFileSync(path));
  });
  await new Promise((ready) => server.listen(0, "127.0.0.1", ready));
  const url = `http://127.0.0.1:${server.address().port}/${encodeURIComponent(basename(file))}`;
  const { chromium } = browserTools();
  const browser = await chromium.launch();
  const other = main === "phone" ? "desktop" : "phone";
  const read = async (size) => {
    const page = await open(browser, url, size);
    const r = await page.evaluate(readPage, size);
    r.errors = page.errors;
    r.advice = await page.evaluate(readAdvice, plan.first ?? []);
    if (shots) {
      mkdirSync(shots, { recursive: true });
      r.first = (await page.screenshot()).toString("base64");
      r.whole = (await page.screenshot({ path: `${shots}/${size}.png`, fullPage: true })).toString("base64");
    }
    await page.close();
    return r;
  };
  const [a, b, pressed, keys, moved, lost, enter, missing, ...tests] = await Promise.all([
    read(main), read(other), pressEverything(browser, url, main), keyboard(browser, url), shift(browser, url, main), reload(browser, url, main), enterKey(browser, url, main), firstView(browser, url, main, plan.first ?? []),
    ...plan.tests.map((t) => walk(browser, url, t, t.screen ?? main, shots, plan.together ?? [], rules, plan.first ?? [])),
  ]);
  if (shots && tests.length) await sheet(browser, [a, b], tests, main, `${shots}/states.png`);
  const found = Object.assign({}, ...tests.map((t) => t.found));
  const unseen = rules.filter(([id]) => !(id in found)).map(([id, words]) => `${id}: nowhere does the page show ${words.map((w) => `"${w}"`).join(" and ")} close together`);
  const split = [...new Set(tests.flatMap((t) => t.apart))];
  // Both sizes as the page opens, and where each test ended: the spot furthest from the rule counts.
  const advice = {};
  for (const [size, rows] of [[main, a.advice], [other, b.advice], ...tests.map((t) => [t.screen ?? main, t.advice])])
    for (const [id, { score, saw }] of Object.entries(rows ?? {}))
      if (!advice[id] || score < advice[id].score) advice[id] = { used: score >= 1, score, saw: `${saw} (${size})` };
  for (const row of Object.values(advice)) delete row.score;
  tests.forEach((t) => (delete t.pictures, delete t.apart, delete t.found, delete t.advice, delete t.screen));
  await browser.close();
  server.close();
  const problems = [];
  const all = [[main, a.found], [other, b.found], [main, pressed.found], ["desktop", keys], [main, moved], [main, lost], [main, enter], [main, a.errors.length ? { page_error: [{ on: "the page", saw: a.errors[0] }] } : {}]];
  const done = new Set();
  for (const [size, found] of all)
    for (const [probe, rows] of Object.entries(found)) {
      const fresh = rows.filter((r) => !done.has(`${probe}|${r.on}`) && done.add(`${probe}|${r.on}`));
      if (fresh.length) problems.push({ problem: probe, need: NEED[probe], at: size, count: fresh.length, where: fresh.slice(0, MAX_PER_PROBE) });
    }
  const failed = tests.filter((t) => t.failed);
  const gaps = uncovered(plan);
  const ok = !failed.length && !problems.length && !gaps.length && !missing.length && !split.length && !unseen.length;
  console.log(JSON.stringify({ ok, ...(gaps.length && { nobody_asks: gaps }), ...(missing.length && { not_in_first_view: missing }), ...(split.length && { torn_apart: split.slice(0, 8) }), ...(unseen.length && { rules_not_shown: unseen }), ...(rules.length && { rules_found: found }), advice, failed_tests: failed, problems, passed: tests.filter((t) => !t.failed).map((t) => (t.effort ? `${t.test} (${t.effort.presses} presses, ${t.effort.typed} characters, about ${t.effort.seconds} s)` : t.test)), size: { [main]: { screens_long: a.screens, fields: a.fields }, [other]: { screens_long: b.screens } }, pressed: `${pressed.pressed} of ${pressed.of} buttons` }, null, 1));
  process.exit(ok ? 0 : 1);
}
main(process.argv.slice(2)).catch((e) => (console.error(String(e.message ?? e)), process.exit(2)));
