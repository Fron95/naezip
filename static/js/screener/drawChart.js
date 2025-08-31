// aptChart.js

export function renderAptChart(row, canvasId = "aptChart") {
  const toMap = obj => new Map(Object.entries(obj || {}));

  const maxMap = toMap(row.month_max);
  const minMap = toMap(row.month_min);
  const avgMap = toMap(row.month_average);
  const volMap = toMap(row.month_volume);

  // x축: 모든 월 유니온 → 정렬
  const labels = Array.from(new Set([
    ...maxMap.keys(), ...minMap.keys(), ...avgMap.keys(), ...volMap.keys()
  ])).sort();

  // FFill 함수
  function ffill(map, labels) {
    const out = [];
    let last = null;
    for (const k of labels) {
      if (map.has(k) && map.get(k) != null) last = map.get(k);
      out.push(last);
    }
    return out;
  }

  const yMax = ffill(maxMap, labels);
  const yMin = ffill(minMap, labels);
  const yAvg = ffill(avgMap, labels);
  const yVol = labels.map(k => Number(volMap.get(k) || 0));

  const highest = row.highest ?? null;
  const yHighest = highest == null ? null : labels.map(() => highest);

  const ctx = document.getElementById(canvasId).getContext('2d');
  if (window._aptChart) window._aptChart.destroy();

  const datasets = [
    {
      label: 'min',
      data: yMin,
      type: 'line',
      pointRadius: 0,
      borderWidth: 0,
      fill: false
    },
    {
      label: 'Range (max~min)',
      data: yMax,
      type: 'line',
      pointRadius: 0,
      borderWidth: 0,
      fill: '-1',
      backgroundColor: 'rgba(0,0,0,0.15)'
    },
    {
      label: 'Monthly Avg',
      data: yAvg,
      type: 'line',
      pointRadius: 0,
      borderWidth: 2
    },
    {
      label: 'Volume',
      data: yVol,
      type: 'bar',
      yAxisID: 'y2',
      borderWidth: 0,
      barPercentage: 0.9,
      categoryPercentage: 0.9
    }
  ];

  if (yHighest) {
    datasets.push({
      label: 'Highest',
      data: yHighest,
      type: 'line',
      pointRadius: 0,
      borderWidth: 1,
      borderDash: [6,4]
    });
  }

  window._aptChart = new Chart(ctx, {
    data: { labels, datasets },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: true },
        tooltip: { mode: 'index', intersect: false }
      },
      interaction: { mode: 'index', intersect: false },
      scales: {
        x: { display: false, grid: { display: false } },
        y: { display: false, grid: { display: false } },
        y2:{ display: false, grid: { display: false }, position: 'right' }
      }
    }
  });
}
