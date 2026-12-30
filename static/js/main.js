// Library Management System - shared JS
// Auto-dismiss flash alerts after 5 seconds
document.addEventListener('DOMContentLoaded', function () {
  document.querySelectorAll('.alert-dismissible').forEach(function (el) {
    setTimeout(function () {
      try {
        bootstrap.Alert.getOrCreateInstance(el).close();
      } catch (e) { /* bootstrap not loaded yet */ }
    }, 5000);
  });
});
