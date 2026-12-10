const daysSelect = document.getElementById('daysSelect');
const refreshBtn = document.getElementById('refreshBtn');

async function loadPlan() {
  const days = daysSelect.value;
  const res = await fetch(`/api/state?days=${encodeURIComponent(days)}`);
  const data = await res.json();

  document.getElementById('metaSubtitle').textContent =
    `Reference Date: ${data.reference_date} • ${data.foods_count} Foods • ${data.recipes_count} Recipes`;

  const pantryRows = data.pantry
    .map((p) => {
      const cls = p.days_remaining <= 3 ? 'tag-warn' : '';
      return `<tr><td>${p.food_id}</td><td>${p.grams} g</td><td>${p.expires_on}</td><td class="${cls}">${p.days_remaining}d</td></tr>`;
    })
    .join('');
  document.getElementById('pantryWrap').innerHTML =
    `<table><thead><tr><th>Food</th><th>Stock</th><th>Expires</th><th>Left</th></tr></thead><tbody>${pantryRows}</tbody></table>`;

  const plan = data.plan_result;
  document.getElementById('groceryCost').textContent =
    `Estimated Grocery Spend: $${plan.grocery_cost_usd.toFixed(2)} (Total Plan Value: $${plan.total_plan_cost_usd.toFixed(2)})`;

  const groceryRows = plan.grocery_list
    .map(
      (g) =>
        `<tr><td>${g.name}</td><td>${g.needed_g} g</td><td>${g.pantry_g} g</td><td><strong>${g.buy_g} g</strong></td><td>$${g.estimated_cost_usd.toFixed(2)}</td></tr>`
    )
    .join('');
  document.getElementById('groceryWrap').innerHTML =
    groceryRows.length > 0
      ? `<table><thead><tr><th>Item</th><th>Need</th><th>Pantry</th><th>Buy</th><th>Est.</th></tr></thead><tbody>${groceryRows}</tbody></table>`
      : '<p class="muted">Pantry covers all ingredients.</p>';

  document.getElementById('planDaysWrap').innerHTML = plan.plan
    .map((dayObj) => {
      const mealsHtml = dayObj.meals
        .map(
          (m) => `
          <div class="meal-row">
            <strong>${m.slot.toUpperCase()}:</strong> ${m.name}
            <div class="muted">${Math.round(m.nutrients.kcal)} kcal • ${m.nutrients.protein_g.toFixed(1)}g P • $${m.nutrients.cost_usd.toFixed(2)}</div>
          </div>
        `
        )
        .join('');

      const t = dayObj.totals;
      const ok = dayObj.target_report.all_targets_met;
      const status = ok
        ? '<span class="tag-ok">All targets met</span>'
        : '<span class="tag-warn">Check bounds</span>';

      return `
        <div class="day-card">
          <h3>Day ${dayObj.day} — ${status}</h3>
          ${mealsHtml}
          <div class="muted" style="margin-top:8px;">
            Total: ${Math.round(t.kcal)} kcal | P ${t.protein_g.toFixed(1)}g | Fiber ${t.fiber_g.toFixed(1)}g | Vit C ${t.vitamin_c_mg.toFixed(0)}mg | $${t.cost_usd.toFixed(2)}
          </div>
        </div>
      `;
    })
    .join('');
}

refreshBtn.addEventListener('click', loadPlan);
daysSelect.addEventListener('change', loadPlan);
loadPlan();
