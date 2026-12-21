let oldProfile = '',
  lastReport = '',
  lastRound = ''
function editProfile(key = '') {
  oldProfile = key
  const p = state.profiles[key]
  $('profileHeading').textContent = p ? 'Edit profile' : 'New profile'
  $('removeProfile').hidden = !p
  $('profileName').value = key
  $('root').value = p?.root || ''
  $('gguf').value = p?.model || ''
  $('module').value = p?.module || ''
}
function setupLab() {
  readSensors()
  display($('cSize'), state.sizes.C)
  for (const name of state.engines) {
    const label = node('label')
    const check = node('input')
    check.type = 'checkbox'
    check.value = name
    check.checked = !state.missing[name]?.length
    label.append(check, document.createTextNode(name))
    $('players').append(label)
    const btn = action(name, () => editProfile(name))
    btn.append(
      node(
        'small',
        state.missing[name]?.length ? 'Missing files' : 'Files found',
      ),
    )
    $('profiles').append(btn)
  }
  editProfile(state.engines[0])
  $('addProfile').onclick = () => editProfile()
  $('profile').onsubmit = (e) => {
    e.preventDefault()
    refresh('/settings', {
      old: oldProfile,
      name: $('profileName').value,
      root: $('root').value,
      model: $('gguf').value,
      module: $('module').value,
    })
  }
  $('removeProfile').onclick = () => {
    if (confirm('Remove this profile? Saved comparisons will remain.'))
      refresh('/settings', { old: oldProfile, remove: true })
  }
  $('battle').onsubmit = (e) => {
    e.preventDefault()
    if (state.busy) return refresh('/stop', {})
    const models = [...$('players').querySelectorAll('input:checked')].map(
      (c) => c.value,
    )
    if (models.length < 2)
      return display($('roundStatus'), 'Select at least two models.')
    refresh('/arena', {
      models,
      question: $('challenge').value,
      blind: $('blind').checked,
    })
  }
  $('challenge').value = state.arena?.question || ''
  $('standard').onclick = () => {
    suite = 'Quiz'
    groups = Object.keys(state.groups)
    count = 100
    $('engine').value = 'all'
    configure()
    render()
    navigate('test')
    $('start').click()
  }
}
function dashboard() {
  const signature = JSON.stringify([
    state.engines,
    state.library.runs,
    state.library.ratings,
  ])
  if (signature === lastReport) return
  lastReport = signature
  const rows = []
  for (const key of state.engines) {
    const run = state.library.runs.find((r) => {
      const s = r.scores[key]
      return (
        s?.suite === 'Quiz' &&
        s.total === 100 &&
        JSON.stringify(s.groups) === JSON.stringify(Object.keys(state.groups))
      )
    })
    if (run) rows.push({ key, run, score: run.scores[key] })
  }
  const root = $('leaders')
  root.replaceChildren()
  const card = node('section', null, 'average')
  const avg = rows.reduce((n, r) => n + r.score.hits, 0) / rows.length
  card.append(
    node('small', 'MEAN ACCURACY'),
    node('strong', rows.length ? Number(avg.toFixed(1)) + '%' : '—'),
    node('span', rows.length + ' / ' + state.engines.length + ' models tested'),
  )
  const board = node('section')
  for (const { key, score, run } of rows.sort(
    (a, b) => b.score.hits - a.score.hits,
  )) {
    const b = action('', () => {
      folder = ''
      updateList(run.id)
      navigate('results')
    })
    const name = node('span', key.split(' ·')[0])
    name.title = key
    const bar = node('span', null, 'track')
    bar.style.setProperty('--level', score.hits + '%')
    b.append(name, bar, node('b', score.hits + ' / 100'))
    board.append(b)
  }
  if (!rows.length)
    board.append(node('p', 'Run the standard quiz to establish your baseline.'))
  root.append(card, board)
  const ratings = state.library.ratings || {}
  $('ratings').replaceChildren()
  for (const key of [...state.engines].sort(
    (a, b) => (ratings[b] ?? 1200) - (ratings[a] ?? 1200),
  )) {
    const row = node('div', null, 'line')
    row.append(node('span', key), node('b', (ratings[key] ?? 1200) + ' Elo'))
    $('ratings').append(row)
  }
}
function arena() {
  const a = state.arena
  const active = state.busy && state.suite === 'Arena'
  $('fight').disabled = state.busy && (!active || state.stop)
  $('fight').textContent = active ? 'Stop round' : 'Start round'
  for (const el of $('battle').querySelectorAll('input,textarea'))
    el.disabled = active
  display(
    $('roundStatus'),
    active
      ? 'Generating response ' +
          state.position +
          ' of ' +
          state.queue.length +
          ' …'
      : state.suite === 'Arena' && state.error
        ? state.error
        : a?.question || '',
  )
  const signature = JSON.stringify([a, state.busy])
  if (signature === lastRound) return
  lastRound = signature
  const root = $('replies')
  root.replaceChildren()
  if (!a) return
  const ready =
    !state.busy && a.answers.length === state.queue.length && a.winner === null
  a.answers.forEach((reply, i) => {
    const card = node('section')
    card.append(
      node(
        'h2',
        (a.winner === i ? '★ ' : '') + (reply.name || 'Response ' + (i + 1)),
      ),
      node('pre', reply.answer || 'Empty response'),
    )
    if (reply.limited) card.append(node('small', 'Token limit reached'))
    if (reply.metrics)
      card.append(
        node(
          'p',
          (reply.metrics.rate ?? '—') +
            ' tok/s · ' +
            reply.metrics.first +
            ' ms TTFT',
        ),
      )
    if (ready)
      card.append(
        action('Vote for this answer', () => refresh('/vote', { index: i })),
      )
    root.append(card)
  })
  if (ready)
    root.append(
      action('Skip vote & reveal', () => refresh('/vote', { index: -1 })),
    )
}
const signals = [
  ['accuracy', 'Accuracy', '%', 100],
  ['cpu', 'CPU load', '%', 100],
  ['ram', 'RAM', 'GiB'],
  ['temp', 'CPU temperature', '°C'],
  ['rate', 'Decode', 'tok/s'],
  ['first', 'TTFT', 'ms'],
  ['prefill', 'Prefill ≈', 'tok/s'],
  ['tokens', 'Generated', 'tok'],
  ['p50', 'Latency P50', 'ms'],
  ['p95', 'Latency P95', 'ms'],
  ['load', 'Model load', 's'],
  ['ramPct', 'RAM load', '%', 100],
  ['watts', 'CPU package', 'W'],
  ['efficiency', 'CPU efficiency', 'tok/J'],
  ['gpu', 'GPU load', '%', 100],
  ['vram', 'VRAM', 'MiB'],
  ['gpuTemp', 'GPU temperature', '°C'],
  ['gpuPower', 'GPU power', 'W'],
  ['awake', 'Intel GPU awake', '%', 100],
  ['gpuClock', 'GPU clock', 'MHz'],
]
function placeMonitor() {
  const destination = !$('home').hidden
    ? 'homeLive'
    : !$('arena').hidden
      ? 'arenaLive'
      : 'testLive'
  if ($('telemetry').parentNode !== $(destination))
    $(destination).append($('telemetry'))
}
let idlePoints = []
async function readSensors() {
  try {
    if (
      typeof state !== 'undefined' &&
      state &&
      !state.busy &&
      !state.series &&
      !document.hidden &&
      !$('home').hidden
    ) {
      idlePoints = await (await fetch('/sensors')).json()
      if (!state.busy && !state.series) charts()
    }
  } catch {
  } finally {
    setTimeout(readSensors, 1050)
  }
}
function charts() {
  const points = state.series || idlePoints
  display(
    $('liveLabel'),
    state.busy
      ? '● LIVE  /  1 Hz'
      : state.series
        ? 'LAST SESSION'
        : 'SYSTEM LIVE',
  )
  display(
    $('liveTitle'),
    state.series && points.length
      ? state.engine +
          ' · ' +
          state.suite +
          ' · ' +
          Math.round(points.at(-1).seconds) +
          ' s'
      : 'System readings are live. Start a test to track inference.',
  )
  signals.forEach(([key, label, unit, max], i) => {
    let el = $('signal-' + key)
    if (!el) {
      el = node('div', null, 'signal')
      el.id = 'signal-' + key
      el.style.setProperty(
        '--ink',
        ['#73ebd2', '#ad99ff', '#70caff', '#ffbb86'][i % 4],
      )
      el.innerHTML =
        '<span></span><div><b></b> <small></small></div><svg viewBox="0 0 240 60" preserveAspectRatio="none"><defs><linearGradient id="g' +
        key +
        '" x2="0" y2="1"><stop stop-color="currentColor" stop-opacity=".32"/><stop offset="1" stop-color="currentColor" stop-opacity=".01"/></linearGradient></defs><path fill="url(#g' +
        key +
        ')"/><path fill="none" stroke="currentColor" stroke-width="2" vector-effect="non-scaling-stroke"/><circle r="3" fill="currentColor"/></svg>'
      const tip = node('output')
      tip.hidden = true
      el.append(tip)
      el.onpointerleave = () => (tip.hidden = true)
      $(i < 8 ? 'charts' : 'extra').append(el)
    }
    if (key === 'accuracy' && state.suite === 'Refusals') label = 'Refusal cues'
    display(el.firstChild, label)
    display(el.querySelector('b'), (state.metrics || points.at(-1))?.[key])
    display(el.querySelector('small'), unit)
    const data = points.filter((p) => Number.isFinite(p[key]))
    const ceiling = max || Math.max(1, ...data.map((p) => p[key])) * 1.1
    const end = points.at(-1)?.seconds || 0
    const span = Math.max(15, end - (points[0]?.seconds || 0))
    const coords = data.map((p) => [
      +(236 - (232 * (end - p.seconds)) / span).toFixed(2),
      +(56 - (51 * p[key]) / ceiling).toFixed(2),
    ])
    el.onpointermove = (event) => {
      if (!data.length) return
      const rect = el.querySelector('svg').getBoundingClientRect()
      const x = ((event.clientX - rect.left) * 240) / rect.width
      const closest = coords.reduce(
        (best, c, j) =>
          Math.abs(c[0] - x) < Math.abs(coords[best][0] - x) ? j : best,
        0,
      )
      const point = data[closest]
      const tip = el.querySelector('output')
      tip.hidden = false
      tip.textContent =
        point[key] +
        ' ' +
        unit +
        ' · ' +
        Math.round(end - point.seconds) +
        's ago'
    }
    const line = coords.length ? 'M' + coords.join(' L') : ''
    const paths = el.querySelectorAll('path')
    paths[1].setAttribute('d', line)
    paths[0].setAttribute(
      'd',
      line ? line + ' V60 H' + coords[0][0] + ' Z' : '',
    )
    const dot = el.querySelector('circle')
    dot.setAttribute('cx', coords.at(-1)?.[0] ?? -10)
    dot.setAttribute('cy', coords.at(-1)?.[1] ?? 0)
    el.title = data.length
      ? 'Peak ' +
        Math.max(...data.map((p) => p[key])) +
        ' ' +
        unit +
        ' · Last ' +
        Math.round(span) +
        ' s'
      : 'Awaiting sensor data'
  })
}
function lab() {
  $('standard').disabled = state.busy
  $('standard').title = 'Run all configured profiles with available files'
  for (const el of $('settings').querySelectorAll('button'))
    el.disabled = state.busy
  dashboard()
  arena()
  placeMonitor()
  charts()
}
