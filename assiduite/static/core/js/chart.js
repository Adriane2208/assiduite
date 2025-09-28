<canvas id="presenceChart"></canvas>
<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
<script>
const ctx = document.getElementById('presenceChart').getContext('2d');
const chart = new Chart(ctx, {
    type: 'bar',
    data: {
        labels: ['Cours A', 'Cours B', 'Cours C'],
        datasets: [{
            label: 'Présences',
            data: [12, 19, 3],
            backgroundColor: '#FFD700',
            borderRadius: 12
        }]
    },
    options: {
        responsive: true,
        plugins: {
            legend: { display: false }
        }
    }
});
</script>
