import type { DesignForm } from '../../types/designForm'

/**
 * The fields of the Design dialog as the server takes them (create_design, update_design and the live preview
 * preview_design): the same shape, so what the preview shows is what saving would store.
 */
export function designFormPayload(form: DesignForm) {
  return {
    id: form.id,
    name: form.name,
    description: form.description,
    html: form.html,
    css: form.css,
    background_color: form.background_color,
    background_image_url: form.background_image_url,
    background_repeat: form.background_repeat,
    background_size: form.background_size,
    background_opacity: form.background_opacity,
    background_effect: form.background_effect,
    background_effect_settings: form.background_effect ? JSON.stringify(form.background_effect_settings) : '',
    default_colors: JSON.stringify(form.default_colors.filter((c) => c.name.trim() && c.hex.trim())),
    aspect_ratios: JSON.stringify(form.aspect_ratios),
    indicator_enabled: form.indicator_enabled,
    indicator_color: form.indicator_color,
    indicator_height: form.indicator_height,
    indicator_direction: form.indicator_direction,
    transition: form.transition,
    transition_direction: form.transition_direction,
    transition_duration_ms: form.transition_duration_ms,
    transition_sequential: form.transition_sequential,
    transition_unchanged: form.transition_unchanged,
    transition_scope: form.transition_scope,
    transition_stagger: form.transition_stagger,
    // What the Global Styles and Gradients panels hold goes with the rest (null: not loaded, stored ones stay).
    global_styles: form.global_styles,
    gradient_ids: form.gradient_ids,
  }
}
