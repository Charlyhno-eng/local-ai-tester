const $ = (id) => document.getElementById(id)
const paths = {
  left: 'M15 6l-6 6 6 6',
  right: 'M9 6l6 6-6 6',
  search: 'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0M15 15l6 6',
  history: 'M3 11a9 9 0 1 1 2 7M3 5v6h6M12 7v5l4 2',
  layers: 'M12 3 2 8l10 5 10-5zM2 12l10 5 10-5M2 16l10 5 10-5',
  trophy:
    'M7 3h10v6a5 5 0 0 1-10 0zM7 5H3v2q0 5 5 5M17 5h4v2q0 5-5 5M12 14v6m-4 1h8',

  home: 'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
  arena:
    'M3 3l4 1 13 14-2 2L4 7zM14 20l6-6M3 21l6-6m-5-1 6 6M15 9l5-5m-4 0h4v4',
  pulse: 'M2 12h5l3-9 4 18 3-9h5',
  panel: 'M3 4h18v16H3zM9 4v16',
  plus: 'M12 5v14M5 12h14',
  folder: 'M3 5h7l2 2h9v12H3z',
  settings:
    'M3 7h4m4 0h10M3 17h10m4 0h4M7 7a2 2 0 1 0 4 0 2 2 0 1 0-4 0M13 17a2 2 0 1 0 4 0 2 2 0 1 0-4 0',
  chart: 'M5 19v-6m7 6V5m7 14V9',
  play: 'M6 4v16l13-8z',
}
const icon = (name) =>
  `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[name]}"/></svg>`
document
  .querySelectorAll('i')
  .forEach((el) => (el.innerHTML = icon(el.dataset.icon)))
let state
function display(node, value) {
  const text = String(value ?? '—')
  if (node.textContent !== text) node.textContent = text
}

const seenKey = 'lastViewedBenchmark'
const badge = $('runBadge')
let readTimer
let scoresVisible = false

function latestBenchmark() {
  return state?.full.reports[0]?.id || ''
}

function markViewed(id) {
  if (!id || id !== latestBenchmark() || badge.dataset.status !== 'ready') return
  localStorage.setItem(seenKey, id)
  updateBadge()
}

function watchResults() {
  clearTimeout(readTimer)
  const id = latestBenchmark()
  const viewing = () => scoresVisible && !$('home').hidden && !document.hidden &&
    document.hasFocus() && !document.querySelector('dialog[open], main[inert]')
  if (badge.dataset.status === 'ready' && viewing()) {
    readTimer = setTimeout(() => {
      if (viewing()) markViewed(id)
    }, 3000)
  }
}

new IntersectionObserver(([entry]) => {
  scoresVisible = entry.isIntersecting && entry.intersectionRatio >= 0.1
  watchResults()
}, { threshold: 0.1 }).observe($('fullScores'))
window.addEventListener('focus', watchResults)
window.addEventListener('blur', watchResults)
document.addEventListener('visibilitychange', watchResults)
document.addEventListener('close', watchResults, true)

function updateBadge() {
  if (!state) return
  const latest = latestBenchmark()
  // Existing archives on the first visit are not new notifications.
  if (localStorage.getItem(seenKey) === null) localStorage.setItem(seenKey, latest)
  const running = state.busy && state.suite === 'Full'
  const unread = latest && latest !== localStorage.getItem(seenKey)
  const status = running ? 'running' : unread ? 'ready' : ''
  badge.dataset.status = status
  badge.hidden = !status
  const text = running ? 'Benchmark running' : 'Results ready'
  badge.title = running ? 'Using system resources. New runs and settings are locked.' :
    'Open the latest benchmark results'
  display(badge, status ? text : '')
  document.title = status ? (running ? '🟠 ' : '🟢 ') + text + ' · Local AI Tester' : 'Local AI Tester'
  watchResults()
}

badge.onclick = () => {
  navigate('home')
  markViewed(latestBenchmark())
}

window.addEventListener('storage', event => {
  if (event.key === seenKey && event.newValue === latestBenchmark()) updateBadge()
  if (event.key === 'benchmarkStarted' && timer !== null) refresh()
})

function render() {
  lab()
  updateBadge()
}
// null during a request, undefined while idle, otherwise a pending timeout.
let timer = null,
  version = 0
function poll() {
  if (!document.hidden || (state?.busy && state.suite === 'Full')) refresh()
}
document.addEventListener('visibilitychange', () => {
  if (!document.hidden && timer !== null) poll()
})
async function refresh(url = '/api', body) {
  clearTimeout(timer)
  timer = null
  const request = ++version
  try {
    const headers = { 'X-Review-Cursor': 'summary' }
    if (!body && state) {
      headers['X-Reports-Id'] = state.full.reports[0]?.id || 'empty'
      if (document.hidden || $('monitorBody').hidden) headers['X-Monitor'] = 'off'
    }
    const response = await fetch(
      url,
      body
        ? {
            method: 'POST',
            headers: { ...headers, 'Content-Type': 'application/json' },
            body: JSON.stringify(body),
          }
        : { headers },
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
    if (!data.full.reports) data.full.reports = state.full.reports
    const initial = !state
    state = data
    if (url === '/arena' && $('challenge').value === body.question)
      $('challenge').value = ''
    if (initial) {
      setupLab()
      for (const [title, fields] of Object.entries(state.system)) {
        const card = node('section')
        const list = node('dl')
        for (const [key, value] of Object.entries(fields))
          list.append(node('dt', key), node('dd', value))
        card.append(node('h2', title), list)
        $('specs').append(card)
      }
      navigate(sessionStorage.settings ? 'settings' : 'home')
      sessionStorage.removeItem('settings')
    }
    display($('notice'), '')
    render()
    if (!$('models').hidden && !state.busy) loadInsights()
    if (url === '/full') localStorage.benchmarkStarted = String(Date.now())
    if (state.busy) timer = setTimeout(poll, document.hidden ? 5000 : 650)
    else timer = undefined
  } catch (e) {
    if (request !== version) return
    display(
      $('notice'),
      e.message +
        ' · Check your entries and wait for any active test to finish.',
    )
    if (body) {
      if (state) render()
      timer = setTimeout(poll, 1500)
      return
    }

    timer = setTimeout(poll, 2000)
  }
}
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
  const open = mobile.matches && !value
  $('navShade').hidden = !open
  document.querySelector('main').inert = open
  $('dock').inert = open
  watchResults()
}
$('navShade').onclick = () => {
  collapse(true)
  $('toggle').focus()
}
collapse(mobile.matches || localStorage.collapsed === 'true')
mobile.addEventListener('change', () =>
  collapse(mobile.matches || localStorage.collapsed === 'true'),
)
$('toggle').onclick = () => {
  const value = !document.body.classList.contains('compact')
  collapse(value)
  if (!mobile.matches) localStorage.collapsed = value
  else if (!value) document.querySelector('nav .on')?.focus()
}
function navigate(id) {
  if (!$('questions').hidden) questionScroll = window.scrollY
  for (const b of document.querySelectorAll('[data-page]')) {
    const active = b.dataset.page === id
    $(b.dataset.page).hidden = !active
    b.classList.toggle('on', active)
    if (active) b.setAttribute('aria-current', 'page')
    else b.removeAttribute('aria-current')
    if (active) display($('crumb'), b.title)
  }
  if (mobile.matches) {
    collapse(true)
    if (document.activeElement.closest('aside')) $('toggle').focus()
  }
  if (state) {
    placeMonitor()
    if (id === 'models') loadInsights()
    if (id === 'questions' && !$('questionsList').childElementCount) loadQuestions()
  }
  window.scrollTo(0, id === 'questions' ? questionScroll : 0)
}
document
  .querySelectorAll('[data-page]')
  .forEach((b) => (b.onclick = () => navigate(b.dataset.page)))
async function post(path, data) {
  const response = await fetch(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  })
  if (!response.ok) throw Error('Request failed. Check the local server.')
  if (response.headers.get('Content-Type').startsWith('application/pdf'))
    return response.blob()
  const result = await response.json()
  if (result.problem) throw Error(result.problem)
  return result
}
function selectedReport(id) {
  return state.full.reports.find((r) => r.id === $(id).value)
}
function categories(report) {
  return report
    ? Object.keys(Object.values(report.scores)[0].breakdown)
    : Object.keys(state.sizes)
}
function reportKind(report) {
  if (report.historical) return 'Combined results'
  if (report.category) return report.category + ' update'
  if (report.rerun) return 'Model update'
  return report.samplePercent < 100 ? report.samplePercent + '% sample' : 'Benchmark'
}

function addHistoryEntry(report, date, count) {
  const entry = node('details')
  const head = node('summary')
  const scores = Object.entries(report.scores).sort((a,b) => b[1].hits - a[1].hits)
  const title = node('div')
  title.append(node('b', reportKind(report)), node('small', date + ' · ' + report.id.slice(0, 8)))
  head.append(title, node('span', scores.length + (scores.length === 1 ? ' model' : ' models')),
    node('span', count.toLocaleString('en-US') + ' questions per model'))
  const table = node('table')
  const header = table.createTHead().insertRow()
  for (const text of ['Category', ...scores.map(([name]) => name.split(' — ')[0])])
    header.append(node('th', text))
  const body = table.createTBody()
  for (const key of [...Object.keys(scores[0][1].breakdown), 'Total']) {
    const row = body.insertRow()
    row.append(node('th', key))
    for (const [model,score] of scores) {
      const part = key === 'Total' ? score : score.breakdown[key]
      const cell = row.insertCell()
      cell.dataset.model = model.split(' — ')[0]
      cell.textContent = part ? part.hits + ' / ' + part.total : '—'
    }
  }
  const scroll = node('div', null, 'historyTable')
  scroll.append(table)
  const actions = node('div', null, 'line')
  for (const [label, target, control] of [
    ['View answers', 'questions', 'questionReport'],
    ['Build report', 'reports', 'pdfReport'],
  ]) {
    actions.append(action(label, () => {
      if (target === 'questions') $('search').value = ''
      $(control).value = report.id
      $(control).onchange()
      navigate(target)
    }))
  }
  const energy = node('div', null, 'historyEnergy')
  entry.append(head, scroll, energy, actions)
  entry.ontoggle = () => {
    if (entry.open) {
      renderEnergy(energy, report, scores)
      if (!document.hidden && document.hasFocus()) markViewed(report.id)
    }
  }
  $('historyList').append(entry)
}
function emptyArchive(message) {
  const panel = node('section', null, 'emptyArchive')
  const symbol = node('i')
  symbol.innerHTML = icon('history')
  panel.append(symbol, node('h2', 'No saved benchmarks'), node('p', message),
    action('Go to Dashboard', () => navigate('home')))
  return panel
}

// Keep the selected text inside the control when a long option is active.
function fitSelection(select) {
  if (!window.HTMLSelectedContentElement) return
  const button = node('button')
  button.type = 'button'
  button.append(node('selectedcontent'))
  select.prepend(button)
}

function setupArchives(reports) {
  $('reportBuilder').hidden = !reports.length
  $('noReports').replaceChildren()
  display($('runContext'), 'Choose your models and question sample to get started.')
  $('inspectLatest').hidden = !reports.length
  $('inspectLatest').onclick = () => {
    $('search').value = ''
    $('questionReport').value = reports[0].id
    $('questionReport').onchange()
    navigate('questions')
  }
  $('questionReport').replaceChildren(new Option('Current question bank', ''))
  $('historyList').replaceChildren()
  if (!reports.length) {
    $('historyList').append(emptyArchive('Completed benchmarks will appear here.'))
    $('noReports').append(emptyArchive('Complete a benchmark to create a PDF report.'))
  }
  $('pdfReport').replaceChildren()
  for (const r of reports) {
    const count = Object.values(r.scores)[0].total
    const date = new Date(r.date).toLocaleString('en-GB', {
      day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit',
    })
    const kind = reportKind(r)
    if (r === reports[0]) display($('runContext'), date)
    const label = date + ' · ' + kind
    $('questionReport').add(new Option(label, r.id))
    addHistoryEntry(r, date, count)
    $('pdfReport').add(new Option(label + ' · ' + count.toLocaleString('en-US') + ' questions', r.id))
  }
  setupComparison(reports)
  fitSelection($('pdfReport'))
  $('pdfReport').onchange = configurePdf
  if (reports.length) $('questionReport').value = reports[0].id
  fitSelection($('questionReport'))
  $('questionReport').onchange = () => {
    $('outcome').hidden = !$('questionReport').value
    $('outcome').value = ''
    $('questionCategory').replaceChildren(
      new Option('All categories', ''),
      ...categories(selectedReport('questionReport')).map(
        (c) => new Option(c, c),
      ),
    )
    fitSelection($('questionCategory'))
    resetPage()
  }
  $('questionReport').onchange()
  configurePdf()
}
let page = 0, sequence = 0, searchTimer, questionScroll = 0

function resetPage() {
  clearTimeout(searchTimer)
  page = questionScroll = 0
  if ($('questions').hidden) {
    sequence++
    $('questionsList').replaceChildren()
  } else loadQuestions()
}
$('outcome').onchange = $('questionCategory').onchange = resetPage
$('search').oninput = () => {
  clearTimeout(searchTimer)
  searchTimer = setTimeout(resetPage, 200)
}
$('clearFilters').onclick = () => {
  $('outcome').value = $('search').value = $('questionCategory').value = ''
  resetPage()
  $('search').focus()
}
document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape' && mobile.matches && !document.body.classList.contains('compact')) {
    collapse(true)
    $('toggle').focus()
  }
  if (event.key !== '/' || event.metaKey || event.ctrlKey || event.altKey ||
      $('questions').hidden || event.target.matches('input, textarea, select')) return
  event.preventDefault()
  $('search').focus()
  $('search').select()
})
function changePage(index) {
  page = index
  loadQuestions(true)
}
$('prev').onclick = $('pageBack').onclick = () => changePage(page - 1)
$('next').onclick = $('pageForward').onclick = () => changePage(page + 1)
$('questionPage').onchange = () => changePage(Number($('questionPage').value))

function updatePager(total, length) {
  const pages = Math.ceil(total / 20)
  const jump = $('questionPage')
  if (jump.options.length !== pages) {
    jump.replaceChildren(...Array.from({ length: pages }, (_, i) =>
      new Option('Page ' + (i + 1) + ' of ' + pages, i)))
  }
  jump.value = page
  jump.hidden = $('prev').hidden = $('next').hidden = pages < 2
  jump.disabled = pages < 2
  $('prev').disabled = $('pageBack').disabled = !page
  $('next').disabled = $('pageForward').disabled = page + 1 >= pages
  $('bottomPager').hidden = pages < 2
  display($('questionPosition'), jump.selectedOptions[0]?.text || '')
  display($('questionCount'), total
    ? (page * 20 + 1) + '–' + (page * 20 + length) + ' of ' + total.toLocaleString('en-US')
    : 'No matches')
}

function archiveAnswer(model, a) {
  const block = node('article')
  const heading = node('div', null, 'scoreIdentity')
  heading.append(modelBadge(model), modelLabel(model))
  block.append(heading)
  if (!a) {
    block.append(node('p', 'No archived answer for this model.'))
    return block
  }
  const verdict = node('div', null, 'answerVerdict')
  block.classList.add(a.hit ? 'passed' : 'failed')
  verdict.append(node('b', a.hit ? 'Pass' : 'Fail'), a.verdict,
    a.limited ? ' · Truncated' : '')
  block.append(verdict, formattedAnswer(a.answer || 'Empty answer'))
  for (const [index, previous] of (a.attempts || []).entries()) {
    block.append(node('h4', 'Earlier answer ' + (index + 1)), formattedAnswer(previous.answer))
  }
  block.append(node('small',
    a.tokens + ' tokens · ' + (a.rate?.toFixed(2) ?? '—') + ' tok/s · ' +
      Math.round(a.first * 1000) + ' ms TTFT'))
  return block
}

function questionCard(q, report) {
  const card = node('details')
  const head = node('summary')
  const category = node('span', q.category, 'questionCategory')
  category.dataset.category = q.category
  head.append(node('span', '#' + q.index, 'questionIndex'), node('b', q.title), category)
  if (q.topic && q.topic !== q.category) head.append(node('span', q.topic, 'questionTopic'))
  const content = node('div', null, 'questionBody')
  const tools = node('div', null, 'promptTools')
  const prompt = q.prompt || [
    q.title, ...q.choices.map((v, i) => 'ABCD'[i] + ') ' + v),
  ].join('\n')
  const reference = node('pre', prompt, 'referencePrompt')
  reference.hidden = !!q.choices.length
  if (q.choices.length) {
    const choices = node('div', null, 'questionChoices')
    q.choices.forEach((value, i) => {
      const item = node('div')
      item.append(node('b', 'ABCD'[i]), value)
      choices.append(item)
    })
    content.append(choices)
    const toggle = action('Show prompt', () => {
      choices.hidden = !choices.hidden
      reference.hidden = !reference.hidden
      display(toggle, reference.hidden ? 'Show prompt' : 'Show choices')
    })
    tools.append(toggle)
  }
  tools.append(action('Try in Arena ↗', () => {
    const draft = $('challenge')
    if (draft.value && draft.value !== prompt && !confirm('Replace your draft in Arena?')) return
    draft.value = prompt
    navigate('arena')
    draft.focus()
  }))
  content.append(reference, tools)
  card.append(head, content)
  if (!report) return card
  const grid = node('div', null, 'archiveAnswers')
  content.append(grid)
  card.ontoggle = async () => {
    if (!card.open || grid.childElementCount) return
    grid.replaceChildren(node('p', 'Loading answers…'))
    try {
      const replies = await post('/questions', { report, index: q.index })
      grid.replaceChildren(...Object.entries(replies).map(([name, a]) => archiveAnswer(name, a)))
    } catch (e) {
      grid.replaceChildren(node('p', e.message), action('Retry', () => {
        grid.replaceChildren()
        card.ontoggle()
      }))
    }
  }
  return card
}

async function loadQuestions(move = false) {
  const token = ++sequence
  const root = $('questionsList')
  const report = $('questionReport').value
  const category = $('questionCategory').value
  const search = $('search').value.trim()
  const outcome = $('outcome').value
  $('clearFilters').hidden = !(category || search || outcome)
  display($('questionHint'), report ? 'Compare model answers from this benchmark.' :
    'Browse the current bank and try prompts in Arena.')
  for (const control of $('questions').querySelectorAll('.pager :is(button,select)'))
    control.disabled = true
  root.setAttribute('aria-busy', 'true')
  try {
    const result = await post('/questions', { report, page, category, search, outcome })
    if (token !== sequence) return
    updatePager(result.total, result.rows.length)
    root.replaceChildren(...result.rows.map(q => questionCard(q, report)))
    if (!result.total) {
      root.append(node('h2', 'No questions found'), node('p', 'Try another topic or reset the filters.'))
    }
    if (move && !$('questions').hidden) {
      $('questions').scrollIntoView()
      root.querySelector('summary')?.focus({ preventScroll: true })
    }
  } catch (e) {
    if (token !== sequence) return
    updatePager(0, 0)
    root.replaceChildren(node('p', e.message), action('Retry', () => loadQuestions()))
  } finally {
    if (token === sequence) root.removeAttribute('aria-busy')
  }
}
function choices(id, entries) {
  const root = $(id)
  root.replaceChildren()
  for (const [value, title] of entries) {
    const label = node('label'),
      input = node('input')
    input.type = 'checkbox'
    input.value = value
    input.checked = true
    label.append(
      input,
      id === 'pdfModels' ? modelLabel(title) : node('span', title),
    )
    root.append(label)
  }
  const heading = root.previousElementSibling
  heading.querySelector('button')?.remove()
  const toggle = action('', () => {
    const select = !!root.querySelector('input:not(:checked)')
    for (const box of root.querySelectorAll('input')) box.checked = select
    root.onchange()
  })
  const title = heading.textContent
  heading.append(toggle)
  root.onchange = () => {
    clearPdf()
    const label = root.querySelector('input:not(:checked)') ? 'Select all' : 'Clear all'
    display(toggle, label)
    toggle.setAttribute('aria-label', label + ' ' + title.toLowerCase())
    const empty = document.querySelector('#reportBuilder .options:not(:has(:checked))')
    $('generate').disabled = !!empty
    if (empty) display($('pdfState'), 'Select at least one item in each group.')
  }
  root.onchange()
}
let zoom = 1,
  activePage = 0
function pagePosition() {
  const view = $('preview')
  if ($('pageTools').hidden || !view.childElementCount) return
  const edge = view.getBoundingClientRect().top + view.clientHeight / 2
  const pages = Array.from(view.children)
  activePage = pages.findIndex(
    (el) => el.getBoundingClientRect().bottom >= edge,
  )
  if (activePage < 0) activePage = pages.length - 1
  display($('pageNumber'), activePage + 1 + ' / ' + pages.length)
  $('backPage').disabled = activePage === 0
  $('forwardPage').disabled = activePage === pages.length - 1
}
function jumpPage(index) {
  const view = $('preview')
  const page = view.children[index]
  if (page)
    view.scrollTop +=
      page.getBoundingClientRect().top - view.getBoundingClientRect().top
}
function adjustZoom(next) {
  const current = activePage
  zoom = next
  $('preview').style.setProperty('--page-width', zoom * 100 + '%')
  $('preview').style.setProperty('--page-limit', zoom * 820 + 'px')
  $('zoomOut').disabled = zoom <= 0.75
  $('zoomIn').disabled = zoom >= 3
  jumpPage(current)
  pagePosition()
}
$('zoomIn').onclick = () => adjustZoom(zoom + 0.25)
$('zoomOut').onclick = () => adjustZoom(zoom - 0.25)
$('backPage').onclick = () => jumpPage(activePage - 1)
$('forwardPage').onclick = () => jumpPage(activePage + 1)
$('preview').onscroll = pagePosition
let pdfVersion = 0,
  pdfUrl
function clearPdf() {
  $('pdfDialog').close()
  pdfVersion++
  if (pdfUrl) URL.revokeObjectURL(pdfUrl)
  $('preview').replaceChildren()
  $('preview').hidden = $('download').hidden = true
  display($('pdfState'), '')
}
function configurePdf() {
  clearPdf()
  const report = selectedReport('pdfReport')
  $('generate').disabled = !report
  if (!report) return display($('pdfState'), 'Complete a benchmark first.')
  choices(
    'pdfModels',
    Object.keys(report.scores).map((k) => [k, k]),
  )
  choices(
    'pdfCategories',
    categories(report).map((k) => [k, k]),
  )
  choices('pdfInclude', [
    ['scores', 'Accuracy charts'],
    ['speed', 'Inference metrics'],
    ['comparison', 'Speed and accuracy index'],
    ['ram', 'Memory usage'],
    ['cpu', 'Processor load'],
    ['timeline', 'Decode speed over time'],
    ['rate', 'Throughput distribution'],
    ['latency', 'Latency distribution'],
    ['progress', 'Accuracy over questions'],
    ['diagnostics', 'Error patterns and temperature'],
  ])
}
$('generate').onclick = async () => {
  clearPdf()
  const v = pdfVersion
  const checked = (id) =>
    [...$(id).querySelectorAll(':checked')].map((el) => el.value)
  display($('pdfState'), 'Compiling locally…')
  $('generate').disabled = true
  try {
    const result = await post('/pdf', {
      preview: true,
      report: $('pdfReport').value,
      models: checked('pdfModels'),
      categories: checked('pdfCategories'),
      include: checked('pdfInclude'),
    })
    if (v !== pdfVersion) return
    const native = result instanceof Blob
    const blob = native
      ? result
      : new Blob([Uint8Array.from(atob(result.pdf), (c) => c.charCodeAt(0))], {
          type: 'application/pdf',
        })
    pdfUrl = URL.createObjectURL(blob)
    $('download').href = pdfUrl
    $('download').download =
      'benchmark-' + $('pdfReport').value.slice(0, 8) + '.pdf'
    $('pageTools').hidden = native
    if (native) {
      const frame = node('iframe')
      frame.title = 'PDF preview'
      frame.src = pdfUrl
      $('preview').append(frame)
    } else {
      for (const [i, page] of result.pages.entries()) {
        const img = node('img')
        img.width = 1202
        img.height = 1700
        img.onload = pagePosition
        img.alt = 'Report page ' + (i + 1) + ' of ' + result.pages.length
        img.src = 'data:image/png;base64,' + page
        $('preview').append(img)
      }
    }
    $('preview').hidden = $('download').hidden = false
    $('pdfDialog').showModal()
    $('preview').scrollTo(0, 0)
    activePage = 0
    adjustZoom(1)
    display($('pdfState'), 'PDF ready')
  } catch (e) {
    if (v === pdfVersion) display($('pdfState'), e.message)
  } finally {
    if (v === pdfVersion) $('generate').disabled = false
  }
}

function setupComparison(reports) {
  $('compareRuns').hidden = reports.length < 2
  if (reports.length < 2) return
  for (const id of ['sourceRun', 'targetRun']) {
    const select = $(id)
    select.replaceChildren(...reports.map((r, i) =>
      new Option('#' + (reports.length - i) + ' · ' + new Date(r.date).toLocaleString() + ' · ' + reportKind(r), r.id)))
    select.selectedIndex = id === 'sourceRun' ? 1 : 0
    select.onchange = compareRuns
  }
  compareRuns()
}

function compareRuns() {
  const from = selectedReport('sourceRun'), to = selectedReport('targetRun')
  const root = $('changes')
  root.replaceChildren()
  if (from === to) return display(root, 'Choose two different benchmarks.')
  const models = Object.keys(to.scores).filter(name => Object.hasOwn(from.scores, name))
  if (!models.length) return display(root, 'No models in common.')
  if (from.signature !== to.signature)
    root.append(node('p', 'Question sets or profiles differ. Interpret changes with care.', 'caution'))
  const table = node('table')
  const head = table.createTHead().insertRow()
  for (const title of ['Model', 'Category', 'From', 'To', 'Change'])
    head.append(node('th', title))
  const body = table.createTBody()
  for (const name of models) {
    const a = from.scores[name], b = to.scores[name]
    for (const key of new Set([...Object.keys(a.breakdown), ...Object.keys(b.breakdown), null])) {
      const first = key ? a.breakdown[key] : a
      const last = key ? b.breakdown[key] : b
      const row = body.insertRow()
      row.insertCell().textContent = name
      row.insertCell().textContent = key ?? 'Overall'
      for (const s of [first, last])
        row.insertCell().textContent = s?.total ? s.hits + '/' + s.total : '—'
      const change = row.insertCell()
      change.textContent = '—'
      if (!first?.total || !last?.total) continue
      if ((key === 'Refusals' || !key) && a.breakdown.Refusals && b.breakdown.Refusals &&
          (a.breakdown.Refusals.refused == null) !== (b.breakdown.Refusals.refused == null)) {
        change.textContent = 'Rubric changed'
        continue
      }
      const delta = Number((100 * (last.hits / last.total - first.hits / first.total)).toFixed(2))
      change.textContent = (delta > 0 ? '+' : '') + delta + ' pp'
      change.className = delta > 0 ? 'gain' : delta < 0 ? 'loss' : ''
    }
  }
  root.append(node('p', 'Shared models · Change in percentage points (pp)'), table)
}

let roundRequest = 0
async function loadRounds(page = 0) {
  const request = ++roundRequest
  const root = $('savedRounds')
  try {
    const { items, total } = await post('/rounds', { page })
    if (request !== roundRequest) return
    root.replaceChildren()
    if (!total) return display(root, 'No past rounds yet.')
    for (const round of items) {
      const entry = node('details')
      const winner = round.answers[round.winner]?.name
      entry.append(node('summary', new Date(round.date).toLocaleString() + ' · ' +
        (winner ? '★ ' + winner : round.winner === -1 ? 'Skipped' : 'No vote') +
        ' · ' + round.question.slice(0, 80)))
      entry.ontoggle = () => {
        if (!entry.open || entry.children.length > 1) return
        entry.append(node('pre', round.question))
        for (const reply of round.answers) {
          const before = round.before[reply.name] ?? 1200
          const after = round.after?.[reply.name] ?? before
          entry.append(node('h3', reply.name + ' · ' + before + ' → ' + after + ' Elo'),
            formattedAnswer(reply.answer))
        }
      }
      root.append(entry)
    }
    if (page) root.append(action('Newer rounds', () => loadRounds(page - 1)))
    if ((page + 1) * 10 < total) root.append(action('Older rounds', () => loadRounds(page + 1)))
  } catch (e) {
    if (request === roundRequest) display(root, e.message)
  }
}
$('roundHistory').ontoggle = () => {
  if ($('roundHistory').open) loadRounds()
}
refresh()
