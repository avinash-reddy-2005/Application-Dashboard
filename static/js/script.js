
const chartCanvas = document.getElementById("revenueChart");

if (chartCanvas) {
    const chartLabels = JSON.parse(chartCanvas.dataset.labels);
    const chartValues = JSON.parse(chartCanvas.dataset.values);

    new Chart(chartCanvas, {
        type: "line",
        data: {
            labels: chartLabels,
            datasets: [{
                label: "Revenue",
                data: chartValues,
                borderColor: "#1e1e1e",
                backgroundColor: "rgba(30, 30, 30, 0.08)",
                borderWidth: 2,
                fill: true,
                tension: 0.4,
                pointRadius: 4,
                pointBackgroundColor: "#1e1e1e"
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    display: false
                }
            },
            scales: {
                x: {
                    grid: {
                        display: false
                    },
                    ticks: {
                        color: "#8c8c8c"
                    }
                },
                y: {
                    beginAtZero: true,
                    grid: {
                        color: "#eeeeee"
                    },
                    ticks: {
                        color: "#8c8c8c",
                        callback: function(value) {
                            return "₹" + value.toLocaleString("en-IN");
                        }
                    }
                }
            }
        }
    });
}
// Search recent orders
const orderSearch = document.getElementById("orderSearch");
const ordersTable = document.getElementById("ordersTable");

if (orderSearch && ordersTable) {
    orderSearch.addEventListener("input", function () {
        const searchValue = this.value.toLowerCase();
        const rows = ordersTable.querySelectorAll("tbody tr");

        rows.forEach(function (row) {
            const rowText = row.textContent.toLowerCase();

            row.style.display = rowText.includes(searchValue)
                ? ""
                : "none";
        });
    });
}