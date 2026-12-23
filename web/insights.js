function insightTable(labels, rows) {
  const box = node('div', null, 'insightTable')
  const table = node('table')
  const head = table.createTHead().insertRow()
  for (const text of labels) head.append(node('th', text))
  const body = table.createTBody()
  for (const values of rows) {
    const row = body.insertRow()
    for (const value of values) row.insertCell().append(value ?? '—')
  }
  box.append(table)
  return box
}

function renderEnergy(root, report, scores) {
  root.replaceChildren()
  const measured = Object.entries(report.categoryScores || report.scores)
    .filter(([name, s]) => s.history === report.id && scores.some(([key]) => key === name))
  if (!report.energy && !measured.some(([, s]) => s.energy)) {
    return
  }
  const lines = measured.map(([name, s]) => [name, s.energy])
  lines.push([report.source ? 'Update total · new work only' : 'Benchmark total · all models', report.energy])
  root.append(insightTable(['Scope', 'Mean W', 'Wh', 'Tokens/J'], lines.map(([name, e]) =>
    [name, e?.watts.toFixed(2), e?.wh.toFixed(5), e?.efficiency.toFixed(3)])))
}

let insightRequest = 0

async function loadInsights() {
  const request = ++insightRequest
  const report = state.full.reports[0]
  const picker = $('advisorCategory')
  const filter = $('refusalFilter')
  const root = $('advice')
  const details = $('categoryRanking')
  $('categoryAdvice').hidden = !report
  filter.hidden = true
  if (!report) {
    display(root, 'Complete a benchmark to see recommendations.')
    return
  }
  root.replaceChildren()
  details.replaceChildren()
  try {
    const rankings = await post('/insights', {})
    if (request !== insightRequest) return
    const keys = Object.keys(rankings).filter(Boolean)
    const previous = picker.value
    picker.replaceChildren(...keys.map(k => new Option(k, k)))
    fitSelection(picker)
    const preferred = rankings.C?.count ? 'C' : keys.find(k => rankings[k]?.count)
    picker.value = keys.includes(previous) ? previous : preferred || keys[0]
    const refusals = name => report.scores[name]?.breakdown.Refusals?.refused
    filter.hidden = !Object.keys(report.scores).some(name => refusals(name) != null)
    if (filter.hidden) filter.value = 'all'
    function draw(target, category) {
      const result = rankings[category]
      const rows = result.rows.filter(({ name }) => filter.value === 'all' ||
        (filter.value === 'none' ? refusals(name) === 0 : refusals(name) > 0))
      target.replaceChildren()
      if (!rows.length) {
        target.append(node('p', 'No matching models.'))
        return
      }
      const ranked = result.count > 0
      const legacy = category === 'Refusals' && filter.hidden
      const headers = ['Model', 'Score', 'tok/s', 'CPU', 'Peak RAM', 'Fit / 100']
      const table = insightTable(headers, rows.map((row, i) => {
        const model = node('div', null, 'advisorName')
        const position = node('span', i + 1, 'place')
        position.title = ranked ? 'Ranked by fit' : 'Ranked by score'
        model.append(position, modelLabel(row.name))
        const score = node('div', null, 'advisorScore')
        score.append((100 * row.quality).toFixed(1) + '%')
        if (category === 'Refusals' && !legacy)
          score.append(node('span', 'Refusals: ' + (refusals(row.name) ?? '—')))
        return [model, score, row.speed?.toFixed(2), ranked ? row.cpu.toFixed(1) + '%' : null,
          ranked ? row.ram.toFixed(2) + ' GiB' : null,
          ranked ? node('strong', row.rank.toFixed(1)) : null]
      }))
      for (const cell of table.querySelectorAll('td')) {
        cell.dataset.label = headers[cell.cellIndex]
        if (cell.textContent === '—') cell.classList.add('missingMetric')
      }
      table.classList.add('advisorTable')
      if (ranked) {
        table.classList.add('ranked')
        table.querySelector('th:last-child').title = 'Accuracy 70% · Speed 15% · CPU 7.5% · RAM 7.5%'
      }
      const total = category ? Object.values(report.scores)[0].breakdown[category]?.total :
        Object.values(report.scores)[0].total
      const coverage = ranked && result.count !== total ? result.count + ' / ' + total : total
      const scope = ranked ? (result.scope === 'engine' ? 'Engine metrics' : 'PC metrics') :
        legacy ? 'Historical scores only' : 'Scores only'
      const caption = node('span', coverage + ' questions · ' + scope, 'advisorCaption')
      target.append(caption, table)
    }
    picker.onchange = () => draw(details, picker.value)
    filter.onchange = () => {
      draw(root, '')
      picker.onchange()
    }
    filter.onchange()
  } catch (error) {
    if (request === insightRequest) display(root, error.message)
  }
}
