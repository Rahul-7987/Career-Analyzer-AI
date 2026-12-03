function makeChart(id, type, labels, data, label) {
  const element = document.getElementById(id);
  if (!element) return;
  const colors = ["#0f766e", "#ca8a04", "#2563eb", "#dc2626", "#7c3aed", "#16a34a", "#ea580c", "#0891b2"];
  new Chart(element, {
    type,
    data: {
      labels,
      datasets: [{
        label,
        data,
        backgroundColor: type === "line" ? "rgba(15, 118, 110, .14)" : colors,
        borderColor: type === "line" ? "#0f766e" : colors,
        borderWidth: type === "line" ? 3 : 1,
        fill: type === "line",
        tension: .32
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { position: "bottom" } },
      scales: type === "bar" || type === "line" ? { y: { beginAtZero: true, suggestedMax: 100 } } : {}
    }
  });
}
