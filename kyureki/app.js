// ===== Kyūreki App JS =====

// --- Image toggle ---
function showOriginal() {
    document.getElementById('original').classList.add('active');
    document.getElementById('dithered').classList.remove('active');
    document.getElementById('btnOriginal').classList.add('active');
    document.getElementById('btnDithered').classList.remove('active');
}

function showDithered() {
    document.getElementById('dithered').classList.add('active');
    document.getElementById('original').classList.remove('active');
    document.getElementById('btnDithered').classList.add('active');
    document.getElementById('btnOriginal').classList.remove('active');
}

// --- Load Kyūreki data ---
async function loadKyurekiData() {
    try {
        const res = await fetch(`data.json?v=${Date.now()}`);
        const data = await res.json();

        document.getElementById('date').textContent = data.date;
        document.getElementById('rokuyo').textContent = `六曜: ${data.rokuyo}`;
        document.getElementById('season').textContent = `${data.season_name} · ${data.season_english}`;

        // Some seasons have no picture: show just the name
        document.getElementById('season-images').hidden = !data.image;
        if (data.image) {
            document.getElementById('original').src = `${data.image}?v=${Date.now()}`;
            document.getElementById('dithered').src = `${data.dithered_image}?v=${Date.now()}`;
            showDithered();
        }
    } catch (err) {
        console.error("Failed to load Kyūreki data:", err);
    }
}

// --- Background based on local time ---
function updateBackground() {
    const hour = new Date().getHours();
    let bg = '#f5f5f5', text = '#333';

    if (hour >= 6 && hour < 12) { // Morning
        bg = '#fff8dc'; text = '#333';
    } else if (hour >= 12 && hour < 18) { // Afternoon
        bg = '#e0f7ff'; text = '#333';
    } else if (hour >= 18 && hour < 21) { // Evening
        bg = '#ffdab9'; text = '#333';
    } else { // Night
        bg = '#2c3e50'; text = '#fff';
    }

    document.body.style.backgroundColor = bg;
    document.body.style.color = text;
}

// --- Weather graph: the next 24 hours, sized to fit so nothing scrolls ---
const HOUR = 3600;
let weather = null;

// WMO weather codes -> icon
function weatherIcon(code, isDay) {
    if (code === 0) return isDay ? '☀️' : '🌙';
    if (code <= 2) return isDay ? '🌤️' : '🌙';
    if (code === 3) return '☁️';
    if (code <= 48) return '🌫️';
    if (code >= 95) return '⛈️';
    if ((code >= 71 && code <= 77) || code === 85 || code === 86) return '❄️';
    return '🌧️';
}

function periodName(hour) {
    return ['Overnight', 'Morning', 'Afternoon', 'Evening'][Math.floor(hour / 6)];
}

// Smooth line through the points that never overshoots them
function smoothPath(pts) {
    const n = pts.length;
    const slope = [];
    for (let i = 0; i < n - 1; i++) {
        slope.push((pts[i + 1].y - pts[i].y) / (pts[i + 1].x - pts[i].x));
    }
    const tangent = pts.map((_, i) => {
        if (i === 0) return slope[0];
        if (i === n - 1) return slope[n - 2];
        const a = slope[i - 1], b = slope[i];
        return a * b <= 0 ? 0 : 2 * a * b / (a + b);
    });
    let d = `M${pts[0].x},${pts[0].y}`;
    for (let i = 0; i < n - 1; i++) {
        const p = pts[i], q = pts[i + 1], third = (q.x - p.x) / 3;
        d += `C${p.x + third},${p.y + tangent[i] * third} ` +
             `${q.x - third},${q.y - tangent[i + 1] * third} ${q.x},${q.y}`;
    }
    return d;
}

function drawWeather() {
    if (!weather) return;
    const div = document.getElementById('weather-strip');
    const h = weather.hourly;
    const offset = weather.utc_offset_seconds;
    const now = Date.now() / 1000;
    // Hour of day at the forecast location
    const hourOf = (t) => new Date((t + offset) * 1000).getUTCHours();

    // Start on the 3-hour mark at or before now, plus an hour either side to fade out
    const thisHour = h.time.findLastIndex((t) => t <= now);
    const first = thisHour - (hourOf(h.time[thisHour]) % 3) - 1;
    const hours = [];
    for (let i = first; i <= first + 26; i++) {
        hours.push({
            t: h.time[i],
            temp: h.temperature_2m[i],
            code: h.weather_code[i],
            rain: h.precipitation_probability[i],
            day: h.is_day[i],
        });
    }

    const W = div.clientWidth, H = 190;
    const start = hours[0].t, end = hours[hours.length - 1].t;
    const x = (t) => (t - start) / (end - start) * W;
    const temps = hours.map((p) => p.temp);
    const lo = Math.min(...temps), hi = Math.max(...temps);
    // Treat small swings as small: the full height is at least 8 degrees
    const range = Math.max(hi - lo, 8), mid = (hi + lo) / 2;
    const y = (temp) => 125 - (temp - mid) / range * 50;

    let svg = '';

    // Morning / Afternoon / Evening / Overnight, with the peak chance of rain in each
    let from = 0;
    for (let i = 1; i <= hours.length; i++) {
        const atEnd = i === hours.length;
        if (!atEnd && hourOf(hours[i].t) % 6 !== 0) continue;
        const left = x(hours[from].t), right = atEnd ? W : x(hours[i].t);
        if (right - left >= 66) {
            const cx = (left + right) / 2;
            const rain = Math.max(...hours.slice(from, i).map((p) => p.rain ?? 0));
            svg += `<text class="wx-period" x="${cx}" y="14">${periodName(hourOf(hours[from].t))}</text>` +
                   `<text class="wx-rain" x="${cx}" y="31" opacity="${rain >= 20 ? 1 : 0.6}">💧${rain}%</text>`;
        }
        if (!atEnd) svg += `<line class="wx-divider" x1="${right}" x2="${right}" y1="0" y2="${H - 22}"/>`;
        from = i;
    }

    svg += `<line class="wx-now" x1="${x(now)}" x2="${x(now)}" y1="40" y2="${H - 22}"/>`;
    svg += `<path class="wx-line" d="${smoothPath(hours.map((p) => ({ x: x(p.t), y: y(p.temp) })))}"/>`;

    // A dot, temperature and icon every 3 hours
    for (const p of hours) {
        const hour = hourOf(p.t);
        if (hour % 3 !== 0) continue;
        const px = x(p.t), py = y(p.temp);
        const label = `${hour % 12 || 12}${hour < 12 ? 'am' : 'pm'}`;
        svg += `<circle class="wx-dot" cx="${px}" cy="${py}" r="4"/>` +
               `<text class="wx-temp" x="${px}" y="${py - 11}">${Math.round(p.temp)}°</text>` +
               `<text class="wx-icon" x="${px}" y="${py - 28}">${weatherIcon(p.code, p.day)}</text>` +
               `<text class="wx-hour" x="${px}" y="${H - 5}">${label}</text>`;
    }

    const current = Math.round(weather.current.temperature_2m);
    div.innerHTML =
        `<div class="wx-current">${weatherIcon(weather.current.weather_code, weather.current.is_day)} ${current}°C</div>` +
        `<svg class="wx-graph" width="${W}" height="${H}" role="img" ` +
        `aria-label="Next 24 hours: now ${current}°C, low ${Math.round(lo)}°C, high ${Math.round(hi)}°C">${svg}</svg>`;
}

function loadWeather() {
    const weatherDiv = document.getElementById("weather-strip");

    if (!navigator.geolocation) {
        weatherDiv.textContent = "Geolocation not supported";
        return;
    }

    navigator.geolocation.getCurrentPosition(async (pos) => {
        try {
            const { latitude, longitude } = pos.coords;
            const url = `https://api.open-meteo.com/v1/forecast?latitude=${latitude}&longitude=${longitude}` +
                `&hourly=temperature_2m,weather_code,precipitation_probability,is_day` +
                `&current=temperature_2m,weather_code,is_day` +
                `&timezone=auto&timeformat=unixtime&past_days=1&forecast_days=3`;
            const res = await fetch(url);
            if (!res.ok) throw new Error(`HTTP ${res.status}`);
            weather = await res.json();
            drawWeather();
        } catch (err) {
            console.error("Weather fetch failed:", err);
            weatherDiv.textContent = "Weather info unavailable";
        }
    }, (err) => {
        console.error("Geolocation error:", err);
        weatherDiv.textContent = "Unable to get your location";
    });
}

window.addEventListener("resize", drawWeather);

// --- Auto-refresh every hour ---
setInterval(loadKyurekiData, 60 * 60 * 1000);
setInterval(loadWeather, 60 * 60 * 1000);

// --- Initialize ---
window.addEventListener("load", () => {
    updateBackground();
    loadKyurekiData();
    loadWeather();
});
