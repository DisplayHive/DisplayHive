import { computed, onMounted, onUnmounted, ref } from 'vue'
import type { ApiAdapterInfo, ApiSource } from '../components/apisources/types'
import { useAck, type Ack } from './useAck'
import { useSocket } from './useSocket'

export const API_SOURCES_PUSH = 'displayhive:admin:apisources:stc:sources'

/**
 * The API sources (addresses of JSON APIs that content shows data from, see application/apisources/) and the kinds of
 * API there are, kept up to date from the server's pushes while the component is mounted.
 *
 *     const { sources } = useApiSources('pretalx')   // only the sources of one adapter
 *
 * `quiet` leaves out the error toast, for editors of content whose author may not be allowed to see the list.
 */
export function useApiSources(adapter?: string, options: { quiet?: boolean } = {}) {
  const { on, off, whenConnected } = useSocket()
  const { request } = useAck()
  const all = ref<ApiSource[]>([])
  const adapters = ref<ApiAdapterInfo[]>([])
  const loaded = ref(false)

  const handle = (data: { sources?: ApiSource[] }) => {
    all.value = data?.sources ?? []
    loaded.value = true
  }

  const reload = async () => {
    const ack = await request<Ack & { sources: ApiSource[]; adapters: ApiAdapterInfo[] }>(
      'displayhive:admin:apisources:cts:get_sources',
      undefined,
      { error: 'Could not load the API sources', onError: options.quiet ? () => {} : undefined },
    )
    if (ack) {
      handle(ack)
      adapters.value = ack.adapters
    }
  }

  onMounted(async () => {
    on(API_SOURCES_PUSH, handle)
    await whenConnected()
    await reload()
  })
  onUnmounted(() => off(API_SOURCES_PUSH, handle))

  const sources = computed(() => (adapter ? all.value.filter((s) => s.adapter === adapter) : all.value))
  return { sources, adapters, loaded, reload }
}
