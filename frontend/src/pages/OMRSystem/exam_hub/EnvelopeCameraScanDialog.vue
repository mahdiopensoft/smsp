<template>
  <custom-dialog
    :model-value="modelValue"
    @update:model-value="closeDialog"
    title="تصوير باركود / QR ملصق المظروف"
    width="560"
  >
    <div class="pa-2 text-center">
      <v-alert v-if="cameraError" type="error" variant="tonal" density="compact" class="mb-3 text-start">
        {{ cameraError }}
      </v-alert>

      <div class="camera-box rounded-lg border overflow-hidden position-relative bg-black">
        <video ref="videoRef" autoplay playsinline muted class="camera-video" />
        <canvas ref="canvasRef" class="d-none" />
        <div v-if="starting" class="camera-overlay d-flex flex-column align-center justify-center text-white">
          <v-progress-circular indeterminate color="white" size="32" class="mb-2" />
          <span class="text-caption">جاري تشغيل الكاميرا...</span>
        </div>
      </div>

      <p class="text-caption text-medium-emphasis mt-2 mb-0">
        وجّه الكاميرا نحو رمز QR أو الباركود المطبوع على ملصق المظروف ثم اضغط «التقاط وقراءة».
      </p>
    </div>

    <template #actions>
      <div class="d-flex justify-end gap-2 w-100">
        <custom-btn type="cancel" variant="outlined" label="إلغاء" :click="() => closeDialog(false)" />
        <custom-btn
          icon="mdi-camera"
          color="primary"
          label="التقاط وقراءة الرمز"
          :disabled="starting || Boolean(cameraError)"
          :loading="capturing"
          :click="captureFrame"
        />
      </div>
    </template>
  </custom-dialog>
</template>

<script setup>
import { ref, watch, onBeforeUnmount } from 'vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  capturing: { type: Boolean, default: false },
})

const emit = defineEmits(['update:modelValue', 'captured'])

const videoRef = ref(null)
const canvasRef = ref(null)
const starting = ref(false)
const cameraError = ref('')
let stream = null

const stopCamera = () => {
  if (stream) {
    stream.getTracks().forEach((t) => t.stop())
    stream = null
  }
}

const startCamera = async () => {
  cameraError.value = ''
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    cameraError.value = 'المتصفح الحالي لا يدعم الوصول المباشر للكاميرا (يمكنك استخدام زر «رفع صورة» أو قارئ باركود USB).'
    return
  }
  starting.value = true
  try {
    stream = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: { ideal: 'environment' }, width: { ideal: 1280 }, height: { ideal: 720 } },
      audio: false,
    })
    if (videoRef.value) {
      videoRef.value.srcObject = stream
    }
  } catch (err) {
    cameraError.value = err?.name === 'NotAllowedError'
      ? 'تم رفض إذن الكاميرا. اسمح للمتصفح بالوصول للكاميرا أو استخدم «رفع صورة».'
      : 'تعذر تشغيل الكاميرا. تأكد من توصيل كاميرا غير مستخدمة من برنامج آخر.'
  } finally {
    starting.value = false
  }
}

const captureFrame = () => {
  const video = videoRef.value
  const canvas = canvasRef.value
  if (!video || !canvas || !video.videoWidth) return
  canvas.width = video.videoWidth
  canvas.height = video.videoHeight
  canvas.getContext('2d').drawImage(video, 0, 0, canvas.width, canvas.height)
  canvas.toBlob(
    (blob) => {
      if (blob) emit('captured', new File([blob], 'envelope_capture.jpg', { type: 'image/jpeg' }))
    },
    'image/jpeg',
    0.92
  )
}

const closeDialog = (val) => {
  if (!val) stopCamera()
  emit('update:modelValue', val)
}

watch(
  () => props.modelValue,
  (open) => {
    if (open) startCamera()
    else stopCamera()
  }
)

onBeforeUnmount(stopCamera)
</script>

<style scoped>
.camera-box { min-height: 280px; display: flex; align-items: center; justify-content: center; }
.camera-video { width: 100%; max-height: 360px; object-fit: cover; display: block; }
.camera-overlay { position: absolute; inset: 0; background: rgba(0, 0, 0, 0.55); }
.gap-2 { gap: 8px; }
</style>
