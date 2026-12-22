// Map of customers who shared their location
const points = JSON.parse(document.getElementById("points").textContent);
const map = L.map("map").setView([-6.73, 147.0], 11);        // Lae
L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
  maxZoom: 19, attribution: "&copy; OpenStreetMap contributors",
  referrerPolicy: "strict-origin-when-cross-origin"
}).addTo(map);

const markers = {};
points.forEach((p) => {
  const box = document.createElement("div");
  [p.ref + " - " + p.name, p.phone, p.when, p.pickup, "Shared " + p.shared].forEach((text) => {
    const line = document.createElement("div");
    line.textContent = text;                                 // never treat customer text as HTML
    box.appendChild(line);
  });
  const link = document.createElement("a");
  link.href = `https://www.google.com/maps/dir/?api=1&destination=${p.lat},${p.lng}`;
  link.target = "_blank";
  link.rel = "noopener";
  link.textContent = "Get directions";
  box.appendChild(link);
  markers[p.ref] = L.marker([p.lat, p.lng]).addTo(map).bindPopup(box);
  L.circle([p.lat, p.lng], { radius: p.accuracy, weight: 1 }).addTo(map);
});
if (points.length) {
  map.fitBounds(points.map((p) => [p.lat, p.lng]), { padding: [40, 40], maxZoom: 15 });
}

document.querySelectorAll("[data-show]").forEach((button) =>
  button.addEventListener("click", () => {
    const marker = markers[button.dataset.show];
    if (!marker) return;                                     // trip already closed
    document.getElementById("map").scrollIntoView({ behavior: "smooth", block: "center" });
    map.setView(marker.getLatLng(), 16);
    marker.openPopup();
  }));

// Search and filters
const controls = ["search", "f-status", "f-service"].map((id) => document.getElementById(id));
const filter = () => {
  const [q, status, service] = controls.map((c) => c.value.toLowerCase());
  document.querySelectorAll("tr[data-text]").forEach((row) => {
    row.hidden = !row.dataset.text.includes(q) ||
      (status && row.dataset.status.toLowerCase() !== status) ||
      (service && row.dataset.service.toLowerCase() !== service);
  });
};
controls.forEach((c) => c.addEventListener("input", filter));

// Check for new bookings every 30 seconds
const settings = document.getElementById("admin-config");
setInterval(async () => {
  try {
    const reply = await fetch(settings.dataset.url);
    const data = await reply.json();
    if (data.latest !== settings.dataset.latest) document.getElementById("fresh").hidden = false;
  } catch (error) { /* offline or logged out: try again later */ }
}, 30000);
