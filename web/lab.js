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
  for (const b of document.querySelectorAll('[data-dismiss]'))
    b.onclick = () => b.closest('dialog').close()
  for (const tab of document.querySelectorAll('[data-scope]'))
    tab.onclick = () => chooseScope(tab.dataset.scope)
  $('players').onchange = countPlayers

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
  $('runCategory').replaceChildren(
    ...Object.entries(state.sizes).map(
      ([k, n]) => new Option(k + ' · ' + n + ' questions', k),
    ),
  )
  fitSelection($('runCategory'))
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
      ? (state.probing ? 'Loading model ' : 'Generating response ') +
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
  if ($('roundHistory').open) loadRounds()
  const root = $('replies')
  root.replaceChildren()
  if (!a) return
  const prompt = node('div', null, 'roundPrompt')
  prompt.append(node('strong', 'Round prompt'), node('pre', a.question))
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
  const renderer = new marked.Renderer()
  renderer.html = ({ text }) => node('span', text).innerHTML
  renderer.image = ({ href, text }) => {
    const link = node('a', 'View image · ' + (text || href))
    link.setAttribute('href', href)
    link.setAttribute('data-image', 'true')
    return link.outerHTML
  }
  const fragment = DOMPurify.sanitize(marked.parse(answer, { gfm: true, renderer }), {
    RETURN_DOM_FRAGMENT: true,
    ALLOWED_TAGS: [
      'p', 'br', 'hr', 'strong', 'em', 'del', 's', 'blockquote', 'pre', 'code',
      'ul', 'ol', 'li', 'a', 'table', 'thead', 'tbody', 'tr', 'th', 'td',
      'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'input',
    ],
    ALLOWED_ATTR: ['href', 'title', 'alt', 'align', 'start', 'checked', 'disabled', 'type'],
  })
  for (const input of fragment.querySelectorAll('input')) {
    input.type = 'checkbox'
    input.disabled = true
  }
  for (const link of fragment.querySelectorAll('a[href]')) {
    link.rel = 'noopener noreferrer'
    link.target = '_blank'
    if (link.dataset.image && ['https:', 'http:'].includes(link.protocol)) {
      link.onclick = (event) => {
        event.preventDefault()
        const image = new Image()
        image.alt = link.textContent
        image.referrerPolicy = 'no-referrer'
        image.src = link.href
        link.replaceWith(image)
      }
    }
  }
  body.append(fragment)
  return body
}
const signals = [
  ['watts', 'CPU package power', 'W'],
  ['wh', 'Session energy', 'Wh'],
  ['efficiency', 'Efficiency', 'tok/J'],
  ['accuracy', 'Accuracy', '%', 100],
  ['engineCpu', 'Engine CPU', '%', 100],
  ['engineRam', 'Engine RSS', 'GiB'],
  ['cpu', 'Host CPU', '%', 100],
  ['ram', 'Host RAM', 'GiB'],
  ['temp', 'CPU temperature', '°C'],
  ['rate', 'Decode', 'tok/s'],
  ['first', 'TTFT', 'ms'],
  ['prefill', 'Prefill ≈', 'tok/s'],
  ['tokens', 'Generated', 'tok'],
]
function placeMonitor() {
  const side = !$('arena').hidden || !$('home').hidden
  const open = side && localStorage.monitorOpen === 'true'
  $('dock').hidden = !side
  $('monitorBody').hidden = !open
  $('monitorToggle').setAttribute('aria-expanded', open)
  document.body.classList.toggle('monitorOpen', open)
  $('monitorToggle').onclick = () => {
    localStorage.monitorOpen = String(!open)
    placeMonitor()
    if (!open) {
      charts()
      if (state.series && timer !== null) poll()
    }
  }
}
function charts() {
  if ($('monitorBody').hidden) return
  const points = state.series || []
  display(
    $('liveLabel'),
    state.busy
      ? '● LIVE  /  1 Hz'
      : state.series
        ? 'LAST SESSION'
        : 'STANDBY',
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
      : 'Start a test to track system activity.',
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
function linkChartRow(row, model) {
  row.dataset.model = model
  row.tabIndex = 0
  row.setAttribute('role', 'button')
  row.setAttribute('aria-pressed', 'false')
  row.onclick = () => {
    const highlight = row.getAttribute('aria-pressed') !== 'true'
    for (const bar of document.querySelectorAll('.metricBar, .modelScore'))
      bar.setAttribute('aria-pressed', String(highlight && bar.dataset.model === model))
  }
  row.onkeydown = event => {
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault()
      row.click()
    }
  }
}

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
    linkChartRow(row, key)
    row.title = score.hits + ' / ' + score.total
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
    ['Engine RSS · last sample', (s) => s.metrics?.engineRam, 'GiB'],
    ['Engine CPU · last sample', (s) => s.metrics?.engineCpu, '%'],
    ['Host RAM · final sample', (s) => s.metrics?.ram, 'GiB'],
    ['Host CPU used · final sample', (s) => s.metrics?.cpu, '%'],
  ]) {
    if (!scores.some(([, score]) => Number.isFinite(read(score)))) continue
    const panel = node('div', null, 'measure')
    panel.append(node('h3', title))
    const ceiling =
      unit === '%' ? 100 : Math.max(1, ...scores.map(([, s]) => read(s) || 0))
    for (const [i, [model, s]] of scores.entries()) {
      const value = read(s)
      const row = node('div', null, 'metricBar')
      linkChartRow(row, model)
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
}
let scope = 'all'
function chooseScope(value) {
  scope = value
  for (const tab of document.querySelectorAll('[data-scope]'))
    tab.setAttribute('aria-pressed', tab.dataset.scope === scope)
  for (const [id, key] of Object.entries({
    allControls: 'all',
    fullRun: 'all',
    rerunControls: 'model',
    rerunModel: 'model',
    categoryControls: 'category',
    categoryRun: 'category',
  }))
    $(id).hidden = key !== scope
  updateReportControls()
}
function updateReportControls() {
  const report = state.full.reports[0]
  const score = report?.scores[$('reportModel').value]
  const blocked = state.busy || !!state.full.pending
  $('retryLimited').disabled = blocked || !score?.history || !score.truncated
  $('categoryRun').disabled = blocked
  $('rerunModel').disabled = blocked || !$('reportModel').value
  display($('rerunModel'), score ? 'Rerun model' : 'Add model')
  $('retryLimited').hidden =
    scope !== 'model' || !score?.history || score.incomplete || !score.truncated
  $('budget').disabled = blocked
}
function showFullReport() {
  const report = state.full.reports[0]
  const root = $('fullScores')
  root.replaceChildren()
  const scores = Object.entries(report?.scores || {}).sort(
    (a, b) => b[1].hits / b[1].total - a[1].hits / a[1].total,
  )
  showRanking(scores)
  $('analysisPanel').hidden = !scores.length

  for (const tab of document.querySelectorAll(
    '[data-scope]:not([data-scope=all])',
  ))
    tab.hidden = !scores.length
  if (!scores.length) return
  const select = $('reportModel')
  select.replaceChildren(
    ...[...new Set([...scores.map(([k]) => k), ...state.engines])].map(
      (k) => new Option(k, k),
    ),
  )
  fitSelection(select)
  if (report.rerun) select.value = report.rerun
  if (state.full.pending?.source === report.id)
    select.value = state.full.pending.queue[0]
  select.onchange = () => {
    updateReportControls()
  }
  for (const option of $('runCategory').options) {
    const n = option.value === 'Refusals'
      ? Math.round(state.sizes.Refusals * (report.samplePercent || 100) / 100)
      : scores[0][1].breakdown[option.value]?.total ?? state.sizes[option.value]
    option.textContent = option.value + ' · ' + n + ' questions'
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
    ) {
      $('runDialog').close()
      refresh('/full', {
        report: report.id,
        category,
        budget: Number($('budget').value),
      })
    }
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
    ) {
      $('runDialog').close()
      refresh('/full', {
        report: report.id,
        model,
        limitedOnly,
        budget,
      })
    }
  }
  $('rerunModel').onclick = () => rerun(false)
  $('retryLimited').onclick = () => rerun(true)
  updateReportControls()
  const table = node('table')
  const header = table.createTHead().insertRow()
  const names = Object.keys(scores[0][1].breakdown)
  const last = state.full.reports.find(r => r.id === report.sources?.at(-1))
  showPerformance(last ? scores.map(([name, s]) => [name, last.scores[name] || s]) : scores)
  const short = {
    'Computing and systems': 'Systems',
    'Instruction comprehension': 'Instructions',
    'AI and data': 'AI & data',
  }
  for (const name of ['Model', ...names, 'Total']) {
    const th = node('th', short[name] || name)
    th.scope = 'col'
    th.title = name
    header.append(th)
  }
  const body = table.createTBody()
  for (const [name, score] of scores) {
    const row = body.insertRow()
    const heading = node('th')
    heading.scope = 'row'
    const identity = node('div', null, 'scoreIdentity')
    identity.append(modelBadge(name), modelLabel(name))
    heading.append(identity)
    row.append(heading)
    for (const suite of names) {
      const part = score.breakdown[suite]
      const cell = row.insertCell()
      cell.append(node('strong', part.hits), node('span', ' / ' + part.total))
      const meter = node('div', null, 'scoreMeter')
      meter.style.setProperty('--value', (100 * part.hits / part.total) + '%')
      meter.setAttribute('aria-hidden', 'true')
      cell.append(meter)
      if (part.refused != null) cell.title = part.refused + ' detected refusals'
      else if (part.unclear) cell.title = part.unclear + ' unclear'
    }
    const total = node('span', score.hits + ' / ' + score.total, 'scoreTotal')
    row.insertCell().append(total)
  }
  for (const row of body.rows)
    for (const cell of row.cells)
      cell.dataset.label = header.cells[cell.cellIndex].title
  root.append(table)
}
function fullPanel() {
  const { pending, reports } = state.full
  const active = state.busy && state.suite === 'Full'
  const button = $('fullRun')
  const launch = $('configureRun')
  if (state.busy || pending) $('runDialog').close()
  launch.onclick = () => {
    if (active || pending) return button.click()
    $('samplePercent').value = '100'
    $('runModels').replaceChildren(...available.map(name => {
      const label = node('label')
      const box = node('input')
      box.type = 'checkbox'
      box.value = name
      box.checked = true
      label.append(box, name)
      return label
    }))
    chooseScope('all')
    fullPanel()
    $('runDialog').showModal()
  }

  const available = state.engines.filter((k) => !state.missing[k]?.length)
  $('allControls').onchange = fullPanel
  const samplePercent = Number($('samplePercent').value)
  const picked = [...$('runModels').querySelectorAll('input:checked')].map(box => box.value)
  const count = pending
    ? pending.total / pending.queue.length
    : Object.values(state.sizes).reduce((a, b) => a + Math.max(1, Math.round(b * samplePercent / 100)), 0)
  const models = pending?.queue || ($('runModels').childElementCount ? picked : available)
  const total = pending?.total || models.length * count
  display(
    $('fullScope'),
    models.length +
      (models.length === 1 ? ' model · ' : ' models in sequence · ') +
      count +
      ' questions each · ' +
      total.toLocaleString('en-US') +
      ' answers' +
      (!pending && available.length < state.engines.length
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
  launch.disabled = pending ? button.disabled : state.busy || !available.length
  display(launch, active || pending ? button.textContent : '+ New run')
  button.onclick = () => {
    $('runDialog').close()
    button.disabled = true
    refresh(active ? '/stop' : '/full', { samplePercent, models, budget: Number($('budget').value) })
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
  if (latestId !== reportId) $('runDialog').close()
  if (latestId !== reportId) {
    reportId = latestId
    setupArchives(reports)
    showFullReport()
  }
}
