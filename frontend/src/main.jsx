import React from "react";
import ReactDOM from "react-dom/client";
import "@fontsource-variable/figtree";
import "@fontsource/ibm-plex-mono/400.css";
import "@fontsource/ibm-plex-mono/500.css";
import "./index.css";
import "./app-layout.css";
import App from "./App.jsx";
import { waitForApi } from "./api/client.js";

// index.html paints the logo; it stays up until the API is awake, then the app replaces it.
const boot = document.querySelector(".boot");
const message = document.getElementById("boot-message");
const say = (text) => { if (message) message.textContent = text; };

let stillWaking;
waitForApi({
  onSlow: () => {
    boot?.setAttribute("data-waking", "");
    say("Waking up the kitchen…");
    stillWaking = setTimeout(() => say("Still warming up. The first visit in a while can take up to a minute."), 15000);
  },
}).then(() => {
  clearTimeout(stillWaking);
  ReactDOM.createRoot(document.getElementById("root")).render(
    <React.StrictMode>
      <App />
    </React.StrictMode>
  );
});
