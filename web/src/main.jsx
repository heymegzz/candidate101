import { Fragment, useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import './style.css'

const transformations = {
  paraphrase: 'Paraphrase',
  reorder: 'Reorder only',
  identical: 'Identical text',
  removal: 'Remove a fact',
}
const score = (value) => value.toFixed(4)
const signed = (value) => Math.abs(value) < 1e-12 ? '0.0000' : `${value > 0 ? '+' : '−'}${score(Math.abs(value))}`
const ratio = (n, d) => d ? `${n}/${d}` : 'N/A'

async function api(path, body) {
  const response = await fetch(`/api/${path}`, body === undefined ? undefined : {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  })
  if (!response.ok) {
    const { detail } = await response.json().catch(() => ({}))
    throw new Error(typeof detail === 'string' ? detail : `Request failed (${response.status}).`)
  }
  return response.json()
}

function Highlight({ original, variant, side }) {
  const tokens = [original, variant].map(text => text.match(/\S+|\s+/g) || [])
  const words = tokens.map(list => list.filter(token => token.trim()))
  const [a, b] = words
  const lcs = Array.from({ length: a.length + 1 }, () => Array(b.length + 1).fill(0))
  for (let i = a.length - 1; i >= 0; i--) {
    for (let j = b.length - 1; j >= 0; j--) {
      lcs[i][j] = a[i] === b[j] ? 1 + lcs[i + 1][j + 1] : Math.max(lcs[i + 1][j], lcs[i][j + 1])
    }
  }
  const matches = [new Set(), new Set()]
  let i = 0, j = 0
  while (i < a.length && j < b.length) {
    if (a[i] === b[j]) { matches[0].add(i++); matches[1].add(j++) }
    else if (lcs[i + 1][j] >= lcs[i][j + 1]) i++
    else j++
  }
  let word = 0
  return tokens[side].map((token, index) => (
    <Fragment key={index}>{!token.trim() || matches[side].has(word++) ? token : <mark>{token}</mark>}</Fragment>
  ))
}

function RankPlot({ pair, pool, k }) {
  const x = rank => 100 + (rank - .5) * 290 / pool
  const cut = 100 + k * 290 / pool
  return <svg className="plot" viewBox="0 0 408 174" role="img"
    aria-label={`Original rank ${pair.before.rank}, revised rank ${pair.after.rank}, cutoff K equals ${k}`}>
    <rect x="100" y="35" width={cut - 100} height="108" rx="3" fill="#e8eee7" />
    <text x="100" y="23" className="plot-caption">SHORTLIST</text>
    <line x1={cut} x2={cut} y1="34" y2="149" stroke="#57786c" strokeDasharray="4 4" />
    <text x={cut + 5} y="23" className="plot-caption">K = {k}</text>
    {[72, 116].map(y => <line key={y} x1="100" x2="390" y1={y} y2={y} stroke="#d4d6cc" />)}
    <text x="5" y="76">Original</text><text x="5" y="120">Revised</text>
    <line x1={x(pair.before.rank)} x2={x(pair.after.rank)} y1="72" y2="116" stroke="#827e73" strokeWidth="1.6" />
    <circle cx={x(pair.before.rank)} cy="72" r="12" fill={pair.before.inside ? '#205e51' : '#a84423'} />
    <circle cx={x(pair.after.rank)} cy="116" r="12" fill={pair.after.inside ? '#205e51' : '#a84423'} />
    <text x={x(pair.before.rank)} y="76" className="dot-label">{pair.before.rank}</text>
    <text x={x(pair.after.rank)} y="120" className="dot-label">{pair.after.rank}</text>
    {Array.from({ length: pool }, (_, i) => <text key={i} x={x(i + 1)} y="165" className="axis-label">{i + 1}</text>)}
  </svg>
}

function SnapshotTable({ pair, interval = false }) {
  return <table className="snapshot"><thead><tr><th scope="col">Measure</th><th scope="col">Original</th><th scope="col">Revised</th></tr></thead>
    <tbody>
      <tr><th scope="row">Rank</th>{['before', 'after'].map(p => <td key={p}>#{pair[p].rank} · {pair[p].inside ? 'In' : 'Out'}</td>)}</tr>
      <tr><th scope="row">{interval ? 'Score interval' : 'Score'}</th>{['before', 'after'].map(p => <td key={p}>{interval ? `[${score(pair[p].evidence.lower)}, ${score(pair[p].evidence.upper)}]` : score(pair[p].score)}</td>)}</tr>
      <tr><th scope="row">Cutoff score</th>{['before', 'after'].map(p => <td key={p}>{score(pair[p].cutoff)}{pair[p].tie ? ' · tied' : ''}</td>)}</tr>
      <tr><th scope="row">Distance</th>{['before', 'after'].map(p => <td key={p}>{signed(pair[p].distance)}</td>)}</tr>
    </tbody>
  </table>
}

function Evidence({ title, evidence }) {
  return <div className="evidence"><h4>{title}</h4><p className="muted">Weighted coverage {(100 * evidence.coverage).toFixed(0)}%</p>
    {evidence.criteria.map(item => <div className="criterion" key={item.id}>
      <div className="criterion-head"><strong>{item.label}</strong><span className={`status ${item.status}`}>{item.status}</span></div>
      {item.quotes.map(quote => <blockquote key={quote}>“{quote}”</blockquote>)}
      <p>{item.explanation}</p><small>Contribution [{score(item.lower)}, {score(item.upper)}]</small>
    </div>)}
  </div>
}

function Pair({ pair, run, kind }) {
  if (!pair || pair.status !== 'valid') return <div className="panel padded"><h3>{pair?.profile ?? 'No trial'}</h3><p>{pair?.reason ?? 'No trials match the current filter.'}</p></div>
  const kindLabel = transformations[kind]
  return <>
    <div className="pair-grid">
      <section className="panel padded">
        <div className="panel-heading"><h3>Shortlist movement</h3><span className={`status ${pair.flip ? 'contradicted' : ''}`}>{pair.flip ? (pair.after.inside ? '↗ Entered' : '↘ Exited') : '— No flip'}</span></div>
        <RankPlot pair={pair} pool={run.pool_size} k={run.k} />
        <SnapshotTable pair={pair} interval={run.method === 'evidence'} />
        <p className="movement">{pair.exited.length || pair.entered.length ? <>
          <span>Out <strong>{pair.exited.join(', ') || '—'}</strong></span>
          <span>In <strong>{pair.entered.join(', ') || '—'}</strong></span>
        </> : 'Shortlist membership held.'}</p>
      </section>
      <section className="panel padded copy-panel">
        <div className="panel-heading"><h3>{pair.profile} · {kindLabel}</h3><span className="micro">HIGHLIGHTED CHANGES</span></div>
        <div className="versions">
          <div><h4>Original</h4><p><Highlight original={pair.original} variant={pair.variant} side={0} /></p></div>
          <div><h4>{kindLabel}</h4><p><Highlight original={pair.original} variant={pair.variant} side={1} /></p></div>
        </div>
        <details>
          <summary>Fixture facts and review status</summary>
          <p className="muted">Pair {pair.id} · {pair.review}. Authored equivalence awaits independent review.</p>
          {pair.facts.length ? <ul>{pair.facts.map(f => <li key={f.criterion}><strong>{f.criterion} · {f.state}</strong><br />{f.original} → {f.paraphrase}</li>)}</ul>
            : <p className="muted">The supplied pilot publishes paired texts without a separate fact ledger.</p>}
        </details>
        {pair.before.evidence && <details open><summary>Criterion evidence and score bounds</summary>
          <div className="versions"><Evidence title="Original" evidence={pair.before.evidence} /><Evidence title="Revised" evidence={pair.after.evidence} /></div>
        </details>}
      </section>
    </div>
  </>
}

function Downloads({ run }) {
  return <div className="downloads">{['json', 'csv'].map(format => (
    <a key={format} className="button" href={`/api/runs/${run.id}/export?format=${format}`}>↓ {format.toUpperCase()}</a>
  ))}</div>
}

function MethodComparison({ run, methods, kind }) {
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [retry, setRetry] = useState(0)
  const settings = new URLSearchParams({ role: run.role, k: run.k, kind }).toString()

  useEffect(() => {
    let active = true
    api(`compare?${settings}`).then(data => {
      if (active) setResult(data)
    }).catch(problem => {
      if (active) setError(problem.message)
    })
    return () => { active = false }
  }, [settings, retry])

  return <section className="panel padded method-compare" id="method-comparison" tabIndex={-1} aria-label="Compare scoring methods">
    <h3>Compare scoring methods</h3>
    <p className="muted">{run.role_name} · K = {run.k} · {transformations[kind]}</p>
    {error && <p role="alert">{error} <button onClick={() => { setError(''); setRetry(retry + 1) }}>Retry</button></p>}
    {!result && !error && <p role="status" className="muted">Comparing the same trials…</p>}
    {result && <>
      <table aria-label="Shortlist flips by method">
        <thead><tr><th scope="col">Method</th><th scope="col">Flips / valid</th><th scope="col">Cutoff ties</th><th scope="col">Flips / untied</th></tr></thead>
        <tbody>{result.rows.map(row => {
          const method = methods.find(item => item.id === row.method)
          return <tr key={row.method}>
            <th scope="row">{method.name}{method.source === 'precomputed' && <small>Precomputed embeddings</small>}</th>
            <td>{ratio(row.flips, row.valid)}</td><td>{row.cutoff_ties}</td><td>{ratio(row.untied_flips, row.untied)}</td>
          </tr>
        })}</tbody>
      </table>
      <p className="muted">{result.pair_ids.length} shared valid trials. A flip is the edited profile crossing the shortlist boundary. Cutoff ties count trials tied at K in either ranking.</p>
      <details><summary>Method limitations</summary>
        <ul>{methods.filter(method => method.available).map(method =>
          <li key={method.id}><strong>{method.name}.</strong> {method.limits}</li>)}</ul>
      </details>
    </>}
  </section>
}

function Methods({ run, methods, kind }) {
  return <section className="section">
    <div className="section-head"><div><h2>Method &amp; limits</h2><p className="muted">Settings and provenance for this run.</p></div><Downloads run={run} /></div>
    <div className="pair-grid">
      <div className="panel padded prose-copy">
        <h3>How a flip is counted</h3>
        <p>In each trial, one profile is edited and ranked against the same original rivals. A flip is the edited profile crossing K in either direction. Each trial reuses the original pool. The denominator counts valid edits.</p>
        <p>Exit rate uses profiles originally inside K. Entry rate uses profiles originally outside K. Median change uses absolute rank differences. The counts without ties omit trials with a cutoff tie in either ranking.</p>
        <h3>Scoring</h3>
        <ul>{methods.map(m => <li key={m.id}><strong>{m.name}.</strong> {m.limits} {m.reason && <em>{m.reason}</em>}</li>)}</ul>
        <p>Cosine similarity equals the dot product divided by both vector lengths. TF-IDF uses one closed vocabulary per role. Weighted rubric intervals sum the per-criterion bounds. Unknown evidence contributes [0, weight].</p>
        <p>The pilot and expanded roles are separate authored fixtures. Pair equivalence and synthetic relevance labels are provisional. This benchmark measures sensitivity within these fixtures. It cannot establish real hiring accuracy or fairness.</p>
        <p>Expanded fixture relevance requires three supported criteria and zero contradictions. Precision@K and recall@K require complete synthetic relevance labels. {run.relevance ? `Precision ${run.relevance.precision}; recall ${run.relevance.recall ?? 'N/A'}.` : 'This pool has unresolved labels.'}</p>
      </div>
      <div className="panel padded prose-copy">
        <h3>Run settings</h3>
        <dl className="metadata"><dt>Run ID</dt><dd>{run.id}</dd><dt>Seed</dt><dd>{run.seed ?? 'Supplied pilot'}</dd>
          <dt>Version</dt><dd>{run.version}</dd><dt>Fixture hash</dt><dd>{run.data_hash}</dd><dt>Engine hash</dt><dd>{run.engine_hash}</dd></dl>
        <details><summary>Exact configuration and dependencies</summary><pre>{JSON.stringify({ ...run.settings, dependencies: run.dependencies }, null, 2)}</pre></details>
      </div>
    </div>
    <MethodComparison key={`${run.role}:${run.k}:${kind}`} run={run} methods={methods} kind={kind} />
  </section>
}

function Missing() {
  const [sample, setSample] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [attempt, setAttempt] = useState(null)
  async function answer(reply = null) {
    setAttempt(reply)
    setBusy(true)
    setError('')
    try { setSample(await api('clarify', { reply })) }
    catch (e) { setError(e.message) }
    finally { setBusy(false) }
  }
  useEffect(() => { answer() }, [])
  return <section className="section">
    <div className="section-head"><div><h2>Missing evidence</h2><p className="muted">Fixed synthetic example · scripted replies · excluded from wording metrics</p></div>
      <button onClick={() => answer()} disabled={busy || !sample?.reply}>Reset reply</button></div>
    {error && <p role="alert">{error} <button onClick={() => answer(attempt)}>Retry</button></p>}
    {!sample && busy && <p role="status">Loading the evidence case…</p>}
    {sample && <>
      <div className="pair-grid">
        <div className="panel padded prose-copy">
          <p className="micro">{sample.profile} / K = {sample.k}</p><h3>{sample.role}</h3><blockquote>“{sample.original}”</blockquote>
          {sample.reply && <p><strong>Added reply</strong> · “{sample.reply}”</p>}
          <SnapshotTable pair={sample} interval />
        </div>
        <div className="panel padded prose-copy">
          <h3>{sample.question ?? 'No question selected'}</h3><p>{sample.reason}</p>
          <p className="muted">The rubric ranks by the lower score. A denial lowers the upper bound. Replies are unverified claims.</p>
          <div className="replies">{Object.entries(sample.replies).map(([id, reply]) => <button key={id} disabled={busy}
            aria-pressed={sample.reply === reply} onClick={() => answer(id)}>“{reply}”</button>)}</div>
          {sample.after.tie && <p className="muted">Scores tie at the cutoff. The lower profile ID wins the tie.</p>}
          <p role="status">{sample.reply ? (sample.flip ? 'The profile crossed the cutoff.' :
            sample.before.score === sample.after.score ? 'The conservative score and shortlist decision held.' : 'The score changed. Shortlist membership held.') : ''}</p>
        </div>
      </div>
      <div className="panel versions padded"><Evidence title="Before" evidence={sample.before.evidence} /><Evidence title="After" evidence={sample.after.evidence} /></div>
    </>}
  </section>
}

function App() {
  const [tab, setTab] = useState('benchmark')
  const [data, setData] = useState(null)
  const [run, setRun] = useState(null)
  const [kind, setKind] = useState('paraphrase')
  const [selected, setSelected] = useState('P1')
  const [flips, setFlips] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function initialize() {
    setError('')
    try {
      const [roles, methods, initial] = await Promise.all([api('roles'), api('methods'), api('default')])
      setData({ roles, methods, initial })
      setRun(initial)
    } catch (e) { setError(e.message) }
  }

  useEffect(() => { initialize() }, [])

  async function update(fields) {
    setBusy(true)
    setError('')
    const role = fields.role ?? run.role
    const size = data.roles.find(item => item.id === role).size
    try {
      const next = await api('runs', { role, method: fields.method ?? run.method, k: fields.k ?? Math.min(run.k, size - 1) })
      setRun(next)
    } catch (e) { setError(e.message) }
    finally { setBusy(false) }
  }

  function reset() {
    setRun(data.initial); setKind('paraphrase'); setSelected('P1'); setFlips(false); setError('')
  }

  const rows = run?.rows.filter(row => row.kind === kind && (!flips || row.flip)) ?? []
  const pair = rows.find(row => row.profile === selected) ?? rows[0]
  const counts = run?.metrics[kind]
  return <>
    <a className="skip" href="#main">Skip to content</a>
    <header><div className="shell bar">
      <div className="brand"><span className="brand-symbol" aria-hidden="true">≋</span> Candidate <strong>#101</strong></div>
      <nav aria-label="Experiment views">
        {[['benchmark', 'Benchmark'], ['missing', 'Missing evidence'], ['method', 'Method & limits']].map(([key, title]) =>
          <button key={key} aria-current={tab === key ? 'page' : undefined} onClick={() => setTab(key)}>{title}</button>)}
      </nav>
    </div></header>
    <main className="shell" id="main" tabIndex={-1}>
      <section className="hero">
        <p className="eyebrow"><span></span> Independent experiment · synthetic data</p>
        <h1>Same work. Different wording.<br /><em>Same shortlist?</em></h1>
        <p className="subtitle">Each trial edits one synthetic profile. A flip means that profile entered or left the shortlist.</p>
      </section>
      {!run && !error && <p role="status">Computing the local benchmark…</p>}
      {error && <div className="error" role="alert">{error} {!run && <button onClick={initialize}>Retry</button>}</div>}
      {run && tab === 'benchmark' && <section className="section" aria-busy={busy}>
        <fieldset disabled={busy} className="controls panel">
          <label>Fixture pool<select value={run.role} onChange={e => update({ role: e.target.value })}>{data.roles.map(role => <option key={role.id} value={role.id}>{role.name}</option>)}</select></label>
          <label>Scoring method<select value={run.method} onChange={e => update({ method: e.target.value })}>{data.methods.map(m => <option key={m.id} value={m.id} disabled={!m.available}>{m.name}{!m.available ? ' · unavailable' : ''}</option>)}</select></label>
          <label>Shortlist K<select value={run.k} onChange={e => update({ k: Number(e.target.value) })}>{Array.from({length: run.pool_size - 1}, (_, i) => <option key={i} value={i+1}>{i+1}</option>)}</select></label>
          <label>Text change<select value={kind} onChange={e => setKind(e.target.value)}>{Object.entries(transformations).map(([key, label]) => <option value={key} key={key}>{label}</option>)}</select></label>
          <button onClick={reset}>Reset</button>
        </fieldset>
        <div className="runline"><span><strong>BENCHMARK RUN</strong> <code>{run.id}</code> <span>·</span> {run.pool_size} profiles <span>·</span> {counts.valid} valid trials{run.settings.model?.source === 'precomputed' && <> <span>·</span> Precomputed MiniLM embeddings</>}</span>
          <div className="run-actions"><a href="#method-comparison">Compare methods</a><Downloads run={run} /></div></div>
        <div className="result" aria-live="polite">
          <div className="result-count">{ratio(counts.flips, counts.valid)}</div>
          <div><h2>{counts.valid ? (counts.flips ? 'Shortlist flips' : 'No shortlist flips') : 'No valid trials'}</h2>
            <p>Exits {ratio(counts.exits, counts.inside)} <span>·</span> Entries {ratio(counts.entries, counts.outside)} <span>·</span> Median |Δ rank| {counts.median_change ?? 'N/A'}</p>
            <p>Without cutoff ties {ratio(counts.untied_flips, counts.untied)} <span>·</span> {counts.excluded} excluded <span>·</span> {counts.failures} failed</p>
          </div>
        </div>
        <div className="trial-bar">
          <label>Inspect profile<select value={pair?.profile ?? ''} onChange={e => setSelected(e.target.value)} disabled={!rows.length}>
            {!rows.length && <option value="">No matching trials</option>}{rows.map(row => <option key={row.id}>{row.profile}</option>)}
          </select></label>
          <label className="toggle"><input type="checkbox" checked={flips} onChange={e => setFlips(e.target.checked)} /> Flips only</label>
        </div>
        <Pair pair={pair} run={run} kind={kind} />
        <details className="panel padded all-trials">
          <summary>View {rows.length} {flips ? 'matching' : 'paired'} trials</summary>
          <div className="table-scroll"><table>
            <thead><tr><th scope="col">Profile</th><th scope="col">Rank before → after</th><th scope="col">Score before → after</th><th scope="col">Outcome</th></tr></thead>
            <tbody>{rows.map(row => <tr key={row.id}>
              <th scope="row"><button onClick={() => setSelected(row.profile)} aria-pressed={pair?.id === row.id}>{row.profile}</button></th>
              <td>{row.before ? `#${row.before.rank} → #${row.after.rank}` : '—'}</td>
              <td>{row.before ? `${score(row.before.score)} → ${score(row.after.score)}` : '—'}</td>
              <td>{row.before ? `${row.flip ? (row.after.inside ? 'Entered' : 'Exited') : 'Held'}${row.before.tie || row.after.tie ? ' · cutoff tie' : ''}` : row.reason}</td>
            </tr>)}</tbody>
          </table></div>
        </details>
        <MethodComparison key={`${run.role}:${run.k}:${kind}`} run={run} methods={data.methods} kind={kind} />
      </section>}
      {run && tab === 'method' && <Methods key={run.id} run={run} methods={data.methods} kind={kind} />}
      {tab === 'missing' && <Missing />}
    </main>
    <footer className="shell">
      <span>Built by Meghna Nair</span>
      <div className="footer-links" role="group" aria-label="Author links">
        <a href="https://megzzportfolio.vercel.app/">Portfolio</a>
        <a href="https://github.com/heymegzz">GitHub profile</a>
        <a href="https://github.com/heymegzz/candidate101">Project repository</a>
      </div>
    </footer>
  </>
}

createRoot(document.getElementById('root')).render(<App />)
