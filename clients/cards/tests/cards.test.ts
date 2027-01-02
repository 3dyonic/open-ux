import { expect, test } from 'claude-code/testing'

const pack = {
  'open-ux/asked': 'A plant shop page',
  'open-ux/pack': {
    rules: [
      {
        question: 'When is delivery shown?',
        do: { text: 'Before they buy', sources: [{ source: 'EU', words: 'must inform' }] },
        examples: [
          { hint: 'A fee', do: 'Show it', source: 'CMA', words: 'w', right: [{ show: 'good' }], wrong: [] },
          { hint: 'No fee yet', do: 'Say how', source: 'CMA', words: 'w', right: [], wrong: [{ show: 'bad' }] },
        ],
      },
      { question: 'Second rule?', options: [{ text: 'opt', sources: [{ source: 'S' }] }], examples: [] },
    ],
    layout: [],
    look_for: [{ ask: 'Grouped?', why: { source: 'Paper', words: 'similar' } }],
    components: [{ title: 'Button', apply_when: 'a', not_when: 'b', vs: [], variants: {} }],
  },
}
const verdict = {
  'open-ux/asked': 'A plant shop page',
  'open-ux/results': {
    rules: [
      { area: 'Content', question: 'Q?', rule: 'R', source: 'EU', status: 'page', text: '€5.90', answer: 'a' },
      { area: 'Color', question: 'C?', rule: 'R', source: 'W3C', status: 'skip', text: 'No text' },
    ],
    tried: ['What will I pay?'],
    known: [],
  },
}
const file = (meta: unknown) => `<script type="application/json" id="own">${JSON.stringify(meta).replaceAll('<', '\\u003c')}</script>`

test('start and note each place a card that opens', async ($, on) => {
  const placed: string[] = []
  on('fs.read', (_, e) => ({ value: file(e.path.includes('verdict') ? verdict : pack) }))
  on('ui.place', (_, e) => {
    placed.push(e.id)

    return { value: { isPlaced: true, requestId: e.id } }
  })
  on('tool.call', (_, e) => ({
    result: { '8_show': { card: `/tmp/open-ux-x/${e.tool.endsWith('note') ? 'harness-verdict' : 'the-pack'}.html` } },
  }))

  const ran = await $.tool.call({ tool: 'mcp__open-ux-trial__start', tool_use_id: 't1' } as never)
  await $.tool.call({ tool: 'mcp__open-ux-trial__note', tool_use_id: 't2' } as never)
  await $.tool.call({ tool: 'mcp__open-ux-trial__look', tool_use_id: 't3' } as never)
  expect(JSON.stringify(ran)).toContain('Do not send the card file')
  expect(placed.length).toBe(2)

  for (const surface of ['terminal', 'desktop', 'vscode', 'mobile'] as const) {
    const at = (id: string) =>
      $.ui.mount({ plugin: 'open-ux-cards', component: 'Placed', requestId: id, surface, props: { id, plugin: 'open-ux-cards' } } as never)
    const ui = await at(placed[0]!)
    const has = async (text: RegExp) =>
      Boolean((await ui.find({ type: 'Text', text })) ?? (await ui.find({ type: 'Markdown', text })))
    expect(await has(/A plant shop page/)).toBe(true)
    expect(await has(/The pack: 2 rules, 1 layout question, 1 component/)).toBe(true)
    expect(await has(/Before they buy/)).toBe(true)
    await ui.press({ key: 'page-1' })
    expect(await has(/Say how/)).toBe(true)
    await ui.press({ key: 'rule-1' })
    expect(await has(/Before they buy/)).toBe(false)
    expect(await has(/opt/)).toBe(true)
    await ui.press({ key: 'rule-0' })
    expect(await has(/Show it/)).toBe(true)
    await ui.unmount()

    const end = await at(placed[1]!)
    expect(Boolean(await end.find({ type: 'Text', text: /Harness verdict: 2 given, 2 read, 1 followed, 1 skipped with a reason/ }))).toBe(true)
    expect(Boolean(await end.find({ type: 'Markdown', text: /€5.90/ }))).toBe(false)
    await end.press({ key: 'Content-0' })
    expect(Boolean(await end.find({ type: 'Markdown', text: /€5.90/ }))).toBe(true)
    await end.press({ key: 'Content-0' })
    const shows = async (key: string) => Boolean(await end.find({ key }))
    await end.press({ key: 'fold-Content' })
    expect([await shows('Content-0'), await shows('Color-0')]).toEqual([false, true])
    await end.press({ key: 'fold-Harness verdict' })
    expect([await shows('fold-Color'), await shows('fold-The ask')]).toEqual([false, true])
    await end.press({ key: 'fold-Harness verdict' })
    await end.press({ key: 'fold-Content' })
    expect(await shows('Content-0')).toBe(true)
    await end.unmount()
  }
})
