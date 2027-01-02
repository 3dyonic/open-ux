import { update } from 'claude-code'
import type { Register } from 'claude-code'

import type { Card, Checked, Cited, Component, Line, Rule } from '../types'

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
    const { Box, Button, Text } = $.ui.resolve(e)

    const toggle = async (key: string) => {
      await update($, { plugin: 'open-ux-cards', key: 'page', id }, () => 0)
      await update($, { plugin: 'open-ux-cards', key: 'open', id }, (now = 'rule-0') => (now === key ? '' : key))
    }

    const label = (text: string) => <Text dimColor size="footnote">{text}</Text>
    const quote = ({ source, words }: Cited) => (
      <Box flexDirection="column" paddingLeft="md">
        {words && <Text italic dimColor>“{words}”</Text>}
        <Text size="footnote">{source}</Text>
      </Box>
    )
    const part = (title: string, texts: string[]) =>
      texts.length > 0 && (
        <Box flexDirection="column">
          {label(title)}
          {texts.map(t => <Text>{t}</Text>)}
        </Box>
      )
    const lines = (title: string, rows: Line[] = []) =>
      rows.length > 0 && (
        <Box flexDirection="column" gap="xs">
          {label(title)}
          {rows.map(r => (
            <Box flexDirection="column">
              <Text>{r.text}</Text>
              {r.when && label(`When ${r.when}`)}
              {label([...new Set(r.sources.map(s => s.source))].join(', '))}
            </Box>
          ))}
        </Box>
      )

    const examples = (rule: Rule) => {
      const now = rule.examples[page] ?? rule.examples[0]
      if (!now) return null

      return (
        <Box flexDirection="column" gap="sm" borderStyle="round" borderColor={LINE} padding="md">
          {label(`Example ${rule.examples.indexOf(now) + 1} of ${rule.examples.length}: ${now.hint}`)}
          <Text weight="semibold">{now.do}</Text>
          {(['right', 'wrong'] as const).flatMap(side =>
            now[side].map(x => (
              <Box flexDirection="column">
                <Text>
                  <Text weight="semibold" color={side === 'right' ? 'success' : 'error'}>
                    {side === 'right' ? 'Right: ' : 'Wrong: '}
                  </Text>
                  {x.show}
                </Text>
                {x.why && label(x.why)}
                {x.words && x.source && label(`Example from ${x.source}`)}
              </Box>
            )),
          )}
          {quote(now)}
          {rule.examples.length > 1 && (
            <Box flexDirection="column" alignItems="flex-start" gap="xs">
              {rule.examples.map((x, i) =>
                x === now ? null : (
                  <Button
                    key={`page-${i}`}
                    label={x.hint}
                    onPress={() => update($, { plugin: 'open-ux-cards', key: 'page', id }, () => i)}
                  />
                ),
              )}
            </Box>
          )}
        </Box>
      )
    }

    const ruleBody = (rule: Rule) => (
      <Box flexDirection="column" gap="md">
        {rule.do && <Text size="heading" weight="semibold">{rule.do.text}</Text>}
        {rule.do?.sources.map(quote)}
        {lines('Any of these', rule.options)}
        {lines('It can differ', rule.unless)}
        {lines('Avoid', rule.avoid)}
        {rule.why && <Box flexDirection="column">{label('Why it works')}{quote(rule.why)}</Box>}
        {examples(rule)}
      </Box>
    )
    const componentBody = (c: Component) => (
      <Box flexDirection="column" gap="md">
        {part('Use it when', c.apply_when ? [c.apply_when] : [])}
        {part('Not when', c.not_when ? [c.not_when] : [])}
        {part('Often mixed up with', c.vs.map(v => `${plain(v.id)}: ${v.why}`))}
        {part('States', (c.variants.state ?? []).map(v => `${plain(v.id)}: ${v.overview}`))}
        {part('Accessibility', (c.accessibility ?? []).map(v => v.overview))}
        {part('Keyboard', (c.keyboard ?? []).map(v => v.overview))}
      </Box>
    )

    const fold = (key: string, title: string, body: () => JSX.Element) => (
      <Box flexDirection="column" gap="sm">
        <Button key={key} plain label={`${open === key ? '▾' : '▸'} ${title}`} onPress={() => toggle(key)} />
        {open === key && <Box flexDirection="column" paddingLeft="md" paddingBottom="md">{body()}</Box>}
      </Box>
    )
    const section = (title: string, rows: JSX.Element[], about = '') =>
      rows.length > 0 && (
        <Box flexDirection="column" gap="xs">
          <Text size="heading" weight="semibold">{title}</Text>
          {about && label(about)}
          {rows}
        </Box>
      )
    const frame = (title: string, body: JSX.Element | (JSX.Element | false)[]) => (
      <Box flexDirection="column" borderStyle="round" borderColor={LINE}>
        <Box backgroundColor={CLAY} paddingX="md" paddingY="xs" gap="sm">
          <Text color={PIP}>●</Text>
          <Text color={INK} weight="semibold">{title}</Text>
        </Box>
        <Box flexDirection="column" gap="lg" padding="md">{body}</Box>
      </Box>
    )

    const asked = card['open-ux/asked']
    const pack = card['open-ux/pack']
    const results = card['open-ux/results']
    const count = (status: string) => results?.rules.filter(r => r.status === status).length ?? 0
    const checked = (r: Checked) => (
      <Box flexDirection="column">
        <Text size="footnote" weight="semibold" color={r.status === 'found' ? 'success' : undefined}>
          {STATE[r.status] ?? r.status}
        </Text>
        <Text weight="semibold">{r.question}</Text>
        {r.rule && <Text>{r.rule}</Text>}
        {label(r.source)}
        <Text>{r.status === 'found' ? `The page says: “${r.text}”` : `Your agent says: ${r.text}`}</Text>
      </Box>
    )

    return (
      <Box flexDirection="column" gap="md">
        {asked && frame('The ask', <Text>{asked}</Text>)}
        {pack &&
          frame(
            `The pack: ${say(pack.rules.length + pack.layout.length, 'rule')}, ${say(pack.look_for.length, 'layout question')}, ${say(pack.components.length, 'component')}`,
            [
              section('Rules for this screen', pack.rules.map((r, i) => fold(`rule-${i}`, r.question, () => ruleBody(r)))),
              section(
                'Layout',
                [
                  ...pack.layout.map((r, i) => fold(`layout-${i}`, r.question, () => ruleBody(r))),
                  ...pack.look_for.map((r, i) =>
                    fold(`look-${i}`, r.ask, () => <Box flexDirection="column">{label('Why it matters')}{quote(r.why)}</Box>),
                  ),
                ],
                'Rules first, then questions to ask when looking at the page.',
              ),
              section(
                'Components to consider',
                pack.components.map((c, i) => fold(`component-${i}`, c.title, () => componentBody(c))),
                'Our own guide, not from a source.',
              ),
            ],
          )}
        {results &&
          frame(`Harness verdict: passed${results.known.length ? `, with ${say(results.known.length, 'known problem')}` : ''}`, [
            <Box flexDirection="column">
              <Text>
                {`Of ${results.rules.length} rules and questions: ${[
                  ['found', 'found on the page'],
                  ['unseen', 'can’t be seen'],
                  ['looks', 'looked at'],
                  ['skip', 'skipped'],
                ]
                  .filter(([s]) => count(s!))
                  .map(([s, words]) => `${count(s!)} ${words}`)
                  .join(', ')}`}
              </Text>
              {label('Found means these words are on the page. Whether they do what the rule asks is yours to judge.')}
            </Box>,
            ...results.rules.map(checked),
            part('Known problems', results.known) as JSX.Element | false,
            results.tried.length > 0 &&
              fold('tried', `${say(results.tried.length, 'thing')} tried on the page that work`, () => (
                <Box flexDirection="column">{results.tried.map(t => <Text>{t}</Text>)}</Box>
              )),
          ])}
      </Box>
    )
  })
}
