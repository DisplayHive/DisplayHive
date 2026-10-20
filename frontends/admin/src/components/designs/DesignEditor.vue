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
import SectionNav from '../ui/SectionNav.vue'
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

const sections = computed(() => SECTIONS.filter((s) => !s.needsSaved || !props.isNew))
const active = ref<string>('basics')
// A section that disappears (the design is new) hands over to Basics.
watch(sections, (list) => {
  if (!list.some((s) => s.id === active.value)) active.value = 'basics'
})
</script>

<template>
  <div class="design-editor" data-testid="design-editor">
    <SectionNav
      v-model="active"
      class="design-editor-nav"
      :sections="sections"
      label="Design sections"
      tour-prefix="designs-nav"
      test-prefix="design-section"
      data-tour="designs-nav"
    />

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

  .design-editor-nav :deep(.section-nav-item) {
    width: auto;
    flex: 0 0 auto;
  }

  .design-editor-nav :deep(.section-nav-hint) {
    display: none;
  }

  .design-editor-preview {
    max-height: 40vh;
  }
}
</style>
