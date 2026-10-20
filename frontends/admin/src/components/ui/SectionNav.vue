<script setup lang="ts">
// The list of sections at the left of a page or dialog with several of them (the Design editor, the Settings page): an
// icon, a name and a short hint each, the open one marked. On a narrow screen the parent lays it out as a row with its
// own @media rule (`:deep(.section-nav)`), the hints go away then. `tour-prefix` / `test-prefix` give every entry its
// `data-tour="<prefix>-<id>"` / `data-testid="<prefix>-<id>"`.
export interface SectionNavItem {
  id: string
  label: string
  icon: string
  hint?: string
}

defineProps<{
  sections: SectionNavItem[]
  label?: string
  tourPrefix?: string
  testPrefix?: string
}>()

const active = defineModel<string>({ required: true })
</script>

<template>
  <nav class="section-nav" :aria-label="label ?? 'Sections'">
    <button
      v-for="section in sections"
      :key="section.id"
      type="button"
      class="section-nav-item"
      :class="{ active: active === section.id }"
      :data-tour="tourPrefix ? `${tourPrefix}-${section.id}` : undefined"
      :data-testid="testPrefix ? `${testPrefix}-${section.id}` : undefined"
      :aria-current="active === section.id ? 'true' : undefined"
      @click="active = section.id"
    >
      <i :class="section.icon" aria-hidden="true"></i>
      <span class="section-nav-text">
        <span class="section-nav-label">{{ section.label }}</span>
        <small v-if="section.hint" class="section-nav-hint">{{ section.hint }}</small>
      </span>
    </button>
  </nav>
</template>

<style scoped>
.section-nav {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  overflow-y: auto;
}

.section-nav-item {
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

.section-nav-item:hover {
  background: var(--p-content-hover-background, rgba(127, 127, 127, 0.12));
}

.section-nav-item.active {
  background: var(--p-highlight-background, rgba(59, 130, 246, 0.15));
  color: var(--p-highlight-color, inherit);
  border-color: var(--p-content-border-color, transparent);
}

.section-nav-item:focus-visible {
  outline: 2px solid var(--p-primary-color, #3b82f6);
  outline-offset: 1px;
}

.section-nav-text {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.section-nav-label {
  font-weight: 600;
}

.section-nav-hint {
  color: var(--p-text-muted-color, #666);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
</style>
