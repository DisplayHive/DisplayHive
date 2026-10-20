<script setup lang="ts">
import PreviewFrame from '../ui/PreviewFrame.vue'
import RowPreviewEditor from './RowPreviewEditor.vue'
import RowDeliverySettings from './RowDeliverySettings.vue'
import RowSaveBar from './RowSaveBar.vue'
import type { ScreengroupOption } from '../../composables/contentEdit/useScreengroupAssignment'
import { ref, computed, watch } from 'vue'
import DataTable from 'primevue/datatable'
import Column from 'primevue/column'
import Button from 'primevue/button'
import Tag from 'primevue/tag'
import ToggleSwitch from 'primevue/toggleswitch'
import InputText from 'primevue/inputtext'
import Select from 'primevue/select'
import { useAspectRatios, bestAspectRatio, BASE_ASPECT_RATIO, cssAspectRatio } from '../../composables/useAspectRatios'
import { useRightsStore } from '../../stores/rights'
import RouteLink from '../ui/RouteLink.vue'
import { links } from '../../utils/links'
import { useSettingsStore } from '../../stores/settings'
import { buildDesignPreviewSrcdoc, type ContainerTextStyle, type DesignPreviewPayload, type PreviewContainer } from '../../utils/design/designPreview'

const rightsStore = useRightsStore()
const settingsStore = useSettingsStore()
const canEdit = computed(() => rightsStore.can('content.edit'))
const canDelete = computed(() => rightsStore.can('content.delete'))
const canEnable = computed(() => rightsStore.can('content.enable'))
const canCreate = computed(() => rightsStore.can('content.create'))

interface ContentElement {
  id: number
  title: string
  active: boolean
  duration: number
  start_time?: string | null
  end_time?: string | null
  contenttypeName: string
  contenttype_id?: number | null
  screengroups?: Array<{ id: number; name: string }>
  [key: string]: unknown
}

const props = withDefaults(defineProps<{
  items: ContentElement[]
  /** The active Design the previews are drawn on (the same for every row). */
  design?: DesignPreviewPayload | null
  emptyMessage?: string
  /** Unfiltered total from the backend. When 0 the search box and table are hidden. */
  totalItems?: number
  search?: string
  /** IDs of one-screen screengroups — used to split screengroups into screens vs groups. */
  oneScreenGroupIds?: number[]
  /** The screen groups and screens (one-screen groups) the page knows, for the rows' delivery settings. */
  allScreengroups?: ScreengroupOption[]
  oneScreenGroups?: ScreengroupOption[]
}>(), {
  emptyMessage: 'No content',
  design: null,
  totalItems: undefined,
  search: '',
  oneScreenGroupIds: () => [],
  allScreengroups: () => [],
  oneScreenGroups: () => [],
})

// Links: the content type opens its editor; screen and group chips lead to the
// matching overview page (Screens / Screen Groups), not into one item's dialog.
const canLinkContentTypes = computed(() => rightsStore.can('contenttypes.page'))
const canLinkGroups = computed(() => rightsStore.can('screengroups.page'))
const canLinkScreens = computed(() => rightsStore.can('screens.page'))

const getScreensAndGroups = (data: ContentElement) => {
  const screenIds = new Set(props.oneScreenGroupIds)
  const all = data.screengroups || []
  return {
    screens: all.filter(sg => screenIds.has(sg.id)),
    groups: all.filter(sg => !screenIds.has(sg.id)),
  }
}

const emit = defineEmits<{
  (e: 'edit', content: ContentElement): void
  (e: 'copy', content: ContentElement): void
  (e: 'delete', content: ContentElement): void
  (e: 'toggleActive', content: ContentElement): void
  (e: 'update:search', value: string): void
}>()

// Hide search + table when the backend container has no items at all.
const hasBackendContent = computed(() =>
  props.totalItems !== undefined ? props.totalItems > 0 : props.items.length > 0
)

// Row expansion state — because the DataTable below has `dataKey="id"`,
// PrimeVue keeps v-model:expandedRows as an object map of {id: true}
// rather than an array of row objects (that only happens without dataKey).
const expandedRows = ref<Record<string, boolean>>({})

// data.containers (and the list-wide `design` prop) are the same Layout-positioned + Design-
// skinned shape the Content edit page's live preview uses (see
// application/admin/content/helper.py's build_scene_containers) — reuse the
// same srcdoc builder rather than the old unpositioned fragment-concatenation
// approach, which never reflected what a scene actually looks like on screen.
// buildDesignPreviewSrcdoc is async (it resolves 'icon' field placeholders to
// real inline SVG before assembling the srcdoc string), so results are
// resolved per expanded row and cached here rather than built inline in the
// template on every render.
const resolvedSrcdocs = ref<Record<number, string>>({})
const resolvedSrcdocKeys: Record<number, string> = {}

// Which aspect ratio each expanded row previews (default 16:9). The row's
// containers come per ratio its Layout has a variant for; like a screen of
// that ratio, the best matching variant is shown.
const { ratios: previewRatios } = useAspectRatios()
const rowRatio = ref<Record<number, string>>({})
// A row's preview while it is being edited: the containers rendered with the unsaved values.
const draftContainers = ref<Record<number, ContainerMap>>({})
const setDraft = (id: number, containers: ContainerMap | null) => {
  if (containers) draftContainers.value[id] = containers
  else delete draftContainers.value[id]
}
// How each expanded row's containers look in its preview (reported by the frame).
const rowTextStyles = ref<Record<number, Record<string, ContainerTextStyle>>>({})
const ratioOf = (id: number) => rowRatio.value[id] || BASE_ASPECT_RATIO
type ContainerMap = Record<string, PreviewContainer>
const containersFor = (row: ContentElement): ContainerMap => {
  const draft = draftContainers.value[row.id]
  if (draft) return draft
  // `containers` is the Layout's base ratio, `containers_by_ratio` holds only its other ratios.
  const others = (row as unknown as { containers_by_ratio?: Record<string, ContainerMap> }).containers_by_ratio ?? {}
  const keys = Object.keys(others)
  if (!keys.length) return row.containers as ContainerMap
  const all: Record<string, ContainerMap> = { [BASE_ASPECT_RATIO]: row.containers as ContainerMap, ...others }
  return all[bestAspectRatio(ratioOf(row.id), Object.keys(all))] ?? (row.containers as ContainerMap)
}

watch([expandedRows, () => props.items, rowRatio, draftContainers, () => props.design], async ([expanded, items]) => {
  const design = props.design
  if (!design) return
  const designKey = JSON.stringify(design)        // once for all rows (the Design is the same for each)
  for (const row of items) {
    if (!expanded[row.id]) continue
    const containers = containersFor(row)
    const key = designKey + JSON.stringify(containers)
    if (resolvedSrcdocKeys[row.id] === key) continue
    resolvedSrcdocKeys[row.id] = key
    resolvedSrcdocs.value[row.id] = await buildDesignPreviewSrcdoc(
      design,
      containers,
    )
  }
}, { deep: true })

</script>

<template>
  <!-- No backend content at all — compact empty state, no search or table -->
  <div v-if="!hasBackendContent" class="empty-state">
    <i class="pi pi-inbox"></i>
    <p>{{ emptyMessage }}</p>
  </div>

  <template v-else>
    <DataTable class="stack-on-phone"
      v-model:expandedRows="expandedRows"
      :value="items"
      stripedRows
      size="small"
      :paginator="items.length > 10"
      :rows="10"
      responsiveLayout="scroll"
      dataKey="id"
    >
      <template #header>
        <div class="dt-header">
          <div class="dt-left">
            <InputText
              :modelValue="search"
              @update:modelValue="(v: string | undefined) => emit('update:search', v ?? '')"
              placeholder="Search title or content..."
              class="filter-input"
            />
          </div>
        </div>
      </template>
      <template #empty>
        <div class="empty-state">
          <i class="pi pi-inbox"></i>
          <p>{{ emptyMessage }}</p>
        </div>
      </template>

      <!-- Expand toggle -->
      <Column expander style="width: 3rem" />

      <!-- Active -->
      <Column field="active" header="Active" style="width: 80px">
        <template #body="{ data }">
          <ToggleSwitch v-model="data.active" :disabled="!canEnable" @change="emit('toggleActive', data)" />
        </template>
      </Column>

      <!-- Title + type tag + membership chips -->
      <Column field="title" header="Title" sortable>
        <template #body="{ data }">
          <div class="title-cell">
            <span class="title-text">{{ data.title }}</span>
            <RouteLink v-if="canLinkContentTypes && data.contenttype_id" :to="links.contentType(data.contenttype_id)" title="Open this content type">
              <Tag :value="data.contenttypeName" severity="info" class="title-type-tag" />
            </RouteLink>
            <Tag v-else :value="data.contenttypeName" severity="info" class="title-type-tag" />
          </div>
          <div v-if="(data.screengroups || []).length > 0" class="membership-chips">
            <template v-if="getScreensAndGroups(data).screens.length > 0">
              <span class="membership-label">Screens:</span>
              <template v-for="sg in getScreensAndGroups(data).screens" :key="sg.id">
                <RouteLink
                  v-if="canLinkScreens"
                  :to="links.screensPage()"
                  class="membership-chip membership-chip--screen"
                  title="Go to the Screens page"
                >{{ sg.name }}</RouteLink>
                <span v-else class="membership-chip membership-chip--screen">{{ sg.name }}</span>
              </template>
            </template>
            <template v-if="getScreensAndGroups(data).groups.length > 0">
              <span class="membership-label">Groups:</span>
              <template v-for="sg in getScreensAndGroups(data).groups" :key="sg.id">
                <RouteLink
                  v-if="canLinkGroups"
                  :to="links.screengroupsPage()"
                  class="membership-chip membership-chip--group"
                  title="Go to the Screen Groups page"
                >{{ sg.name }}</RouteLink>
                <span v-else class="membership-chip membership-chip--group">{{ sg.name }}</span>
              </template>
            </template>
          </div>
        </template>
      </Column>

      <!-- Actions -->
      <Column header="Actions" style="width: 150px">
        <template #body="{ data }">
          <div class="action-buttons">
            <Button v-if="canEdit" icon="pi pi-pencil" @click="emit('edit', data)" size="small" outlined title="Edit" />
            <Button
              v-if="canCreate"
              icon="pi pi-copy"
              @click="emit('copy', data)"
              size="small"
              outlined
              title="Copy"
            />
            <Button
              v-if="canDelete"
              icon="pi pi-trash"
              @click="emit('delete', data)"
              size="small"
              severity="danger"
              outlined
              title="Delete"
            />
          </div>
        </template>
      </Column>

      <!-- Expanded detail row — spans full width -->
      <template #expansion="{ data }">
        <div class="content-expansion">
          <div v-if="data.containers && Object.keys(data.containers).length > 0" class="expansion-preview">
            <div v-if="previewRatios.length > 1" class="preview-ratio">
              <label :for="`preview-ratio-${data.id}`">Preview as</label>
              <Select :id="`preview-ratio-${data.id}`" v-model="rowRatio[data.id]" :options="previewRatios" :placeholder="BASE_ASPECT_RATIO" size="small" />
            </div>
            <div class="preview-frame-wrapper" :style="{ height: `${settingsStore.contentListPreviewSize}vh`, aspectRatio: cssAspectRatio(ratioOf(data.id)) }">
              <PreviewFrame :html="resolvedSrcdocs[data.id] || ''" class="preview-frame" title="Content preview" @container-styles="(s) => (rowTextStyles[data.id] = s)" />
              <RowPreviewEditor
                :row="data"
                :containers="containersFor(data)"
                :text-styles="rowTextStyles[data.id]"
                :ratio="ratioOf(data.id)"
                :panel="`#row-edit-panel-${data.id}`"
                @draft="(c) => setDraft(data.id, c)"
              />
            </div>
            <div :id="`row-edit-panel-${data.id}`"></div>
          </div>
          <RowDeliverySettings :row="data" :all-screengroups="allScreengroups" :one-screen-groups="oneScreenGroups" class="expansion-delivery" />
          <RowSaveBar v-if="canEdit" :row-id="data.id" />
        </div>
      </template>
    </DataTable>
  </template>
</template>

<style scoped>
.title-cell {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.membership-chips {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.25rem;
  margin-top: 0.25rem;
}

.membership-label {
  font-size: 0.7rem;
  color: var(--p-text-muted-color, #aaa);
  white-space: nowrap;
}

.membership-chip {
  font-size: 0.7rem;
  padding: 0.1rem 0.45rem;
  border-radius: 0.75rem;
  white-space: nowrap;
}

.membership-chip--screen {
  background: var(--p-blue-100, #dbeafe);
  color: var(--p-blue-700, #1d4ed8);
  border: 1px solid var(--p-blue-300, #93c5fd);
}

.membership-chip--group {
  background: var(--p-purple-100, #ede9fe);
  color: var(--p-purple-700, #6d28d9);
  border: 1px solid var(--p-purple-300, #c4b5fd);
}

.title-text {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.title-type-tag {
  flex-shrink: 0;
  font-size: 0.75rem;
  margin-left: auto;
}

.content-expansion {
  padding: 0.75rem 1rem;
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  flex-wrap: wrap;
  gap: 1.5rem;
}

.expansion-type-tag {
  flex-shrink: 0;
}

.expansion-fields {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
}

.content-field-row {
  display: flex;
  gap: 0.5rem;
  font-size: 0.85rem;
}

.field-label {
  color: var(--p-text-muted-color, #888);
  min-width: 6rem;
  flex-shrink: 0;
}

.field-value {
  color: var(--p-text-color, inherit);
}

.expansion-schedule {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  flex-wrap: wrap;
}

.schedule-chip {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  font-size: 0.8rem;
  padding: 0.15rem 0.55rem;
  border-radius: 1rem;
  white-space: nowrap;
}

.schedule-chip--start {
  background: var(--p-green-100, #dcfce7);
  color: var(--p-green-700, #15803d);
  border: 1px solid var(--p-green-300, #86efac);
}

.schedule-chip--end {
  background: var(--p-orange-100, #ffedd5);
  color: var(--p-orange-700, #c2410c);
  border: 1px solid var(--p-orange-300, #fdba74);
}

.expansion-preview {
  display: flex;
  flex-direction: column;
  gap: 0.4rem;
  /* As wide as the preview is: its width follows from its height and the chosen aspect ratio. */
  flex: 0 0 auto;
  max-width: 100%;
}

.expansion-delivery {
  flex: 1 1 22rem;
  max-width: 36rem;
  min-width: 0;
}

.preview-ratio {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  margin-bottom: 0.4rem;
}

.preview-ratio label {
  font-size: 0.8rem;
  font-weight: 600;
  color: var(--p-text-muted-color, #6b7280);
}

.preview-frame-wrapper {
  border: 1px solid var(--p-content-border-color, #ddd);
  border-radius: 4px;
  overflow: hidden;
  background: #000;
  aspect-ratio: 16 / 9;
  position: relative;
}

.preview-frame {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  border: none;
  display: block;
}
</style>
