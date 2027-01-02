export type Cited = { source: string; words?: string }
export type Line = { text: string; when?: string; sources: Cited[] }
export type Shown = { show: string; why?: string; words?: string; source?: string }
export type Page = { hint: string; do: string; source: string; words: string; right: Shown[]; wrong: Shown[] }
export type Rule = {
  question: string
  do?: Line
  options?: Line[]
  unless?: Line[]
  avoid?: Line[]
  why?: Cited
  examples: Page[]
}
export type Variant = { id: string; overview: string }
export type Component = {
  title: string
  apply_when?: string
  not_when?: string
  vs: { id: string; why: string }[]
  variants: { state?: Variant[] }
  accessibility?: Variant[]
  keyboard?: Variant[]
}
export type Pack = { rules: Rule[]; layout: Rule[]; look_for: { ask: string; why: Cited }[]; components: Component[] }
/** One citation or rationale: what the agent answered for it (read), and what shows it was followed. */
export type Checked = {
  area: string
  question: string
  rule: string
  source: string
  /** page: the page shows it. said: the agent says so. skip: left out, and why. */
  status: 'page' | 'said' | 'skip'
  text: string
  answer?: string
}
export type Verdict = { rules: Checked[]; tried: string[]; known: string[] }
export type Card = {
  'open-ux/asked'?: string
  'open-ux/pack'?: Pack
  'open-ux/results'?: Verdict
}

declare module 'claude-code' {
  interface PluginState {
    'open-ux-cards': {
      /** What each card shows, by the id of the tool call it came from. */
      cards: StateFamily<Card | null>
      /** The one line open in a card; empty when all are closed. */
      open: StateFamily<string>
      /** The names of the cards and slates that are collapsed. */
      shut: StateFamily<string[]>
      /** The example page shown in the open line. */
      page: StateFamily<number>
    }
  }
}
