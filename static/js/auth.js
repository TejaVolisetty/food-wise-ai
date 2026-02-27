/**
 * auth.js - Shared utilities for login and register pages
 */

/**
 * Show an alert message in the alert box
 * @param {string} message - The message to display
 * @param {string} type - 'success', 'error', or 'info'
 */
function showAlert(message, type = 'info') {
    const box = document.getElementById('alert-box');
    if (!box) return;

    // Set icon based on type
    const icons = {
        success: 'fa-check-circle',
        error: 'fa-exclamation-circle',
        info: 'fa-info-circle'
    };
    const icon = icons[type] || icons.info;

    box.innerHTML = `<i class="fas ${icon}"></i> ${message}`;
    box.className = `alert ${type}`;  // Reset classes then add type

    // Auto-hide success messages
    if (type === 'success') {
        setTimeout(() => box.classList.add('hidden'), 3000);
    }
}

/**
 * Toggle loading state on a submit button
 * @param {HTMLElement} btn - The button element
 * @param {boolean} loading - Whether to show loader or not
 */
function setLoading(btn, loading) {
    const text = btn.querySelector('.btn-text');
    const loader = btn.querySelector('.btn-loader');

    if (loading) {
        text?.classList.add('hidden');
        loader?.classList.remove('hidden');
        btn.disabled = true;
    } else {
        text?.classList.remove('hidden');
        loader?.classList.add('hidden');
        btn.disabled = false;
    }
}

/**
 * Toggle password field visibility
 * @param {string} fieldId - ID of the password input
 */
function togglePassword(fieldId) {
    const input = document.getElementById(fieldId);
    const icon = document.getElementById('pw-icon');

    if (input.type === 'password') {
        input.type = 'text';
        icon.className = 'fas fa-eye-slash';
    } else {
        input.type = 'password';
        icon.className = 'fas fa-eye';
    }
}
