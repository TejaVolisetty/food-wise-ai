/**
 * main.js – Global helpers for FoodWise AI
 */

// Auto-dismiss flash messages after 5 seconds
document.addEventListener('DOMContentLoaded', () => {
  const flashes = document.querySelectorAll('.flash');
  flashes.forEach(f => {
    setTimeout(() => { f.style.opacity = '0'; f.style.transform = 'translateX(40px)';
      setTimeout(() => f.remove(), 300); }, 5000);
  });
});

// Add loading spinner to any form submit button
document.querySelectorAll('form').forEach(form => {
  form.addEventListener('submit', () => {
    const btn = form.querySelector('button[type="submit"]');
    if (btn && !btn.dataset.noSpinner) {
      btn.disabled = true;
      const orig = btn.innerHTML;
      btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Please wait…';
      // Re-enable after 10s as safety net
      setTimeout(() => { btn.disabled = false; btn.innerHTML = orig; }, 10000);
    }
  });
});
