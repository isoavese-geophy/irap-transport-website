document.documentElement.classList.add("js");

// Mobile menu
const menu = document.querySelector(".menu"), nav = document.getElementById("nav");
menu.addEventListener("click", () =>
  menu.setAttribute("aria-expanded", nav.classList.toggle("open")));

// Home page fare calculator
const calc = document.querySelector(".calc");
if (calc) {
  const update = () => {
    const n = Math.max(parseInt(calc.querySelector("#calc-n").value, 10) || 0, 0);
    const trips = calc.querySelector("#calc-return").checked ? 2 : 1;
    calc.querySelector("output").textContent = "K" + n * trips * calc.dataset.fare;
  };
  calc.addEventListener("input", update);
}

// Booking form estimate
const estimate = document.getElementById("estimate");
if (estimate) {
  const seats = document.getElementById("passengers");
  const update = () => {
    estimate.textContent = "K" + Math.max(parseInt(seats.value, 10) || 0, 0) * estimate.parentElement.dataset.fare;
  };
  seats.addEventListener("input", update);
  update();
}

// Location sharing: nothing is read until the customer taps the button
document.querySelectorAll("[data-location]").forEach((box) => {
  const share = box.querySelector("[data-share]"), clear = box.querySelector("[data-clear]");
  const status = box.querySelector(".loc-status");
  const field = (name) => box.querySelector(`[name="${name}"]`);
  const form = box.closest("form");

  const attached = () => {
    status.textContent = `Location attached (accurate to about ${field("accuracy").value} m).`;
    clear.hidden = Boolean(form.dataset.update);
  };
  if (field("lat").value) attached();

  share.addEventListener("click", () => {
    if (!window.isSecureContext || !navigator.geolocation) {
      status.textContent = "Location sharing is not available on this connection. Please describe your pick-up place instead.";
      return;
    }
    share.disabled = true;
    status.textContent = "Finding your location...";
    navigator.geolocation.getCurrentPosition(async ({ coords }) => {
      field("lat").value = coords.latitude;
      field("lng").value = coords.longitude;
      field("accuracy").value = Math.round(coords.accuracy);
      share.disabled = false;
      if (!form.dataset.update) return attached();
      try {                                  // confirmation page: send straight away
        const reply = await fetch(form.dataset.update, { method: "POST", body: new FormData(form) });
        status.textContent = reply.ok ? "Location sent to our team. Thank you." : "Could not send. Please call us.";
      } catch (error) {
        status.textContent = "Could not send. Check your internet and try again.";
      }
    }, (error) => {
      share.disabled = false;
      status.textContent = error.code === 1
        ? "Location permission was not allowed. You can still send your request."
        : "We could not find your location. Turn on GPS and try again.";
    }, { enableHighAccuracy: true, timeout: 20000, maximumAge: 0 });
  });

  clear.addEventListener("click", () => {
    ["lat", "lng", "accuracy"].forEach((name) => (field(name).value = ""));
    clear.hidden = true;
    status.textContent = "Location removed.";
  });
});
