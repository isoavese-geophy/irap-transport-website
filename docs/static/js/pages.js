// GitHub Pages version: send the booking to WhatsApp instead of a server
const form = document.querySelector("form[data-whatsapp]");
const start = document.getElementById("travel_date"), end = document.getElementById("end_date");
const now = new Date();
const today = new Date(now - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
start.min = today;
if (end) {
  end.min = today;
  start.addEventListener("change", () => (end.min = start.value || today));
}

const route = new URLSearchParams(location.search).get("route");
if (route) document.getElementById("route").value = route;

const licence = form.querySelector('[name="licence"]');
if (licence) {
  const type = document.getElementById("route");
  type.addEventListener("change", () => (licence.required = type.value.startsWith("Dry")));
}

form.addEventListener("submit", (event) => {
  event.preventDefault();                       // the browser has already checked the fields
  const labels = {
    name: "Name", phone: "Phone", email: "Email", customer_type: "Customer", route: "Service",
    travel_date: "Date", end_date: "Return date", travel_time: "Time",
    passengers: "Passengers", flight: "Flight", pickup: "Meet at", notes: "Notes",
  };
  const data = new FormData(form);
  const lines = ["Hello IRAP Transport, I would like to book."];
  for (const [key, label] of Object.entries(labels)) {
    if (data.get(key)) lines.push(`${label}: ${data.get(key)}`);
  }
  if (data.get("lat")) {
    lines.push(`My location: https://www.google.com/maps?q=${data.get("lat")},${data.get("lng")}`);
  }
  location.href = `https://wa.me/${form.dataset.whatsapp}?text=${encodeURIComponent(lines.join("\n"))}`;
});
