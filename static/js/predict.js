/**
 * predict.js - Handles the AI waste prediction form
 */

// Keep reference to the gauge chart
let gaugeChart = null;

/**
 * Render a gauge/doughnut chart showing the predicted waste level
 * @param {number} predicted - predicted waste in kg
 */
function renderGauge(predicted) {
    const canvas = document.getElementById('gaugeChart');
    if (!canvas) return;

    // Calculate color based on predicted amount
    let color;
    if (predicted > 30) color = '#ef4444';      // Red = high waste
    else if (predicted > 15) color = '#f97316'; // Orange = moderate
    else color = '#22c55e';                      // Green = low

    // Max scale for the gauge (100 kg)
    const maxWaste = 100;
    const filled = Math.min(predicted, maxWaste);
    const empty = maxWaste - filled;

    if (gaugeChart) gaugeChart.destroy();

    gaugeChart = new Chart(canvas, {
        type: 'doughnut',
        data: {
            labels: ['Predicted Waste', ''],
            datasets: [{
                data: [filled, empty],
                backgroundColor: [color, 'rgba(255,255,255,0.05)'],
                borderWidth: 0,
                circumference: 180,     // Half circle = gauge look
                rotation: -90           // Start from left
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            cutout: '70%',
            plugins: {
                legend: { display: false },
                tooltip: { enabled: false }
            }
        }
    });
}

/**
 * Show the prediction result card with animation
 * @param {object} data - Response from /api/predict
 */
function showResult(data) {
    const placeholder = document.getElementById('predict-placeholder');
    const resultCard = document.getElementById('result-card');

    // Hide placeholder, show result
    placeholder.classList.add('hidden');
    resultCard.classList.remove('hidden');
    resultCard.style.animation = 'fadeIn 0.5s ease forwards';

    // Animate the number counting up
    const resultEl = document.getElementById('result-value');
    const targetValue = data.predicted_waste;
    let currentValue = 0;
    const duration = 1000;
    const steps = 40;
    const increment = targetValue / steps;
    const interval = duration / steps;

    const counter = setInterval(() => {
        currentValue += increment;
        if (currentValue >= targetValue) {
            currentValue = targetValue;
            clearInterval(counter);
        }
        resultEl.textContent = currentValue.toFixed(1);
    }, interval);

    // Render the gauge
    setTimeout(() => renderGauge(targetValue), 200);

    // Show AI insights
    const insightsList = document.getElementById('insights-list');
    if (data.insights && data.insights.length > 0) {
        insightsList.innerHTML = data.insights.map(insight =>
            `<div class="insight-item">${insight}</div>`
        ).join('');
    }

    // Show action recommendations based on waste level
    showRecommendations(data.predicted_waste);
}

/**
 * Display actionable recommendations based on predicted waste
 */
function showRecommendations(predicted) {
    const rec = document.getElementById('recommendations');
    let html = '<div style="margin-top: 20px; text-align:left;">';
    html += '<strong style="font-size:14px; color:#94a3b8;">💡 Recommendations:</strong>';
    html += '<ul style="margin-top:12px; padding-left:20px; font-size:13px; color:#94a3b8; line-height:2;">';

    if (predicted > 30) {
        html += '<li>Prepare 25-30% less food than usual</li>';
        html += '<li>Consider batch cooking in smaller portions</li>';
        html += '<li>Review menu item popularity with staff</li>';
    } else if (predicted > 15) {
        html += '<li>Monitor serving sizes closely today</li>';
        html += '<li>Prepare smaller initial batches</li>';
        html += '<li>Log actual waste for better future predictions</li>';
    } else {
        html += '<li>Great forecast! Maintain current preparation levels</li>';
        html += '<li>Continue tracking data for improved accuracy</li>';
    }

    html += '</ul></div>';
    rec.innerHTML = html;
}

/**
 * Show an alert on the prediction page
 */
function showPredictAlert(message, type) {
    const el = document.getElementById('predict-alert');
    el.textContent = message;
    el.className = `alert ${type}`;
    setTimeout(() => el.classList.add('hidden'), 4000);
}

// ---- Auto-fill today's day of week ----
document.addEventListener('DOMContentLoaded', () => {
    const days = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
    const today = days[new Date().getDay()];
    const select = document.getElementById('day-of-week');
    if (select) {
        // Find and select today's option
        Array.from(select.options).forEach(opt => {
            if (opt.value === today) opt.selected = true;
        });
    }
});

// ---- Handle prediction form submission ----
document.getElementById('predict-form').addEventListener('submit', async (e) => {
    e.preventDefault();

    const btn = document.getElementById('predict-btn');
    const btnText = btn.querySelector('.btn-text');
    const btnLoader = btn.querySelector('.btn-loader');

    // Show loading state
    btnText.classList.add('hidden');
    btnLoader.classList.remove('hidden');
    btn.disabled = true;

    const payload = {
        num_customers: parseInt(document.getElementById('num-customers').value),
        food_type: document.getElementById('food-type').value,
        day_of_week: document.getElementById('day-of-week').value,
        previous_waste: parseFloat(document.getElementById('prev-waste').value)
    };

    try {
        const response = await fetch('/api/predict', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });

        const data = await response.json();

        if (data.success) {
            showResult(data);
        } else {
            showPredictAlert(data.message || 'Prediction failed. Is the model trained?', 'error');
        }

    } catch (err) {
        showPredictAlert('Network error. Please try again.', 'error');
    } finally {
        // Restore button state
        btnText.classList.remove('hidden');
        btnLoader.classList.add('hidden');
        btn.disabled = false;
    }
});
