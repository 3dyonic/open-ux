import { update } from 'claude-code'
import type { Register } from 'claude-code'

import type { Card, Checked, Cited, Component, Line, Rule, Shown } from '../types'

const INK = '#1F1B16'
const CLAY = '#ecdcca'
const PIP = '#FF4B00'
const LINE = '#cbbba8'

const FILE = /[^"\\\s]*open-ux-[^"\\\s]*\/(?:the-pack|harness-verdict)\.html/
const OWN = /<script type="application\/json" id="own">([\s\S]*?)<\/script>/

const STATE: Record<string, string> = {
  found: 'Found on the page',
  unseen: 'Can’t be seen on the page',
  looks: 'Your agent looked',
  skip: 'Skipped',
}
const say = (n: number, one: string) => `${n} ${one}${n === 1 ? '' : 's'}`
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
    list('Often mixed up with', c.vs.map(v => text(`${plain(v.id)}: ${v.why}`))),
    list('States', (c.variants.state ?? []).map(v => text(`${plain(v.id)}: ${v.overview}`))),
    list('Accessibility', (c.accessibility ?? []).map(v => text(v.overview))),
    list('Keyboard', (c.keyboard ?? []).map(v => text(v.overview))),
  )
const checkedText = (r: Checked) =>
  join(
    `**${r.status === 'found' ? '✓ ' : ''}${text(STATE[r.status] ?? r.status)}: ${text(r.question)}**`,
    r.rule && text(r.rule),
    `*${text(r.source)}*`,
    r.status === 'found' ? `The page says: “${text(r.text)}”` : `Your agent says: ${text(r.text)}`,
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
    const { Box, Button, Markdown, Text } = $.ui.resolve(e)

    const toggle = async (key: string) => {
      await update($, { plugin: 'open-ux-cards', key: 'page', id }, () => 0)
      await update($, { plugin: 'open-ux-cards', key: 'open', id }, (now = 'rule-0') => (now === key ? '' : key))
    }

    // Every part stands right in the card, one beside the other.
    const fold = (key: string, title: string, body: () => string, examples: Rule['examples'] = []) => [
      <Button key={key} plain label={`${open === key ? '▾' : '▸'} ${title}`} onPress={() => toggle(key)} />,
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
    const rule = (key: string) => (r: Rule, i: number) =>
      fold(`${key}-${i}`, r.question, () => ruleText(r, page), r.examples)
    const section = (title: string, rows: JSX.Element[], about = '') =>
      rows.length > 0 ? [<Markdown text={join(`### ${title}`, about)} />, ...rows] : []
    const frame = (title: string, body: JSX.Element[]) => (
      <Box flexDirection="column" borderStyle="round" borderColor={LINE}>
        <Box backgroundColor={CLAY} paddingX="md" paddingY="xs" gap="sm">
          <Text color={PIP}>●</Text>
          <Text color={INK} weight="semibold">{title}</Text>
        </Box>
        <Box flexDirection="column" alignItems="stretch" gap="sm" padding="md">{body}</Box>
      </Box>
    )

    const asked = card['open-ux/asked']
    const pack = card['open-ux/pack']
    const results = card['open-ux/results']
    const count = (status: string) => results?.rules.filter(r => r.status === status).length ?? 0
    const counts = (
      [
        ['found', 'found on the page'],
        ['unseen', 'can’t be seen'],
        ['looks', 'looked at'],
        ['skip', 'skipped'],
      ] as const
    )
      .filter(([status]) => count(status))
      .map(([status, words]) => `${count(status)} ${words}`)
      .join(', ')

    return (
      <Box flexDirection="column" gap="md">
        {asked && frame('The ask', [<Text>{asked}</Text>])}
        {pack &&
          frame(
            `The pack: ${say(pack.rules.length + pack.layout.length, 'rule')}, ${say(pack.look_for.length, 'layout question')}, ${say(pack.components.length, 'component')}`,
            [
              ...section('Rules for this screen', pack.rules.flatMap(rule('rule'))),
              ...section(
                'Layout',
                [
                  ...pack.layout.flatMap(rule('layout')),
                  ...pack.look_for.flatMap((r, i) =>
                    fold(`look-${i}`, r.ask, () => `**Why it matters**\n\n${quote(r.why)}`),
                  ),
                ],
                'Rules first, then questions to ask when looking at the page.',
              ),
              ...section(
                'Components to consider',
                pack.components.flatMap((c, i) => fold(`component-${i}`, c.title, () => componentText(c))),
                'Our own guide, not from a source.',
              ),
            ],
          )}
        {results &&
          frame(`Harness verdict: passed${results.known.length ? `, with ${say(results.known.length, 'known problem')}` : ''}`, [
            <Markdown
              text={join(
                `Of ${results.rules.length} rules and questions: ${counts}.`,
                'Found means these words are on the page. Whether they do what the rule asks is yours to judge.',
              )}
            />,
            ...results.rules.map(r => <Markdown text={checkedText(r)} />),
            ...(results.known.length ? [<Markdown text={list('Known problems', results.known.map(text)) || ''} />] : []),
            ...(results.tried.length
              ? fold('tried', `${say(results.tried.length, 'thing')} tried on the page that work`, () =>
                  results.tried.map(t => `- ${text(t)}`).join('\n'),
                )
              : []),
          ])}
      </Box>
    )
  })
}
