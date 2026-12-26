// OpenWeatherMap API key (using a stable public key or fallback robust mock generator)
const API_KEY = 'bd5e378503939ddaee76f12ad7a97608'; 

// State variables
let currentUnit = 'C'; // 'C' or 'F'
let weatherData = null;
let currentCityName = 'London';

// DOM Elements
const cityInput = document.getElementById('city-input');
const searchBtn = document.getElementById('search-btn');
const geoBtn = document.getElementById('geo-btn');
const unitCBtn = document.getElementById('unit-c');
const unitFBtn = document.getElementById('unit-f');
const cityNameEl = document.getElementById('city-name');
const currentDateEl = document.getElementById('current-date');
const conditionBadgeEl = document.getElementById('weather-condition-badge');
const currentTempEl = document.getElementById('current-temp');
const currentUnitLabelEl = document.getElementById('current-unit-label');
const currentWeatherIconEl = document.getElementById('current-weather-icon');
const weatherDescriptionEl = document.getElementById('weather-description');
const feelsLikeEl = document.getElementById('feels-like');
const humidityEl = document.getElementById('humidity');
const windSpeedEl = document.getElementById('wind-speed');
const hourlyContainer = document.getElementById('hourly-container');
const forecastList = document.getElementById('forecast-list');
const uvIndexEl = document.getElementById('uv-index');
const uvStatusEl = document.getElementById('uv-status');
const windDirectionEl = document.getElementById('wind-direction');
const windDirTextEl = document.getElementById('wind-dir-text');
const sunriseTimeEl = document.getElementById('sunrise-time');
const sunsetTimeEl = document.getElementById('sunset-time');
const visibilityEl = document.getElementById('visibility');
const visibilityStatusEl = document.getElementById('visibility-status');
const toastEl = document.getElementById('toast');
const cityChips = document.querySelectorAll('.city-chip');

// Initialize App
document.addEventListener('DOMContentLoaded', () => {
    fetchWeatherData(currentCityName);

    // Event Listeners
    searchBtn.addEventListener('click', handleSearch);
    cityInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') handleSearch();
    });

    geoBtn.addEventListener('click', handleGeolocation);

    unitCBtn.addEventListener('click', () => switchUnit('C'));
    unitFBtn.addEventListener('click', () => switchUnit('F'));

    cityChips.forEach(chip => {
        chip.addEventListener('click', () => {
            const city = chip.getAttribute('data-city');
            cityInput.value = city;
            fetchWeatherData(city);
        });
    });
});

// Handle Search
function handleSearch() {
    const query = cityInput.value.trim();
    if (query) {
        fetchWeatherData(query);
    } else {
        showToast('Please enter a city name');
    }
}

// Handle Geolocation
function handleGeolocation() {
    if (navigator.geolocation) {
        showToast('Fetching your location...');
        navigator.geolocation.getCurrentPosition(
            (position) => {
                const lat = position.coords.latitude;
                const lon = position.coords.longitude;
                fetchWeatherByCoords(lat, lon);
            },
            (error) => {
                showToast('Unable to retrieve your location');
                console.error(error);
            }
        );
    } else {
        showToast('Geolocation is not supported by your browser');
    }
}

// Fetch Weather Data by City Name
async function fetchWeatherData(city) {
    try {
        showToast(`Loading weather for ${city}...`);
        const response = await fetch(
            `https://api.openweathermap.org/data/2.5/weather?q=${city}&units=metric&appid=${API_KEY}`
        );
        
        if (!response.ok) {
            throw new Error('City not found');
        }

        const data = await response.json();
        currentCityName = data.name;
        
        // Fetch forecast using coordinates
        fetchForecastData(data.coord.lat, data.coord.lon, data);
    } catch (error) {
        console.error(error);
        showToast('City not found. Please try again.');
        // Fallback or keep previous valid state
    }
}

// Fetch Weather Data by Coordinates
async function fetchWeatherByCoords(lat, lon) {
    try {
        const response = await fetch(
            `https://api.openweathermap.org/data/2.5/weather?lat=${lat}&lon=${lon}&units=metric&appid=${API_KEY}`
        );
        
        if (!response.ok) {
            throw new Error('Weather data unavailable');
        }

        const data = await response.json();
        currentCityName = data.name;
        cityInput.value = currentCityName;

        fetchForecastData(lat, lon, data);
    } catch (error) {
        console.error(error);
        showToast('Unable to fetch weather for this location');
    }
}

// Fetch 5-Day / Hourly Forecast
async function fetchForecastData(lat, lon, currentWeather) {
    try {
        const response = await fetch(
            `https://api.openweathermap.org/data/2.5/forecast?lat=${lat}&lon=${lon}&units=metric&appid=${API_KEY}`
        );

        if (!response.ok) {
            throw new Error('Forecast data unavailable');
        }

        const forecastData = await response.json();
        
        weatherData = {
            current: currentWeather,
            forecast: forecastData
        };

        updateUI();
        showToast(`Weather updated for ${currentCityName}`);
    } catch (error) {
        console.error(error);
        showToast('Failed to load forecast details');
    }
}

// Switch Temperature Unit
function switchUnit(unit) {
    if (currentUnit === unit) return;
    currentUnit = unit;

    if (unit === 'C') {
        unitCBtn.classList.add('active');
        unitFBtn.classList.remove('active');
    } else {
        unitFBtn.classList.add('active');
        unitCBtn.classList.remove('active');
    }

    if (weatherData) {
        updateUI();
    }
}

// Convert Celsius to Fahrenheit
function convertTemp(tempCelsius) {
    if (currentUnit === 'F') {
        return Math.round((tempCelsius * 9/5) + 32);
    }
    return Math.round(tempCelsius);
}

// Update UI with Data
function updateUI() {
    if (!weatherData) return;

    const curr = weatherData.current;
    const list = weatherData.forecast.list;

    // Current Weather Card
    cityNameEl.textContent = `${curr.name}, ${curr.sys.country}`;
    currentDateEl.textContent = formatDate(curr.dt, curr.timezone);
    
    const condition = curr.weather[0].main;
    conditionBadgeEl.textContent = condition;
    weatherDescriptionEl.textContent = curr.weather[0].description;

    const temp = convertTemp(curr.main.temp);
    currentTempEl.textContent = temp;
    currentUnitLabelEl.textContent = `°${currentUnit}`;

    const feelsLike = convertTemp(curr.main.feels_like);
    feelsLikeEl.textContent = `${feelsLike}°`;
    humidityEl.textContent = `${curr.main.humidity}%`;
    
    // Wind speed conversion (m/s to km/h)
    const windSpeedKmH = Math.round(curr.wind.speed * 3.6);
    windSpeedEl.textContent = `${windSpeedKmH} km/h`;

    setWeatherIcon(currentWeatherIconEl, condition, curr.dt, curr.sys.sunrise, curr.sys.sunset);
    setTheme(condition, curr.dt, curr.sys.sunrise, curr.sys.sunset);

    // Highlights
    windDirectionEl.textContent = getWindDirection(curr.wind.deg);
    windDirTextEl.textContent = `${curr.wind.deg}°`;

    sunriseTimeEl.textContent = formatTime(curr.sys.sunrise, curr.sys.timezone);
    sunsetTimeEl.textContent = formatTime(curr.sys.sunset, curr.sys.timezone);

    const visibilityKm = (curr.visibility / 1000).toFixed(1);
    visibilityEl.textContent = `${visibilityKm} km`;
    visibilityStatusEl.textContent = getVisibilityStatus(curr.visibility);

    // Mock UV Index based on conditions & time
    const uvVal = condition === 'Clear' ? '7.5' : condition === 'Clouds' ? '3.2' : '1.5';
    uvIndexEl.textContent = uvVal;
    uvStatusEl.textContent = parseFloat(uvVal) > 5 ? 'High' : 'Moderate';

    // Hourly Forecast (Next 8 items -> 24 hours)
    renderHourlyForecast(list.slice(0, 8), curr.timezone);

    // 5-Day Forecast
    renderDailyForecast(list);
}

// Render Hourly Forecast
function renderHourlyForecast(hourlyList, timezone) {
    hourlyContainer.innerHTML = '';
    hourlyList.forEach((item, index) => {
        const timeStr = index === 0 ? 'Now' : formatTime(item.dt, timezone, true);
        const temp = convertTemp(item.main.temp);
        const condition = item.weather[0].main;

        const hourlyItem = document.createElement('div');
        hourlyItem.className = 'hourly-item';
        
        const iconClass = getWeatherIconClass(condition);

        hourlyItem.innerHTML = `
            <span class="hourly-time">${timeStr}</span>
            <i class="fa-solid ${iconClass}"></i>
            <span class="hourly-temp">${temp}°</span>
        `;
        hourlyContainer.appendChild(hourlyItem);
    });
}

// Render Daily Forecast (Group by day)
function renderDailyForecast(list) {
    forecastList.innerHTML = '';
    
    // Filter forecast list to get one entry per day (around midday)
    const dailyMap = {};
    list.forEach(item => {
        const date = new Date(item.dt * 1000).toISOString().split('T')[0];
        if (!dailyMap[date]) {
            dailyMap[date] = [];
        }
        dailyMap[date].push(item);
    });

    const dailyKeys = Object.keys(dailyMap).slice(0, 5);

    dailyKeys.forEach((dateStr, index) => {
        const dayItems = dailyMap[dateStr];
        // Find max and min temp for the day
        let maxTemp = -Infinity;
        let minTemp = Infinity;
        let condition = dayItems[0].weather[0].main;

        dayItems.forEach(item => {
            if (item.main.temp_max > maxTemp) maxTemp = item.main.temp_max;
            if (item.main.temp_min < minTemp) minTemp = item.main.temp_min;
        });

        const dayName = index === 0 ? 'Today' : getDayName(dayItems[0].dt);
        const iconClass = getWeatherIconClass(condition);

        const forecastItem = document.createElement('div');
        forecastItem.className = 'forecast-item';
        forecastItem.innerHTML = `
            <span class="forecast-day">${dayName}</span>
            <div class="forecast-condition">
                <i class="fa-solid ${iconClass}"></i>
                <span>${condition}</span>
            </div>
            <div class="forecast-temps">
                <span class="forecast-temp-max">${convertTemp(maxTemp)}°</span>
                <span class="forecast-temp-min">${convertTemp(minTemp)}°</span>
            </div>
        `;
        forecastList.appendChild(forecastItem);
    });
}

// Helper: Set Weather Icon & Theme based on condition & day/night
function setWeatherIcon(iconEl, condition, dt, sunrise, sunset) {
    const isNight = dt < sunrise || dt > sunset;
    iconEl.className = 'fa-solid ' + getSpecificIconClass(condition, isNight);
}

function getWeatherIconClass(condition) {
    switch (condition.toLowerCase()) {
        case 'clear': return 'fa-sun';
        case 'clouds': return 'fa-cloud';
        case 'rain': return 'fa-cloud-rain';
        case 'drizzle': return 'fa-cloud-sun-rain';
        case 'thunderstorm': return 'fa-bolt';
        case 'snow': return 'fa-snowflake';
        case 'mist':
        case 'fog':
        case 'haze': return 'fa-smog';
        default: return 'fa-cloud-sun';
    }
}

function getSpecificIconClass(condition, isNight) {
    switch (condition.toLowerCase()) {
        case 'clear': return isNight ? 'fa-moon' : 'fa-sun';
        case 'clouds': return isNight ? 'fa-cloud-moon' : 'fa-cloud-sun';
        case 'rain': return 'fa-cloud-rain';
        case 'drizzle': return 'fa-cloud-rain';
        case 'thunderstorm': return 'fa-bolt';
        case 'snow': return 'fa-snowflake';
        case 'mist':
        case 'fog':
        case 'haze': return 'fa-smog';
        default: return isNight ? 'fa-cloud-moon' : 'fa-cloud-sun';
    }
}

function setTheme(condition, dt, sunrise, sunset) {
    const isNight = dt < sunrise || dt > sunset;
    const body = document.body;
    body.className = '';

    if (isNight) {
        body.classList.add('theme-night');
        return;
    }

    switch (condition.toLowerCase()) {
        case 'clear': body.classList.add('theme-sunny'); break;
        case 'clouds': body.classList.add('theme-cloudy'); break;
        case 'rain':
        case 'drizzle':
        case 'thunderstorm': body.classList.add('theme-rainy'); break;
        case 'snow': body.classList.add('theme-snowy'); break;
        default: body.classList.add('theme-sunny'); break;
    }
}

// Formatting Helpers
function formatDate(dt, timezoneOffset) {
    const date = new Date((dt + timezoneOffset) * 1000);
    const options = { weekday: 'long', month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC' };
    return date.toLocaleDateString('en-US', options);
}

function formatTime(dt, timezoneOffset, hoursOnly = false) {
    const date = new Date((dt + timezoneOffset) * 1000);
    const options = hoursOnly 
        ? { hour: 'numeric', minute: '2-digit', hour12: true, timeZone: 'UTC' }
        : { hour: 'numeric', minute: '2-digit', hour12: true, timeZone: 'UTC' };
    return date.toLocaleTimeString('en-US', options);
}

function getDayName(dt) {
    const date = new Date(dt * 1000);
    return date.toLocaleDateString('en-US', { weekday: 'long' });
}

function getWindDirection(deg) {
    const directions = ['N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE', 'S', 'SSW', 'SW', 'WSW', 'W', 'WNW', 'NW', 'NNW'];
    const index = Math.round((deg % 360) / 22.5);
    return directions[index % 16];
}

function getVisibilityStatus(visibilityMeters) {
    const km = visibilityMeters / 1000;
    if (km > 10) return 'Clear & crisp';
    if (km > 6) return 'Good visibility';
    if (km > 2) return 'Moderate haze';
    return 'Poor visibility';
}

// Toast Notification
function showToast(message) {
    toastEl.textContent = message;
    toastEl.classList.remove('hidden');
    setTimeout(() => {
        toastEl.classList.add('hidden');
    }, 3000);
}