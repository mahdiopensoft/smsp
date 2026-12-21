<template>
  <div class="exam-pipeline-console">
    <!-- Segmented Circular Stepper Pipeline (Zero Crossing Lines, Clean Node-to-Node Connectors) -->
    <div class="exam-stepper-pipeline pt-1">
      <div class="exam-stepper-track">
        <div
          v-for="(s, idx) in wizardSteps"
          :key="s.value"
          class="exam-stepper-node"
          :class="[
            getStepNodeClasses(s.value),
            {
              'is-clickable': isStepClickable(s.value),
              'prev-completed': idx > 0 && getStepStatus(wizardSteps[idx - 1].value).type === 'completed',
              'prev-error': idx > 0 && getStepStatus(wizardSteps[idx - 1].value).type === 'error',
            }
          ]"
          role="button"
          tabindex="0"
          :aria-current="s.value === currentStep ? 'step' : undefined"
          @click="$emit('stepClick', s.value)"
          @keydown.enter.prevent="$emit('stepClick', s.value)"
        >
          <!-- Circular Node Anchor -->
          <div class="exam-circle-anchor">
            <div class="exam-stepper-circle">
              <!-- Completed: Crisp Emerald Checkmark -->
              <v-icon
                v-if="getStepStatus(s.value).type === 'completed'"
                size="26"
                color="success"
                class="checkmark-pop"
              >
                mdi-check-bold
              </v-icon>

              <!-- Error: Alert Icon -->
              <v-icon
                v-else-if="getStepStatus(s.value).type === 'error'"
                size="26"
              >
                mdi-alert-circle-outline
              </v-icon>

              <!-- Active / Pending: Semantic Step Icon -->
              <v-icon
                v-else
                size="26"
              >
                {{ s.icon }}
              </v-icon>
            </div>
          </div>

          <!-- Clean Node Typography & Inline Status -->
          <div class="exam-node-text mt-3 text-center">
            <div class="exam-node-title font-weight-black">
              {{ s.title }}
            </div>
            <div v-if="s.subtitle" class="exam-node-desc d-none d-lg-block">
              {{ s.subtitle }}
            </div>
            <div class="exam-node-status mt-1">
              <span
                v-if="getStepStatus(s.value).type === 'completed'"
                class="status-completed-text"
              >
                <v-icon size="13" class="me-0.5" color="success">mdi-check</v-icon>
                {{ getStepStatus(s.value).text }}
              </span>
              <span
                v-else-if="getStepStatus(s.value).type === 'error'"
                class="status-error-text"
              >
                <v-icon size="13" class="me-0.5" color="error">mdi-alert-circle-outline</v-icon>
                {{ getStepStatus(s.value).text }}
              </span>
              <span
                v-else-if="getStepStatus(s.value).type === 'active'"
                class="status-active-text"
              >
                {{ getStepStatus(s.value).text }}
              </span>
              <span v-else class="status-pending-text">
                في الانتظار
              </span>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
const props = defineProps({
  currentStep: {
    type: Number,
    required: true
  },
  wizardSteps: {
    type: Array,
    required: true
  },
  wizardProgressPercentage: {
    type: Number,
    default: 0
  },
  examTitle: {
    type: String,
    default: ''
  },
  isEditing: {
    type: Boolean,
    default: false
  },
  getStepNodeClasses: {
    type: Function,
    required: true
  },
  getStepStatus: {
    type: Function,
    required: true
  }
})

defineEmits(['stepClick'])

function isStepClickable(stepVal) {
  return stepVal < props.currentStep || stepVal === props.currentStep + 1 || props.isEditing
}
</script>
