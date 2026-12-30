/**
 * Layer 2 · 学习进度环状图渲染（极简默认：环状图 + 简洁分数 learned/overdue/total）
 * 不默认展示图例；允许插件通过自定义回调覆写表述区域。
 */
                                                       

                                       
                         
                          
             

const SVG_NS = 'http://www.w3.org/2000/svg';

function svgEl                                      (
  tag   ,
  attrs                                 
)                          {
  const el = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) {
    el.setAttribute(k, String(v));
  }
  return el;
}

function polar(cx        , cy        , r        , angleRad        )                   {
  return [cx + r * Math.cos(angleRad), cy + r * Math.sin(angleRad)];
}

function sectorPath(
  cx        ,
  cy        ,
  outerR        ,
  innerR        ,
  startAngle        ,
  endAngle        
)         {
  const largeArc = endAngle - startAngle > Math.PI ? 1 : 0;
  const [x1, y1] = polar(cx, cy, outerR, startAngle);
  const [x2, y2] = polar(cx, cy, outerR, endAngle);
  const [x3, y3] = polar(cx, cy, innerR, endAngle);
  const [x4, y4] = polar(cx, cy, innerR, startAngle);
  return [
    `M ${x1.toFixed(2)} ${y1.toFixed(2)}`,
    `A ${outerR} ${outerR} 0 ${largeArc} 1 ${x2.toFixed(2)} ${y2.toFixed(2)}`,
    `L ${x3.toFixed(2)} ${y3.toFixed(2)}`,
    `A ${innerR} ${innerR} 0 ${largeArc} 0 ${x4.toFixed(2)} ${y4.toFixed(2)}`,
    'Z'
  ].join(' ');
}

function buildRingSvg(stats                   )                {
  const cx = 50;
  const cy = 50;
  const outerR = 46;
  const innerR = 30;
  const svg = svgEl('svg', {
    viewBox: '0 0 100 100',
    class: 'progress-pie',
    role: 'img',
    'aria-label': `已学 ${stats.learned}，待复习 ${stats.overdue}，共 ${stats.total}`
  });

  const defs = svgEl('defs', {});
  for (const slice of stats.slices) {
    const grad = svgEl('linearGradient', {
      id: `pg-${slice.id}`,
      x1: '0%',
      y1: '0%',
      x2: '100%',
      y2: '100%'
    });
    grad.append(
      svgEl('stop', { offset: '0%', 'stop-color': slice.colorStart }),
      svgEl('stop', { offset: '100%', 'stop-color': slice.colorEnd })
    );
    defs.append(grad);
  }
  svg.append(defs);

  const nonZero = stats.slices.filter(s => s.count > 0);
  if (stats.total === 0) {
    svg.append(
      svgEl('circle', {
        cx,
        cy,
        r: (outerR + innerR) / 2,
        fill: 'none',
        stroke: 'var(--line)',
        'stroke-width': outerR - innerR
      })
    );
  } else if (nonZero.length === 1) {
    svg.append(
      svgEl('circle', {
        cx,
        cy,
        r: (outerR + innerR) / 2,
        fill: 'none',
        stroke: `url(#pg-${nonZero[0].id})`,
        'stroke-width': outerR - innerR
      })
    );
  } else {
    let cursor = -Math.PI / 2;
    for (const slice of nonZero) {
      const span = (slice.count / stats.total) * Math.PI * 2;
      const end = cursor + span;
      const path = svgEl('path', {
        d: sectorPath(cx, cy, outerR, innerR, cursor, end),
        fill: `url(#pg-${slice.id})`
      });
      const title = svgEl('title', {});
      title.textContent = `${slice.label}：${slice.count}`;
      path.append(title);
      svg.append(path);
      cursor = end;
    }
  }

  return svg;
}

function renderDefaultSummary(summaryEl             , stats                   )       {
  const ratio = document.createElement('span');
  ratio.className = 'progress-ratio';
  ratio.textContent = `${stats.learned}/${stats.overdue}/${stats.total}`;
  ratio.title = `已学 ${stats.learned} / 待复习 ${stats.overdue} / 共 ${stats.total}`;
  ratio.setAttribute('aria-label', ratio.title);
  summaryEl.replaceChildren(ratio);
}

export function renderProgressChart(
  container             ,
  stats                   ,
  overrideSummary                          
)       {
  const wrapper = document.createElement('div');
  wrapper.className = 'progress-body';

  const svg = buildRingSvg(stats);
  const summaryEl = document.createElement('div');
  summaryEl.className = 'progress-summary';

  const handled = overrideSummary ? overrideSummary(summaryEl, stats) : false;
  if (!handled) {
    renderDefaultSummary(summaryEl, stats);
  }

  wrapper.append(svg, summaryEl);
  container.replaceChildren(wrapper);
}


//# sourceURL=/Users/yukari/Yukari/Project/Anki/src/modules/progressChart.ts