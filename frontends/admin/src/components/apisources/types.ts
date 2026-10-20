export interface ApiSource {
  id: number
  name: string
  adapter: string
  url: string
  polling_enabled: boolean
  polling_interval: number
  last_success: string | null
  last_failure: string | null
  last_error: string
  is_valid: boolean | null
  next_fetch: string | null
  has_cache: boolean
}

/** A kind of API a source can be (`generic`, or one a plugin brings, e.g. `pretalx`). */
export interface ApiAdapterInfo {
  id: string
  label: string
  description: string
  url_example: string
}
