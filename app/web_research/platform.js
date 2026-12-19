import { element, byId, request, textButton } from './ui.js';

const number = value => typeof value === 'number' && Number.isFinite(value) ? value.toFixed(3) : '—';
const percent = value => typeof value === 'number' && Number.isFinite(value) ? (100 * value).toFixed(2) + '%' : '—';
const money = value => typeof value === 'number' ? new Intl.NumberFormat('zh-TW', { maximumFractionDigits: 0 }).format(value) : '—';
const labels = { queued: '排隊中', running: '執行中', succeeded: '已完成', blocked: '資料或引擎條件不足', failed: '執行失敗', interrupted: '上次執行中斷', cancelled: '已取消' };
const messages = {
  'Association does not establish causality or profitable trading': '相關關係不能證明因果，也不能證明策略能獲利。',
  'Block inference is conditional on the declared stationarity and weak-dependence assumption': '區塊推論依賴已宣告的近似定態與弱依賴假設。',
  'BY adjusts only candidates with valid p-values; untested candidates are not covered': 'BY 僅校正具有有效 p 值的候選；未檢驗候選不在校正涵蓋範圍。',
  'Stationarity and weak dependence have not been confirmed': '尚未確認近似定態與弱依賴假設，僅顯示描述統計。',
  'At least 50 paired observations are required': '推論至少需要 50 組有效配對觀測。',
  'At least 10 complete blocks are required': '推論至少需要 10 個完整區塊。',
  'Adjusted-price provenance and calendar declarations are supplied by the caller': '價格調整與交易日曆來自資料供應者宣告，仍需查核來源與完整性。',
  'Terminal holdings are marked to close; future liquidation costs are not charged': '期末持倉按收盤價計價；未扣除未來平倉成本。',
  'Volatility uses 252 sessions/year; turnover is executed notional / initial cash': '波動以每年 252 個交易日年化；換手為成交金額除以起始資金。',
  'TEST ONLY: fixture data; not investment evidence': 'TEST ONLY：操作測試資料，不能作為投資證據。',
  'Risk-free rate was not supplied': '未提供無風險利率，因此此指標保持未知。',
};
const translated = value => messages[value] ?? String(value).replace('Risk-free rate was not supplied', messages['Risk-free rate was not supplied']);
const stable = object => JSON.stringify(object, (_, value) => value && typeof value === 'object' && !Array.isArray(value)
  ? Object.fromEntries(Object.entries(value).sort(([a], [b]) => a.localeCompare(b))) : value);
const table = (head, rows) => {
  const wrap = element('div', undefined, 'platform-scroll');
  const node = element('table', undefined, 'platform-table');
  const heading = element('tr');
  head.forEach(label => heading.append(element('th', label)));
  const thead = element('thead'); thead.append(heading);
  const body = element('tbody');
  rows.forEach(values => {
    const row = element('tr');
    values.forEach(value => { const cell = element('td'); cell.append(value instanceof Node ? value : document.createTextNode(String(value ?? '—'))); row.append(cell); });
    body.append(row);
  });
  node.append(thead, body); wrap.append(node); return wrap;
};

export function setupPlatform(api) {
  const workspace = byId('workspace');
  const nav = element('nav', undefined, 'platform-nav');
  nav.setAttribute('aria-label', '研究平台導覽');
  const statusbar = element('div', undefined, 'platform-statusbar');
  statusbar.id = 'platform-statusbar';
  const page = element('main', undefined, 'platform-page');
  page.id = 'platform-page'; page.hidden = true;
  page.innerHTML = `
    <section data-platform-panel="data" hidden>
      <div class="platform-steps">01 / DATA</div><div class="platform-heading-row"><h1>讓數據成為研究的起點</h1><button class="button button-primary" id="platform-import">匯入 CSV</button></div>
      <p class="platform-lead">檢查每條數據的來源、頻率與涵蓋期間，再加入同一份研究。歷史快照保留原本的發布限制。</p>
      <div class="platform-panel"><div class="platform-heading-row"><h2>數據目錄</h2><input id="platform-data-search" type="search" placeholder="搜尋數據或來源" aria-label="搜尋數據目錄"></div><div id="platform-data-list"></div></div>
      <div class="platform-panel"><div class="platform-heading-row"><h2>市場環境</h2><button class="button" id="platform-market">讀取本機市場快照</button></div><div id="platform-market-result" class="platform-note">從市場儀表板專案讀取已保存的資料，保留實際來源時間。</div></div>
    </section>
    <section data-platform-panel="research" hidden>
      <div class="platform-steps">02 / HYPOTHESIS → VALIDATION</div><h1>把觀察變成可檢驗的假說</h1>
      <p class="platform-lead">先固定問題、候選期差與時間切分，再查看後續資料的結果。每次保存都建立可重現的版本。</p>
      <div id="platform-active" class="platform-callout platform-note">先在「關係探索」選擇 X 與 Y，再建立研究。</div>
      <div id="platform-stale" class="platform-callout warning platform-note" hidden></div>
      <div class="platform-grid"><div class="platform-panel"><h2>研究設定</h2>
        <form id="platform-recipe" class="platform-form">
          <label>研究名稱<input id="research-name" maxlength="160" required placeholder="例如：產業營收是否領先公司營收"></label>
          <label>機制、預期關係與失效條件<textarea id="research-mechanism" maxlength="2000" required placeholder="寫下為什麼預期 X 影響 Y，以及哪些情況可能讓關係失效。"></textarea></label>
          <div class="platform-fields"><label>預期方向<select id="research-direction"><option value="positive">正向關係</option><option value="negative">反向關係</option></select></label><label>主要比較方法<select id="research-method"><option value="pearson">Pearson · 線性</option><option value="spearman">Spearman · 單調排序</option></select></label></div>
          <label>預先宣告的候選期差（最多 9 個，以逗號分隔）<input id="research-lags" value="0,1,3,6" required></label>
          <div class="platform-fields"><label>訓練資料截至<input id="research-train-end" type="date" required></label><label>最終保留期間開始<input id="research-holdout-start" type="date" required></label></div>
          <div class="platform-fields"><label>每段驗證樣本數<input id="research-fold-size" type="number" value="6" min="2" max="100" required></label><label>最低訓練樣本數<input id="research-min-train" type="number" value="12" min="3" max="5000" required></label></div>
          <details><summary>統計推論設定</summary><div class="platform-form" style="margin-top:12px">
            <label>對資料的假設<select id="research-assumption"><option value="unknown">尚未確認 · 僅描述統計</option><option value="stationary_weak_dependence">我已評估為近似定態、弱依賴</option></select></label>
            <p class="platform-note">區塊推論至少需要 50 個有效期間、10 個區塊。門檻只是工程下限，無法保證假設成立。p 值檢驗獨立性，不能解讀成理論成立機率。</p>
            <div class="platform-fields"><label>區塊長度<input id="research-block-size" type="number" value="5" min="2" max="100"></label><label>重抽樣次數<input id="research-iterations" type="number" value="200" min="100" max="2000"></label></div>
            <label>隨機種子<input id="research-seed" type="number" value="42" min="0" max="2147483647"></label>
          </div></details>
          <div class="platform-actions"><button id="platform-save" class="button button-primary" type="submit">保存研究版本</button><button id="platform-clone" class="button" type="button">另存新研究</button></div>
        </form><p class="platform-note" id="platform-save-status" role="status"></p>
      </div><div><div class="platform-panel"><div class="platform-heading-row"><h2>時序驗證</h2><button id="platform-validate" class="button button-primary platform-run">執行訓練與後續驗證</button></div>
        <p class="platform-note">候選僅依訓練資料選擇；跨越驗證起點的前瞻標籤會排除。資料時間未知時保留描述限制。</p>
        <p id="platform-validation-status" class="platform-progress" role="status"></p><div id="platform-validation-result"><p class="platform-empty">保存研究後即可執行。</p></div>
        <details class="platform-reveal"><summary>最終保留期間</summary><p class="platform-note">揭露會永久記錄。同一批資料另存、改名或修改設定，不能重新宣稱是未見資料；本工具也無法保證你先前未看過原始數據。</p><button id="platform-reveal" class="button platform-run" style="margin-top:12px">我了解，揭露並驗證保留期間</button></details>
      </div><div class="platform-panel"><h2>保存、重現與匯出</h2><p class="platform-note">研究會保存 X/Y 快照、方法、所有候選、來源與輸入雜湊。完整 JSON 包含精確輸入和結果；中文摘要便於記錄研究結論。</p><div class="platform-actions"><button class="button platform-export" data-format="json">下載完整研究 JSON</button><button class="button platform-export" data-format="md">下載中文報告</button><button class="button" id="platform-restore">還原已保存的探索設定</button></div></div></div></div>
    </section>
    <section data-platform-panel="backtest" hidden>
      <div class="platform-steps">03 / STRATEGY → BACKTEST</div><h1>檢查這個規則如何交易</h1><p class="platform-lead">沿用研究的 X 訊號，固定門檻與交易成本。每次收盤決策，最早在下一個合格交易日開盤成交。</p>
      <div class="platform-grid"><div class="platform-panel"><h2>交易資料與規則</h2><p class="platform-note" id="platform-dataset-status">尚未匯入價格資料。現有短期未調整 ETF 快照不足以產生可信總報酬。</p>
        <label class="platform-note" for="platform-dataset-file">匯入含 prices 與 price_metadata 的 JSON</label><input id="platform-dataset-file" class="platform-file" type="file" accept=".json,application/json">
        <details style="margin:14px 0"><summary>資料格式與必要條件</summary><p class="platform-note">prices 每筆包含 date、open、close。price_metadata 包含 instrument、currency、source、price_basis、corporate_actions_complete、calendar_verified、test_only。首版只接受 split_dividend_adjusted 價格基礎。這些是資料供應者的宣告，來源與完整性仍須查核；單純修改欄位不會使資料自動獲得認證。X 訊號由研究快照產生，不能用此檔覆寫。</p><button class="button" id="platform-template">下載格式範本</button></details>
        <form id="platform-strategy" class="platform-form">
          <div class="platform-fields"><label>持有條件<select id="strategy-direction"><option value="above">X 大於門檻時持有</option><option value="below">X 小於門檻時持有</option></select></label><label>固定門檻<input id="strategy-threshold" type="number" step="any" value="0" required></label></div>
          <div class="platform-fields"><label>起始資金<input id="strategy-initial-cash" type="number" min="1" value="1000000" required></label><label>決策頻率<select id="strategy-frequency"><option value="M">每月第一個合格交易日</option><option value="D">每個合格交易日</option></select></label></div>
          <div class="platform-fields"><label>佣金（bps）<input id="strategy-commission-bps" type="number" min="0" max="1000" step="any" value="14.25"></label><label>單邊滑價（bps）<input id="strategy-slippage-bps" type="number" min="0" max="1000" step="any" value="10"></label></div>
          <div class="platform-fields"><label>賣出交易稅（bps，依標的設定）<input id="strategy-tax-bps" type="number" min="0" max="1000" step="any" value="30"></label><label>換匯費用（bps）<input id="strategy-fx-bps" type="number" min="0" max="1000" step="any" value="0"></label></div>
          <div class="platform-fields"><label>訊號最長有效天數<input id="strategy-max-signal-age-days" type="number" min="1" max="366" value="45"></label><label>年化無風險利率（小數，可空白）<input id="strategy-risk-free-rate" type="number" step="any" placeholder="未知"></label></div>
          <p class="platform-note">首版為無槓桿單一標的 long/cash，零現金利息、可分數股。預設台北時間 13:30 收盤。費用預設值只是可編輯假設，須依實際標的確認。</p>
          <button class="button" type="submit">保存這組規則為新研究版本</button>
        </form><div class="platform-actions"><button id="platform-backtest" class="button button-primary platform-run">執行策略回測</button></div>
      </div><div class="platform-panel"><h2>回測結果</h2><p id="platform-backtest-status" class="platform-progress" role="status"></p><div id="platform-backtest-result"><p class="platform-empty">匯入完整資料並保存研究版本後執行。</p></div></div></div>
    </section>
    <section data-platform-panel="history" hidden>
      <div class="platform-steps">04 / RESEARCH LIBRARY</div><div class="platform-heading-row"><h1>累積可追溯的研究</h1><button id="platform-refresh" class="button">重新整理</button></div><p class="platform-lead">保存過的研究與資料快照留在本機，重開網站後仍可恢復。</p>
      <div class="platform-panel" id="platform-history-list"></div><div class="platform-panel"><h2>從操作範例開始</h2><p class="platform-note">載入明確標示 TEST ONLY 的合成序列及價格，親自完成保存、驗證與回測。所有數字由引擎實際計算；此範例只用於操作與工程驗證。</p><div class="platform-actions"><button id="platform-demo" class="button">載入操作範例 · TEST ONLY</button></div></div>
    </section>`;
  workspace.before(nav, statusbar); workspace.after(page);
  const matrix = element('section', undefined, 'card platform-matrix');
  matrix.innerHTML = '<div class="platform-heading-row"><h2>多序列關係矩陣</h2><button id="platform-matrix-run" class="button">比較目前疊圖序列</button></div><p class="platform-note">以同期共同觀測計算 Pearson。每組顯示獨立的樣本數與區間；點選配對回到詳細分析。相關不代表因果。</p><div id="platform-matrix-result"></div>';
  workspace.append(matrix);

  let state, active, datasetId = null, dirty = false, lastCatalogSize = -1, currentView = 'explore', running = false;
  let activeGeneration = 0, saving = false;
  const watches = new Map();
  const call = (action, body = {}) => request('/api/platform/' + action, { body });
  const value = id => byId(id).value;
  const numeric = id => byId(id).valueAsNumber;
  const bind = (id, action) => byId(id).addEventListener('click', async event => {
    const button = event.currentTarget; button.disabled = true;
    try { await action(); } catch (error) { api.notify(error.message); } finally { button.disabled = false; }
  });
  function view(key) {
    currentView = key; workspace.hidden = key !== 'explore'; page.hidden = key === 'explore';
    nav.querySelectorAll('button').forEach(button => button.setAttribute('aria-current', button.dataset.view === key ? 'page' : 'false'));
    page.querySelectorAll('[data-platform-panel]').forEach(panel => panel.hidden = panel.dataset.platformPanel !== key);
    if (key === 'data') renderData();
    if (key === 'history') void refresh().catch(error => api.notify(error.message));
    if (key === 'research') updateActive();
    window.dispatchEvent(new Event('resize'));
  }
  for (const [key, label] of [['data','數據中心'], ['explore','關係探索'], ['research','假說驗證'], ['backtest','策略回測'], ['history','研究紀錄']]) {
    const button = textButton(label); button.id = 'nav-' + key; button.dataset.view = key;
    button.addEventListener('click', () => view(key)); nav.append(button);
  }
  function defaults() {
    const analysis = api.getAnalysis();
    const metadata = api.getCatalog().find(item => item.id === analysis.y);
    if (!metadata || value('research-train-end')) return;
    const first = new Date(metadata.first), last = new Date(metadata.last);
    if (Number.isNaN(+first) || Number.isNaN(+last)) return;
    const at = fraction => new Date(+first + (+last - +first) * fraction).toISOString().slice(0, 10);
    byId('research-train-end').value = at(.60); byId('research-holdout-start').value = at(.83);
  }
  function readRecipe() {
    const strategy = { direction: value('strategy-direction'), threshold: numeric('strategy-threshold'), initial_cash: numeric('strategy-initial-cash'),
      frequency: value('strategy-frequency'), risk_free_rate: value('strategy-risk-free-rate') ? numeric('strategy-risk-free-rate') : null,
      cash_rate: 0, market_timezone: active?.recipe.strategy.market_timezone ?? 'Asia/Taipei', close_time: active?.recipe.strategy.close_time ?? '13:30:00' };
    for (const field of ['commission_bps','slippage_bps','tax_bps','fx_bps','max_signal_age_days']) strategy[field] = numeric('strategy-' + field.replaceAll('_','-'));
    return { name: value('research-name'), mechanism: value('research-mechanism'), expected_direction: value('research-direction'),
      analysis: api.getAnalysis(), settings: api.getSettings(), candidate_lags: value('research-lags').split(/[,，\s]+/).filter(Boolean).map(Number),
      validation: { method: value('research-method'), train_end: value('research-train-end'), holdout_start: value('research-holdout-start'),
        fold_size: numeric('research-fold-size'), min_train: numeric('research-min-train'),
        inference: { assumption: value('research-assumption'), block_size: numeric('research-block-size'), iterations: numeric('research-iterations'), seed: numeric('research-seed') } },
      strategy, execution_data_id: datasetId };
  }
  function fillRecipe(recipe) {
    const fields = { 'research-name':recipe.name, 'research-mechanism':recipe.mechanism, 'research-direction':recipe.expected_direction,
      'research-method':recipe.validation.method, 'research-lags':recipe.candidate_lags.join(','), 'research-train-end':recipe.validation.train_end,
      'research-holdout-start':recipe.validation.holdout_start, 'research-fold-size':recipe.validation.fold_size, 'research-min-train':recipe.validation.min_train };
    for (const [key, val] of Object.entries(recipe.validation.inference)) fields['research-' + key.replaceAll('_','-')] = val;
    for (const [key, val] of Object.entries(recipe.strategy)) if (byId('strategy-' + key.replaceAll('_','-'))) fields['strategy-' + key.replaceAll('_','-')] = val ?? '';
    Object.entries(fields).forEach(([key,val]) => { if (byId(key)) byId(key).value = val; });
    datasetId = recipe.execution_data_id;
    byId('platform-dataset-status').textContent = datasetId ? '已保存的回測資料：' + datasetId.slice(0, 12) + '…' : '尚未匯入價格資料；回測會列出尚缺的資料條件。';
  }
  function updateActive() {
    const analysis = api.getAnalysis(), catalog = api.getCatalog();
    const nameFor = id => catalog.find(row => row.id === id)?.name ?? id;
    const description = nameFor(analysis.x) + ' → ' + nameFor(analysis.y) + ' · ' + analysis.frequency + '頻 · ' + analysis.x_transform + ' / ' + analysis.y_transform;
    byId('platform-active').textContent = (active ? active.name + ' · v' + active.version + '\n' : '') + description;
    const changed = active && stable(analysis) !== stable(active.recipe.analysis);
    const warning = byId('platform-stale'); warning.hidden = !active || (!dirty && !changed);
    warning.textContent = '目前探索或表單已有修改。以下結果屬已保存版本；請保存新版本後執行，或還原已保存設定。';
    page.querySelectorAll('.platform-run').forEach(button => button.disabled = running || watches.size > 0 || !active || dirty || Boolean(changed));
    const testOnly = active?.sources.some(source => source.test_only || source.source?.includes('TEST ONLY'));
    if (testOnly) { const notice = element('strong', '\nTEST ONLY · 此研究使用合成操作資料，不代表市場證據。'); byId('platform-active').append(notice); }
  }
  async function save(clone = false) {
    if(saving)return;
    if (!byId('platform-recipe').reportValidity() || !byId('platform-strategy').reportValidity()) return;
    const submitted=readRecipe(), generation=++activeGeneration;
    saving=true;
    try {
    const result = await call('save', { recipe: submitted, project_id: clone ? null : active?.project_id });
    if(generation!==activeGeneration){await refresh();api.notify('已保存先前送出的研究；目前開啟的研究保持不變。');return;}
    const editedDuringSave=stable(readRecipe())!==stable(submitted);
    active = result.version; dirty = editedDuringSave; resetResults(); byId('platform-save-status').textContent = '已保存 v' + active.version + ' · ' + active.recipe_hash.slice(0, 12) + '…'+(editedDuringSave?'；送出後的修改尚未保存':'');
    updateActive(); await refresh(); api.notify('研究與資料快照已保存');
    } finally {saving=false;}
  }
  async function openVersion(id) {
    const generation=++activeGeneration;
    const result = await call('open', { version_id: id });
    if(generation!==activeGeneration)return;
    active = result.version;
    api.restoreSettings(active.recipe.settings); fillRecipe(active.recipe); dirty = false;
    for (const operation of ['validate','backtest']) {
      const run = result.runs.find(row => row.operation === operation);
      if (run) renderRun(run); else byId('platform-' + (operation === 'validate' ? 'validation' : 'backtest') + '-result').replaceChildren(element('p','此版本尚未執行。','platform-empty'));
      if(run && ['queued','running'].includes(run.status))void watchRun(run).catch(error=>api.notify(error.message));
    }
    updateActive(); view('research');
    if (result.sources_changed) api.notify('目前資料目錄已改變；此研究仍使用已保存的來源快照。');
  }
  async function refresh() {
    state = await request('/api/platform/state');
    statusbar.replaceChildren();
    for (const [key,label] of [['research','研究網站'],['engine','驗證與回測'],['market','市場資料']]) {
      statusbar.append(element('span', label + (state.peers[key].available ? ' · 已連接' : ' · 尚未連接'), 'platform-chip' + (state.peers[key].available ? ' available' : '')));
    }
    const detail = element('details'); const summary = element('summary','本機設定'); detail.append(summary);
    for (const key of ['research','engine','market']) detail.append(element('p',state.peers[key].path,'platform-filename'));
    statusbar.append(detail, element('span',state.versions.length + ' 個研究版本'));
    const library = byId('platform-history-list'); library.replaceChildren();
    if (!state.versions.length) library.append(element('p','還沒有保存的研究。選好 X / Y 後，到假說驗證建立第一份研究。','platform-empty'));
    state.versions.forEach(version => {
      const row = element('div',undefined,'platform-history-item'), info = element('div');
      info.append(element('strong',version.name + ' · v' + version.version), element('p',version.created_at.slice(0,16).replace('T',' ') + ' UTC · ' + (version.revealed_at ? '保留已揭露' : '保留尚未在此流程揭露'),'platform-note'));
      const button = textButton('開啟研究','button'); button.addEventListener('click',()=>void openVersion(version.id).catch(error=>api.notify(error.message)));
      row.append(info,button); library.append(row);
    });
    if (state.market) renderMarket(state.market);
  }
  function renderData() {
    const query = value('platform-data-search').toLowerCase();
    const rows = api.getCatalog().filter(row => [row.name,row.source,row.id].join(' ').toLowerCase().includes(query));
    byId('platform-data-list').replaceChildren(table(['數據 / 來源','頻率 / 單位','有效觀測與期間','操作'],rows.map(row=>{
      const info=element('span',row.name); info.append(element('small',row.source));
      const button=textButton('加入探索','button button-quiet'); button.addEventListener('click',()=>{
        const settings=api.getSettings();
        if (!settings.series.some(item=>item.id===row.id)) settings.series.push({id:row.id,transform:'level'});
        api.restoreSettings(settings); view('explore');
      });
      return [info,row.frequency+' / '+(row.unit||'單位未記錄'),row.count+' 筆\n'+row.first+' — '+row.last,button];
    })));
  }
  function renderMarket(context) {
    const node=byId('platform-market-result'); node.replaceChildren(element('p',context.notice));
    const rows=context.records.map(row=>[row.market,row.regime,number(row.composite_score),row.freshness.is_stale?'來源含過期標記':'供應者未標記過期']);
    node.append(table(['市場','環境','規則分數','原始狀態'],rows));
    const timestamps=context.records.flatMap(row=>row.freshness.sources.map(source=>source.source_timestamp)).filter(Boolean).sort();
    node.append(element('p','來源時間：'+(timestamps[0]??'未知')+' — '+(timestamps.at(-1)??'未知')+'；讀取時間：'+context.captured_at,'platform-note'));
  }
  function notes(node, values, type='warning') {
    if (!values?.length) return;
    const box=element('div',undefined,'platform-callout '+type+' platform-note'); values.forEach(value=>box.append(element('p',translated(value)))); node.append(box);
  }
  function renderValidation(node,result) {
    if (result.descriptive_only) notes(node,['資料時間未完整認證：以下為描述研究，不能視為已通過歷史可得性驗證。']);
    node.append(element('p','訓練內選擇：'+(result.selected_candidate??'沒有合格候選'),'platform-note'));
    node.append(table(['候選','訓練 n','相關係數','調整後 p'],(result.candidates??[]).map(row=>[row.id,row.n,number(row.r),number(row.p_value_by)])));
    const reasons=[...new Set((result.candidates??[]).flatMap(row=>row.inference?.reasons??[]))]; notes(node,reasons);
    if (result.multiple_testing) node.append(element('p','BY 校正：'+result.multiple_testing.tested_count+' 個有效檢驗；'+result.multiple_testing.untested_count+' 個未檢驗候選。校正不會修復失效假設。','platform-note'));
    node.append(element('h3','逐段樣本外驗證'));
    if (result.folds?.length) node.append(table(['驗證起點','選擇','訓練 n','驗證 n','相關'],result.folds.map(row=>[row.origin,row.selected_candidate,row.train_n,row.test_n,number(row.r)])));
    else node.append(element('p','目前日期切分或樣本數不足以建立後續驗證區段。','platform-note'));
    const holdout=result.holdout??{};
    node.append(element('h3','最終保留期間'));
    node.append(element('p',holdout.revealed?'已揭露 · '+holdout.n+' 筆 · r = '+number(holdout.r):'尚未揭露；未用於候選選擇。','platform-note'));
    if (holdout.revealed) notes(node,holdout.inference?.reasons);
  }
  function metric(label,text) { const node=element('div',undefined,'platform-metric'); node.append(element('small',label),element('strong',text)); return node; }
  function renderTrading(node,result) {
    const performance=result.performance??{};
    if (result.price_metadata?.test_only) notes(node,['TEST ONLY · 合成操作資料。以下實算績效只能驗證功能。']);
    const metrics=element('div',undefined,'platform-summary'); metrics.append(metric('成本後總報酬',percent(performance.total_return)),metric('最大回撤',percent(performance.max_drawdown)),metric('成交筆數',performance.trade_count??0),metric('年化波動',percent(performance.annualized_volatility)),metric('Sharpe',number(performance.sharpe)),metric('Sortino',number(performance.sortino)),metric('買入持有總報酬',percent(result.benchmark?.performance?.total_return)),metric('換手',number(performance.turnover))); node.append(metrics);
    const plot=element('div',undefined,'platform-plot'); plot.id='platform-equity'; node.append(plot);
    const curve=result.curves??[], baseline=result.benchmark?.curves??[];
    const trace=(name,rows,key,color)=>({name,x:rows.map(row=>row.date),y:rows.map(row=>row[key]),type:'scatter',mode:'lines',line:{color,width:2}});
    if (globalThis.Plotly && curve.length) void Plotly.newPlot(plot,[trace('成本後',curve,'net_equity','#2448aa'),trace('成本前',curve,'gross_equity','#087f65'),trace('買入持有',baseline,'net_equity','#c96829')],{margin:{t:20,l:70,r:15,b:45},paper_bgcolor:'transparent',plot_bgcolor:'transparent',font:{family:'Microsoft JhengHei, sans-serif',size:11},legend:{orientation:'h',y:1.15},yaxis:{title:'權益'},xaxis:{type:'date'}},{responsive:true,displayModeBar:false});
    const drawdown=element('div',undefined,'platform-plot'); drawdown.style.height='210px'; node.append(drawdown);
    if (globalThis.Plotly && curve.length) void Plotly.newPlot(drawdown,[{...trace('回撤',curve,'drawdown','#9b382a'),fill:'tozeroy'}],{margin:{t:20,l:70,r:15,b:45},paper_bgcolor:'transparent',plot_bgcolor:'transparent',yaxis:{tickformat:'.0%',title:'回撤'},xaxis:{type:'date'}},{responsive:true,displayModeBar:false});
    notes(node,Object.entries(performance.reasons??{}).map(([key,val])=>key+'：'+val));
    node.append(element('h3','成交明細 · '+(result.trades?.length??0)+' 筆'));
    node.append(table(['決策 → 成交','方向','價格 / 股數','費用 / 稅','成交後現金'],(result.trades??[]).slice(0,200).map(row=>[row.decision_date+' → '+row.execution_date,row.side==='buy'?'買進':'賣出',number(row.price)+' / '+number(row.shares),number((row.commission??0)+(row.tax??0)+(row.fx??0)),money(row.cash_after)])));
    node.append(element('p','畫面最多顯示 200 筆成交；完整明細可下載研究 JSON。','platform-note'));
  }
  function renderRun(run) {
    if(!active || run.version_id!==active.id)return;
    const prefix=run.operation==='validate'?'validation':'backtest';
    byId('platform-'+prefix+'-status').textContent=labels[run.status]+' · '+run.updated_at.slice(0,19).replace('T',' ')+' UTC';
    const node=byId('platform-'+prefix+'-result'); node.replaceChildren();
    if (run.error) notes(node,[run.error],'error');
    if (run.response) {
      notes(node,run.response.warnings);
      if (run.status==='blocked') notes(node,run.response.result.reasons);
      else if (run.status==='succeeded') run.operation==='validate'?renderValidation(node,run.response.result):renderTrading(node,run.response.result);
    }
  }
  function resetResults() {
    for(const prefix of ['validation','backtest']) {
      byId('platform-'+prefix+'-status').textContent='';
      byId('platform-'+prefix+'-result').replaceChildren(element('p','此版本尚未執行。','platform-empty'));
    }
  }
  async function runOperation(operation,reveal=false) {
    if(running || watches.size)throw new Error('請等候目前工作完成。');
    if (!active || dirty || stable(api.getAnalysis())!==stable(active.recipe.analysis)) throw new Error('請先保存目前設定，或還原已保存的研究。');
    running=true;updateActive();
    try {
    const result=await call(reveal?'reveal':'run',{version_id:active.id,operation});
    const run=await watchRun(result.run);
    if (reveal) { if(active?.id===run.version_id)active.holdout_revealed=true; await refresh(); }
    return run;
    } finally { running=false;updateActive(); }
  }
  function watchRun(initial) {
    if(watches.has(initial.id))return watches.get(initial.id);
    const pending=(async()=>{
    let run=initial;renderRun(run);
    while (['queued','running'].includes(run.status)) {
      await new Promise(resolve=>setTimeout(resolve,700));
      run=(await call('run-status',{run_id:run.id})).run; renderRun(run);
    }
    return run;
    })().finally(()=>{watches.delete(initial.id);updateActive();});
    watches.set(initial.id,pending);updateActive();return pending;
  }
  async function exportResearch(format) {
    if (!active) throw new Error('請先保存或開啟研究');
    const result=await call('export',{version_id:active.id});
    download('研究_v'+active.version+'.'+format,format==='json'?JSON.stringify(result.data,null,2):result.markdown,format==='json'?'application/json':'text/markdown');
  }
  function download(name,text,type) {
    const url=URL.createObjectURL(new Blob([text],{type:type+';charset=utf-8'}));
    const link=element('a'); link.href=url; link.download=name; document.body.append(link); link.click(); link.remove(); setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  byId('platform-recipe').addEventListener('submit',event=>{event.preventDefault();void save().catch(error=>api.notify(error.message));});
  byId('platform-strategy').addEventListener('submit',event=>{event.preventDefault();void save().catch(error=>api.notify(error.message));});
  for (const id of ['platform-recipe','platform-strategy']) byId(id).addEventListener('input',()=>{dirty=true;updateActive();});
  bind('platform-clone',()=>save(true)); bind('platform-validate',()=>runOperation('validate')); bind('platform-backtest',()=>runOperation('backtest')); bind('platform-reveal',()=>runOperation('validate',true));
  bind('platform-refresh',refresh); bind('platform-import',()=>byId('open-import').click());
  bind('platform-market',async()=>{const result=await call('market');renderMarket(result.market);});
  bind('platform-restore',()=>{if(!active)throw new Error('請先開啟研究');api.restoreSettings(active.recipe.settings);fillRecipe(active.recipe);dirty=false;updateActive();});
  page.querySelectorAll('.platform-export').forEach(button=>button.addEventListener('click',()=>void exportResearch(button.dataset.format).catch(error=>api.notify(error.message))));
  byId('platform-data-search').addEventListener('input',renderData);
  byId('platform-dataset-file').addEventListener('change',async event=>{
    const file=event.target.files[0]; if(!file)return;
    try {if(file.size>10*1024*1024)throw new Error('檔案上限為 10 MB');const result=await call('dataset',{name:file.name,data:JSON.parse(await file.text())});datasetId=result.dataset.id;dirty=true;
      byId('platform-dataset-status').textContent=file.name+' · '+result.dataset.count+' 筆 · '+(result.dataset.metadata.test_only?'TEST ONLY 操作資料':'供應者提供的資料，請查核宣告')+'；請保存研究新版本。';updateActive();
    }catch(error){api.notify(error.message);}
  });
  bind('platform-template',()=>download('回測資料格式.json',JSON.stringify({prices:[{date:'2024-01-02',open:100,close:101}],price_metadata:{instrument:'請填寫標的',currency:'TWD',source:'請填寫可查核的來源',price_basis:'raw',corporate_actions_complete:false,calendar_verified:false,test_only:false}},null,2),'application/json'));
  bind('platform-demo',async()=>{
    const generation=++activeGeneration;
    const result=await call('demo'); await api.reloadCatalog();if(generation!==activeGeneration)return; api.restoreSettings(result.recipe.settings); fillRecipe(result.recipe); active=null; dirty=true; resetResults();view('research'); updateActive(); api.notify('已載入 TEST ONLY 操作範例，保存後即可執行。');
  });
  bind('platform-matrix-run',async()=>{
    const settings=api.getSettings();const result=await call('matrix',{series:settings.series,frequency:settings.frequency,aggregation:settings.aggregation,start:settings.start||null,end:settings.end||null});
    const map=new Map(result.cells.flatMap(cell=>[[cell.x+'|'+cell.y,cell],[cell.y+'|'+cell.x,cell]]));
    const rows=result.series.map(left=>[left.name,...result.series.map(right=>{
      if(left.id===right.id)return '自身';const cell=map.get(left.id+'|'+right.id),button=textButton(number(cell.pearson),'');
      button.style.background=cell.pearson==null?'#f0f0ec':cell.pearson>=0?'rgba(8,127,101,'+(.08+Math.abs(cell.pearson)*.25)+')':'rgba(201,104,41,'+(.08+Math.abs(cell.pearson)*.25)+')';
      const info=element('span');info.append(button,element('small','n = '+cell.n+' · '+(cell.first??'—')+' — '+(cell.last??'—')));
      button.addEventListener('click',()=>api.restoreSettings({...api.getSettings(),x:left.id,y:right.id,lag:0}));return info;
    })]);byId('platform-matrix-result').replaceChildren(table(['同期 Pearson',...result.series.map(row=>row.name)],rows));
  });
  void refresh().catch(error=>api.notify(error.message)); view('explore');
  setInterval(()=>{defaults();updateActive();const count=api.getCatalog().length;if(count!==lastCatalogSize){lastCatalogSize=count;if(currentView==='data')renderData();}},1000);
}
