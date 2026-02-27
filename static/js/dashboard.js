/**
 * dashboard.js - Chart rendering and data loading for the dashboard
 */

// Chart instances (kept in global scope for potential updates)
let wasteChart = null;
let foodTypeChart = null;

/**
 * Load all dashboard data from the API
 */
async function loadDashboardData() {
    try {
        const response = await fetch('/api/dashboard-data');
        const data = await response.json();

        // Update stat cards
        updateStats(data.stats, data.predictions);

        // Render charts
        renderWasteChart(data.entries);
        renderFoodTypeChart(data.predictions);

        // Populate the entries table
        renderEntriesTable(data.entries);

    } catch (error) {
        console.error('Failed to load dashboard data:', error);
    }
}

/**
 * Update the stat card numbers
 */
function updateStats(stats, predictions) {
    const total = stats?.total_waste ? Number(stats.total_waste).toFixed(1) : '0.0';
    const avg = stats?.avg_waste ? Number(stats.avg_waste).toFixed(1) : '0.0';
    const entries = stats?.total_entries || 0;
    const predsCount = predictions?.length || 0;

    document.getElementById('stat-total').textContent = total + ' kg';
    document.getElementById('stat-avg').textContent = avg + ' kg';
    document.getElementById('stat-entries').textContent = entries;
    document.getElementById('stat-preds').textContent = predsCount;
}

/**
 * Render the bar chart: Prepared vs Wasted per food entry
 */
function renderWasteChart(entries) {
    const canvas = document.getElementById('wasteChart');
    if (!canvas) return;

    // If no data, show placeholder message
    if (!entries || entries.length === 0) {
        canvas.parentElement.innerHTML = '<div style="height:220px; display:flex; align-items:center; justify-content:center; color:#64748b; font-size:14px;">No entries yet. Add food entries to see chart.</div>';
        return;
    }

    // Prepare chart data
    const labels = entries.map(e => e.food_name + ' (' + e.date + ')');
    const prepared = entries.map(e => e.quantity_prepared);
    const wasted = entries.map(e => e.quantity_wasted);

    // Chart.js global defaults for dark theme
    Chart.defaults.color = '#94a3b8';
    Chart.defaults.borderColor = 'rgba(255,255,255,0.08)';

    // Destroy old chart before creating new one
    if (wasteChart) wasteChart.destroy();

    wasteChart = new Chart(canvas, {
        type: 'bar',
        data: {
            labels: labels,
            datasets: [
                {
                    label: 'Prepared (kg)',
                    data: prepared,
                    backgroundColor: 'rgba(59, 130, 246, 0.6)',
                    borderColor: 'rgba(59, 130, 246, 1)',
                    borderWidth: 1,
                    borderRadius: 4
                },
                {
                    label: 'Wasted (kg)',
                    data: wasted,
                    backgroundColor: 'rgba(249, 115, 22, 0.6)',
                    borderColor: 'rgba(249, 115, 22, 1)',
                    borderWidth: 1,
                    borderRadius: 4
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { position: 'top' }
            },
            scales: {
                y: {
                    beginAtZero: true,
                    grid: { color: 'rgba(255,255,255,0.05)' }
                },
                x: {
                    grid: { display: false },
                    ticks: {
                        maxRotation: 30,
                        // Shorten labels
                        callback: function(val, index) {
                            const label = this.getLabelForValue(val);
                            return label.length > 12 ? label.slice(0, 12) + '...' : label;
                        }
                    }
                }
            }
        }
    });
}

/**
 * Render the doughnut chart: AI predictions by food type
 */
function renderFoodTypeChart(predictions) {
    const canvas = document.getElementById('foodTypeChart');
    if (!canvas) return;

    if (!predictions || predictions.length === 0) {
        canvas.parentElement.innerHTML = '<div style="height:220px; display:flex; align-items:center; justify-content:center; color:#64748b; font-size:14px;">No predictions yet. Use the AI Predict page.</div>';
        return;
    }

    // Count waste by food type
    const typeTotals = {};
    predictions.forEach(p => {
        const type = p.food_type || 'Unknown';
        typeTotals[type] = (typeTotals[type] || 0) + parseFloat(p.predicted_waste);
    });

    const labels = Object.keys(typeTotals);
    const values = Object.values(typeTotals).map(v => parseFloat(v.toFixed(2)));

    const colors = [
        'rgba(34, 197, 94, 0.7)',
        'rgba(249, 115, 22, 0.7)',
        'rgba(59, 130, 246, 0.7)',
        'rgba(139, 92, 246, 0.7)',
        'rgba(234, 179, 8, 0.7)'
    ];

    if (foodTypeChart) foodTypeChart.destroy();

    foodTypeChart = new Chart(canvas, {
        type: 'doughnut',
        data: {
            labels: labels,
            datasets: [{
                data: values,
                backgroundColor: colors.slice(0, labels.length),
                borderColor: 'rgba(255,255,255,0.1)',
                borderWidth: 2
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    position: 'right',
                    labels: { padding: 16, usePointStyle: true }
                },
                tooltip: {
                    callbacks: {
                        label: function(ctx) {
                            return ` ${ctx.label}: ${ctx.raw} kg`;
                        }
                    }
                }
            }
        }
    });
}

/**
 * Populate the food entries table
 */
function renderEntriesTable(entries) {
    const tbody = document.getElementById('entries-body');
    if (!tbody) return;

    if (!entries || entries.length === 0) {
        tbody.innerHTML = '<tr><td colspan="5" class="loading-row">No entries yet. Click "Add Entry" to start tracking.</td></tr>';
        return;
    }

    tbody.innerHTML = entries.map(entry => {
        const wastePercent = entry.quantity_prepared > 0
            ? ((entry.quantity_wasted / entry.quantity_prepared) * 100).toFixed(1)
            : 0;

        // Color code the waste percentage
        let color = '#22c55e';
        if (wastePercent > 20) color = '#ef4444';
        else if (wastePercent > 10) color = '#f97316';

        return `
            <tr>
                <td><strong>${escapeHtml(entry.food_name)}</strong></td>
                <td>${Number(entry.quantity_prepared).toFixed(1)} kg</td>
                <td>${Number(entry.quantity_wasted).toFixed(1)} kg</td>
                <td><span style="color:${color}; font-weight:600;">${wastePercent}%</span></td>
                <td>${entry.date}</td>
            </tr>
        `;
    }).join('');
}

/** Prevent XSS when inserting user data into HTML */
function escapeHtml(str) {
    const div = document.createElement('div');
    div.appendChild(document.createTextNode(str));
    return div.innerHTML;
}

// ---- Modal Functions ----

function openAddEntryModal() {
    document.getElementById('entry-modal').classList.remove('hidden');
    // Set today's date as default
    document.getElementById('entry-date').valueAsDate = new Date();
}

function closeAddEntryModal() {
    document.getElementById('entry-modal').classList.add('hidden');
}

// Handle add entry form submission
document.getElementById('entry-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const alertEl = document.getElementById('modal-alert');

    const payload = {
        food_name: document.getElementById('food-name').value,
        quantity_prepared: parseFloat(document.getElementById('qty-prepared').value),
        quantity_wasted: parseFloat(document.getElementById('qty-wasted').value),
        date: document.getElementById('entry-date').value
    };

    try {
        const response = await fetch('/api/add-entry', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        const data = await response.json();

        if (data.success) {
            // Show success, close modal, refresh data
            alertEl.textContent = '✓ Entry saved!';
            alertEl.className = 'alert success';
            setTimeout(() => {
                closeAddEntryModal();
                loadDashboardData();  // Refresh charts
                e.target.reset();
            }, 800);
        } else {
            alertEl.textContent = data.message || 'Failed to save entry.';
            alertEl.className = 'alert error';
        }
    } catch (err) {
        alertEl.textContent = 'Network error. Try again.';
        alertEl.className = 'alert error';
    }
});

// ---- Initialize on page load ----
document.addEventListener('DOMContentLoaded', loadDashboardData);
