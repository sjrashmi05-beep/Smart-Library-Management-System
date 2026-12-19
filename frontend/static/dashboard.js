(function () {
  var D = JSON.parse(document.getElementById('dash-data').textContent);
  var PAL = ['#0e5a52', '#1f9d8a', '#7fcfbf', '#f2b84b', '#c6d3d0'];
  var INK = '#6c7a77', GRID = '#e8eeec';
  if (window.Chart) {
    Chart.defaults.font.family = "'Plus Jakarta Sans', system-ui, sans-serif";
    Chart.defaults.color = INK;
    var el = function (id) { return document.getElementById(id); };

    new Chart(el('chCats'), { type: 'doughnut',
      data: { labels: D.cats.labels, datasets: [{ data: D.cats.data, backgroundColor: PAL, borderWidth: 3, borderColor: '#fff', hoverOffset: 4 }] },
      options: { cutout: '68%', plugins: { legend: { display: false } }, maintainAspectRatio: false } });

    new Chart(el('chFines'), { type: 'bar',
      data: { labels: D.fines.labels, datasets: [{ label: 'Fines collected (\u20B9)', data: D.fines.data, borderRadius: 8, borderSkipped: false, maxBarThickness: 34,
        backgroundColor: D.fines.data.map(function (_, i) { return i === D.fines.data.length - 1 ? '#0e5a52' : '#7fcfbf'; }) }] },
      options: { maintainAspectRatio: false, plugins: { legend: { display: false } },
        scales: { x: { grid: { display: false } }, y: { beginAtZero: true, grid: { color: GRID }, border: { display: false }, ticks: { precision: 0, callback: function (v) { return '\u20B9' + v; } } } } } });

    new Chart(el('chTrend'), { type: 'line',
      data: { labels: D.trend.labels, datasets: [
        { label: 'Borrowed', data: D.trend.borrowed, borderColor: '#0e5a52', backgroundColor: 'rgba(14,90,82,.10)', fill: true, tension: .38, pointRadius: 2, pointHoverRadius: 5, borderWidth: 2.5 },
        { label: 'Returned', data: D.trend.returned, borderColor: '#f2b84b', tension: .38, pointRadius: 2, pointHoverRadius: 5, borderWidth: 2.5 }] },
      options: { maintainAspectRatio: false, interaction: { mode: 'index', intersect: false },
        plugins: { legend: { position: 'bottom', labels: { usePointStyle: true, boxWidth: 8, padding: 16 } } },
        scales: { x: { grid: { display: false }, ticks: { maxTicksLimit: 7 } }, y: { beginAtZero: true, grid: { color: GRID }, border: { display: false }, ticks: { precision: 0 } } } } });

    new Chart(el('chStock'), { type: 'doughnut',
      data: { labels: D.stock.labels, datasets: [{ data: D.stock.data, backgroundColor: [PAL[0], PAL[1], PAL[3]], borderWidth: 3, borderColor: '#fff' }] },
      options: { rotation: -90, circumference: 180, cutout: '76%', plugins: { legend: { display: false } }, maintainAspectRatio: false } });
  }

  // Top borrowed books carousel
  var car = document.getElementById('car');
  if (car) {
    var slides = car.querySelectorAll('.slide'), dots = car.querySelectorAll('.dots i'), n = slides.length, k = 0;
    function show(i) { k = (i + n) % n; slides.forEach(function (s, j) { s.classList.toggle('on', j === k); }); dots.forEach(function (d, j) { d.classList.toggle('on', j === k); }); }
    car.querySelectorAll('[data-dir]').forEach(function (b) { b.addEventListener('click', function () { show(k + parseInt(b.dataset.dir, 10)); }); });
    dots.forEach(function (d, j) { d.addEventListener('click', function () { show(j); }); });
  }
})();
