import type { InjectionKey } from 'vue'

/** Provided by DesignEditor.vue: its panels start open (see DesignPanel.vue). */
export const DESIGN_PANELS_OPEN: InjectionKey<boolean> = Symbol('design-panels-open')
