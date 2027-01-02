import { update } from 'claude-code'
import type { Register } from 'claude-code'

import type { Card, Checked, Cited, Component, Line, Rule, Shown } from '../types'

const INK = '#1F1B16'
const CLAY = '#ecdcca'
const PIP = '#FF4B00'
const LINE = '#cbbba8'

const FILE = /[^"\\\s]*open-ux-[^"\\\s]*\/(?:the-pack|harness-verdict)\.html/
const OWN = /<script type="application\/json" id="own">([\s\S]*?)<\/script>/

// A slate: its band, its border and the mark before each line. The mark's shape says the same as its color.
type Tone = { band: string; edge: string; mark: string; color: string }
const TONES = {
  page: { band: '#d5eedd', edge: '#1A7F37', mark: '✓', color: 'success' },
  said: { band: '#d8e6f6', edge: '#3b73af', mark: '●', color: 'suggestion' },
  skip: { band: '#e6e2dc', edge: '#8b8177', mark: '–', color: 'inactive' },
  known: { band: '#f8d6d6', edge: '#B82A2A', mark: '!', color: 'error' },
  plain: { band: CLAY, edge: LINE, mark: '', color: 'text' },
  color: { band: '#e9def5', edge: '#7a4fb0', mark: '', color: 'text' },
  rationale: { band: '#f8e5bd', edge: '#b07a10', mark: '', color: 'text' },
} satisfies Record<string, Tone>

// The areas of the verdict, in the order shown.
const AREAS = [
  ['Content', TONES.plain],
  ['Layout', TONES.said],
  ['Hierarchy', TONES.page],
  ['Color', TONES.color],
  ['Rationale', TONES.rationale],
] as const
const SHOWN = { page: 'Followed, on the page', said: 'Followed, your agent says', skip: 'Skipped, and why' }
const followed = (rows: Checked[]) => rows.filter(r => r.status !== 'skip').length
// The definition of done: everything given was read, then followed or skipped with a reason.
const done = (rows: Checked[]) => {
  const skipped = rows.length - followed(rows)

  return `${rows.length} given, ${rows.length} read, ${followed(rows)} followed${skipped ? `, ${skipped} skipped with a reason` : ''}`
}
const say = (n: number, one: string) => `${n} ${one}${n === 1 ? '' : 's'}`
// What a title is remembered by: the part before its counts.
const nameOf = (title: string) => title.split(':')[0]!
const plain = (id: string) => id.replaceAll('_', ' ')

// What a line opens to is one markdown text: the desktop app leaves deeply nested boxes blank.
const text = (words: string) => words.replace(/[\\`*_[\]<>~|#]/g, '\\$&').replace(/\s*\n\s*/g, ' ')
const join = (...blocks: (string | false | undefined)[]) => blocks.filter(Boolean).join('\n\n')
const quote = ({ source, words }: Cited) => `> ${words ? `“${text(words)}”  \n> ` : ''}*${text(source)}*`
const list = (title: string, items: string[]) =>
  items.length > 0 && `**${title}**\n\n${items.map(item => `- ${item}`).join('\n')}`
const lines = (title: string, rows: Line[] = []) =>
  list(
    title,
    rows.map(
      r =>
        `${text(r.text)}${r.when ? ` (when ${text(r.when)})` : ''} *${text([...new Set(r.sources.map(s => s.source))].join(', '))}*`,
    ),
  )
const example = (x: Shown) => {
  const notes = [x.why && text(x.why), x.words && x.source && `*Example from ${text(x.source)}*`].filter(Boolean)

  return `${text(x.show)}${notes.length ? ` (${notes.join('; ')})` : ''}`
}
const ruleText = (rule: Rule, page: number) => {
  const now = rule.examples[page]

  return join(
    rule.do && `**${text(rule.do.text)}**`,
    ...(rule.do?.sources.map(quote) ?? []),
    lines('Any of these', rule.options),
    lines('It can differ', rule.unless),
    lines('Avoid', rule.avoid),
    rule.why && `**Why it works**\n\n${quote(rule.why)}`,
    now && `**Example ${page + 1} of ${rule.examples.length}: ${text(now.hint)}**\n\n${text(now.do)}`,
    now && list('Right', now.right.map(example)),
    now && list('Wrong', now.wrong.map(example)),
    now && quote(now),
  )
}
const componentText = (c: Component) =>
  join(
    c.apply_when && `**Use it when**\n\n${text(c.apply_when)}`,
    c.not_when && `**Not when**\n\n${text(c.not_when)}`,
    list(
      'Often mixed up with',
      c.vs.map(v => text(`${plain(v.id)}: ${v.why}`)),
    ),
    list(
      'States',
      (c.variants.state ?? []).map(v => text(`${plain(v.id)}: ${v.overview}`)),
    ),
    list(
      'Accessibility',
      (c.accessibility ?? []).map(v => text(v.overview)),
    ),
    list(
      'Keyboard',
      (c.keyboard ?? []).map(v => text(v.overview)),
    ),
  )
const checkedText = (r: Checked) =>
  join(
    `**We gave**\n\n${text(r.rule)}  \n*${text(r.source)}*`,
    r.answer &&
      r.status !== 'skip' &&
      r.answer !== r.text &&
      `**Your agent read it and answered**\n\n${text(r.answer)}`,
    `**${SHOWN[r.status]}**\n\n${text(r.text)}`,
  )

export const register: Register = on => {
  on('tool.call', { tool: /^mcp__open-ux-trial__(start|note)$/ }, async ($, e, next) => {
    const ran = await next(e)
    const path = (ran.text ?? JSON.stringify(ran.result ?? '')).match(FILE)?.[0]
    if (ran.deny !== undefined || !path) return ran
    const own = (await $.fs.read(path)).match(OWN)?.[1]
    const card = own ? (JSON.parse(own) as Card | null) : null
    if (!card) return ran
    const id = e.tool_use_id
    await $.state.set({ plugin: 'open-ux-cards', key: 'cards', id }, card)
    const placed = await $.ui.place({ id })
    const told = placed.isPlaced
      ? 'The Open UX card is drawn in the chat, so the person has it. Do not send the card file.'
      : `The Open UX card is not drawn in the chat (${placed.reason}). Send the card file.`

    return { ...ran, context: [...(ran.context ?? []), told] }
  })

  on('ui.render', { component: 'Placed', props: { plugin: 'open-ux-cards' } }, async ($, e, next) => {
    const id = e.props.id
    const { value: card } = await $.state.get({ plugin: 'open-ux-cards', key: 'cards', id })
    if (!card) return next(e)
    const { value: open = 'rule-0' } = await $.state.get({ plugin: 'open-ux-cards', key: 'open', id })
    const { value: page = 0 } = await $.state.get({ plugin: 'open-ux-cards', key: 'page', id })
    const { value: shut = [] } = await $.state.get({ plugin: 'open-ux-cards', key: 'shut', id })
    const { Box, Button, Markdown, Text } = $.ui.resolve(e)

    const toggle = async (key: string) => {
      await update($, { plugin: 'open-ux-cards', key: 'page', id }, () => 0)
      await update($, { plugin: 'open-ux-cards', key: 'open', id }, (now = 'rule-0') => (now === key ? '' : key))
    }

    // The name of a card or a slate: press it to collapse or expand what is under it.
    const isOpen = (title: string) => !shut.includes(nameOf(title))
    const name = (title: string, dot = false) => (
      <Button
        key={`fold-${nameOf(title)}`}
        plain
        label={`${isOpen(title) ? 'Collapse' : 'Expand'}: ${title}`}
        onPress={() =>
          update($, { plugin: 'open-ux-cards', key: 'shut', id }, (now = []) =>
            now.includes(nameOf(title)) ? now.filter(n => n !== nameOf(title)) : [...now, nameOf(title)],
          )
        }
      >
        {dot && <Text color={PIP}>● </Text>}
        <Text {...(dot ? { size: 'heading' as const } : { color: INK })} weight="semibold">
          {`${isOpen(title) ? '▾' : '▸'} ${title}`}
        </Text>
      </Button>
    )

    // One line that opens. Its parts stand right in the slate, one beside the other.
    const fold =
      (key: string, title: string, body: () => string, examples: Rule['examples'] = []) =>
      (tone: Tone) => [
        <Button key={key} plain label={`${tone.mark} ${title}`.trim()} onPress={() => toggle(key)}>
          <Text color={tone.color}>{`${open === key ? '▾' : '▸'} ${tone.mark}`.trim()}</Text>
          {` ${title}`}
        </Button>,
        ...(open === key
          ? [
              <Markdown text={body()} />,
              ...examples.flatMap((x, i) =>
                i === page
                  ? []
                  : [
                      <Button
                        key={`page-${i}`}
                        label={`Example ${i + 1}: ${x.hint}`}
                        onPress={() => update($, { plugin: 'open-ux-cards', key: 'page', id }, () => i)}
                      />,
                    ],
              ),
            ]
          : []),
      ]
    const divider = () =>
      e.surface === 'terminal' ? (
        <Text dimColor>{'─'.repeat(40)}</Text>
      ) : (
        <Box height={0.1} backgroundColor="promptBorder" />
      )
    const rule = (key: string) => (r: Rule, i: number) =>
      fold(`${key}-${i}`, r.question, () => ruleText(r, page), r.examples)
    const slate = (title: string, tone: Tone, rows: ((tone: Tone) => JSX.Element[])[], about = '') =>
      rows.length > 0
        ? [
            <Box flexDirection="column" alignItems="stretch" gap="sm" borderStyle="round" borderColor={tone.edge}>
              <Box backgroundColor={tone.band} paddingX="md" paddingY="xs">
                {name(title)}
              </Box>
              {isOpen(title) && about && (
                <Text dimColor size="footnote">
                  {about}
                </Text>
              )}
              {isOpen(title) && rows.flatMap((row, i) => [...(i > 0 ? [divider()] : []), ...row(tone)])}
            </Box>,
          ]
        : []
    // One border around a card's name and its slates. The rows stand right in a slate, so nothing lies deeper.
    const frame = (title: string, parts: JSX.Element[]) => (
      <Box flexDirection="column" alignItems="stretch" gap="md" borderStyle="round" borderColor={LINE}>
        {name(title, true)}
        {isOpen(title) && parts}
      </Box>
    )
    const asked = card['open-ux/asked']
    const pack = card['open-ux/pack']
    const results = card['open-ux/results']
    return (
      <Box flexDirection="column" gap="md">
        {asked && slate('The ask', TONES.plain, [() => [<Text>{asked}</Text>]])}
        {pack &&
          frame(
            `The pack: ${say(pack.rules.length + pack.layout.length, 'rule')}, ${say(pack.look_for.length, 'layout question')}, ${say(pack.components.length, 'component')}`,
            [
              ...slate('Rules for this screen', TONES.plain, pack.rules.map(rule('rule'))),
              ...slate(
                'Layout',
                { ...TONES.said, mark: '' },
                [
                  ...pack.layout.map(rule('layout')),
                  ...pack.look_for.map((r, i) =>
                    fold(`look-${i}`, r.ask, () => `**Why it matters**\n\n${quote(r.why)}`),
                  ),
                ],
                'Rules first, then questions to ask when looking at the page.',
              ),
              ...slate(
                'Components to consider',
                { ...TONES.skip, mark: '' },
                pack.components.map((c, i) => fold(`component-${i}`, c.title, () => componentText(c))),
                'Our own guide, not from a source.',
              ),
            ],
          )}
        {results &&
          frame(
            `Harness verdict: ${done(results.rules)}${results.known.length ? `, with ${say(results.known.length, 'known problem')}` : ''}`,
            [
              ...slate(
                'Known problems',
                TONES.known,
                results.known.map(k => () => [<Text>{k}</Text>]),
              ),
              <Text dimColor size="footnote">
                {
                  '✓ the page shows it   ● your agent says so   – skipped. Whether the design is good is yours to judge.'
                }
              </Text>,
              ...AREAS.flatMap(([area, tone]) => {
                const rows = results.rules.filter(r => r.area === area)

                return slate(
                  `${area}: ${followed(rows)} of ${rows.length} followed`,
                  tone,
                  rows.map((r, i) => () => fold(`${area}-${i}`, r.question, () => checkedText(r))(TONES[r.status])),
                )
              }),
              ...slate(
                `Tried on the page: ${results.tried.length}, all work`,
                TONES.plain,
                results.tried.length
                  ? [
                      fold('tried', 'What people will do or ask', () =>
                        results.tried.map(t => `- ${text(t)}`).join('\n'),
                      ),
                    ]
                  : [],
              ),
            ],
          )}
      </Box>
    )
  })
}
