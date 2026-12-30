#!/bin/sh
# Runs automatically when the container starts: points the page at the backend.
if [ -n "$API_URL" ]; then
  echo "window.API_URL = \"${API_URL}\";" > /usr/share/nginx/html/config.js
fi
