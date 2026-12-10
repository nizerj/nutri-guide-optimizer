const DONUT_RADIUS = 66;
const DONUT_CIRCUMFERENCE = 2 * Math.PI * DONUT_RADIUS;

const PRESETS = {
  balanced: { kcal: 2050, protein: 90, budget: 14 },
  high_protein: { kcal: 2250, protein: 130, budget: 17 },
  budget: { kcal: 1900, protein: 85, budget: 10 },
};

const URGENCY_LABELS = {
  use_first: { text: 'Use First', cls: 'badge-danger' },
  expiring_soon: { text: 'Expiring Soon', cls: 'badge-warn' },
  fresh: { text: 'Fresh', cls: 'badge-ok' },
  expired: { text: 'Expired', cls: 'badge-neutral' },
};

const els = {
  metaSubtitle: document.getElementById('metaSubtitle'),
  dietSelect: document.getElementById('dietSelect'),
  statusBadge: document.getElementById('statusBadge'),
  resetPantryBtn: document.getElementById('resetPantryBtn'),
  refreshBtn: document.getElementById('refreshBtn'),
  arcProtein: document.getElementById('arcProtein'),
  arcCarbs: document.getElementById('arcCarbs'),
  arcFat: document.getElementById('arcFat'),
  donutKcalValue: document.getElementById('donutKcalValue'),
  macroLegend: document.getElementById('macroLegend'),
  progressBarsWrap: document.getElementById('progressBarsWrap'),
  microSummaryWrap: document.getElementById('microSummaryWrap'),
  optimizerBadge: document.getElementById('optimizerBadge'),
  kcalSlider: document.getElementById('kcalSlider'),
  proteinSlider: document.getElementById('proteinSlider'),
  budgetSlider: document.getElementById('budgetSlider'),
  daysSlider: document.getElementById('daysSlider'),
  kcalSliderVal: document.getElementById('kcalSliderVal'),
  proteinSliderVal: document.getElementById('proteinSliderVal'),
  budgetSliderVal: document.getElementById('budgetSliderVal'),
  daysSliderVal: document.getElementById('daysSliderVal'),
  calendarHeading: document.getElementById('calendarHeading'),
  calendarSummaryPill: document.getElementById('calendarSummaryPill'),
  planDaysWrap: document.getElementById('planDaysWrap'),
  pantrySummaryBadges: document.getElementById('pantrySummaryBadges'),
  addPantryForm: document.getElementById('addPantryForm'),
  addFoodSelect: document.getElementById('addFoodSelect'),
  addGramsInput: document.getElementById('addGramsInput'),
  addExpiryInput: document.getElementById('addExpiryInput'),
  pantrySearch: document.getElementById('pantrySearch'),
  pantryWrap: document.getElementById('pantryWrap'),
  groceryCostBadge: document.getElementById('groceryCostBadge'),
  grocerySummary: document.getElementById('grocerySummary'),
  groceryWrap: document.getElementById('groceryWrap'),
  coveredWrap: document.getElementById('coveredWrap'),
  recipeModalBackdrop: document.getElementById('recipeModalBackdrop'),
  modalSlotBadge: document.getElementById('modalSlotBadge'),
  modalTitle: document.getElementById('modalTitle'),
  modalBody: document.getElementById('modalBody'),
  modalCloseBtn: document.getElementById('modalCloseBtn'),
  kcalTargetNote: document.getElementById('kcalTargetNote'),
  proteinTargetNote: document.getElementById('proteinTargetNote'),
  kcalChartWrap: document.getElementById('kcalChartWrap'),
  proteinChartWrap: document.getElementById('proteinChartWrap'),
  recipeCountBadge: document.getElementById('recipeCountBadge'),
  recipeSearchInput: document.getElementById('recipeSearchInput'),
  clearRecipeFiltersBtn: document.getElementById('clearRecipeFiltersBtn'),
  recipeExplorerWrap: document.getElementById('recipeExplorerWrap'),
  printGroceryBtn: document.getElementById('printGroceryBtn'),
  clearCheckedBtn: document.getElementById('clearCheckedBtn'),
  printMetaLine: document.getElementById('printMetaLine'),
};

const GROCERY_STORAGE_KEY = 'nutri-guide:checked-grocery-v1';

function loadCheckedGroceryIds() {
  try {
    const raw = window.localStorage.getItem(GROCERY_STORAGE_KEY);
    if (!raw) return new Set();
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? new Set(parsed.map(String)) : new Set();
  } catch {
    return new Set();
  }
}

function saveCheckedGroceryIds() {
  try {
    window.localStorage.setItem(
      GROCERY_STORAGE_KEY,
      JSON.stringify(Array.from(checkedGroceryIds))
    );
  } catch {
    // Storage unavailable (e.g. private browsing)
  }
}

let appState = null;
let checkedGroceryIds = loadCheckedGroceryIds();
const activeRecipeFilters = {
  vegetarian: false,
  quick: false,
  expiring: false,
};
let optimizeTimer = null;
let activeController = null;
let foodSelectPopulated = false;

function escapeHtml(value) {
  return String(value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function clamp(val, min, max) {
  return Math.max(min, Math.min(max, val));
}

function setStatus(text, mode = 'ok') {
  els.statusBadge.textContent = text;
  els.statusBadge.className = `status-pill${mode !== 'ok' ? ` ${mode}` : ''}`;
}

function addDaysIso(isoDate, offsetDays) {
  const parts = String(isoDate).split('-').map(Number);
  if (parts.length !== 3 || parts.some(Number.isNaN)) {
    return isoDate;
  }
  const dt = new Date(Date.UTC(parts[0], parts[1] - 1, parts[2] + offsetDays));
  return dt.toISOString().slice(0, 10);
}

function getSliderParams() {
  const kcalTarget = Number(els.kcalSlider.value);
  const proteinMin = Number(els.proteinSlider.value);
  const budgetMax = Number(els.budgetSlider.value);
  const days = Number(els.daysSlider.value);
  const diet = els.dietSelect.value || null;
  return {
    days,
    kcal_target: kcalTarget,
    protein_g_min: proteinMin,
    budget_usd_max: budgetMax,
    dietary_preference: diet,
  };
}

function updateSliderReadouts() {
  const kcalVal = Number(els.kcalSlider.value);
  const kcalMin = Math.max(800, Math.round(kcalVal - 250));
  const kcalMax = Math.round(kcalVal + 250);
  els.kcalSliderVal.textContent = `${kcalMin}–${kcalMax} kcal`;
  els.proteinSliderVal.textContent = `≥ ${els.proteinSlider.value} g`;
  els.budgetSliderVal.textContent = `≤ $${Number(els.budgetSlider.value).toFixed(2)} / day`;
  const days = Number(els.daysSlider.value);
  els.daysSliderVal.textContent = `${days} day${days === 1 ? '' : 's'}`;
}

function computeDailyAverages(planResult) {
  const days = planResult.plan || [];
  const count = Math.max(1, days.length);
  const sums = {
    kcal: 0,
    protein_g: 0,
    carbs_g: 0,
    fat_g: 0,
    fiber_g: 0,
    sodium_mg: 0,
    iron_mg: 0,
    vitamin_c_mg: 0,
    cost_usd: 0,
  };
  for (const day of days) {
    for (const key of Object.keys(sums)) {
      sums[key] += Number(day.totals[key] || 0);
    }
  }
  const avgs = {};
  for (const key of Object.keys(sums)) {
    avgs[key] = sums[key] / count;
  }
  return avgs;
}

function renderMacroDonut(avgs) {
  const proteinKcal = avgs.protein_g * 4;
  const carbsKcal = avgs.carbs_g * 4;
  const fatKcal = avgs.fat_g * 9;
  const totalMacroKcal = proteinKcal + carbsKcal + fatKcal;

  const pFrac = totalMacroKcal > 0 ? proteinKcal / totalMacroKcal : 0;
  const cFrac = totalMacroKcal > 0 ? carbsKcal / totalMacroKcal : 0;
  const fFrac = totalMacroKcal > 0 ? fatKcal / totalMacroKcal : 0;

  const pLen = pFrac * DONUT_CIRCUMFERENCE;
  const cLen = cFrac * DONUT_CIRCUMFERENCE;
  const fLen = fFrac * DONUT_CIRCUMFERENCE;

  els.arcProtein.setAttribute('stroke-dasharray', `${pLen.toFixed(2)} ${DONUT_CIRCUMFERENCE.toFixed(2)}`);
  els.arcProtein.setAttribute('stroke-dashoffset', '0');

  els.arcCarbs.setAttribute('stroke-dasharray', `${cLen.toFixed(2)} ${DONUT_CIRCUMFERENCE.toFixed(2)}`);
  els.arcCarbs.setAttribute('stroke-dashoffset', `${(-pLen).toFixed(2)}`);

  els.arcFat.setAttribute('stroke-dasharray', `${fLen.toFixed(2)} ${DONUT_CIRCUMFERENCE.toFixed(2)}`);
  els.arcFat.setAttribute('stroke-dashoffset', `${(-(pLen + cLen)).toFixed(2)}`);

  els.donutKcalValue.textContent = Math.round(avgs.kcal).toLocaleString();

  const legendItems = [
    { label: 'Protein', color: 'var(--protein)', pct: pFrac * 100, grams: avgs.protein_g, kcal: proteinKcal },
    { label: 'Carbs', color: 'var(--carbs)', pct: cFrac * 100, grams: avgs.carbs_g, kcal: carbsKcal },
    { label: 'Fat', color: 'var(--fat)', pct: fFrac * 100, grams: avgs.fat_g, kcal: fatKcal },
  ];

  els.macroLegend.innerHTML = legendItems
    .map(
      (item) => `
      <div class="macro-legend-row">
        <div class="macro-dot-wrap">
          <span class="macro-dot" style="background: ${item.color};"></span>
          <span>${item.label}</span>
        </div>
        <div class="macro-vals">
          <span class="macro-pct">${item.pct.toFixed(0)}%</span>
          <span class="macro-grams">${item.grams.toFixed(1)}g (${Math.round(item.kcal)} kcal)</span>
        </div>
      </div>`
    )
    .join('');
}

function renderProgressBars(data, avgs) {
  const t = data.targets;
  const plan = data.plan_result;

  const kcalOk = avgs.kcal >= t.kcal_min && avgs.kcal <= t.kcal_max;
  const proteinOk = avgs.protein_g >= t.protein_g_min;
  const fiberOk = avgs.fiber_g >= t.fiber_g_min;
  const budgetOk = avgs.cost_usd <= t.budget_usd_max;

  const bars = [
    {
      label: 'Daily Calories',
      text: `${Math.round(avgs.kcal)} / ${Math.round(t.kcal_min)}–${Math.round(t.kcal_max)} kcal`,
      pct: clamp((avgs.kcal / Math.max(1, t.kcal_max)) * 100, 0, 100),
      fillCls: kcalOk ? 'fill-ok' : 'fill-warn',
    },
    {
      label: 'Daily Protein',
      text: `${avgs.protein_g.toFixed(1)} / ≥ ${t.protein_g_min.toFixed(0)} g`,
      pct: clamp((avgs.protein_g / Math.max(1, t.protein_g_min)) * 100, 0, 100),
      fillCls: proteinOk ? 'fill-ok' : 'fill-warn',
    },
    {
      label: 'Daily Fiber',
      text: `${avgs.fiber_g.toFixed(1)} / ≥ ${t.fiber_g_min.toFixed(0)} g`,
      pct: clamp((avgs.fiber_g / Math.max(1, t.fiber_g_min)) * 100, 0, 100),
      fillCls: fiberOk ? 'fill-ok' : 'fill-warn',
    },
    {
      label: 'Daily Meal Cost',
      text: `$${avgs.cost_usd.toFixed(2)} / ≤ $${t.budget_usd_max.toFixed(2)}`,
      pct: clamp((avgs.cost_usd / Math.max(0.01, t.budget_usd_max)) * 100, 0, 100),
      fillCls: budgetOk ? 'fill-ok' : 'fill-danger',
    },
  ];

  els.progressBarsWrap.innerHTML = bars
    .map(
      (b) => `
      <div class="progress-item">
        <div class="progress-head">
          <span class="progress-label">${b.label}</span>
          <span class="progress-values">${b.text}</span>
        </div>
        <div class="progress-track">
          <div class="progress-fill ${b.fillCls}" style="width: ${b.pct.toFixed(1)}%;"></div>
        </div>
      </div>`
    )
    .join('');

  const opt = plan.optimizer || { one_swaps_accepted: 0, two_swaps_accepted: 0, improvement: 0 };
  const totalSwaps = (opt.one_swaps_accepted || 0) + (opt.two_swaps_accepted || 0);
  els.optimizerBadge.textContent = `${totalSwaps} swap${totalSwaps === 1 ? '' : 's'} (+${Number(opt.improvement || 0).toFixed(1)})`;

  els.microSummaryWrap.innerHTML = `
    <div class="kpi-box"><span>Avg Sodium</span><strong>${Math.round(avgs.sodium_mg)} mg</strong></div>
    <div class="kpi-box"><span>Avg Iron</span><strong>${avgs.iron_mg.toFixed(1)} mg</strong></div>
    <div class="kpi-box"><span>Avg Vitamin C</span><strong>${Math.round(avgs.vitamin_c_mg)} mg</strong></div>
    <div class="kpi-box"><span>Pantry Used</span><strong>${Math.round(plan.pantry_used_grams)} g</strong></div>
    <div class="kpi-box"><span>Grocery Spend</span><strong>$${plan.grocery_cost_usd.toFixed(2)}</strong></div>
    <div class="kpi-box"><span>Plan Value</span><strong>$${plan.total_plan_cost_usd.toFixed(2)}</strong></div>
  `;
}

function buildBarChartSvg({
  days,
  values,
  unit,
  barColor,
  warnColor,
  targetMin,
  targetMax,
  targetLine,
  targetLabel,
  ariaLabel,
}) {
  const width = 520;
  const height = 205;
  const pad = { top: 22, right: 16, bottom: 30, left: 46 };
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;

  const maxData = Math.max(1, ...values, targetMax || 0, targetLine || 0);
  const yMax = Math.ceil((maxData * 1.15) / 10) * 10;
  const yScale = (v) => pad.top + plotH - (clamp(v, 0, yMax) / yMax) * plotH;

  const tickCount = 4;
  let gridSvg = '';
  for (let i = 0; i <= tickCount; i += 1) {
    const v = (yMax / tickCount) * i;
    const y = yScale(v);
    gridSvg += `<line class="chart-grid-line" x1="${pad.left}" y1="${y.toFixed(1)}" x2="${width - pad.right}" y2="${y.toFixed(1)}" />`;
    gridSvg += `<text class="chart-axis-text" x="${pad.left - 6}" y="${(y + 3.5).toFixed(1)}" text-anchor="end">${Math.round(v)}</text>`;
  }

  let bandSvg = '';
  if (typeof targetMin === 'number' && typeof targetMax === 'number') {
    const yTop = yScale(targetMax);
    const yBot = yScale(targetMin);
    bandSvg = `<rect class="chart-target-band" x="${pad.left}" y="${yTop.toFixed(1)}" width="${plotW}" height="${Math.max(1, yBot - yTop).toFixed(1)}" />`;
  }

  const n = Math.max(1, days.length);
  const slotW = plotW / n;
  const barW = Math.min(36, Math.max(12, slotW * 0.56));

  let barsSvg = '';
  for (let i = 0; i < days.length; i += 1) {
    const val = values[i];
    const cx = pad.left + slotW * i + slotW / 2;
    const bx = cx - barW / 2;
    const by = yScale(val);
    const bh = Math.max(2, pad.top + plotH - by);

    const meetsTarget =
      typeof targetMin === 'number' && typeof targetMax === 'number'
        ? val >= targetMin && val <= targetMax
        : val >= (targetLine || 0);
    const fill = meetsTarget ? barColor : warnColor;

    barsSvg += `
      <g>
        <rect x="${bx.toFixed(1)}" y="${by.toFixed(1)}" width="${barW.toFixed(1)}" height="${bh.toFixed(1)}" rx="4" fill="${fill}">
          <title>Day ${days[i].day}: ${Math.round(val)} ${unit}</title>
        </rect>
        <text class="chart-val-text" x="${cx.toFixed(1)}" y="${Math.max(pad.top - 4, by - 5).toFixed(1)}" text-anchor="middle">${Math.round(val)}</text>
        <text class="chart-axis-text" x="${cx.toFixed(1)}" y="${height - 10}" text-anchor="middle">D${days[i].day}</text>
      </g>`;
  }

  let targetSvg = '';
  if (typeof targetLine === 'number') {
    const ty = yScale(targetLine);
    targetSvg = `
      <line class="chart-target-line" x1="${pad.left}" y1="${ty.toFixed(1)}" x2="${width - pad.right}" y2="${ty.toFixed(1)}" />
      <text class="chart-target-label" x="${width - pad.right}" y="${Math.max(12, ty - 5).toFixed(1)}" text-anchor="end">${escapeHtml(targetLabel)}</text>`;
  }

  return `
    <svg class="nutrition-svg" viewBox="0 0 ${width} ${height}" role="img" aria-label="${escapeHtml(ariaLabel)}">
      ${gridSvg}
      ${bandSvg}
      ${barsSvg}
      ${targetSvg}
    </svg>`;
}

function renderWeeklyNutritionChart(data) {
  if (!els.kcalChartWrap || !els.proteinChartWrap) return;
  const days = (data.plan_result && data.plan_result.plan) || [];
  const t = data.targets;

  const kcalValues = days.map((d) => Number(d.totals.kcal || 0));
  const proteinValues = days.map((d) => Number(d.totals.protein_g || 0));

  els.kcalTargetNote.textContent = `Target: ${Math.round(t.kcal_min)}–${Math.round(t.kcal_max)} kcal`;
  els.proteinTargetNote.textContent = `Target: ≥ ${Math.round(t.protein_g_min)} g`;

  els.kcalChartWrap.innerHTML = buildBarChartSvg({
    days,
    values: kcalValues,
    unit: 'kcal',
    barColor: '#f59e0b',
    warnColor: '#ef4444',
    targetMin: t.kcal_min,
    targetMax: t.kcal_max,
    targetLine: t.kcal_target,
    targetLabel: `Target ${Math.round(t.kcal_target)} kcal`,
    ariaLabel: 'Daily calories bar chart against calorie target range',
  });

  els.proteinChartWrap.innerHTML = buildBarChartSvg({
    days,
    values: proteinValues,
    unit: 'g',
    barColor: '#38bdf8',
    warnColor: '#f59e0b',
    targetLine: t.protein_g_min,
    targetLabel: `Min ${Math.round(t.protein_g_min)} g`,
    ariaLabel: 'Daily protein bar chart against minimum protein target',
  });
}

function renderRecipeExplorer(data) {
  if (!els.recipeExplorerWrap) return;
  const allRecipes = Object.values(data.recipes || {});
  const query = (els.recipeSearchInput ? els.recipeSearchInput.value : '').trim().toLowerCase();

  const filtered = allRecipes.filter((rec) => {
    if (activeRecipeFilters.vegetarian && !rec.is_vegetarian) {
      return false;
    }
    if (activeRecipeFilters.quick && Number(rec.prep_minutes || 999) >= 15) {
      return false;
    }
    if (activeRecipeFilters.expiring && !rec.uses_expiring_items) {
      return false;
    }
    if (query) {
      const ingText = (rec.ingredients || []).map((i) => i.name.toLowerCase()).join(' ');
      const tagText = (rec.tags || []).join(' ').toLowerCase();
      const hay = `${rec.name} ${rec.meal_slot} ${ingText} ${tagText}`.toLowerCase();
      if (!hay.includes(query)) {
        return false;
      }
    }
    return true;
  });

  const hasActiveFilter =
    Boolean(query) ||
    activeRecipeFilters.vegetarian ||
    activeRecipeFilters.quick ||
    activeRecipeFilters.expiring;

  if (els.clearRecipeFiltersBtn) {
    els.clearRecipeFiltersBtn.classList.toggle('hidden', !hasActiveFilter);
  }
  if (els.recipeCountBadge) {
    els.recipeCountBadge.textContent = `${filtered.length} / ${allRecipes.length} recipes`;
  }

  if (filtered.length === 0) {
    els.recipeExplorerWrap.innerHTML =
      '<p class="muted" style="grid-column: 1 / -1;">No recipes match the current search and filter criteria.</p>';
    return;
  }

  const slotOrder = { breakfast: 0, lunch: 1, dinner: 2, snack: 3 };
  filtered.sort((a, b) => {
    const sa = slotOrder[a.meal_slot] ?? 9;
    const sb = slotOrder[b.meal_slot] ?? 9;
    if (sa !== sb) return sa - sb;
    return a.name.localeCompare(b.name);
  });

  els.recipeExplorerWrap.innerHTML = filtered
    .map((rec) => {
      const n = rec.nutrients_per_serving;
      const badges = [];
      if (rec.is_vegetarian) {
        badges.push('<span class="badge badge-ok">Vegetarian</span>');
      }
      if (Number(rec.prep_minutes) < 15) {
        badges.push(`<span class="badge badge-neutral">${rec.prep_minutes} min</span>`);
      } else {
        badges.push(`<span class="badge badge-neutral">${rec.prep_minutes} min</span>`);
      }
      if (rec.uses_expiring_items) {
        const expList = (rec.expiring_ingredients || []).slice(0, 2).join(', ');
        badges.push(`<span class="badge badge-warn" title="Uses expiring: ${escapeHtml(expList)}">Expiring: ${escapeHtml(expList)}</span>`);
      }
      return `
        <button type="button" class="recipe-card" data-recipe-id="${escapeHtml(rec.id)}">
          <div class="recipe-card-top">
            <span class="slot-tag">${escapeHtml(rec.meal_slot)}</span>
            <span class="meal-kcal">${Math.round(n.kcal)} kcal</span>
          </div>
          <div class="recipe-card-title">${escapeHtml(rec.name)}</div>
          <div class="recipe-card-badges">${badges.join('')}</div>
          <div class="recipe-card-meta">
            P ${n.protein_g.toFixed(1)}g &middot; Fiber ${n.fiber_g.toFixed(1)}g &middot; $${n.cost_usd.toFixed(2)} / serving
          </div>
        </button>`;
    })
    .join('');
}

function renderCalendar(data) {
  const plan = data.plan_result;
  const days = plan.plan || [];
  els.calendarHeading.textContent = `${plan.days}-Day Meal Calendar`;

  const daysMet = days.filter((d) => d.target_report.all_targets_met).length;
  els.calendarSummaryPill.textContent = `${daysMet}/${days.length} days meet all nutrient & budget bounds`;

  els.planDaysWrap.innerHTML = days
    .map((dayObj) => {
      const ok = dayObj.target_report.all_targets_met;
      const missed = Object.values(dayObj.target_report.checks || {}).filter((c) => !c.ok).length;
      const badgeHtml = ok
        ? '<span class="badge badge-ok">Targets Met</span>'
        : `<span class="badge badge-warn">${missed} Check${missed === 1 ? '' : 's'}</span>`;

      const mealsHtml = dayObj.meals
        .map(
          (m) => `
          <button type="button" class="meal-btn" data-recipe-id="${escapeHtml(m.recipe_id)}" data-day="${dayObj.day}">
            <div class="meal-btn-top">
              <span class="slot-tag">${escapeHtml(m.slot)}</span>
              <span class="meal-kcal">${Math.round(m.nutrients.kcal)} kcal</span>
            </div>
            <div class="meal-name">${escapeHtml(m.name)}</div>
            <div class="meal-meta">
              P ${m.nutrients.protein_g.toFixed(1)}g &middot; C ${m.nutrients.carbs_g.toFixed(1)}g &middot; F ${m.nutrients.fat_g.toFixed(1)}g &middot; $${m.nutrients.cost_usd.toFixed(2)}
            </div>
          </button>`
        )
        .join('');

      const t = dayObj.totals;
      return `
        <article class="day-card">
          <div class="day-card-head">
            <h3>Day ${dayObj.day}</h3>
            ${badgeHtml}
          </div>
          <div class="meals-list">${mealsHtml}</div>
          <div class="day-footer">
            <span>P ${Math.round(t.protein_g)}g &middot; Fiber ${Math.round(t.fiber_g)}g</span>
            <span>${Math.round(t.kcal)} kcal &middot; $${t.cost_usd.toFixed(2)}</span>
          </div>
        </article>`;
    })
    .join('');
}

function populateFoodSelect(foods) {
  if (foodSelectPopulated || !Array.isArray(foods) || foods.length === 0) {
    return;
  }
  els.addFoodSelect.innerHTML = foods
    .map((f) => `<option value="${escapeHtml(f.id)}">${escapeHtml(f.name)} (${escapeHtml(f.aisle)})</option>`)
    .join('');
  foodSelectPopulated = true;
}

function renderPantry(data) {
  const pantry = data.pantry || [];
  const counts = { use_first: 0, expiring_soon: 0, fresh: 0, expired: 0 };
  for (const item of pantry) {
    counts[item.urgency] = (counts[item.urgency] || 0) + 1;
  }

  els.pantrySummaryBadges.innerHTML = `
    <span class="badge badge-danger">${counts.use_first} Use First</span>
    <span class="badge badge-warn">${counts.expiring_soon} Expiring Soon</span>
    <span class="badge badge-ok">${counts.fresh} Fresh</span>
    ${counts.expired > 0 ? `<span class="badge badge-neutral">${counts.expired} Expired</span>` : ''}
  `;

  const query = els.pantrySearch.value.trim().toLowerCase();
  const filtered = pantry.filter((item) => {
    if (!query) return true;
    const urgencyLabel = (URGENCY_LABELS[item.urgency] || { text: '' }).text.toLowerCase();
    return (
      item.name.toLowerCase().includes(query) ||
      item.food_id.toLowerCase().includes(query) ||
      item.aisle.toLowerCase().includes(query) ||
      urgencyLabel.includes(query)
    );
  });

  if (filtered.length === 0) {
    els.pantryWrap.innerHTML = '<p class="muted" style="padding: 14px;">No matching pantry items.</p>';
    return;
  }

  const rowsHtml = filtered
    .map((item) => {
      const badge = URGENCY_LABELS[item.urgency] || URGENCY_LABELS.fresh;
      const daysText =
        item.days_remaining < 0
          ? `${Math.abs(item.days_remaining)}d ago`
          : item.days_remaining === 0
            ? 'Today'
            : `${item.days_remaining}d left`;

      return `
        <tr data-food-id="${escapeHtml(item.food_id)}" data-expires-on="${escapeHtml(item.expires_on)}">
          <td class="food-cell">
            <strong>${escapeHtml(item.name)}</strong>
            <span>${escapeHtml(item.aisle)}</span>
          </td>
          <td>
            <div class="qty-editor">
              <button type="button" class="qty-step" data-delta="-50" aria-label="Decrease ${escapeHtml(item.name)} by 50 grams">-50</button>
              <input type="number" class="qty-input" min="0" step="10" value="${Number(item.grams)}" aria-label="Stock grams for ${escapeHtml(item.name)}" />
              <button type="button" class="qty-step" data-delta="50" aria-label="Increase ${escapeHtml(item.name)} by 50 grams">+50</button>
            </div>
          </td>
          <td class="tabular">
            <div>${escapeHtml(item.expires_on)}</div>
            <span class="muted">${escapeHtml(daysText)}</span>
          </td>
          <td><span class="badge ${badge.cls}">${badge.text}</span></td>
          <td>
            <button type="button" class="remove-btn" aria-label="Remove ${escapeHtml(item.name)}">&times;</button>
          </td>
        </tr>`;
    })
    .join('');

  els.pantryWrap.innerHTML = `
    <table>
      <thead>
        <tr>
          <th>Food</th>
          <th>Stock (g)</th>
          <th>Expires</th>
          <th>Urgency</th>
          <th></th>
        </tr>
      </thead>
      <tbody>${rowsHtml}</tbody>
    </table>`;
}

function renderGrocery(data) {
  const grocery = data.grocery_list;
  const plan = data.plan_result;

  els.groceryCostBadge.textContent = `$${grocery.total_estimated_cost_usd.toFixed(2)}`;
  els.grocerySummary.textContent = `${grocery.total_items} item${grocery.total_items === 1 ? '' : 's'} across ${grocery.aisles.length} aisle${grocery.aisles.length === 1 ? '' : 's'} • ${Math.round(grocery.total_buy_grams)} g to buy • Total plan value: $${plan.total_plan_cost_usd.toFixed(2)}`;
  if (els.printMetaLine) {
    els.printMetaLine.textContent = `Plan: ${plan.days} days • Reference Date: ${data.reference_date} • Estimated Grocery Total: $${grocery.total_estimated_cost_usd.toFixed(2)}`;
  }

  if (grocery.aisles.length === 0) {
    els.groceryWrap.innerHTML = '<p class="muted">Pantry stock covers 100% of ingredients for this plan.</p>';
  } else {
    els.groceryWrap.innerHTML = grocery.aisles
      .map((aisleGroup) => {
        const itemsHtml = aisleGroup.items
          .map((item) => {
            const isChecked = checkedGroceryIds.has(item.food_id);
            return `
              <div class="grocery-item${isChecked ? ' checked' : ''}">
                <label class="grocery-check-label">
                  <input type="checkbox" class="grocery-check" data-food-id="${escapeHtml(item.food_id)}" ${isChecked ? 'checked' : ''} />
                  <div>
                    <div><strong>${escapeHtml(item.name)}</strong></div>
                    <div class="muted">Need ${item.needed_g}g &middot; Pantry ${item.pantry_g}g</div>
                  </div>
                </label>
                <div class="grocery-item-meta">
                  <strong>${item.buy_g} g</strong>
                  <span>$${item.estimated_cost_usd.toFixed(2)}</span>
                </div>
              </div>`;
          })
          .join('');

        return `
          <div class="aisle-group">
            <div class="aisle-header">
              <span>${escapeHtml(aisleGroup.aisle)}</span>
              <span class="tabular muted">${aisleGroup.item_count} item${aisleGroup.item_count === 1 ? '' : 's'} &middot; $${aisleGroup.subtotal_usd.toFixed(2)}</span>
            </div>
            <div class="aisle-items">${itemsHtml}</div>
          </div>`;
      })
      .join('');
  }

  const covered = grocery.covered_by_pantry || [];
  if (covered.length === 0) {
    els.coveredWrap.innerHTML = '';
  } else {
    els.coveredWrap.innerHTML = `
      <div class="muted"><strong>Covered by Pantry (${covered.length}):</strong></div>
      <div class="covered-chips">
        ${covered.map((c) => `<span class="covered-chip">${escapeHtml(c.name)} (${c.pantry_g}g)</span>`).join('')}
      </div>`;
  }
}

function renderAll(data) {
  appState = data;
  els.metaSubtitle.textContent =
    `Reference Date: ${data.reference_date} • ${data.foods_count} USDA-Style Foods • ${data.recipes_count} Recipes`;

  populateFoodSelect(data.foods);
  if (!els.addExpiryInput.value && data.reference_date) {
    els.addExpiryInput.value = addDaysIso(data.reference_date, 5);
  }

  const avgs = computeDailyAverages(data.plan_result);
  renderMacroDonut(avgs);
  renderProgressBars(data, avgs);
  renderWeeklyNutritionChart(data);
  renderCalendar(data);
  renderRecipeExplorer(data);
  renderPantry(data);
  renderGrocery(data);
}

function openRecipeModal(recipeId, dayNum) {
  if (!appState || !appState.recipes || !appState.recipes[recipeId]) {
    return;
  }
  const recipe = appState.recipes[recipeId];
  const n = recipe.nutrients_per_serving;
  const totalWeightG = recipe.ingredients.reduce((acc, ing) => acc + Number(ing.grams || 0), 0);

  els.modalSlotBadge.textContent = dayNum ? `${recipe.meal_slot} • Day ${dayNum} • ${recipe.prep_minutes} min` : `${recipe.meal_slot} • ${recipe.prep_minutes} min`;
  els.modalTitle.textContent = recipe.name;

  const pKcal = n.protein_g * 4;
  const cKcal = n.carbs_g * 4;
  const fKcal = n.fat_g * 9;
  const macroSum = Math.max(1, pKcal + cKcal + fKcal);
  const pPct = (pKcal / macroSum) * 100;
  const cPct = (cKcal / macroSum) * 100;
  const fPct = (fKcal / macroSum) * 100;

  const ingredientsHtml = recipe.ingredients
    .map((ing) => {
      const stockText =
        ing.pantry_g >= ing.grams_per_serving
          ? `<span class="badge badge-ok">${ing.pantry_g} g</span>`
          : ing.pantry_g > 0
            ? `<span class="badge badge-warn">${ing.pantry_g} g</span>`
            : '<span class="badge badge-neutral">0 g</span>';
      return `
        <tr>
          <td><strong>${escapeHtml(ing.name)}</strong></td>
          <td class="tabular">${ing.amount} ${escapeHtml(ing.unit)}</td>
          <td class="tabular">${Number(ing.density_g_per_ml).toFixed(2)} g/ml</td>
          <td class="tabular">${Number(ing.grams).toFixed(1)} g</td>
          <td class="tabular"><strong>${Number(ing.grams_per_serving).toFixed(1)} g</strong></td>
          <td>${stockText}</td>
        </tr>`;
    })
    .join('');

  const seenFoods = new Set();
  const subGroups = [];
  for (const ing of recipe.ingredients) {
    if (seenFoods.has(ing.food_id)) continue;
    seenFoods.add(ing.food_id);
    const subs = (appState.substitutions && appState.substitutions[ing.food_id]) || [];
    if (subs.length === 0) continue;

    const optionsHtml = subs
      .map((s) => {
        const pantryTag = s.in_pantry
          ? `<span class="badge badge-ok">In Pantry (${s.pantry_g}g)</span>`
          : '';
        const proteinDelta =
          typeof s.protein_delta_per_100g === 'number'
            ? `<span class="badge badge-neutral">${s.protein_delta_per_100g >= 0 ? '+' : ''}${s.protein_delta_per_100g}g P</span>`
            : '';
        const costDelta =
          typeof s.cost_delta_per_100g === 'number'
            ? `<span class="badge badge-neutral">${s.cost_delta_per_100g >= 0 ? '+' : '-'}$${Math.abs(s.cost_delta_per_100g).toFixed(2)}/100g</span>`
            : '';
        return `
          <div class="sub-option">
            <div>
              <strong>${escapeHtml(s.substitute_name)}</strong> (${s.ratio}x)
              <div class="muted">${escapeHtml(s.notes)}</div>
            </div>
            <div class="sub-deltas">
              ${pantryTag}
              ${proteinDelta}
              ${costDelta}
            </div>
          </div>`;
      })
      .join('');

    subGroups.push(`
      <div class="sub-group">
        <div class="sub-group-title">Swap for ${escapeHtml(ing.name)}</div>
        ${optionsHtml}
      </div>`);
  }

  els.modalBody.innerHTML = `
    <div class="muted">
      Servings: <strong>${recipe.servings}</strong> &middot;
      Cost per serving: <strong>$${n.cost_usd.toFixed(2)}</strong> &middot;
      Total batch weight: <strong>${totalWeightG.toFixed(1)} g</strong>
    </div>

    <div class="modal-section">
      <h3>Macro &amp; Micronutrient Breakdown (Per Serving)</h3>
      <div class="modal-macro-grid">
        <div class="macro-stat"><span>Calories</span><strong>${Math.round(n.kcal)} kcal</strong></div>
        <div class="macro-stat"><span>Protein (${pPct.toFixed(0)}%)</span><strong style="color: var(--protein);">${n.protein_g.toFixed(1)} g</strong></div>
        <div class="macro-stat"><span>Carbs (${cPct.toFixed(0)}%)</span><strong style="color: var(--carbs);">${n.carbs_g.toFixed(1)} g</strong></div>
        <div class="macro-stat"><span>Fat (${fPct.toFixed(0)}%)</span><strong style="color: var(--fat);">${n.fat_g.toFixed(1)} g</strong></div>
      </div>
      <div class="modal-macro-bar" title="Macro calorie split">
        <div style="width: ${pPct.toFixed(1)}%; background: var(--protein);"></div>
        <div style="width: ${cPct.toFixed(1)}%; background: var(--carbs);"></div>
        <div style="width: ${fPct.toFixed(1)}%; background: var(--fat);"></div>
      </div>
      <div class="kpi-strip" style="grid-template-columns: repeat(4, 1fr);">
        <div class="kpi-box"><span>Fiber</span><strong>${n.fiber_g.toFixed(1)} g</strong></div>
        <div class="kpi-box"><span>Sodium</span><strong>${Math.round(n.sodium_mg)} mg</strong></div>
        <div class="kpi-box"><span>Iron</span><strong>${n.iron_mg.toFixed(1)} mg</strong></div>
        <div class="kpi-box"><span>Vitamin C</span><strong>${Math.round(n.vitamin_c_mg)} mg</strong></div>
      </div>
    </div>

    <div class="modal-section">
      <h3>Density-Converted Ingredient Weights</h3>
      <div class="table-scroll">
        <table>
          <thead>
            <tr>
              <th>Ingredient</th>
              <th>Recipe Measure</th>
              <th>Density</th>
              <th>Batch Weight</th>
              <th>Per Serving</th>
              <th>Pantry</th>
            </tr>
          </thead>
          <tbody>${ingredientsHtml}</tbody>
        </table>
      </div>
    </div>

    <div class="modal-section">
      <h3>Substitution Hints${appState.filters.dietary_preference ? ` (${escapeHtml(appState.filters.dietary_preference.replace('_', ' '))})` : ''}</h3>
      <div class="sub-list">
        ${subGroups.length > 0 ? subGroups.join('') : '<p class="muted">No substitutions available for these ingredients under the active dietary filter.</p>'}
      </div>
    </div>
  `;

  els.recipeModalBackdrop.classList.remove('hidden');
  els.recipeModalBackdrop.setAttribute('aria-hidden', 'false');
}

function closeRecipeModal() {
  els.recipeModalBackdrop.classList.add('hidden');
  els.recipeModalBackdrop.setAttribute('aria-hidden', 'true');
}

async function runOptimize() {
  if (activeController) {
    activeController.abort();
  }
  activeController = new AbortController();
  const started = performance.now();
  setStatus('Optimizing...', 'busy');

  try {
    const res = await fetch('/api/optimize', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(getSliderParams()),
      signal: activeController.signal,
    });
    const payload = await res.json();
    if (!res.ok) {
      throw new Error(payload.error || `HTTP ${res.status}`);
    }
    renderAll(payload);
    const elapsed = Math.round(performance.now() - started);
    setStatus(`Optimized (${elapsed} ms)`, 'ok');
  } catch (err) {
    if (err.name === 'AbortError') {
      return;
    }
    setStatus(`Error: ${err.message}`, 'error');
  }
}

function scheduleOptimize() {
  if (optimizeTimer) {
    clearTimeout(optimizeTimer);
  }
  optimizeTimer = setTimeout(runOptimize, 180);
}

async function mutatePantry(actionPayload) {
  setStatus('Updating pantry...', 'busy');
  try {
    const res = await fetch('/api/pantry', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        ...actionPayload,
        ...getSliderParams(),
      }),
    });
    const payload = await res.json();
    if (!res.ok) {
      throw new Error(payload.error || `HTTP ${res.status}`);
    }
    renderAll(payload);
    setStatus('Pantry updated', 'ok');
  } catch (err) {
    setStatus(`Error: ${err.message}`, 'error');
  }
}

async function loadInitialState() {
  updateSliderReadouts();
  setStatus('Loading...', 'busy');
  try {
    const params = getSliderParams();
    const res = await fetch(`/api/state?days=${encodeURIComponent(params.days)}`);
    const payload = await res.json();
    if (!res.ok) {
      throw new Error(payload.error || `HTTP ${res.status}`);
    }
    renderAll(payload);
    setStatus('Ready', 'ok');
  } catch (err) {
    setStatus(`Error: ${err.message}`, 'error');
  }
}

// Event Wiring
for (const slider of [els.kcalSlider, els.proteinSlider, els.budgetSlider, els.daysSlider]) {
  slider.addEventListener('input', () => {
    document.querySelectorAll('.preset-btn').forEach((btn) => btn.classList.remove('active'));
    updateSliderReadouts();
    scheduleOptimize();
  });
}

document.querySelectorAll('.preset-btn').forEach((btn) => {
  btn.addEventListener('click', () => {
    const preset = PRESETS[btn.dataset.preset];
    if (!preset) return;
    document.querySelectorAll('.preset-btn').forEach((b) => b.classList.remove('active'));
    btn.classList.add('active');
    els.kcalSlider.value = preset.kcal;
    els.proteinSlider.value = preset.protein;
    els.budgetSlider.value = preset.budget;
    updateSliderReadouts();
    runOptimize();
  });
});

els.dietSelect.addEventListener('change', runOptimize);
els.refreshBtn.addEventListener('click', runOptimize);
els.resetPantryBtn.addEventListener('click', () => mutatePantry({ action: 'reset' }));

els.planDaysWrap.addEventListener('click', (event) => {
  const btn = event.target.closest('.meal-btn');
  if (!btn) return;
  openRecipeModal(btn.dataset.recipeId, btn.dataset.day);
});

els.modalCloseBtn.addEventListener('click', closeRecipeModal);
els.recipeModalBackdrop.addEventListener('click', (event) => {
  if (event.target === els.recipeModalBackdrop) {
    closeRecipeModal();
  }
});
document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape' && !els.recipeModalBackdrop.classList.contains('hidden')) {
    closeRecipeModal();
  }
});

els.pantrySearch.addEventListener('input', () => {
  if (appState) renderPantry(appState);
});

els.addPantryForm.addEventListener('submit', (event) => {
  event.preventDefault();
  const foodId = els.addFoodSelect.value;
  const grams = Number(els.addGramsInput.value);
  const expiresOn = els.addExpiryInput.value;
  if (!foodId || !Number.isFinite(grams) || grams <= 0 || !expiresOn) {
    return;
  }
  mutatePantry({
    action: 'add',
    food_id: foodId,
    grams,
    expires_on: expiresOn,
  });
});

els.pantryWrap.addEventListener('click', (event) => {
  const row = event.target.closest('tr[data-food-id]');
  if (!row) return;
  const foodId = row.dataset.foodId;
  const expiresOn = row.dataset.expiresOn;

  const stepBtn = event.target.closest('.qty-step');
  if (stepBtn) {
    const input = row.querySelector('.qty-input');
    const current = Number(input ? input.value : 0);
    const delta = Number(stepBtn.dataset.delta || 0);
    const nextGrams = Math.max(0, Math.round(current + delta));
    mutatePantry({ action: 'update', food_id: foodId, expires_on: expiresOn, grams: nextGrams });
    return;
  }

  if (event.target.closest('.remove-btn')) {
    mutatePantry({ action: 'remove', food_id: foodId, expires_on: expiresOn });
  }
});

els.pantryWrap.addEventListener('change', (event) => {
  const input = event.target.closest('.qty-input');
  if (!input) return;
  const row = input.closest('tr[data-food-id]');
  if (!row) return;
  const grams = Math.max(0, Number(input.value));
  if (!Number.isFinite(grams)) return;
  mutatePantry({
    action: 'update',
    food_id: row.dataset.foodId,
    expires_on: row.dataset.expiresOn,
    grams,
  });
});

els.groceryWrap.addEventListener('change', (event) => {
  const checkbox = event.target.closest('.grocery-check');
  if (!checkbox) return;
  const foodId = checkbox.dataset.foodId;
  if (checkbox.checked) {
    checkedGroceryIds.add(foodId);
  } else {
    checkedGroceryIds.delete(foodId);
  }
  saveCheckedGroceryIds();
  const row = checkbox.closest('.grocery-item');
  if (row) {
    row.classList.toggle('checked', checkbox.checked);
  }
});

if (els.printGroceryBtn) {
  els.printGroceryBtn.addEventListener('click', () => {
    window.print();
  });
}

if (els.clearCheckedBtn) {
  els.clearCheckedBtn.addEventListener('click', () => {
    checkedGroceryIds.clear();
    saveCheckedGroceryIds();
    if (appState) renderGrocery(appState);
  });
}

if (els.recipeSearchInput) {
  els.recipeSearchInput.addEventListener('input', () => {
    if (appState) renderRecipeExplorer(appState);
  });
}

document.querySelectorAll('.recipe-filter-btn').forEach((btn) => {
  btn.addEventListener('click', () => {
    const key = btn.dataset.filter;
    if (!(key in activeRecipeFilters)) return;
    activeRecipeFilters[key] = !activeRecipeFilters[key];
    btn.classList.toggle('active', activeRecipeFilters[key]);
    btn.setAttribute('aria-pressed', String(activeRecipeFilters[key]));
    if (appState) renderRecipeExplorer(appState);
  });
});

if (els.clearRecipeFiltersBtn) {
  els.clearRecipeFiltersBtn.addEventListener('click', () => {
    if (els.recipeSearchInput) els.recipeSearchInput.value = '';
    for (const key of Object.keys(activeRecipeFilters)) {
      activeRecipeFilters[key] = false;
    }
    document.querySelectorAll('.recipe-filter-btn').forEach((btn) => {
      btn.classList.remove('active');
      btn.setAttribute('aria-pressed', 'false');
    });
    if (appState) renderRecipeExplorer(appState);
  });
}

if (els.recipeExplorerWrap) {
  els.recipeExplorerWrap.addEventListener('click', (event) => {
    const card = event.target.closest('.recipe-card');
    if (!card) return;
    openRecipeModal(card.dataset.recipeId, null);
  });
}

loadInitialState();
