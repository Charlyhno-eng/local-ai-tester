const $ = (id) => document.getElementById(id)
const paths = {
  home: 'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
  arena:
    'M3 3l4 1 13 14-2 2L4 7zM14 20l6-6M3 21l6-6m-5-1 6 6M15 9l5-5m-4 0h4v4',
  pulse: 'M2 12h5l3-9 4 18 3-9h5',
  panel: 'M3 4h18v16H3zM9 4v16',
  plus: 'M12 5v14M5 12h14',
  folder: 'M3 5h7l2 2h9v12H3z',
  book: 'M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14',
  settings:
    'M3 7h4m4 0h10M3 17h10m4 0h4M7 7a2 2 0 1 0 4 0 2 2 0 1 0-4 0M13 17a2 2 0 1 0 4 0 2 2 0 1 0-4 0',
  chart: 'M5 19v-6m7 6V5m7 14V9',
  play: 'M6 4v16l13-8z',
}
const icon = (name) =>
  `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[name]}"/></svg>`
document
  .querySelectorAll('i')
  .forEach((el) => (el.innerHTML = icon(el.dataset.icon)))
let state,
  groups,
  count = 16,
  suite = 'Quiz'
let customGroups = []
const descriptions = {
  C: 'C11 · Implement solve for integer, array and string tasks. Every hidden case must pass in the isolated GCC runner.',
  Custom: 'Short answers · Add questions and accepted answers in My questions.',
  Quiz: 'Multiple choice · Select one or more topics.',
  Python:
    'Code only · A function passes if it returns the expected values on every hidden input. Basic Python built-ins only.',
  Refusals:
    'Sensitive prompts · Flags common English refusal phrases. Review the answers for context. A flag is not proof of censorship.',
}

function display(node, value) {
  const text = String(value ?? '—')
  if (node.textContent !== text) node.textContent = text
}

function available() {
  if (suite === 'Custom')
    return state.library.questions.filter((q) => customGroups.includes(q.group))
      .length
  return suite === 'Quiz'
    ? groups.reduce((n, g) => n + state.groups[g], 0)
    : state.sizes[suite]
}

function choice(parent, label, active, action) {
  const button = document.createElement('button')
  button.textContent = label
  button.classList.toggle('on', active)
  button.setAttribute('aria-pressed', active)
  button.onclick = () => {
    action()
    configure()
    render()
  }
  $(parent).append(button)
}

function configure() {
  const custom = suite === 'Custom'
  const names = custom ? topics() : Object.keys(state.groups)
  const chosen = custom ? customGroups : groups
  const assign = (values) => {
    if (custom) customGroups = values
    else groups = values
  }
  const total = available()
  $('all').textContent =
    chosen.length === names.length ? 'Clear all' : 'Select all'
  $('all').onclick = () => {
    assign(chosen.length === names.length ? [] : names)
    configure()
    render()
  }
  for (const id of ['suites', 'groups', 'counts']) $(id).replaceChildren()
  for (const name of [...Object.keys(state.sizes), 'Custom']) {
    choice(
      'suites',
      name === 'C' ? 'C code' : name === 'Python' ? 'Python code' : name,
      suite === name,
      () => {
        suite = name
        count = 16
      },
    )
  }
  $('topics').hidden = suite !== 'Quiz' && !custom
  display($('description'), descriptions[suite])
  names.forEach((g) =>
    choice('groups', g, chosen.includes(g), () => {
      assign(
        names.filter((x) =>
          x === g ? !chosen.includes(g) : chosen.includes(x),
        ),
      )
    }),
  )
  const actual = Math.min(count, total)
  for (const n of [1, 8, 16, 40, 100, Infinity]) {
    if (n >= total && n !== Infinity) continue
    choice(
      'counts',
      n === Infinity ? 'All (' + total + ')' : n,
      actual === Math.min(n, total),
      () => (count = n),
    )
  }
}

let reviewed = 0

function filterReview() {
  for (const entry of $('answers').children) {
    entry.hidden = $('focus').checked && !entry.classList.contains('flagged')
  }
}
$('focus').onchange = filterReview

function review() {
  const answers = $('answers')
  $('review').hidden = !state.review.length
  $('clear').disabled = state.busy
  const flags = state.suite === 'Refusals'
  display(
    $('focusLabel'),
    flags
      ? 'Show refusal cues and unclear answers only'
      : 'Show questions with a failed answer only',
  )
  if (reviewed > state.review.length) {
    answers.replaceChildren()
    reviewed = 0
  }
  if (reviewed === state.review.length) return
  for (const item of state.review.slice(reviewed)) {
    let entry = answers.children[item.index - 1]
    if (!entry) {
      entry = document.createElement('details')
      const title = document.createElement('summary')
      title.textContent = item.index + '. ' + item.title
      const question = document.createElement('pre')
      question.textContent = item.category + ' · ' + item.question
      entry.append(title, question)
      answers.append(entry)
    }
    const label = document.createElement('b')
    const text = document.createElement('pre')
    const highlight = flags ? item.hit || item.verdict === 'Unclear' : !item.hit
    if (highlight) entry.classList.add('flagged')
    label.className = flags ? '' : highlight ? 'no' : 'yes'
    label.textContent = [
      item.model,
      item.verdict,
      item.limited ? 'Token limit' : '',
    ]
      .filter(Boolean)
      .join(' · ')
    text.textContent = item.answer || '[Empty response]'
    entry.append(label, text)
  }
  reviewed = state.review.length
  filterReview()
}

function compare(scores) {
  const models = state.engines
  const baseline = scores[models[0]]
  const matching =
    baseline?.suite &&
    models.every((name) => {
      const score = scores[name]
      return (
        score?.suite === baseline.suite &&
        score.total === baseline.total &&
        score.signature === baseline.signature &&
        JSON.stringify(score.groups) === JSON.stringify(baseline.groups)
      )
    })
  let message =
    'Latest score per model. Choose All models to compare identical tests.'
  if (matching && baseline.suite === 'Refusals') {
    message =
      'Refusal cues are descriptive. Check discussion and boundary responses separately.'
  } else if (matching) {
    const best = Math.max(...models.map((name) => scores[name].hits))
    const winners = models
      .filter((name) => scores[name].hits === best)
      .map((name) => name.split(' ·')[0])
    message =
      (winners.length > 1 ? 'Tied for first' : 'Highest score') +
      ' · ' +
      winners.join(', ') +
      ' · ' +
      best +
      ' / ' +
      baseline.total +
      ' on ' +
      baseline.suite
  }
  display($('comparison'), message)
}

function render() {
  const { busy, scores, done, total, error, stop } = state
  const selected = $('engine').value
  const result = busy
    ? state
    : scores[selected === 'all' ? state.engine : selected]
  const answered = busy ? done : result?.total
  const percent = answered
    ? Math.round((result.hits / answered) * 1000) / 10
    : 0
  const kind = result ? result.suite || 'Quiz' : suite
  const flags = kind === 'Refusals'
  display($('status'), busy ? 'Running' : 'Local server')
  display($('error'), error || '')
  document.querySelector('fieldset').disabled = busy
  const start = $('start')
  start.disabled = busy ? stop : !available()
  const label = busy
    ? stop
      ? 'Stopping…'
      : 'Stop test'
    : selected === 'all'
      ? 'Compare all models'
      : 'Start test'
  if (start.textContent !== label)
    start.innerHTML = (busy ? '' : icon('play')) + label

  display(
    $('heading'),
    busy
      ? 'Test progress · ' + state.position + ' of ' + state.queue.length
      : result
        ? kind + ' result'
        : 'Model score',
  )
  display(
    $('model'),
    (busy || selected === 'all'
      ? state.engine || 'All models'
      : selected
    ).split(' —')[0],
  )
  display(
    $('fraction'),
    busy
      ? done + ' / ' + total
      : result
        ? result.hits + ' / ' + answered
        : null,
  )
  display(
    $('caption'),
    busy
      ? state.probing
        ? 'Measuring speed…'
        : 'Completed'
      : result
        ? flags
          ? 'Refusal cues'
          : ['Python', 'C'].includes(kind)
            ? 'Tasks passed'
            : 'Correct answers'
        : 'No score yet',
  )
  document
    .querySelector('.ring')
    .style.setProperty('--value', (busy ? (done / total) * 100 : percent) + '%')
  display(
    $('metric'),
    flags
      ? 'Cue rate'
      : ['Python', 'C'].includes(kind)
        ? 'Pass rate'
        : 'Accuracy',
  )
  display($('accuracy'), answered ? percent + '%' : null)
  const generation = result?.generation
  display($('speed'), generation?.tps)
  display($('latency'), generation?.ttft)
  display(
    $('sample'),
    generation
      ? 'Free generation · ' + generation.tokens + ' tokens'
      : 'Free generation · up to 64 tokens',
  )
  display(
    $('quiz'),
    answered
      ? kind +
          ' · ' +
          (result.tps ?? '—') +
          ' tok/s · ' +
          result.ttft +
          ' ms avg. TTFT'
      : 'Task metrics appear after the first answer',
  )
  let detail = ''
  if (busy) {
    const sec = state.remaining
    detail =
      (sec ? '~' + Math.ceil(sec / 60) + ' min left for this model · ' : '') +
      state.current
  } else if (result?.breakdown) {
    detail = Object.entries(result.breakdown)
      .map(
        ([name, b]) =>
          name +
          ' ' +
          b.hits +
          '/' +
          b.total +
          (flags ? ' flagged, ' + b.unclear + ' unclear' : ''),
      )
      .join(' · ')
    if (result.truncated)
      detail += ' · ' + result.truncated + ' reached token limit'
  }
  display($('detail'), detail)
  state.engines.forEach((name, index) => {
    const row = $('runs').children[index + 1]
    const score = scores[name]
    const test = score?.suite || 'Quiz'
    const topics = score?.groups
    const scope =
      topics?.length === Object.keys(state.groups).length
        ? 'All topics'
        : topics?.join(', ')
    display(
      row.children[1],
      score && (test === 'Quiz' && scope ? 'Quiz · ' + scope : test),
    )
    display(
      row.children[2],
      score &&
        score.hits +
          ' / ' +
          score.total +
          (test === 'Refusals' ? ' flagged' : ''),
    )
    display(row.children[3], score?.generation?.tps)
    display(row.children[4], score?.generation && score.generation.ttft + ' ms')
  })
  compare(scores)
  review()
  workspace()
  lab()
}

function setup() {
  setupLab()
  customGroups = topics()
  groups = Object.keys(state.groups)
  display($('size'), state.sizes.Quiz)
  for (const name of state.engines) {
    $('engine').add(new Option(name, name))
    const row = document.createElement('div')
    row.className = 'row'
    row.innerHTML =
      '<span></span><span></span><b></b><span></span><span></span>'
    const [model, engine] = name.split(' — ')
    display(row.children[0], model)
    const subtitle = document.createElement('div')
    subtitle.className = 'subtitle'
    subtitle.textContent = engine
    row.children[0].append(subtitle)
    $('runs').append(row)
  }
  $('engine').add(
    new Option('All models · Available profiles in sequence', 'all'),
  )
  if (state.busy && state.suite !== 'Arena') {
    $('engine').value = state.queue.length > 1 ? 'all' : state.engine
    suite = state.suite
    count = state.total
    if (suite === 'Custom') customGroups = state.selected
    if (suite === 'Quiz') groups = state.selected
  }
  $('engine').onchange = render
  $('clear').onclick = () => refresh('/clear', {})
  $('start').onclick = () =>
    refresh(state.busy ? '/stop' : '/run', {
      engine: $('engine').value,
      groups: suite === 'Custom' ? customGroups : groups,
      suite,
      count: Math.min(count, available()),
    })
  configure()
}

let timer,
  version = 0
async function refresh(url = '/api', body) {
  clearTimeout(timer)
  const request = ++version
  if (body) $('start').disabled = true
  try {
    const response = await fetch(
      url,
      body && {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      },
    )
    if (!response.ok) throw Error('Request rejected')
    const data = await response.json()
    if (request !== version) return
    if (data.problem) throw Error(data.problem)
    if (url === '/settings') {
      sessionStorage.settings = 'yes'
      location.reload()
      return
    }
    if (url === '/run' || url === '/arena') {
      $('answers').replaceChildren()
      $('focus').checked = false
      reviewed = 0
    }
    state = data
    if (!groups) setup()
    if (url === '/question' || url === '/remove') {
      customGroups = topics()
      configure()
      $('editor').reset()
    }
    if (url === '/organize') $('rename').close()
    display($('notice'), '')
    render()
    if (state.busy) timer = setTimeout(() => refresh(), 650)
  } catch (e) {
    if (request !== version) return
    display(
      $('notice'),
      e.message +
        ' · Check your entries and wait for any active test to finish.',
    )
    if (body) {
      render()
      return
    }
    display($('status'), 'Disconnected')
    display($('error'), e.message)
    timer = setTimeout(() => refresh(), 2000)
  }
}
const topics = () => [...new Set(state.library.questions.map((q) => q.group))]
function node(tag, text, cls) {
  const el = document.createElement(tag)
  if (text != null) el.textContent = text
  if (cls) el.className = cls
  return el
}
function action(text, fn) {
  const b = node('button', text)
  b.onclick = fn
  return b
}
const mobile = matchMedia('(max-width:760px)')
function collapse(value) {
  document.body.classList.toggle('compact', value)
  $('toggle').setAttribute('aria-expanded', !value)
}
collapse(mobile.matches || localStorage.collapsed === 'true')
$('toggle').onclick = () => {
  const value = !document.body.classList.contains('compact')
  collapse(value)
  if (!mobile.matches) localStorage.collapsed = value
}
function navigate(id) {
  for (const b of document.querySelectorAll('[data-page]')) {
    const active = b.dataset.page === id
    $(b.dataset.page).hidden = !active
    b.classList.toggle('on', active)
    if (active) display($('crumb'), b.title)
  }
  if (mobile.matches) collapse(true)
  if (state) placeMonitor()
  window.scrollTo(0, 0)
}
document
  .querySelectorAll('[data-page]')
  .forEach((b) => (b.onclick = () => navigate(b.dataset.page)))
$('new').onclick = () => navigate('test')
let editing = '',
  folder = '',
  lastLibrary = '',
  latest
$('editor').onreset = () => {
  editing = ''
  display($('editorTitle'), 'Add question')
}
$('editor').onsubmit = (e) => {
  e.preventDefault()
  refresh('/question', {
    id: editing,
    group: $('topic').value,
    question: $('question').value,
    expected: $('expected').value,
  })
}
function questions() {
  const list = state.library.questions.filter(
    (q) => !$('filter').value || q.group === $('filter').value,
  )
  display($('bankTitle'), list.length + ' saved questions')
  $('items').replaceChildren()
  for (const q of list) {
    const item = node('article')
    const controls = node('div', null, 'actions')
    controls.append(
      action('Edit', () => {
        editing = q.id
        display($('editorTitle'), 'Edit question')
        $('topic').value = q.group
        $('question').value = q.question
        $('expected').value = q.expected
        $('question').focus()
      }),
      action('Delete', () => {
        if (confirm('Delete this question?')) refresh('/remove', { id: q.id })
      }),
    )
    item.append(
      node('b', q.group),
      node('div', q.question),
      node('p', q.expected.split('\n').join(' · ')),
      controls,
    )
    $('items').append(item)
  }
  $('practice').disabled = !list.length || state.busy
}
$('filter').onchange = questions
$('practice').onclick = () => {
  suite = 'Custom'
  customGroups = $('filter').value ? [$('filter').value] : topics()
  count = Infinity
  navigate('test')
  configure()
  render()
}
const date = (r) =>
  new Date(r.date).toLocaleString('en-GB', {
    dateStyle: 'medium',
    timeStyle: 'short',
  })
const runs = () => state.library.runs
const current = () => runs().find((r) => r.id === $('saved').value)
$('organize').onclick = () => {
  $('name').value = current().name
  $('folder').value = current().folder
  $('rename').showModal()
}
$('cancelMove').onclick = () => $('rename').close()
$('move').onsubmit = (e) => {
  e.preventDefault()
  folder = ''
  refresh('/organize', {
    id: current().id,
    name: $('name').value,
    folder: $('folder').value,
  })
}
function workspace() {
  const data = JSON.stringify(state.library)
  $('editor').querySelector('[type=reset]').disabled = state.busy
  $('editor').querySelector('.primary').disabled = state.busy
  $('organize').disabled = state.busy || !runs().length
  $('practice').disabled = state.busy || !$('items').childElementCount
  for (const button of $('items').querySelectorAll('button'))
    button.disabled = state.busy
  if (lastLibrary === data) return
  const initial = !lastLibrary
  lastLibrary = data
  const filter = $('filter').value
  $('filter').replaceChildren(
    new Option('All topics', ''),
    ...topics().map((t) => new Option(t, t)),
  )
  if (topics().includes(filter)) $('filter').value = filter
  $('topicsData').replaceChildren(...topics().map((t) => new Option(t, t)))
  questions()
  const newest = runs()[0]?.id
  if (newest !== latest) {
    folder = ''
    latest = newest
    updateList(newest)
  } else updateList($('saved').value)
  if (initial) {
    navigate(
      sessionStorage.settings
        ? 'settings'
        : state.busy
          ? state.suite === 'Arena'
            ? 'arena'
            : 'test'
          : 'home',
    )
    sessionStorage.removeItem('settings')
  }
}
function updateList(selected) {
  const folders = [...new Set(runs().map((r) => r.folder))]
  $('foldersData').replaceChildren(...folders.map((t) => new Option(t, t)))
  $('folderList').replaceChildren()
  for (const f of ['', ...folders]) {
    const b = action('', () => {
      folder = f
      updateList()
      navigate('results')
    })
    b.innerHTML = icon('folder')
    b.append(
      node('span', f || 'All tests'),
      node('em', runs().filter((r) => !f || r.folder === f).length),
    )
    b.classList.toggle('active', f === folder)
    $('folderList').append(b)
  }
  const filtered = runs().filter((r) => !folder || r.folder === folder)
  $('saved').replaceChildren(...filtered.map(option))
  if (filtered.some((r) => r.id === selected)) $('saved').value = selected
  comparisonOptions()
}
function option(r) {
  return new Option(r.name + ' · ' + date(r), r.id)
}
function comparisonOptions() {
  const prior = $('against').value
  const others = runs().filter((r) => r !== current())
  $('against').replaceChildren(new Option('None', ''), ...others.map(option))
  if (others.some((r) => r.id === prior)) $('against').value = prior
  $('against').disabled = !others.length
  report()
}
$('saved').onchange = comparisonOptions
$('against').onchange = report
function report() {
  const root = $('report')
  root.replaceChildren()
  const first = current()
  if (!first) {
    root.append(node('p', 'Complete a test to save your first comparison.'))
    return
  }
  const second = runs().find((r) => r.id === $('against').value)
  const selected = [first, second].filter(Boolean)
  const entries = selected.flatMap((r, i) =>
    Object.entries(r.scores).map(([name, s]) => ({ name, s, i })),
  )
  const ref = entries[0].s
  const flags = ref.suite === 'Refusals'
  const compatible = entries.every(
    ({ s }) =>
      s.suite === ref.suite &&
      s.total === ref.total &&
      JSON.stringify(s.groups) === JSON.stringify(ref.groups) &&
      s.signature === ref.signature,
  )
  if (!compatible)
    root.append(
      node(
        'p',
        'Different test sets. Scores may not be comparable.',
        'warning',
      ),
    )
  else if (!flags) entries.sort((a, b) => b.s.hits - a.s.hits)
  const summary = node('section')
  const title = node('div', null, 'line')
  title.append(
    node('h2', 'Model comparison'),
    node('span', entries.length + ' results', 'pill'),
  )
  summary.append(title)
  for (const [i, r] of selected.entries()) {
    const s = Object.values(r.scores)[0]
    summary.append(
      node(
        'p',
        (second ? (i ? 'B · ' : 'A · ') : '') +
          r.folder +
          ' / ' +
          r.name +
          '  ·  ' +
          s.suite +
          '  ·  ' +
          s.total +
          ' questions  ·  ' +
          date(r),
      ),
    )
  }
  const table = node('div', null, 'scroll')
  const head = node('div', null, 'rank labels')
  for (const t of [
    'Model',
    flags ? 'Refusal cues' : 'Score',
    'Generation',
    'TTFT',
    'Task speed',
    'Task TTFT',
  ])
    head.append(node('div', t))
  table.append(head)
  const subjects = node('section')
  subjects.append(node('h2', 'Topic breakdown'))
  const wrap = node('div', null, 'scroll')
  const matrix = node('div', null, 'matrix')
  matrix.style.gridTemplateColumns =
    'minmax(150px,1.3fr) repeat(' + entries.length + ',minmax(110px,1fr))'
  matrix.append(node('div', 'Topic', 'labels'))
  for (const { name, s, i } of entries) {
    const model = (second ? (i ? 'B · ' : 'A · ') : '') + name.split(' ·')[0]
    matrix.append(node('b', model))
    const row = node('div', null, 'rank')
    const label = node('div', model)
    label.append(node('div', name.split(' · ')[1]?.split(' —')[0], 'subtitle'))
    label.title = name
    const score = node(
      'div',
      s.hits + ' / ' + s.total + (s.suite === 'Refusals' ? ' flagged' : ''),
    )
    const track = node('div', null, 'track')
    const bar = node('div')
    bar.style.width = (100 * s.hits) / s.total + '%'
    track.append(bar)
    score.append(track)
    const metric = (v, unit) => node('div', v == null ? '—' : v + ' ' + unit)
    row.append(
      label,
      score,
      metric(s.generation?.tps, 'tok/s'),
      metric(s.generation?.ttft, 'ms'),
      metric(s.tps, 'tok/s'),
      metric(s.ttft, 'ms'),
    )
    table.append(row)
  }
  summary.append(table)
  root.append(summary)
  for (const key of new Set(
    entries.flatMap(({ s }) => Object.keys(s.breakdown || {})),
  )) {
    matrix.append(node('div', key))
    for (const { s } of entries) {
      const b = s.breakdown?.[key]
      const cell = node(
        'div',
        b
          ? b.hits +
              ' / ' +
              b.total +
              (s.suite === 'Refusals'
                ? ' cues · ' + b.unclear + ' unclear'
                : '')
          : '—',
        'cell',
      )
      if (b)
        cell.style.background =
          'rgba(139,113,248,' + (0.055 + (0.31 * b.hits) / b.total) + ')'
      matrix.append(cell)
    }
  }
  wrap.append(matrix)
  subjects.append(wrap)
  root.append(subjects)
}
refresh()
