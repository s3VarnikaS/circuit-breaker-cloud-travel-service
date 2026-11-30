let token = "";
let role = "";
let selectedFlight = null;
let selectedHotel = null;

const $ = (id) => document.getElementById(id);

const auth = () => ({
  Authorization: `Bearer ${token}`
});

async function api(path, options = {}) {
  const response = await fetch(path, options);

  let data;

  try {
    data = await response.json();
  } catch {
    data = { detail: response.statusText };
  }

  if (!response.ok) {
    throw new Error(data.detail || JSON.stringify(data));
  }

  return data;
}


/* LOGIN */

$("loginForm").onsubmit = async (event) => {

  event.preventDefault();

  $("loginMsg").textContent = "Signing in...";

  try {

    const data = await api("/auth/login", {
      method: "POST",
      headers: {
        "Content-Type": "application/json"
      },
      body: JSON.stringify({
        username: $("username").value,
        password: $("password").value
      })
    });

    token = data.access_token;

    const payload = JSON.parse(
      atob(
        token
          .split(".")[1]
          .replace(/-/g, "+")
          .replace(/_/g, "/")
      )
    );

    role = payload.role;

    $("loginCard").classList.add("hidden");
    $("app").classList.remove("hidden");
    $("logout").classList.remove("hidden");

    $("roleBadge").textContent =
      role === "admin" ? "Operations access" : "Traveler";

    $("welcome").textContent =
      role === "admin"
        ? "Operations console"
        : `Hello, ${payload.sub}.`;

    if (role === "admin") {

      $("admin").classList.remove("hidden");

      refreshAdmin();

    } else {

      $("traveler").classList.remove("hidden");

      loadBookings();
    }

  } catch (error) {

    $("loginMsg").textContent = error.message;
  }
};


$("logout").onclick = () => location.reload();


/* SEARCH */

$("searchForm").onsubmit = async (event) => {

  event.preventDefault();

  $("results").className = "empty-state";
  $("results").innerHTML = "Searching available routes...";

  try {

    const from = encodeURIComponent($("from").value);
    const to = encodeURIComponent($("to").value);

    const data = await api(
      `/trips/search?from=${from}&to=${to}`,
      {
        headers: auth()
      }
    );

    $("stale").classList.toggle(
      "hidden",
      !data.stale
    );

    $("stale").textContent = data.stale
      ? "Live availability is temporarily limited. Showing the most recent saved results while the provider recovers."
      : "";

    const flights = data.flights.items || [];
    const hotels = data.hotels.items || [];

    $("results").className = "results-grid";

    $("results").innerHTML = `

      <div class="result-column">

        <h3>Flights</h3>

        ${
          flights.length
            ? flights
                .map(
                  (flight) => `
                    <div class="result selectable-result"
     onclick="toggleFlight('${flight.id}', '${flight.from}', '${flight.to}', ${flight.price}, this)">
                      <div>
                        <strong>${flight.id}</strong>
                        <small>
                          ${flight.from} → ${flight.to}
                        </small>
                      </div>

                      <div class="result-price">
                        ₹${flight.price}
                      </div>
                    </div>
                  `
                )
                .join("")
            : `<p class="empty-state">No flights found.</p>`
        }

      </div>


      <div class="result-column">

        <h3>Stays</h3>

        ${
          hotels.length
            ? hotels
                .map(
                  (hotel) => `
                    <div class="result selectable-result"
     onclick="toggleHotel('${hotel.id}', '${hotel.name}', '${hotel.city}', ${hotel.price}, this)">
                      <div>
                        <strong>${hotel.name}</strong>
                        <small>
                          ${hotel.id} · ${hotel.city}
                        </small>
                      </div>

                      <div class="result-price">
                        ₹${hotel.price}
                      </div>
                    </div>
                  `
                )
                .join("")
            : `<p class="empty-state">No stays found.</p>`
        }

      </div>
    `;

  } catch (error) {

    $("results").className = "empty-state";
    $("results").textContent = error.message;
  }
};

/* TRIP SELECTION */

function toggleFlight(id, from, to, price, element) {

  // If the same flight is clicked again, unselect it
  if (selectedFlight && selectedFlight.id === id) {

    selectedFlight = null;

    element.classList.remove("flight-selected");

    $("flightId").value = "";

    updateSelectedTotal();

    return;
  }

  // Remove any previous flight selection
  document
    .querySelectorAll(".flight-selected")
    .forEach((card) => {
      card.classList.remove("flight-selected");
    });

  // Select the clicked flight
  selectedFlight = {
    id: id,
    from: from,
    to: to,
    price: Number(price)
  };

  element.classList.add("flight-selected");

  $("flightId").value = id;

  updateSelectedTotal();
}
function toggleHotel(id, name, city, price, element) {

  // Clicking the selected hotel again unselects it
  if (selectedHotel && selectedHotel.id === id) {

    selectedHotel = null;

    element.classList.remove("hotel-selected");

    $("hotelId").value = "";

    updateSelectedTotal();

    return;
  }

  // Remove previous hotel selection
  document
    .querySelectorAll(".hotel-selected")
    .forEach((card) => {
      card.classList.remove("hotel-selected");
    });

  // Select this hotel
  selectedHotel = {
    id: id,
    name: name,
    city: city,
    price: Number(price)
  };

  element.classList.add("hotel-selected");

  $("hotelId").value = id;

  updateSelectedTotal();
}


function updateSelectedTotal() {

  const flightPrice =
    selectedFlight ? selectedFlight.price : 0;

  const hotelPrice =
    selectedHotel ? selectedHotel.price : 0;

  $("amount").value =
    flightPrice + hotelPrice;
}


window.toggleFlight = toggleFlight;
window.toggleHotel = toggleHotel;

/* BOOKINGS */

$("bookingForm").onsubmit = async (event) => {

  event.preventDefault();

  if (!selectedFlight) {
    $("bookingMsg").textContent =
      "Please select a flight before confirming your booking.";
    return;
  }

  if (!selectedHotel) {
    $("bookingMsg").textContent =
      "Please select a stay before confirming your booking.";
    return;
  }
  const bookingReference =
  "booking-" + Date.now();

$("idem").value = bookingReference;

  $("bookingMsg").textContent =
    "Confirming your booking...";

  try {

    const data = await api("/bookings", {

      method: "POST",

      headers: {
        ...auth(),
        "Content-Type": "application/json",
        "Idempotency-Key": $("idem").value
      },

      body: JSON.stringify({
        flight_id: $("flightId").value,
        hotel_id: $("hotelId").value,
        amount: Number($("amount").value)
      })

    });

    if (data.status === "CONFIRMED") {

      $("bookingMsg").textContent =
        `Booking #${data.id} confirmed successfully.`;

    } else if (data.status === "PENDING_PAYMENT") {

      $("bookingMsg").textContent =
        `Booking #${data.id} is saved. Payment will be completed when the payment service is available.`;

    } else {

      $("bookingMsg").textContent =
        `Booking #${data.id}: ${data.status}`;
    }

    loadBookings();

  } catch (error) {

    $("bookingMsg").textContent = error.message;
  }
};


async function loadBookings() {

  try {

    const data = await api(
      "/bookings",
      {
        headers: auth()
      }
    );

    if (!data.length) {

      $("bookings").innerHTML =
        `<p class="empty-state">You don't have any bookings yet.</p>`;

      return;
    }

    $("bookings").innerHTML = `

      <table>

        <thead>
          <tr>
            <th>Booking</th>
            <th>Flight</th>
            <th>Stay</th>
            <th>Total</th>
            <th>Status</th>
            <th>Created</th>
          </tr>
        </thead>

        <tbody>

          ${data
            .map(
              (booking) => `
                <tr>
                  <td>#${booking.id}</td>

                  <td>${booking.flight_id}</td>

                  <td>${booking.hotel_id}</td>

                  <td>₹${booking.amount}</td>

                 <td>
  <span class="status ${booking.status}">
    ${booking.status.replaceAll("_", " ")}
  </span>

  ${
    booking.status === "PENDING_PAYMENT"
      ? `<button
           class="retry-payment-btn"
           onclick="retryPayment(${booking.id}, this)">
           Retry payment
         </button>`
      : ""
  }
</td>

                  <td>
                    ${formatDate(booking.created)}
                  </td>
                </tr>
              `
            )
            .join("")}

        </tbody>

      </table>
    `;

  } catch (error) {

    $("bookings").textContent = error.message;
  }
}


function formatDate(value) {

  if (!value) return "—";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return value;
  }

  return date.toLocaleString();
}

async function retryPayment(bookingId, button) {

  button.disabled = true;
  button.textContent = "Retrying...";

  try {

    const data = await api(
      `/bookings/${bookingId}/retry-payment`,
      {
        method: "POST",
        headers: auth()
      }
    );

    if (data.status === "CONFIRMED") {

      $("bookingMsg").textContent =
        `Payment successful. Booking #${bookingId} is now confirmed.`;

    } else if (data.status === "PENDING_PAYMENT") {

      $("bookingMsg").textContent =
        `Payment service is still unavailable. Booking #${bookingId} remains pending.`;

    } else {

      $("bookingMsg").textContent =
        `Booking #${bookingId}: ${data.status}`;
    }

    await loadBookings();

  } catch (error) {

    $("bookingMsg").textContent =
      "Payment retry failed: " + error.message;

    button.disabled = false;
    button.textContent = "Retry payment";
  }
}


window.retryPayment = retryPayment;
$("refreshBookings").onclick = loadBookings;


/* ADMIN CHAOS */

async function setChaos(dependency, mode) {

  await api(
    `/admin/chaos/${dependency}`,
    {
      method: "POST",

      headers: {
        ...auth(),
        "Content-Type": "application/json"
      },

      body: JSON.stringify({
        mode
      })
    }
  );

  refreshAdmin();
}


window.setChaos = setChaos;


/* ADMIN DASHBOARD */

async function refreshAdmin() {

  try {

    const [breakers, metrics, events] =
      await Promise.all([

        api(
          "/breakers",
          {
            headers: auth()
          }
        ),

        api(
          "/metrics",
          {
            headers: auth()
          }
        ),

        api(
          "/events",
          {
            headers: auth()
          }
        )

      ]);


    $("breakers").innerHTML =
      Object.entries(breakers)
        .map(
          ([name, breaker]) => `

            <div class="breaker">

              <div class="breaker-name">
                ${serviceName(name)}
              </div>

              <div class="state ${breaker.state}">
                ${breaker.state.replace("_", " ")}
              </div>

              <small>
                ${breaker.failures}
                consecutive failure${breaker.failures === 1 ? "" : "s"}
              </small>

              <div class="chaos">

                <button
                  onclick="setChaos('${name}', 'ok')"
                >
                  HEALTHY
                </button>

                <button
                  onclick="setChaos('${name}', 'slow')"
                >
                  DELAY
                </button>

                <button
                  onclick="setChaos('${name}', 'down')"
                >
                  OUTAGE
                </button>

              </div>

            </div>
          `
        )
        .join("");


    $("metrics").innerHTML =
      Object.entries(metrics)
        .map(
          ([key, value]) => `

            <div class="metric">

              <b>
                ${
                  typeof value === "number"
                    ? Math.round(value * 100) / 100
                    : value
                }
              </b>

              <span>
                ${friendlyMetric(key)}
              </span>

            </div>
          `
        )
        .join("");


    const breakerEvents =
      events.breaker_events || [];


    $("events").innerHTML =
      breakerEvents.length

        ? breakerEvents
            .map(
              (event) => `

                <div class="event">

                  <b>
                    ${serviceName(event[2])}
                  </b>

                  ${event[3]} → ${event[4]}

                  <br>

                  <small>
                    ${formatDate(event[1])}
                    ·
                    ${event[5]}
                  </small>

                </div>
              `
            )
            .join("")

        : `<p class="empty-state">
             No service transitions recorded yet.
           </p>`;


  } catch (error) {

    $("events").textContent = error.message;
  }
}


function serviceName(name) {

  const names = {
    flights: "Flight service",
    hotels: "Hotel service",
    payments: "Payment service"
  };

  return names[name] || name;
}


function friendlyMetric(key) {

  const names = {
    successful_requests: "Successful requests",
    failed_requests: "Failed requests",
    fast_fail_count: "Fast failures",
    breaker_trips: "Breaker trips",
    retry_count: "Payment retries",
    avg_latency_ms: "Average latency (ms)",
    p95_latency_ms: "P95 latency (ms)",
    recovery_time_seconds: "Recovery time (sec)"
  };

  return names[key] || key.replaceAll("_", " ");
}


$("refreshAdmin").onclick = refreshAdmin;