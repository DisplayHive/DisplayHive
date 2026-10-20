<script setup lang="ts">
import { computed, provide, ref, watch } from 'vue'
import type { DesignForm } from '../../types/designForm'
import { DESIGN_PANELS_OPEN } from './designEditorKeys'
import DesignDefaultColorsPanel from './DesignDefaultColorsPanel.vue'
import DesignAspectRatiosPanel from './DesignAspectRatiosPanel.vue'
import DesignBackdropPanel from './DesignBackdropPanel.vue'
import DesignIndicatorPanel from './DesignIndicatorPanel.vue'
import DesignTransitionPanel from './DesignTransitionPanel.vue'
import DesignEffectPanel from './DesignEffectPanel.vue'
import DesignGlobalStylesPanel from './DesignGlobalStylesPanel.vue'
import DesignCodePanel from './DesignCodePanel.vue'
import DesignPreviewPane from './DesignPreviewPane.vue'
import InputText from 'primevue/inputtext'
import Textarea from 'primevue/textarea'

// The Design dialog's content: a list of sections on the left, the section on screen in the middle and the
// live preview on the right. The panels are the same as before (they keep their own loading and saving);
// only the arrangement changed. A design that is not stored yet has no styling panels: Basics and Code only.
const form = defineModel<DesignForm>('form', { required: true })
const props = defineProps<{ isNew: boolean }>()

provide(DESIGN_PANELS_OPEN, true)

const SECTIONS = [
  { id: 'basics', label: 'Basics', icon: 'pi pi-info-circle', hint: 'Name, colors, ratios', needsSaved: false },
  { id: 'look', label: 'Look', icon: 'pi pi-palette', hint: 'Backdrop, effect, text', needsSaved: true },
  { id: 'motion', label: 'Motion', icon: 'pi pi-play', hint: 'Indicator, transition', needsSaved: true },
  { id: 'code', label: 'Code', icon: 'pi pi-code', hint: 'HTML and CSS', needsSaved: false },
] as const
type SectionId = (typeof SECTIONS)[number]['id']

const sections = computed(() => SECTIONS.filter((s) => !s.needsSaved || !props.isNew))
const active = ref<SectionId>('basics')
// A section that disappears (the design is new) hands over to Basics.
watch(sections, (list) => {
  if (!list.some((s) => s.id === active.value)) active.value = 'basics'
})
</script>

<template>
  <div class="design-editor" data-testid="design-editor">
    <nav class="design-editor-nav" aria-label="Design sections" data-tour="designs-nav">
      <button
        v-for="section in sections"
        :key="section.id"
        type="button"
        class="design-editor-nav-item"
        :class="{ active: active === section.id }"
        :data-tour="`designs-nav-${section.id}`"
        :data-testid="`design-section-${section.id}`"
        :aria-current="active === section.id ? 'true' : undefined"
        @click="active = section.id"
      >
        <i :class="section.icon" aria-hidden="true"></i>
        <span class="design-editor-nav-text">
          <span class="design-editor-nav-label">{{ section.label }}</span>
          <small class="design-editor-nav-hint">{{ section.hint }}</small>
        </span>
      </button>
    </nav>

    <div class="design-editor-main">
      <!-- All sections stay mounted: panels load and save their own data, and switching must not lose a half-edit. -->
      <section v-show="active === 'basics'" class="design-editor-section">
        <div class="field" data-tour="designs-name-fields">
          <label for="design-name">Name</label>
          <InputText id="design-name" v-model="form.name" class="w-full" />
        </div>
        <div class="field">
          <label for="design-description">Description</label>
          <Textarea id="design-description" v-model="form.description" rows="2" class="w-full" />
        </div>
        <template v-if="!isNew">
          <DesignDefaultColorsPanel v-model:form="form" />
          <DesignAspectRatiosPanel v-model:form="form" />
        </template>
      </section>
      <template v-if="!isNew">
        <section v-show="active === 'look'" class="design-editor-section">
          <DesignBackdropPanel v-model:form="form" />
          <DesignEffectPanel v-model:form="form" />
          <DesignGlobalStylesPanel v-model:form="form" />
        </section>
        <section v-show="active === 'motion'" class="design-editor-section">
          <DesignIndicatorPanel v-model:form="form" />
          <DesignTransitionPanel v-model:form="form" />
        </section>
      </template>
      <section v-show="active === 'code'" class="design-editor-section">
        <DesignCodePanel v-model:form="form" />
      </section>
    </div>

    <aside class="design-editor-preview">
      <DesignPreviewPane v-model:form="form" />
    </aside>
  </div>
</template>

<style scoped>
.design-editor {
  display: grid;
  grid-template-columns: 11.5rem minmax(0, 1fr) minmax(18rem, 38%);
  gap: 1rem;
  /* The panes scroll on their own; the dialog's footer stays in view. */
  height: min(72vh, 860px);
  min-height: 24rem;
}

.design-editor-nav {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  overflow-y: auto;
}

.design-editor-nav-item {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  width: 100%;
  padding: 0.55rem 0.7rem;
  border: 1px solid transparent;
  border-radius: 6px;
  background: transparent;
  color: var(--p-text-color, inherit);
  text-align: left;
  cursor: pointer;
}

.design-editor-nav-item:hover {
  background: var(--p-content-hover-background, rgba(127, 127, 127, 0.12));
}

.design-editor-nav-item.active {
  background: var(--p-highlight-background, rgba(59, 130, 246, 0.15));
  color: var(--p-highlight-color, inherit);
  border-color: var(--p-content-border-color, transparent);
}

.design-editor-nav-item:focus-visible {
  outline: 2px solid var(--p-primary-color, #3b82f6);
  outline-offset: 1px;
}

.design-editor-nav-text {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.design-editor-nav-label {
  font-weight: 600;
}

.design-editor-nav-hint {
  color: var(--p-text-muted-color, #666);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.design-editor-main {
  min-width: 0;
  overflow-y: auto;
  padding-right: 0.25rem;
}

.design-editor-section {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.design-editor-preview {
  min-width: 0;
  overflow-y: auto;
}

/* Narrow windows: the list of sections becomes a row on top, the preview goes below the section. */
@media (max-width: 1100px) {
  .design-editor {
    grid-template-columns: minmax(0, 1fr);
    grid-template-rows: auto minmax(0, 1fr) auto;
    height: min(78vh, 900px);
  }

  .design-editor-nav {
    flex-direction: row;
    overflow-x: auto;
    overflow-y: visible;
  }

  .design-editor-nav-item {
    width: auto;
    flex: 0 0 auto;
  }

  .design-editor-nav-hint {
    display: none;
  }

  .design-editor-preview {
    max-height: 40vh;
  }
}
</style>
