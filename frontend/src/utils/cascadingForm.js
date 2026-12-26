/**
 * Standard cascading hierarchy mixin for Add/Edit forms using shared-project-v4 <auto-list>.
 *
 * Solves two root causes uniformly across all cascading forms:
 * 1. Provides a deterministic `cascadeFormKey` (`${prefix}-${data?.id || 'new'}`) so
 *    <auto-list> mounts cleanly for each record instead of wiping modelValue on param change.
 * 2. Guards cascading `@update:model-value` handlers with `isHydrating` + previous-value
 *    snapshots so child fields are ONLY cleared when the user genuinely changes a parent.
 */
export function createCascadeMixin({ prefix = "cascade-form", fields = [] } = {}) {
  return {
    data() {
      return {
        isHydrating: false,
        _cascadePrev: {},
      };
    },
    computed: {
      cascadeFormKey() {
        return `${prefix}-${this.data?.id || "new"}`;
      },
    },
    methods: {
      beginCascadeHydration(record, overrides = null) {
        this.isHydrating = true;
        const snapshot = {};
        for (const field of fields) {
          if (overrides && Object.prototype.hasOwnProperty.call(overrides, field)) {
            snapshot[field] = overrides[field] ?? null;
          } else {
            snapshot[field] = record?.[field] ?? null;
          }
        }
        this._cascadePrev = snapshot;
        this.$nextTick(() => {
          this.isHydrating = false;
        });
      },

      setCascadePrev(field, val) {
        this._cascadePrev[field] = val ?? null;
      },

      handleCascadeChange(field, newVal, resetTargets = [], onChanged = null) {
        if (this.isHydrating || !this.data) return false;
        const normalized = newVal ?? null;
        if (this._cascadePrev[field] === normalized) return false;
        this._cascadePrev[field] = normalized;

        for (const target of resetTargets) {
          if (target.startsWith("self.")) {
            const prop = target.slice(5);
            this[prop] = null;
            this._cascadePrev[prop] = null;
          } else {
            this.data[target] = null;
            this._cascadePrev[target] = null;
          }
        }

        if (typeof onChanged === "function") {
          onChanged.call(this, normalized);
        }
        return true;
      },
    },
  };
}
