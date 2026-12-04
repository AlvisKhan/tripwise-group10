const $ = id => document.getElementById(id);
const interests = ['beach', 'culture', 'adventure', 'nature', 'food', 'nightlife'];
const esc = value => String(value).replace(/[&<>"']/g, char => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
})[char]);
const countries = ['All countries','Australia','Brazil','Canada','China','France','India','Italy','Japan','Mexico','Morocco','South Africa','Spain','Thailand','USA'];
$('country').replaceChildren(...countries.map(country => new Option(country, country)));
$('country').value = 'India';
for (const [index, interest] of interests.entries()) {
  const value = [85, 65, 40, 50, 60, 35][index];
  $('interests').insertAdjacentHTML('beforeend', `
    <div class="interest"><label for="p-${interest}">${interest[0].toUpperCase() + interest.slice(1)}</label>
    <input id="p-${interest}" type="range" min="0" max="100" value="${value}" data-interest="${interest}">
    <output for="p-${interest}" id="v-${interest}">${value}%</output></div>`);
}
$('interests').oninput = event => {
  $(`v-${event.target.dataset.interest}`).value = `${event.target.value}%`;
};
async function post(path, payload) {
  const response = await fetch(path, {
    method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload),
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error);
  return result;
}
let toastTimer;
function notify(message) {
  $('toast').textContent = message;
  $('toast').style.display = 'block';
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => $('toast').style.display = 'none', 3200);
}
let activeProfile;
$('trip').onsubmit = async event => {
  event.preventDefault();
  const profile = $('profile').value.trim();
  const request = {
    profile, days: +$('days').value, stay: $('price').value, country: $('country').value,
    preferences: Object.fromEntries(interests.map(interest => [interest, +$(`p-${interest}`).value])),
  };
  $('submit').disabled = true;
  try {
    const data = await post('/recommendations', request);
    activeProfile = profile;
    $('itinerary').hidden = true;
    $('saved').hidden = true;
    $('results').className = 'panel';
    $('results').innerHTML = `<div class="results-heading"><h2>Recommended destinations</h2></div>
      <p class="notice">${data.cold_start ? 'Cold start · 0 recorded feedback' : `Personalized ranking · ${data.feedback} recorded feedback`}</p>
      <p class="notice">IEEE Travel Recommendation Dataset · ${data.stats.destinations} destinations · ${data.stats.unique_ratings.toLocaleString()} ratings after deduplication</p>
      <div class="destination-cards">${data.results.map((row, index) => `
        <article class="destination-card" data-rec="${row.rec_id}">
          <div class="destination-cover">
            <div class="destination-cover-top">
              <span class="destination-country">${esc(row.country)}</span>
              <span class="destination-rank" aria-label="Recommendation rank ${index + 1} of ${data.results.length}">${index === 0 ? 'Top pick · #1' : `#${index + 1}`}</span>
            </div>
            <h3>${esc(row.name)}</h3>
          </div>
          <div class="destination-body">
            <div class="destination-facts">
              <span>${esc(row.price_level)}</span>
              <span aria-label="${row.rating === null ? 'No historical rating' : `Historical rating ${row.rating.toFixed(2)} out of 5 from ${row.rating_count} ratings`}" title="Historical dataset rating">${row.rating === null ? 'Unrated' : `<strong>${row.rating.toFixed(2)}</strong>/5 <span>(${row.rating_count})</span>`}</span>
            </div>
            <ul class="activity-tags" aria-label="Available activities">${row.activities.map(activity => `<li>${esc(activity)}</li>`).join('')}</ul>
            <div class="destination-controls">
              <div class="actions" aria-label="Recommendation feedback">
                <button data-action="Like">Like</button><button data-action="Save">Save</button><button data-action="Reject">Reject</button>
              </div>
              <span class="destination-status" data-status role="status"></span>
              <button class="build-itinerary" data-action="itinerary">Build itinerary <span aria-hidden="true">→</span></button>
            </div>
          </div>
        </article>`).join('')}</div>${data.results.length ? '' : '<p>No destinations match these filters.</p>'}`;
  } catch (error) {
    notify(error.message);
  } finally {
    $('submit').disabled = false;
  }
};
function planMarkup(plan) {
  return `<h2>${esc(plan.name)} · ${esc(plan.country)}</h2>
    <p class="notice">${esc(plan.price_level)} · Suggested time blocks. The dataset supplies activities and price tiers.</p>
    ${plan.days.map(day => `<article class="day"><h2>Day ${day.day}</h2>
      ${day.activities.map(item => `<div class="event"><span class="time">${item.time}</span><strong>${esc(item.name)}</strong></div>`).join('') ||
        '<div class="event"><span></span><span>Free day · no additional dataset activity</span></div>'}</article>`).join('')}`;
}
$('results').onclick = async event => {
  const button = event.target.closest('button[data-action]');
  if (!button) return;
  const card = button.closest('[data-rec]');
  const payload = {profile: activeProfile, rec_id: card.dataset.rec};
  const action = button.dataset.action;
  button.disabled = true;
  try {
    if (action === 'itinerary') {
      if (!$('days').reportValidity()) return;
      const plan = await post('/itineraries', {...payload, days: +$('days').value});
      $('itinerary').className = 'panel';
      $('itinerary').innerHTML = planMarkup(plan);
      $('itinerary').hidden = false;
      $('itinerary').scrollIntoView({block: 'start', behavior: 'instant'});
    } else {
      await post('/feedback', {...payload, action});
      card.querySelectorAll('button').forEach(control => {
        if (control.dataset.action !== 'itinerary' || action === 'Reject') control.disabled = true;
      });
      card.querySelector('[data-status]').textContent = 'Feedback saved';
      notify('Feedback saved. Find destinations again to see the updated ranking.');
    }
  } catch (error) {
    notify(error.message);
    button.disabled = false;
  } finally {
    if (action === 'itinerary') button.disabled = false;
  }
};
$('history').onclick = async () => {
  try {
    const {saved, plans} = await post('/history', {profile: $('profile').value.trim()});
    $('saved').innerHTML = `<h2>Saved places and itineraries</h2>
      <ul>${saved.map(row => `<li>${esc(row.name)} · ${esc(row.country)}</li>`).join('')}</ul>
      ${plans.map(plan => `<details><summary>${esc(plan.name)} · ${plan.days.length} days</summary>${planMarkup(plan)}</details>`).join('')}
      ${saved.length || plans.length ? '' : '<p class="notice">This profile has no saved places or itineraries.</p>'}`;
    $('saved').hidden = false;
    $('saved').scrollIntoView({block: 'start', behavior: 'instant'});
  } catch (error) {
    notify(error.message);
  }
};
