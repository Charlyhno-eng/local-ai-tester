const $ = (id) => document.getElementById(id)
const paths = {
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

function render() {
  lab()
}
let timer,
  version = 0
function poll() {
  if (!document.hidden) refresh()
}
document.addEventListener('visibilitychange', () => {
  if (!document.hidden && state && timer) poll()
})
async function refresh(url = '/api', body) {
  clearTimeout(timer)
  timer = null
  const request = ++version
  try {
    const headers = { 'X-Review-Cursor': 'summary' }
    if (!body && state) {
      headers['X-Reports-Id'] = state.full.reports[0]?.id || 'empty'
      if ($('monitorBody').hidden) headers['X-Monitor'] = 'off'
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
    timer = setTimeout(poll, state.busy ? 650 : 5000)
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
}
collapse(mobile.matches || localStorage.collapsed === 'true')
mobile.addEventListener('change', () =>
  collapse(mobile.matches || localStorage.collapsed === 'true'),
)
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
    if (active) b.setAttribute('aria-current', 'page')
    else b.removeAttribute('aria-current')
    if (active) display($('crumb'), b.title)
  }
  if (mobile.matches) collapse(true)
  if (state) {
    placeMonitor()
    if (id === 'questions') loadQuestions()
  }
  window.scrollTo(0, 0)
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
function addHistoryEntry(report, date, count) {
  const entry = node('details')
  const head = node('summary')
  const scores = Object.entries(report.scores).sort((a,b) => b[1].hits - a[1].hits)
  const kind = report.historical ? 'Combined results'
    : report.category ? report.category + ' update'
    : report.rerun ? 'Model update'
    : report.samplePercent < 100 ? report.samplePercent + '% sample'
    : 'Benchmark'
  const title = node('div')
  title.append(node('b', kind), node('small', date + ' · ' + report.id.slice(0, 8)))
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
      $(control).value = report.id
      $(control).onchange()
      navigate(target)
    }))
  }
  entry.append(head, scroll, actions)
  $('historyList').append(entry)
}
function setupArchives(reports) {
  $('questionReport').replaceChildren()
  $('historyList').replaceChildren()
  if (!reports.length) $('historyList').append(node('p', 'No saved benchmarks yet.'))
  $('pdfReport').replaceChildren()
  for (const r of reports) {
    const count = Object.values(r.scores)[0].total
    const date = new Date(r.date).toLocaleString('en-GB', {
      day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit',
    })
    const kind = r.historical ? 'Historical' : r.samplePercent < 100 ? r.samplePercent + '% sample' : ''
    const label = [kind, date, count.toLocaleString('en-US') + ' questions'].filter(Boolean).join(' · ')
    $('questionReport').add(new Option(label, r.id))
    addHistoryEntry(r, date, count)
    $('pdfReport').add(new Option(label, r.id))
  }
  $('pdfReport').onchange = configurePdf
  $('questionReport').add(new Option('Current question bank', ''))
  $('questionReport').onchange = () => {
    $('questionCategory').replaceChildren(
      new Option('All categories', ''),
      ...categories(selectedReport('questionReport')).map(
        (c) => new Option(c, c),
      ),
    )
    resetPage()
  }
  $('questionReport').onchange()
  configurePdf()
}
let page = 0,
  sequence = 0,
  searchTimer
function resetPage() {
  page = 0
  if (!$('questions').hidden) loadQuestions()
}
$('questionCategory').onchange = resetPage
$('search').oninput = () => {
  clearTimeout(searchTimer)
  searchTimer = setTimeout(resetPage, 200)
}
$('prev').onclick = () => {
  page--
  loadQuestions()
}
$('next').onclick = () => {
  page++
  loadQuestions()
}
async function loadQuestions() {
  const token = ++sequence,
    root = $('questionsList'),
    report = $('questionReport').value
  $('prev').disabled = $('next').disabled = true
  try {
    const result = await post('/questions', {
      report,
      page,
      category: $('questionCategory').value,
      search: $('search').value,
    })
    if (token !== sequence) return
    root.replaceChildren()
    display(
      $('questionCount'),
      result.total
        ? page * 20 +
            1 +
            '–' +
            (page * 20 + result.rows.length) +
            ' of ' +
            result.total
        : 'No matching questions',
    )
    $('prev').disabled = !page
    $('next').disabled = (page + 1) * 20 >= result.total
    for (const q of result.rows) {
      const card = node('details'),
        head = node('summary')
      head.append(
        node('span', '#' + q.index, 'questionIndex'),
        node('span', [...new Set([q.category, q.topic].filter(Boolean))].join('  /  '), 'questionTopic'),
        node('b', q.title),
      )
      card.append(head)
      q.choices.forEach((v, i) =>
        card.append(node('div', 'ABCD'[i] + '. ' + v)),
      )
      root.append(card)
      card.ontoggle = async () => {
        if (!card.open || !report || card.dataset.loaded) return
        card.dataset.loaded = '1'
        try {
          const replies = await post('/questions', { report, index: q.index })
          for (const [model, a] of Object.entries(replies)) {
            const block = node('article')
            block.append(node('h3', model))
            if (!a)
              block.append(node('p', 'No archived answer for this model.'))
            else {
              block.classList.add(a.hit ? 'passed' : 'failed')
              block.append(
                node(
                  'p',
                  (a.hit ? 'Pass' : 'Fail') +
                    ' · ' +
                    a.verdict +
                    (a.limited ? ' · Truncated' : '') +
                    ' · ' +
                    a.tokens +
                    ' tokens · ' +
                    (a.rate?.toFixed(2) ?? '—') +
                    ' tok/s · ' +
                    Math.round(a.first * 1000) +
                    ' ms TTFT',
                ),
                formattedAnswer(a.answer || 'Empty answer'),
              )
              for (const [index, previous] of (a.attempts || []).entries()) {
                block.append(node('h4', 'Earlier answer ' + (index + 1)),
                  formattedAnswer(previous.answer))
              }
            }
            card.append(block)
          }
        } catch (e) {
          card.append(node('p', e.message))
          delete card.dataset.loaded
        }
      }
    }
  } catch (e) {
    if (token === sequence) root.replaceChildren(node('p', e.message))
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
  root.onchange = clearPdf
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
    $('generate').disabled = false
  }
}
refresh()
