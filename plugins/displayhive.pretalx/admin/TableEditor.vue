<script setup lang="ts">
/**
 * Full config editor for the `pretalx_table` field handler — shared by
 * ContentEditView.vue (a Contenttype field's live value) and
 * LayoutCanvasEditor.vue (a container's default_content) so this fairly
 * involved multi-part config isn't duplicated across both editors.
 *
 * The value shape is deliberately flat/serializable (matches what
 * `application/admin/content/pretalx_render.py`'s `_render_pretalx_table`
 * expects) rather than mirroring the wire format either caller happens to
 * store it in — each caller adapts its own storage to/from this shape.
 */
import { ref, computed, watch } from 'vue'
import { usePluginSocket } from '@/composables/usePluginSocket'
import { useApiSources } from '@/composables/useApiSources'
import { PLUGIN_ID } from './pluginId'
import type { PretalxTableValue } from './pretalxTable'
import type { OptionFlags } from '@/utils/content/optionFlags'

import Select from 'primevue/select'
import InputText from 'primevue/inputtext'
import InputNumber from 'primevue/inputnumber'
import Checkbox from 'primevue/checkbox'
import Button from 'primevue/button'
import OptionFlagToggle from '@/components/ui/OptionFlagToggle.vue'

const props = withDefaults(defineProps<{
  modelValue: PretalxTableValue
  /** Label for the API-endpoint select — callers phrase this differently (a field vs. a container default). */
  label?: string
  /** See FieldValueEditor.vue's own `mode`/`optionFlags` doc comment. Local
   * keys here are this component's own PretalxTableValue field names (url,
   * type, roomname, ...) — the caller translates to/from wire keys. */
  mode?: 'edit' | 'preset'
  optionFlags?: OptionFlags
}>(), {
  mode: 'edit',
  optionFlags: undefined,
})

const emit = defineEmits<{
  'update:modelValue': [value: PretalxTableValue]
  'update:optionFlags': [OptionFlags]
}>()

const patch = (partial: Partial<PretalxTableValue>) => emit('update:modelValue', { ...props.modelValue, ...partial })

const isFieldHidden = (key: string) => props.mode === 'edit' && !!props.optionFlags?.[key]?.hidden
const isFieldLocked = (key: string) => props.mode === 'edit' && !!props.optionFlags?.[key]?.locked
const flagsFor = (key: string) => props.optionFlags?.[key] ?? { locked: false, hidden: false }
const toggleFlag = (key: string, kind: 'locked' | 'hidden') => {
  const current = flagsFor(key)
  emit('update:optionFlags', { ...props.optionFlags, [key]: { ...current, [kind]: !current[kind] } })
}

const { rawCall } = usePluginSocket(PLUGIN_ID)

// The schedules are API sources of the kind "pretalx" (managed on the API Sources page, application/apisources/).
const { sources: pretalxApiUrls } = useApiSources('pretalx', { quiet: true })
const pretalxRoomsCache = ref<Record<string, string[]>>({})

async function fetchPretalxRooms(urlId: string) {
  if (!urlId || urlId in pretalxRoomsCache.value) return
  pretalxRoomsCache.value[urlId] = []
  try {
    const ack = await rawCall<{ success?: boolean; rooms?: string[] }>('get_rooms', { id: Number(urlId) })
    if (ack?.success) pretalxRoomsCache.value[urlId] = ack.rooms || []
  } catch { /* keep empty */ }
}

const roomsForCurrentUrl = computed(() => (props.modelValue.url ? (pretalxRoomsCache.value[props.modelValue.url] ?? []) : []))

const setRoomSelected = (room: string, selected: boolean) => {
  const current = props.modelValue.roomname.split(',').map(r => r.trim()).filter(Boolean)
  const next = selected ? [...new Set([...current, room])] : current.filter(r => r !== room)
  patch({ roomname: next.join(',') })
}
const isRoomSelected = (room: string): boolean =>
  props.modelValue.roomname.split(',').map(r => r.trim()).includes(room)

watch(() => props.modelValue.url, (urlId) => { if (urlId) fetchPretalxRooms(urlId) }, { immediate: true })

// --- Event-field / tracklist-column list editors ---
// A column is `key|Label`, optionally followed by `|<width>` (e.g. 12vw, 5vh) and/or `|nowrap` (read by render.py's
// _parse_columns).
interface ColumnRow { key: string; label: string; width: string; nowrap: boolean }

const COLUMN_WIDTH = /^\d{1,4}(\.\d{1,2})?(vw|vh)$/

const parseColumns = (raw: string): ColumnRow[] =>
  raw.split(',').filter(Boolean).map(part => {
    const [key = '', ...rest] = part.split('|').map(p => p.trim())
    const row: ColumnRow = { key, label: key, width: '', nowrap: false }
    while (rest.length > 1) {
      const last = rest[rest.length - 1]!
      if (last === 'nowrap') row.nowrap = true
      else if (COLUMN_WIDTH.test(last)) row.width = last
      else break
      rest.pop()
    }
    if (rest.length) row.label = rest.join('|')
    return row
  })

const serializeColumns = (rows: ColumnRow[]): string =>
  rows.filter(r => r.key)
    .map(r => `${r.key}|${r.label}${r.width ? `|${r.width}` : ''}${r.nowrap ? '|nowrap' : ''}`)
    .join(',')

type ColumnList = 'fields' | 'tracklist_columns'
const updateColumn = (list: ColumnList, idx: number, change: Partial<ColumnRow>) => {
  const rows = parseColumns(props.modelValue[list])
  if (rows[idx]) Object.assign(rows[idx], change)
  patch({ [list]: serializeColumns(rows) })
}
// The width is typed with its unit ("12vw", "5vh"); a number alone means vw. Anything else is taken back.
const setColumnWidth = (list: ColumnList, idx: number, event: Event) => {
  const input = event.target as HTMLInputElement
  const typed = input.value.replace(/\s/g, '').replace(',', '.').toLowerCase()
  const width = /\d$/.test(typed) ? `${typed}vw` : typed
  if (width && !COLUMN_WIDTH.test(width)) {
    input.value = parseColumns(props.modelValue[list])[idx]?.width ?? ''
    return
  }
  input.value = width
  updateColumn(list, idx, { width })
}

const EVENT_FIELD_OPTIONS = [
  { label: 'Date/Time',   value: 'date'        },
  { label: 'Title',       value: 'title'       },
  { label: 'Abstract',    value: 'abstract'    },
  { label: 'Speaker',     value: 'person'      },
  { label: 'Track',       value: 'track'       },
  { label: 'Track Color', value: 'color'       },
  { label: 'Room',        value: 'room'        },
  { label: 'Duration',    value: 'duration'    },
  { label: 'Description', value: 'description' },
]

const TRACKLIST_COL_OPTIONS = [
  { label: 'Name',  value: 'name'  },
  { label: 'Slug',  value: 'slug'  },
  { label: 'Color', value: 'color' },
]

const eventFieldRows = computed(() => parseColumns(props.modelValue.fields))
const updateEventFieldKey = (idx: number, key: string) => {
  const rows = eventFieldRows.value
  if (rows[idx]) { rows[idx].key = key; if (!rows[idx].label) rows[idx].label = key }
  patch({ fields: serializeColumns(rows) })
}
const updateEventFieldLabel = (idx: number, label: string) => {
  const rows = eventFieldRows.value
  if (rows[idx]) rows[idx].label = label
  patch({ fields: serializeColumns(rows) })
}
const removeEventField = (idx: number) => {
  const rows = eventFieldRows.value
  rows.splice(idx, 1)
  patch({ fields: serializeColumns(rows) })
}
const addEventField = () => {
  const rows = eventFieldRows.value
  rows.push({ key: 'date', label: 'Date/Time', width: '', nowrap: false })
  patch({ fields: serializeColumns(rows) })
}

const tracklistRows = computed(() => parseColumns(props.modelValue.tracklist_columns))
const updateTracklistKey = (idx: number, key: string) => {
  const rows = tracklistRows.value
  if (rows[idx]) { rows[idx].key = key; if (!rows[idx].label) rows[idx].label = key }
  patch({ tracklist_columns: serializeColumns(rows) })
}
const updateTracklistLabel = (idx: number, label: string) => {
  const rows = tracklistRows.value
  if (rows[idx]) rows[idx].label = label
  patch({ tracklist_columns: serializeColumns(rows) })
}
const removeTracklistColumn = (idx: number) => {
  const rows = tracklistRows.value
  rows.splice(idx, 1)
  patch({ tracklist_columns: serializeColumns(rows) })
}
const addTracklistColumn = () => {
  const rows = tracklistRows.value
  rows.push({ key: 'name', label: 'Name', width: '', nowrap: false })
  patch({ tracklist_columns: serializeColumns(rows) })
}

// --- Reordering both lists: drag a row by its handle (or focus the handle and use the arrow keys) ---
const dragged = ref<{ list: ColumnList; index: number } | null>(null)
const dropIndex = ref<number | null>(null)

const moveColumn = (list: ColumnList, from: number, to: number) => {
  const rows = parseColumns(props.modelValue[list])
  if (from === to || !rows[from] || to < 0 || to >= rows.length) return
  rows.splice(to, 0, ...rows.splice(from, 1))
  patch({ [list]: serializeColumns(rows) })
}
const onDragStart = (event: DragEvent, list: ColumnList, index: number) => {
  dragged.value = { list, index }
  if (!event.dataTransfer) return
  event.dataTransfer.effectAllowed = 'move'
  event.dataTransfer.setData('text/plain', String(index))     // Firefox starts no drag without data
  const row = (event.target as HTMLElement).closest('.tracklist-cols-row')
  if (row) event.dataTransfer.setDragImage(row, 0, 0)
}
const onDragOver = (event: DragEvent, list: ColumnList, index: number) => {
  if (dragged.value?.list !== list) return                    // not one of this list's rows: no drop here
  event.preventDefault()
  dropIndex.value = index
}
const onDragEnd = () => {
  dragged.value = null
  dropIndex.value = null
}
const onDrop = (list: ColumnList, index: number) => {
  if (dragged.value?.list === list) moveColumn(list, dragged.value.index, index)
  onDragEnd()
}
const dropClass = (list: ColumnList, index: number) => {
  const from = dragged.value
  if (from?.list !== list || dropIndex.value !== index || from.index === index) return undefined
  return from.index < index ? 'drop-after' : 'drop-before'
}

// Which fields are relevant depends on `type` — mirrors _render_pretalx_table's own
// per-type behavior (e.g. a Tracklist doesn't use a room filter or line count).
const VISIBLE_FOR_TYPE: Record<string, string[]> = {
  roomname:           ['list', 'current', 'coming_up'],
  linecount:          ['list'],
  fields:             ['list', 'current', 'coming_up'],
  author_under_title: ['list', 'current', 'coming_up'],
  tracks_by_color:    ['list', 'current', 'coming_up'],
  today_only:         ['list'],
  separate_days:      ['list'],
  day_prefix:         ['list', 'eventday'],
  empty_text:         ['current', 'coming_up'],
  tracklist_columns:  ['tracklist'],
  tracklist_layout:   ['tracklist'],
  tracklist_exclude:  ['tracklist'],
}
// Some options also need certain columns to do anything — the conditions of _build_talk_table / author_mode.
// Without any configured field the renderer's own columns apply (date, title, track, abstract).
const DEFAULT_COLUMN_KEYS = ['date', 'title', 'track', 'abstract']
const NEEDS_COLUMNS: Record<string, string[]> = {
  author_under_title: ['title', 'person'],
  tracks_by_color:    ['track'],
}
const hasColumnsFor = (key: string): boolean => {
  const configured = eventFieldRows.value.map(row => row.key)
  const columns = configured.length ? configured : DEFAULT_COLUMN_KEYS
  return (NEEDS_COLUMNS[key] ?? []).every(column => columns.includes(column))
}
const isVisible = (key: keyof typeof VISIBLE_FOR_TYPE): boolean =>
  (!VISIBLE_FOR_TYPE[key] || VISIBLE_FOR_TYPE[key].includes(props.modelValue.type)) && hasColumnsFor(key)
</script>

<template>
  <div class="pretalx-table-editor">
    <div class="pretalx-option-row">
      <div class="field">
        <label>{{ label || 'Conference schedule' }}</label>
        <Select
          :modelValue="modelValue.url"
          @update:modelValue="(v: string) => patch({ url: v })"
          :options="pretalxApiUrls.map(u => ({ label: u.name + (u.has_cache ? '' : ' ⚠ no cache'), value: String(u.id) }))"
          optionLabel="label"
          optionValue="value"
          placeholder="— select a conference schedule —"
          emptyMessage="No conference schedule yet — add one on the API Sources page"
          :disabled="isFieldLocked('url')"
          class="w-full"
        />
      </div>
      <OptionFlagToggle v-if="mode === 'preset'" v-bind="flagsFor('url')" @toggle-locked="toggleFlag('url', 'locked')" @toggle-hidden="toggleFlag('url', 'hidden')" />
    </div>

    <div v-show="mode !== 'edit' || !isFieldHidden('type')" class="pretalx-option-row">
      <div class="field">
        <label>Type</label>
        <Select
          :modelValue="modelValue.type"
          @update:modelValue="(v: string) => patch({ type: v })"
          :options="[
            { label: 'List', value: 'list' },
            { label: 'Current Event', value: 'current' },
            { label: 'Coming Up', value: 'coming_up' },
            { label: 'Event Day', value: 'eventday' },
            { label: 'Tracklist', value: 'tracklist' },
          ]"
          optionLabel="label"
          optionValue="value"
          :disabled="isFieldLocked('type')"
          class="w-full"
        />
      </div>
      <OptionFlagToggle v-if="mode === 'preset'" v-bind="flagsFor('type')" @toggle-locked="toggleFlag('type', 'locked')" @toggle-hidden="toggleFlag('type', 'hidden')" />
    </div>

    <div v-show="isVisible('roomname') && (mode !== 'edit' || !isFieldHidden('roomname'))" class="pretalx-option-row">
      <div class="field">
        <label>Room Name filter</label>
        <div :class="['room-select', { 'pretalx-disabled': isFieldLocked('roomname') }]">
          <template v-if="roomsForCurrentUrl.length">
            <label v-for="room in roomsForCurrentUrl" :key="room" class="room-option">
              <Checkbox :binary="true" :modelValue="isRoomSelected(room)" @update:modelValue="(v: boolean) => setRoomSelected(room, v)" />
              <span>{{ room }}</span>
            </label>
          </template>
          <span v-else class="field-hint">{{ modelValue.url ? 'No rooms found in cache' : 'Select an API endpoint first' }}</span>
        </div>
      </div>
      <OptionFlagToggle v-if="mode === 'preset'" v-bind="flagsFor('roomname')" @toggle-locked="toggleFlag('roomname', 'locked')" @toggle-hidden="toggleFlag('roomname', 'hidden')" />
    </div>

    <div v-show="isVisible('fields') && (mode !== 'edit' || !isFieldHidden('fields'))" class="pretalx-option-row">
      <div class="field">
        <label>Fields</label>
        <div :class="['tracklist-cols-editor', { 'pretalx-disabled': isFieldLocked('fields') }]">
          <div class="tracklist-cols-header"><span></span><span>Field</span><span>Header</span><span>Width</span><span>Nowrap</span><span></span></div>
          <div v-for="(row, idx) in eventFieldRows" :key="idx" class="tracklist-cols-row" :class="dropClass('fields', idx)" @dragover="onDragOver($event, 'fields', idx)" @drop.prevent="onDrop('fields', idx)">
            <button
              type="button"
              class="drag-handle"
              draggable="true"
              title="Drag to reorder (or use the arrow keys)"
              aria-label="Move field"
              @dragstart="onDragStart($event, 'fields', idx)"
              @dragend="onDragEnd"
              @keydown.up.prevent="moveColumn('fields', idx, idx - 1)"
              @keydown.down.prevent="moveColumn('fields', idx, idx + 1)"
            >
              <i class="pi pi-bars"></i>
            </button>
            <Select
              :modelValue="row.key || null"
              @update:modelValue="(v: string | null) => updateEventFieldKey(idx, v ?? '')"
              :options="EVENT_FIELD_OPTIONS"
              optionLabel="label"
              optionValue="value"
              placeholder="— select —"
              size="small"
              class="w-full"
            />
            <InputText :modelValue="row.label" @update:modelValue="(v: string | undefined) => updateEventFieldLabel(idx, v ?? '')" size="small" class="w-full" />
            <InputText :modelValue="row.width" @change="setColumnWidth('fields', idx, $event)" placeholder="auto" title="e.g. 12vw or 5vh" size="small" class="w-full" aria-label="Column width" />
            <Checkbox :binary="true" :modelValue="row.nowrap" @update:modelValue="(v: boolean) => updateColumn('fields', idx, { nowrap: v })" class="column-nowrap" aria-label="Nowrap" title="Keep the content of this column on one line" />
            <Button icon="pi pi-trash" size="small" text severity="danger" title="Remove field" @click="removeEventField(idx)" />
          </div>
          <Button label="Add Field" icon="pi pi-plus" size="small" text class="mt-1" @click="addEventField" />
        </div>
      </div>
      <OptionFlagToggle v-if="mode === 'preset'" v-bind="flagsFor('fields')" @toggle-locked="toggleFlag('fields', 'locked')" @toggle-hidden="toggleFlag('fields', 'hidden')" />
    </div>

    <div v-show="isVisible('linecount') && (mode !== 'edit' || !isFieldHidden('linecount'))" class="pretalx-option-row">
      <div class="field">
        <label>Line Count</label>
        <InputNumber :modelValue="modelValue.linecount" @update:modelValue="(v: number | null) => patch({ linecount: v ?? 0 })" :disabled="isFieldLocked('linecount')" class="w-full" />
      </div>
      <OptionFlagToggle v-if="mode === 'preset'" v-bind="flagsFor('linecount')" @toggle-locked="toggleFlag('linecount', 'locked')" @toggle-hidden="toggleFlag('linecount', 'hidden')" />
    </div>

    <div v-show="isVisible('author_under_title') && (mode !== 'edit' || !isFieldHidden('author_under_title'))" class="pretalx-option-row">
      <div class="field field--checkbox">
        <Checkbox :inputId="'pretalx-author-under-title'" :binary="true" :modelValue="modelValue.author_under_title" @update:modelValue="(v: boolean) => patch({ author_under_title: v })" :disabled="isFieldLocked('author_under_title')" />
        <label for="pretalx-author-under-title">Display Author under Title</label>
      </div>
      <OptionFlagToggle v-if="mode === 'preset'" v-bind="flagsFor('author_under_title')" @toggle-locked="toggleFlag('author_under_title', 'locked')" @toggle-hidden="toggleFlag('author_under_title', 'hidden')" />
    </div>

    <div v-show="isVisible('tracks_by_color') && (mode !== 'edit' || !isFieldHidden('tracks_by_color'))" class="pretalx-option-row">
      <div class="field field--checkbox">
        <Checkbox :inputId="'pretalx-tracks-by-color'" :binary="true" :modelValue="modelValue.tracks_by_color" @update:modelValue="(v: boolean) => patch({ tracks_by_color: v })" :disabled="isFieldLocked('tracks_by_color')" />
        <label for="pretalx-tracks-by-color">Represent tracks by Color</label>
      </div>
      <OptionFlagToggle v-if="mode === 'preset'" v-bind="flagsFor('tracks_by_color')" @toggle-locked="toggleFlag('tracks_by_color', 'locked')" @toggle-hidden="toggleFlag('tracks_by_color', 'hidden')" />
    </div>

    <div v-show="isVisible('today_only') && (mode !== 'edit' || !isFieldHidden('today_only'))" class="pretalx-option-row">
      <div class="field field--checkbox">
        <Checkbox :inputId="'pretalx-today-only'" :binary="true" :modelValue="modelValue.today_only" @update:modelValue="(v: boolean) => patch({ today_only: v })" :disabled="isFieldLocked('today_only')" />
        <label for="pretalx-today-only">Only show today</label>
      </div>
      <OptionFlagToggle v-if="mode === 'preset'" v-bind="flagsFor('today_only')" @toggle-locked="toggleFlag('today_only', 'locked')" @toggle-hidden="toggleFlag('today_only', 'hidden')" />
    </div>

    <div v-show="isVisible('separate_days') && (mode !== 'edit' || !isFieldHidden('separate_days'))" class="pretalx-option-row">
      <div class="field field--checkbox">
        <Checkbox :inputId="'pretalx-separate-days'" :binary="true" :modelValue="modelValue.separate_days" @update:modelValue="(v: boolean) => patch({ separate_days: v })" :disabled="isFieldLocked('separate_days')" />
        <label for="pretalx-separate-days">Separate day tables</label>
      </div>
      <OptionFlagToggle v-if="mode === 'preset'" v-bind="flagsFor('separate_days')" @toggle-locked="toggleFlag('separate_days', 'locked')" @toggle-hidden="toggleFlag('separate_days', 'hidden')" />
    </div>

    <div v-show="isVisible('day_prefix') && (mode !== 'edit' || !isFieldHidden('day_prefix'))" class="pretalx-option-row">
      <div class="field">
        <label>Day Prefix</label>
        <InputText :modelValue="modelValue.day_prefix" @update:modelValue="(v: string | undefined) => patch({ day_prefix: v ?? '' })" :disabled="isFieldLocked('day_prefix')" class="w-full" />
      </div>
      <OptionFlagToggle v-if="mode === 'preset'" v-bind="flagsFor('day_prefix')" @toggle-locked="toggleFlag('day_prefix', 'locked')" @toggle-hidden="toggleFlag('day_prefix', 'hidden')" />
    </div>

    <div v-show="isVisible('empty_text') && (mode !== 'edit' || !isFieldHidden('empty_text'))" class="pretalx-option-row">
      <div class="field">
        <label>No session running text</label>
        <InputText :modelValue="modelValue.empty_text" @update:modelValue="(v: string | undefined) => patch({ empty_text: v ?? '' })" :disabled="isFieldLocked('empty_text')" class="w-full" />
      </div>
      <OptionFlagToggle v-if="mode === 'preset'" v-bind="flagsFor('empty_text')" @toggle-locked="toggleFlag('empty_text', 'locked')" @toggle-hidden="toggleFlag('empty_text', 'hidden')" />
    </div>

    <div v-show="isVisible('tracklist_columns') && (mode !== 'edit' || !isFieldHidden('tracklist_columns'))" class="pretalx-option-row">
      <div class="field">
        <label>Tracklist Columns</label>
        <div :class="['tracklist-cols-editor', { 'pretalx-disabled': isFieldLocked('tracklist_columns') }]">
          <div class="tracklist-cols-header"><span></span><span>Field</span><span>Header</span><span>Width</span><span>Nowrap</span><span></span></div>
          <div v-for="(row, idx) in tracklistRows" :key="idx" class="tracklist-cols-row" :class="dropClass('tracklist_columns', idx)" @dragover="onDragOver($event, 'tracklist_columns', idx)" @drop.prevent="onDrop('tracklist_columns', idx)">
            <button
              type="button"
              class="drag-handle"
              draggable="true"
              title="Drag to reorder (or use the arrow keys)"
              aria-label="Move column"
              @dragstart="onDragStart($event, 'tracklist_columns', idx)"
              @dragend="onDragEnd"
              @keydown.up.prevent="moveColumn('tracklist_columns', idx, idx - 1)"
              @keydown.down.prevent="moveColumn('tracklist_columns', idx, idx + 1)"
            >
              <i class="pi pi-bars"></i>
            </button>
            <Select
              :modelValue="row.key || null"
              @update:modelValue="(v: string | null) => updateTracklistKey(idx, v ?? '')"
              :options="TRACKLIST_COL_OPTIONS"
              optionLabel="label"
              optionValue="value"
              placeholder="— select —"
              size="small"
              class="w-full"
            />
            <InputText :modelValue="row.label" @update:modelValue="(v: string | undefined) => updateTracklistLabel(idx, v ?? '')" size="small" class="w-full" />
            <InputText :modelValue="row.width" @change="setColumnWidth('tracklist_columns', idx, $event)" placeholder="auto" title="e.g. 12vw or 5vh" size="small" class="w-full" aria-label="Column width" />
            <Checkbox :binary="true" :modelValue="row.nowrap" @update:modelValue="(v: boolean) => updateColumn('tracklist_columns', idx, { nowrap: v })" class="column-nowrap" aria-label="Nowrap" title="Keep the content of this column on one line" />
            <Button icon="pi pi-trash" size="small" text severity="danger" title="Remove column" @click="removeTracklistColumn(idx)" />
          </div>
          <Button label="Add Column" icon="pi pi-plus" size="small" text class="mt-1" @click="addTracklistColumn" />
        </div>
      </div>
      <OptionFlagToggle v-if="mode === 'preset'" v-bind="flagsFor('tracklist_columns')" @toggle-locked="toggleFlag('tracklist_columns', 'locked')" @toggle-hidden="toggleFlag('tracklist_columns', 'hidden')" />
    </div>

    <div v-show="isVisible('tracklist_layout') && (mode !== 'edit' || !isFieldHidden('tracklist_layout'))" class="pretalx-option-row">
      <div class="field">
        <label>Tracklist Layout</label>
        <Select
          :modelValue="modelValue.tracklist_layout"
          @update:modelValue="(v: string) => patch({ tracklist_layout: v })"
          :options="[
            { label: 'List (one track per row)', value: 'list' },
            { label: 'Row (all tracks in one row)', value: 'row' },
          ]"
          optionLabel="label"
          optionValue="value"
          :disabled="isFieldLocked('tracklist_layout')"
          class="w-full"
        />
      </div>
      <OptionFlagToggle v-if="mode === 'preset'" v-bind="flagsFor('tracklist_layout')" @toggle-locked="toggleFlag('tracklist_layout', 'locked')" @toggle-hidden="toggleFlag('tracklist_layout', 'hidden')" />
    </div>

    <div v-show="isVisible('tracklist_exclude') && (mode !== 'edit' || !isFieldHidden('tracklist_exclude'))" class="pretalx-option-row">
      <div class="field">
        <label>Exclude Tracks</label>
        <small class="field-description">Comma-separated track names or slugs to exclude</small>
        <InputText :modelValue="modelValue.tracklist_exclude" @update:modelValue="(v: string | undefined) => patch({ tracklist_exclude: v ?? '' })" :disabled="isFieldLocked('tracklist_exclude')" class="w-full" />
      </div>
      <OptionFlagToggle v-if="mode === 'preset'" v-bind="flagsFor('tracklist_exclude')" @toggle-locked="toggleFlag('tracklist_exclude', 'locked')" @toggle-hidden="toggleFlag('tracklist_exclude', 'hidden')" />
    </div>

    <details class="styling-collapsible">
      <summary class="styling-summary">Styling <small class="text-muted">(optional)</small></summary>
      <div class="styling-fields">
        <div v-show="mode !== 'edit' || !isFieldHidden('invalid_data_text')" class="pretalx-option-row">
          <div class="field">
            <label>Invalid API Data Text</label>
            <InputText
              :modelValue="modelValue.invalid_data_text"
              @update:modelValue="(v: string | undefined) => patch({ invalid_data_text: v ?? '' })"
              placeholder="Uses the global schedule setting when empty"
              :disabled="isFieldLocked('invalid_data_text')"
              class="w-full"
            />
          </div>
          <OptionFlagToggle v-if="mode === 'preset'" v-bind="flagsFor('invalid_data_text')" @toggle-locked="toggleFlag('invalid_data_text', 'locked')" @toggle-hidden="toggleFlag('invalid_data_text', 'hidden')" />
        </div>
      </div>
    </details>
  </div>
</template>

<style scoped>
.pretalx-table-editor {
  display: flex;
  flex-direction: column;
  gap: 0.9rem;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 0.3rem;
}

.pretalx-option-row {
  display: flex;
  align-items: flex-start;
  gap: 0.25rem;
}

.pretalx-option-row > .field {
  flex: 1;
  min-width: 0;
}

.pretalx-disabled {
  pointer-events: none;
  opacity: 0.6;
  user-select: none;
}

.field--checkbox {
  flex-direction: row;
  align-items: center;
  gap: 0.5rem;
}

.field-description {
  color: #666;
  font-size: 0.75rem;
  margin-top: -0.2rem;
}

.field-hint {
  font-size: 0.8rem;
  color: var(--p-text-muted-color, #888);
}

.room-select {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.35rem;
}

.room-option {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  cursor: pointer;
  font-size: 0.875rem;
}

.tracklist-cols-editor {
  container-type: inline-size;
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
}

.tracklist-cols-header,
.tracklist-cols-row {
  display: grid;
  grid-template-columns: 24px minmax(0, 1fr) minmax(0, 1fr) 5.5rem 3.5rem 36px;
  gap: 0.5rem;
  align-items: center;
}

/* A narrow panel: width and nowrap move to a second line under field and header. */
@container (max-width: 480px) {
  .tracklist-cols-header,
  .tracklist-cols-row {
    grid-template-columns: 24px minmax(0, 1fr) minmax(0, 1fr) 36px;
    row-gap: 0.25rem;
  }

  .tracklist-cols-header > *,
  .tracklist-cols-row > * { grid-row: 1; }

  .tracklist-cols-header > :nth-child(4),
  .tracklist-cols-row > :nth-child(4) { grid-area: 2 / 2; }

  .tracklist-cols-header > :nth-child(5),
  .tracklist-cols-row > :nth-child(5) { grid-area: 2 / 3; }

  .tracklist-cols-header > :nth-child(6),
  .tracklist-cols-row > :nth-child(6) { grid-column: 4; }

  .tracklist-cols-row { margin-bottom: 0.5rem; }
}

.column-nowrap {
  justify-self: center;
}

.drag-handle {
  border: none;
  background: none;
  padding: 0.25rem 0;
  cursor: grab;
  color: var(--p-text-muted-color, #6b7280);
}

/* Where the dragged row will land. */
.tracklist-cols-row.drop-before {
  box-shadow: 0 -2px 0 var(--p-primary-color, #10b981);
}

.tracklist-cols-row.drop-after {
  box-shadow: 0 2px 0 var(--p-primary-color, #10b981);
}

.tracklist-cols-header {
  font-size: 0.8rem;
  font-weight: 600;
  color: var(--p-text-muted-color, #6b7280);
  padding: 0 0 0.25rem 0;
  border-bottom: 1px solid var(--p-inputtext-border-color, #d1d5db);
}

.styling-collapsible {
  border: 1px solid var(--p-inputtext-border-color, #d1d5db);
  border-radius: 6px;
}

.styling-summary {
  padding: 0.6rem 0.75rem;
  cursor: pointer;
  font-weight: 600;
  font-size: 0.9rem;
  list-style: none;
  user-select: none;
}

.styling-summary::-webkit-details-marker { display: none; }

.styling-summary::before {
  content: '▶';
  display: inline-block;
  margin-right: 0.5rem;
  font-size: 0.7rem;
  transition: transform 0.2s;
}

details[open] .styling-summary::before {
  transform: rotate(90deg);
}

.styling-fields {
  padding: 0.75rem;
  border-top: 1px solid var(--p-inputtext-border-color, #d1d5db);
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.styling-fields .field {
  margin: 0;
}
</style>
