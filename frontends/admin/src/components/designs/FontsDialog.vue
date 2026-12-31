<script setup lang="ts">
import { ref, computed } from 'vue'
import { useToast } from 'primevue/usetoast'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import DialogTitle from '../ui/DialogTitle.vue'
import { useAck } from '../../composables/useAck'
import { useConfirmAction } from '../../composables/useConfirmAction'
import { useAuthStore } from '../../stores/auth'
import { useFontsStore } from '../../stores/fonts'
import { useRightsStore } from '../../stores/rights'
import { MAX_FONT_UPLOAD_BYTES, uploadFont as uploadFontFile } from '../../utils/design/uploadFont'
import type { CustomFont } from '../../types/models'

// The "Custom Fonts" dialog of the Designs page: upload (name + file), list
// and delete. The list lives in the shared fonts store, so the Font Family
// dropdowns in Global Styles and Container Design update as soon as it changes.
const visible = defineModel<boolean>('visible', { default: false })

const toast = useToast()
const { request } = useAck()
const { confirmDanger } = useConfirmAction()
const authStore = useAuthStore()
const fontsStore = useFontsStore()
const rightsStore = useRightsStore()

const canEdit = computed(() => rightsStore.can('designs.edit'))

const fontFileInput = ref<HTMLInputElement | null>(null)
const fontUploadName = ref('')
const fontUploadFile = ref<File | null>(null)
const fontUploadError = ref('')
const fontUploading = ref(false)
const fontUploadPercent = ref(0)

const resetUploadForm = () => {
  fontUploadFile.value = null
  fontUploadName.value = ''
  fontUploadError.value = ''
  fontUploadPercent.value = 0
  if (fontFileInput.value) fontFileInput.value.value = ''
}

const onFontFileSelected = (event: Event) => {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0] || null
  fontUploadError.value = ''
  if (!file) {
    fontUploadFile.value = null
    return
  }
  const lower = file.name.toLowerCase()
  if (!['.ttf', '.otf', '.woff', '.woff2'].some((ext) => lower.endsWith(ext))) {
    fontUploadError.value = 'Unsupported font file type. Use .ttf, .otf, .woff or .woff2.'
    fontUploadFile.value = null
    input.value = ''
    return
  }
  if (file.size > MAX_FONT_UPLOAD_BYTES) {
    fontUploadError.value = `Font file is too large (max ${MAX_FONT_UPLOAD_BYTES / 1024 / 1024} MB).`
    fontUploadFile.value = null
    input.value = ''
    return
  }
  fontUploadFile.value = file
  if (!fontUploadName.value.trim()) {
    fontUploadName.value = file.name.replace(/\.[^.]+$/, '')
  }
}

const uploadFont = async () => {
  const file = fontUploadFile.value
  const name = fontUploadName.value.trim()
  if (!file || !name || fontUploading.value) return
  fontUploading.value = true
  fontUploadPercent.value = 0
  fontUploadError.value = ''
  try {
    const result = await uploadFontFile(file, name, authStore.authHeader(), (loaded, total) => {
      fontUploadPercent.value = total ? Math.min(100, Math.round((loaded / total) * 100)) : 0
    })
    if (!result.success) {
      fontUploadError.value = result.error || 'Upload failed'
      return
    }
    toast.add({
      severity: 'success',
      summary: 'Font uploaded',
      detail: `"${result.font?.name || name}" is now available in Font Family`,
      life: 3000,
    })
    resetUploadForm()
    fontsStore.fetch()
  } catch (e) {
    fontUploadError.value = (e as Error)?.message || 'Upload failed'
  } finally {
    fontUploading.value = false
  }
}

const deleteFont = (font: CustomFont) => {
  confirmDanger({
    message: `Delete custom font "${font.name}"? Any design using it will fall back to its fallback font.`,
    accept: async () => {
      await request('displayhive:admin:cts:delete_font', { id: font.id }, {
        success: 'Font deleted',
        error: 'Could not delete font',
      })
    },
  })
}

const formatFontSize = (bytes?: number): string => {
  if (!bytes || bytes <= 0) return '—'
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}
</script>

<template>
  <Dialog v-model:visible="visible" modal :style="{ width: '720px', maxWidth: '95vw' }" @hide="resetUploadForm">
    <template #header>
      <DialogTitle icon="pi-language" title="Custom Fonts" />
    </template>
    <p class="fonts-hint">
      Upload your own font files (TTF, OTF, WOFF or WOFF2, max 10 MB each) and pick them from the
      <strong>Font Family</strong> dropdown in Global Styles or a container's Container Design. Each upload is
      one regular face; browsers synthesise bold/italic from it when a style asks for them.
      Only upload fonts you have a licence to use and share — exports include the font files.
    </p>

    <div v-if="canEdit" class="font-upload-row">
      <div class="field">
        <label for="font-upload-name">Font name</label>
        <InputText
          id="font-upload-name"
          v-model="fontUploadName"
          placeholder="e.g. My Brand Sans"
          size="small"
          class="w-full"
        />
      </div>
      <div class="field">
        <label for="font-upload-file">Font file</label>
        <input
          id="font-upload-file"
          ref="fontFileInput"
          type="file"
          accept=".ttf,.otf,.woff,.woff2,font/ttf,font/otf,font/woff,font/woff2"
          class="font-file-input"
          @change="onFontFileSelected"
        />
      </div>
      <Button
        label="Upload"
        icon="pi pi-upload"
        size="small"
        :loading="fontUploading"
        :disabled="!fontUploadFile || !fontUploadName.trim() || fontUploading"
        @click="uploadFont"
      />
    </div>
    <div v-if="fontUploadError" class="font-upload-error" role="alert">{{ fontUploadError }}</div>
    <div v-else-if="fontUploading && fontUploadPercent" class="font-upload-progress">Uploading… {{ fontUploadPercent }}%</div>

    <div v-if="fontsStore.fonts.length" class="font-list">
      <div v-for="f in fontsStore.fonts" :key="f.id" class="font-row">
        <div class="font-row-main">
          <span class="font-row-name">{{ f.name }}</span>
          <span class="font-row-meta">
            {{ f.format.toUpperCase() }} · {{ formatFontSize(f.file_size) }}<template v-if="f.original_filename"> · {{ f.original_filename }}</template>
          </span>
        </div>
        <Button
          v-if="canEdit"
          icon="pi pi-trash"
          text
          size="small"
          severity="danger"
          title="Delete font"
          :aria-label="`Delete font ${f.name}`"
          @click="deleteFont(f)"
        />
      </div>
    </div>
    <div v-else class="empty-state empty-state--compact">
      <i class="pi pi-language"></i>
      <p>No custom fonts uploaded yet.</p>
    </div>
    <template #footer>
      <Button label="Close" text @click="visible = false" />
    </template>
  </Dialog>
</template>

<style scoped>
.fonts-hint {
  margin: 0 0 0.9rem;
  font-size: 0.82rem;
  color: var(--p-text-muted-color, #6b7280);
  line-height: 1.45;
}

.font-upload-row {
  display: flex;
  align-items: flex-end;
  gap: 0.75rem;
  flex-wrap: wrap;
  margin-bottom: 0.5rem;
}

.font-upload-row .field {
  flex: 1 1 200px;
  min-width: 160px;
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
}

.font-upload-row .field label {
  font-size: 0.8rem;
  font-weight: 600;
  color: var(--p-text-muted-color, #6b7280);
}

.font-file-input {
  width: 100%;
  font-size: 0.8rem;
}

.font-upload-error {
  margin: 0.25rem 0 0.75rem;
  color: var(--p-red-500, #dc2626);
  font-size: 0.8rem;
}

.font-upload-progress {
  margin: 0.25rem 0 0.75rem;
  font-size: 0.78rem;
  color: var(--p-text-muted-color, #6b7280);
}

.font-list {
  display: flex;
  flex-direction: column;
  gap: 0.4rem;
  margin-top: 0.75rem;
}

.font-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  padding: 0.45rem 0.6rem;
  border: 1px solid var(--p-content-border-color, #ddd);
  border-radius: 6px;
}

.font-row-main {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.font-row-name {
  font-weight: 600;
  font-size: 0.85rem;
}

.font-row-meta {
  font-size: 0.72rem;
  color: var(--p-text-muted-color, #6b7280);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>
