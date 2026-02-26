// app.bundle.js - Example application bundle
// Discovered by JS Scout during demo scan of example.com

(function() {
  "use strict";

  // API Configuration
  var API_BASE = "/api/v1";
  var config = {
    apiUrl: "/api/v2/users",
    authEndpoint: "/api/auth/login",
    graphql: "/graphql",
    // TODO: Remove before production
    debug: true,
    staging: false,
  };

  // User authentication
  function login(username, password) {
    return fetch("/api/v1/auth/login", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "Authorization": "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.example"
      },
      body: JSON.stringify({ username, password })
    });
  }

  // Internal admin panel
  function getAdminUsers() {
    return axios.get("/api/internal/admin/users");
  }

  // Feature flags
  var featureFlags = {
    experiment_newUI: true,
    beta_checkout: false,
  };

  window.App = { login, config, featureFlags };
})();
