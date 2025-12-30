// Expense Tracker JavaScript functionality

// Function to update date fields to today's date by default
document.addEventListener('DOMContentLoaded', function() {
    // Set default date to today for forms
    const dateInputs = document.querySelectorAll('input[type="date"]');
    dateInputs.forEach(function(input) {
        if (!input.value) {
            const today = new Date().toISOString().split('T')[0];
            input.value = today;
        }
    });
    
    // Chart functionality placeholder - will be implemented later
    if (document.getElementById('monthly-chart')) {
        // Initialize chart if the element exists
        initializeChart();
    }
});

function initializeChart() {
    // Placeholder for chart initialization
    // This will be implemented when we add charting functionality
    console.log('Chart initialization placeholder');
}

// Function to confirm deletion
function confirmDeletion(message) {
    return confirm(message);
}