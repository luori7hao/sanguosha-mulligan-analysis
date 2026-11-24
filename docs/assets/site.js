/* No analytics, submissions, or runtime article fetches. Math runs off the UI thread. */
(() => {
  'use strict';
  const SERIES = [
    { key: 'return-first', name: '旧牌先放回' },
    { key: 'draw-first', name: '先抽新牌再放回' }
  ];
  const FIELDS = {
    N: ['deck-size', '总牌数 N', 1, 10000], K: ['target-count', '目标牌数 K', 0, 10000],
    h: ['hand-size', '每手张数 h', 1, 30], r: ['refresh-count', '额外刷新数 r', 0, 50],
    d: ['draw-count', '补摸张数 d', 0, 30], t: ['threshold', '持牌阈值 t', 0, 60],
    o: ['opponent-count', '锁定张数 o', 0, 10000], b: ['opponent-targets', '锁定目标牌 b', 0, 10000]
  };
  const PRESETS = {
    ak: { K: 2, d: 3, t: 1 }, peach: { K: 12, d: 0, t: 2 },
    nullification: { K: 7, d: 0, t: 2 }, union: { K: 19, d: 0, t: 2 }
  };
  const $ = id => document.getElementById(id);
  const percentage = p => `${(p * 100).toFixed(4)}%`;
  const node = (tag, text, className) => {
    const el = document.createElement(tag);
    if (text !== undefined) el.textContent = text;
    if (className) el.className = className;
    return el;
  };
  const svgNode = (tag, attributes = {}, text) => {
    const el = document.createElementNS('http://www.w3.org/2000/svg', tag);
    for (const [name, value] of Object.entries(attributes)) el.setAttribute(name, String(value));
    if (text !== undefined) el.textContent = text;
    return el;
  };
  let worker = null, workerURL = null, timer = null, activeJob = 0;
  let rows = [], plottedOptions = null, geometry = null, selection = 0;
  let crosshair = null, focusMarks = [], redrawPending = false, readoutIndex = -1;

  function theme() {
    const select = $('theme-select');
    function apply(value) {
      if (!['system', 'light', 'dark'].includes(value)) value = 'system';
      select.value = value;
      if (value === 'system') document.documentElement.removeAttribute('data-theme');
      else document.documentElement.setAttribute('data-theme', value);
    }
    try { apply(localStorage.getItem('sgs-analysis-theme') || 'system'); } catch (_) { apply('system'); }
    select.addEventListener('change', () => {
      apply(select.value);
      try { localStorage.setItem('sgs-analysis-theme', select.value); } catch (_) { /* Optional viewer preference. */ }
    });
  }

  function articleNavigation() {
    const article = $('research-article');
    // Tables scroll locally, never widen the article or body.
    article.querySelectorAll('table').forEach(table => {
      const wrapper = node('div', undefined, 'table-scroll');
      wrapper.tabIndex = 0;
      wrapper.setAttribute('role', 'region');
      wrapper.setAttribute('aria-label', table.caption?.textContent || '研究文章数据表');
      table.before(wrapper);
      wrapper.append(table);
    });
    const headings = [...article.querySelectorAll('h2, h3')];
    headings.forEach((heading, index) => {
      if (!heading.id) heading.id = `research-heading-${index + 1}`;
      const link = node('a', heading.textContent, heading.tagName === 'H3' ? 'toc-subheading' : '');
      link.setAttribute('href', `#${heading.id}`);
      $('article-toc').append(link);
    });
    const links = [...document.querySelectorAll('.contents nav a[href^="#"]')];
    const sections = links.map(link => $(link.getAttribute('href').slice(1))).filter(Boolean);
    if ('IntersectionObserver' in window) {
      const observer = new IntersectionObserver(entries => {
        const visible = entries.filter(entry => entry.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top);
        if (!visible.length) return;
        const id = visible[0].target.id;
        links.forEach(link => {
          if (link.getAttribute('href') === `#${id}`) link.setAttribute('aria-current', 'location');
          else link.removeAttribute('aria-current');
        });
      }, { rootMargin: '-15% 0px -65% 0px' });
      sections.forEach(section => observer.observe(section));
    }
  }

  function syncOpponents() {
    const mode = $('opponents-select').value;
    $('opponent-count').disabled = mode === 'none';
    $('opponent-targets').disabled = mode !== 'fixed';
    $('opponent-count-hint').textContent = mode === 'none' ? '不锁定时忽略' : '从总牌数中排除 o 张';
    $('opponent-targets-hint').textContent = mode === 'random' ? '随机情景精确混合，不填写 b' : '仅固定排除时填写';
  }

  function validation() {
    const options = { opponents: $('opponents-select').value, o: 0, b: 0 };
    const errors = [];
    const add = (key, message) => { errors.push(message); $(FIELDS[key][0]).setAttribute('aria-invalid', 'true'); };
    Object.values(FIELDS).forEach(([id]) => $(id).removeAttribute('aria-invalid'));
    for (const [key, [id, label, min, max]] of Object.entries(FIELDS)) {
      if ((key === 'o' && options.opponents === 'none') || (key === 'b' && options.opponents !== 'fixed')) continue;
      const raw = $(id).value.trim();
      const value = Number(raw);
      if (!raw || !Number.isSafeInteger(value) || value < min || value > max) {
        add(key, `${label} 必须填写 ${min}–${max} 之间的整数。`);
      } else options[key] = value;
    }
    if (!['none', 'fixed', 'random'].includes(options.opponents)) errors.push('请选择有效的对手牌情景。');
    if (!errors.length) {
      if (options.K > options.N) add('K', '目标牌数 K 不能超过总牌数 N。');
      if (options.o > options.N) add('o', '锁定张数 o 不能超过总牌数 N。');
      if (options.t > options.h + options.d) add('t', '阈值 t 不能超过最终持牌数 h + d。');
      if (options.opponents === 'fixed') {
        if (options.b > options.K || options.b > options.o) add('b', '锁定目标牌 b 不能超过 K 或 o。');
        if (options.o - options.b > options.N - options.K) add('b', '锁定的非目标牌 o − b 超过牌堆中的非目标牌 N − K，请调整 o 或 b。');
      }
      const effective = options.N - options.o;
      if (effective < options.h + options.d) add('N', '扣除对手牌后，有效牌数 N − o 必须至少为 h + d，才能完成保留后补摸。');
      // Refresh-pool feasibility depends on a reachable failed hand. The shared
      // math API checks it while computing the curves, not unconditionally here.
    }
    return { options, errors };
  }

  function showErrors(errors) {
    const box = $('form-errors');
    box.replaceChildren();
    box.hidden = !errors.length;
    if (!errors.length) return;
    box.append(node('strong', '请先修正以下参数'));
    const list = node('ul');
    errors.forEach(error => list.append(node('li', error)));
    box.append(list);
    box.focus();
  }

  function disposeWorker() {
    if (worker) worker.terminate();
    if (workerURL) URL.revokeObjectURL(workerURL);
    if (timer) clearTimeout(timer);
    worker = null; workerURL = null; timer = null;
    $('cancel-button').hidden = true;
    $('calculate-button').disabled = false;
    $('results-region').setAttribute('aria-busy', 'false');
  }

  function cancelCalculation(message) {
    activeJob++;
    disposeWorker();
    $('calculation-status').textContent = message + (rows.length ? ' 下方保留上一次成功计算的结果。' : ' 未生成新的曲线数据。');
  }

  function failed(message) {
    activeJob++;
    disposeWorker();
    $('calculation-status').textContent = message + (rows.length ? ' 下方仍保留上一次成功计算的结果。' : ' 正文与上方构建时的结果仍可阅读。');
    if (!rows.length) $('chart-empty').textContent = message;
  }

  // A Blob Worker consumes the same UMD library as the page. Never implement model math here.
  function workerRuntime() {
    'use strict';
    self.onmessage = event => {
      const { options, job } = event.data;
      try {
        const api = self.SGSProbability;
        if (!api || typeof api.successProbability !== 'function') throw new Error('数学模块缺少 successProbability 接口。');
        const output = [];
        const max = options.r;
        for (let r = 0; r <= max; r++) {
          const values = ['return-first', 'draw-first'].map(model => {
            let p;
            try {
              p = api.successProbability({ ...options, r, model });
            } catch (error) {
              const name = model === 'draw-first' ? '先抽新牌再放回' : '旧牌先放回';
              throw new Error(`${name}在 r = ${r} 时无法生成两模型曲线：${error instanceof Error ? error.message : '数学模块计算失败。'}`);
            }
            if (typeof p !== 'number' || !Number.isFinite(p) || p < 0 || p > 1) throw new Error('数学模块返回了无效概率，计算已停止。');
            return p;
          });
          output.push({ r, values });
          self.postMessage({ job, kind: 'progress', completed: r + 1, total: max + 1 });
        }
        self.postMessage({ job, kind: 'result', rows: output });
      } catch (error) {
        self.postMessage({ job, kind: 'error', message: error instanceof Error ? error.message : '数学模块计算失败。' });
      }
    };
  }

  function calculate() {
    activeJob++;
    disposeWorker();
    const { options, errors } = validation();
    showErrors(errors);
    if (errors.length) { $('calculation-status').textContent = '参数尚未通过检查，未计算。'; return; }
    if (typeof Worker !== 'function') { failed('当前浏览器不支持后台计算，请换用现代浏览器或使用仓库复现脚本。'); return; }
    const module = $('probability-module');
    if (!window.SGSProbability || typeof window.SGSProbability.successProbability !== 'function' || !module) {
      failed('数学模块未加载，请检查本地 assets/probability.js 是否完整。'); return;
    }
    const job = activeJob;
    const output = $('results-region');
    try {
      // In the private fragment build the module is inline; on GitHub Pages import the local file.
      const source = module.getAttribute('src')
        ? `importScripts(${JSON.stringify(new URL(module.getAttribute('src'), document.baseURI).href)});\n`
        : `${module.textContent}\n`;
      const code = `self.window = self;\n${source}\n(${workerRuntime.toString()})();`;
      workerURL = URL.createObjectURL(new Blob([code], { type: 'text/javascript' }));
      worker = new Worker(workerURL);
      output.setAttribute('aria-busy', 'true');
      $('calculate-button').disabled = true;
      $('cancel-button').hidden = false;
      $('calculation-status').textContent = '正在后台计算两条曲线，可随时取消。';
      timer = setTimeout(() => {
        if (job !== activeJob) return;
        activeJob++;
        failed('计算超过 15 秒已自动终止。请减小 h、r 或随机锁定范围后重试，页面不会继续占用计算资源。');
      }, 15000);
      worker.onerror = () => {
        if (job === activeJob) failed('后台数学模块加载或执行失败。通过本地 HTTP 服务打开网页，并检查模块是否可访问。');
      };
      worker.onmessage = event => {
        if (job !== activeJob || event.data.job !== job) return;
        if (event.data.kind === 'progress') {
          $('calculation-status').textContent = `正在后台计算 ${event.data.completed} / ${event.data.total} 个横坐标，尚未替换旧结果。`;
        } else if (event.data.kind === 'error') {
          failed(`计算未完成：${event.data.message}`);
        } else if (event.data.kind === 'result') {
          const received = event.data.rows;
          const valid = Array.isArray(received) && received.length === options.r + 1 && received.every((row, index) => row.r === index && Array.isArray(row.values) && row.values.length === 2 && row.values.every(p => typeof p === 'number' && Number.isFinite(p) && p >= 0 && p <= 1));
          if (!valid) { failed('后台计算返回的数据不完整，未显示结果。'); return; }
          disposeWorker();
          rows = received; plottedOptions = { ...options }; selection = options.r;
          presentResults();
          $('calculation-status').textContent = `已完成 0–${options.r} 次额外刷新的两模型计算。数字来自数学假设，不是游戏测量。`;
        }
      };
      worker.postMessage({ job, options });
    } catch (_) {
      failed('浏览器未能启动后台计算。请使用本地 HTTP 服务打开，或在仓库运行复现脚本。');
    }
  }

  function presentResults() {
    const p = plottedOptions;
    $('current-results').hidden = false;
    $('chart-container').hidden = false;
    $('curve-table-wrapper').hidden = false;
    $('chart-empty').hidden = true;
    $('return-first-result').textContent = percentage(rows[p.r].values[0]);
    $('draw-first-result').textContent = percentage(rows[p.r].values[1]);
    $('result-summary').textContent = `当前 r = ${p.r}：保留 ${p.h} 张 + 补摸 ${p.d} 张，最终目标牌 ≥ ${p.t} 张`;
    const opponents = p.opponents === 'none' ? '不锁定对手牌'
      : p.opponents === 'fixed' ? `固定排除 ${p.o} 张，其中目标 ${p.b} 张`
      : `均匀随机锁定 ${p.o} 张对手牌（精确混合）`;
    $('result-context').textContent = `N = ${p.N}，K = ${p.K}，h = ${p.h}，r = ${p.r}，d = ${p.d}，t = ${p.t}；${opponents}。手牌目标数达 t 即停，否则用尽刷新再补摸；d>0 且 t>1 时不宣称最优。两种时序均待验证。`;
    $('curve-description').textContent = `额外刷新数 0–${rows.length - 1}，初始一手另计。纵轴统一 0–100%；当前选择 r = ${p.r}。与上方当前结果使用相同目标、牌堆及对手情景。`;
    $('chart-refresh').max = String(rows.length - 1);
    $('chart-refresh').value = String(selection);
    const tbody = $('curve-table-body');
    tbody.replaceChildren();
    rows.forEach(row => {
      const tr = node('tr');
      const th = node('th', `${row.r}${row.r === p.r ? '（当前 r）' : ''}`);
      th.scope = 'row';
      tr.append(th, ...row.values.map(value => node('td', percentage(value))));
      if (row.r === p.r) tr.classList.add('current-row');
      tbody.append(tr);
    });
    $('curve-table-caption').textContent = `最终目标牌 ≥ ${p.t} 张；N=${p.N}，K=${p.K}，h=${p.h}，d=${p.d}；${opponents}。完整百分比数据（四舍五入到 4 位小数）`;
    let endpoint = $('chart-endpoint-labels');
    if (!endpoint) {
      endpoint = node('p', undefined, 'chart-hint');
      endpoint.id = 'chart-endpoint-labels';
      $('chart-keyboard-hint').after(endpoint);
    }
    const last = rows[rows.length - 1];
    endpoint.textContent = `曲线终点 r = ${last.r}：旧牌先放回 ${percentage(last.values[0])}；先抽新牌再放回 ${percentage(last.values[1])}。`;
    readoutIndex = -1;
    drawChart();
  }

  function drawChart() {
    if (!rows.length) return;
    const svg = $('probability-chart');
    const width = Math.max(1, svg.clientWidth || 700);
    const wide = width >= 620;
    const height = wide ? 370 : 300;
    const left = 45, right = width - (wide ? 190 : 18), top = 24, bottom = height - 50;
    const max = rows.length - 1;
    const x = r => max === 0 ? (left + right) / 2 : left + r / max * (right - left);
    const y = p => bottom - p * (bottom - top);
    geometry = { width, height, left, right, top, bottom, x, y };
    svg.setAttribute('viewBox', `0 0 ${width} ${height}`);
    svg.replaceChildren(
      svgNode('title', { id: 'chart-svg-title' }, '最终持有目标牌的成功率'),
      svgNode('desc', { id: 'chart-svg-description' }, `额外刷新数 0 至 ${max}，概率轴 0 至 100%。旧牌先放回为实线，先抽新牌再放回为虚线。滑杆及完整数据表提供所有值。`)
    );
    [0, .25, .5, .75, 1].forEach(p => {
      svg.append(svgNode('line', { x1: left, x2: right, y1: y(p), y2: y(p), class: 'gridline' }));
      svg.append(svgNode('text', { x: left - 9, y: y(p) + 4, 'text-anchor': 'end' }, `${p * 100}%`));
    });
    svg.append(svgNode('line', { x1: left, x2: right, y1: bottom, y2: bottom, class: 'axis' }));
    const tickStep = Math.max(1, Math.ceil(max / (wide ? 7 : 4)));
    const ticks = [];
    for (let r = 0; r < max; r += tickStep) if (max - r >= tickStep * .65 || r === 0) ticks.push(r);
    ticks.push(max);
    ticks.forEach(r => svg.append(svgNode('text', { x: x(r), y: bottom + 22, 'text-anchor': 'middle' }, r)));
    svg.append(svgNode('text', { x: (left + right) / 2, y: height - 6, 'text-anchor': 'middle' }, '额外刷新数 r'));
    SERIES.forEach((series, index) => {
      const d = rows.map((row, i) => `${i ? 'L' : 'M'}${x(row.r).toFixed(3)},${y(row.values[index]).toFixed(3)}`).join(' ');
      svg.append(svgNode('path', { d, class: `series-line ${series.key}` }));
      // Eight-pixel end marks; shape and stroke pattern distinguish coincident curves.
      svg.append(marker(index, x(max), y(rows[max].values[index])));
    });
    if (wide) endpointLabels(svg, right, top, bottom, y);
    crosshair = svgNode('line', { x1: x(selection), x2: x(selection), y1: top, y2: bottom, class: 'crosshair' });
    svg.append(crosshair);
    focusMarks = SERIES.map((_, index) => {
      const mark = marker(index, x(selection), y(rows[selection].values[index]));
      svg.append(mark);
      return mark;
    });
    const hit = svgNode('rect', { x: left, y: top, width: right - left, height: bottom - top, class: 'chart-hit' });
    svg.append(hit);
    const point = event => {
      const rect = svg.getBoundingClientRect();
      const actualX = (event.clientX - rect.left) / rect.width * width;
      const r = Math.max(0, Math.min(max, Math.round((actualX - left) / (right - left) * max)));
      setSelection(r, true);
    };
    hit.addEventListener('pointermove', point);
    hit.addEventListener('pointerdown', point);
    setSelection(selection, false);
  }

  function marker(index, x, y) {
    return index === 0
      ? svgNode('circle', { cx: x, cy: y, r: 4, class: 'series-dot return-first' })
      : svgNode('rect', { x: x - 4, y: y - 4, width: 8, height: 8, class: 'series-dot draw-first' });
  }

  function endpointLabels(svg, right, top, bottom, y) {
    const last = rows[rows.length - 1];
    const labels = SERIES.map((series, index) => ({ series, index, actualY: y(last.values[index]), labelY: Math.max(top + 12, Math.min(bottom - 18, y(last.values[index]))) }));
    labels.sort((a, b) => a.actualY - b.actualY);
    if (labels[1].labelY - labels[0].labelY < 46) {
      const center = (labels[0].labelY + labels[1].labelY) / 2;
      labels[0].labelY = Math.max(top + 12, Math.min(bottom - 64, center - 23));
      labels[1].labelY = labels[0].labelY + 46;
    }
    labels.forEach(({ series, index, actualY, labelY }) => {
      svg.append(svgNode('path', { d: `M${geometry.x(last.r) + 5},${actualY} L${right + 11},${labelY} L${right + 15},${labelY}`, class: 'label-leader' }));
      svg.append(svgNode('text', { x: right + 20, y: labelY, class: 'endpoint-label' }, series.name));
      svg.append(svgNode('text', { x: right + 20, y: labelY + 17, class: 'endpoint-label' }, percentage(last.values[index])));
    });
  }

  function setSelection(r, showTooltip) {
    if (!rows.length || !geometry || !Number.isFinite(r)) return;
    selection = Math.max(0, Math.min(rows.length - 1, Math.round(r)));
    const row = rows[selection], g = geometry;
    $('chart-refresh').value = String(selection);
    $('chart-refresh-value').textContent = `${selection} 次`;
    crosshair.setAttribute('x1', g.x(selection));
    crosshair.setAttribute('x2', g.x(selection));
    focusMarks.forEach((mark, index) => {
      const px = g.x(selection), py = g.y(row.values[index]);
      if (index === 0) { mark.setAttribute('cx', px); mark.setAttribute('cy', py); }
      else { mark.setAttribute('x', px - 4); mark.setAttribute('y', py - 4); }
    });
    if (readoutIndex !== selection) {
      const readout = $('chart-readout');
      readout.replaceChildren(node('span', `r = ${selection}`));
      SERIES.forEach((series, index) => {
        const value = node('span');
        const key = node('i', undefined, `line-key ${series.key}`);
        key.setAttribute('aria-hidden', 'true');
        value.append(key, document.createTextNode(`${series.name} ${percentage(row.values[index])}`));
        readout.append(value);
      });
      readoutIndex = selection;
    }
    const tooltip = $('chart-tooltip');
    tooltip.hidden = !showTooltip;
    if (!showTooltip) return;
    tooltip.replaceChildren(node('p', `额外刷新 ${selection} 次 · 最多 ${selection + 1} 手牌`));
    SERIES.forEach((series, index) => {
      const line = node('div', undefined, 'tooltip-row');
      const key = node('i', undefined, `line-key ${series.key}`);
      key.setAttribute('aria-hidden', 'true');
      line.append(key, node('strong', percentage(row.values[index])), node('span', series.name));
      tooltip.append(line);
    });
    const container = $('chart-container');
    const svg = $('probability-chart');
    const svgRect = svg.getBoundingClientRect(), containerRect = container.getBoundingClientRect();
    const px = svgRect.left - containerRect.left + g.x(selection) / g.width * svgRect.width;
    tooltip.style.left = `${Math.max(8, Math.min(container.clientWidth - tooltip.offsetWidth - 8, px + 12))}px`;
    tooltip.style.top = '10px';
  }

  function start() {
    if (!$('probability-form')) return;
    theme(); articleNavigation(); syncOpponents();
    $('probability-form').addEventListener('submit', event => { event.preventDefault(); calculate(); });
    $('cancel-button').addEventListener('click', () => cancelCalculation('已取消。'));
    $('preset-select').addEventListener('change', () => {
      const preset = PRESETS[$('preset-select').value];
      if (!preset) return;
      const options = { N: 160, h: 4, r: 7, o: 0, b: 0, ...preset };
      for (const [key, value] of Object.entries(options)) $(FIELDS[key][0]).value = String(value);
      $('opponents-select').value = 'none'; syncOpponents(); calculate();
    });
    $('probability-form').addEventListener('input', event => {
      if (event.target.id === 'preset-select') return;
      if (event.target.id === 'opponents-select') syncOpponents();
      if (['deck-size', 'target-count', 'hand-size', 'refresh-count', 'draw-count', 'threshold'].includes(event.target.id)) $('preset-select').value = 'custom';
      activeJob++; disposeWorker();
      $('calculation-status').textContent = rows.length ? '参数已修改；下方仍为上一次结果。点击“计算两种模型”更新。' : '参数已修改；点击“计算两种模型”生成结果。';
    });
    $('chart-refresh').addEventListener('input', event => setSelection(Number(event.target.value), true));
    $('chart-refresh').addEventListener('focus', () => setSelection(selection, true));
    $('chart-refresh').addEventListener('blur', () => { $('chart-tooltip').hidden = true; });
    $('probability-chart').addEventListener('pointerleave', () => { $('chart-tooltip').hidden = true; });
    if ('ResizeObserver' in window) {
      const observer = new ResizeObserver(() => {
        if (!rows.length || redrawPending) return;
        redrawPending = true;
        requestAnimationFrame(() => { redrawPending = false; drawChart(); });
      });
      observer.observe($('probability-chart'));
    } else window.addEventListener('resize', () => { if (rows.length) drawChart(); });
    window.addEventListener('pagehide', () => {
      if (worker || timer) {
        cancelCalculation('页面离开，计算已中断。返回后可点击“计算两种模型”重新计算。');
      } else {
        activeJob++; disposeWorker();
      }
    });
    // BFCache retains the reset controls and status. pageshow must not restart
    // start() or silently recompute; the existing submit handler remains usable.
    calculate();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start, { once: true });
  else start();
})();
