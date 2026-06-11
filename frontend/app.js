// frontend/app.js
const API = "http://localhost:8000";
const img = document.getElementById("stream");
const earEl = document.getElementById("ear");
const thrEl = document.getElementById("thr");
const cntEl = document.getElementById("cnt");
const fpsEl = document.getElementById("fps");
const bar = document.getElementById("ear-bar");
const chip = document.getElementById("status-chip");

document.getElementById("start").onclick = async () => {
  await fetch(API + "/start", {method:"POST"});
  img.src = API + "/video?ts=" + Date.now(); // cache-bust
  chip.textContent = "RUNNING";
  chip.style.background = "#13251c";
  statusLoop();
};
document.getElementById("stop").onclick = async () => {
  await fetch(API + "/stop", {method:"POST"});
  img.src = "";
  chip.textContent = "STOPPED";
  chip.style.background = "#2a1517";
};

async function statusLoop(){
  while (img.src && img.src.startsWith(API + "/video")) {
    try{
      const s = await fetch(API + "/status").then(r => r.json());
      earEl.textContent = s.ear.toFixed(3);
      thrEl.textContent = s.threshold.toFixed(2);
      cntEl.textContent = s.counter.toString();
      fpsEl.textContent = s.fps.toFixed(1);

      // map EAR 0.10-0.40 => 0-100%
      const pct = Math.max(0, Math.min(1, (s.ear - 0.10) / (0.40 - 0.10)));
      bar.style.width = (pct*100).toFixed(0) + "%";

      if (s.state === "DROWSY!") {
        chip.textContent = "DROWSY!";
        chip.style.background = "#3a1212";
      } else if (s.state.startsWith("BLINK")) {
        chip.textContent = "BLINK/LOW";
        chip.style.background = "#2b2a12";
      } else {
        chip.textContent = "AWARE";
        chip.style.background = "#13251c";
      }
    }catch(e){ /* ignore transient errors */ }
    await new Promise(r => setTimeout(r, 200));
  }
}
