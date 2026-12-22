let oldProfile = '',
  lastReport = '',
  lastRound = ''
function editProfile(key = '') {
  oldProfile = key
  for (const button of $('profiles').children)
    button.setAttribute('aria-pressed', button.dataset.key === key)
  const p = state.profiles[key]
  $('profileHeading').textContent = p ? 'Edit profile' : 'New profile'
  $('removeProfile').hidden = !p
  $('profileName').value = key
  $('root').value = p?.root || ''
  $('gguf').value = p?.model || ''
  $('module').value = p?.module || ''
}
function modelLabel(name) {
  const [title, ...parts] = name.split(/ · | — /)
  const wrap = node('span', null, 'modelLabel')
  wrap.append(node('b', title))
  if (parts.length) wrap.append(node('small', parts.join(' · ')))
  return wrap
}
function modelBadge(key) {
  const el = node('span', key[0]?.toUpperCase(), 'modelBadge')
  el.setAttribute('aria-hidden', 'true')
  el.style.setProperty(
    '--tone',
    ['#bba3ff', '#61dfc7', '#84bfff', '#ffb181'][
      state.engines.indexOf(key) % 4
    ] || 'var(--accent)',
  )
  return el
}
function countPlayers() {
  const n = $('players').querySelectorAll('input:checked').length
  display(
    $('selection'),
    n < 2
      ? 'Select at least two'
      : n + ' of ' + state.engines.length + ' selected',
  )
  if (!state.busy) $('fight').disabled = n < 2
}
function setupLab() {
  $('players').onchange = countPlayers
  readSensors()

  for (const name of state.engines) {
    const label = node('label')
    const check = node('input')
    check.type = 'checkbox'
    check.value = name
    check.checked = !state.missing[name]?.length
    label.append(modelBadge(name), modelLabel(name), check)
    if (state.missing[name]?.length) {
      label.classList.add('missing')
      label.querySelector('.modelLabel').append(node('small', 'Missing files'))
    }
    $('players').append(label)
    const btn = action('', () => editProfile(name))
    btn.dataset.key = name
    btn.classList.toggle('missing', !!state.missing[name]?.length)
    btn.append(modelBadge(name), modelLabel(name))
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
    if (confirm('Remove this profile? Saved reports will remain.'))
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
  $('runCategory').replaceChildren(
    ...Object.entries(state.sizes).map(
      ([k, n]) => new Option(k + ' · ' + n + ' questions', k),
    ),
  )
}
function dashboard() {
  const signature = JSON.stringify([state.engines, state.library.ratings])
  if (signature === lastReport) return
  lastReport = signature
  const ratings = state.library.ratings || {}
  $('ratings').replaceChildren()
  for (const key of [...state.engines].sort(
    (a, b) => (ratings[b] ?? 1200) - (ratings[a] ?? 1200),
  )) {
    const row = node('div', null, 'line')
    row.append(
      node(
        'span',
        String($('ratings').childElementCount + 1).padStart(2, '0'),
        'place',
      ),
      modelBadge(key),
      modelLabel(key),
      node('b', (ratings[key] ?? 1200) + ' Elo'),
    )
    $('ratings').append(row)
  }
}
function arena() {
  const a = state.arena
  const active = state.busy && state.suite === 'Arena'
  $('fight').disabled = state.busy && (!active || state.stop)
  display(
    $('fight'),
    active ? (state.stop ? 'Stopping…' : 'Stop round') : 'Start round',
  )
  countPlayers()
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
        : a
          ? a.answers.length !== state.queue.length
            ? 'Round interrupted'
            : a.winner === null
              ? 'Choose your favorite response'
              : a.winner === -1
                ? 'Models revealed'
                : 'Vote recorded'
          : '',
  )
  const signature = JSON.stringify([a, state.busy])
  if (signature === lastRound) return
  lastRound = signature
  const root = $('replies')
  root.replaceChildren()
  if (!a) return
  const prompt = node('details', null, 'roundPrompt')
  prompt.append(node('summary', 'Round prompt'), node('pre', a.question))
  const cards = node('div', null, 'answerGrid')
  root.append(prompt, cards)
  const ready =
    !state.busy && a.answers.length === state.queue.length && a.winner === null
  a.answers.forEach((reply, i) => {
    const card = node('section')
    card.classList.toggle('winner', a.winner === i)
    card.append(
      node(
        'h2',
        (a.winner === i ? '★ ' : '') + (reply.name || 'Response ' + (i + 1)),
      ),
      formattedAnswer(reply.answer || 'Empty response'),
    )
    if (reply.limited) card.append(node('small', 'Incomplete response'))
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
    cards.append(card)
  })
  if (ready)
    root.append(
      action('Skip vote & reveal', () => refresh('/vote', { index: -1 })),
    )
}
function formattedAnswer(answer) {
  const body = node('div', null, 'responseText')
  answer.split('```').forEach((text, i) => {
    if (!text.trim()) return
    if (i % 2) {
      const code = node(
        'pre',
        text.replace(/^[a-zA-Z0-9_+#.-]*\n/, '').trimEnd(),
      )
      body.append(code)
    } else body.append(node('div', text.trim()))
  })
  return body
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
]
function placeMonitor() {
  const side = !$('arena').hidden
  const destination = side ? 'monitorBody' : 'homeLive'
  const open = side && localStorage.monitorOpen === 'true'
  $('dock').hidden = !side
  $('monitorBody').hidden = !open
  $('monitorToggle').setAttribute('aria-expanded', open)
  document.body.classList.toggle('monitorOpen', open)
  if ($('telemetry').parentNode !== $(destination))
    $(destination).append($('telemetry'))
  $('monitorToggle').onclick = () => {
    localStorage.monitorOpen = String(!open)
    placeMonitor()
  }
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
      (!$('home').hidden || !$('monitorBody').hidden)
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
      $('charts').append(el)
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
  fullPanel()
  for (const el of $('settings').querySelectorAll('button'))
    el.disabled = state.busy
  dashboard()
  arena()
  placeMonitor()
  charts()
}

let reportId = ''
function showRanking(scores) {
  const root = $('leaders')
  root.replaceChildren()
  if (!scores.length) {
    root.append(node('p', 'Complete a full benchmark to see model scores.'))
    return
  }
  const percent = (s) => (100 * s.hits) / s.total
  const board = node('section')
  for (const [key, score] of scores) {
    const row = node('div', null, 'modelScore')
    const name = modelLabel(key)
    name.title = key
    const bar = node('span', null, 'track')
    bar.style.setProperty('--level', percent(score) + '%')
    row.append(name, bar, node('b', percent(score).toFixed(1) + '%'))
    board.append(row)
  }
  root.append(board)
}

function showPerformance(scores) {
  const root = $('performance')
  root.replaceChildren()
  for (const [title, read, unit] of [
    ['Decode throughput', (s) => s.tps, 'tok/s'],
    ['First token', (s) => s.ttft, 'ms'],
    ['Host RAM · final sample', (s) => s.metrics?.ram, 'GiB'],
    ['Host CPU · final sample', (s) => s.metrics?.cpu, '%'],
  ]) {
    const panel = node('div', null, 'measure')
    panel.append(node('h3', title))
    const ceiling = Math.max(1, ...scores.map(([, s]) => read(s) || 0))
    for (const [i, [model, s]] of scores.entries()) {
      const value = read(s)
      const row = node('div', null, 'metricBar')
      row.style.setProperty(
        '--tone',
        'hsl(' + ((i * 137 + 165) % 360) + ' 65% 68%)',
      )
      row.style.setProperty('--fill', (100 * (value || 0)) / ceiling + '%')
      row.append(
        node('span', model),
        node('b', value == null ? '—' : value + ' ' + unit),
      )
      panel.append(row)
    }
    root.append(panel)
  }
  display(
    $('rankNote'),
    'Higher throughput and shorter first-token times are better. Host readings include other applications. A dash indicates missing data.',
  )
}
function updateReportControls() {
  const report = state.full.reports.find((r) => r.id === $('fullHistory').value)
  const score = report?.scores[$('reportModel').value]
  const blocked = state.busy || !!state.full.pending
  $('retryLimited').disabled = blocked || !score?.history || !score.truncated
  $('categoryRun').disabled = blocked
  $('rerunModel').disabled = blocked || !$('reportModel').value
  display($('rerunModel'), score ? 'Rerun model' : 'Add model')
  $('retryLimited').hidden =
    !score?.history || score.incomplete || !score.truncated
  $('budget').disabled = blocked
}
function showFullReport() {
  const report = state.full.reports.find((r) => r.id === $('fullHistory').value)
  const root = $('fullScores')
  root.replaceChildren()
  const scores = Object.entries(report?.scores || {}).sort(
    (a, b) => b[1].hits / b[1].total - a[1].hits / a[1].total,
  )
  showRanking(scores)
  $('analysisPanel').hidden = $('rerunControls').hidden = !scores.length

  $('categoryControls').hidden = !scores.length
  if (!scores.length) return
  const baseline = $('baseline')
  const old = baseline.value
  baseline.replaceChildren(
    new Option('Compare with…', ''),
    ...state.full.reports
      .filter((r) => r.id !== report.id)
      .map((r) => new Option(new Date(r.date).toLocaleString('en-GB'), r.id)),
  )
  if ([...baseline.options].some((o) => o.value === old)) baseline.value = old
  baseline.hidden = baseline.options.length < 2
  baseline.onchange = showFullReport
  const ref = state.full.reports.find((r) => r.id === baseline.value)
  const info = []
  if (report.category)
    info.push('Updated ' + report.category + ' for all models.')
  else if (report.source) {
    const prior = state.full.reports.find((r) => r.id === report.source)
      ?.scores[report.rerun]
    const now = report.scores[report.rerun]
    info.push(
      report.rerun +
        ' · ' +
        (prior
          ? prior.hits +
            ' → ' +
            now.hits +
            ' points · ' +
            (prior.truncated ?? '—') +
            ' → ' +
            now.truncated +
            ' truncated'
          : 'Model added'),
    )
  }
  if (ref)
    info.push(
      'Changes in points versus the selected report.' +
        (report.signature !== ref.signature
          ? ' Different profiles or question banks.'
          : ''),
    )
  $('provenance').hidden = !info.length
  display($('provenance'), info.join(' '))
  const select = $('reportModel')
  select.replaceChildren(
    ...[...new Set([...scores.map(([k]) => k), ...state.engines])].map(
      (k) => new Option(k, k),
    ),
  )
  if (report.rerun) select.value = report.rerun
  if (state.full.pending?.source === report.id)
    select.value = state.full.pending.queue[0]
  select.onchange = () => {
    updateReportControls()
  }
  $('categoryRun').onclick = () => {
    const category = $('runCategory').value
    if (
      confirm(
        'Run ' +
          category +
          ' on all ' +
          scores.length +
          ' models in this report? Other categories will be retained.',
      )
    )
      refresh('/full', {
        report: report.id,
        category,
        budget: Number($('budget').value),
      })
  }
  const rerun = (limitedOnly) => {
    const model = select.value
    const priorBudget = report.scores[model]?.budget
    const budget = Number($('budget').value)
    const advice =
      limitedOnly && budget <= priorBudget
        ? ' The previous budget was ' +
          priorBudget +
          ' tokens. The same limit may reproduce the truncation.'
        : ''
    if (
      confirm(
        (limitedOnly
          ? 'Retry truncated answers for '
          : 'Rerun all questions for ') +
          model +
          '? A new report will be saved.' +
          advice,
      )
    )
      refresh('/full', {
        report: report.id,
        model,
        limitedOnly,
        budget,
      })
  }
  $('rerunModel').onclick = () => rerun(false)
  $('retryLimited').onclick = () => rerun(true)
  updateReportControls()
  const table = node('table')
  const header = table.createTHead().insertRow()
  const names = Object.keys(scores[0][1].breakdown)
  showPerformance(scores)
  for (const name of [
    'Model',
    ...names,
    'Retries',
    'Truncated',
    'Total',
    'Score',
  ])
    header.append(node('th', name))
  const body = table.createTBody()
  for (const [name, score] of scores) {
    const row = body.insertRow()
    const previous = ref?.scores[name]
    const delta = (n, old) =>
      old == null ? '' : ' (' + (n > old ? '+' : '') + (n - old) + ')'
    row.append(node('th', name))
    for (const suite of names) {
      const part = score.breakdown[suite]
      const cell = row.insertCell()
      cell.textContent =
        part.hits +
        ' / ' +
        part.total +
        delta(part.hits, previous?.breakdown[suite]?.hits)
      if (part.unclear) cell.title = part.unclear + ' unclear'
    }
    row.insertCell().textContent = score.retried ?? '—'
    row.insertCell().textContent =
      score.truncated == null
        ? '—'
        : score.truncated + delta(score.truncated, previous?.truncated)
    row.insertCell().textContent =
      score.hits + ' / ' + score.total + delta(score.hits, previous?.hits)
    row.insertCell().textContent =
      ((100 * score.hits) / score.total).toFixed(1) + '%'
  }
  for (const row of body.rows)
    for (const cell of row.cells)
      cell.dataset.label = header.cells[cell.cellIndex].textContent
  root.append(table)
}
function fullPanel() {
  const { pending, reports } = state.full
  const active = state.busy && state.suite === 'Full'
  const button = $('fullRun')
  const available = state.engines.filter((k) => !state.missing[k]?.length)
  const count = pending
    ? pending.total / pending.queue.length
    : Object.values(state.sizes).reduce((a, b) => a + b, 0)
  const models = pending?.queue || available
  const total = pending?.total || models.length * count
  display(
    $('fullScope'),
    models.length +
      (models.length === 1 ? ' model · ' : ' models in sequence · ') +
      count +
      ' questions each · ' +
      total.toLocaleString('en-US') +
      ' answers' +
      (!pending && models.length < state.engines.length
        ? ' · Missing files for ' +
          state.engines.filter((k) => !available.includes(k)).join(', ')
        : ''),
  )
  display(
    button,
    active
      ? state.stop
        ? 'Pausing…'
        : 'Pause benchmark'
      : pending
        ? 'Resume benchmark'
        : 'Run full benchmark',
  )
  button.disabled = active ? state.stop : state.busy || !models.length
  button.onclick = () => {
    button.disabled = true
    refresh(active ? '/stop' : '/full', { budget: Number($('budget').value) })
  }
  updateReportControls()
  if (pending) $('budget').value = pending.budget || 1024
  $('fullProgress').hidden = !pending
  $('restartFull').hidden = state.busy
  $('restartFull').onclick = () => {
    if (
      confirm(
        'Discard the unfinished benchmark and start again? Completed reports will remain.',
      )
    )
      refresh('/full', { restart: true, budget: Number($('budget').value) })
  }
  if (pending) {
    $('fullBar').max = pending.total
    $('fullBar').value = pending.done
    display(
      $('fullStatus'),
      pending.done +
        ' / ' +
        pending.total +
        ' · ' +
        ((100 * pending.done) / pending.total).toFixed(1) +
        '% · ' +
        (pending.partial.retried || 0) +
        ' retries · ' +
        (pending.partial.truncated || 0) +
        ' truncated · ' +
        (active
          ? state.engine +
            ' · ' +
            (state.stop
              ? 'Pausing…'
              : state.probing
                ? state.metrics?.load != null
                  ? 'Warming up'
                  : 'Loading model'
                : state.task +
                  ' · Question ' +
                  (state.done + 1) +
                  ' · ' +
                  (state.metrics?.answerTokens || 0) +
                  ' tokens')
          : 'Paused · Progress saved'),
    )
  }
  display($('fullError'), state.suite === 'Full' ? state.error || '' : '')
  const latestId = reports[0]?.id
  if (latestId !== reportId) {
    reportId = latestId
    const history = $('fullHistory')
    history.hidden = !reports.length
    history.replaceChildren(
      ...reports.map(
        (r, i) =>
          new Option(
            (i === 0 ? 'Latest · ' : '') +
              new Date(r.date).toLocaleString('en-GB'),
            r.id,
          ),
      ),
    )
    history.value = latestId || ''
    setupArchives(reports)
    history.onchange = showFullReport
    showFullReport()
  }
}
