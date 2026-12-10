<template>
  <div class="restocking">
    <div class="page-header">
      <h2>{{ t('restocking.title') }}</h2>
      <p>{{ t('restocking.description') }}</p>
    </div>

    <div v-if="loading" class="loading">{{ t('common.loading') }}</div>
    <div v-else-if="error" class="error">{{ error }}</div>
    <div v-else>
      <div class="card budget-card">
        <div class="budget-header">
          <label for="budget-slider" class="budget-label">{{ t('restocking.budget') }}</label>
          <span class="budget-value">{{ formatMoney(budget) }}</span>
        </div>
        <input
          id="budget-slider"
          v-model.number="budget"
          type="range"
          min="0"
          max="50000"
          step="500"
          class="budget-slider"
        />
        <div class="stats-grid">
          <div class="stat-card info">
            <div class="stat-label">{{ t('restocking.budgetUsed') }}</div>
            <div class="stat-value">{{ formatMoney(selectedTotal) }}</div>
          </div>
          <div class="stat-card success">
            <div class="stat-label">{{ t('restocking.budgetRemaining') }}</div>
            <div class="stat-value">{{ formatMoney(budget - selectedTotal) }}</div>
          </div>
          <div class="stat-card warning">
            <div class="stat-label">{{ t('restocking.selectedItems') }}</div>
            <div class="stat-value">{{ selectedItems.length }}</div>
          </div>
          <div class="stat-card">
            <div class="stat-label">{{ t('restocking.orderLeadTime') }}</div>
            <div class="stat-value">{{ t('restocking.daysValue', { count: orderLeadTime }) }}</div>
          </div>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <h3 class="card-title">{{ t('restocking.recommendations') }}</h3>
        </div>
        <div v-if="recommendations.length === 0" class="empty-state">
          {{ t('restocking.noRecommendations') }}
        </div>
        <div v-else class="table-container">
          <table>
            <thead>
              <tr>
                <th>{{ t('restocking.table.sku') }}</th>
                <th>{{ t('restocking.table.itemName') }}</th>
                <th>{{ t('restocking.table.trend') }}</th>
                <th>{{ t('restocking.table.demandGap') }}</th>
                <th>{{ t('restocking.table.quantity') }}</th>
                <th>{{ t('restocking.table.unitCost') }}</th>
                <th>{{ t('restocking.table.lineTotal') }}</th>
                <th>{{ t('restocking.table.leadTime') }}</th>
                <th>{{ t('restocking.table.include') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="rec in recommendations" :key="rec.sku" :class="{ excluded: rec.excluded }">
                <td><strong>{{ rec.sku }}</strong></td>
                <td>{{ translateProductName(rec.name) }}</td>
                <td>
                  <span :class="['badge', rec.trend]">{{ t(`trends.${rec.trend}`) }}</span>
                </td>
                <td>{{ rec.gap }}</td>
                <td><strong>{{ rec.quantity }}</strong></td>
                <td>{{ formatMoney(rec.unitCost, 2) }}</td>
                <td><strong>{{ formatMoney(rec.lineTotal, 2) }}</strong></td>
                <td>{{ rec.leadTime }}</td>
                <td>
                  <input
                    type="checkbox"
                    :checked="!rec.excluded"
                    @change="toggleExcluded(rec.sku)"
                  />
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div class="order-footer">
          <div class="order-total">
            {{ t('restocking.totalCost') }}: <strong>{{ formatMoney(selectedTotal, 2) }}</strong>
          </div>
          <button
            class="place-order-btn"
            :disabled="selectedItems.length === 0 || submitting"
            @click="placeOrder"
          >
            {{ submitting ? t('restocking.submitting') : t('restocking.placeOrder') }}
          </button>
        </div>
        <div v-if="orderSuccess" class="success-message">{{ orderSuccess }}</div>
        <div v-if="orderError" class="error">{{ orderError }}</div>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, onMounted, computed } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'
import { formatCurrency, formatCurrencyWithDecimals } from '../utils/currency'

// Trend priority for ranking: lower number is restocked first
const TREND_RANK = { increasing: 0, stable: 1 }

export default {
  name: 'Restocking',
  setup() {
    const { t, currentCurrency, currentLocale, translateProductName } = useI18n()
    const loading = ref(true)
    const error = ref(null)
    const forecasts = ref([])
    const budget = ref(10000)
    // SKUs the user has unchecked; they are skipped so their budget flows to the next items
    const excludedSkus = ref(new Set())
    const submitting = ref(false)
    const orderSuccess = ref(null)
    const orderError = ref(null)

    const formatMoney = (amount, decimals = 0) => {
      return decimals > 0
        ? formatCurrencyWithDecimals(amount, currentCurrency.value, decimals)
        : formatCurrency(amount, currentCurrency.value)
    }

    const loadForecasts = async () => {
      try {
        loading.value = true
        forecasts.value = await api.getDemandForecasts()
      } catch (err) {
        error.value = 'Failed to load demand forecasts: ' + err.message
      } finally {
        loading.value = false
      }
    }

    // Candidates: items with a positive demand gap, ranked by trend then gap (largest first)
    const rankedCandidates = computed(() => {
      return forecasts.value
        .filter(f => f.trend in TREND_RANK)
        .map(f => ({ ...f, gap: Math.max(f.forecasted_demand - f.current_demand, 0) }))
        .filter(f => f.gap > 0)
        .sort((a, b) => TREND_RANK[a.trend] - TREND_RANK[b.trend] || b.gap - a.gap)
    })

    // Walk the ranked list and fill the budget. Excluded items are listed but consume no budget,
    // so the items after them can be afforded instead.
    const recommendations = computed(() => {
      let remaining = budget.value
      const result = []
      for (const item of rankedCandidates.value) {
        const excluded = excludedSkus.value.has(item.item_sku)
        let quantity = 0
        if (!excluded) {
          // Full gap if affordable, otherwise the largest whole quantity that fits
          quantity = item.gap * item.unit_cost <= remaining
            ? item.gap
            : Math.floor(remaining / item.unit_cost)
        }
        // Items that cannot afford even one unit are dropped, unless excluded (kept so they can be re-checked)
        if (quantity === 0 && !excluded) continue
        const lineTotal = quantity * item.unit_cost
        remaining -= lineTotal
        result.push({
          sku: item.item_sku,
          name: item.item_name,
          trend: item.trend,
          gap: item.gap,
          quantity,
          unitCost: item.unit_cost,
          lineTotal,
          leadTime: item.lead_time_days,
          excluded
        })
      }
      return result
    })

    const selectedItems = computed(() => recommendations.value.filter(r => !r.excluded))

    const selectedTotal = computed(() => {
      return selectedItems.value.reduce((sum, r) => sum + r.lineTotal, 0)
    })

    // The order arrives when the slowest item does
    const orderLeadTime = computed(() => {
      return Math.max(0, ...selectedItems.value.map(r => r.leadTime))
    })

    const toggleExcluded = (sku) => {
      // Replace the Set so the change is reactive
      const next = new Set(excludedSkus.value)
      if (next.has(sku)) next.delete(sku)
      else next.add(sku)
      excludedSkus.value = next
    }

    const formatDate = (dateString) => {
      const date = new Date(dateString)
      if (isNaN(date.getTime())) return '-'
      const locale = currentLocale.value === 'ja' ? 'ja-JP' : 'en-US'
      return date.toLocaleDateString(locale, { year: 'numeric', month: 'short', day: 'numeric' })
    }

    const placeOrder = async () => {
      submitting.value = true
      orderSuccess.value = null
      orderError.value = null
      try {
        const order = await api.createRestockingOrder({
          items: selectedItems.value.map(r => ({ sku: r.sku, quantity: r.quantity })),
          budget: budget.value
        })
        orderSuccess.value = t('restocking.orderSuccess', {
          orderNumber: order.order_number,
          date: formatDate(order.expected_delivery)
        })
      } catch (err) {
        // Backend returns { detail } on 400 (over budget / unknown SKU)
        orderError.value = err.response?.data?.detail || t('restocking.orderFailed')
      } finally {
        submitting.value = false
      }
    }

    onMounted(loadForecasts)

    return {
      t,
      loading,
      error,
      budget,
      recommendations,
      selectedItems,
      selectedTotal,
      orderLeadTime,
      submitting,
      orderSuccess,
      orderError,
      formatMoney,
      toggleExcluded,
      placeOrder,
      translateProductName
    }
  }
}
</script>

<style scoped>
.budget-card {
  padding: 1.5rem;
  margin-bottom: 1.5rem;
}

.budget-header {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  margin-bottom: 0.75rem;
}

.budget-label {
  font-size: 0.875rem;
  font-weight: 600;
  color: var(--color-text-muted);
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.budget-value {
  font-size: 1.5rem;
  font-weight: 700;
  color: var(--color-text);
}

.budget-slider {
  width: 100%;
  margin-bottom: 1.5rem;
  accent-color: var(--color-accent);
}

.budget-card .stats-grid {
  margin-bottom: 0;
}

tr.excluded td {
  color: var(--color-text-muted);
}

.empty-state {
  text-align: center;
  padding: 2rem;
  color: var(--color-text-muted);
  font-size: 0.938rem;
}

.order-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 1rem 1.5rem;
  border-top: 1px solid var(--color-border);
}

.order-total {
  font-size: 1rem;
  color: var(--color-text);
}

.place-order-btn {
  background: var(--color-text);
  color: var(--color-on-accent);
  border: none;
  border-radius: var(--radius-md);
  padding: 0.625rem 1.5rem;
  font-size: 0.875rem;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.2s;
}

.place-order-btn:hover:not(:disabled) {
  background: var(--color-text);
}

.place-order-btn:disabled {
  background: var(--color-border-strong);
  cursor: not-allowed;
}

.success-message {
  background: var(--color-success-soft);
  border: 1px solid var(--color-success);
  color: var(--color-success-text);
  padding: 1rem;
  border-radius: var(--radius-md);
  margin: 0 1.5rem 1.5rem;
  font-size: 0.938rem;
}

.card > .error {
  margin: 0 1.5rem 1.5rem;
}
</style>
